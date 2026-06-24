#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
百度翻译API客户端
支持分段翻译，实现最大化翻译
"""

import os
import hashlib
import random
import time
import requests
import logging
from typing import Dict, Any, List

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class BaiduTranslateClient:
    """百度翻译API客户端"""

    def __init__(self, app_id: str = None, secret_key: str = None):
        """
        初始化百度翻译客户端

        Args:
            app_id: 百度翻译API的APP_ID
            secret_key: 百度翻译API的SECRET_KEY
        """
        self.app_id = app_id or os.getenv("BAIDU_APP_ID")
        self.secret_key = secret_key or os.getenv("BAIDU_SECRET_KEY")

        if not self.app_id or not self.secret_key:
            raise ValueError("必须提供BAIDU_APP_ID和BAIDU_SECRET_KEY环境变量")

        self.api_url = "https://api.fanyi.baidu.com/api/trans/vip/translate"
        # 百度翻译API单次最多翻译6000字节
        self.max_bytes_per_request = 6000
        logger.info(f"百度翻译客户端初始化完成，APP_ID: {self.app_id[:10]}...")

    def _generate_sign(self, query: str, salt: str) -> str:
        """生成签名"""
        sign_str = self.app_id + query + salt + self.secret_key
        return hashlib.md5(sign_str.encode('utf-8')).hexdigest()

    def _get_text_bytes(self, text: str) -> int:
        """获取文本的字节数"""
        return len(text.encode('utf-8'))

    def _is_navigation_text(self, text: str) -> bool:
        """
        判断文本是否为导航信息

        Args:
            text: 要检查的文本

        Returns:
            bool: True为导航信息，False为正文
        """
        if not text or len(text.strip()) == 0:
            return True

        # 导航关键词（中文）
        navigation_keywords = [
            "小时内观看次数最多", "最受欢迎", "相关阅读", "推荐阅读",
            "热门文章", "今日头条", "置顶", "广告", "版权所有",
            "分享到", "收藏", "点赞", "评论", "转发"
        ]

        # 英文导航关键词（如果有的话）
        english_navigation = [
            "most viewed", "related articles", "recommended",
            "popular", "trending", "advertisement", "copyright",
            "share", "like", "comment", "forward"
        ]

        text_lower = text.lower()

        # 检查中文导航词
        for keyword in navigation_keywords:
            if keyword in text:
                return True

        # 检查英文导航词
        for keyword in english_navigation:
            if keyword in text_lower:
                return True

        # 检查是否只包含数字和单位
        if len(text.strip()) <= 20 and any(char.isdigit() for char in text):
            return True

        return False

    def _split_text_by_bytes(self, text: str, max_bytes: int) -> List[str]:
        """
        按字节数分割文本，确保每个chunk都不超过字节限制

        Args:
            text: 要分割的文本
            max_bytes: 最大字节数

        Returns:
            List[str]: 分割后的文本列表
        """
        if self._get_text_bytes(text) <= max_bytes:
            return [text]

        chunks = []
        # 按句子分割
        sentences = text.replace('\n', ' ').split('。')

        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            # 添加句号
            sentence_with_period = sentence + "。"

            # 如果单个句子就超过限制，按字符分割
            if self._get_text_bytes(sentence_with_period) > max_bytes:
                # 按字符分割长句子
                chars = list(sentence_with_period)
                temp_chunk = ""

                for char in chars:
                    test_chunk = temp_chunk + char
                    if self._get_text_bytes(test_chunk) <= max_bytes:
                        temp_chunk = test_chunk
                    else:
                        if temp_chunk:
                            chunks.append(temp_chunk)
                        temp_chunk = char

                if temp_chunk:
                    chunks.append(temp_chunk)
            else:
                # 检查是否能添加到当前chunk
                if chunks and self._get_text_bytes(chunks[-1] + " " + sentence_with_period) <= max_bytes:
                    chunks[-1] += " " + sentence_with_period
                else:
                    chunks.append(sentence_with_period)

        return chunks

    def _translate_single_chunk(self, text: str, from_lang: str = 'auto', to_lang: str = 'zh', max_retries: int = 2, use_proxy: bool = True) -> Dict[str, Any]:
        """
        翻译单个文本块（带重试机制）

        Args:
            text: 要翻译的文本
            from_lang: 源语言
            to_lang: 目标语言
            max_retries: 最大重试次数
            use_proxy: 是否使用代理（默认为True）

        Returns:
            dict: 翻译结果
        """
        # 检查文本长度
        text_bytes = self._get_text_bytes(text)
        if text_bytes > self.max_bytes_per_request:
            return {
                "success": False,
                "error": f"文本过长: {text_bytes}字节，超过最大限制{self.max_bytes_per_request}字节"
            }

        last_error = None

        for attempt in range(max_retries + 1):
            try:
                # 生成随机盐值
                salt = str(random.randint(32768, 65536))

                # 构建请求参数
                params = {
                    'q': text,
                    'from': from_lang,
                    'to': to_lang,
                    'appid': self.app_id,
                    'salt': salt,
                    'sign': self._generate_sign(text, salt)
                }

                # 处理代理设置
                proxy_env_vars = ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']
                proxy_backup = {}

                if not use_proxy:
                    # 如果不使用代理，清除代理设置
                    for var in proxy_env_vars:
                        proxy_backup[var] = os.environ.pop(var, None)

                try:
                    # 发送请求
                    logger.debug(f"发送翻译请求到: {self.api_url}, use_proxy={use_proxy}")
                    response = requests.get(self.api_url, params=params, timeout=30)
                    logger.debug(f"API响应状态码: {response.status_code}")
                except requests.exceptions.ConnectionError as e:
                    if use_proxy:
                        # 如果使用代理失败，尝试不使用代理
                        logger.warning(f"代理连接失败: {e}，尝试直接连接...")
                        # 清除代理设置
                        proxy_backup_temp = {}
                        for var in proxy_env_vars:
                            proxy_backup_temp[var] = os.environ.pop(var, None)
                        try:
                            response = requests.get(self.api_url, params=params, timeout=30)
                            logger.debug(f"直接连接成功，响应状态码: {response.status_code}")
                        except Exception as e2:
                            logger.error(f"直接连接也失败: {e2}")
                            raise e  # 抛出原始的代理错误
                        finally:
                            # 恢复代理设置
                            for var, value in proxy_backup_temp.items():
                                if value is not None:
                                    os.environ[var] = value
                    else:
                        raise
                except Exception as e:
                    logger.error(f"请求发送失败: {e}")
                    raise
                finally:
                    # 恢复代理设置（如果之前清除了的话）
                    if not use_proxy:
                        for var, value in proxy_backup.items():
                            if value is not None:
                                os.environ[var] = value

                try:
                    result = response.json()
                    logger.debug(f"API响应内容: {result}")
                except Exception as e:
                    logger.error(f"解析JSON响应失败: {e}, 响应文本: {response.text[:200]}")
                    raise

                # 检查API错误
                if 'error_code' in result:
                    error_code = result['error_code']
                    error_msg = result.get('error_msg', '未知错误')

                    # 某些错误可以重试，但58000（IP限制）错误不重试
                    retryable_errors = [52001, 52002, 52003, 54000, 54001, 54003, 58001, 58002]
                    if error_code == 58000:
                        # IP限制错误，不重试，直接返回
                        logger.error(f"百度翻译API错误 [{error_code}]: {error_msg} - 客户端IP不被允许访问，请检查百度翻译控制台的IP白名单设置")
                        return {
                            "success": False,
                            "error": f"百度翻译API错误 [{error_code}]: 客户端IP不被允许访问，请检查百度翻译控制台的IP白名单设置"
                        }
                    elif error_code in retryable_errors and attempt < max_retries:
                        logger.warning(f"百度翻译API错误 [{error_code}]: {error_msg}，第{attempt+1}次重试...")
                        time.sleep(1 * (attempt + 1))  # 递增延迟
                        continue
                    else:
                        logger.error(f"百度翻译API错误 [{error_code}]: {error_msg}")
                        return {
                            "success": False,
                            "error": f"百度翻译API错误 [{error_code}]: {error_msg}"
                        }

                # 提取翻译结果
                if 'trans_result' in result and result['trans_result']:
                    # 合并所有翻译结果，过滤掉导航信息
                    translated_parts = []
                    for item in result['trans_result']:
                        translated_part = item['dst'].strip()
                        # 过滤掉导航信息
                        if self._is_navigation_text(translated_part):
                            continue
                        translated_parts.append(translated_part)

                    # 用换行符连接段落，保持段落结构
                    translated_text = '\n\n'.join(translated_parts)

                    return {
                        "success": True,
                        "original_text": text,
                        "translated_text": translated_text,
                        "from_lang": result.get('from', from_lang),
                        "to_lang": result.get('to', to_lang),
                        "bytes_used": text_bytes
                    }
                else:
                    return {
                        "success": False,
                        "error": "翻译结果为空"
                    }

            except requests.exceptions.Timeout:
                last_error = "请求超时"
                if attempt < max_retries:
                    logger.warning(f"翻译请求超时，第{attempt+1}次重试...")
                    time.sleep(2 * (attempt + 1))  # 递增延迟
                    continue
                else:
                    return {
                        "success": False,
                        "error": last_error
                    }

            except requests.exceptions.ConnectionError:
                last_error = "网络连接错误"
                if attempt < max_retries:
                    logger.warning(f"网络连接错误，第{attempt+1}次重试...")
                    time.sleep(1 * (attempt + 1))
                    continue
                else:
                    return {
                        "success": False,
                        "error": last_error
                    }

            except Exception as e:
                last_error = f"翻译过程中发生错误: {str(e)}"
                logger.error(f"{last_error} (尝试 {attempt+1}/{max_retries+1})")
                if attempt < max_retries:
                    time.sleep(1)
                    continue
                else:
                    return {
                        "success": False,
                        "error": last_error
                    }

        # 所有重试都失败
        return {
            "success": False,
            "error": f"翻译失败，已重试{max_retries+1}次，最后错误: {last_error}"
        }

    def translate_to_chinese(self, text: str, from_lang: str = 'auto', use_proxy: bool = True) -> Dict[str, Any]:
        """
        将文本翻译成中文（支持分段翻译）

        Args:
            text: 要翻译的文本
            from_lang: 源语言（auto表示自动检测）
            use_proxy: 是否使用代理（默认为True）

        Returns:
            dict: 包含翻译结果的字典
        """
        if not text or not text.strip():
            return {
                "success": False,
                "error": "输入文本为空",
                "original_text": text
            }

        try:
            logger.info(f"开始翻译文本，长度: {len(text)} 字符，字节数: {self._get_text_bytes(text)}")

            # 检查是否为中文文本
            chinese_chars = sum(1 for char in text if '\u4e00' <= char <= '\u9fff')
            if chinese_chars / len(text) > 0.3:  # 如果中文字符占比超过30%
                return {
                    "success": False,
                    "error": "检测到大量中文字符，该文本似乎已经是中文",
                    "original_text": text,
                    "detected_language": "zh"
                }

            # 分割文本
            text_chunks = self._split_text_by_bytes(text, self.max_bytes_per_request)
            logger.info(f"文本被分割为 {len(text_chunks)} 个块")

            # 逐块翻译
            translated_chunks = []
            total_bytes = 0

            for i, chunk in enumerate(text_chunks):
                logger.info(f"翻译第 {i+1}/{len(text_chunks)} 块...")
                chunk_result = self._translate_single_chunk(chunk, from_lang, 'zh', use_proxy=use_proxy)

                if not chunk_result["success"]:
                    return {
                        "success": False,
                        "error": f"第{i+1}块翻译失败: {chunk_result['error']}",
                        "original_text": text,
                        "completed_chunks": i
                    }

                translated_chunks.append(chunk_result["translated_text"])
                total_bytes += chunk_result.get("bytes_used", 0)

            # 合并翻译结果
            translated_text = " ".join(translated_chunks)

            return {
                "success": True,
                "original_text": text,
                "translated_text": translated_text,
                "original_length": len(text),
                "translated_length": len(translated_text),
                "chunks_count": len(text_chunks),
                "total_bytes": self._get_text_bytes(text),
                "detected_language": from_lang if from_lang != 'auto' else 'auto-detected'
            }

        except Exception as e:
            error_msg = f"翻译过程中发生错误: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": error_msg,
                "original_text": text
            }

    # 为了兼容性，保留原方法名
    def translate_english_to_chinese(self, text: str) -> Dict[str, Any]:
        """兼容性方法"""
        return self.translate_to_chinese(text, 'en')


def test_baidu_client():
    """测试百度翻译客户端"""
    try:
        client = BaiduTranslateClient()

        # 测试短文本
        test_text = "Hello world! This is a test message."
        print(f"原文: {test_text}")

        result = client.translate_to_chinese(test_text)
        if result["success"]:
            print(f"译文: {result['translated_text']}")
            print(f"语言检测: {result.get('detected_language', 'unknown')}")
        else:
            print(f"翻译失败: {result['error']}")

        # 测试长文本
        long_text = "This is a very long English text that exceeds the 6000 byte limit. " * 100
        print(f"\n测试长文本翻译 ({len(long_text)} 字符)...")

        result = client.translate_to_chinese(long_text)
        if result["success"]:
            print(f"✅ 长文本翻译成功，分 {result['chunks_count']} 块，总字节: {result['total_bytes']}")
        else:
            print(f"❌ 长文本翻译失败: {result['error']}")

    except Exception as e:
        print(f"测试失败: {e}")


if __name__ == "__main__":
    test_baidu_client()
