#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文本向量化服务
使用阿里云text-embedding-v4模型对文本进行向量化处理
"""

import json
import logging
import asyncio
from typing import List, Dict, Any, Optional
import aiohttp
from sqlalchemy.orm import Session

from config.llm_config import EMBEDDING_CONFIG
from models.models import ExternalContent

logger = logging.getLogger(__name__)


class EmbeddingService:
    """文本向量化服务"""
    
    def __init__(self):
        """初始化服务"""
        self.api_key = EMBEDDING_CONFIG["api_key"]
        self.model_name = EMBEDDING_CONFIG["model_name"]
        self.base_url = EMBEDDING_CONFIG["base_url"]
        self.chunk_size = 800  # 每块最大字符数
        self.chunk_overlap = 100  # 块之间的重叠字符数
        
    def split_text_into_chunks(self, text: str) -> List[str]:
        """
        将文本分割成多个块
        
        Args:
            text: 原始文本
            
        Returns:
            List[str]: 文本块列表
        """
        if not text or not text.strip():
            return []
        
        chunks = []
        start = 0
        text_length = len(text)
        
        while start < text_length:
            # 确定当前块的结束位置
            end = start + self.chunk_size
            
            if end >= text_length:
                # 最后一块
                chunk = text[start:].strip()
                if chunk:
                    chunks.append(chunk)
                break
            
            # 尝试在句子边界分割
            # 查找最近的句号、问号、感叹号
            split_pos = end
            for i in range(end, max(start, end - 100), -1):
                if text[i] in ['。', '！', '？', '.', '!', '?']:
                    split_pos = i + 1
                    break
            
            chunk = text[start:split_pos].strip()
            if chunk:
                chunks.append(chunk)
            
            # 下一块的起始位置（考虑重叠）
            start = split_pos - self.chunk_overlap
            if start < 0:
                start = 0
        
        logger.info(f"文本分割完成: 原长度{len(text)}, 分成{len(chunks)}块")
        return chunks
    
    async def get_embedding(self, text: str) -> Optional[List[float]]:
        """
        调用Embedding API获取文本向量
        
        Args:
            text: 文本内容
            
        Returns:
            Optional[List[float]]: 向量列表，失败返回None
        """
        try:
            url = f"{self.base_url}/embeddings"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            data = {
                "model": self.model_name,
                "input": text,
                "text_type": "document"  # 文档类型
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(url, headers=headers, json=data, timeout=30) as response:
                    if response.status == 200:
                        result = await response.json()
                        embedding = result['data'][0]['embedding']
                        logger.debug(f"获取向量成功: 维度={len(embedding)}")
                        return embedding
                    else:
                        error_text = await response.text()
                        logger.error(f"Embedding API调用失败: {response.status}, {error_text}")
                        return None
                        
        except Exception as e:
            logger.error(f"获取向量失败: {e}")
            return None
    
    async def vectorize_text(self, text: str) -> Optional[List[Dict[str, Any]]]:
        """
        对文本进行向量化处理
        
        Args:
            text: 原始文本
            
        Returns:
            Optional[List[Dict]]: 向量化结果列表，每个元素包含 {'chunk': 文本块, 'embedding': 向量}
        """
        try:
            # 1. 分割文本
            chunks = self.split_text_into_chunks(text)
            if not chunks:
                logger.warning("文本分割后无有效块")
                return None
            
            # 2. 对每个块进行向量化
            vectorized_chunks = []
            for i, chunk in enumerate(chunks):
                logger.info(f"正在向量化第{i+1}/{len(chunks)}块...")
                
                embedding = await self.get_embedding(chunk)
                if embedding:
                    vectorized_chunks.append({
                        "chunk_id": i,
                        "text": chunk,
                        "embedding": embedding,
                        "dimension": len(embedding)
                    })
                else:
                    logger.warning(f"第{i+1}块向量化失败，跳过")
                
                # 避免API调用过快
                await asyncio.sleep(0.1)
            
            logger.info(f"向量化完成: {len(vectorized_chunks)}/{len(chunks)}块成功")
            return vectorized_chunks
            
        except Exception as e:
            logger.error(f"文本向量化失败: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return None
    
    async def vectorize_external_content(
        self,
        content_id: int,
        db: Session
    ) -> Dict[str, Any]:
        """
        对上传的文件内容进行向量化并保存到数据库
        
        Args:
            content_id: 内容ID
            db: 数据库会话
            
        Returns:
            Dict: 处理结果
        """
        try:
            # 1. 获取内容
            content = db.query(ExternalContent).filter(
                ExternalContent.content_id == content_id
            ).first()
            
            if not content:
                return {
                    "success": False,
                    "error": f"内容不存在: content_id={content_id}"
                }
            
            # 2. 更新状态为处理中
            content.embedding_status = "processing"
            db.commit()
            
            # 3. 获取清洗后的文本
            text = content.content_text_clean or content.clean_content or content.content
            if not text:
                content.embedding_status = "failed"
                db.commit()
                return {
                    "success": False,
                    "error": "内容为空，无法向量化"
                }
            
            # 4. 进行向量化
            logger.info(f"开始向量化: content_id={content_id}, 文本长度={len(text)}")
            vectorized_chunks = await self.vectorize_text(text)
            
            if not vectorized_chunks:
                content.embedding_status = "failed"
                db.commit()
                return {
                    "success": False,
                    "error": "向量化失败"
                }
            
            # 5. 保存到数据库
            embedding_data_json = json.dumps(vectorized_chunks, ensure_ascii=False)
            content.embedding_data = embedding_data_json
            content.embedding_status = "completed"
            db.commit()
            
            logger.info(f"向量化完成并保存: content_id={content_id}, {len(vectorized_chunks)}个向量块")
            
            return {
                "success": True,
                "content_id": content_id,
                "chunk_count": len(vectorized_chunks),
                "embedding_status": "completed"
            }
            
        except Exception as e:
            logger.error(f"向量化处理失败: {e}")
            import traceback
            logger.error(traceback.format_exc())
            
            # 更新状态为失败
            try:
                content = db.query(ExternalContent).filter(
                    ExternalContent.content_id == content_id
                ).first()
                if content:
                    content.embedding_status = "failed"
                    db.commit()
            except:
                pass
            
            return {
                "success": False,
                "error": str(e)
            }


# 创建全局服务实例
embedding_service = EmbeddingService()


async def vectorize_uploaded_file(content_id: int, db: Session) -> Dict[str, Any]:
    """
    对上传的文件进行向量化的便捷函数
    
    Args:
        content_id: 内容ID
        db: 数据库会话
        
    Returns:
        Dict: 处理结果
    """
    return await embedding_service.vectorize_external_content(content_id, db)
