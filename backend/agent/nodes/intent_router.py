"""
意图识别节点 - Intent Router
使用 Qwen3.6-plus 识别用户意图，输出结构化意图分类
"""

import json
import logging
from typing import Optional, Dict, Any

from langchain_core.messages import AIMessage, SystemMessage

from ..state import AgentState
from ..llm import get_agent_llm

logger = logging.getLogger(__name__)

INTENT_ROUTER_SYSTEM_PROMPT = """你是一个智能助手的意图路由器。根据用户的最新输入和页面上下文，判断用户想要做什么。

可选意图：
- search: 搜索/查找文献、文章、新闻
- analyze: 进行数据分析（聚类、情感分析、网络分析等）
- knowledge_base: 管理知识库（创建、上传、收藏、精读）
- report: 生成或编辑分析报告
- translate: 翻译文章内容
- general: 一般性问答、闲聊、研究方法咨询

请严格按照以下JSON格式输出，不要输出任何其他内容：
{"intent": "xxx", "confidence": 0.9, "params": {}}

params 字段可以包含从用户输入中提取的参数，例如：
- search: {"query": "搜索关键词", "search_scope": "local|external|hybrid", "limit": 5}
- analyze: {"analysis_type": "kmeans", "kb_id": 12}
- knowledge_base: {"sub_intent": "create|upload|list|read", "kb_name": "..."}
- report: {"report_type": "summary|analysis"}
- translate: {"target_lang": "en|zh"}
- general: {}

如果当前页面是 home，且用户一句话里明显包含两个及以上连续研究动作（例如“找资料+总结争议点”“搜索+分析”“知识库+报告”），请在 params 中补充：
- "workflow_mode": "multi_step"
- "steps": ["search", "knowledge_base", "analyze", "report"] 中的相关步骤
"""


def _parse_llm_response(text: str) -> Dict[str, Any]:
    """解析 LLM 返回的 JSON 意图"""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()

    # 尝试直接解析
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # 尝试提取 JSON 部分
    import re
    json_match = re.search(r'\{.*\}', cleaned, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass

    # 默认返回 general
    logger.warning(f"无法解析意图: {text[:200]}")
    return {"intent": "general", "confidence": 0.5, "params": {}}


def _extract_search_query_from_messages(state: AgentState) -> Optional[str]:
    """从消息历史中提取搜索关键词"""
    messages = state.get("messages", [])
    for msg in reversed(messages):
        if hasattr(msg, "content") and msg.content:
            content = msg.content if isinstance(msg.content, str) else str(msg.content)
            if len(content) > 5:
                return content
    return None


def _should_force_kb_read(user_input: str, context_payload: Dict[str, Any], state: AgentState) -> bool:
    """当前已选知识库时，对明显的精读类请求直接硬路由到知识库。"""
    kb_id = context_payload.get("knowledge_base_id") or state.get("knowledge_base_id")
    if not kb_id or not user_input:
        return False

    analyze_keywords = ["分析", "研究价值", "价值", "意义", "方法", "路径", "框架"]
    if any(keyword in user_input for keyword in analyze_keywords):
        return False

    read_keywords = [
        "解读", "精读", "总结", "梳理", "概括", "归纳",
        "争议", "核心观点", "研究空白",
    ]
    return any(keyword in user_input for keyword in read_keywords)


def _should_force_kb_analyze(user_input: str, context_payload: Dict[str, Any], state: AgentState) -> bool:
    """当前已选知识库时，对明显的分析规划类请求直接硬路由到分析节点。"""
    kb_id = context_payload.get("knowledge_base_id") or state.get("knowledge_base_id")
    if not kb_id or not user_input:
        return False

    explicit_run_keywords = [
        "开始分析", "启动分析", "执行分析", "做聚类", "做情感分析",
        "做社会网络分析", "做回归分析", "跑分析", "运行分析",
    ]
    if not any(keyword in user_input for keyword in explicit_run_keywords):
        return False

    read_keywords = ["解读", "精读", "总结", "梳理", "概括", "归纳", "争议", "核心观点", "研究空白"]
    if any(keyword in user_input for keyword in read_keywords):
        return False

    return True


def _should_use_kb_grounded_chat(user_input: str, context_payload: Dict[str, Any], state: AgentState) -> bool:
    """已选知识库时，默认把自然语言问题导向知识库增强问答，而不是普通聊天。"""
    kb_id = context_payload.get("knowledge_base_id") or state.get("knowledge_base_id")
    if not kb_id or not user_input:
        return False

    explicit_action_keywords = [
        "搜索", "检索", "查找", "收藏", "上传", "创建知识库",
        "生成报告", "导出报告", "翻译", "开始分析", "启动分析", "执行分析",
        "聚类", "情感分析", "社会网络", "回归分析", "打开分析页",
    ]
    if any(keyword in user_input for keyword in explicit_action_keywords):
        return False

    return True


async def intent_router(state: AgentState) -> AgentState:
    """
    意图识别节点：使用 LLM 识别用户意图
    """
    llm = get_agent_llm()

    # 获取最新用户消息
    messages = state.get("messages", [])
    if not messages:
        return {**state, "intent": "general"}

    latest_message = messages[-1]
    user_input = latest_message.content if hasattr(latest_message, "content") else str(latest_message)

    # 构建上下文信息
    page_context = state.get("page_context", "home")
    context_payload = state.get("context_payload", {})

    context_info = f"当前页面: {page_context}"
    if context_payload:
        if context_payload.get("knowledge_base_id"):
            context_info += f", 知识库ID: {context_payload['knowledge_base_id']}"
        if context_payload.get("article_id"):
            context_info += f", 文章ID: {context_payload['article_id']}"

    # 当前端已经给出明确流程意图时，直接跳过 LLM 路由，避免首页快捷入口被泛化成 general。
    if context_payload.get("knowledge_sub_intent"):
        return {
            **state,
            "intent": "knowledge_base",
            "knowledge_sub_intent": context_payload.get("knowledge_sub_intent"),
            "knowledge_base_id": context_payload.get("knowledge_base_id") or state.get("knowledge_base_id"),
            "knowledge_base_name": context_payload.get("knowledge_base_name") or state.get("knowledge_base_name"),
        }
    if _should_force_kb_read(user_input, context_payload, state):
        return {
            **state,
            "intent": "knowledge_base",
            "knowledge_sub_intent": "read",
            "knowledge_base_id": context_payload.get("knowledge_base_id") or state.get("knowledge_base_id"),
            "knowledge_base_name": context_payload.get("knowledge_base_name") or state.get("knowledge_base_name"),
        }
    if _should_force_kb_analyze(user_input, context_payload, state):
        return {
            **state,
            "intent": "analyze",
            "analysis_mode": "plan",
            "knowledge_base_id": context_payload.get("knowledge_base_id") or state.get("knowledge_base_id"),
            "knowledge_base_name": context_payload.get("knowledge_base_name") or state.get("knowledge_base_name"),
        }
    if _should_use_kb_grounded_chat(user_input, context_payload, state):
        return {
            **state,
            "intent": "kb_chat",
            "knowledge_base_id": context_payload.get("knowledge_base_id") or state.get("knowledge_base_id"),
            "knowledge_base_name": context_payload.get("knowledge_base_name") or state.get("knowledge_base_name"),
        }
    if context_payload.get("translate_target_lang"):
        return {
            **state,
            "intent": "translate",
            "translate_target_lang": context_payload.get("translate_target_lang"),
        }
    if context_payload.get("analysis_mode"):
        return {
            **state,
            "intent": "analyze",
            "analysis_mode": context_payload.get("analysis_mode"),
            "knowledge_base_id": context_payload.get("knowledge_base_id") or state.get("knowledge_base_id"),
            "knowledge_base_name": context_payload.get("knowledge_base_name") or state.get("knowledge_base_name"),
        }

    # 调用 LLM 识别意图
    system_msg = SystemMessage(content=INTENT_ROUTER_SYSTEM_PROMPT)
    user_msg = AIMessage(content=f"{context_info}\n\n用户输入: {user_input}")

    try:
        response = await llm.ainvoke([system_msg, user_msg])
        intent_data = _parse_llm_response(response.content)

        intent = intent_data.get("intent", "general")
        confidence = intent_data.get("confidence", 0.5)
        params = intent_data.get("params", {})

        logger.info(f"意图识别结果: intent={intent}, confidence={confidence}, params={params}")

        # 更新状态
        new_state = {**state, "intent": intent}
        workflow_mode = params.get("workflow_mode")
        workflow_steps = params.get("steps") or []
        if state.get("page_context") == "home":
            if workflow_mode == "multi_step" or len(workflow_steps) >= 2:
                new_state["workflow_mode"] = "multi_step"
                new_state["workflow_plan"] = [
                    {"step": step, "status": "pending"}
                    for step in workflow_steps
                ]
            else:
                new_state["workflow_mode"] = "single"

        # 根据意图填充相关字段
        if intent == "search":
            new_state["search_query"] = params.get("query") or user_input
            new_state["search_scope"] = params.get("search_scope") or "hybrid"
            new_state["search_limit"] = params.get("limit")
        elif intent == "analyze":
            new_state["analysis_type"] = params.get("analysis_type")
            new_state["analysis_mode"] = params.get("analysis_mode") or "plan"
        elif intent == "knowledge_base":
            new_state["knowledge_base_name"] = params.get("kb_name")
            new_state["knowledge_sub_intent"] = params.get("sub_intent")
        elif intent == "translate":
            new_state["translate_target_lang"] = params.get("target_lang", "en")

        return new_state

    except Exception as e:
        logger.error(f"意图识别失败: {e}")
        return {**state, "intent": "general", "error": f"意图识别失败: {str(e)}"}
