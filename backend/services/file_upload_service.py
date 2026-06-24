#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件上传处理服务
整合文本提取、图片提取、内容清洗、向量化等功能
"""

import os
import io
import base64
import json
import logging
import uuid
import asyncio
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime

import numpy as np
from PIL import Image

# 文档处理库
try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

try:
    from docx import Document
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False

# 导入清洗器
from utils.news_cleaner import NewsCleaner

# 导入数据库模型
from sqlalchemy.orm import Session
from models.models import ExternalContent, KnowledgeItem

logger = logging.getLogger(__name__)


class FileUploadService:
    """文件上传处理服务"""
    
    def __init__(self):
        """初始化服务"""
        self.ocr_reader = None
        self.cleaner = NewsCleaner()
        
    def _get_ocr_reader(self):
        """获取OCR引擎实例（延迟加载）"""
        if self.ocr_reader is None and EASYOCR_AVAILABLE:
            try:
                logger.info("正在初始化EasyOCR...")
                self.ocr_reader = easyocr.Reader(['ch_sim', 'en'], gpu=False)
                logger.info("EasyOCR初始化成功")
            except Exception as e:
                logger.error(f"EasyOCR初始化失败: {e}")
                self.ocr_reader = None
        return self.ocr_reader
    
    def extract_text_from_pdf(self, file_path: str) -> Tuple[str, List[Dict]]:
        """
        从PDF提取文本和图片
        
        Args:
            file_path: PDF文件路径
            
        Returns:
            Tuple[str, List[Dict]]: (文本内容, 图片列表)
        """
        if not PYMUPDF_AVAILABLE:
            raise RuntimeError("PyMuPDF未安装，无法处理PDF文件")
        
        try:
            doc = fitz.open(file_path)
            text_list = []
            images = []
            
            for page_num in range(len(doc)):
                page = doc[page_num]
                
                # 1. 提取文本
                page_text = page.get_text()
                
                if page_text.strip():
                    # 如果直接提取到文本，使用它
                    text_list.append(f"【第{page_num + 1}页】\n{page_text.strip()}")
                else:
                    # 如果是扫描版PDF，转换为图片后OCR识别
                    ocr = self._get_ocr_reader()
                    if ocr:
                        # 将PDF页面转换为图片（300 DPI）
                        mat = fitz.Matrix(300/72, 300/72)
                        pix = page.get_pixmap(matrix=mat)
                        img_bytes = pix.tobytes("png")
                        
                        # 使用OCR识别
                        ocr_text = self._perform_ocr(img_bytes)
                        if ocr_text.strip():
                            text_list.append(f"【第{page_num + 1}页】\n{ocr_text.strip()}")
                
                # 2. 提取图片
                image_list = page.get_images(full=True)
                for img_index, img_info in enumerate(image_list):
                    try:
                        xref = img_info[0]
                        base_image = doc.extract_image(xref)
                        image_bytes = base_image["image"]
                        image_ext = base_image["ext"]
                        
                        # 转换为Base64
                        image_base64 = base64.b64encode(image_bytes).decode('utf-8')
                        
                        images.append({
                            "page": page_num + 1,
                            "index": img_index + 1,
                            "format": image_ext,
                            "base64": f"data:image/{image_ext};base64,{image_base64}",
                            "size": len(image_bytes)
                        })
                    except Exception as e:
                        logger.warning(f"提取PDF图片失败 (页{page_num + 1}, 图{img_index + 1}): {e}")
            
            doc.close()
            
            text_content = "\n\n".join(text_list)
            logger.info(f"PDF提取完成: {len(text_content)}字符, {len(images)}张图片")
            
            return text_content, images
            
        except Exception as e:
            logger.error(f"PDF提取失败: {e}")
            raise RuntimeError(f"PDF提取失败: {str(e)}")
    
    def extract_text_from_word(self, file_path: str) -> Tuple[str, List[Dict]]:
        """
        从Word文档提取文本和图片
        
        Args:
            file_path: Word文件路径
            
        Returns:
            Tuple[str, List[Dict]]: (文本内容, 图片列表)
        """
        if not DOCX_AVAILABLE:
            raise RuntimeError("python-docx未安装，无法处理Word文件")
        
        try:
            doc = Document(file_path)
            text_list = []
            images = []
            
            # 1. 提取文本
            for para in doc.paragraphs:
                if para.text.strip():
                    text_list.append(para.text.strip())
            
            # 2. 提取图片
            for rel in doc.part.rels.values():
                if "image" in rel.target_ref:
                    try:
                        image_data = rel.target_part.blob
                        image_ext = rel.target_ref.split('.')[-1].lower()
                        
                        # 转换为Base64
                        image_base64 = base64.b64encode(image_data).decode('utf-8')
                        
                        images.append({
                            "format": image_ext,
                            "base64": f"data:image/{image_ext};base64,{image_base64}",
                            "size": len(image_data)
                        })
                    except Exception as e:
                        logger.warning(f"提取Word图片失败: {e}")
            
            text_content = "\n".join(text_list)
            logger.info(f"Word提取完成: {len(text_content)}字符, {len(images)}张图片")
            
            return text_content, images
            
        except Exception as e:
            logger.error(f"Word提取失败: {e}")
            raise RuntimeError(f"Word提取失败: {str(e)}")
    
    def extract_text_from_txt(self, file_path: str) -> Tuple[str, List[Dict]]:
        """
        从TXT文件提取文本
        
        Args:
            file_path: TXT文件路径
            
        Returns:
            Tuple[str, List[Dict]]: (文本内容, 空图片列表)
        """
        try:
            # 尝试UTF-8编码
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    text_content = f.read()
            except UnicodeDecodeError:
                # 尝试GBK编码
                try:
                    with open(file_path, 'r', encoding='gbk') as f:
                        text_content = f.read()
                except Exception:
                    raise RuntimeError("TXT文件编码格式不支持，请使用UTF-8或GBK编码")
            
            if not text_content.strip():
                raise RuntimeError("TXT文件无有效文本内容")
            
            logger.info(f"TXT提取完成: {len(text_content)}字符")
            
            return text_content, []
            
        except Exception as e:
            logger.error(f"TXT提取失败: {e}")
            raise
    
    def _perform_ocr(self, image_bytes: bytes) -> str:
        """对图片字节数据进行OCR识别"""
        ocr = self._get_ocr_reader()
        if not ocr:
            raise RuntimeError("OCR引擎未初始化")
        
        try:
            # 将字节数据转换为numpy数组
            image = Image.open(io.BytesIO(image_bytes))
            img_array = np.array(image)
            
            # 使用EasyOCR识别
            result = ocr.readtext(img_array)
            
            if result:
                # 提取所有识别到的文本
                texts = [item[1] for item in result]
                return '\n'.join(texts)
            return ""
        except Exception as e:
            logger.error(f"OCR识别失败: {e}")
            raise RuntimeError(f"OCR识别失败: {str(e)}")
    
    def clean_content(self, text_content: str) -> str:
        """
        清洗文本内容（复用NewsCleaner）
        
        Args:
            text_content: 原始文本内容
            
        Returns:
            str: 清洗后的文本内容
        """
        try:
            cleaned_content = self.cleaner.clean_content(text_content)
            logger.info(f"内容清洗完成: 原长度{len(text_content)}, 清洗后{len(cleaned_content)}")
            return cleaned_content
        except Exception as e:
            logger.error(f"内容清洗失败: {e}")
            # 如果清洗失败，返回原始内容
            return text_content
    
    def process_uploaded_file(
        self,
        file_path: str,
        file_type: str,
        user_id: int,
        knowledge_base_id: Optional[int] = None,
        title: Optional[str] = None,
        db: Session = None
    ) -> Dict[str, Any]:
        """
        处理上传的文件（完整流程）
        
        Args:
            file_path: 文件路径
            file_type: 文件类型（pdf/docx/txt）
            user_id: 用户ID
            knowledge_base_id: 知识库ID（可选）
            title: 标题（可选）
            db: 数据库会话
            
        Returns:
            Dict: 处理结果
        """
        try:
            logger.info(f"开始处理上传文件: {file_path}, 类型: {file_type}")
            
            # 1. 提取文本和图片
            if file_type == 'pdf':
                text_content, images = self.extract_text_from_pdf(file_path)
            elif file_type == 'docx':
                text_content, images = self.extract_text_from_word(file_path)
            elif file_type == 'txt':
                text_content, images = self.extract_text_from_txt(file_path)
            else:
                raise ValueError(f"不支持的文件类型: {file_type}")
            
            # 2. 清洗内容
            content_text_clean = self.clean_content(text_content)
            
            # 3. 生成标题
            if not title:
                lines = text_content.strip().split('\n')
                title = lines[0][:200] if lines[0].strip() else os.path.basename(file_path)
            
            # 4. 准备图片数据
            image_data_json = json.dumps(images, ensure_ascii=False) if images else None
            
            # 5. 保存到数据库
            external_content_id = str(uuid.uuid4())
            upload_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            ext_content = ExternalContent(
                external_content_id=external_content_id,
                knowledge_base_id=knowledge_base_id,
                user_id=user_id,
                upload_time=upload_time,
                title=title,
                content=text_content,
                clean_content=content_text_clean,  # 兼容旧字段
                content_text_clean=content_text_clean,  # 新字段
                image_data=image_data_json,
                embedding_status="pending",  # 等待向量化
                file_name=os.path.basename(file_path),
                file_size=os.path.getsize(file_path),
                file_type=file_type
            )
            
            db.add(ext_content)
            db.flush()  # 刷新以获取自增ID，但不提交事务
            # 注意：不在这里commit，由调用者统一管理事务
            
            logger.info(f"文件处理完成并保存到数据库: content_id={ext_content.content_id}")
            
            return {
                "success": True,
                "content_id": ext_content.content_id,
                "external_content_id": external_content_id,
                "title": title,
                "upload_time": upload_time,
                "text_length": len(text_content),
                "clean_text_length": len(content_text_clean),
                "image_count": len(images),
                "embedding_status": "pending"
            }
            
        except Exception as e:
            logger.error(f"文件处理失败: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return {
                "success": False,
                "error": str(e)
            }


# 创建全局服务实例
file_upload_service = FileUploadService()
