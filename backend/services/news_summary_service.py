#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
新闻摘要生成服务
基于 LiteLLM + MiniMax-M2.7 的智能摘要生成
结合 BERT 抽取式和大模型生成式方法
"""

import os
import sys
import logging
import torch
from typing import Optional, List, Dict, Any
from transformers import BertTokenizer, BertModel

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 导入模型配置
from config.llm_config import get_model_config, get_litellm_model_name
from config.config import BERT_MODEL_NAME

# 导入LiteLLM
try:
    import litellm
    litellm.set_verbose = False
    LITELLM_AVAILABLE = True
except ImportError:
    LITELLM_AVAILABLE = False
    logger.warning("LiteLLM未安装，摘要生成功能不可用")

# BERT模型单例
_bert_model_instance = None
_bert_tokenizer_instance = None
_bert_load_failed = False

def get_bert_model():
    """获取BERT模型单例（加载失败时返回None，不会阻塞服务启动）"""
    global _bert_model_instance, _bert_tokenizer_instance, _bert_load_failed
    if _bert_load_failed:
        return None, None
    if _bert_model_instance is None:
        try:
            logging.info("首次加载BERT模型...")
            import os
            model_path = BERT_MODEL_NAME
            # 如果本地路径不存在，尝试使用HuggingFace模型ID
            if not os.path.exists(model_path):
                model_path = "bert-base-chinese"
                logging.info(f"本地模型不存在，使用HuggingFace模型: {model_path}")
            _bert_tokenizer_instance = BertTokenizer.from_pretrained(model_path)
            _bert_model_instance = BertModel.from_pretrained(model_path)
            _bert_model_instance.eval()
            logging.info("BERT模型加载完成")
        except Exception as e:
            logging.warning(f"BERT模型加载失败，摘要生成将跳过关键句抽取: {e}")
            _bert_load_failed = True
            return None, None
    return _bert_model_instance, _bert_tokenizer_instance


class NewsSummaryService:
    """新闻摘要生成服务"""

    def __init__(self):
        # 使用 MiniMax-M2.7 模型
        self.model_config = get_model_config("minimax")
        self.model_name = get_litellm_model_name(self.model_config)
        logger.info(f"摘要服务初始化完成，使用模型: {self.model_name}")

    def detect_language(self, text: str) -> str:
        """
        检测文本语言

        Args:
            text: 输入文本

        Returns:
            str: "zh" 或 "en"
        """
        if not text:
            return "zh"

        chinese_chars = sum(1 for char in text if '\u4e00' <= char <= '\u9fff')
        total_chars = len(text)

        if total_chars == 0:
            return "zh"

        # 超过10%是中文字符则判定为中文
        if chinese_chars / total_chars > 0.1:
            return "zh"
        else:
            return "en"

    def extract_key_sentences(self, text: str, top_k: int = 3) -> List[str]:
        """
        使用BERT抽取关键句子

        Args:
            text: 输入文本
            top_k: 抽取的关键句子数量

        Returns:
            List[str]: 关键句子列表
        """
        try:
            # 获取BERT模型
            model, tokenizer = get_bert_model()

            # 如果BERT不可用，跳过关键句抽取
            if model is None or tokenizer is None:
                logger.info("BERT不可用，跳过关键句抽取")
                return []

            # 分割句子
            sentences = []
            current_sentence = ""
            for char in text:
                current_sentence += char
                if char in ["。", "！", "？", ".", "!", "?"]:
                    if current_sentence.strip():
                        sentences.append(current_sentence.strip())
                    current_sentence = ""
            if current_sentence.strip():
                sentences.append(current_sentence.strip())

            if not sentences:
                return []

            # 计算每个句子的重要性分数
            sentence_scores = []
            for i, sentence in enumerate(sentences):
                # 编码句子
                inputs = tokenizer(sentence, return_tensors="pt", max_length=512, truncation=True)
                
                # 获取BERT表示
                with torch.no_grad():
                    outputs = model(**inputs)
                
                # 使用CLS token的表示
                cls_embedding = outputs.last_hidden_state[:, 0, :]
                
                # 计算句子向量的范数作为重要性分数
                score = torch.norm(cls_embedding, dim=1).item()
                sentence_scores.append((score, i, sentence))

            # 按分数排序，取top_k个句子
            sentence_scores.sort(reverse=True, key=lambda x: x[0])
            top_sentences = [sentence for _, _, sentence in sentence_scores[:top_k]]

            logger.info(f"成功抽取 {len(top_sentences)} 个关键句子")
            return top_sentences

        except Exception as e:
            logger.error(f"抽取关键句子失败: {e}")
            return []

    def _calculate_target_length(self, text: str, language: str = "zh") -> int:
        """
        根据文章长度计算目标摘要字数/词数

        规则：
        - 中文：按字符数计算
          - 正常文章（≥300字）：80-100字
          - 短文章（100-300字）：40-60字
          - 超短文章（<100字）：20-30字
        - 英文：按词数计算
          - 正常文章（≥150词）：80-100词
          - 短文章（50-150词）：30-50词
          - 超短文章（<50词）：15-25词

        Args:
            text: 原文
            language: 语言类型，"zh"为中文，"en"为英文

        Returns:
            int: 目标摘要字数/词数
        """
        text = text.strip()
        
        if language == "zh":
            # 中文按字符数计算
            text_length = len(text)
            
            if text_length < 100:
                # 超短文章
                return 25
            elif text_length < 300:
                # 短文章
                return 50
            else:
                # 正常文章
                return 90
        else:
            # 英文按词数计算
            word_count = len(text.split())
            
            if word_count < 50:
                # 超短文章
                return 20
            elif word_count < 150:
                # 短文章
                return 40
            else:
                # 正常文章
                return 90

    async def generate_summary(self, text: str, title: str = "") -> Optional[str]:
        """
        生成新闻摘要（结合BERT抽取式和大模型生成式）

        Args:
            text: 新闻正文
            title: 新闻标题（可选）

        Returns:
            str: 生成的摘要，失败返回 None
        """
        if not LITELLM_AVAILABLE:
            logger.error("LiteLLM未安装，无法生成摘要")
            return None

        if not text or len(text.strip()) < 50:
            logger.warning(f"文本过短或为空，跳过摘要生成")
            return None

        try:
            # 检测语言
            language = self.detect_language(text)

            # 计算目标摘要长度（传入语言参数）
            target_length = self._calculate_target_length(text, language)

            # 使用BERT抽取关键句子
            key_sentences = self.extract_key_sentences(text, top_k=3)

            # 准备提示词
            if language == "zh":
                prompt = self._build_chinese_prompt(text, title, target_length, key_sentences)
            else:
                prompt = self._build_english_prompt(text, title, target_length, key_sentences)

            # 调用大模型
            logger.info(f"开始生成摘要，目标长度: {target_length}字，语言: {language}")

            response = litellm.completion(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": "你是一个专业的新闻摘要助手，擅长提炼新闻核心内容。请直接输出摘要，不要有任何前缀或说明，确保内容完整。"},
                    {"role": "user", "content": prompt}
                ],
                api_key=self.model_config["api_key"],
                base_url=self.model_config["base_url"],
                temperature=0.3,
                max_tokens=400
            )

            # 提取摘要
            if response and response.choices:
                # 打印响应结构以便调试（使用info级别）
                logger.info(f"大模型响应: {response}")
                
                # 检查响应结构
                logger.info(f"响应类型: {type(response)}")
                logger.info(f"choices数量: {len(response.choices)}")
                
                if hasattr(response.choices[0], 'message'):
                    logger.info(f"message属性存在: {hasattr(response.choices[0].message, 'content')}")
                    if hasattr(response.choices[0].message, 'content'):
                        summary = response.choices[0].message.content
                        logger.info(f"原始摘要内容: '{summary}'")
                        logger.info(f"原始摘要长度: {len(summary)}")
                        
                        # 如果content为空，尝试从reasoning_content中提取
                        if not summary or len(summary.strip()) <= 1:
                            if hasattr(response.choices[0], 'provider_specific_fields'):
                                provider_fields = response.choices[0].provider_specific_fields
                                if 'reasoning_content' in provider_fields:
                                    reasoning_content = provider_fields['reasoning_content']
                                    # 从reasoning_content中提取摘要
                                    summary_lines = reasoning_content.split('\n')
                                    for line in reversed(summary_lines):
                                        if line.strip() and not line.strip().startswith('用户要求') and not line.strip().startswith('让我分析') and not line.strip().startswith('核心事实') and not line.strip().startswith('要求'):
                                            summary = line.strip()
                                            break
                                    logger.info(f"从reasoning_content提取的摘要: '{summary}'")
                        
                        # 清理可能的引号和空白
                        summary = summary.strip('"').strip("'").strip()
                        logger.info(f"清理后摘要内容: '{summary}'")
                        logger.info(f"清理后摘要长度: {len(summary)}")
                        
                        # 控制摘要长度
                        if language == "zh":
                            # 中文按字符数控制
                            if len(summary) > target_length * 1.5:
                                # 按句子分割并截取
                                sentences = []
                                current_sentence = ""
                                for char in summary:
                                    current_sentence += char
                                    if char in ["。", "！", "？", ".", "!", "?"]:
                                        if current_sentence.strip():
                                            sentences.append(current_sentence.strip())
                                        current_sentence = ""
                                if current_sentence.strip():
                                    sentences.append(current_sentence.strip())
                                
                                # 累积句子直到接近目标长度
                                truncated_summary = ""
                                for sentence in sentences:
                                    if len(truncated_summary) + len(sentence) <= target_length * 1.2:
                                        truncated_summary += sentence
                                    else:
                                        break
                                summary = truncated_summary
                        else:
                            # 英文按单词数控制，并在句子边界处截断
                            words = summary.split()
                            word_count = len(words)
                            if word_count > target_length * 1.5:
                                # 先按目标长度的1.2倍截取单词
                                target_word_count = int(target_length * 1.2)
                                truncated_text = " ".join(words[:target_word_count])
                                
                                # 在句子边界处截断（找到最后一个句号、问号或感叹号）
                                last_sentence_end = -1
                                for i in range(len(truncated_text) - 1, -1, -1):
                                    if truncated_text[i] in ['.', '!', '?']:
                                        last_sentence_end = i
                                        break
                                
                                if last_sentence_end > 0:
                                    summary = truncated_text[:last_sentence_end + 1]
                                else:
                                    # 如果没找到句子结束符，使用截断的版本
                                    summary = truncated_text
                                
                                logger.info(f"英文摘要截断: 原始{word_count}词 -> 目标{target_word_count}词 -> 实际{len(summary.split())}词")
                                
                        logger.info(f"长度控制后摘要内容: '{summary}'")
                        logger.info(f"长度控制后摘要词数: {len(summary.split())}")
                        
                        return summary if summary else None
                    else:
                        logger.warning("大模型返回的响应中message没有content属性")
                        return None
                else:
                    logger.warning("大模型返回的响应结构不符合预期，没有message属性")
                    return None
            else:
                logger.warning("大模型返回空响应")
                return None

        except Exception as e:
            logger.error(f"生成摘要失败: {e}")
            return None

    def _build_chinese_prompt(self, text: str, title: str, target_length: int, key_sentences: List[str]) -> str:
        """构建中文提示词"""
        title_part = f"标题：{title}\n" if title else ""

        # 截取前1500字作为输入（避免过长）
        truncated_text = text[:1500] if len(text) > 1500 else text

        # 添加关键句子
        key_sentences_part = """
关键句子：
"""
        if key_sentences:
            key_sentences_part = f"\n关键句子：\n" + "\n".join([f"- {sentence}" for sentence in key_sentences])

        prompt = f"""请为以下新闻生成一段精炼的摘要。

{title_part}正文：
{truncated_text}
{key_sentences_part}

要求：
1. 字数控制在{target_length}字左右
2. 必须包含核心事实：时间、地点、人物、事件
3. 语言简洁、客观、流畅
4. 直接输出摘要内容，不要有任何前缀或说明
5. 不要包含"摘要："等字样"""

        return prompt

    def _build_english_prompt(self, text: str, title: str, target_length: int, key_sentences: List[str]) -> str:
        """构建英文提示词"""
        title_part = f"Title: {title}\n" if title else ""

        # 截取前1500字符
        truncated_text = text[:1500] if len(text) > 1500 else text

        # 添加关键句子
        key_sentences_part = """
Key Sentences:
"""
        if key_sentences:
            key_sentences_part = f"\nKey Sentences:\n" + "\n".join([f"- {sentence}" for sentence in key_sentences])

        prompt = f"""Please generate a concise summary for the following news article.

{title_part}Content:
{truncated_text}
{key_sentences_part}

Requirements:
1. Length: approximately {target_length} words
2. Include core facts: Who, What, When, Where, Why
3. Professional tone, concise and fluent
4. Direct output, no prefixes or explanations
5. Do not include "Summary:" or similar labels"""

        return prompt

    async def generate_summaries_batch(self, articles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        批量生成摘要

        Args:
            articles: 文章列表，每项包含 text 和 title

        Returns:
            List: 包含摘要的结果列表
        """
        results = []

        for i, article in enumerate(articles):
            try:
                text = article.get("text", "")
                title = article.get("title", "")
                article_id = article.get("id", i)

                logger.info(f"[{i+1}/{len(articles)}] 生成摘要: {title[:30]}...")

                summary = await self.generate_summary(text, title)

                results.append({
                    "id": article_id,
                    "title": title,
                    "summary": summary,
                    "success": summary is not None
                })

            except Exception as e:
                logger.error(f"批量生成摘要失败 (文章 {i}): {e}")
                results.append({
                    "id": article.get("id", i),
                    "title": article.get("title", ""),
                    "summary": None,
                    "success": False
                })

        return results


# 创建全局服务实例
news_summary_service = NewsSummaryService()


# ==================== 便捷函数 ====================

async def generate_news_summary(text: str, title: str = "") -> Optional[str]:
    """
    便捷函数：生成单条新闻摘要

    Args:
        text: 新闻正文
        title: 新闻标题

    Returns:
        str: 摘要内容
    """
    service = NewsSummaryService()
    return await service.generate_summary(text, title)


async def generate_summaries_for_uncleaned_articles(limit: int = 100) -> Dict[str, Any]:
    """
    为数据库中未生成摘要的文章批量生成摘要

    Args:
        limit: 最多处理数量

    Returns:
        dict: 处理结果统计
    """
    from sqlalchemy.orm import sessionmaker
    from database import engine
    from models.models import News

    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()

    service = NewsSummaryService()

    try:
        # 查询需要生成摘要的文章
        articles = db.query(News).filter(
            News.content_text.isnot(None),
            News.summary.is_(None)
        ).limit(limit).all()

        logger.info(f"找到 {len(articles)} 篇需要生成摘要的文章")

        if not articles:
            return {"success": True, "processed": 0, "message": "没有需要生成摘要的文章"}

        success_count = 0
        error_count = 0

        for news in articles:
            try:
                summary = await service.generate_summary(
                    text=news.content_text,
                    title=news.title
                )

                if summary:
                    news.summary = summary
                    success_count += 1
                    logger.info(f"✅ 摘要生成成功: {news.title[:40]}... ({len(summary)}字)")
                else:
                    # 生成失败，设置为空字符串避免重复处理
                    news.summary = ""
                    error_count += 1

            except Exception as e:
                logger.error(f"生成摘要失败 (ID: {news.id}): {e}")
                news.summary = ""
                error_count += 1

        db.commit()

        return {
            "success": True,
            "processed": len(articles),
            "success_count": success_count,
            "error_count": error_count,
            "message": f"处理完成：成功 {success_count} 篇，失败 {error_count} 篇"
        }

    except Exception as e:
        logger.error(f"批量生成摘要失败: {e}")
        db.rollback()
        return {"success": False, "error": str(e)}

    finally:
        db.close()


if __name__ == "__main__":
    # 测试代码
    import asyncio

    async def test():
        service = NewsSummaryService()

        test_text = """
        中国人民银行今日宣布，为支持实体经济发展，促进综合融资成本稳中有降，
        决定于2024年3月15日下调金融机构存款准备金率0.5个百分点（不含已执行5%存款准备金率的金融机构）。
        本次下调后，金融机构加权平均存款准备金率约为7.0%。
        此次降准预计释放长期资金约1万亿元，有助于保持流动性合理充裕，
        降低金融机构资金成本，从而推动降低社会综合融资成本。
        """

        summary = await service.generate_summary(test_text, "央行宣布降准0.5个百分点")
        print(f"生成的摘要: {summary}")

    asyncio.run(test())
