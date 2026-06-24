"""
情感分析服务层
生成 ECharts 可视化所需的 JSON 数据

修复记录：
- 2026-03-14: 使用线程池执行CPU密集型操作，解决阻塞问题
- 2026-03-14: 第二阶段优化 - 批量推理、文本缓存
- 2026-03-14: 添加WebSocket进度回调支持
- 2026-05-18: 重写为 Qwen3.6-plus LLM 驱动，替代本地 PyTorch 模型
"""
import os
import re
import json
import logging
import asyncio
from datetime import datetime
from typing import Optional, List, Dict, Any, Callable, Tuple
from sqlalchemy.orm import Session
from fastapi import HTTPException
from collections import Counter, defaultdict
import jieba
import numpy as np

logger = logging.getLogger(__name__)

# ==================== Qwen3.6-plus LLM 配置 ====================
QWEN_CONFIG = {
    "model_name": "qwen3.6-plus",
    "api_key": "sk-53b5c18dfb554a6eb4533badc2efd6d0",
    "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
}

# 并发控制：同时最多 10 个 API 请求
_API_SEMAPHORE = asyncio.Semaphore(10)


def _progress_callback_wrapper(progress_callback: Optional[Callable]):
    """进度回调包装器，处理None的情况"""
    def wrapper(percent: int, message: str, partial_data: Optional[Dict] = None):
        if progress_callback:
            try:
                progress_callback(percent, message, partial_data)
            except Exception as e:
                logger.warning(f"进度回调失败: {e}")
    return wrapper


# ==================== LLM 情感分析核心 ====================

SENTIMENT_SYSTEM_PROMPT = """你是一位专业的文本情感分析专家。你需要分析新闻文章的情感倾向。

分析规则：
1. 评估文章的整体情感基调（正面/负面/中立）
2. 给出情感分数：-1.0（极度负面）到 +1.0（极度正面），0 为中立
3. 识别文章主题领域

请严格按照 JSON 格式输出，不要输出其他内容：
{"score": 0.5, "label": "positive", "topic": "经济金融"}"""

SENTIMENT_USER_TEMPLATE = """请分析以下新闻文章的情感：

标题：{title}

内容（前500字）：{content}"""


async def _call_llm_batch(articles_batch: List[Dict]) -> List[Dict]:
    """
    批量调用 LLM 分析多篇文章的情感

    Args:
        articles_batch: 文章列表，每篇包含 id, title, content

    Returns:
        分析结果列表
    """
    try:
        import openai

        client = openai.AsyncOpenAI(
            api_key=QWEN_CONFIG["api_key"],
            base_url=QWEN_CONFIG["base_url"],
        )

        # 构建批量分析的 prompt
        articles_text = ""
        for i, article in enumerate(articles_batch):
            content = (article.get("content") or "")[:500]
            articles_text += f"\n--- 文章{i+1} (ID: {article['id']}) ---\n"
            articles_text += f"标题：{article.get('title', '无标题')}\n"
            articles_text += f"内容：{content}\n"

        batch_prompt = f"""请分析以下 {len(articles_batch)} 篇新闻文章的情感倾向。

{articles_text}

请为每篇文章输出一个 JSON 结果，格式如下（输出一个 JSON 数组）：
[
  {{"id": "文章ID", "score": 0.5, "label": "positive", "topic": "经济金融"}},
  ...
]

label 只能是 "positive"、"negative" 或 "neutral"。
score 范围 -1.0 到 +1.0。
topic 从以下类别中选择：经济金融、科技创新、时政外交、社会民生、文化教育、国际局势、法治建设、医疗健康、能源环境、文体娱乐、其他。"""

        async with _API_SEMAPHORE:
            response = await client.chat.completions.create(
                model=QWEN_CONFIG["model_name"],
                messages=[
                    {"role": "system", "content": SENTIMENT_SYSTEM_PROMPT},
                    {"role": "user", "content": batch_prompt}
                ],
                temperature=0.1,
                max_tokens=4000,
            )

        result_text = response.choices[0].message.content
        # 清理 <think> 标签
        if "<think>" in result_text and "</think>" in result_text:
            result_text = result_text.split("</think>")[-1].strip()

        # 解析 JSON 数组
        json_str = result_text
        if "```json" in json_str:
            json_str = json_str.split("```json")[1].split("```")[0].strip()
        elif "```" in json_str:
            json_str = json_str.split("```")[1].split("```")[0].strip()

        parsed = json.loads(json_str)

        # 确保是列表格式
        if isinstance(parsed, dict):
            parsed = [parsed]

        return parsed

    except Exception as e:
        logger.warning(f"LLM 批量情感分析失败: {e}")
        return []


async def _analyze_single_article(article: Dict) -> Optional[Dict]:
    """
    分析单篇文章的情感（通过 LLM）

    Returns:
        分析结果字典，失败返回 None
    """
    content = (article.get("content") or "")[:500]
    title = article.get("title", "无标题")

    try:
        import openai

        client = openai.AsyncOpenAI(
            api_key=QWEN_CONFIG["api_key"],
            base_url=QWEN_CONFIG["base_url"],
        )

        user_prompt = SENTIMENT_USER_TEMPLATE.format(title=title, content=content)

        async with _API_SEMAPHORE:
            response = await client.chat.completions.create(
                model=QWEN_CONFIG["model_name"],
                messages=[
                    {"role": "system", "content": SENTIMENT_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.1,
                max_tokens=500,
            )

        result_text = response.choices[0].message.content
        if "<think>" in result_text and "</think>" in result_text:
            result_text = result_text.split("</think>")[-1].strip()

        json_str = result_text
        if "```json" in json_str:
            json_str = json_str.split("```json")[1].split("```")[0].strip()
        elif "```" in json_str:
            json_str = json_str.split("```")[1].split("```")[0].strip()

        parsed = json.loads(json_str)
        if isinstance(parsed, list) and parsed:
            parsed = parsed[0]

        score = float(parsed.get("score", 0))
        label = parsed.get("label", "neutral")
        topic = parsed.get("topic", "其他")

        # 验证 label
        if label not in ("positive", "negative", "neutral"):
            if score > 0.1:
                label = "positive"
            elif score < -0.1:
                label = "negative"
            else:
                label = "neutral"

        return {
            "score": score,
            "label": label,
            "topic": topic,
        }

    except Exception as e:
        logger.warning(f"单篇 LLM 情感分析失败: {e}")
        return None


def _detect_topic_simple(text: str, title: str) -> str:
    """简单关键词主题检测（作为 LLM 的快速备选）"""
    topic_keywords = {
        "经济金融": ["经济", "金融", "GDP", "股市", "投资", "贸易", "央行", "利率"],
        "科技创新": ["科技", "AI", "芯片", "5G", "算法", "互联网", "数字化"],
        "时政外交": ["政府", "政策", "外交", "两会", "改革", "国务院"],
        "社会民生": ["社会", "民生", "教育", "医疗", "就业", "社保"],
        "国际局势": ["国际", "全球", "美国", "欧洲", "一带一路"],
        "文体娱乐": ["文化", "体育", "电影", "娱乐", "奥运"],
    }

    combined = (title or "") + " " + (text or "")
    scores = {}
    for topic, keywords in topic_keywords.items():
        scores[topic] = sum(1 for kw in keywords if kw in combined)

    if scores:
        best_topic = max(scores, key=scores.get)
        if scores[best_topic] > 0:
            return best_topic
    return "其他"


def _parse_timestamp(source_date, created_at, article_id: int) -> str:
    """解析时间戳"""
    if source_date:
        if isinstance(source_date, str):
            try:
                from dateutil import parser as date_parser
                parsed_date = date_parser.parse(source_date)
                return parsed_date.isoformat()
            except:
                if created_at:
                    return created_at.isoformat()
                return datetime.now().isoformat()
        elif isinstance(source_date, datetime):
            return source_date.isoformat()
        else:
            if created_at:
                return created_at.isoformat()
            return datetime.now().isoformat()
    else:
        if created_at:
            return created_at.isoformat()
        return datetime.now().isoformat()


def _build_article_result(
    article_id: int,
    title: str,
    text: str,
    llm_result: Optional[Dict],
    source_date,
    created_at,
) -> Dict[str, Any]:
    """构建单篇文章的分析结果"""
    if llm_result:
        score = llm_result.get("score", 0)
        label = llm_result.get("label", "neutral")
        topic = llm_result.get("topic", "其他")
    else:
        # LLM 失败时的降级：简单关键词检测
        topic = _detect_topic_simple(text, title)
        score = 0
        label = "neutral"

    timestamp_str = _parse_timestamp(source_date, created_at, article_id)

    return {
        "article_id": article_id,
        "title": title,
        "topic": topic,
        "avg_score": float(score),
        "dominant_label": label,
        "timestamp": timestamp_str,
        "text_content": text,
    }


# ==================== 主分析函数 ====================

async def perform_sentiment_analysis_with_progress(
    user_id: int,
    knowledge_base_id: int,
    kb_version: int = 1,
    db: Session = None,
    progress_callback: Optional[Callable] = None
):
    """
    执行情感分析（基于 Qwen3.6-plus LLM）

    流程：
    1. 从知识库获取文章
    2. 分批调用 LLM 分析情感（并发控制）
    3. 聚合生成趋势图、词云等图表数据
    4. 保存到数据库
    """
    from models.models import KnowledgeBase, KnowledgeItem, SentimentAnalysis

    progress = _progress_callback_wrapper(progress_callback)

    # 1. 验证知识库
    progress(5, "正在验证知识库...")
    kb = db.query(KnowledgeBase).filter(
        KnowledgeBase.knowledge_base_id == knowledge_base_id,
        KnowledgeBase.user_id == user_id
    ).first()

    if not kb:
        raise HTTPException(status_code=404, detail="知识库不存在或无权访问")

    # 2. 获取文章
    progress(10, "正在获取文章列表...")
    articles = db.query(KnowledgeItem).filter(
        KnowledgeItem.knowledge_base_id == knowledge_base_id
    ).all()

    if len(articles) < 1:
        raise HTTPException(status_code=400, detail=f"知识库文章数量不足（至少需要1篇，当前{len(articles)}篇）")

    # 3. 创建分析记录
    progress(15, "正在创建分析记录...")
    analysis = SentimentAnalysis(
        user_id=user_id,
        knowledge_base_id=knowledge_base_id,
        kb_version=kb_version,
        article_count=len(articles),
        status="processing"
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    try:
        total = len(articles)
        logger.info(f"开始 LLM 情感分析: analysis_id={analysis.analysis_id}, articles={total}")

        # 4. 分批调用 LLM 分析
        BATCH_SIZE = 5  # 每批 5 篇
        article_results = []
        progress(20, f"正在使用 Qwen3.6-plus 分析 {total} 篇文章...")

        # 准备文章数据
        article_data = []
        for article in articles:
            text = article.clean_content or article.content
            if not text:
                continue
            article_data.append({
                "id": article.item_id,
                "title": article.title,
                "content": text,
                "source_date": article.source_date,
                "created_at": article.created_at,
            })

        # 分批处理
        for batch_start in range(0, len(article_data), BATCH_SIZE):
            batch = article_data[batch_start:batch_start + BATCH_SIZE]

            # 并发调用 LLM 分析每篇文章
            tasks = [_analyze_single_article(a) for a in batch]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for i, (article_info, result) in enumerate(zip(batch, results)):
                if isinstance(result, Exception):
                    logger.warning(f"分析文章 {article_info['id']} 异常: {result}")
                    llm_result = None
                else:
                    llm_result = result

                article_result = _build_article_result(
                    article_id=article_info["id"],
                    title=article_info["title"],
                    text=article_info["content"],
                    llm_result=llm_result,
                    source_date=article_info["source_date"],
                    created_at=article_info["created_at"],
                )
                article_results.append(article_result)

            # 推送进度
            progress_pct = 20 + (batch_start + len(batch)) / len(article_data) * 60
            progress(
                int(progress_pct),
                f"已分析 {min(batch_start + BATCH_SIZE, len(article_data))}/{len(article_data)} 篇"
            )

        if not article_results:
            raise ValueError("没有成功分析的文章")

        # 5. 生成图表数据
        progress(85, "正在生成情感趋势图...")
        sentiment_trend_data = generate_sentiment_trend_data(article_results)

        progress(90, "正在生成词云图...")
        wordcloud_data = generate_semantic_wordcloud_data(article_results)

        progress(95, "正在保存分析结果...")

        # 6. 保存到数据库
        analysis.sentiment_trend_data = json.dumps(sentiment_trend_data, ensure_ascii=False)
        analysis.wordcloud_data = json.dumps(wordcloud_data, ensure_ascii=False)
        analysis.articles_sentiment_data = json.dumps(article_results, ensure_ascii=False)
        analysis.status = "completed"
        analysis.completed_at = datetime.now()

        db.commit()
        db.refresh(analysis)

        progress(100, "分析完成！")
        logger.info(f"LLM 情感分析完成: analysis_id={analysis.analysis_id}, articles={len(article_results)}")
        return analysis

    except Exception as e:
        logger.error(f"情感分析失败: {e}")
        analysis.status = "failed"
        analysis.error_message = str(e)
        analysis.completed_at = datetime.now()
        db.commit()
        if progress_callback:
            try:
                progress_callback(100, f"分析失败: {str(e)}", None)
            except:
                pass
        raise HTTPException(status_code=500, detail=f"情感分析失败: {str(e)}")


async def perform_sentiment_analysis(
    user_id: int,
    knowledge_base_id: int,
    db: Session = None
):
    """执行情感分析（保留原有接口，兼容旧代码）"""
    return await perform_sentiment_analysis_with_progress(
        user_id=user_id,
        knowledge_base_id=knowledge_base_id,
        db=db,
        progress_callback=None
    )


# ==================== 图表数据生成（不变） ====================

def generate_sentiment_trend_data(article_results: List[Dict]) -> Dict[str, Any]:
    """
    生成情感演变堆叠面积图数据（按年-月或年-周聚合）
    """
    if not article_results:
        return {
            "times": [], "positive": [], "negative": [], "neutral": [],
            "granularity": "month", "key_events": []
        }

    sorted_articles = sorted(article_results, key=lambda x: x['timestamp'])

    first_date = datetime.fromisoformat(sorted_articles[0]['timestamp'].replace('Z', '+00:00'))
    last_date = datetime.fromisoformat(sorted_articles[-1]['timestamp'].replace('Z', '+00:00'))
    time_span_days = (last_date - first_date).days

    if time_span_days > 90:
        granularity = "month"
        time_format = "%Y-%m"
    else:
        granularity = "week"
        time_format = "%Y-W%W"

    period_sentiment_counts = defaultdict(lambda: {
        'positive': 0, 'negative': 0, 'neutral': 0, 'articles': []
    })

    for article in sorted_articles:
        try:
            dt = datetime.fromisoformat(article['timestamp'].replace('Z', '+00:00'))
        except:
            continue
        period_key = dt.strftime(time_format)
        sentiment = article['dominant_label']
        period_sentiment_counts[period_key][sentiment] += 1
        period_sentiment_counts[period_key]['articles'].append(article)

    sorted_periods = sorted(period_sentiment_counts.keys())
    times = sorted_periods
    positive = [period_sentiment_counts[p]['positive'] for p in sorted_periods]
    negative = [period_sentiment_counts[p]['negative'] for p in sorted_periods]
    neutral = [period_sentiment_counts[p]['neutral'] for p in sorted_periods]

    total_articles = sum(positive) + sum(negative) + sum(neutral)

    if len(times) < 5:
        logger.warning(f"时间点数量不足（当前{len(times)}个，建议至少5-10个）")
    if time_span_days < 7:
        logger.warning(f"时间跨度太短（当前{time_span_days}天，建议至少1周）")

    sentiment_distribution = {
        'positive': sum(positive), 'negative': sum(negative), 'neutral': sum(neutral)
    }
    max_ratio = max(sentiment_distribution.values()) / total_articles if total_articles > 0 else 0
    if max_ratio > 0.8:
        dominant = max(sentiment_distribution, key=sentiment_distribution.get)
        logger.warning(f"情感分布过于单一（{dominant}占比{max_ratio:.1%}）")

    key_events = extract_key_events(times, positive, negative, period_sentiment_counts)

    return {
        "times": times, "positive": positive, "negative": negative, "neutral": neutral,
        "granularity": granularity, "key_events": key_events,
        "data_quality": {
            "time_points": len(times), "time_span_days": time_span_days,
            "total_articles": total_articles,
            "sentiment_distribution": sentiment_distribution, "warnings": []
        }
    }


def extract_key_events(
    times: List[str], positive: List[int], negative: List[int],
    period_sentiment_counts: Dict
) -> List[Dict[str, Any]]:
    """提取关键事件节点（局部最大值）"""
    key_events = []

    negative_peaks = find_local_maxima(negative)
    for idx in negative_peaks:
        if negative[idx] >= 3:
            period = times[idx]
            keywords = extract_top_keywords(
                period_sentiment_counts[period]['articles'], 'negative', 3
            )
            key_events.append({
                "time": period, "type": "negative", "value": negative[idx],
                "keywords": keywords, "label": f"负面情绪高峰({negative[idx]}篇)"
            })

    positive_peaks = find_local_maxima(positive)
    for idx in positive_peaks:
        if positive[idx] >= 3:
            period = times[idx]
            keywords = extract_top_keywords(
                period_sentiment_counts[period]['articles'], 'positive', 3
            )
            key_events.append({
                "time": period, "type": "positive", "value": positive[idx],
                "keywords": keywords, "label": f"正面情绪高峰({positive[idx]}篇)"
            })

    key_events.sort(key=lambda x: x['time'])
    return key_events


def find_local_maxima(values: List[int]) -> List[int]:
    """找出局部最大值的索引"""
    if len(values) < 3:
        return []
    maxima_indices = []
    for i in range(1, len(values) - 1):
        if values[i] > values[i-1] and values[i] > values[i+1]:
            maxima_indices.append(i)
    if len(values) >= 2:
        if values[0] > values[1]:
            maxima_indices.insert(0, 0)
        if values[-1] > values[-2]:
            maxima_indices.append(len(values) - 1)
    return maxima_indices


def extract_top_keywords(articles: List[Dict], sentiment_filter: str, top_n: int = 3) -> List[str]:
    """从文章列表中提取 Top N 关键词"""
    stopwords = {
        "的", "了", "在", "是", "和", "也", "就", "都", "而", "及", "与", "这", "那", "有", "为", "之", "等", "对",
        "中", "以", "个", "着", "将", "把", "被", "从", "向", "让", "给", "用", "由", "使", "到", "得", "过",
        "the", "a", "an", "in", "on", "at", "to", "of", "and", "is", "are", "was", "were", "be", "it", "that",
        "this", "for", "with"
    }
    filtered_articles = [a for a in articles if a['dominant_label'] == sentiment_filter]
    if not filtered_articles:
        return []
    word_counts = Counter()
    for article in filtered_articles:
        text = article.get('text_content', '')
        if not text:
            continue
        words = jieba.lcut(text)
        filtered_words = [w for w in words if len(w) > 1 and w not in stopwords]
        word_counts.update(filtered_words)
    return [word for word, count in word_counts.most_common(top_n)]


def generate_semantic_wordcloud_data(article_results: List[Dict]) -> List[Dict[str, Any]]:
    """生成语义着色词云数据"""
    positive_texts, negative_texts, neutral_texts = [], [], []

    for article in article_results:
        text = article['text_content']
        sentiment = article['dominant_label']
        if sentiment == 'positive':
            positive_texts.append(text)
        elif sentiment == 'negative':
            negative_texts.append(text)
        else:
            neutral_texts.append(text)

    word_sentiment_scores = defaultdict(lambda: {'positive': 0, 'negative': 0, 'neutral': 0, 'total': 0})
    stopwords = {
        "的", "了", "在", "是", "和", "也", "就", "都", "而", "及", "与", "这", "那", "有", "为", "之", "等", "对",
        "中", "以", "个", "着", "将", "把", "被", "从", "向", "让", "给", "用", "由", "使", "到", "得", "过",
        "the", "a", "an", "in", "on", "at", "to", "of", "and", "is", "are", "was", "were", "be", "it", "that",
        "this", "for", "with"
    }

    for text in positive_texts:
        for word in [w for w in jieba.lcut(text) if len(w) > 1 and w not in stopwords]:
            word_sentiment_scores[word]['positive'] += 1
            word_sentiment_scores[word]['total'] += 1

    for text in negative_texts:
        for word in [w for w in jieba.lcut(text) if len(w) > 1 and w not in stopwords]:
            word_sentiment_scores[word]['negative'] += 1
            word_sentiment_scores[word]['total'] += 1

    for text in neutral_texts:
        for word in [w for w in jieba.lcut(text) if len(w) > 1 and w not in stopwords]:
            word_sentiment_scores[word]['neutral'] += 1
            word_sentiment_scores[word]['total'] += 1

    wordcloud_data = []
    for word, scores in word_sentiment_scores.items():
        if scores['total'] < 2:
            continue
        if scores['positive'] > scores['negative'] and scores['positive'] > scores['neutral']:
            sentiment = 'positive'
        elif scores['negative'] > scores['positive'] and scores['negative'] > scores['neutral']:
            sentiment = 'negative'
        else:
            sentiment = 'neutral'
        wordcloud_data.append({
            "name": word, "value": float(scores['total']), "sentiment": sentiment
        })

    wordcloud_data.sort(key=lambda x: x['value'], reverse=True)
    return wordcloud_data[:100]
