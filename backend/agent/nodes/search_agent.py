"""
文献检索节点 - Search Agent
支持本地 Whoosh + 外部 Tavily 混合搜索。
"""

import logging
import re
from typing import Dict, List, Any

from langchain_core.messages import AIMessage

from ..state import AgentState
from ..tools.search_tools import get_hot_articles, hybrid_search

logger = logging.getLogger(__name__)

CHINESE_NUMERAL_MAP = {
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
}


def _detect_language(text: str) -> str:
    """检测文本语言。"""
    chinese_chars = re.findall(r"[\u4e00-\u9fff]", text)
    total = len(re.findall(r"\w", text)) + len(chinese_chars)
    if total == 0:
        return "unknown"
    return "zh" if len(chinese_chars) / total > 0.3 else "en"


def _group_by_language(results: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """按语言分组文章。"""
    groups: Dict[str, List[Dict[str, Any]]] = {"zh": [], "en": []}
    for result in results:
        text = f"{result.get('title', '')} {result.get('summary', '')}"
        language = result.get("language") or _detect_language(text)
        if language not in groups:
            language = "en"
        groups[language].append({**result, "language": language})
    return groups


def _parse_chinese_number(text: str) -> int:
    """解析简单中文数字。"""
    if text in CHINESE_NUMERAL_MAP:
        return CHINESE_NUMERAL_MAP[text]
    if text.startswith("十"):
        return 10 + CHINESE_NUMERAL_MAP.get(text[1:], 0)
    if text.endswith("十"):
        return CHINESE_NUMERAL_MAP.get(text[0], 1) * 10
    if "十" in text:
        left, right = text.split("十", 1)
        return CHINESE_NUMERAL_MAP.get(left, 1) * 10 + CHINESE_NUMERAL_MAP.get(right, 0)
    return 0


def _extract_requested_limit(text: str) -> int:
    """提取用户希望返回的文章数量。"""
    if not text:
        return 10

    arabic_match = re.search(r"(\d+)\s*(篇|条|则|个|份)", text)
    if arabic_match:
        return max(1, min(int(arabic_match.group(1)), 20))

    chinese_match = re.search(r"([一二两三四五六七八九十]+)\s*(篇|条|则|个|份)", text)
    if chinese_match:
        number = _parse_chinese_number(chinese_match.group(1))
        if number:
            return max(1, min(number, 20))

    if re.search(r"几篇|几条|几则|一些|几份", text):
        return 5
    if re.search(r"一批|多篇|尽量多|尽可能多", text):
        return 10
    return 10


def _clean_search_query(text: str) -> str:
    """去掉搜索指令和数量词，保留主题词。"""
    if not text:
        return ""

    cleaned = text.strip()
    cleaned = re.sub(r"^(请|帮我|麻烦你|麻烦|想|我想|我需要)", "", cleaned)
    cleaned = re.sub(r"(找|搜索|搜一下|搜|查找|查询|检索)(一些|几篇|几条|几则|一批)?", "", cleaned)
    cleaned = re.sub(r"(\d+|[一二两三四五六七八九十几]+)\s*(篇|条|则|个|份)\s*(文章|新闻|文献|材料)?", "", cleaned)
    cleaned = re.sub(r"(关于|有关)", "", cleaned)
    cleaned = re.sub(r"(相关的?|方面的?)", "", cleaned)
    cleaned = re.sub(r"(文章|新闻|文献|材料)$", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ，。,.")
    return cleaned or text.strip()


def _build_result_text(
    query: str,
    local_results: List[Dict[str, Any]],
    external_results: List[Dict[str, Any]],
) -> str:
    """构建纯文本回复，不输出 Markdown 标记。"""
    total = len(local_results) + len(external_results)

    if total == 0:
        return (
            f"没有找到与「{query}」相关的文章。\n\n"
            f"你可以尝试：\n"
            f"1. 换一个关键词或主题\n"
            f"2. 检查输入内容是否有拼写错误\n"
            f"3. 用更宽泛的关键词搜索"
        )

    lines = [f"按你的要求，先整理出 {total} 篇相关文章："]

    if local_results:
        lines.append("")
        lines.append("【本地收录】")
        for i, result in enumerate(local_results, 1):
            title = result.get("title", "未知标题")
            date = result.get("publishDate", "")
            source = result.get("publisher", "")
            summary = result.get("summary", "")
            match_reason = result.get("match_reason")
            lines.append(f"{i}. {title}")
            if source or date:
                lines.append(f"   来源: {source}  日期: {date}")
            if match_reason == "semantic":
                lines.append("   匹配方式: 语义相关")
            elif match_reason == "keyword":
                lines.append("   匹配方式: 关键词相关")
            if summary:
                lines.append(f"   摘要: {summary[:100]}")
            lines.append("")

    if external_results:
        lines.append("【网络搜索】")
        offset = len(local_results)
        for i, result in enumerate(external_results, offset + 1):
            title = result.get("title", "未知标题")
            url = result.get("url", "")
            summary = result.get("summary", "")
            language = result.get("language", "unknown")
            language_tag = " [英文]" if language == "en" else ""
            lines.append(f"{i}. {title}{language_tag}")
            if url:
                lines.append(f"   链接: {url}")
            if summary:
                lines.append(f"   摘要: {summary[:100]}")
            lines.append("")
        lines.append("外部文章用于补充研究线索，如需纳入知识库，请先自行下载或整理后上传。")
        lines.append("")

    has_english = any(result.get("language") == "en" for result in external_results)
    lines.append("你可以：")
    lines.append("1. 选择文章收藏到知识库")
    if has_english:
        lines.append("2. 对英文文章进行翻译")
        lines.append("3. 对某篇文章提问，我会帮你解读")
        lines.append("4. 基于这些文章进行数据分析")
    else:
        lines.append("2. 对某篇文章提问，我会帮你解读")
        lines.append("3. 基于这些文章进行数据分析")

    return "\n".join(lines)


def _build_cards(
    query: str,
    local_results: List[Dict[str, Any]],
    external_results: List[Dict[str, Any]],
    kb_id: Any,
) -> List[Dict[str, Any]]:
    """构建前端卡片数据。"""
    cards: List[Dict[str, Any]] = []

    if local_results:
        local_cards = []
        for result in local_results:
            local_cards.append({
                "id": result.get("id"),
                "title": result.get("title", ""),
                "source": result.get("publisher", ""),
                "date": result.get("publishDate", ""),
                "summary": result.get("summary", "")[:100] if result.get("summary") else "",
                "origin": "local",
                "language": result.get("language") or _detect_language(
                    f"{result.get('title', '')} {result.get('summary', '')}"
                ),
                "match_reason": result.get("match_reason", "keyword"),
            })
        cards.append({
            "type": "search_results",
            "title": f"本地收录 - {query}",
            "results": local_cards,
        })

    if external_results:
        external_cards = []
        for result in external_results:
            external_cards.append({
                "id": None,
                "title": result.get("title", ""),
                "source": result.get("publisher", "") or result.get("url", ""),
                "date": result.get("publishDate", ""),
                "summary": result.get("summary", "")[:100] if result.get("summary") else "",
                "url": result.get("url", ""),
                "language": result.get("language", "unknown"),
                "origin": "external",
            })
        cards.append({
            "type": "search_results",
            "title": f"网络搜索 - {query}",
            "results": external_cards,
        })

    local_ids = [result.get("id") for result in local_results if result.get("id") is not None]
    if local_ids:
        actions = [
            {
                "label": "收藏选中的本地文章到知识库",
                "action": "collect_articles",
                "payload": {
                    "knowledge_base_id": kb_id,
                },
            },
        ]
        if kb_id:
            actions.append({
                "label": "用选中的文章做分析",
                "action": "run_analysis",
                "payload": {
                    "knowledge_base_id": kb_id,
                    "analysis_type": "kmeans",
                },
            })
        cards.append({
            "type": "search_actions",
            "title": "快捷操作",
            "actions": actions,
        })

    return cards


async def search_agent(state: AgentState) -> AgentState:
    """
    文献检索 Agent（混合搜索版本）
    优先本地 Whoosh，同时支持外部 Tavily 补充。
    """
    query = state.get("search_query")
    if not query:
        messages = state.get("messages", [])
        if messages:
            last_msg = messages[-1]
            query = last_msg.content if hasattr(last_msg, "content") else str(last_msg)

    if not query:
        return {
            **state,
            "messages": [AIMessage(content="请提供搜索关键词")],
        }

    raw_query = query
    query = _clean_search_query(query)
    kb_id = state.get("knowledge_base_id") or (
        state.get("context_payload", {}).get("knowledge_base_id")
        if state.get("context_payload") else None
    )
    user_id = state.get("context_payload", {}).get("user_id") if state.get("context_payload") else None
    search_scope = state.get("search_scope") or "hybrid"
    search_limit = state.get("search_limit") or _extract_requested_limit(raw_query)

    logger.info(f"开始搜索: query={query}, scope={search_scope}, limit={search_limit}")
    search_result = await hybrid_search(
        query,
        local_limit=search_limit,
        external_limit=search_limit,
        search_scope=search_scope,
    )
    local_results = search_result.get("local_results", [])
    external_results = search_result.get("external_results", [])

    if not local_results and not external_results:
        hot_articles = await get_hot_articles(limit=5)
        recommend_text = (
            f"没有找到与「{query}」相关的文章。\n\n"
            f"建议你：\n"
            f"1. 换一个关键词或主题\n"
            f"2. 检查输入内容是否有拼写错误\n"
            f"3. 用更宽泛的关键词搜索"
        )

        if hot_articles:
            recommend_text += "\n\n以下是当前热门文章，或许你感兴趣："
            for i, article in enumerate(hot_articles, 1):
                title = article.get("title", "")
                source = article.get("publisher", "")
                recommend_text += f"\n{i}. {title}（{source}）"

        hot_cards = [{
            "type": "hot_articles",
            "title": "热门文章推荐",
            "results": [{
                "id": article.get("id"),
                "title": article.get("title", ""),
                "source": article.get("publisher", ""),
                "date": article.get("publishDate", ""),
                "viewCount": article.get("viewCount", 0),
            } for article in hot_articles],
        }] if hot_articles else []

        return {
            **state,
            "search_results": hot_articles,
            "local_results": [],
            "external_results": [],
            "articles_by_language": None,
            "messages": [AIMessage(content=recommend_text)],
            "recommended_actions": ["尝试其他关键词", "查看热门文章"],
            "cards": hot_cards,
        }

    for result in local_results:
        result["source"] = "local"
        result["language"] = result.get("language") or _detect_language(
            f"{result.get('title', '')} {result.get('summary', '')}"
        )

    all_results = local_results + external_results
    language_groups = _group_by_language(all_results)
    result_text = _build_result_text(query, local_results, external_results)
    cards = _build_cards(query, local_results, external_results, kb_id)

    recommended_actions = ["继续细化检索范围", "查看文章详情并继续追问"]
    if local_results:
        recommended_actions.insert(0, "收藏选中的文章到知识库")
    if language_groups.get("en"):
        recommended_actions.insert(1, "翻译英文文章")

    return {
        **state,
        "search_query": query,
        "search_limit": search_limit,
        "search_results": all_results,
        "local_results": local_results,
        "external_results": external_results,
        "articles_by_language": language_groups,
        "messages": [AIMessage(content=result_text)],
        "recommended_actions": recommended_actions,
        "cards": [
            {
                **card,
                "user_id": user_id,
            } if card.get("type") == "search_actions" else card
            for card in cards
        ],
    }
