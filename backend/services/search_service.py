#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全文搜索引擎服务
基于Whoosh实现中英文全文搜索，支持关键词搜索和相关性排序
"""

import os
import logging
import shutil
from typing import List, Dict, Any, Optional
from datetime import datetime

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 导入数据库
from config.database import get_db
from models.models import News

# 导入Whoosh
try:
    from whoosh.index import create_in, exists_in, open_dir
    from whoosh.fields import Schema, TEXT, ID, DATETIME
    from whoosh.qparser import QueryParser, MultifieldParser
    from whoosh.analysis import Tokenizer, Token
    from whoosh import scoring
    WHOOSH_AVAILABLE = True
except ImportError:
    WHOOSH_AVAILABLE = False
    logger.warning("Whoosh未安装，搜索引擎功能不可用")

# 导入中文分词
try:
    import jieba
    JIEBA_AVAILABLE = True
except ImportError:
    JIEBA_AVAILABLE = False
    logger.warning("jieba未安装，将使用默认分词")


class ChineseTokenizer(Tokenizer):
    """自定义中文分词器，支持中英文混合"""
    
    def __init__(self):
        super().__init__()
    
    def __call__(self, value, positions=False, chars=False, keeporiginal=False, 
                 removestops=True, start_pos=0, start_char=0, tokenize=True, **kwargs):
        """
        分词方法
        """
        if not value:
            return
        
        # 确保是字符串
        if not isinstance(value, str):
            value = str(value)
        
        # 使用jieba进行分词
        if JIEBA_AVAILABLE:
            tokens = jieba.cut(value)
        else:
            # 简单分词：按空格和标点分词
            import re
            tokens = re.findall(r'[a-zA-Z]+|\d+|[^\s\w]', value)
        
        pos = start_pos
        char_pos = start_char
        
        for token in tokens:
            if not token or not token.strip():
                continue
            
            # 创建Token对象
            t = Token(
                text=token,
                boost=1.0,
                positions=positions,
                chars=chars,
                removestops=removestops,
                mode='query'
            )
            
            if positions:
                t.pos = pos
                pos += 1
            
            if chars:
                t.startchar = char_pos
                t.endchar = char_pos + len(token)
                char_pos += len(token)
            
            yield t


class SearchService:
    """全文搜索引擎服务"""

    def __init__(self, index_dir: str = "search_index"):
        self.index_dir = index_dir
        self.schema = None
        self.index = None

        if WHOOSH_AVAILABLE:
            self._init_index()

    def _init_index(self):
        """初始化搜索索引"""
        try:
            # 创建索引目录
            if not os.path.exists(self.index_dir):
                os.makedirs(self.index_dir)
                logger.info(f"创建索引目录: {self.index_dir}")

            # 定义索引结构 - 使用自定义中文分词器
            self.schema = Schema(
                news_id=ID(stored=True, unique=True),
                title=TEXT(stored=True, analyzer=ChineseTokenizer()),
                content=TEXT(stored=True, analyzer=ChineseTokenizer()),
                publisher=TEXT(stored=True, analyzer=ChineseTokenizer()),
                publish_time=DATETIME(stored=True)
            )

            # 打开或创建索引
            if exists_in(self.index_dir):
                self.index = open_dir(self.index_dir)
                self.schema = self.index.schema
                logger.info(f"打开已有索引: {self.index_dir}")
            else:
                self.index = create_in(self.index_dir, schema=self.schema)
                logger.info(f"创建新索引: {self.index_dir}")

        except Exception as e:
            logger.error(f"初始化索引失败: {e}")
            self.index = None

    async def build_index(self, limit: Optional[int] = None) -> Dict[str, Any]:
        """
        构建搜索索引

        Args:
            limit: 最多索引的文章数量，None表示全部

        Returns:
            索引构建结果
        """
        if not WHOOSH_AVAILABLE:
            return {
                "success": False,
                "error": "Whoosh未安装"
            }

        logger.info("开始构建搜索索引...")

        db = next(get_db())

        try:
            # 查询需要索引的文章
            query = db.query(News).filter(
                (News.content_text_clean.isnot(None) & (News.content_text_clean != "")) |
                (News.content_text.isnot(None) & (News.content_text != ""))
            )

            if limit:
                query = query.limit(limit)

            news_list = query.all()

            if not news_list:
                logger.warning("没有需要索引的文章")
                return {
                    "success": True,
                    "indexed_count": 0,
                    "message": "没有需要索引的文章"
                }

            # 删除现有索引目录并重新创建
            if os.path.exists(self.index_dir):
                shutil.rmtree(self.index_dir)
            os.makedirs(self.index_dir)
            self.index = create_in(self.index_dir, schema=self.schema)

            # 写入索引 - 使用批量提交避免内存问题
            success_count = 0
            batch_size = 20  # 减小批次大小
            total_batches = (len(news_list) + batch_size - 1) // batch_size
            
            for batch_idx in range(total_batches):
                start_idx = batch_idx * batch_size
                end_idx = min(start_idx + batch_size, len(news_list))
                batch = news_list[start_idx:end_idx]
                
                # 为每个批次创建新的writer
                writer = self.index.writer()
                batch_success = 0
                
                try:
                    for news in batch:
                        try:
                            # 数据验证
                            if not news.title or not news.title.strip():
                                logger.warning(f"跳过空标题文章 (ID: {news.id})")
                                continue
                            
                            # 优先使用清洗后的内容，如果为空则使用原始内容
                            content_to_index = None
                            if news.content_text_clean and news.content_text_clean.strip():
                                content_to_index = news.content_text_clean
                            elif news.content_text and news.content_text.strip():
                                content_to_index = news.content_text
                            
                            if not content_to_index:
                                logger.warning(f"跳过空内容文章 (ID: {news.id})")
                                continue

                            # 安全处理news_id
                            news_id_str = str(news.id)

                            # 添加文档
                            writer.add_document(
                                news_id=news_id_str,
                                title=news.title,
                                content=content_to_index,
                                publisher=news.name or "",
                                publish_time=news.publish_time or datetime.now()
                            )
                            batch_success += 1
                        except Exception as e:
                            logger.error(f"索引文章失败 (ID: {news.id}): {e}")
                            continue
                    
                    # 提交当前批次
                    writer.commit()
                    success_count += batch_success
                    logger.info(f"批次 {batch_idx + 1}/{total_batches} 完成，成功索引 {batch_success} 篇文章")
                except Exception as e:
                    logger.error(f"批次 {batch_idx + 1}/{total_batches} 提交失败: {e}")
                    try:
                        writer.cancel()
                    except:
                        pass
                    continue

            logger.info(f"索引构建完成，成功索引 {success_count}/{len(news_list)} 篇文章")

            return {
                "success": True,
                "indexed_count": success_count,
                "message": f"成功索引 {success_count} 篇文章"
            }

        except Exception as e:
            logger.error(f"构建索引失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
        finally:
            db.close()

    async def search(
        self,
        query: str,
        limit: int = 10,
        search_fields: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        搜索新闻

        Args:
            query: 搜索关键词（支持中英文）
            limit: 返回结果数量
            search_fields: 搜索字段列表，默认搜索标题和内容

        Returns:
            搜索结果列表（只包含标题）
        """
        if not WHOOSH_AVAILABLE or not self.index:
            logger.error("搜索引擎不可用")
            return []

        if not query or not query.strip():
            return []

        try:
            # 使用搜索器
            with self.index.searcher() as searcher:
                # 设置搜索字段
                if search_fields is None:
                    search_fields = ["title", "content"]

                # 创建查询解析器
                parser = MultifieldParser(search_fields, self.index.schema)

                # 解析查询
                query_obj = parser.parse(query)

                # 执行搜索
                results = searcher.search(
                    query_obj,
                    limit=limit,
                    scored=True,
                    terms=True
                )

                # 格式化结果（只返回标题）
                formatted_results = []
                for hit in results:
                    formatted_results.append({
                        "title": hit.get("title", "")
                    })

                logger.info(f"搜索 '{query}' 找到 {len(formatted_results)} 条结果")

                return formatted_results

        except Exception as e:
            logger.error(f"搜索失败: {e}")
            return []

    async def search_with_details(
        self,
        query: str,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        搜索新闻并返回详细信息

        Args:
            query: 搜索关键词
            limit: 返回结果数量

        Returns:
            包含详细信息的搜索结果
        """
        # 先进行基础搜索
        search_results = await self.search(query, limit)

        if not search_results:
            return []

        # 获取详细信息
        db = next(get_db())

        try:
            # 通过标题查找完整信息
            titles = [result["title"] for result in search_results]
            news_list = db.query(News).filter(News.title.in_(titles)).all()

            # 创建标题到新闻的映射
            news_map = {news.title: news for news in news_list}

            # 合并搜索结果和详细信息
            detailed_results = []
            for result in search_results:
                news = news_map.get(result["title"])
                if news:
                    detailed_results.append({
                        "id": news.id,
                        "title": news.title,
                        "summary": news.summary,
                        "url": news.detail_url,
                        "publishDate": news.publish_time,
                        "publisher": news.name
                    })

            return detailed_results

        except Exception as e:
            logger.error(f"获取详细信息失败: {e}")
            return search_results
        finally:
            db.close()

    async def suggest(self, query: str, limit: int = 5) -> List[str]:
        """
        搜索建议（自动补全）

        Args:
            query: 输入的查询词
            limit: 返回建议数量

        Returns:
            建议词列表
        """
        if not WHOOSH_AVAILABLE or not self.index:
            return []

        if not query or len(query) < 2:
            return []

        try:
            with self.index.searcher() as searcher:
                # 使用标题字段进行前缀搜索
                from whoosh.query import Prefix
                query_obj = Prefix("title", query)

                results = searcher.search(query_obj, limit=limit)

                # 提取标题作为建议
                suggestions = []
                seen_titles = set()

                for hit in results:
                    title = hit.get("title", "")
                    if title and title not in seen_titles:
                        suggestions.append(title)
                        seen_titles.add(title)

                return suggestions

        except Exception as e:
            logger.error(f"生成搜索建议失败: {e}")
            return []

    def get_index_stats(self) -> Dict[str, Any]:
        """
        获取索引统计信息

        Returns:
            索引统计
        """
        if not WHOOSH_AVAILABLE or not self.index:
            return {
                "success": False,
                "error": "索引不可用"
            }

        try:
            with self.index.searcher() as searcher:
                doc_count = searcher.doc_count()
                field_names = self.index.schema.names()

                return {
                    "success": True,
                    "doc_count": doc_count,
                    "fields": field_names,
                    "index_dir": self.index_dir
                }

        except Exception as e:
            logger.error(f"获取索引统计失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }


# 创建全局服务实例
search_service = SearchService()


# ==================== 便捷函数 ====================

async def build_search_index(limit: Optional[int] = None) -> Dict[str, Any]:
    """
    便捷函数：构建搜索索引

    Args:
        limit: 最多索引的文章数量

    Returns:
        索引构建结果
    """
    service = SearchService()
    return await service.build_index(limit)


async def search_news(
    query: str,
    limit: int = 10,
    with_details: bool = True
) -> List[Dict[str, Any]]:
    """
    便捷函数：搜索新闻

    Args:
        query: 搜索关键词
        limit: 返回结果数量
        with_details: 是否包含详细信息

    Returns:
        搜索结果
    """
    service = SearchService()

    if with_details:
        return await service.search_with_details(query, limit)
    else:
        return await service.search(query, limit)


if __name__ == "__main__":
    import asyncio

    async def test():
        service = SearchService()

        # 测试构建索引
        print("开始构建索引...")
        result = await service.build_index(limit=100)
        print(f"索引构建结果: {result}")

        # 测试中文搜索
        print("\n开始测试中文搜索...")
        results = await service.search("中国", limit=5)
        print(f"中文搜索结果: {len(results)} 条")
        for i, result in enumerate(results, 1):
            print(f"{i}. {result['title']}")

        # 测试英文搜索
        print("\n开始测试英文搜索...")
        results = await service.search("China", limit=5)
        print(f"英文搜索结果: {len(results)} 条")
        for i, result in enumerate(results, 1):
            print(f"{i}. {result['title']}")

        # 测试搜索建议
        print("\n测试搜索建议...")
        suggestions = await service.suggest("中", limit=5)
        print(f"建议: {suggestions}")

        # 索引统计
        print("\n索引统计:")
        stats = service.get_index_stats()
        print(stats)

    asyncio.run(test())
