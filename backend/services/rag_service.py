# rag_service.py - RAG向量化与知识库隔离检索服务

import json
import logging
import asyncio
from typing import List, Dict, Optional, Tuple
import numpy as np
import requests
from sqlalchemy.orm import Session
from openai import OpenAI
import dashscope
import chromadb
import uuid
from datetime import datetime

from models.models import KnowledgeItem as KnowledgeItemModel, IndexTask
from config.llm_config import get_model_config

logger = logging.getLogger(__name__)


class RAGService:
    """RAG向量化与知识库隔离检索服务"""
    
    def __init__(self):
        """初始化服务"""
        embedding_config = get_model_config("embedding")
        rerank_config = get_model_config("rerank")
        
        self.embedding_api_key = embedding_config["api_key"]
        self.embedding_model = embedding_config["model_name"]
        self.rerank_model = rerank_config["model_name"]
        self.embedding_base_url = embedding_config["base_url"]
        
        # 初始化OpenAI客户端用于embedding
        self.embedding_client = OpenAI(
            api_key=self.embedding_api_key,
            base_url=self.embedding_base_url
        )
        
        # 设置dashscope API key
        dashscope.api_key = self.embedding_api_key
        
        # 初始化Chroma向量数据库
        self.vector_db = chromadb.PersistentClient(path="./vector_db")
        
        # 创建或获取集合
        self.collection = self.vector_db.get_or_create_collection(
            name="knowledge_base",
            metadata={"hnsw:space": "cosine"}
        )
        
    def set_embedding_config(self, api_key: str = None, model: str = None):
        """设置embedding配置（可选，不传参数则使用默认配置）"""
        if api_key is None and model is None:
            # 使用默认配置
            embedding_config = get_model_config("embedding")
            self.embedding_api_key = embedding_config["api_key"]
            self.embedding_model = embedding_config["model_name"]
            self.embedding_base_url = embedding_config["base_url"]
        else:
            # 使用传入的配置
            if api_key:
                self.embedding_api_key = api_key
            if model:
                self.embedding_model = model
        
        # 更新OpenAI客户端
        self.embedding_client = OpenAI(
            api_key=self.embedding_api_key,
            base_url=self.embedding_base_url
        )
        # 更新dashscope API key
        dashscope.api_key = self.embedding_api_key
    
    def split_text(self, text, chunk_size=1000, chunk_overlap=200):
        """轻量文本分块，避免为普通切分加载 sentence-transformers/torch。"""
        if not text:
            return []

        separators = ["\n\n", "\n", "。", "！", "？", ".", "!", "?"]
        parts = [text]
        for separator in separators:
            next_parts = []
            for part in parts:
                if len(part) <= chunk_size:
                    next_parts.append(part)
                else:
                    split_parts = part.split(separator)
                    for index, split_part in enumerate(split_parts):
                        if split_part:
                            suffix = separator if index < len(split_parts) - 1 else ""
                            next_parts.append(split_part + suffix)
            parts = next_parts

        chunks = []
        current = ""
        for part in parts:
            if len(part) > chunk_size:
                if current.strip():
                    chunks.append(current.strip())
                    current = ""
                start = 0
                while start < len(part):
                    chunks.append(part[start:start + chunk_size].strip())
                    start += max(1, chunk_size - chunk_overlap)
                continue

            if len(current) + len(part) > chunk_size:
                if current.strip():
                    chunks.append(current.strip())
                overlap_text = current[-chunk_overlap:] if chunk_overlap > 0 else ""
                current = overlap_text + part
            else:
                current += part

        if current.strip():
            chunks.append(current.strip())

        return [chunk for chunk in chunks if chunk]
    
    async def get_existing_chunk_ids(self, knowledge_base_id: int, document_id: int) -> set:
        """获取向量数据库中已存在的文档分块ID"""
        try:
            # 查询该文档的所有分块
            results = self.collection.get(
                where={
                    "knowledge_base_id": knowledge_base_id,
                    "document_id": document_id
                }
            )
            return set(results.get('ids', []))
        except Exception as e:
            logger.error(f"获取现有分块ID失败: {e}")
            return set()
    
    async def get_knowledge_item(self, knowledge_base_id: int, document_id: int, db: Session) -> Optional[Dict]:
        """获取单个知识库条目"""
        item = db.query(KnowledgeItemModel).filter(
            KnowledgeItemModel.knowledge_base_id == knowledge_base_id,
            KnowledgeItemModel.item_id == document_id
        ).first()
        
        if item:
            # 优先使用clean_content
            content = item.clean_content or item.content or ""
            if content:
                return {
                    'item_id': item.item_id,
                    'title': item.title,
                    'content': content,
                    'created_at': item.created_at,
                    'status': item.status
                }
        return None
    
    async def get_knowledge_items(self, knowledge_base_id: int, db: Session) -> List[Dict]:
        """获取知识库条目"""
        items = db.query(KnowledgeItemModel).filter(
            KnowledgeItemModel.knowledge_base_id == knowledge_base_id
        ).all()
        
        result = []
        for item in items:
            # 优先使用clean_content
            content = item.clean_content or item.content or ""
            if content:
                result.append({
                    'item_id': item.item_id,
                    'title': item.title,
                    'content': content,
                    'created_at': item.created_at,
                    'status': item.status
                })
        
        logger.info(f"获取到知识库条目数: {len(result)}")
        return result
    
    async def generate_embedding(self, text: str) -> Optional[List[float]]:
        """生成文本向量"""
        try:
            logger.info(f"开始生成向量，文本长度: {len(text)}")
            
            # 使用OpenAI客户端调用embedding API
            completion = self.embedding_client.embeddings.create(
                model=self.embedding_model,
                input=text
            )
            
            logger.info(f"Embedding API响应成功")
            
            # 获取embedding向量
            embedding = completion.data[0].embedding
            
            logger.info(f"生成向量成功，维度: {len(embedding)}")
            return embedding
            
        except Exception as e:
            logger.error(f"生成向量失败: {e}")
            return None
    
    async def rerank_documents(self, query: str, documents: List[str]) -> List[Tuple[str, float]]:
        """重排文档"""
        try:
            logger.info(f"开始重排文档，查询长度: {len(query)}, 文档数量: {len(documents)}")
            
            # 使用dashscope SDK调用rerank API
            resp = dashscope.TextReRank.call(
                model=self.rerank_model,
                query=query,
                documents=documents,
                top_n=len(documents),
                return_documents=True
            )
            
            logger.info(f"Rerank API响应成功")
            
            if resp.status_code == 200:
                reranked = []
                
                for item in resp.output.results:
                    doc_idx = item.index
                    score = item.relevance_score
                    if doc_idx is not None and score is not None and doc_idx < len(documents):
                        reranked.append((documents[doc_idx], score))
                
                logger.info(f"重排完成，返回 {len(reranked)} 个文档")
                return reranked
            else:
                logger.error(f"重排失败: {resp.code}, {resp.message}")
                # 失败时返回原始文档
                return [(doc, 0.0) for doc in documents]
            
        except Exception as e:
            logger.error(f"重排失败: {e}")
            # 失败时返回原始文档
            return [(doc, 0.0) for doc in documents]
    
    async def embed_and_store_single_document(self, knowledge_base_id: int, document_id: int, db: Session) -> bool:
        """单文档向量化并存储到向量数据库"""
        try:
            # 获取文档信息
            item = await self.get_knowledge_item(knowledge_base_id, document_id, db)
            if not item:
                logger.error(f"文档不存在: knowledge_base_id={knowledge_base_id}, document_id={document_id}")
                return False
            
            content = item['content']
            title = item['title']
            
            # 文本分块
            chunks = self.split_text(content)
            logger.info(f"文档 {title[:30]}... 被切分为 {len(chunks)} 个块")
            
            # 删除该文档的现有分块
            existing_chunk_ids = await self.get_existing_chunk_ids(knowledge_base_id, document_id)
            if existing_chunk_ids:
                self.collection.delete(ids=list(existing_chunk_ids))
                logger.info(f"删除了 {len(existing_chunk_ids)} 个现有分块")
            
            # 准备嵌入数据
            documents = []
            metadatas = []
            ids = []
            embeddings = []
            
            for i, chunk in enumerate(chunks):
                # 为每个分块生成唯一ID
                chunk_id = f"{knowledge_base_id}_{document_id}_{i}"
                
                # 构建分块内容
                chunk_content = {
                    'chunk_text': chunk,
                    'document_id': document_id,
                    'chunk_index': i,
                    'total_chunks': len(chunks)
                }
                
                # 生成嵌入向量（使用分块内容）
                embedding = await self.generate_embedding(chunk)
                if not embedding:
                    logger.error(f"生成分块向量失败，跳过该分块")
                    continue
                
                # 添加到批次
                documents.append(json.dumps(chunk_content))
                metadatas.append({
                    'knowledge_base_id': knowledge_base_id,
                    'document_id': document_id,
                    'document_name': title,
                    'chunk_index': i,
                    'total_chunks': len(chunks),
                    'source': 'knowledge_base',
                    'page': 0,
                    'create_time': datetime.now().isoformat()
                })
                ids.append(chunk_id)
                embeddings.append(embedding)
                
                logger.info(f"已向量化分块 {i+1}/{len(chunks)}: {chunk[:50]}...")
            
            # 如果有分块，存储到向量数据库
            if documents:
                self.collection.add(
                    documents=documents,
                    metadatas=metadatas,
                    ids=ids,
                    embeddings=embeddings
                )
                
                logger.info(f"成功存储 {len(documents)} 个分块到向量数据库")
                
                # 更新文档状态为已索引
                db_item = db.query(KnowledgeItemModel).filter(
                    KnowledgeItemModel.knowledge_base_id == knowledge_base_id,
                    KnowledgeItemModel.item_id == document_id
                ).first()
                if db_item:
                    db_item.status = "indexed"
                    db.commit()
                
                return True
            else:
                logger.error("没有分块需要向量化")
                # 更新文档状态为失败
                db_item = db.query(KnowledgeItemModel).filter(
                    KnowledgeItemModel.knowledge_base_id == knowledge_base_id,
                    KnowledgeItemModel.item_id == document_id
                ).first()
                if db_item:
                    db_item.status = "failed"
                    db.commit()
                return False
            
        except Exception as e:
            logger.error(f"单文档向量化失败: {e}")
            # 更新文档状态为失败
            db_item = db.query(KnowledgeItemModel).filter(
                KnowledgeItemModel.knowledge_base_id == knowledge_base_id,
                KnowledgeItemModel.item_id == document_id
            ).first()
            if db_item:
                db_item.status = "failed"
                db.commit()
            return False
    
    async def delete_document_vectors(self, knowledge_base_id: int, document_id: int) -> bool:
        """删除文档的向量数据"""
        try:
            # 删除该文档的所有分块
            existing_chunk_ids = await self.get_existing_chunk_ids(knowledge_base_id, document_id)
            if existing_chunk_ids:
                self.collection.delete(ids=list(existing_chunk_ids))
                logger.info(f"删除了 {len(existing_chunk_ids)} 个分块向量")
                return True
            else:
                logger.info("没有要删除的分块向量")
                return True
        except Exception as e:
            logger.error(f"删除文档向量失败: {e}")
            return False
    
    async def retrieve_documents(self, knowledge_base_id: int, query: str, db: Session, top_k: int = 10) -> List[Dict]:
        """使用向量数据库检索文档（支持分块文档）"""
        try:
            logger.info(f"开始检索: knowledge_base_id={knowledge_base_id}, query={query[:50]}...")
            
            # 1. 生成查询向量
            query_embedding = await self.generate_embedding(query)
            if not query_embedding:
                logger.warning("生成查询向量失败")
                # 降级方案：返回所有文档
                items = await self.get_knowledge_items(knowledge_base_id, db)
                return items[:top_k]
            
            # 2. 使用向量数据库检索（获取更多结果用于重排序）
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k * 3,  # 获取更多结果用于重排序
                where={
                    "knowledge_base_id": knowledge_base_id  # 按知识库ID过滤
                }
            )
            
            # 3. 构建初步结果
            initial_results = []
            if results['documents'] and results['documents'][0]:
                for i, (doc, meta, score) in enumerate(zip(
                    results['documents'][0],
                    results['metadatas'][0],
                    results['distances'][0]
                )):
                    # 距离转换为相似度得分（余弦相似度）
                    relevance_score = 1 - score
                    
                    # 解析分块内容
                    try:
                        chunk_content = json.loads(doc)
                        chunk_text = chunk_content.get('chunk_text', '')
                        document_id = chunk_content.get('document_id', 0)
                        chunk_index = chunk_content.get('chunk_index', 0)
                        total_chunks = chunk_content.get('total_chunks', 0)
                    except json.JSONDecodeError:
                        # 如果解析失败，使用原始文档
                        chunk_text = doc
                        document_id = meta.get('document_id', 0)
                        chunk_index = meta.get('chunk_index', 0)
                        total_chunks = meta.get('total_chunks', 0)
                    
                    initial_results.append({
                        'document_id': document_id,
                        'document_name': meta.get('document_name', ''),
                        'chunk_text': chunk_text,
                        'chunk_index': chunk_index,
                        'total_chunks': total_chunks,
                        'relevance_score': float(relevance_score),
                        'distance': float(score)
                    })
            
            # 如果向量数据库中没有结果，使用降级方案
            if not initial_results:
                logger.warning("向量数据库中没有结果，使用降级方案")
                items = await self.get_knowledge_items(knowledge_base_id, db)
                return items[:top_k]
            
            # 4. 按文档分组，合并相关分块
            document_groups = {}
            for item in initial_results:
                doc_id = item['document_id']
                if doc_id not in document_groups:
                    document_groups[doc_id] = {
                        'document_id': doc_id,
                        'document_name': item['document_name'],
                        'chunks': [],
                        'total_chunks': item['total_chunks'],
                        'max_relevance_score': item['relevance_score'],
                        'average_relevance_score': item['relevance_score'],
                        'chunk_count': 1
                    }
                else:
                    document_groups[doc_id]['chunks'].append(item['chunk_text'])
                    document_groups[doc_id]['max_relevance_score'] = max(document_groups[doc_id]['max_relevance_score'], item['relevance_score'])
                    document_groups[doc_id]['average_relevance_score'] = (
                        document_groups[doc_id]['average_relevance_score'] * document_groups[doc_id]['chunk_count'] + item['relevance_score']
                    ) / (document_groups[doc_id]['chunk_count'] + 1)
                    document_groups[doc_id]['chunk_count'] += 1
            
            # 5. 准备重排序的文档文本
            doc_texts = []
            doc_info = []
            for doc_id, info in document_groups.items():
                # 构建文档文本，包含标题和前几个相关分块
                chunks_text = '\n'.join(info['chunks'][:3])  # 取前3个分块
                doc_text = f"标题: {info['document_name']}\n内容: {chunks_text}"
                doc_texts.append(doc_text)
                doc_info.append(info)
            
            # 6. 重排序
            reranked = await self.rerank_documents(query, doc_texts)
            
            # 7. 构建重排序后的结果
            reranked_results = []
            for doc_text, score in reranked:
                # 找到对应的文档信息
                for info in doc_info:
                    chunks_text = '\n'.join(info['chunks'][:3])
                    if f"标题: {info['document_name']}\n内容: {chunks_text}" == doc_text:
                        # 从数据库获取完整信息
                        db_item = await self.get_knowledge_item(knowledge_base_id, info['document_id'], db)
                        if db_item:
                            final_result = {
                                'item_id': info['document_id'],
                                'title': info['document_name'],
                                'content': db_item['content'],
                                'chunks': info['chunks'],
                                'total_chunks': info['total_chunks'],
                                'relevance_score': float(score),  # 使用重排序后的得分
                                'created_at': db_item['created_at']
                            }
                            reranked_results.append(final_result)
                            break
                
                if len(reranked_results) >= top_k:
                    break
            
            # 如果重排序失败，使用原始结果
            if not reranked_results:
                logger.warning("重排序失败，使用原始结果")
                # 按平均相关度排序文档组
                sorted_groups = sorted(document_groups.values(), key=lambda x: x['average_relevance_score'], reverse=True)
                
                # 构建最终结果
                for info in sorted_groups[:top_k]:
                    # 从数据库获取完整信息
                    db_item = await self.get_knowledge_item(knowledge_base_id, info['document_id'], db)
                    if db_item:
                        final_result = {
                            'item_id': info['document_id'],
                            'title': info['document_name'],
                            'content': db_item['content'],
                            'chunks': info['chunks'],
                            'total_chunks': info['total_chunks'],
                            'relevance_score': info['average_relevance_score'],
                            'created_at': db_item['created_at']
                        }
                        reranked_results.append(final_result)
            
            logger.info(f"检索完成，返回 {len(reranked_results)} 个文档")
            return reranked_results
            
        except Exception as e:
            logger.error(f"检索失败: {e}")
            # 异常时返回所有文档
            items = await self.get_knowledge_items(knowledge_base_id, db)
            return items[:top_k]
    
    async def process_index_task(self, task_id: str, db: Session) -> bool:
        """处理索引任务"""
        try:
            # 获取任务信息
            task = db.query(IndexTask).filter(IndexTask.task_id == task_id).first()
            if not task:
                logger.error(f"任务不存在: {task_id}")
                return False
            
            # 更新任务状态为执行中
            task.status = "running"
            task.start_time = datetime.now()
            db.commit()
            
            knowledge_base_id = task.knowledge_base_id
            document_id = task.document_id
            task_type = task.task_type
            
            logger.info(f"开始处理索引任务: {task_type}, knowledge_base_id={knowledge_base_id}, document_id={document_id}")
            
            if task_type in ["add", "update"]:
                # 添加或更新文档
                success = await self.embed_and_store_single_document(knowledge_base_id, document_id, db)
            elif task_type == "delete":
                # 删除文档
                success = await self.delete_document_vectors(knowledge_base_id, document_id)
                # 更新文档状态为待处理
                db_item = db.query(KnowledgeItemModel).filter(
                    KnowledgeItemModel.knowledge_base_id == knowledge_base_id,
                    KnowledgeItemModel.item_id == document_id
                ).first()
                if db_item:
                    db_item.status = "pending"
                    db.commit()
            else:
                logger.error(f"未知任务类型: {task_type}")
                success = False
            
            # 更新任务状态
            task.status = "completed" if success else "failed"
            task.end_time = datetime.now()
            if not success:
                task.error_message = f"任务执行失败: {task_type}"
            db.commit()
            
            logger.info(f"索引任务处理完成: {task_type}, success={success}")
            return success
            
        except Exception as e:
            logger.error(f"处理索引任务失败: {e}")
            # 更新任务状态为失败
            task = db.query(IndexTask).filter(IndexTask.task_id == task_id).first()
            if task:
                task.status = "failed"
                task.error_message = str(e)
                task.end_time = datetime.now()
                db.commit()
            return False
    
    async def save_retrieval_results(self, user_id: int, knowledge_base_id: int, query: str, results: List[Dict], db: Session) -> None:
        """保存检索结果到数据库"""
        try:
            from models.models import RetrievalResult
            
            for result in results:
                retrieval = RetrievalResult(
                    user_id=user_id,
                    knowledge_base_id=knowledge_base_id,
                    query_text=query,
                    item_id=result['item_id'],
                    article_title=result['title'],
                    article_content=result['content'],
                    relevance_score=result.get('relevance_score', 0)
                )
                db.add(retrieval)
            
            db.commit()
            logger.info(f"保存检索结果成功: {len(results)} 条")
            
        except Exception as e:
            logger.error(f"保存检索结果失败: {e}")
            db.rollback()


# 创建全局服务实例
rag_service = RAGService()


async def retrieve_documents(
    knowledge_base_id: int,
    query: str,
    db: Session,
    user_id: Optional[int] = None,
    top_k: int = 10
) -> List[Dict]:
    """检索文档"""
    # 调用服务
    results = await rag_service.retrieve_documents(
        knowledge_base_id=knowledge_base_id,
        query=query,
        db=db,
        top_k=top_k
    )
    
    # 保存检索结果
    if user_id:
        await rag_service.save_retrieval_results(
            user_id=user_id,
            knowledge_base_id=knowledge_base_id,
            query=query,
            results=results,
            db=db
        )
    
    return results


async def process_index_task(task_id: str, db: Session) -> bool:
    """处理索引任务"""
    return await rag_service.process_index_task(task_id, db)
