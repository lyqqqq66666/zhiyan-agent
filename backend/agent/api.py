"""
知砚Agent FastAPI 路由
提供 /api/agent/chat 和 /api/agent/ws/chat 接口
"""

import logging
import uuid
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .graph import get_agent_graph
from .state import create_initial_state
from .tools import (
    create_analysis_task,
    get_analysis_task_status,
    generate_analysis_overview,
    create_knowledge_base,
    collect_articles_to_kb,
    generate_report,
)
from config.auth import verify_token
from config.database import SessionLocal
from models.models import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/agent", tags=["agent"])
_conversation_store: Dict[str, Dict[str, Any]] = {}
security = HTTPBearer(auto_error=False)


def _load_conversation_messages(conversation_id: Optional[str]) -> List[Any]:
    if not conversation_id:
        return []
    payload = _conversation_store.get(conversation_id, {})
    return list(payload.get("messages", []))


def _load_conversation_state(conversation_id: Optional[str]) -> Dict[str, Any]:
    if not conversation_id:
        return {}
    payload = _conversation_store.get(conversation_id, {})
    return dict(payload.get("state", {}))


def _save_conversation_state(conversation_id: str, result: Dict[str, Any]) -> None:
    # 限制消息数量，避免进程内状态无限膨胀
    safe_state = {
        "intent": result.get("intent"),
        "workflow_mode": result.get("workflow_mode"),
        "workflow_plan": result.get("workflow_plan"),
        "workflow_step": result.get("workflow_step"),
        "workflow_context": result.get("workflow_context"),
        "search_query": result.get("search_query"),
        "search_limit": result.get("search_limit"),
        "search_scope": result.get("search_scope"),
        "selected_article_ids": result.get("selected_article_ids"),
        "knowledge_base_id": result.get("knowledge_base_id"),
        "knowledge_base_name": result.get("knowledge_base_name"),
        "knowledge_sub_intent": result.get("knowledge_sub_intent"),
        "knowledge_article_ids": result.get("knowledge_article_ids"),
        "analysis_goal": result.get("analysis_goal"),
        "analysis_result_preview_ids": result.get("analysis_result_preview_ids"),
        "analysis_type": result.get("analysis_type"),
        "analysis_mode": result.get("analysis_mode"),
        "analysis_candidates": result.get("analysis_candidates"),
        "analysis_handoff": result.get("analysis_handoff"),
        "report_handoff": result.get("report_handoff"),
        "report_id": result.get("report_id"),
        # 修补遗漏字段
        "translate_result": result.get("translate_result"),
        "local_results": result.get("local_results"),
        "external_results": result.get("external_results"),
        "articles_by_language": result.get("articles_by_language"),
        "recommended_articles": result.get("recommended_articles"),
        "tool_results": result.get("tool_results"),
        "cards": result.get("cards"),
        # 工作台扩展字段
        "analysis_task_id": result.get("analysis_task_id"),
        "analysis_status": result.get("analysis_status"),
        "analysis_algorithms": result.get("analysis_algorithms"),
    }
    _conversation_store[conversation_id] = {
        "messages": list((result.get("messages") or [])[-20:]),
        "state": safe_state,
    }


def _get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> Optional[User]:
    """获取当前登录用户，未登录时返回 None。"""
    if not credentials:
        return None

    payload = verify_token(credentials.credentials)
    if not payload or not payload.get("sub"):
        return None

    db = SessionLocal()
    try:
        return db.query(User).filter(User.id == int(payload["sub"])).first()
    finally:
        db.close()


# ===== 请求/响应模型 =====

class AgentChatRequest(BaseModel):
    """Agent 对话请求"""
    message: str = Field(..., description="用户输入的消息")
    page_context: str = Field(default="home", description="页面上下文: home|data_collect|knowledge_base|analyze|report|visualise")
    context_payload: Optional[Dict[str, Any]] = Field(default=None, description="页面上下文数据")
    conversation_id: Optional[str] = Field(default=None, description="对话ID（用于多轮对话）")


class AgentChatResponse(BaseModel):
    """Agent 对话响应"""
    reply: str = Field(..., description="Agent 回复内容")
    intent: Optional[str] = Field(None, description="识别到的意图")
    cards: Optional[List[Dict[str, Any]]] = Field(None, description="结构化卡片")
    recommended_actions: Optional[List[str]] = Field(None, description="推荐操作")
    needs_confirmation: Optional[bool] = Field(None, description="是否需要确认")
    confirmation: Optional[Dict[str, Any]] = Field(None, description="确认操作详情")
    search_results: Optional[List[Dict]] = Field(None, description="搜索结果")
    analysis_result_id: Optional[str] = Field(None, description="分析任务ID")
    report_id: Optional[str] = Field(None, description="报告ID")
    workflow_plan: Optional[List[Dict[str, Any]]] = Field(None, description="工作流计划")
    workflow_step: Optional[str] = Field(None, description="当前工作流阶段")
    report_handoff: Optional[Dict[str, Any]] = Field(None, description="报告页接管参数")
    analysis_handoff: Optional[Dict[str, Any]] = Field(None, description="分析页接管参数")
    conversation_id: Optional[str] = Field(None, description="对话ID")
    error: Optional[str] = Field(None, description="错误信息")
    # 翻译结果（前端 translationPreview computed 依赖）
    translation: Optional[Dict[str, Any]] = Field(None, description="翻译结果")
    # 知识库精读结果（前端 activeKnowledgeBase 依赖）
    knowledge_base_reading: Optional[Dict[str, Any]] = Field(None, description="知识库精读结果")
    # 文章比较结果（前端 compareSummary 依赖）
    compare_result: Optional[Dict[str, Any]] = Field(None, description="文章比较结果")


class AgentConfirmationRequest(BaseModel):
    """Agent 确认操作请求"""
    action: str = Field(..., description="操作类型")
    approved: bool = Field(..., description="是否确认")
    payload: Optional[Dict[str, Any]] = Field(None, description="操作参数")


# ===== HTTP 接口 =====

@router.post("/chat", response_model=AgentChatResponse)
async def agent_chat(
    request: AgentChatRequest,
    current_user: Optional[User] = Depends(_get_current_user_optional),
):
    """
    Agent 对话接口

    支持的 page_context:
    - home: 首页主入口
    - data_collect: 数据采集页
    - knowledge_base: 知识库页
    - analyze: 数据分析页
    - report: 报告生成页
    - visualise: 可视化页
    """
    logger.info(f"Agent chat: message={request.message[:50]}, page={request.page_context}")

    try:
        conversation_id = request.conversation_id or str(uuid.uuid4())

        # 创建初始状态
        context_payload = dict(request.context_payload or {})
        if current_user:
            context_payload["user_id"] = current_user.id

        initial_state = create_initial_state(
            message=request.message,
            page_context=request.page_context,
            context_payload=context_payload,
        )
        history_messages = _load_conversation_messages(request.conversation_id)
        stored_state = _load_conversation_state(request.conversation_id)
        if history_messages:
            initial_state["messages"] = history_messages + initial_state["messages"]
        for key, value in stored_state.items():
            if key == "messages" or value is None:
                continue
            if key == "workflow_context":
                merged_context = dict(value or {})
                merged_context.update(initial_state.get("workflow_context") or {})
                initial_state["workflow_context"] = merged_context
                continue
            if key == "selected_article_ids":
                initial_state[key] = context_payload.get("selected_article_ids") or value
                continue
            if key not in {"intent", "page_context", "context_payload"}:
                initial_state[key] = value

        # 执行 Agent 图（异步）
        graph = get_agent_graph()
        result = await graph.ainvoke(initial_state)
        _save_conversation_state(conversation_id, result)

        # 提取结果
        final_message = result["messages"][-1].content if result.get("messages") else "抱歉，没有生成回复"

        return AgentChatResponse(
            reply=final_message,
            intent=result.get("intent"),
            cards=result.get("cards"),
            recommended_actions=result.get("recommended_actions"),
            needs_confirmation=result.get("needs_confirmation"),
            confirmation=result.get("confirmation"),
            search_results=result.get("search_results"),
            analysis_result_id=result.get("analysis_result_id"),
            report_id=result.get("report_id"),
            workflow_plan=result.get("workflow_plan"),
            workflow_step=result.get("workflow_step"),
            report_handoff=result.get("report_handoff"),
            analysis_handoff=result.get("analysis_handoff"),
            conversation_id=conversation_id,
            error=result.get("error"),
            # 修补：补齐前端依赖字段
            translation=result.get("translation"),
            knowledge_base_reading=result.get("knowledge_base_reading"),
            compare_result=result.get("compare_result"),
        )

    except Exception as e:
        logger.error(f"Agent chat error: {e}", exc_info=True)
        return AgentChatResponse(
            reply=f"抱歉，处理您的请求时遇到了问题：{str(e)}",
            error=str(e),
        )


@router.post("/confirm", response_model=AgentChatResponse)
async def agent_confirm(
    request: AgentConfirmationRequest,
    current_user: Optional[User] = Depends(_get_current_user_optional),
):
    """
    Agent 确认操作接口
    用于 Human-in-the-Loop 确认机制
    """
    logger.info(f"Agent confirm: action={request.action}, approved={request.approved}")

    try:
        if not request.approved:
            return AgentChatResponse(
                reply="已取消本次操作。",
                recommended_actions=["继续调整参数", "换一个操作试试"],
            )

        action = request.action
        payload = request.payload or {}
        user_id = current_user.id if current_user else payload.get("user_id")

        # ── run_analysis_task: 批量/单算法启动综合分析 ──
        if action == "run_analysis_task":
            if not user_id:
                return AgentChatResponse(reply="请先登录后再启动分析任务。")
            kb_id = payload.get("knowledge_base_id") or payload.get("kb_id")
            kb_name = payload.get("knowledge_base_name") or ""
            algorithms = payload.get("algorithms", [])
            algorithm_params = payload.get("algorithm_params") or {}
            # 向后兼容：如果传的是单个 analysis_type
            if not algorithms:
                single_type = payload.get("analysis_type") or payload.get("type") or "kmeans"
                algorithms = [single_type]
                if single_type in algorithm_params:
                    algorithm_params = {single_type: algorithm_params[single_type]}
                else:
                    algorithm_params = {single_type: algorithm_params} if algorithm_params else {}

            result = await create_analysis_task(
                kb_id=kb_id,
                algorithms=algorithms,
                algorithm_params=algorithm_params,
                user_id=user_id,
            )
            if not result.get("success"):
                return AgentChatResponse(reply=f"分析启动失败：{result.get('error', '未知错误')}")

            task_id = result.get("task_id")
            algo_names = [
                {
                    "kmeans": "K-Means 聚类", "dbscan": "DBSCAN 聚类",
                    "sentiment": "情感分析", "network": "社会网络分析",
                    "regression": "回归分析",
                }.get(a, a)
                for a in algorithms
            ]
            status_card = {
                "type": "analysis_task_status",
                "title": "综合分析已启动",
                "task_id": task_id,
                "status": "pending",
                "current_step": "任务排队中，即将开始执行...",
                "progress": 0,
                "kb_id": kb_id,
                "kb_name": kb_name,
                "algorithms": algorithms,
                "algorithm_names": algo_names,
                "source": "agent_workspace",
                "actions": [
                    {
                        "label": "查看完整分析",
                        "action": "open_analysis_result",
                        "payload": {"task_id": task_id, "knowledge_base_id": kb_id},
                    },
                    {
                        "label": "查询分析进度",
                        "action": "check_analysis_status",
                        "payload": {"task_id": task_id},
                    },
                ],
            }
            return AgentChatResponse(
                reply=f"已启动综合分析任务（{len(algo_names)} 项算法），任务 ID：{task_id}",
                analysis_result_id=task_id,
                recommended_actions=["查看分析进度", "生成分析报告"],
                cards=[status_card],
            )

        if action == "create_kb":
            if not user_id:
                return AgentChatResponse(reply="请先登录后再创建知识库。")
            result = await create_knowledge_base(
                name=payload.get("kb_name") or payload.get("name") or "新建知识库",
                description=payload.get("description", ""),
                user_id=user_id,
                is_default=payload.get("is_default", False),
            )
            if not result.get("success"):
                return AgentChatResponse(reply=f"知识库创建失败：{result.get('error', '未知错误')}")
            return AgentChatResponse(
                reply=f"知识库「{result['kb_name']}」已创建成功。",
                cards=[{
                    "type": "kb_list",
                    "title": "知识库已创建",
                    "summary": f"新知识库 ID：{result['kb_id']}",
                    "knowledge_bases": [{
                        "id": result["kb_id"],
                        "name": result["kb_name"],
                        "description": result.get("description", ""),
                    }],
                }],
                recommended_actions=["上传资料到这个知识库", "开始知识库精读"],
            )

        if action == "collect_articles":
            if not user_id:
                return AgentChatResponse(reply="请先登录后再收藏文章到知识库。")
            result = await collect_articles_to_kb(
                article_ids=payload.get("article_ids", []),
                kb_id=payload.get("knowledge_base_id") or payload.get("kb_id"),
                user_id=user_id,
            )
            if not result.get("success"):
                return AgentChatResponse(reply=f"收藏文章失败：{result.get('error', '未知错误')}")
            skipped_count = len(result.get("skipped_ids") or [])
            skipped_text = f"，另有 {skipped_count} 篇因重复或缺失被跳过" if skipped_count else ""
            return AgentChatResponse(
                reply=f"已成功收藏 {result['collected_count']} 篇文章到「{result['kb_name']}」{skipped_text}。",
                recommended_actions=["精读这个知识库", "对知识库进行分析"],
                cards=[{
                    "type": "kb_reading",
                    "title": "文章收藏完成",
                    "summary": f"知识库「{result['kb_name']}」新增 {result['collected_count']} 篇文章",
                    "kb_id": result["kb_id"],
                    "actions": [
                        {
                            "label": "精读这个知识库",
                            "action": "read_knowledge_base",
                            "payload": {
                                "knowledge_base_id": result["kb_id"],
                                "knowledge_base_name": result["kb_name"],
                            },
                        },
                        {
                            "label": "对知识库进行分析",
                            "action": "plan_kb_analysis",
                            "payload": {
                                "knowledge_base_id": result["kb_id"],
                                "knowledge_base_name": result["kb_name"],
                            },
                        },
                    ],
                }],
            )

        if action == "generate_report":
            if not user_id:
                return AgentChatResponse(reply="请先登录后再生成报告。")
            kb_id = payload.get("knowledge_base_id") or payload.get("kb_id")
            analysis_goal = payload.get("analysis_goal") or payload.get("goal") or "对知识库中的文章进行综合分析"
            analysis_result_preview_ids = (
                payload.get("analysis_result_preview_ids")
                or payload.get("evidence_ids")
                or []
            )
            result = await generate_report(
                kb_id=kb_id,
                analysis_goal=analysis_goal,
                analysis_result_preview_ids=analysis_result_preview_ids,
                user_id=user_id,
                stream=False,
            )
            if not result.get("success"):
                return AgentChatResponse(reply=f"报告生成失败：{result.get('error', '未知错误')}")
            report_data = result.get("data") or {}
            report_id = report_data.get("report_id")
            preview = report_data.get("report_content", "")
            preview = preview[:500] + "..." if len(preview) > 500 else preview
            return AgentChatResponse(
                reply="报告已生成完成，您可以继续查看或编辑。",
                report_id=str(report_id) if report_id is not None else None,
                recommended_actions=["查看完整报告", "编辑报告内容"],
                cards=[{
                    "type": "report_generated",
                    "title": "报告生成成功",
                    "report_id": report_id,
                    "preview": preview,
                    "document_count": report_data.get("document_count", 0),
                    "overview_count": report_data.get("overview_count", 0),
                }],
            )

        # ── check_analysis_status: 查询分析任务进度 ──
        if action == "check_analysis_status":
            task_id = payload.get("task_id")
            if not task_id:
                return AgentChatResponse(reply="缺少任务 ID，无法查询进度。")
            status = await get_analysis_task_status(task_id)
            if status.get("error"):
                return AgentChatResponse(reply=f"查询失败：{status['error']}")

            task_status = status.get("status", "unknown")
            current_step = status.get("current_step", "")
            progress = status.get("progress", 0)
            completed_algos = status.get("completed_algorithms", [])
            failed_algos = status.get("failed_algorithms", [])

            # 构建状态摘要
            status_text_map = {
                "pending": "任务排队中",
                "running": f"正在执行：{current_step}",
                "completed": "所有算法已完成",
                "failed": "任务执行失败",
                "partial": f"部分完成，{len(failed_algos)} 项失败",
            }
            status_text = status_text_map.get(task_status, f"状态：{task_status}")

            status_card = {
                "type": "analysis_task_status",
                "title": f"综合分析{'已完成' if task_status == 'completed' else '进行中'}",
                "task_id": task_id,
                "status": task_status,
                "current_step": current_step,
                "progress": progress,
                "kb_id": status.get("knowledge_base_id"),
                "kb_name": payload.get("kb_name", ""),
                "algorithms": status.get("algorithms", []),
                "completed_algorithms": completed_algos,
                "failed_algorithms": failed_algos,
                "source": "agent_workspace",
            }

            # actions 根据状态动态生成
            actions = []
            if task_status in ("running", "pending"):
                actions.append({
                    "label": "刷新进度",
                    "action": "check_analysis_status",
                    "payload": {"task_id": task_id, "kb_name": payload.get("kb_name", "")},
                })
            if task_status == "completed":
                actions.append({
                    "label": "查看完整分析",
                    "action": "open_analysis_result",
                    "payload": {"task_id": task_id, "knowledge_base_id": status.get("knowledge_base_id")},
                })
                actions.append({
                    "label": "生成分析摘要",
                    "action": "generate_analysis_overview",
                    "payload": {
                        "task_id": task_id,
                        "knowledge_base_id": status.get("knowledge_base_id"),
                        "kb_name": payload.get("kb_name", ""),
                    },
                })
                actions.append({
                    "label": "基于本次分析生成报告",
                    "action": "prepare_report",
                    "payload": {
                        "task_id": task_id,
                        "knowledge_base_id": status.get("knowledge_base_id"),
                        "kb_name": payload.get("kb_name", ""),
                    },
                })
            if task_status in ("partial", "failed"):
                actions.append({
                    "label": "查看已完成的分析",
                    "action": "open_analysis_result",
                    "payload": {"task_id": task_id, "knowledge_base_id": status.get("knowledge_base_id")},
                })
                actions.append({
                    "label": "重新启动失败的任务",
                    "action": "run_analysis_task",
                    "payload": {
                        "knowledge_base_id": status.get("knowledge_base_id"),
                        "kb_name": payload.get("kb_name", ""),
                        "algorithms": failed_algos,
                        "algorithm_params": {},
                    },
                })
            status_card["actions"] = actions

            return AgentChatResponse(
                reply=status_text,
                analysis_result_id=task_id,
                cards=[status_card],
            )

        # ── generate_analysis_overview: 分析完成后生成 LLM 摘要 ──
        if action == "generate_analysis_overview":
            task_id = payload.get("task_id")
            if not task_id:
                return AgentChatResponse(reply="缺少任务 ID，无法生成摘要。")
            overview_result = await generate_analysis_overview(
                task_id=task_id,
                user_id=user_id or 1,
            )
            if not overview_result.get("success"):
                return AgentChatResponse(reply=f"生成摘要失败：{overview_result.get('error', '未知错误')}")

            data = overview_result.get("data") or {}
            llm_analysis = data.get("llm_analysis") or {}
            algorithm_results = data.get("algorithm_results") or {}

            summary_card = {
                "type": "analysis_summary",
                "title": "分析摘要",
                "task_id": task_id,
                "knowledge_base_id": data.get("knowledge_base_id"),
                "kb_name": payload.get("kb_name", ""),
                "overview": llm_analysis.get("overview", ""),
                "key_findings": llm_analysis.get("key_findings", ""),
                "algorithm_insights": llm_analysis.get("algorithm_insights", ""),
                "algorithms": list(algorithm_results.keys()),
                "source": "agent_workspace",
                "actions": [
                    {
                        "label": "查看完整分析",
                        "action": "open_analysis_result",
                        "payload": {"task_id": task_id, "knowledge_base_id": data.get("knowledge_base_id")},
                    },
                    {
                        "label": "基于本次分析生成报告",
                        "action": "prepare_report",
                        "payload": {
                            "task_id": task_id,
                            "knowledge_base_id": data.get("knowledge_base_id"),
                            "kb_name": payload.get("kb_name", ""),
                        },
                    },
                ],
            }
            return AgentChatResponse(
                reply=llm_analysis.get("overview", "摘要生成完成。"),
                cards=[summary_card],
            )

        # ── prepare_report: 从分析结果准备报告（返回 report_task_draft 卡片） ──
        if action == "prepare_report":
            task_id = payload.get("task_id")
            kb_id = payload.get("knowledge_base_id") or payload.get("kb_id")
            kb_name = payload.get("kb_name", "")
            # 获取任务信息以组装报告参数
            if task_id:
                status = await get_analysis_task_status(task_id)
                if status.get("error"):
                    return AgentChatResponse(reply=f"获取分析结果失败：{status['error']}")
                kb_id = kb_id or status.get("knowledge_base_id")
                # 从子任务结果中提取概览 ID
                overview_ids = []
                subtasks = status.get("subtasks") or []
                for st in subtasks:
                    result_id = st.get("result_id")
                    if result_id:
                        overview_ids.append(str(result_id))
                analysis_goal = payload.get("analysis_goal") or "对知识库中的文章进行综合分析"
            else:
                overview_ids = payload.get("analysis_result_preview_ids") or []
                analysis_goal = payload.get("analysis_goal") or "对知识库中的文章进行综合分析"

            if not kb_id:
                return AgentChatResponse(reply="缺少知识库信息，无法准备报告。")

            report_card = {
                "type": "report_task_draft",
                "title": "报告生成准备完成",
                "knowledge_base_id": kb_id,
                "analysis_goal": analysis_goal,
                "analysis_result_preview_ids": overview_ids,
                "evidence_count": len(overview_ids),
                "source": "agent_workspace",
                "actions": [
                    {
                        "label": "在工作台直接生成",
                        "action": "generate_report",
                        "payload": {
                            "knowledge_base_id": kb_id,
                            "kb_name": kb_name,
                            "analysis_goal": analysis_goal,
                            "analysis_result_preview_ids": overview_ids,
                        },
                    },
                    {
                        "label": "去报告页继续生成",
                        "action": "open_report_builder",
                        "payload": {
                            "knowledge_base_id": kb_id,
                            "kb_name": kb_name,
                            "analysis_goal": analysis_goal,
                            "analysis_result_preview_ids": overview_ids,
                        },
                    },
                ],
            }
            return AgentChatResponse(
                reply=f"已从分析结果中提取 {len(overview_ids)} 项分析证据，准备好生成研究报告。",
                cards=[report_card],
                needs_confirmation=True,
                confirmation={
                    "action": "generate_report",
                    "title": "确认生成研究报告",
                    "description": f"基于知识库 {kb_id} 和 {len(overview_ids)} 项分析证据生成报告。",
                    "payload": {
                        "knowledge_base_id": kb_id,
                        "kb_name": kb_name,
                        "analysis_goal": analysis_goal,
                        "analysis_result_preview_ids": overview_ids,
                    },
                },
            )

        return AgentChatResponse(reply=f"操作 {action} 已执行完成。")

    except Exception as e:
        logger.error(f"Agent confirm error: {e}", exc_info=True)
        return AgentChatResponse(
            reply=f"执行确认操作时遇到问题：{str(e)}",
            error=str(e),
        )


# ===== WebSocket 接口 =====

@router.websocket("/ws/chat")
async def agent_websocket(websocket: WebSocket):
    """
    Agent WebSocket 接口
    支持流式输出、实时交互、多轮会话（conversation_id）
    """
    await websocket.accept()
    logger.info("Agent WebSocket connected")

    try:
        while True:
            data = await websocket.receive_json()
            message = data.get("message", "")
            page_context = data.get("page_context", "home")
            context_payload = data.get("context_payload")
            conversation_id = data.get("conversation_id") or str(__import__("uuid").uuid4())

            logger.info(f"WS message: {message[:50]}, page={page_context}, conv={conversation_id[:8]}")

            # 恢复历史会话状态
            history_messages = _load_conversation_messages(conversation_id)
            stored_state = _load_conversation_state(conversation_id)

            # 发送处理中状态
            await websocket.send_json({
                "type": "progress",
                "data": {"status": "processing", "message": "正在理解您的问题..."},
            })

            # 创建初始状态（合并历史）
            initial_state = create_initial_state(
                message=message,
                page_context=page_context,
                context_payload=context_payload or {},
            )
            if history_messages:
                initial_state["messages"] = history_messages + initial_state["messages"]
            for key, val in stored_state.items():
                if key in {"intent", "page_context", "context_payload"} or val is None:
                    continue
                if key == "messages":
                    continue
                initial_state[key] = val

            # 执行 Agent 图（异步）
            graph = get_agent_graph()
            result = await graph.ainvoke(initial_state)

            # 保存会话状态（支持多轮）
            _save_conversation_state(conversation_id, result)

            # 提取结果
            final_message = result["messages"][-1].content if result.get("messages") else "抱歉，没有生成回复"

            # 发送最终结果（补齐所有前端依赖字段）
            await websocket.send_json({
                "type": "complete",
                "data": {
                    "reply": final_message,
                    "intent": result.get("intent"),
                    "cards": result.get("cards"),
                    "recommended_actions": result.get("recommended_actions"),
                    "needs_confirmation": result.get("needs_confirmation"),
                    "confirmation": result.get("confirmation"),
                    "search_results": result.get("search_results"),
                    "analysis_result_id": result.get("analysis_result_id"),
                    "report_id": result.get("report_id"),
                    "workflow_plan": result.get("workflow_plan"),
                    "workflow_step": result.get("workflow_step"),
                    "report_handoff": result.get("report_handoff"),
                    "analysis_handoff": result.get("analysis_handoff"),
                    "conversation_id": conversation_id,
                    "translation": result.get("translation"),
                    "knowledge_base_reading": result.get("knowledge_base_reading"),
                    "compare_result": result.get("compare_result"),
                    "error": result.get("error"),
                },
            })

    except WebSocketDisconnect:
        logger.info("Agent WebSocket disconnected")
    except Exception as e:
        logger.error(f"Agent WebSocket error: {e}", exc_info=True)
        try:
            await websocket.send_json({
                "type": "error",
                "data": {"message": str(e)},
            })
        except:
            pass
