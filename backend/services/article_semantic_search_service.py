"""
文章语义搜索服务
基于 ChromaDB 为 news 表提供本地语义检索能力。
"""

import asyncio
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.database import SessionLocal
from models.models import News

logger = logging.getLogger(__name__)

try:
    import chromadb
    from chromadb.utils import embedding_functions

    CHROMA_AVAILABLE = True
except ImportError:
    chromadb = None
    embedding_functions = None
    CHROMA_AVAILABLE = False


class ArticleSemanticSearchService:
    """使用 ChromaDB 检索本地新闻文章。"""

    def __init__(self):
        self.collection_name = "news_articles"
        self.vector_db_path = str(Path(__file__).resolve().parent.parent / "vector_db")
        self.state_file = Path(self.vector_db_path) / "news_articles_state.json"
        self._sync_lock = asyncio.Lock()
        self._index_ready = False
        self._sync_task: Optional[asyncio.Task] = None
        self.client = None
        self.collection = None

        if CHROMA_AVAILABLE:
            self._init_collection()

    def _init_collection(self) -> None:
        """初始化 Chroma collection。"""
        Path(self.vector_db_path).mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=self.vector_db_path)
        embedding_function = embedding_functions.DefaultEmbeddingFunction()
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            embedding_function=embedding_function,
            metadata={"hnsw:space": "cosine"},
        )

    def _load_state(self) -> Dict[str, int]:
        """读取索引状态。"""
        if not self.state_file.exists():
            return {"news_count": 0, "max_news_id": 0}
        try:
            return json.loads(self.state_file.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning("读取 Chroma 状态文件失败，将重新构建: %s", exc)
            return {"news_count": 0, "max_news_id": 0}

    def _save_state(self, news_count: int, max_news_id: int) -> None:
        """保存索引状态。"""
        self.state_file.write_text(
            json.dumps({"news_count": news_count, "max_news_id": max_news_id}, ensure_ascii=False),
            encoding="utf-8",
        )

    @staticmethod
    def _build_document(news: News) -> str:
        """构建用于语义检索的文档文本。"""
        content = (news.content_text_clean or news.content_text or "").strip()
        summary = (news.summary or "").strip()
        snippet = content[:1500]
        return "\n".join(part for part in [news.title, summary, snippet] if part)

    @staticmethod
    def _build_metadata(news: News) -> Dict[str, Any]:
        """构建 Chroma 元数据。"""
        return {
            "news_id": int(news.id),
            "title": news.title or "",
            "summary": (news.summary or "")[:300],
            "url": news.detail_url or "",
            "publish_date": news.publish_time or "",
            "publisher": news.name or "",
        }

    def _load_news_rows_sync(self) -> List[News]:
        """同步加载可用于语义搜索的新闻。"""
        db = SessionLocal()
        try:
            return db.query(News).filter(
                ((News.content_text_clean.isnot(None)) & (News.content_text_clean != "")) |
                ((News.content_text.isnot(None)) & (News.content_text != ""))
            ).all()
        finally:
            db.close()

    def _load_news_rows_after_id_sync(self, last_news_id: int) -> List[News]:
        """加载指定 ID 之后的新闻，用于增量同步。"""
        db = SessionLocal()
        try:
            return db.query(News).filter(
                News.id > last_news_id,
                (
                    ((News.content_text_clean.isnot(None)) & (News.content_text_clean != "")) |
                    ((News.content_text.isnot(None)) & (News.content_text != ""))
                )
            ).order_by(News.id.asc()).all()
        finally:
            db.close()

    def _get_news_stats_sync(self) -> Dict[str, int]:
        """获取新闻表统计。"""
        db = SessionLocal()
        try:
            rows = db.query(News.id).filter(
                ((News.content_text_clean.isnot(None)) & (News.content_text_clean != "")) |
                ((News.content_text.isnot(None)) & (News.content_text != ""))
            ).all()
            ids = [int(row[0]) for row in rows if row and row[0] is not None]
            return {
                "news_count": len(ids),
                "max_news_id": max(ids) if ids else 0,
            }
        finally:
            db.close()

    def _sync_all_news_to_chroma_sync(self) -> bool:
        """同步执行全量索引构建。"""
        rows = self._load_news_rows_sync()
        if not rows:
            logger.warning("news 表中没有可用于语义搜索的文章")
            self._save_state(news_count=0, max_news_id=0)
            return True

        current_count = self.collection.count()
        if current_count == len(rows):
            max_news_id = max(int(news.id) for news in rows)
            self._save_state(news_count=len(rows), max_news_id=max_news_id)
            return True

        logger.info("开始同步本地文章到 ChromaDB，文章数=%s", len(rows))
        if current_count > 0:
            self.client.delete_collection(self.collection_name)
            self._init_collection()

        batch_size = 100
        for start in range(0, len(rows), batch_size):
            batch = rows[start:start + batch_size]
            ids = [str(news.id) for news in batch]
            documents = [self._build_document(news) for news in batch]
            metadatas = [self._build_metadata(news) for news in batch]
            self.collection.upsert(ids=ids, documents=documents, metadatas=metadatas)

        self._save_state(
            news_count=len(rows),
            max_news_id=max(int(news.id) for news in rows),
        )
        logger.info("ChromaDB 本地文章索引同步完成")
        return True

    def _sync_incremental_news_to_chroma_sync(self, last_news_id: int) -> bool:
        """增量同步新增文章。"""
        rows = self._load_news_rows_after_id_sync(last_news_id)
        if not rows:
            stats = self._get_news_stats_sync()
            self._save_state(stats["news_count"], stats["max_news_id"])
            logger.info("ChromaDB 没有新的文章需要增量同步")
            return True

        logger.info("开始增量同步本地文章到 ChromaDB，新增文章数=%s", len(rows))
        batch_size = 100
        for start in range(0, len(rows), batch_size):
            batch = rows[start:start + batch_size]
            ids = [str(news.id) for news in batch]
            documents = [self._build_document(news) for news in batch]
            metadatas = [self._build_metadata(news) for news in batch]
            self.collection.upsert(ids=ids, documents=documents, metadatas=metadatas)

        stats = self._get_news_stats_sync()
        self._save_state(stats["news_count"], stats["max_news_id"])
        logger.info("ChromaDB 本地文章增量同步完成")
        return True

    async def _build_index_background(self) -> None:
        """后台构建文章语义索引。"""
        async with self._sync_lock:
            try:
                success = await asyncio.to_thread(self._sync_news_to_chroma_sync)
                self._index_ready = success
            except Exception as exc:
                logger.error("后台构建 ChromaDB 文章索引失败: %s", exc)
            finally:
                self._sync_task = None

    def _ensure_sync_started(self) -> None:
        """确保后台索引任务已启动。"""
        if self._sync_task and not self._sync_task.done():
            return
        self._sync_task = asyncio.create_task(self._build_index_background())
        logger.info("已启动 ChromaDB 后台索引构建任务")

    def _sync_news_to_chroma_sync(self) -> bool:
        """根据状态选择全量或增量同步。"""
        state = self._load_state()
        stats = self._get_news_stats_sync()
        current_count = self.collection.count()

        if stats["news_count"] == 0:
            self._save_state(news_count=0, max_news_id=0)
            return True

        if current_count == 0:
            return self._sync_all_news_to_chroma_sync()

        if stats["news_count"] < state.get("news_count", 0):
            logger.info("检测到文章数量减少，重新执行全量 Chroma 索引构建")
            return self._sync_all_news_to_chroma_sync()

        if (
            stats["news_count"] == state.get("news_count", 0)
            and stats["max_news_id"] == state.get("max_news_id", 0)
        ):
            return True

        return self._sync_incremental_news_to_chroma_sync(state.get("max_news_id", 0))

    async def ensure_index_ready(self) -> bool:
        """确保索引就绪。首次请求不阻塞，改为后台构建。"""
        if not CHROMA_AVAILABLE or not self.collection:
            logger.warning("ChromaDB 不可用，跳过语义搜索")
            return False

        if self._index_ready:
            return True

        try:
            state = self._load_state()
            stats = self._get_news_stats_sync()
            if (
                self.collection.count() > 0
                and state.get("news_count", 0) == stats["news_count"]
                and state.get("max_news_id", 0) == stats["max_news_id"]
            ):
                self._index_ready = True
                return True
        except Exception as exc:
            logger.warning("检查 ChromaDB 索引状态失败，将改为后台构建: %s", exc)

        self._ensure_sync_started()
        return False

    async def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """执行语义搜索。"""
        if not query.strip():
            return []

        ready = await self.ensure_index_ready()
        if not ready or not self.collection:
            return []

        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=max(limit, 1),
            )
        except Exception as exc:
            logger.error("ChromaDB 语义搜索失败: %s", exc)
            return []

        documents = results.get("documents") or [[]]
        metadatas = results.get("metadatas") or [[]]
        distances = results.get("distances") or [[]]

        semantic_results: List[Dict[str, Any]] = []
        for document, metadata, distance in zip(documents[0], metadatas[0], distances[0]):
            semantic_results.append({
                "id": metadata.get("news_id"),
                "title": metadata.get("title", ""),
                "summary": metadata.get("summary", ""),
                "url": metadata.get("url", ""),
                "publishDate": metadata.get("publish_date", ""),
                "publisher": metadata.get("publisher", ""),
                "source": "local",
                "match_reason": "semantic",
                "semantic_score": round(1 - float(distance), 4),
                "semantic_snippet": document[:240] if isinstance(document, str) else "",
            })

        logger.info("ChromaDB 语义搜索 '%s' 返回 %s 条结果", query, len(semantic_results))
        return semantic_results

    def warmup_background(self) -> None:
        """应用启动后预热索引，不阻塞主流程。"""
        if not CHROMA_AVAILABLE or not self.collection:
            return
        self._ensure_sync_started()


article_semantic_search_service = ArticleSemanticSearchService()
