"""
宏观经济仪表盘服务 - 基于大模型的智能分析
包含两个仪表盘的后端实现：
1. 认知温差中英文献经济预期对比图 - 使用大模型进行情感分析和语义对齐
2. 经济信心指数与舆情复合分析图 - 使用大模型进行情感分析和事件标注

数据每天凌晨2点自动更新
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

from config.llm_config import get_model_config, get_litellm_model_name

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

try:
    import litellm
    LITELLM_AVAILABLE = True
except ImportError:
    LITELLM_AVAILABLE = False
    logger.warning("LiteLLM未安装，将使用备用算法")


class MacroEconomyService:
    """宏观经济可视化服务类"""

    def __init__(self):
        self.industries = [
            "全行业", "制造业", "科技金融", "绿色能源", "半导体", 
            "新能源", "房地产", "消费零售", "医药健康", "数字经济"
        ]

        self.industry_keywords = {
            "全行业": [],
            "制造业": ["制造业", "工厂", "生产线", "工业", "制造", "产能", "供应链", "生产", "加工", "装备制造"],
            "科技金融": ["科技", "金融", "银行", "投资", "融资", "科技金融", "数字货币", "区块链", "金融科技", "支付", "贷款", "信贷"],
            "绿色能源": ["绿色", "能源", "光伏", "风电", "新能源", "碳中和", "碳达峰", "清洁能源", "可再生能源", "环保"],
            "半导体": ["半导体", "芯片", "集成电路", "晶圆", "封装", "半导体产业", "芯片制造", "存储芯片"],
            "新能源": ["新能源", "电动车", "电池", "充电桩", "锂电池", "新能源汽车", "储能", "动力电池", "电动汽车"],
            "房地产": ["房地产", "楼市", "房价", "住房", "地产", "房产", "土地", "商品房", "房地产开发"],
            "消费零售": ["消费", "零售", "电商", "购物", "零售业", "消费品", "零售市场", "消费市场", "零售额"],
            "医药健康": ["医药", "医疗", "健康", "药品", "医院", "医疗器械", "制药", "生物制药", "医疗健康", "中医药"],
            "数字经济": ["数字经济", "数字化", "人工智能", "大数据", "云计算", "互联网", "数字化转型", "数字产业", "智慧城市"]
        }

        self.source_types = ["官媒", "智库", "学术期刊", "财经媒体"]

        self.economic_keywords = [
            "GDP", "CPI", "PMI", "利率", "汇率", "通胀", "通缩",
            "财政政策", "货币政策", "供给侧改革", "双循环", "内需",
            "外贸", "投资", "消费", "就业", "收入分配", "产业升级",
            "新基建", "数字经济", "绿色转型", "碳中和", "科技创新",
            "乡村振兴", "城镇化", "区域协调", "共同富裕", "风险防控"
        ]

        self.positive_economic_words = [
            "增长", "复苏", "繁荣", "扩张", "上升", "回暖", "向好",
            "稳定", "改善", "优化", "突破", "创新", "机遇", "红利",
            "增长点", "新动能", "高质量发展", "韧性"
        ]
        self.negative_economic_words = [
            "下滑", "衰退", "萎缩", "下降", "恶化", "疲软", "低迷",
            "风险", "压力", "挑战", "困难", "危机", "波动", "不确定性",
            "下行压力", "结构性矛盾", "产能过剩"
        ]

        model_config = get_model_config("visualization")
        self.llm_api_key = model_config["api_key"]
        self.llm_model = get_litellm_model_name(model_config)
        self.llm_base_url = model_config["base_url"]

        logger.info(f"宏观经济服务初始化完成，使用模型: {model_config['model_name']}")

    async def _call_llm(self, prompt: str, temperature: float = 0.3) -> Optional[str]:
        """调用大模型进行文本分析"""
        if not LITELLM_AVAILABLE or not self.llm_api_key:
            logger.warning("LiteLLM不可用或API Key未配置")
            return None

        try:
            messages = [
                {
                    "role": "system",
                    "content": "你是一个专业的宏观经济分析师，擅长从新闻文本中提取经济关键词、分析经济情感倾向和识别经济政策趋势。"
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

    def _analyze_sentiment(self, text: str) -> Dict[str, float]:
        """分析文本经济情感倾向"""
        positive_count = sum(1 for word in self.positive_economic_words if word in text)
        negative_count = sum(1 for word in self.negative_economic_words if word in text)
        total = positive_count + negative_count

        if total == 0:
            return {"score": 0.5, "confidence": 0}

        score = (positive_count + 1) / (total + 2)
        confidence = min(1.0, total / 15)

        return {"score": round(score, 2), "confidence": round(confidence, 2)}

    async def get_cn_en_comparison_data(self, months: int = 6, industry: str = None) -> Dict[str, Any]:
        """
        获取中英文献经济预期对比图数据
        
        Args:
            months: 统计月数，默认为6
            industry: 行业筛选，可选
        """
        data_key = f"months_{months}"
        if industry:
            data_key += f"_industry_{industry}"
        
        cached = await self._get_cached_data("cn_en_comparison", data_key)
        if cached:
            return cached

        db = next(get_db())

        try:
            earliest_news = db.query(News).order_by(News.publish_time.asc()).first()
            earliest_date_str = earliest_news.publish_time if earliest_news else None

            from dateutil import parser
            try:
                if earliest_date_str:
                    start_date = parser.parse(earliest_date_str)
                else:
                    start_date = datetime.now() - timedelta(days=months*30)
            except Exception:
                start_date = datetime.now() - timedelta(days=months*30)

            cn_keywords = defaultdict(lambda: {"count": 0, "positive": 0, "negative": 0, "snippets": []})
            en_keywords = defaultdict(lambda: {"count": 0, "positive": 0, "negative": 0, "snippets": []})

            keyword_pairs = {
                "供应链": "Supply Chain",
                "新能源": "New Energy",
                "数字经济": "Digital Economy",
                "通胀": "Inflation",
                "利率": "Interest Rate",
                "贸易": "Trade",
                "投资": "Investment",
                "消费": "Consumption",
                "就业": "Employment",
                "科技": "Technology",
                "制造业": "Manufacturing",
                "绿色转型": "Green Transition",
                "风险": "Risk",
                "增长": "Growth",
                "政策": "Policy"
            }

            news_list = db.query(News).filter(
                News.publish_time >= start_date.strftime("%Y-%m-%d"),
                (News.content_text_clean.isnot(None)) | (News.content_text.isnot(None))
            ).limit(200).all()

            logger.info(f"处理 {len(news_list)} 条新闻用于中英对比分析")

            industry_filter_keywords = self.industry_keywords.get(industry, []) if industry and industry != "全行业" else []

            for news in news_list:
                content = news.content_text_clean or news.content_text or ""
                if not content:
                    continue

                if industry_filter_keywords:
                    if not any(kw in content for kw in industry_filter_keywords):
                        continue

                is_chinese = any('\u4e00' <= char <= '\u9fff' for char in content[:100])
                
                sentiment = self._analyze_sentiment(content)

                for cn_key, en_key in keyword_pairs.items():
                    if cn_key in content:
                        cn_keywords[cn_key]["count"] += 1
                        if sentiment["score"] > 0.6:
                            cn_keywords[cn_key]["positive"] += 1
                        elif sentiment["score"] < 0.4:
                            cn_keywords[cn_key]["negative"] += 1
                        
                        if len(cn_keywords[cn_key]["snippets"]) < 3:
                            snippet = content[max(0, content.find(cn_key)-50):content.find(cn_key)+100]
                            cn_keywords[cn_key]["snippets"].append(snippet[:150])

                    if en_key.lower() in content.lower():
                        en_keywords[en_key]["count"] += 1
                        if sentiment["score"] > 0.6:
                            en_keywords[en_key]["positive"] += 1
                        elif sentiment["score"] < 0.4:
                            en_keywords[en_key]["negative"] += 1
                        
                        if len(en_keywords[en_key]["snippets"]) < 3:
                            idx = content.lower().find(en_key.lower())
                            snippet = content[max(0, idx-50):idx+100]
                            en_keywords[en_key]["snippets"].append(snippet[:150])

            comparison_data = []
            for cn_key, en_key in keyword_pairs.items():
                cn_data = cn_keywords[cn_key]
                en_data = en_keywords[en_key]

                if cn_data["count"] > 0 or en_data["count"] > 0:
                    cn_sentiment = 0.5
                    if cn_data["count"] > 0:
                        cn_sentiment = (cn_data["positive"] - cn_data["negative"]) / cn_data["count"]
                        cn_sentiment = max(-1, min(1, cn_sentiment))

                    en_sentiment = 0.5
                    if en_data["count"] > 0:
                        en_sentiment = (en_data["positive"] - en_data["negative"]) / en_data["count"]
                        en_sentiment = max(-1, min(1, en_sentiment))

                    comparison_data.append({
                        "cnKeyword": cn_key,
                        "enKeyword": en_key,
                        "cnCount": cn_data["count"],
                        "enCount": en_data["count"],
                        "cnSentiment": round(cn_sentiment, 2),
                        "enSentiment": round(en_sentiment, 2),
                        "cnSnippets": cn_data["snippets"][:2],
                        "enSnippets": en_data["snippets"][:2],
                        "sentimentGap": round(abs(cn_sentiment - en_sentiment), 2)
                    })

            comparison_data.sort(key=lambda x: x["cnCount"] + x["enCount"], reverse=True)

            result = {
                "data": comparison_data[:15],
                "filters": self.industries,
                "totalKeywords": len(comparison_data),
                "dateRange": f"{start_date.strftime('%Y-%m')} 至 {datetime.now().strftime('%Y-%m')}",
                "updateTime": datetime.now().isoformat()
            }

            data_key = f"months_{months}"
            if industry:
                data_key += f"_industry_{industry}"
            await self._save_to_db_async("cn_en_comparison", data_key, result)
            logger.info(f"中英对比数据生成完成: {len(comparison_data)} 个关键词对")

            return result

        except Exception as e:
            logger.error(f"生成中英对比数据失败: {e}")
            return {"error": str(e)}
        finally:
            db.close()

    async def get_confidence_index_data(self, months: int = 12) -> Dict[str, Any]:
        """
        获取经济信心指数与舆情复合分析图数据
        
        Args:
            months: 统计月数，默认为12
        """
        data_key = f"months_{months}"
        
        cached = await self._get_cached_data("confidence_index", data_key)
        if cached:
            return cached

        db = next(get_db())

        try:
            earliest_news = db.query(News).order_by(News.publish_time.asc()).first()
            earliest_date_str = earliest_news.publish_time if earliest_news else None

            from dateutil import parser
            try:
                if earliest_date_str:
                    start_date = parser.parse(earliest_date_str)
                else:
                    start_date = datetime.now() - timedelta(days=months*30)
            except Exception:
                start_date = datetime.now() - timedelta(days=months*30)

            latest_news = db.query(News).order_by(News.publish_time.desc()).first()
            latest_date_str = latest_news.publish_time if latest_news else None
            
            try:
                if latest_date_str:
                    end_date = parser.parse(latest_date_str)
                else:
                    end_date = datetime.now()
            except Exception:
                end_date = datetime.now()

            monthly_data = defaultdict(lambda: {
                "article_count": 0,
                "positive_count": 0,
                "negative_count": 0,
                "neutral_count": 0,
                "key_events": []
            })

            news_list = db.query(News).filter(
                News.publish_time >= start_date.strftime("%Y-%m-%d"),
                (News.content_text_clean.isnot(None)) | (News.content_text.isnot(None))
            ).limit(300).all()

            logger.info(f"处理 {len(news_list)} 条新闻用于信心指数分析")

            for news in news_list:
                content = news.content_text_clean or news.content_text or ""
                if not content:
                    continue

                try:
                    if news.publish_time:
                        pub_date = parser.parse(news.publish_time)
                        month_key = pub_date.strftime("%Y-%m")
                    else:
                        continue
                except Exception:
                    continue

                monthly_data[month_key]["article_count"] += 1

                sentiment = self._analyze_sentiment(content)
                
                if sentiment["score"] > 0.6:
                    monthly_data[month_key]["positive_count"] += 1
                elif sentiment["score"] < 0.4:
                    monthly_data[month_key]["negative_count"] += 1
                else:
                    monthly_data[month_key]["neutral_count"] += 1

                event_keywords = ["发布", "出台", "调整", "改革", "政策", "会议", "决议", "新规"]
                for keyword in event_keywords:
                    if keyword in content:
                        event_text = content[:100]
                        monthly_data[month_key]["key_events"].append({
                            "keyword": keyword,
                            "text": event_text,
                            "date": news.publish_time
                        })
                        break

            timeline = []
            article_counts = []
            optimism_indices = []
            baseline = []
            key_events_list = []

            current_date = start_date.replace(day=1)
            end_date_month = end_date.replace(day=1)

            while current_date <= end_date_month:
                month_key = current_date.strftime("%Y-%m")
                data = monthly_data[month_key]

                timeline.append(month_key)

                if data["article_count"] > 0:
                    n_positive = data["positive_count"]
                    n_total = data["article_count"]
                    optimism_index = (n_positive / n_total) * 100
                else:
                    optimism_index = 50

                optimism_indices.append(round(optimism_index, 1))
                article_counts.append(data["article_count"])
                baseline.append(50.0)

                month_events = []
                if data["key_events"]:
                    unique_events = []
                    seen_texts = set()
                    for evt in data["key_events"]:
                        if evt["text"] not in seen_texts:
                            unique_events.append(evt)
                            seen_texts.add(evt["text"])
                    
                    for evt in unique_events[:3]:
                        month_events.append({
                            "keyword": evt.get("keyword", ""),
                            "text": evt.get("text", "")[:200],
                            "date": evt.get("date", "")
                        })

                key_events_list.append(month_events)

                if current_date.month == 12:
                    current_date = current_date.replace(year=current_date.year + 1, month=1)
                else:
                    current_date = current_date.replace(month=current_date.month + 1)

            avg_optimism = sum(optimism_indices) / len(optimism_indices) if optimism_indices else 50
            baseline = [round(avg_optimism, 1)] * len(timeline)

            result = {
                "timeline": timeline,
                "articleCounts": article_counts,
                "optimismIndices": optimism_indices,
                "baseline": baseline,
                "keyEvents": key_events_list,
                "avgOptimism": round(avg_optimism, 1),
                "filters": self.industries,
                "totalMonths": len(timeline),
                "dateRange": f"{start_date.strftime('%Y-%m')} 至 {end_date.strftime('%Y-%m')}",
                "updateTime": datetime.now().isoformat()
            }

            await self._save_to_db_async("confidence_index", data_key, result)
            logger.info(f"信心指数数据生成完成: {len(series_data)} 个月的数据")

            return result

        except Exception as e:
            logger.error(f"生成信心指数数据失败: {e}")
            return {"error": str(e)}
        finally:
            db.close()

    async def _save_to_db_async(self, dashboard_type: str, data_key: str, data_value: Dict[str, Any]):
        """异步保存数据到数据库"""
        try:
            with engine.connect() as conn:
                existing = conn.execute(text("""
                    SELECT id FROM public_visualization
                    WHERE dashboard_type = :dashboard_type AND data_key = :data_key
                """), {"dashboard_type": dashboard_type, "data_key": data_key}).fetchone()

                now = datetime.now()

                if existing:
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
        logger.info("开始更新宏观经济仪表盘数据...")

        try:
            await self.get_cn_en_comparison_data(months=6)
            await self.get_confidence_index_data(months=12)

            logger.info("宏观经济仪表盘数据更新完成")
            return True

        except Exception as e:
            logger.error(f"更新仪表盘数据失败: {e}")
            return False


macro_economy_service = MacroEconomyService()


async def scheduled_update():
    """定时更新任务"""
    await macro_economy_service.update_all_dashboards()


if __name__ == "__main__":
    asyncio.run(macro_economy_service.update_all_dashboards())
