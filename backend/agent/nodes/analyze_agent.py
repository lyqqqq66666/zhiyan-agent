"""
数据分析节点
支持分析规划、综合分析建议和确认执行。
工作台接入方案：返回 analysis_task_draft / analysis_task_status 卡片。
"""

import logging

from langchain_core.messages import AIMessage

from ..state import AgentState
from ..tools.kb_tools import list_knowledge_bases
from ..tools.analysis_tools import ALGORITHM_INFO, get_algorithm_recommendations, plan_analysis_for_kb

logger = logging.getLogger(__name__)


def _build_kb_analysis_cards(kbs):
    cards = []
    for kb in kbs:
        kb_id = kb.get("id")
        kb_name = kb.get("name") or f"知识库#{kb_id}"
        article_count = kb.get("article_count", 0)
        cards.append(
            {
                "type": "kb_option",
                "title": kb_name,
                "summary": f"包含 {article_count} 篇文章",
                "items": [
                    {
                        "title": "分析准备情况",
                        "summary": kb.get("description") or f"当前共有 {article_count} 篇文章，可据此推荐分析方法。",
                    }
                ],
                "kb_id": kb_id,
                "knowledge_base_id": kb_id,
                "actions": [
                    {
                        "label": "分析这个知识库",
                        "action": "plan_kb_analysis",
                        "payload": {"knowledge_base_id": kb_id, "knowledge_base_name": kb_name},
                    },
                    {
                        "label": "先精读这个知识库",
                        "action": "read_knowledge_base",
                        "payload": {"knowledge_base_id": kb_id, "knowledge_base_name": kb_name},
                    },
                ],
            }
        )
    return cards


async def analyze_agent(state: AgentState) -> AgentState:
    user_id = (state.get("context_payload") or {}).get("user_id", 1)
    kb_id = state.get("knowledge_base_id") or (
        state.get("context_payload", {}).get("knowledge_base_id") if state.get("context_payload") else None
    )
    kb_name = state.get("knowledge_base_name") or ""
    analysis_type = state.get("analysis_type")
    analysis_mode = state.get("analysis_mode") or "plan"
    analysis_algorithms = state.get("analysis_algorithms")  # 工作台批量模式
    messages = state.get("messages", [])
    user_input = ""
    if messages:
        last_msg = messages[-1]
        user_input = last_msg.content if hasattr(last_msg, "content") else str(last_msg)

    # ── 分支 1: 无 kb_id → 列出知识库 ──
    if not kb_id:
        kbs = await list_knowledge_bases(user_id=user_id)
        if not kbs:
            return {
                **state,
                "analysis_mode": "plan",
                "messages": [AIMessage(content="当前还没有可分析的知识库，请先收藏文章或创建知识库。")],
                "recommended_actions": ["先去找资料", "创建新知识库"],
            }
        return {
            **state,
            "analysis_mode": "plan",
            "messages": [AIMessage(content="先选一个知识库，我再基于其中的材料给你推荐具体分析方法和参数。")],
            "recommended_actions": ["选择一个知识库分析", "先精读一个知识库"],
            "cards": _build_kb_analysis_cards(kbs),
        }

    # ── 分支 2: 工作台批量分析模式 ──
    # 当上一轮对话已经选好多个算法（analysis_algorithms 非空），
    # 或者用户说"开始分析"/"启动分析"等确认性话术时，返回确认卡
    if analysis_algorithms and analysis_mode != "plan":
        algo_names = [ALGORITHM_INFO.get(a, {}).get("name", a) for a in analysis_algorithms]
        confirm_card = {
            "type": "analysis_task_draft",
            "title": "分析任务确认",
            "summary": f"即将对知识库「{kb_name or kb_id}」启动 {len(algo_names)} 项分析：{'、'.join(algo_names)}",
            "knowledge_base_id": kb_id,
            "knowledge_base_name": kb_name,
            "algorithms": analysis_algorithms,
            "algorithm_params": state.get("analysis_params") or {},
            "source": "agent_workspace",
        }
        return {
            **state,
            "analysis_mode": "run",
            "messages": [AIMessage(content=confirm_card["summary"] + "。确认后将创建综合分析任务。")],
            "cards": [confirm_card],
            "needs_confirmation": True,
            "confirmation": {
                "action": "run_analysis_task",
                "title": "确认启动综合分析",
                "description": confirm_card["summary"],
                "payload": {
                    "knowledge_base_id": kb_id,
                    "knowledge_base_name": kb_name,
                    "algorithms": analysis_algorithms,
                    "algorithm_params": state.get("analysis_params") or {},
                },
            },
        }

    # ── 分支 3: plan 模式 → 返回分析参数确认卡 (analysis_task_draft) ──
    if not analysis_type or analysis_mode == "plan":
        recommendations = plan_analysis_for_kb(kb_id, research_goal=state.get("analysis_goal") or user_input)
        rec_algos = recommendations.get("recommended_algorithms", [])
        rec_params = recommendations.get("recommended_params", {})
        # 获取知识库名称
        if not kb_name:
            try:
                from config.database import SessionLocal
                from models.models import KnowledgeBase
                db = SessionLocal()
                try:
                    kb_obj = db.query(KnowledgeBase).filter(KnowledgeBase.id == kb_id).first()
                    if kb_obj:
                        kb_name = kb_obj.name or ""
                finally:
                    db.close()
            except Exception:
                pass

        draft_card = {
            "type": "analysis_task_draft",
            "title": "分析方案建议",
            "summary": recommendations["message"],
            "knowledge_base_id": kb_id,
            "knowledge_base_name": kb_name,
            "algorithms": rec_algos,
            "algorithm_params": rec_params,
            "source": "agent_workspace",
            "recommendations": recommendations.get("recommendations", []),
        }

        # actions 按方案定义
        actions = [
            {
                "label": "开始生成分析",
                "action": "run_analysis_task",
                "payload": {
                    "knowledge_base_id": kb_id,
                    "knowledge_base_name": kb_name,
                    "algorithms": rec_algos,
                    "algorithm_params": rec_params,
                },
            },
            {
                "label": "只做 K-Means 聚类",
                "action": "run_analysis_task",
                "payload": {
                    "knowledge_base_id": kb_id,
                    "knowledge_base_name": kb_name,
                    "algorithms": ["kmeans"],
                    "algorithm_params": rec_params.get("kmeans", {}),
                },
            },
        ]
        # 如果推荐中包含网络分析，加一个"只做网络分析"选项
        if "network" in rec_algos:
            actions.append({
                "label": "只做社会网络分析",
                "action": "run_analysis_task",
                "payload": {
                    "knowledge_base_id": kb_id,
                    "knowledge_base_name": kb_name,
                    "algorithms": ["network"],
                    "algorithm_params": {},
                },
            })
        actions.append({
            "label": "去完整分析页调整",
            "action": "open_analysis_builder",
            "payload": {
                "knowledge_base_id": kb_id,
                "knowledge_base_name": kb_name,
                "algorithms": rec_algos,
                "algorithm_params": rec_params,
            },
        })
        draft_card["actions"] = actions

        return {
            **state,
            "analysis_mode": "plan",
            "analysis_candidates": recommendations["recommendations"],
            "analysis_algorithms": rec_algos,
            "analysis_handoff": {
                "knowledge_base_id": kb_id,
                "algorithms": rec_algos,
                "recommended_params": rec_params,
            },
            "messages": [AIMessage(content=recommendations["message"])],
            "recommended_actions": [
                "启动综合分析",
                "只做聚类分析",
                "去报告页整理结论",
            ],
            "cards": [draft_card],
            "needs_confirmation": True,
            "confirmation": {
                "action": "run_analysis_task",
                "title": "确认启动综合分析",
                "description": f"即将对知识库「{kb_name or kb_id}」启动 {len(rec_algos)} 项分析。",
                "payload": {
                    "knowledge_base_id": kb_id,
                    "knowledge_base_name": kb_name,
                    "algorithms": rec_algos,
                    "algorithm_params": rec_params,
                },
            },
        }

    # ── 分支 4: 单算法确认启动 ──
    algo_info = ALGORITHM_INFO.get(analysis_type, {"name": analysis_type, "desc": ""})
    recommended_params = {}
    recommendations = get_algorithm_recommendations(kb_id)
    if analysis_type in (recommendations.get("recommended_params") or {}):
        recommended_params = recommendations["recommended_params"][analysis_type]

    result_text = (
        f"已为您准备启动 {algo_info['name']}。\n\n"
        f"知识库ID: {kb_id}\n"
        f"算法说明: {algo_info.get('desc', '暂无说明')}\n"
        f"推荐参数: {recommended_params or '默认参数'}\n\n"
        f"确认后将创建真实分析任务。"
    )

    return {
        **state,
        "analysis_mode": "run",
        "messages": [AIMessage(content=result_text)],
        "recommended_actions": [
            "确认启动分析",
            "更换分析方法",
            "去报告页整理结论",
        ],
        "cards": [
            {
                "type": "analysis_task_draft",
                "title": f"{algo_info['name']}待启动",
                "summary": algo_info.get("desc", ""),
                "knowledge_base_id": kb_id,
                "knowledge_base_name": kb_name,
                "algorithms": [analysis_type],
                "algorithm_params": {analysis_type: recommended_params} if recommended_params else {},
                "source": "agent_workspace",
                "recommendations": [
                    {
                        "key": analysis_type,
                        "name": algo_info["name"],
                        "desc": algo_info.get("desc", ""),
                        "params": recommended_params,
                        "reason": "已结合当前材料默认推荐参数。",
                        "recommended": True,
                    }
                ],
                "actions": [
                    {
                        "label": "确认启动",
                        "action": "run_analysis_task",
                        "payload": {
                            "knowledge_base_id": kb_id,
                            "knowledge_base_name": kb_name,
                            "algorithms": [analysis_type],
                            "algorithm_params": {analysis_type: recommended_params} if recommended_params else {},
                        },
                    }
                ],
            }
        ],
        "needs_confirmation": True,
        "confirmation": {
            "action": "run_analysis_task",
            "title": "确认启动分析",
            "description": f"即将对知识库 {kb_id} 启动 {algo_info['name']}。",
            "payload": {
                "knowledge_base_id": kb_id,
                "knowledge_base_name": kb_name,
                "algorithms": [analysis_type],
                "algorithm_params": {analysis_type: recommended_params} if recommended_params else {},
            },
        },
    }
