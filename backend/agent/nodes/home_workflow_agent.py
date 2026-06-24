"""
首页工作流编排节点
将首页复合任务拆成阶段，并返回结构化阶段卡片。
"""

import logging
from typing import Any, Dict, List

from langchain_core.messages import AIMessage

from ..state import AgentState
from ..tools.analysis_tools import plan_analysis_for_kb
from ..tools.kb_tools import expand_kb_topic, explain_kb_articles, read_knowledge_base_summary
from ..tools.search_tools import hybrid_search

logger = logging.getLogger(__name__)


def _get_first_pending_step(plan: List[Dict[str, Any]] | None) -> str:
    if not plan:
        return "search"
    for item in plan:
        if item.get("status") != "completed":
            return item.get("step", "search")
    return plan[-1].get("step", "search")


def _mark_step_completed(plan: List[Dict[str, Any]] | None, step: str) -> List[Dict[str, Any]]:
    items = [dict(item) for item in (plan or [])]
    found = False
    for item in items:
        if item.get("step") == step and item.get("status") != "completed":
            item["status"] = "completed"
            found = True
            break
    if not found:
        items.append({"step": step, "status": "completed"})
    return items


def _infer_next_step(plan: List[Dict[str, Any]] | None, current_step: str) -> str | None:
    if not plan:
        return None
    seen = False
    for item in plan:
        if seen and item.get("status") != "completed":
            return item.get("step")
        if item.get("step") == current_step:
            seen = True
    return None


def _build_stage_card(
    title: str,
    summary: str,
    stage: str,
    next_stage: str | None,
    actions: List[Dict[str, Any]],
) -> Dict[str, Any]:
    return {
        "type": "workflow_stage",
        "title": title,
        "summary": summary,
        "stage": stage,
        "completed": True,
        "next_stage": next_stage,
        "actions": actions,
    }


async def home_workflow_agent(state: AgentState) -> AgentState:
    plan = state.get("workflow_plan") or []
    current_step = state.get("workflow_step") or _get_first_pending_step(plan)
    context_payload = state.get("context_payload") or {}
    kb_id = state.get("knowledge_base_id") or context_payload.get("knowledge_base_id")
    user_input = ""
    if state.get("messages"):
        last_msg = state["messages"][-1]
        user_input = last_msg.content if hasattr(last_msg, "content") else str(last_msg)

    logger.info("首页工作流编排: step=%s", current_step)

    if current_step == "search":
        query = state.get("search_query") or user_input
        results = await hybrid_search(
            query=query,
            local_limit=state.get("search_limit") or 8,
            external_limit=5,
            search_scope=state.get("search_scope") or "hybrid",
        )
        local_results = results.get("local_results", [])
        external_results = results.get("external_results", [])
        search_results = local_results + external_results
        plan = _mark_step_completed(plan, "search")
        next_stage = _infer_next_step(plan, "search")
        cards = [
            {
                "type": "search_results",
                "title": f"首页工作流检索结果 - {query}",
                "results": [
                    *[
                        {
                            "id": item.get("id"),
                            "title": item.get("title", ""),
                            "source": item.get("publisher", ""),
                            "date": item.get("publishDate", ""),
                            "summary": item.get("summary", "")[:120],
                            "origin": "local",
                            "language": item.get("language", "zh"),
                            "match_reason": item.get("match_reason", "keyword"),
                        }
                        for item in local_results
                    ],
                    *[
                        {
                            "id": None,
                            "title": item.get("title", ""),
                            "source": item.get("publisher", "") or item.get("url", ""),
                            "date": item.get("publishDate", ""),
                            "summary": item.get("summary", "")[:120],
                            "url": item.get("url", ""),
                            "origin": "external",
                            "language": item.get("language", "unknown"),
                        }
                        for item in external_results
                    ],
                ],
            },
            _build_stage_card(
                title="阶段 1：资料检索完成",
                summary=f"已找到 {len(local_results)} 篇本地材料和 {len(external_results)} 篇外部补充材料。",
                stage="search",
                next_stage=next_stage,
                actions=[
                    {
                        "label": "收藏选中文章到知识库",
                        "action": "collect_articles",
                        "payload": {"knowledge_base_id": kb_id},
                    },
                    {
                        "label": "继续整理争议点",
                        "action": "workflow_continue",
                        "payload": {"next_stage": next_stage or "knowledge_base"},
                    },
                ],
            ),
        ]
        return {
            **state,
            "workflow_step": "search",
            "workflow_plan": plan,
            "search_query": query,
            "search_results": search_results,
            "local_results": local_results,
            "external_results": external_results,
            "messages": [AIMessage(content="我先完成了资料检索，并为你整理出可继续进入精读或收藏的结果。")],
            "cards": cards,
            "recommended_actions": ["收藏选中文章到知识库", "继续整理争议点", "推荐分析方法"],
        }

    if current_step == "knowledge_base":
        if kb_id:
            summary = await read_knowledge_base_summary(kb_id)
            kb_name = summary.get("kb_name", f"知识库 {kb_id}")
            core_points = summary.get("structured_summary", {}).get("core_points", [])
            controversies = summary.get("structured_summary", {}).get("controversies", [])
            explain_result = {
                "core_points": core_points,
                "controversies": controversies,
                "evidence": [],
            }
        else:
            explain_result = await explain_kb_articles(0, user_input, article_ids=state.get("selected_article_ids"))
            kb_name = "当前选中文章"
        plan = _mark_step_completed(plan, "knowledge_base")
        next_stage = _infer_next_step(plan, "knowledge_base")
        items = [
            *[
                {"title": f"核心观点 {idx + 1}", "summary": point}
                for idx, point in enumerate(explain_result.get("core_points", [])[:4])
            ],
            *[
                {"title": f"争议点 {idx + 1}", "summary": point}
                for idx, point in enumerate(explain_result.get("controversies", [])[:3])
            ],
        ]
        cards = [
            {
                "type": "kb_reading",
                "title": f"{kb_name} 精读结果",
                "summary": "已整理核心观点与争议点。",
                "items": items,
                "actions": [
                    {
                        "label": "推荐分析方法",
                        "action": "workflow_continue",
                        "payload": {"next_stage": next_stage or "analyze"},
                    }
                ],
            },
            _build_stage_card(
                title="阶段 2：知识库精读完成",
                summary="我已经抽出核心观点和主要争议点，可以继续进入分析规划。",
                stage="knowledge_base",
                next_stage=next_stage,
                actions=[
                    {
                        "label": "推荐分析方法",
                        "action": "workflow_continue",
                        "payload": {"next_stage": next_stage or "analyze"},
                    }
                ],
            ),
        ]
        return {
            **state,
            "workflow_step": "knowledge_base",
            "workflow_plan": plan,
            "knowledge_evidence": explain_result.get("evidence", []),
            "messages": [AIMessage(content="我已经先完成材料精读，并整理出核心观点与争议点。")],
            "cards": cards,
            "recommended_actions": ["推荐分析方法", "生成报告提纲"],
        }

    if current_step == "analyze":
        recommendations = plan_analysis_for_kb(kb_id, research_goal=state.get("analysis_goal") or user_input)
        plan = _mark_step_completed(plan, "analyze")
        next_stage = _infer_next_step(plan, "analyze")
        cards = [
            {
                "type": "analysis_planning",
                "title": "分析方案建议",
                "summary": recommendations.get("message", ""),
                "algorithms": recommendations.get("recommendations", []),
                "recommended_mode": recommendations.get("default_mode", "single"),
                "actions": [
                    {
                        "label": "启动综合分析",
                        "action": "open_analysis_builder",
                        "payload": {
                            "knowledge_base_id": kb_id,
                            "algorithms": recommendations.get("recommended_algorithms", []),
                            "recommended_params": recommendations.get("recommended_params", {}),
                        },
                    },
                    {
                        "label": "继续准备报告",
                        "action": "workflow_continue",
                        "payload": {"next_stage": next_stage or "report"},
                    },
                ],
            },
            _build_stage_card(
                title="阶段 3：分析方案已规划",
                summary="我已经给出适合这批材料的算法与默认参数，可以继续去分析页执行，或直接准备报告。",
                stage="analyze",
                next_stage=next_stage,
                actions=[
                    {
                        "label": "去分析页继续",
                        "action": "open_analysis_builder",
                        "payload": {
                            "knowledge_base_id": kb_id,
                            "algorithms": recommendations.get("recommended_algorithms", []),
                            "recommended_params": recommendations.get("recommended_params", {}),
                        },
                    },
                    {
                        "label": "继续准备报告",
                        "action": "workflow_continue",
                        "payload": {"next_stage": next_stage or "report"},
                    },
                ],
            ),
        ]
        return {
            **state,
            "workflow_step": "analyze",
            "workflow_plan": plan,
            "analysis_candidates": recommendations.get("recommendations", []),
            "analysis_handoff": {
                "knowledge_base_id": kb_id,
                "algorithms": recommendations.get("recommended_algorithms", []),
                "recommended_params": recommendations.get("recommended_params", {}),
            },
            "messages": [AIMessage(content="我已经为这批材料规划好更合适的分析方案。")],
            "cards": cards,
            "recommended_actions": ["去分析页继续", "继续准备报告"],
        }

    if current_step == "report":
        goal = state.get("analysis_goal") or user_input or "基于当前材料生成研究报告"
        plan = _mark_step_completed(plan, "report")
        handoff = {
            "knowledge_base_id": kb_id,
            "analysis_goal": goal,
            "analysis_result_preview_ids": state.get("analysis_result_preview_ids") or [],
        }
        cards = [
            {
                "type": "report_handoff",
                "title": "报告任务准备完成",
                "summary": f"已整理知识库、研究目标与证据，建议切换到报告页继续流式生成。",
                "actions": [
                    {
                        "label": "去报告页继续生成",
                        "action": "open_report_builder",
                        "payload": handoff,
                    }
                ],
            },
            _build_stage_card(
                title="阶段 4：报告任务已准备完成",
                summary="报告参数已经整理好，可以直接跳到报告页继续生成与编辑。",
                stage="report",
                next_stage=None,
                actions=[
                    {
                        "label": "去报告页继续生成",
                        "action": "open_report_builder",
                        "payload": handoff,
                    }
                ],
            ),
        ]
        return {
            **state,
            "workflow_step": "report",
            "workflow_plan": plan,
            "report_handoff": handoff,
            "messages": [AIMessage(content="我已经把报告需要的参数整理好了，下一步建议去报告页继续流式生成。")],
            "cards": cards,
            "recommended_actions": ["去报告页继续生成"],
        }

    topic_result = await expand_kb_topic(kb_id, user_input) if kb_id else {"local_results": [], "external_results": []}
    cards = [
        {
            "type": "kb_topic_expand",
            "title": "主题扩展结果",
            "results": topic_result.get("local_results", []) + topic_result.get("external_results", []),
        }
    ]
    return {
        **state,
        "workflow_step": current_step,
        "messages": [AIMessage(content="我已经按当前主题先做了材料扩展。")],
        "cards": cards,
        "recommended_actions": ["继续精读", "推荐分析方法"],
    }
