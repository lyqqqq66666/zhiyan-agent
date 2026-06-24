"""
国际关系可视化服务 - 基于大模型的智能分析
包含三个仪表盘的后端实现：
1. 大国互动关系网络图 - 使用大模型进行命名实体识别和关系抽取
2. 全球地缘情感热力图 - 使用大模型进行情感分析和主题建模
3. 外交核心议题演变图 - 使用大模型进行动态主题跟踪

数据每天凌晨1点自动更新
使用模型: MiniMax-M2.7
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import json
import os
import asyncio
import re
from sqlalchemy.orm import Session
from sqlalchemy import text, func
from config.database import get_db, engine
from models.models import News, PublicVisualization
from collections import Counter, defaultdict
import logging

# 导入模型配置
from config.llm_config import get_model_config, get_litellm_model_name

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 导入LiteLLM用于大模型调用
try:
    import litellm
    LITELLM_AVAILABLE = True
except ImportError:
    LITELLM_AVAILABLE = False
    logger.warning("LiteLLM未安装，将使用备用算法")


class InternationalRelationsService:
    """国际关系可视化服务类"""

    def __init__(self):
        # 主要国家列表
        self.countries = [
            "中国", "美国", "俄罗斯", "英国", "法国", "德国", "日本", "印度",
            "巴西", "澳大利亚", "加拿大", "韩国", "意大利", "西班牙", "土耳其",
            "伊朗", "以色列", "沙特阿拉伯", "埃及", "南非", "墨西哥", "阿根廷"
        ]

        # 外交核心议题
        self.topics = [
            "贸易", "军事", "外交", "科技", "能源", "气候", "疫情", "制裁",
            "核问题", "领土争端", "人权", "反恐", "网络安全", "太空竞争"
        ]

        # 加载大模型配置 - 使用MiniMax-M2.7
        model_config = get_model_config("visualization")
        self.llm_api_key = model_config["api_key"]
        self.llm_model = get_litellm_model_name(model_config)  # LiteLLM格式: openai/MiniMax-M2.7
        self.llm_base_url = model_config["base_url"]

        logger.info(f"国际关系服务初始化完成，使用模型: {model_config['model_name']}")

        # 情感词典（备用）
        self.positive_words = [
            "合作", "友好", "发展", "共赢", "繁荣", "和平", "对话", "协商",
            "伙伴", "同盟", "支持", "援助", "投资", "互利", "信任"
        ]
        self.negative_words = [
            "冲突", "制裁", "紧张", "危机", "对抗", "威胁", "挑衅", "敌对",
            "战争", "争端", "摩擦", "施压", "遏制", "封锁", "谴责"
        ]

    async def _call_llm(self, prompt: str, temperature: float = 0.3) -> Optional[str]:
        """调用大模型进行文本分析"""
        if not LITELLM_AVAILABLE or not self.llm_api_key:
            logger.warning("LiteLLM不可用或API Key未配置")
            return None

        try:
            messages = [
                {
                    "role": "system",
                    "content": "你是一个专业的国际关系分析专家，擅长从新闻文本中提取政治实体、分析情感倾向和识别外交议题。"
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]

            response = await litellm.acompletion(
                model=self.llm_model,
                messages=messages,
                temperature=temperature,
                api_key=self.llm_api_key,
                base_url=self.llm_base_url
            )

            return response.choices[0].message.content

        except Exception as e:
            logger.error(f"调用大模型失败: {e}")
            return None

    async def _extract_entities_with_llm(self, text: str) -> Dict[str, Any]:
        """使用大模型提取文本中的国家实体和关系"""
        prompt = f"""请分析以下新闻文本，提取涉及的国家实体及其关系。

文本内容：
{text[:1000]}

请以JSON格式返回以下信息：
{{
    "entities": ["国家1", "国家2", ...],
    "relations": [
        {{
            "source": "国家A",
            "target": "国家B",
            "type": "合作/对抗/中立",
            "score": 0-100的整数,
            "keywords": ["关键词1", "关键词2"]
        }}
    ]
}}

注意：
1. 只提取明确提到的国家名称
2. relations中只包含有明确互动关系的国家对
3. score表示关系强度/亲密度，正值表示友好，负值表示对抗
4. 只返回JSON，不要其他文字"""

        try:
            response = await self._call_llm(prompt, temperature=0.3)
            if response:
                # 解析JSON响应
                import json
                # 提取JSON部分
                json_match = re.search(r'\{.*\}', response, re.DOTALL)
                if json_match:
                    result = json.loads(json_match.group())
                    return result
        except Exception as e:
            logger.error(f"大模型提取实体失败: {e}")

        # 如果大模型调用失败，使用备用方案
        return self._extract_entities_rule_based(text)

    def _extract_entities_rule_based(self, text: str) -> Dict[str, Any]:
        """基于规则的国家实体提取（备用方案）"""
        mentioned_countries = []
        for country in self.countries:
            if country in text:
                mentioned_countries.append(country)

        relations = []
        # 检测关系类型
        for i, country1 in enumerate(mentioned_countries):
            for country2 in mentioned_countries[i+1:]:
                # 查找两国之间的文本片段
                idx1 = text.find(country1)
                idx2 = text.find(country2)

                if idx1 != -1 and idx2 != -1:
                    start = min(idx1, idx2)
                    end = max(idx1, idx2) + max(len(country1), len(country2))
                    context = text[max(0, start-50):min(len(text), end+50)]

                    # 判断关系类型
                    relation_type = "中立"
                    score = 50
                    keywords = []

                    # 检测积极关系
                    for word in ["合作", "友好", "伙伴", "同盟", "协议"]:
                        if word in context:
                            relation_type = "合作"
                            score = min(100, score + 20)
                            keywords.append(word)

                    # 检测消极关系
                    for word in ["制裁", "对抗", "冲突", "谴责", "威胁"]:
                        if word in context:
                            relation_type = "对抗"
                            score = max(0, score - 30)
                            keywords.append(word)

                    if keywords:
                        relations.append({
                            "source": country1,
                            "target": country2,
                            "type": relation_type,
                            "score": score,
                            "keywords": list(set(keywords))[:3]
                        })

        return {
            "entities": mentioned_countries,
            "relations": relations
        }

    def _analyze_sentiment(self, text: str) -> Dict[str, float]:
        """分析文本情感倾向"""
        positive_count = sum(1 for word in self.positive_words if word in text)
        negative_count = sum(1 for word in self.negative_words if word in text)
        total = positive_count + negative_count

        if total == 0:
            return {"score": 0, "confidence": 0}

        # 计算情感得分 (-1 到 1)
        score = (positive_count - negative_count) / max(total, 5)
        score = max(-1, min(1, score))

        # 置信度
        confidence = min(1.0, total / 10)

        return {"score": round(score, 2), "confidence": round(confidence, 2)}

    def _extract_keywords(self, texts: List[str], top_n: int = 5) -> List[str]:
        """提取关键词"""
        all_text = " ".join(texts)

        # 使用简单的词频统计
        word_freq = defaultdict(int)

        # 定义国际关系相关关键词库
        keyword_pool = [
            "贸易", "关税", "投资", "市场", "经济",
            "军事", "演习", "武器", "防御", "安全",
            "外交", "访问", "会谈", "协议", "声明",
            "科技", "技术", "创新", "研发", "竞争",
            "能源", "石油", "天然气", "电力", "新能源",
            "气候", "环境", "碳排放", "绿色", "可持续",
            "疫情", "卫生", "疫苗", "医疗", "合作",
            "制裁", "封锁", "禁运", "限制", "惩罚"
        ]

        for keyword in keyword_pool:
            count = all_text.count(keyword)
            if count > 0:
                word_freq[keyword] = count

        # 返回频率最高的关键词
        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        return [word for word, _ in sorted_words[:top_n]]

    async def _analyze_with_llm_batch(self, texts: List[str]) -> Dict[str, Any]:
        """使用大模型批量分析文本"""
        if not LITELLM_AVAILABLE or not self.llm_api_key:
            logger.warning("LiteLLM不可用或API Key未配置，使用备用方案")
            return None

        # 合并文本（限制总长度）
        combined_text = "\n\n---\n\n".join(texts[:20])  # 最多处理20条

        prompt = f"""请分析以下新闻文本，提取涉及的国家实体及其关系。

新闻内容：
{combined_text[:8000]}

请以JSON格式返回以下信息：
{{
    "entities": ["国家1", "国家2", ...],
    "relations": [
        {{
            "source": "国家A",
            "target": "国家B",
            "type": "合作/对抗/中立",
            "score": 0-100的整数,
            "keywords": ["关键词1", "关键词2"]
        }}
    ],
    "sentiment_summary": {{
        "国家名": {{
            "score": -1到1之间的浮点数,
            "keywords": ["关键词1", "关键词2"]
        }}
    }}
}}

注意：
1. 只提取明确提到的国家名称
2. relations中只包含有明确互动关系的国家对
3. score表示关系强度/亲密度，50为中立，越高越友好
4. sentiment_summary中每个国家的score表示整体情感倾向
5. 只返回JSON，不要其他文字"""

        try:
            response = await self._call_llm(prompt, temperature=0.3)
            if response:
                # 解析JSON响应
                json_match = re.search(r'\{.*\}', response, re.DOTALL)
                if json_match:
                    result = json.loads(json_match.group())
                    logger.info(f"大模型分析完成，发现 {len(result.get('entities', []))} 个国家，{len(result.get('relations', []))} 对关系")
                    return result
        except Exception as e:
            logger.error(f"大模型批量分析失败: {e}")

        return None

    async def _get_cached_data(self, dashboard_type: str, data_key: str) -> Optional[Dict[str, Any]]:
        """检查当天是否已有缓存数据"""
        try:
            with engine.connect() as conn:
                result = conn.execute(text("""
                    SELECT data_value, updated_at FROM public_visualization
                    WHERE dashboard_type = :dashboard_type AND data_key = :data_key
                """), {"dashboard_type": dashboard_type, "data_key": data_key}).fetchone()

                if result:
                    data_value, updated_at = result
                    if updated_at:
                        today = datetime.now().date()
                        data_date = updated_at.date() if hasattr(updated_at, 'date') else updated_at
                        if data_date == today:
                            logger.info(f"使用当天缓存数据: {dashboard_type}/{data_key}")
                            return json.loads(data_value)
        except Exception as e:
            logger.error(f"检查缓存数据失败: {e}")
        return None

    async def get_network_graph_data(self, days: int = 30, domain: Optional[str] = None) -> Dict[str, Any]:
        """
        获取大国互动关系网络图数据

        使用大模型进行命名实体识别和关系抽取
        使用PageRank/度中心性算法计算节点影响力
        
        Args:
            days: 统计天数，默认为30
            domain: 领域选择，可选值：politics(政治), economy(经济), tech(科技)，默认为None表示全部
        """
        data_key = f"days_{days}"
        if domain:
            data_key += f"_domain_{domain}"
        
        cached = await self._get_cached_data("network_graph", data_key)
        if cached:
            return cached

        db = next(get_db())

        try:
            # 获取数据库中最早的新闻日期
            earliest_news = db.query(News).order_by(News.publish_time.asc()).first()
            earliest_date = earliest_news.publish_time if earliest_news else datetime.now() - timedelta(days=days)

            # 转换earliest_date为字符串格式进行比较
            if isinstance(earliest_date, str):
                earliest_date_str = earliest_date
            else:
                earliest_date_str = earliest_date.strftime("%Y-%m-%d")
            
            # 获取从最早日期到现在的新闻（优先使用content_text_clean，如果没有则使用content_text）
            news_list = db.query(News).filter(
                News.publish_time >= earliest_date_str,
                (News.content_text_clean.isnot(None)) | (News.content_text.isnot(None))
            ).limit(100).all()  # 限制处理数量以提高性能

            logger.info(f"处理 {len(news_list)} 条新闻用于网络图分析，时间范围: {earliest_date} 至 {datetime.now()}")

            # 首先尝试使用大模型批量分析
            texts = [news.content_text_clean or news.content_text or "" for news in news_list if news.content_text_clean or news.content_text]
            llm_result = await self._analyze_with_llm_batch(texts)

            # 统计国家共现关系
            relations_counter = defaultdict(lambda: {"count": 0, "scores": [], "keywords": []})
            country_mentions = defaultdict(int)
            country_sentiments = defaultdict(lambda: {"positive": 0, "negative": 0, "neutral": 0})

            if llm_result:
                # 使用大模型结果
                logger.info("使用大模型分析结果")

                # 处理实体
                for country in llm_result.get("entities", []):
                    if country in self.countries:
                        country_mentions[country] += 10  # 大模型识别的权重更高

                # 处理关系
                for relation in llm_result.get("relations", []):
                    source = relation.get("source")
                    target = relation.get("target")
                    if source in self.countries and target in self.countries:
                        pair = tuple(sorted([source, target]))
                        relations_counter[pair]["count"] += 5
                        relations_counter[pair]["scores"].append(relation.get("score", 50))
                        relations_counter[pair]["keywords"].extend(relation.get("keywords", []))

                # 处理情感
                for country, sentiment_data in llm_result.get("sentiment_summary", {}).items():
                    if country in self.countries:
                        score = sentiment_data.get("score", 0)
                        if score > 0.2:
                            country_sentiments[country]["positive"] += 5
                        elif score < -0.2:
                            country_sentiments[country]["negative"] += 5
                        else:
                            country_sentiments[country]["neutral"] += 5

            # 补充规则匹配（确保覆盖所有新闻）
            for news in news_list:
                content = news.content_text_clean or news.content_text or ""
                if not content:
                    continue

                # 使用规则提取作为补充
                extraction_result = self._extract_entities_rule_based(content)
                mentioned_countries = extraction_result["entities"]

                # 统计提及次数（补充）
                for country in mentioned_countries:
                    country_mentions[country] += 1

                # 分析情感（补充）
                sentiment = self._analyze_sentiment(content)
                for country in mentioned_countries:
                    if sentiment["score"] > 0.2:
                        country_sentiments[country]["positive"] += 1
                    elif sentiment["score"] < -0.2:
                        country_sentiments[country]["negative"] += 1
                    else:
                        country_sentiments[country]["neutral"] += 1

                # 记录关系（补充）
                for relation in extraction_result["relations"]:
                    pair = tuple(sorted([relation["source"], relation["target"]]))
                    relations_counter[pair]["count"] += 1
                    relations_counter[pair]["scores"].append(relation["score"])
                    relations_counter[pair]["keywords"].extend(relation["keywords"])

            # 计算度中心性（影响力）
            degree_centrality = defaultdict(int)
            for (country1, country2), data in relations_counter.items():
                degree_centrality[country1] += data["count"]
                degree_centrality[country2] += data["count"]

            # 构建节点数据
            nodes = []
            for country in self.countries:
                if country_mentions[country] > 0:
                    # 计算影响力得分
                    influence_score = degree_centrality.get(country, 0) + country_mentions[country]

                    # 确定阵营分类
                    sentiment_data = country_sentiments[country]
                    total = sum(sentiment_data.values())
                    if total > 0:
                        positive_ratio = sentiment_data["positive"] / total
                        negative_ratio = sentiment_data["negative"] / total

                        if positive_ratio > 0.6:
                            category = 0  # 合作型
                        elif negative_ratio > 0.4:
                            category = 1  # 对抗型
                        else:
                            category = 2  # 中立型
                    else:
                        category = 2

                    nodes.append({
                        "id": country,
                        "name": country,
                        "value": influence_score,
                        "symbolSize": min(80, max(25, influence_score * 1.5)),
                        "category": category,
                        "mentionCount": country_mentions[country],
                        "sentiment": sentiment_data
                    })

            # 构建边数据
            links = []
            for (country1, country2), data in relations_counter.items():
                if data["count"] >= 2:  # 至少共现2次
                    avg_score = sum(data["scores"]) / len(data["scores"])
                    top_keywords = Counter(data["keywords"]).most_common(3)

                    links.append({
                        "source": country1,
                        "target": country2,
                        "value": data["count"],
                        "score": round(avg_score, 1),
                        "keywords": [kw for kw, _ in top_keywords],
                        "lineStyle": {
                            "width": min(10, data["count"] / 2),
                            "curveness": 0.2
                        }
                    })

            # 为三个领域生成数据
            domains_data = {}
            domain_configs = {
                "politics": {
                    "color": "#00E5FF",
                    "keywords": ["外交", "合作", "峰会", "条约", "制裁", "谴责", "同盟"],
                    "weight_multiplier": 1.0
                },
                "economy": {
                    "color": "#FFD700",
                    "keywords": ["贸易", "投资", "关税", "产业链", "RCEP", "WTO", "出口", "进口"],
                    "weight_multiplier": 1.2
                },
                "tech": {
                    "color": "#FF00FF",
                    "keywords": ["科技", "半导体", "AI", "芯片", "专利", "技术封锁", "创新", "研发"],
                    "weight_multiplier": 1.1
                }
            }

            for domain_key, config in domain_configs.items():
                # 根据领域筛选和加权关系
                domain_links = []
                for (country1, country2), data in relations_counter.items():
                    if data["count"] >= 2:
                        avg_score = sum(data["scores"]) / len(data["scores"])
                        top_keywords = Counter(data["keywords"]).most_common(5)

                        # 检测领域相关性
                        domain_keywords = [kw for kw, _ in top_keywords if any(dk in kw for dk in config["keywords"])]
                        domain_relevance = len(domain_keywords) / max(len(top_keywords), 1)

                        # 根据领域调整权重
                        weight = data["count"] * config["weight_multiplier"] * (1 + domain_relevance)

                        # 确定关系类型（合作/竞争）
                        relation_type = "coop" if avg_score > 50 else "compete"

                        domain_links.append({
                            "source": country1,
                            "target": country2,
                            "value": round(weight, 1),
                            "score": round(avg_score, 1),
                            "type": relation_type,
                            "keywords": [kw for kw, _ in top_keywords[:3]],
                            "lineStyle": {
                                "width": min(10, weight / 2),
                                "curveness": 0.2
                            }
                        })

                # 根据领域调整节点大小
                domain_nodes = []
                for node in nodes:
                    # 根据领域相关性调整节点权重
                    domain_weight = node["value"] * config["weight_multiplier"]
                    domain_nodes.append({
                        **node,
                        "value": round(domain_weight, 1),
                        "symbolSize": min(80, max(25, domain_weight * 1.5))
                    })

                domains_data[domain_key] = {
                    "nodes": domain_nodes,
                    "links": domain_links
                }

            # 处理日期范围显示
            try:
                if isinstance(earliest_date, str):
                    # 尝试解析字符串日期
                    from dateutil import parser
                    earliest_date_obj = parser.parse(earliest_date)
                else:
                    earliest_date_obj = earliest_date
                date_range_str = f"{earliest_date_obj.strftime('%Y-%m-%d')} 至 {datetime.now().strftime('%Y-%m-%d')}"
            except Exception:
                date_range_str = f"{datetime.now().strftime('%Y-%m-%d')} 至 {datetime.now().strftime('%Y-%m-%d')}"

            # 构建返回结果
            result = {
                "nodes": nodes,
                "links": links,
                "domainsData": domains_data,
                "categories": [
                    {"name": "合作型", "itemStyle": {"color": "#5470c6"}},
                    {"name": "对抗型", "itemStyle": {"color": "#ee6666"}},
                    {"name": "中立型", "itemStyle": {"color": "#91cc75"}}
                ],
                "totalNews": len(news_list),
                "dateRange": date_range_str,
                "updateTime": datetime.now().isoformat()
            }

            # 如果指定了领域，返回该领域的数据
            if domain and domain in domains_data:
                domain_data = domains_data[domain]
                result["nodes"] = domain_data["nodes"]
                result["links"] = domain_data["links"]
                result["selectedDomain"] = domain
                logger.info(f"返回 {domain} 领域的网络图数据: {len(domain_data['nodes'])} 个节点, {len(domain_data['links'])} 条边")
            else:
                logger.info(f"返回全部领域的网络图数据: {len(nodes)} 个节点, {len(links)} 条边, 3个领域")

            # 保存到数据库
            data_key = f"days_{days}"
            if domain:
                data_key += f"_domain_{domain}"
            await self._save_to_db_async("network_graph", data_key, result)

            return result

        except Exception as e:
            logger.error(f"生成网络图数据失败: {e}")
            return {"error": str(e)}
        finally:
            db.close()

    async def get_world_sentiment_data(self, days: int = 30) -> Dict[str, Any]:
        """
        获取全球地缘情感热力图数据

        使用情感分析算法和主题建模
        """
        data_key = f"days_{days}"
        cached = await self._get_cached_data("world_sentiment", data_key)
        if cached:
            return cached

        db = next(get_db())

        try:
            # 获取数据库中最早的新闻日期
            earliest_news = db.query(News).order_by(News.publish_time.asc()).first()
            start_date = earliest_news.publish_time if earliest_news else datetime.now() - timedelta(days=days)

            sentiment_data = []

            for country in self.countries:
                # 转换start_date为字符串格式进行比较
                if isinstance(start_date, str):
                    start_date_str = start_date
                else:
                    start_date_str = start_date.strftime("%Y-%m-%d")
                
                # 查询提及该国家的新闻（优先使用content_text_clean，如果没有则使用content_text）
                news_list = db.query(News).filter(
                    News.publish_time >= start_date_str,
                    ((News.content_text_clean.isnot(None)) & (News.content_text_clean.contains(country))) |
                    ((News.content_text.isnot(None)) & (News.content_text.contains(country)))
                ).limit(50).all()

                if not news_list:
                    continue

                news_count = len(news_list)

                # 收集所有文本
                texts = []
                sentiment_scores = []

                for news in news_list:
                    content = news.content_text_clean or news.content_text or ""
                    if content:
                        texts.append(content)
                        sentiment = self._analyze_sentiment(content)
                        sentiment_scores.append(sentiment["score"])

                # 计算加权平均情感分
                if sentiment_scores:
                    avg_sentiment = sum(sentiment_scores) / len(sentiment_scores)
                    # 归一化到-1到1
                    avg_sentiment = max(-1, min(1, avg_sentiment))
                else:
                    avg_sentiment = 0

                # 提取关键词
                keywords = self._extract_keywords(texts, 5)

                # 确定风险等级
                if avg_sentiment < -0.5:
                    risk_level = "高风险"
                    color = "#d94e5d"
                elif avg_sentiment < -0.2:
                    risk_level = "中风险"
                    color = "#f3c242"
                elif avg_sentiment > 0.3:
                    risk_level = "合作态势"
                    color = "#60b564"
                else:
                    risk_level = "中性"
                    color = "#5470c6"

                sentiment_data.append({
                    "name": country,
                    "value": round(avg_sentiment, 2),
                    "count": news_count,
                    "riskLevel": risk_level,
                    "color": color,
                    "keywords": keywords,
                    "sampleTexts": [texts[0][:100] + "..." if texts else ""]
                })

            # 按情感得分排序
            sentiment_data.sort(key=lambda x: x["value"], reverse=True)

            # 处理日期范围显示
            try:
                if isinstance(start_date, str):
                    # 尝试解析字符串日期
                    from dateutil import parser
                    start_date_obj = parser.parse(start_date)
                else:
                    start_date_obj = start_date
                date_range_str = f"{start_date_obj.strftime('%Y-%m-%d')} 至 {datetime.now().strftime('%Y-%m-%d')}"
            except Exception:
                date_range_str = f"{datetime.now().strftime('%Y-%m-%d')} 至 {datetime.now().strftime('%Y-%m-%d')}"

            result = {
                "data": sentiment_data,
                "dateRange": date_range_str,
                "totalCountries": len([d for d in sentiment_data if d['count'] > 0]),
                "avgSentiment": round(sum(d["value"] for d in sentiment_data) / len(sentiment_data), 2) if sentiment_data else 0,
                "updateTime": datetime.now().isoformat()
            }

            # 保存到数据库
            await self._save_to_db_async("world_sentiment", f"days_{days}", result)
            logger.info(f"情感热力图数据生成完成: {len(sentiment_data)} 个国家")

            return result

        except Exception as e:
            logger.error(f"生成情感热力图数据失败: {e}")
            return {"error": str(e)}
        finally:
            db.close()

    async def get_theme_river_data(self, months: int = 12) -> Dict[str, Any]:
        """
        获取外交核心议题演变图数据

        使用时间序列分析和动态主题跟踪
        """
        data_key = f"months_{months}"
        cached = await self._get_cached_data("theme_river", data_key)
        if cached:
            return cached

        db = next(get_db())

        try:
            # 获取数据库中最早的新闻日期
            earliest_news = db.query(News).order_by(News.publish_time.asc()).first()
            earliest_date_str = earliest_news.publish_time if earliest_news else None
            
            # 获取数据库中最新的新闻日期
            latest_news = db.query(News).order_by(News.publish_time.desc()).first()
            latest_date_str = latest_news.publish_time if latest_news else None

            # 解析日期
            from dateutil import parser
            try:
                if earliest_date_str:
                    earliest_date = parser.parse(earliest_date_str)
                else:
                    earliest_date = datetime.now() - timedelta(days=365)
                
                if latest_date_str:
                    latest_date = parser.parse(latest_date_str)
                else:
                    latest_date = datetime.now()
            except Exception:
                # 如果解析失败，使用默认值
                earliest_date = datetime.now() - timedelta(days=365)
                latest_date = datetime.now()

            # 按月统计各议题热度
            data = []
            categories = self.topics.copy()

            # 从最早日期开始，逐月统计
            current_date = earliest_date.replace(day=1)
            end_date = latest_date.replace(day=1)

            while current_date <= end_date:
                month_start = current_date

                # 计算下一个月的第一天作为结束
                if month_start.month == 12:
                    month_end = month_start.replace(year=month_start.year + 1, month=1)
                else:
                    month_end = month_start.replace(month=month_start.month + 1)

                month_label = month_start.strftime("%Y-%m")

                # 统计每个议题的提及量
                month_data = {"month": month_label}

                for topic in self.topics:
                    # 转换月份范围为字符串格式进行比较
                    month_start_str = month_start.strftime("%Y-%m-%d")
                    month_end_str = month_end.strftime("%Y-%m-%d")
                    
                    count = db.query(func.count(News.id)).filter(
                        News.publish_time >= month_start_str,
                        News.publish_time < month_end_str,
                        ((News.content_text_clean.isnot(None)) & (News.content_text_clean.contains(topic))) |
                        ((News.content_text.isnot(None)) & (News.content_text.contains(topic)))
                    ).scalar() or 0

                    month_data[topic] = count

                data.append(month_data)

                # 移动到下一个月
                current_date = month_end

            # 计算每个议题的趋势
            topic_trends = {}
            for topic in self.topics:
                values = [d[topic] for d in data]
                if len(values) >= 2 and values[-1] > 0:
                    # 计算增长率
                    growth = (values[0] - values[-1]) / values[-1] * 100
                else:
                    growth = 0

                topic_trends[topic] = {
                    "total": sum(values),
                    "avg": round(sum(values) / len(values), 1) if values else 0,
                    "growth": round(growth, 1),
                    "trend": "上升" if growth > 10 else "下降" if growth < -10 else "平稳"
                }

            # 找出热门议题
            hot_topics = sorted(topic_trends.items(), key=lambda x: x[1]["total"], reverse=True)[:5]

            result = {
                "data": data,
                "categories": categories,
                "topicTrends": topic_trends,
                "hotTopics": [{"name": name, **info} for name, info in hot_topics],
                "totalMonths": months,
                "dateRange": f"{(datetime.now() - timedelta(days=30*months)).strftime('%Y-%m')} 至 {datetime.now().strftime('%Y-%m')}",
                "updateTime": datetime.now().isoformat()
            }

            # 保存到数据库
            await self._save_to_db_async("theme_river", f"months_{months}", result)
            logger.info(f"议题演变图数据生成完成: {len(data)} 个月的数据")

            return result

        except Exception as e:
            logger.error(f"生成议题演变图数据失败: {e}")
            return {"error": str(e)}
        finally:
            db.close()

    async def _save_to_db_async(self, dashboard_type: str, data_key: str, data_value: Dict[str, Any]):
        """异步保存数据到数据库"""
        try:
            with engine.connect() as conn:
                # 查找是否已存在相同的记录
                existing = conn.execute(text("""
                    SELECT id FROM public_visualization
                    WHERE dashboard_type = :dashboard_type AND data_key = :data_key
                """), {"dashboard_type": dashboard_type, "data_key": data_key}).fetchone()

                now = datetime.now()

                if existing:
                    # 更新现有记录
                    conn.execute(text("""
                        UPDATE public_visualization
                        SET data_value = :data_value, updated_at = :updated_at
                        WHERE dashboard_type = :dashboard_type AND data_key = :data_key
                    """), {
                        "dashboard_type": dashboard_type,
                        "data_key": data_key,
                        "data_value": json.dumps(data_value, ensure_ascii=False),
                        "updated_at": now
                    })
                else:
                    # 创建新记录
                    conn.execute(text("""
                        INSERT INTO public_visualization (dashboard_type, data_key, data_value, created_at, updated_at)
                        VALUES (:dashboard_type, :data_key, :data_value, :created_at, :updated_at)
                    """), {
                        "dashboard_type": dashboard_type,
                        "data_key": data_key,
                        "data_value": json.dumps(data_value, ensure_ascii=False),
                        "created_at": now,
                        "updated_at": now
                    })

                conn.commit()
                logger.info(f"数据已保存: {dashboard_type}/{data_key}")

        except Exception as e:
            logger.error(f"保存数据到数据库失败: {e}")

    async def update_all_dashboards(self):
        """更新所有仪表盘数据 - 供定时任务调用"""
        logger.info("开始更新国际关系仪表盘数据...")

        try:
            # 更新三个仪表盘
            await self.get_network_graph_data(days=30)
            await self.get_world_sentiment_data(days=30)
            await self.get_theme_river_data(months=12)

            logger.info("国际关系仪表盘数据更新完成")
            return True

        except Exception as e:
            logger.error(f"更新仪表盘数据失败: {e}")
            return False


# 创建全局服务实例
international_relations_service = InternationalRelationsService()


# 定时任务函数
async def scheduled_update():
    """定时更新任务"""
    await international_relations_service.update_all_dashboards()


if __name__ == "__main__":
    # 测试运行
    asyncio.run(international_relations_service.update_all_dashboards())
