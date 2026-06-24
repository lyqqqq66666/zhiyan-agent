"""
通用对话节点 - General Agent
处理一般性问答、闲聊、研究方法咨询
"""

import logging
from langchain_core.messages import AIMessage, SystemMessage
from ..state import AgentState
from ..llm import get_agent_llm

logger = logging.getLogger(__name__)

GENERAL_SYSTEM_PROMPT = """你是"知砚Agent"，一个面向文科多学科研究的智能科研助手。

你的能力：
1. 文献检索：帮用户搜索和筛选相关文献、新闻、文章
2. 知识库管理：帮用户创建知识库、上传文章、收藏内容
3. 数据分析：推荐并执行聚类、情感分析、网络分析等
4. 报告生成：基于知识库和分析结果生成研究报告
5. 翻译服务：中英互译文献内容
6. 研究咨询：提供研究方法、文献综述、学术写作建议

回复风格：
- 专业、友好、有条理
- 主动引导用户进行下一步操作
- 在回复末尾推荐 2-3 个可能的下一步操作
- 使用中文回复

当用户的问题不在你的能力范围内时，坦诚告知并建议替代方案。
"""


async def general_agent(state: AgentState) -> AgentState:
    """通用对话 Agent"""
    llm = get_agent_llm()

    messages = state.get("messages", [])
    page_context = state.get("page_context", "home")

    # 构建对话
    system_msg = SystemMessage(content=GENERAL_SYSTEM_PROMPT + f"\n\n当前页面上下文: {page_context}")

    try:
        response = await llm.ainvoke([system_msg] + list(messages))

        # 生成推荐操作
        recommended_actions = []
        if page_context == "home":
            recommended_actions = [
                "搜索相关文献",
                "创建新的知识库",
                "进行数据分析",
                "生成研究报告",
            ]

        return {
            **state,
            "messages": [AIMessage(content=response.content)],
            "recommended_actions": recommended_actions,
            "cards": [],
        }

    except Exception as e:
        logger.error(f"通用对话失败: {e}")
        return {
            **state,
            "messages": [AIMessage(content=f"抱歉，处理您的请求时遇到了问题：{str(e)}")],
            "error": str(e),
        }
