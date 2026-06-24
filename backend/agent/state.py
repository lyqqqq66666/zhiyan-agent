"""
知砚Agent 核心状态定义
基于 LangGraph StateGraph 的 TypedDict 状态
"""

from typing import TypedDict, Annotated, List, Optional, Dict, Any
from langgraph.graph import add_messages
from langchain_core.messages import BaseMessage


class AgentState(TypedDict):
    """知砚Agent核心状态"""

    # ===== 对话历史 =====
    messages: Annotated[List[BaseMessage], add_messages]

    # ===== 页面上下文 =====
    page_context: Optional[str]  # home | data_collect | knowledge_base | analyze | report | visualise
    context_payload: Optional[Dict[str, Any]]  # 当前页面传入的 kb_id、article_id、task_id 等

    # ===== 用户意图 =====
    intent: Optional[str]  # search | analyze | knowledge_base | kb_chat | report | translate | general
    workflow_mode: Optional[str]  # single | multi_step
    workflow_plan: Optional[List[Dict[str, Any]]]
    workflow_step: Optional[str]
    workflow_context: Optional[Dict[str, Any]]

    # ===== 搜索相关 =====
    search_query: Optional[str]
    search_results: Optional[List[Dict]]  # 搜索到的文章列表
    selected_article_ids: Optional[List[int]]  # 用户选中的文章
    search_limit: Optional[int]  # 用户希望返回的文章数量
    search_scope: Optional[str]  # "local" | "external" | "hybrid"
    local_results: Optional[List[Dict]]  # 本地搜索结果
    external_results: Optional[List[Dict]]  # 外部搜索结果
    articles_by_language: Optional[Dict[str, List[Dict]]]  # 按语言分组

    # ===== 数据分析相关 =====
    analysis_type: Optional[str]  # kmeans | dbscan | sentiment | network | regression | auto
    analysis_params: Optional[Dict]  # 算法参数
    analysis_result_id: Optional[str]  # 分析任务ID
    analysis_result: Optional[Dict]  # 分析结果摘要
    analysis_mode: Optional[str]  # plan | run | overview
    analysis_candidates: Optional[List[Dict[str, Any]]]
    analysis_handoff: Optional[Dict[str, Any]]
    # 工作台扩展字段
    analysis_task_id: Optional[str]  # 综合分析任务 UUID（task_manager 创建的）
    analysis_status: Optional[str]  # pending | running | completed | failed
    analysis_algorithms: Optional[List[str]]  # 本次分析使用的算法列表

    # ===== 知识库相关 =====
    knowledge_base_id: Optional[int]
    knowledge_base_name: Optional[str]
    upload_file_path: Optional[str]
    knowledge_sub_intent: Optional[str]  # list | read | article_explain | compare | topic_expand | collect | create
    knowledge_article_ids: Optional[List[int]]
    knowledge_question: Optional[str]
    knowledge_evidence: Optional[List[Dict[str, Any]]]

    # ===== 报告相关 =====
    report_id: Optional[str]
    report_content: Optional[str]
    analysis_goal: Optional[str]
    analysis_result_preview_ids: Optional[List[str]]
    report_handoff: Optional[Dict[str, Any]]

    # ===== 翻译相关 =====
    translate_target_lang: Optional[str]  # en | zh | ...
    translate_result: Optional[str]

    # ===== 推荐相关 =====
    recommended_articles: Optional[List[Dict]]
    recommended_actions: Optional[List[str]]

    # ===== 工具调用结果 =====
    tool_results: Optional[Dict[str, Any]]

    # ===== 结构化卡片 =====
    cards: Optional[List[Dict[str, Any]]]

    # ===== Human-in-the-Loop 确认 =====
    needs_confirmation: Optional[bool]
    confirmation: Optional[Dict[str, Any]]

    # ===== 错误信息 =====
    error: Optional[str]


def create_initial_state(
    message: str,
    page_context: str = "home",
    context_payload: Optional[Dict[str, Any]] = None,
) -> AgentState:
    """创建初始 Agent 状态"""
    from langchain_core.messages import HumanMessage

    result = {
        "messages": [HumanMessage(content=message)],
        "page_context": page_context,
        "context_payload": context_payload or {},
        "intent": None,
        "workflow_mode": "single",
        "workflow_plan": None,
        "workflow_step": None,
        "workflow_context": {},
        "search_query": None,
        "search_results": None,
        "selected_article_ids": context_payload.get("selected_article_ids") if context_payload else None,
        "search_limit": None,
        "search_scope": None,
        "local_results": None,
        "external_results": None,
        "articles_by_language": None,
        "analysis_type": None,
        "analysis_params": None,
        "analysis_result_id": None,
        "analysis_result": None,
        "analysis_mode": context_payload.get("analysis_mode") if context_payload else None,
        "analysis_candidates": None,
        "analysis_handoff": None,
        "analysis_task_id": None,
        "analysis_status": None,
        "analysis_algorithms": None,
        "knowledge_base_id": context_payload.get("knowledge_base_id") if context_payload else None,
        "knowledge_base_name": context_payload.get("knowledge_base_name") if context_payload else None,
        "upload_file_path": None,
        "knowledge_sub_intent": context_payload.get("knowledge_sub_intent") if context_payload else None,
        "knowledge_article_ids": (
            context_payload.get("knowledge_article_ids")
            or context_payload.get("selected_ids")
            if context_payload
            else None
        ),
        "knowledge_question": None,
        "knowledge_evidence": None,
        "report_id": None,
        "report_content": None,
        "analysis_goal": (
            context_payload.get("analysis_goal")
            or context_payload.get("goal")
            if context_payload
            else None
        ),
        "analysis_result_preview_ids": (
            context_payload.get("analysis_result_preview_ids")
            or context_payload.get("evidence_ids")
            if context_payload
            else None
        ),
        "report_handoff": None,
        "translate_target_lang": (
            context_payload.get("translate_target_lang")
            or context_payload.get("target_lang")
            if context_payload
            else None
        ),
        "translate_result": None,
        "recommended_articles": None,
        "recommended_actions": None,
        "tool_results": None,
        "cards": None,
        "needs_confirmation": None,
        "confirmation": None,
        "error": None,
    }
    if context_payload:
        if context_payload.get("workflow_step_override"):
            result["workflow_step"] = context_payload.get("workflow_step_override")
        if context_payload.get("workflow_mode"):
            result["workflow_mode"] = context_payload.get("workflow_mode")
        if context_payload.get("workflow_plan"):
            result["workflow_plan"] = context_payload.get("workflow_plan")
        if context_payload.get("workflow_context"):
            result["workflow_context"] = context_payload.get("workflow_context")
    return result
