"""
报告生成节点 - Report Agent
使用真实 ReportService 生成报告
工作台接入方案：返回 report_task_draft 确认卡。
"""

import logging
from langchain_core.messages import AIMessage
from ..state import AgentState

logger = logging.getLogger(__name__)


async def report_agent(state: AgentState) -> AgentState:
    """
    报告生成 Agent
    - 工作台上下文：返回 report_task_draft 确认卡（含知识库、目标、证据信息）
    - 报告页上下文：返回 report 卡片 + needs_confirmation
    """
    kb_id = state.get("knowledge_base_id") or (
        state.get("context_payload", {}).get("knowledge_base_id") if state.get("context_payload") else None
    )
    kb_name = state.get("knowledge_base_name") or ""
    analysis_goal = state.get("analysis_goal") or "对知识库中的文章进行综合分析"
    analysis_result_preview_ids = state.get("analysis_result_preview_ids", [])
    # 如果会话中有分析任务结果，自动提取概览 ID 作为报告证据
    analysis_task_id = state.get("analysis_task_id")

    if not kb_id:
        return {
            **state,
            "messages": [AIMessage(content="请先选择一个知识库，然后再生成报告。")],
            "recommended_actions": ["选择知识库", "查看知识库列表"],
        }

    # 尝试获取知识库名称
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

    # 如果有分析任务但没提取概览 ID，尝试从任务中获取
    if analysis_task_id and not analysis_result_preview_ids:
        try:
            from ..tools.analysis_tools import get_analysis_task_status
            status = await get_analysis_task_status(analysis_task_id)
            if not status.get("error"):
                for st in status.get("subtasks") or []:
                    result_id = st.get("result_id")
                    if result_id:
                        analysis_result_preview_ids.append(str(result_id))
        except Exception as e:
            logger.warning(f"从分析任务提取概览ID失败: {e}")

    evidence_count = len(analysis_result_preview_ids or [])

    # ── 工作台上下文：返回 report_task_draft 确认卡 ──
    if state.get("page_context") == "home":
        report_card = {
            "type": "report_task_draft",
            "title": "报告生成准备完成",
            "knowledge_base_id": kb_id,
            "kb_name": kb_name,
            "analysis_goal": analysis_goal,
            "analysis_result_preview_ids": analysis_result_preview_ids or [],
            "evidence_count": evidence_count,
            "source": "agent_workspace",
        }

        # 动态生成消息
        msg_parts = [f"已为您准备好报告生成参数："]
        msg_parts.append(f"- **知识库**: {kb_name or kb_id}")
        msg_parts.append(f"- **分析目标**: {analysis_goal}")
        if evidence_count > 0:
            msg_parts.append(f"- **关联分析证据**: {evidence_count} 项")
        else:
            msg_parts.append(f"- **关联分析证据**: 暂无（将基于知识库文章直接生成）")

        handoff_payload = {
            "knowledge_base_id": kb_id,
            "kb_name": kb_name,
            "analysis_goal": analysis_goal,
            "analysis_result_preview_ids": analysis_result_preview_ids or [],
        }

        actions = [
            {
                "label": "在工作台直接生成",
                "action": "generate_report",
                "payload": handoff_payload,
            },
            {
                "label": "去报告页继续生成",
                "action": "open_report_builder",
                "payload": handoff_payload,
            },
        ]
        if evidence_count == 0:
            actions.append({
                "label": "先做分析再生成报告",
                "action": "plan_kb_analysis",
                "payload": {
                    "knowledge_base_id": kb_id,
                    "knowledge_base_name": kb_name,
                },
            })
        report_card["actions"] = actions

        return {
            **state,
            "report_handoff": handoff_payload,
            "messages": [AIMessage(content="\n".join(msg_parts))],
            "recommended_actions": [
                "在工作台直接生成",
                "去报告页继续生成",
                "先补充分析证据",
            ],
            "cards": [report_card],
            "needs_confirmation": True,
            "confirmation": {
                "action": "generate_report",
                "title": "确认生成研究报告",
                "description": f"基于知识库「{kb_name or kb_id}」和 {evidence_count} 项分析证据生成报告。",
                "payload": handoff_payload,
            },
        }

    # ── 报告页上下文：返回 report 确认卡 ──
    logger.info(f"准备生成报告: kb_id={kb_id}, goal={analysis_goal[:50]}...")

    result_text = (
        f"已为您准备生成研究报告。\n\n"
        f"**知识库ID**: {kb_id}\n"
        f"**分析目标**: {analysis_goal}\n"
        f"**关联证据数**: {evidence_count}\n\n"
        f"确认后将调用真实报告生成服务。"
    )

    return {
        **state,
        "messages": [AIMessage(content=result_text)],
        "recommended_actions": [
            "确认生成报告",
            "修改研究目标",
            "补充关联证据",
        ],
        "cards": [
            {
                "type": "report",
                "title": "报告待生成",
                "summary": f"将基于知识库 {kb_id} 生成研究报告",
                "knowledge_base_id": kb_id,
                "kb_name": kb_name,
                "analysis_goal": analysis_goal,
                "analysis_result_preview_ids": analysis_result_preview_ids,
                "evidence_count": evidence_count,
                "actions": [
                    {
                        "label": "确认生成",
                        "action": "generate_report",
                        "payload": {
                            "knowledge_base_id": kb_id,
                            "kb_name": kb_name,
                            "analysis_goal": analysis_goal,
                            "analysis_result_preview_ids": analysis_result_preview_ids,
                        },
                    }
                ],
            }
        ],
        "needs_confirmation": True,
        "confirmation": {
            "action": "generate_report",
            "title": "确认生成报告",
            "description": "将基于当前知识库和研究目标生成真实报告。",
            "payload": {
                "knowledge_base_id": kb_id,
                "kb_name": kb_name,
                "analysis_goal": analysis_goal,
                "analysis_result_preview_ids": analysis_result_preview_ids,
            },
        },
    }
