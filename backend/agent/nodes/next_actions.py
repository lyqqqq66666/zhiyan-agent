"""
推荐建议节点 - Next Actions
根据当前操作结果，智能推荐下一步操作
"""

import logging
from langchain_core.messages import AIMessage
from ..state import AgentState

logger = logging.getLogger(__name__)


async def next_actions(state: AgentState) -> AgentState:
    """
    推荐建议节点：根据当前操作结果，推荐下一步操作
    """
    messages = state.get("messages", [])
    page_context = state.get("page_context", "home")

    # 收集当前已有的推荐
    existing_actions = state.get("recommended_actions", [])
    existing_cards = state.get("cards") or []

    if any(card.get("type") == "workflow_stage" for card in existing_cards):
        return {
            **state,
            "recommended_actions": existing_actions,
        }

    # 如果没有推荐，根据上下文生成
    if not existing_actions:
        if state.get("search_results"):
            existing_actions = [
                "收藏感兴趣的文章到知识库",
                "对这些文章进行聚类分析",
                "查看每篇文章的详细摘要",
            ]
        elif state.get("analysis_result_id"):
            existing_actions = [
                "查看详细的可视化图表",
                "基于分析结果生成报告",
                "查看分析概览",
            ]
        elif state.get("report_id"):
            existing_actions = [
                "编辑报告内容",
                "导出为PDF或Word格式",
                "分享给团队成员",
            ]
        else:
            if page_context == "home":
                existing_actions = [
                    "搜索相关文献",
                    "创建新的知识库",
                    "进行数据分析",
                    "生成研究报告",
                ]
            elif page_context == "knowledge_base":
                existing_actions = [
                    "精读这个知识库",
                    "对知识库进行分析",
                    "上传新文章",
                ]
            elif page_context == "analyze":
                existing_actions = [
                    "推荐分析方法",
                    "查看历史分析结果",
                    "生成分析报告",
                ]
            elif page_context == "report":
                existing_actions = [
                    "生成新报告",
                    "查看历史报告",
                    "导出报告",
                ]

    return {
        **state,
        "messages": messages,
        "recommended_actions": existing_actions,
    }
