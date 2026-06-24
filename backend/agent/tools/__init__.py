"""
Agent Tools - 真实工具调用模块
"""

from .search_tools import search_articles, get_search_suggestions, build_search_index
from .kb_tools import (
    create_knowledge_base,
    list_knowledge_bases,
    get_knowledge_base_detail,
    read_knowledge_base_summary,
    collect_articles_to_kb,
    get_kb_articles_for_reading,
    explain_kb_articles,
    compare_kb_articles,
    expand_kb_topic,
    rag_answer_for_kb,
)
from .analysis_tools import get_algorithm_recommendations, plan_analysis_for_kb, create_analysis_task, get_analysis_task_status, generate_analysis_overview
from .report_tools import generate_report, generate_report_stream, get_report_status
from .translate_tools import translate_text, translate_article, detect_language, LANGUAGE_MAP

__all__ = [
    # 搜索工具
    "search_articles",
    "get_search_suggestions",
    "build_search_index",
    # 知识库工具
    "create_knowledge_base",
    "list_knowledge_bases",
    "get_knowledge_base_detail",
    "read_knowledge_base_summary",
    "collect_articles_to_kb",
    "get_kb_articles_for_reading",
    "explain_kb_articles",
    "compare_kb_articles",
    "expand_kb_topic",
    "rag_answer_for_kb",
    # 分析工具
    "get_algorithm_recommendations",
    "plan_analysis_for_kb",
    "create_analysis_task",
    "get_analysis_task_status",
    "generate_analysis_overview",
    # 报告工具
    "generate_report",
    "generate_report_stream",
    "get_report_status",
    # 翻译工具
    "translate_text",
    "translate_article",
    "detect_language",
]
