"""
知识库增强自由问答节点
当用户已经选中知识库且只是围绕材料自由提问时，默认走这里。
"""

import logging

from langchain_core.messages import AIMessage

from ..state import AgentState
from ..tools.kb_tools import rag_answer_for_kb, read_knowledge_base_summary

logger = logging.getLogger(__name__)


def _format_grounded_reply(
    kb_name: str,
    question: str,
    answer: str,
    core_points: list[str],
    controversies: list[str],
    next_steps: list[str],
) -> str:
    """将知识库问答结果整理成更自然的文本回复。"""
    normalized_answer = (answer or "").strip()
    response_parts: list[str] = []

    if normalized_answer:
      response_parts.append(normalized_answer)
    else:
      response_parts.append(f"我已经基于知识库「{kb_name}」整理了与你问题相关的内容。")

    if any(keyword in question for keyword in ["研究建议", "研究价值", "选题", "研究方向", "怎么研究"]):
        suggestions = next_steps[:3]
        if suggestions:
            response_parts.append("如果你想把这批材料真正转成研究动作，我更建议优先从这几个方向入手：")
            response_parts.extend([f"{idx + 1}. {item}" for idx, item in enumerate(suggestions)])

    if core_points:
        response_parts.append("当前材料里最值得继续追问的核心线索是：" + "；".join(core_points[:3]))

    if controversies:
        response_parts.append("如果继续往下做，建议优先围绕这些争议点深挖：" + "；".join(controversies[:2]))

    return "\n\n".join(response_parts)


async def kb_grounded_chat_agent(state: AgentState) -> AgentState:
    context_payload = state.get("context_payload") or {}
    kb_id = state.get("knowledge_base_id") or context_payload.get("knowledge_base_id")
    kb_name = state.get("knowledge_base_name") or context_payload.get("knowledge_base_name") or ""
    article_ids = state.get("knowledge_article_ids") or state.get("selected_article_ids") or []
    messages = state.get("messages", [])

    if not kb_id:
        return {
            **state,
            "messages": [AIMessage(content="当前还没有选中知识库，请先选择一个知识库再继续提问。")],
            "recommended_actions": ["选择一个知识库", "先去找资料"],
        }

    user_input = ""
    if messages:
        last_msg = messages[-1]
        user_input = last_msg.content if hasattr(last_msg, "content") else str(last_msg)

    kb_summary = await read_knowledge_base_summary(kb_id)
    kb_display_name = kb_name or kb_summary.get("kb_name") or f"知识库#{kb_id}"

    qa_result = await rag_answer_for_kb(kb_id, user_input, article_ids=article_ids or None)
    structured_summary = kb_summary.get("structured_summary", {})
    core_points = qa_result.get("core_points") or structured_summary.get("core_points", [])
    controversies = qa_result.get("controversies") or structured_summary.get("controversies", [])
    next_steps = structured_summary.get("next_steps", [])
    evidence = qa_result.get("evidence", [])

    reply = _format_grounded_reply(
        kb_name=kb_display_name,
        question=user_input,
        answer=qa_result.get("answer", ""),
        core_points=core_points,
        controversies=controversies,
        next_steps=next_steps,
    )

    items = [
        *[
            {"title": f"核心线索 {idx + 1}", "summary": point}
            for idx, point in enumerate(core_points[:3])
        ],
        *[
            {"title": f"争议点 {idx + 1}", "summary": point}
            for idx, point in enumerate(controversies[:2])
        ],
        *[
            {"title": f"研究建议 {idx + 1}", "summary": point}
            for idx, point in enumerate(next_steps[:3])
        ],
        *[
            {
                "title": item.get("title", f"依据 {idx + 1}"),
                "summary": f"{item.get('quote', '')} {item.get('reason', '')}".strip(),
            }
            for idx, item in enumerate(evidence[:2])
        ],
    ]

    return {
        **state,
        "intent": "kb_chat",
        "knowledge_base_id": kb_id,
        "knowledge_base_name": kb_display_name,
        "knowledge_evidence": evidence,
        "messages": [AIMessage(content=reply)],
        "recommended_actions": ["继续追问这个知识库", "推荐分析方法", "生成报告提纲"],
        "cards": [
            {
                "type": "kb_grounded_answer",
                "title": f"{kb_display_name} 问答结果",
                "summary": f"基于知识库 {kb_summary.get('article_count', 0)} 篇材料生成的回答。",
                "knowledge_base_id": kb_id,
                "knowledge_base_name": kb_display_name,
                "items": items,
            }
        ] if items else [],
    }
