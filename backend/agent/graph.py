"""
知砚Agent StateGraph 构建
使用 LangGraph 条件边实现意图路由和多Agent协作
"""

import logging
from langgraph.graph import StateGraph, END
from .state import AgentState
from .nodes import (
    intent_router,
    search_agent,
    analyze_agent,
    kb_agent,
    kb_grounded_chat_agent,
    report_agent,
    translate_agent,
    general_agent,
    home_workflow_agent,
    next_actions,
)

logger = logging.getLogger(__name__)


def route_by_intent(state: AgentState) -> str:
    """根据意图路由到对应 Agent"""
    if state.get("page_context") == "home" and state.get("workflow_mode") == "multi_step":
        logger.info("路由决策: 首页复合任务 -> home_workflow_agent")
        return "home_workflow_agent"
    intent = state.get("intent", "general")
    routing_map = {
        "search": "search_agent",
        "analyze": "analyze_agent",
        "knowledge_base": "kb_agent",
        "kb_chat": "kb_grounded_chat_agent",
        "report": "report_agent",
        "translate": "translate_agent",
        "general": "general_agent",
    }
    target = routing_map.get(intent, "general_agent")
    logger.info(f"路由决策: intent={intent} -> {target}")
    return target


def build_agent_graph():
    """
    构建知砚Agent状态图

    流程：
    1. Intent Router 识别意图
    2. 条件边路由到对应 Agent
    3. Agent 执行后进入 Next Actions
    4. Next Actions 输出最终结果
    """
    graph = StateGraph(AgentState)

    # ===== 添加节点 =====
    graph.add_node("intent_router", intent_router)
    graph.add_node("search_agent", search_agent)
    graph.add_node("analyze_agent", analyze_agent)
    graph.add_node("kb_agent", kb_agent)
    graph.add_node("kb_grounded_chat_agent", kb_grounded_chat_agent)
    graph.add_node("report_agent", report_agent)
    graph.add_node("translate_agent", translate_agent)
    graph.add_node("general_agent", general_agent)
    graph.add_node("home_workflow_agent", home_workflow_agent)
    graph.add_node("next_actions", next_actions)

    # ===== 入口 =====
    graph.set_entry_point("intent_router")

    # ===== 条件边：根据意图路由 =====
    graph.add_conditional_edges(
        "intent_router",
        route_by_intent,
        {
            "search_agent": "search_agent",
            "analyze_agent": "analyze_agent",
            "kb_agent": "kb_agent",
            "kb_grounded_chat_agent": "kb_grounded_chat_agent",
            "report_agent": "report_agent",
            "translate_agent": "translate_agent",
            "general_agent": "general_agent",
            "home_workflow_agent": "home_workflow_agent",
        },
    )

    # ===== 所有 Agent 节点都指向 Next Actions =====
    agent_nodes = [
        "search_agent",
        "analyze_agent",
        "kb_agent",
        "kb_grounded_chat_agent",
        "report_agent",
        "translate_agent",
        "general_agent",
        "home_workflow_agent",
    ]
    for node in agent_nodes:
        graph.add_edge(node, "next_actions")

    # ===== Next Actions 后结束 =====
    graph.add_edge("next_actions", END)

    logger.info("知砚Agent StateGraph 构建完成")
    return graph.compile()


# 全局编译后的图实例
_compiled_graph = None


def get_agent_graph():
    """获取编译后的 Agent 图（单例）"""
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_agent_graph()
    return _compiled_graph
