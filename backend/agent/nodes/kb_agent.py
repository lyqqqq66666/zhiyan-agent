"""
知识库管理节点
支持知识库摘要、文章解释、多文比较、主题扩展、收藏与创建。
"""

import logging

from langchain_core.messages import AIMessage

from ..state import AgentState
from ..tools.kb_tools import (
    collect_articles_to_kb,
    compare_kb_articles,
    explain_kb_articles,
    expand_kb_topic,
    list_knowledge_bases,
    rag_answer_for_kb,
    read_knowledge_base_summary,
)

logger = logging.getLogger(__name__)


def _normalize_kb_name(name: str | None) -> str:
    if not name:
        return ""
    normalized = " ".join(str(name).split())
    while normalized.endswith("精读结果"):
        normalized = normalized[:-4].strip()
    return normalized


def _build_kb_selection_cards(kbs, purpose: str):
    cards = []
    for kb in kbs:
        kb_id = kb.get("id")
        kb_name = kb.get("name") or f"知识库#{kb_id}"
        article_count = kb.get("article_count", 0)
        primary_action = "read_knowledge_base" if purpose == "read" else "plan_kb_analysis"
        primary_label = "精读这个知识库" if purpose == "read" else "分析这个知识库"
        cards.append(
            {
                "type": "kb_option",
                "title": kb_name,
                "summary": f"包含 {article_count} 篇文章",
                "items": [
                    {
                        "title": "知识库概况",
                        "summary": kb.get("description") or f"当前共有 {article_count} 篇文章可用于后续研究。",
                    }
                ],
                "kb_id": kb_id,
                "knowledge_base_id": kb_id,
                "actions": [
                    {
                        "label": primary_label,
                        "action": primary_action,
                        "payload": {"knowledge_base_id": kb_id, "knowledge_base_name": kb_name},
                    },
                    {
                        "label": "推荐分析方法",
                        "action": "plan_kb_analysis",
                        "payload": {"knowledge_base_id": kb_id, "knowledge_base_name": kb_name},
                    },
                ],
            }
        )
    return cards


def _detect_sub_intent(user_input: str, state: AgentState) -> str:
    if state.get("knowledge_sub_intent"):
        return state["knowledge_sub_intent"]
    if "收藏" in user_input:
        return "collect"
    if any(keyword in user_input for keyword in ["比较", "对比", "异同", "分歧"]):
        return "compare"
    if any(keyword in user_input for keyword in ["延伸", "扩展", "补充", "相关主题", "再找"]):
        return "topic_expand"
    if any(keyword in user_input for keyword in ["解释", "解读", "怎么看", "是什么意思", "证据"]):
        return "article_explain"
    if any(keyword in user_input for keyword in ["精读", "总结", "争议点", "核心观点"]):
        return "read"
    if any(keyword in user_input for keyword in ["上传", "添加"]):
        return "upload"
    if state.get("knowledge_base_name") or "创建" in user_input:
        return "create"
    return "list"


def _is_generic_kb_read_request(user_input: str, article_ids) -> bool:
    """通用型知识库精读请求优先走轻量摘要链路，减少一次额外 LLM 调用。"""
    if article_ids:
        return False
    normalized = (user_input or "").strip()
    if not normalized:
        return True

    generic_patterns = [
        "解读一下", "解读当前知识库", "解读这个知识库", "总结一下",
        "精读一下", "梳理一下", "概括一下", "看看这个知识库",
    ]
    if any(pattern in normalized for pattern in generic_patterns):
        return True

    return len(normalized) <= 24 and any(
        keyword in normalized
        for keyword in ["解读", "精读", "总结", "梳理", "概括", "归纳", "争议", "核心观点"]
    )


async def kb_agent(state: AgentState) -> AgentState:
    user_id = (state.get("context_payload") or {}).get("user_id", 1)
    kb_id = state.get("knowledge_base_id") or (
        state.get("context_payload", {}).get("knowledge_base_id") if state.get("context_payload") else None
    )
    kb_name = _normalize_kb_name(state.get("knowledge_base_name"))
    article_ids = state.get("knowledge_article_ids") or state.get("selected_article_ids") or []
    messages = state.get("messages", [])

    user_input = ""
    if messages:
        last_msg = messages[-1]
        user_input = last_msg.content if hasattr(last_msg, "content") else str(last_msg)

    sub_intent = _detect_sub_intent(user_input, state)

    if sub_intent == "create":
        new_kb_name = kb_name or "新建知识库"
        return {
            **state,
            "knowledge_sub_intent": "create",
            "messages": [AIMessage(content=f"即将创建知识库「{new_kb_name}」，请确认是否继续。")],
            "needs_confirmation": True,
            "confirmation": {
                "action": "create_kb",
                "title": "确认创建知识库",
                "description": f"即将创建知识库「{new_kb_name}」。",
                "payload": {"kb_name": new_kb_name},
            },
        }

    if sub_intent == "upload":
        return {
            **state,
            "knowledge_sub_intent": "upload",
            "messages": [AIMessage(content="请上传您的文件（支持 PDF、Word、TXT）。上传后我会继续整理到知识库。")],
            "recommended_actions": ["上传PDF", "上传Word文档", "上传TXT文件"],
        }

    if sub_intent == "collect":
        if not state.get("selected_article_ids"):
            return {
                **state,
                "messages": [AIMessage(content="请先选择要收藏的文章。")],
            }
        return {
            **state,
            "knowledge_sub_intent": "collect",
            "messages": [AIMessage(content=f"即将收藏 {len(state.get('selected_article_ids') or [])} 篇文章到知识库，请确认是否继续。")],
            "needs_confirmation": True,
            "confirmation": {
                "action": "collect_articles",
                "title": "确认收藏文章",
                "description": f"即将将 {len(state.get('selected_article_ids') or [])} 篇文章收藏到知识库。",
                "payload": {
                    "article_ids": state.get("selected_article_ids", []),
                    "knowledge_base_id": kb_id,
                },
            },
        }

    if sub_intent == "read":
        if not kb_id:
            kbs = await list_knowledge_bases(user_id=user_id)
            if not kbs:
                return {
                    **state,
                    "knowledge_sub_intent": "list",
                    "messages": [AIMessage(content="当前还没有可精读的知识库，请先创建一个或先收藏文章。")],
                    "recommended_actions": ["创建新知识库", "先去找资料"],
                }
            return {
                **state,
                "knowledge_sub_intent": "list",
                "messages": [AIMessage(content="我先把可精读的知识库列出来，你可以直接选择一个继续。")],
                "recommended_actions": ["选择一个知识库精读", "推荐分析方法"],
                "cards": _build_kb_selection_cards(kbs, purpose="read"),
            }

        kb_summary = await read_knowledge_base_summary(kb_id)
        if "error" in kb_summary:
            return {**state, "messages": [AIMessage(content=f"精读失败：{kb_summary['error']}")]}

        kb_display_name = kb_name or _normalize_kb_name(kb_summary.get("kb_name")) or f"知识库#{kb_id}"
        structured_summary = kb_summary.get("structured_summary", {})
        use_summary_only = _is_generic_kb_read_request(user_input, article_ids)

        explain_result = {
            "summary": "",
            "core_points": [],
            "controversies": [],
            "evidence": [],
        }
        if not use_summary_only:
            explain_result = await explain_kb_articles(
                kb_id,
                user_input or "请总结这个知识库的核心观点、主要争议点和可继续研究的方向。",
                article_ids=article_ids or None,
            )

        core_points = structured_summary.get("core_points", []) or explain_result.get("core_points", [])
        controversies = structured_summary.get("controversies", []) or explain_result.get("controversies", [])
        next_steps = structured_summary.get("next_steps", [])
        evidence = [] if use_summary_only else explain_result.get("evidence", [])
        article_titles = kb_summary.get("titles", [])[:4]
        title_like_points = bool(core_points) and all(point in article_titles for point in core_points[: len(article_titles)])
        if title_like_points and not controversies and not evidence:
            core_points = []

        items = [
            *[
                {"title": f"核心观点 {idx + 1}", "summary": point}
                for idx, point in enumerate(core_points)
            ],
            *[
                {"title": f"争议点 {idx + 1}", "summary": point}
                for idx, point in enumerate(controversies)
            ],
            *[
                {"title": f"下一步建议 {idx + 1}", "summary": point}
                for idx, point in enumerate(next_steps[:3])
            ],
            *[
                {
                    "title": item.get("title", f"证据 {idx + 1}"),
                    "summary": f"{item.get('quote', '')} {item.get('reason', '')}".strip(),
                }
                for idx, item in enumerate(evidence[:3])
            ],
        ]
        if not core_points and not controversies:
            items.extend(
                [
                    {"title": f"文章线索 {idx + 1}", "summary": title}
                    for idx, title in enumerate(article_titles)
                ]
            )
        summary_parts = [f"知识库包含 {kb_summary.get('article_count', 0)} 篇文章"]
        if core_points:
            summary_parts.append(f"提炼出 {len(core_points)} 条核心观点")
        if controversies:
            summary_parts.append(f"{len(controversies)} 个主要争议点")
        if next_steps:
            summary_parts.append(f"{len(next_steps)} 条下一步建议")
        if not core_points and not controversies:
            summary_parts.append("暂未稳定抽出结构化观点，已先列出文章线索，建议继续点“比较其中几篇文章”或补充更多材料")

        return {
            **state,
            "knowledge_sub_intent": "read",
            "knowledge_base_name": kb_display_name,
            "knowledge_evidence": evidence,
            "messages": [
                AIMessage(
                    content=(
                        explain_result.get("summary")
                        or (kb_summary.get("summary") if use_summary_only else "")
                        or f"我已经为你精读了「{kb_display_name}」，下面给出核心观点、争议点和可继续追问的线索。"
                    )
                )
            ],
            "recommended_actions": ["比较其中几篇文章", "推荐分析方法", "生成报告提纲"],
            "cards": [
                {
                    "type": "kb_reading",
                    "title": f"{kb_display_name} 精读结果",
                    "summary": "；".join(summary_parts),
                    "items": items,
                    "actions": [
                        {
                            "label": "推荐分析方法",
                            "action": "plan_kb_analysis",
                            "payload": {"knowledge_base_id": kb_id, "knowledge_base_name": kb_display_name},
                        },
                        {
                            "label": "继续梳理研究空白",
                            "action": "quick_send",
                            "payload": {
                                "message": f"请继续基于知识库「{kb_display_name}」梳理研究空白、值得追问的问题和下一步选题建议。",
                                "context_payload": {
                                    "knowledge_base_id": kb_id,
                                    "knowledge_base_name": kb_display_name,
                                    "knowledge_sub_intent": "read",
                                },
                            },
                        },
                    ],
                }
            ],
        }

    if sub_intent == "article_explain":
        if not kb_id:
            return {**state, "messages": [AIMessage(content="请先选择知识库，再解释其中的文章。")]}
        explain_result = await explain_kb_articles(kb_id, user_input, article_ids=article_ids)
        evidence_items = [
            {
                "title": item.get("title", "证据"),
                "summary": f"{item.get('quote', '')} {item.get('reason', '')}".strip(),
            }
            for item in explain_result.get("evidence", [])
        ]
        items = [
            *[
                {"title": f"核心观点 {idx + 1}", "summary": point}
                for idx, point in enumerate(explain_result.get("core_points", []))
            ],
            *evidence_items,
        ]
        return {
            **state,
            "knowledge_sub_intent": "article_explain",
            "knowledge_evidence": explain_result.get("evidence", []),
            "messages": [AIMessage(content=explain_result.get("summary") or "我已经围绕你的问题解释了相关文章。")],
            "recommended_actions": ["比较这些文章", "扩展相关主题", "推荐分析方法"],
            "cards": [
                {
                    "type": "kb_evidence",
                    "title": "文章解释与证据",
                    "summary": "已提炼核心观点，并抽出支撑证据。",
                    "items": items,
                    "actions": [
                        {
                            "label": "比较这些文章",
                            "action": "quick_send",
                            "payload": {"message": "比较这些文章的异同"},
                        }
                    ],
                }
            ],
        }

    if sub_intent == "compare":
        if not kb_id or len(article_ids) < 2:
            return {**state, "messages": [AIMessage(content="请先在知识库里选择至少两篇文章，再进行比较。")]}
        compare_result = await compare_kb_articles(kb_id, article_ids=article_ids, question=user_input)
        items = [
            *[
                {"title": f"共同点 {idx + 1}", "summary": point}
                for idx, point in enumerate(compare_result.get("common_points", []))
            ],
            *[
                {"title": f"差异点 {idx + 1}", "summary": point}
                for idx, point in enumerate(compare_result.get("differences", []))
            ],
            *[
                {"title": f"争议点 {idx + 1}", "summary": point}
                for idx, point in enumerate(compare_result.get("controversies", []))
            ],
        ]
        return {
            **state,
            "knowledge_sub_intent": "compare",
            "messages": [AIMessage(content="我已经比较了这些文章的共同点、差异点和争议焦点。")],
            "recommended_actions": ["扩展相关主题", "推荐分析方法", "生成报告提纲"],
            "cards": [
                {
                    "type": "kb_compare",
                    "title": "文章比较结果",
                    "summary": f"已比较 {len(article_ids)} 篇文章。",
                    "items": items,
                    "actions": [
                        {
                            "label": "推荐分析方法",
                            "action": "open_analysis_builder",
                            "payload": {"knowledge_base_id": kb_id},
                        }
                    ],
                }
            ],
        }

    if sub_intent == "topic_expand":
        if not kb_id:
            return {**state, "messages": [AIMessage(content="请先选择知识库，再扩展相关主题材料。")]}
        expand_result = await expand_kb_topic(kb_id, user_input)
        results = expand_result.get("local_results", []) + expand_result.get("external_results", [])
        return {
            **state,
            "knowledge_sub_intent": "topic_expand",
            "search_results": results,
            "messages": [AIMessage(content="我已经围绕当前知识库主题补充了更多相关材料。")],
            "recommended_actions": ["收藏补充材料", "继续精读", "推荐分析方法"],
            "cards": [
                {
                    "type": "kb_topic_expand",
                    "title": "主题扩展结果",
                    "results": results,
                    "actions": [
                        {
                            "label": "推荐分析方法",
                            "action": "open_analysis_builder",
                            "payload": {"knowledge_base_id": kb_id},
                        }
                    ],
                }
            ],
        }

    kbs = await list_knowledge_bases(user_id=user_id)
    if not kbs:
        return {
            **state,
            "messages": [AIMessage(content="您还没有知识库，可以先创建一个。")],
            "recommended_actions": ["创建新知识库"],
        }

    return {
        **state,
        "knowledge_sub_intent": "list",
        "messages": [AIMessage(content="我已经整理出当前可用的知识库，你可以直接选择一个继续精读或分析。")],
        "recommended_actions": ["精读一个知识库", "创建新知识库"],
        "cards": _build_kb_selection_cards(kbs, purpose="read"),
    }
