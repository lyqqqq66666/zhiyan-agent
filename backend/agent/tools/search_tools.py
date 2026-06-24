"""
搜索工具 - 调用真实的 SearchService 进行文章搜索
保留 Whoosh 本地搜索，并补充 Tavily 外部搜索。
"""

import logging
import re
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


def _detect_language(text: str) -> str:
    """简单检测文本语言：中文返回 zh，其他默认 en。"""
    chinese_chars = re.findall(r"[\u4e00-\u9fff]", text)
    total_chars = len(re.findall(r"\w", text)) + len(chinese_chars)
    if total_chars == 0:
        return "unknown"
    return "zh" if len(chinese_chars) / total_chars > 0.3 else "en"


def _extract_publisher(url: str) -> str:
    """从 URL 中提取站点名，避免依赖 Tavily 的可选字段。"""
    if not url:
        return ""
    hostname = urlparse(url).hostname or ""
    return hostname.replace("www.", "")


async def search_articles(
    query: str,
    limit: int = 10,
    with_details: bool = True
) -> List[Dict[str, Any]]:
    """
    搜索文章工具

    Args:
        query: 搜索关键词
        limit: 返回结果数量
        with_details: 是否返回详细信息

    Returns:
        搜索结果列表
    """
    try:
        from services.search_service import SearchService

        service = SearchService()

        if with_details:
            results = await service.search_with_details(query, limit)
        else:
            results = await service.search(query, limit)

        logger.info(f"搜索工具返回 {len(results)} 条本地结果")
        return results

    except Exception as e:
        logger.error(f"搜索工具失败: {e}")
        return []


async def search_local_semantic(
    query: str,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    """
    使用 ChromaDB 进行本地语义搜索。
    """
    try:
        from services.article_semantic_search_service import article_semantic_search_service

        return await article_semantic_search_service.search(query, limit=limit)
    except Exception as e:
        logger.error(f"本地语义搜索失败: {e}")
        return []


async def search_external(
    query: str,
    topic: str = "news",
    max_results: int = 5,
    time_range: str = "month",
    include_domains: Optional[List[str]] = None,
    exclude_domains: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    使用 Tavily Search API 搜索外部文章。
    外部结果不带本地文章 ID，前端可据此禁用收藏选择。
    """
    import httpx
    from config.config import TAVILY_API_KEY

    if not TAVILY_API_KEY:
        logger.warning("Tavily API Key 未配置，跳过外部搜索")
        return []

    try:
        payload: Dict[str, Any] = {
            "api_key": TAVILY_API_KEY,
            "query": query,
            "search_depth": "advanced",
            "topic": topic,
            "max_results": max_results,
            "include_answer": False,
            "include_raw_content": False,
        }
        if time_range:
            payload["days"] = {"day": 1, "week": 7, "month": 30, "year": 365}.get(time_range, 30)
        if include_domains:
            payload["include_domains"] = include_domains
        if exclude_domains:
            payload["exclude_domains"] = exclude_domains

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post("https://api.tavily.com/search", json=payload)
            response.raise_for_status()
            data = response.json()

        results = []
        for item in data.get("results", []):
            title = item.get("title", "") or ""
            content = item.get("content", "") or ""
            url = item.get("url", "") or ""
            results.append({
                "id": None,
                "title": title,
                "summary": content[:200],
                "url": url,
                "publishDate": item.get("published_date", "") or "",
                "publisher": _extract_publisher(url),
                "source": "external",
                "language": _detect_language(f"{title} {content}"),
            })

        logger.info(f"Tavily 搜索 '{query}' 返回 {len(results)} 条外部结果")
        return results

    except Exception as e:
        logger.error(f"Tavily 搜索失败，将优雅降级到本地结果: {e}")
        return []


async def hybrid_search(
    query: str,
    local_limit: int = 10,
    external_limit: int = 5,
    topic: str = "news",
    search_scope: str = "hybrid",
) -> Dict[str, Any]:
    """
    混合搜索：Whoosh 关键词检索 + ChromaDB 语义检索 + Tavily 外部补充。
    """
    search_scope = (search_scope or "hybrid").lower()

    keyword_results: List[Dict[str, Any]] = []
    semantic_results: List[Dict[str, Any]] = []
    external_results: List[Dict[str, Any]] = []

    if search_scope in {"local", "hybrid"}:
        keyword_results = await search_articles(
            query,
            limit=min(max(local_limit * 2, local_limit), 30),
            with_details=True,
        )
        semantic_results = await search_local_semantic(
            query,
            limit=min(max(local_limit * 2, local_limit), 30),
        )

    local_results = _merge_local_results(
        keyword_results=keyword_results,
        semantic_results=semantic_results,
        limit=local_limit,
    )

    if search_scope in {"external", "hybrid"}:
        remaining = external_limit if search_scope == "external" else max(local_limit - len(local_results), 0)
        if remaining > 0:
            external_results = await search_external(query, topic=topic, max_results=remaining)

    return {
        "local_results": local_results,
        "external_results": external_results,
        "total_count": len(local_results) + len(external_results),
        "has_local": len(local_results) > 0,
        "has_external": len(external_results) > 0,
    }


def _merge_local_results(
    keyword_results: List[Dict[str, Any]],
    semantic_results: List[Dict[str, Any]],
    limit: int,
) -> List[Dict[str, Any]]:
    """
    合并关键词检索和语义检索结果，优先保留关键词命中，再补语义相关结果。
    """
    merged: List[Dict[str, Any]] = []
    seen_ids = set()

    for result in keyword_results:
        article_id = result.get("id")
        if article_id in seen_ids:
            continue
        seen_ids.add(article_id)
        merged.append({
            **result,
            "source": "local",
            "match_reason": "keyword",
        })
        if len(merged) >= limit:
            return merged

    for result in semantic_results:
        article_id = result.get("id")
        if article_id in seen_ids:
            continue
        seen_ids.add(article_id)
        merged.append({
            **result,
            "source": "local",
            "match_reason": result.get("match_reason", "semantic"),
        })
        if len(merged) >= limit:
            return merged

    return merged


async def get_search_suggestions(query: str, limit: int = 5) -> List[str]:
    """
    获取搜索建议

    Args:
        query: 输入的查询词
        limit: 返回建议数量

    Returns:
        建议词列表
    """
    try:
        from services.search_service import SearchService

        service = SearchService()
        suggestions = await service.suggest(query, limit)

        return suggestions

    except Exception as e:
        logger.error(f"获取搜索建议失败: {e}")
        return []


async def build_search_index(limit: Optional[int] = None) -> Dict[str, Any]:
    """
    构建搜索索引

    Args:
        limit: 最多索引的文章数量

    Returns:
        索引构建结果
    """
    try:
        from services.search_service import SearchService

        service = SearchService()
        result = await service.build_index(limit)

        return result

    except Exception as e:
        logger.error(f"构建搜索索引失败: {e}")
        return {"success": False, "error": str(e)}


async def get_hot_articles(limit: int = 10) -> List[Dict[str, Any]]:
    """
    获取热门文章工具

    Args:
        limit: 返回结果数量

    Returns:
        热门文章列表
    """
    try:
        from config.database import get_db
        from models.models import News

        db = next(get_db())
        hot_news = db.query(News).order_by(News.view_count.desc()).limit(limit).all()

        results = []
        for news in hot_news:
            results.append({
                "id": news.id,
                "title": news.title,
                "summary": news.summary,
                "url": news.detail_url,
                "publishDate": news.publish_time,
                "publisher": news.name,
                "viewCount": news.view_count
            })

        logger.info(f"获取热门文章 {len(results)} 条")
        return results

    except Exception as e:
        logger.error(f"获取热门文章失败: {e}")
        return []
    finally:
        if "db" in locals():
            db.close()


async def increment_view_count(article_id: int) -> bool:
    """
    增加文章浏览量

    Args:
        article_id: 文章ID

    Returns:
        是否成功
    """
    try:
        from config.database import get_db
        from models.models import News

        db = next(get_db())

        news = db.query(News).filter(News.id == article_id).first()
        if news:
            news.view_count = (news.view_count or 0) + 1
            db.commit()
            logger.info(f"文章 {article_id} 浏览量增加到 {news.view_count}")
            return True

        logger.warning(f"文章 {article_id} 不存在")
        return False

    except Exception as e:
        logger.error(f"增加浏览量失败: {e}")
        return False
    finally:
        if "db" in locals():
            db.close()
