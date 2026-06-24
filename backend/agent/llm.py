"""
Agent LLM 配置
使用 Qwen3.6-plus 作为 Agent 的核心 LLM
"""

import os
from langchain_openai import ChatOpenAI
from config.llm_config import QWEN36_PLUS_CONFIG


def get_agent_llm(temperature: float = 0.3, max_tokens: int = 2000) -> ChatOpenAI:
    """获取 Agent 使用的 LLM 实例"""
    return ChatOpenAI(
        model=QWEN36_PLUS_CONFIG["model_name"],
        api_key=QWEN36_PLUS_CONFIG["api_key"],
        base_url=QWEN36_PLUS_CONFIG["base_url"],
        temperature=temperature,
        max_tokens=max_tokens,
    )
