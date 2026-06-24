"""
文本预处理缓存模块

优化内容：
- 缓存分词结果，避免重复计算
- 缓存文本清洗结果
- 使用LRU缓存策略，自动清理不常用的缓存
"""
import hashlib
from functools import lru_cache
from typing import List, Tuple, Optional
import jieba
import re
import logging

logger = logging.getLogger(__name__)

# 全局缓存字典
_text_cache = {}
_word_cache = {}

def _get_text_hash(text: str) -> str:
    """生成文本的哈希键"""
    return hashlib.md5(text.encode('utf-8')).hexdigest()

def cached_tokenize(text: str, use_jieba: bool = True) -> List[str]:
    """
    缓存分词结果
    
    Args:
        text: 待分词文本
        use_jieba: 是否使用jieba分词
        
    Returns:
        分词结果列表
    """
    cache_key = f"tokenize_{_get_text_hash(text)}"
    
    if cache_key in _word_cache:
        return _word_cache[cache_key]
    
    if use_jieba:
        words = list(jieba.cut(text))
    else:
        words = text.split()
    
    # 限制缓存大小
    if len(_word_cache) > 10000:
        # 清理一半的缓存
        keys_to_remove = list(_word_cache.keys())[:5000]
        for k in keys_to_remove:
            del _word_cache[k]
    
    _word_cache[cache_key] = words
    return words

def cached_clean_text(text: str) -> str:
    """
    缓存文本清洗结果
    
    Args:
        text: 原始文本
        
    Returns:
        清洗后的文本
    """
    cache_key = f"clean_{_get_text_hash(text)}"
    
    if cache_key in _text_cache:
        return _text_cache[cache_key]
    
    # 文本清洗逻辑
    # 1. 移除多余空白
    cleaned = re.sub(r'\s+', ' ', text)
    # 2. 移除特殊字符（保留中文、英文、数字、标点）
    cleaned = re.sub(r'[^\u4e00-\u9fa5a-zA-Z0-9\s，。！？；：""''、（）《》【】\-]', '', cleaned)
    # 3. 去除首尾空白
    cleaned = cleaned.strip()
    
    # 限制缓存大小
    if len(_text_cache) > 5000:
        keys_to_remove = list(_text_cache.keys())[:2500]
        for k in keys_to_remove:
            del _text_cache[k]
    
    _text_cache[cache_key] = cleaned
    return cleaned

def cached_split_sentences(text: str) -> List[str]:
    """
    缓存分句结果
    
    Args:
        text: 原始文本
        
    Returns:
        句子列表
    """
    cache_key = f"sentences_{_get_text_hash(text)}"
    
    if cache_key in _text_cache:
        return _text_cache[cache_key]
    
    # 分句
    sentences = [s.strip() for s in re.split(r'[。！？；\n.!?]', text) if len(s.strip()) > 5]
    
    # 限制缓存大小
    if len(_text_cache) > 5000:
        keys_to_remove = list(_text_cache.keys())[:2500]
        for k in keys_to_remove:
            del _text_cache[k]
    
    _text_cache[cache_key] = sentences
    return sentences

def get_cache_stats() -> dict:
    """获取缓存统计信息"""
    return {
        "text_cache_size": len(_text_cache),
        "word_cache_size": len(_word_cache),
        "total_cached_items": len(_text_cache) + len(_word_cache)
    }

def clear_cache():
    """清空所有缓存"""
    global _text_cache, _word_cache
    _text_cache.clear()
    _word_cache.clear()
    logger.info("文本预处理缓存已清空")
