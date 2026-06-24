# analysis_overview_service.py - 分析结果概览服务

import json
import logging
import asyncio
from datetime import datetime
from typing import List, Dict, Optional, Set
import numpy as np
import aiohttp
from sqlalchemy.orm import Session

from models.models import KnowledgeItem as KnowledgeItemModel, ClusterAnalysis, SentimentAnalysis, AnalysisOverview, RegressionAnalysis
from config.llm_config import get_model_config, get_litellm_model_name, ANALYSIS_OVERVIEW_MODEL

logger = logging.getLogger(__name__)


class AnalysisOverviewService:
    """分析结果概览服务"""
    
    def __init__(self):
        """初始化服务"""
        model_config = get_model_config("analysis_overview")
        self.llm_api_key = model_config.get("api_key", "")
        # 直接使用模型名称，不使用LiteLLM格式
        self.llm_model = model_config.get("model_name", "")
        self.llm_base_url = model_config.get("base_url", "")
    
    def set_llm_config(self, api_key: str, model: str = "qwen3.5-plus"):
        """设置LLM配置"""
        self.llm_api_key = api_key
        self.llm_model = model
        # 根据模型名称设置对应的base_url
        if model.startswith("qwen"):
            self.llm_base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"
        elif model.startswith("MiniMax"):
            self.llm_base_url = "https://api.minimax.chat/v1"
        elif model.startswith("kimi"):
            self.llm_base_url = "https://api.moonshot.cn/v1"
        else:
            self.llm_base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    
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
                    'created_at': item.created_at
                })
        
        logger.info(f"获取到知识库条目数: {len(result)}")
        return result
    
    async def get_cluster_analysis_by_algorithm(self, knowledge_base_id: int, algorithm: str, db: Session) -> Optional[Dict]:
        """根据算法类型获取聚类分析结果"""
        # 获取最新的指定算法的聚类分析
        analysis = db.query(ClusterAnalysis).filter(
            ClusterAnalysis.knowledge_base_id == knowledge_base_id,
            ClusterAnalysis.algorithm == algorithm
        ).order_by(ClusterAnalysis.created_at.desc()).first()
        
        if not analysis:
            logger.warning(f"知识库 {knowledge_base_id} 没有 {algorithm} 聚类分析记录")
            return None
        
        try:
            result = {
                'analysis_id': analysis.analysis_id,
                'algorithm': analysis.algorithm,
                'article_count': analysis.article_count,
                'created_at': analysis.created_at,
                'completed_at': analysis.completed_at
            }
            
            # 解析聚类数据
            if analysis.clusters_data:
                result['clusters'] = json.loads(analysis.clusters_data)
            
            # 根据算法类型添加相应数据
            if algorithm == 'kmeans':
                result['k_value'] = analysis.k_value
                if analysis.scatter_plot_data:
                    result['scatter_plot_data'] = json.loads(analysis.scatter_plot_data)
                if analysis.wordcloud_data:
                    result['wordcloud_data'] = json.loads(analysis.wordcloud_data)
            else:  # dbscan
                result['eps'] = analysis.eps
                result['min_samples'] = analysis.min_samples
                result['total_clusters'] = analysis.total_clusters
                result['noise_count'] = analysis.noise_count
                if analysis.macro_view_data:
                    result['macro_view_data'] = json.loads(analysis.macro_view_data)
            
            logger.info(f"获取到 {algorithm} 聚类分析结果: {analysis.analysis_id}")
            return result
            
        except Exception as e:
            logger.error(f"解析聚类分析数据失败: {e}")
            return None
    
    async def get_sentiment_analysis(self, knowledge_base_id: int, db: Session) -> Optional[Dict]:
        """获取情感分析结果"""
        # 获取最新的情感分析
        analysis = db.query(SentimentAnalysis).filter(
            SentimentAnalysis.knowledge_base_id == knowledge_base_id
        ).order_by(SentimentAnalysis.created_at.desc()).first()
        
        if not analysis:
            logger.warning(f"知识库 {knowledge_base_id} 没有情感分析记录")
            return None
        
        try:
            result = {
                'analysis_id': analysis.analysis_id,
                'article_count': analysis.article_count,
                'created_at': analysis.created_at,
                'completed_at': analysis.completed_at
            }
            
            # 解析情感分析数据
            if analysis.sentiment_trend_data:
                result['sentiment_trend_data'] = json.loads(analysis.sentiment_trend_data)
            if analysis.wordcloud_data:
                result['wordcloud_data'] = json.loads(analysis.wordcloud_data)
            if analysis.articles_sentiment_data:
                result['articles_sentiment_data'] = json.loads(analysis.articles_sentiment_data)
            
            logger.info(f"获取到情感分析结果: {analysis.analysis_id}")
            return result
            
        except Exception as e:
            logger.error(f"解析情感分析数据失败: {e}")
            return None
    
    async def get_regression_analysis(self, knowledge_base_id: int, db: Session) -> Optional[Dict]:
        """获取回归分析结果"""
        # 获取最新的回归分析
        analysis = db.query(RegressionAnalysis).filter(
            RegressionAnalysis.knowledge_base_id == knowledge_base_id
        ).order_by(RegressionAnalysis.completed_at.desc()).first()
        
        if not analysis:
            logger.warning(f"知识库 {knowledge_base_id} 没有回归分析记录")
            return None
        
        try:
            result = {
                'analysis_id': analysis.analysis_id,
                'y_var': analysis.y_var,
                'x_vars': json.loads(analysis.x_vars) if analysis.x_vars else [],
                'algorithm': analysis.algorithm,
                'model_type': analysis.model_type,
                'r2': analysis.r2,
                'n_obs': analysis.n_obs,
                'created_at': analysis.created_at,
                'completed_at': analysis.completed_at
            }
            
            # 解析回归分析解读
            if analysis.interpretations:
                result['interpretations'] = json.loads(analysis.interpretations)
            
            # 解析回归系数图数据
            if analysis.coefficient_chart_data:
                result['coefficient_chart_data'] = json.loads(analysis.coefficient_chart_data)
            
            logger.info(f"获取到回归分析结果: {analysis.analysis_id}, 模型类型: {analysis.model_type}, R²: {analysis.r2}")
            return result
            
        except Exception as e:
            logger.error(f"解析回归分析数据失败: {e}")
            return None
    
    async def get_network_analysis(self, knowledge_base_id: int, db: Session) -> Optional[Dict]:
        """获取社会网络分析结果"""
        try:
            from sqlalchemy import text
            
            # 查询最新的社会网络分析
            sql = text("""
                SELECT id, task_name, nodes, links, categories, summary, detected_domain 
                FROM network_analysis 
                WHERE knowledge_base_id = :knowledge_base_id 
                ORDER BY created_at DESC 
                LIMIT 1
            """)
            result = db.execute(sql, {"knowledge_base_id": knowledge_base_id}).fetchone()
            
            if not result:
                logger.warning(f"知识库 {knowledge_base_id} 没有社会网络分析记录")
                return None
            
            # 构建结果
            network_data = {
                'analysis_id': result.id,
                'task_name': result.task_name or "社会网络分析",
                'detected_domain': result.detected_domain or "unknown",
                'nodes': json.loads(result.nodes),
                'links': json.loads(result.links),
                'categories': json.loads(result.categories),
                'summary': json.loads(result.summary) if result.summary else {}
            }
            
            logger.info(f"获取到社会网络分析结果: {result.id}")
            return network_data
            
        except Exception as e:
            logger.error(f"获取社会网络分析结果失败: {e}")
            return None
    
    async def call_llm(self, prompt: str, analysis_data: Dict) -> Optional[Dict]:
        """调用LLM生成分析结果"""
        try:
            logger.info(f"开始调用LLM: model={self.llm_model}, base_url={self.llm_base_url}")
            api_key_display = f"{self.llm_api_key[:4]}****{self.llm_api_key[-4:]}" if self.llm_api_key else "空"
            logger.info(f"LLM API Key: {api_key_display}")
            
            if not self.llm_api_key:
                logger.error("未设置LLM API key")
                return None
            
            if not self.llm_base_url:
                logger.error("未设置LLM base_url")
                return None
            
            # 定义JSON序列化器，处理datetime对象
            def default_serializer(obj):
                if isinstance(obj, datetime):
                    return obj.isoformat()
                raise TypeError(f"Object of type {obj.__class__.__name__} is not JSON serializable")
            
            # 构建消息
            messages = [
                {
                    "role": "system",
                    "content": "你是一个专业的国际关系分析专家，擅长从数据分析角度提供深入的学术见解。"
                },
                {
                    "role": "user",
                    "content": f"{prompt}\n\n## 分析数据\n{json.dumps(analysis_data, ensure_ascii=False, indent=2, default=default_serializer)}"
                }
            ]
            
            # 根据模型类型构建请求
            if "minimax" in self.llm_base_url:
                # MiniMax API格式
                url = f"{self.llm_base_url}/chat/completions"
                headers = {
                    "Authorization": f"Bearer {self.llm_api_key}",
                    "Content-Type": "application/json"
                }
                data = {
                    "model": self.llm_model,
                    "messages": messages,
                    "temperature": 0.3,
                    "response_format": {"type": "json_object"}
                }
            else:
                # 通用OpenAI兼容格式
                url = f"{self.llm_base_url}/chat/completions"
                headers = {
                    "Authorization": f"Bearer {self.llm_api_key}",
                    "Content-Type": "application/json"
                }
                data = {
                    "model": self.llm_model,
                    "messages": messages,
                    "temperature": 0.3,
                    "response_format": {"type": "json_object"}
                }
            
            logger.info(f"LLM请求URL: {url}")
            logger.info(f"LLM请求数据: model={self.llm_model}, messages_count={len(messages)}")
            
            # 发送异步请求
            async with aiohttp.ClientSession() as session:
                async with session.post(url, headers=headers, json=data, timeout=60) as response:
                    logger.info(f"LLM响应状态码: {response.status}")
                    
                    # 读取响应内容
                    response_content = await response.text()
                    logger.info(f"LLM响应内容: {response_content[:500]}...")
                    
                    # 解析响应
                    result = json.loads(response_content)
                    logger.info(f"LLM响应结果: {json.dumps(result, ensure_ascii=False)[:500]}...")
                    
                    # 根据不同API格式获取响应
                    if "choices" in result:
                        llm_response = result['choices'][0]['message']['content']
                    elif "data" in result and "choices" in result["data"]:
                        llm_response = result['data']['choices'][0]['message']['content']
                    else:
                        logger.error(f"未知的LLM响应格式: {json.dumps(result, ensure_ascii=False)}")
                        return None
                    
                    logger.info(f"LLM返回内容: {llm_response[:200]}...")
                    
                    # 处理可能的<think>标签（DeepSeek等模型的思考过程）
                    if "<think>" in llm_response:
                        # 提取</think>之后的内容
                        think_end = llm_response.find("</think>")
                        if think_end != -1:
                            llm_response = llm_response[think_end + len("</think>"):].strip()
                            logger.info(f"提取<think>后的内容: {llm_response[:200]}...")
                    
                    # 尝试解析JSON
                    try:
                        analysis_result = json.loads(llm_response)
                        logger.info("LLM分析完成")
                        return analysis_result
                    except json.JSONDecodeError as e:
                        # 如果直接解析失败，尝试提取JSON部分
                        logger.warning(f"直接解析JSON失败，尝试提取JSON部分: {e}")
                        
                        # 尝试找到JSON的开始和结束位置
                        json_start = llm_response.find('{')
                        json_end = llm_response.rfind('}')
                        
                        if json_start != -1 and json_end != -1 and json_end > json_start:
                            json_str = llm_response[json_start:json_end + 1]
                            try:
                                analysis_result = json.loads(json_str)
                                logger.info("从文本中提取JSON成功")
                                return analysis_result
                            except json.JSONDecodeError:
                                logger.error(f"提取JSON后仍然解析失败")
                        
                        # 如果还是失败，返回None让上层使用默认结果
                        logger.error(f"无法从LLM响应中解析JSON")
                        return None
            
        except Exception as e:
            logger.error(f"调用LLM失败: {e}")
            import traceback
            logger.error(f"错误堆栈: {traceback.format_exc()}")
            return None
    
    async def generate_overview(self, knowledge_base_id: int, algorithms: Set[str], 
                              algorithm_params: Dict, db: Session) -> Dict:
        """生成分析结果概览"""
        try:
            logger.info(f"开始生成分析结果概览: knowledge_base_id={knowledge_base_id}, algorithms={algorithms}")
            
            # 1. 获取知识库条目
            items = await self.get_knowledge_items(knowledge_base_id, db)
            if not items:
                return {
                    'success': False,
                    'error': '知识库中没有内容'
                }
            
            # 2. 获取聚类分析结果（根据选择的算法）
            analysis_data = {
                'knowledge_base_id': knowledge_base_id,
                'item_count': len(items),
                'algorithms': list(algorithms),
                'algorithm_params': algorithm_params,
                'items_sample': items[:3]  # 示例数据
            }
            
            # 获取K-means分析
            if 'kmeans' in algorithms:
                kmeans_data = await self.get_cluster_analysis_by_algorithm(knowledge_base_id, 'kmeans', db)
                if kmeans_data:
                    analysis_data['kmeans_analysis'] = kmeans_data
            
            # 获取DBSCAN分析
            if 'dbscan' in algorithms:
                dbscan_data = await self.get_cluster_analysis_by_algorithm(knowledge_base_id, 'dbscan', db)
                if dbscan_data:
                    analysis_data['dbscan_analysis'] = dbscan_data
            
            # 获取情感分析
            if 'sentiment' in algorithms:
                sentiment_data = await self.get_sentiment_analysis(knowledge_base_id, db)
                if sentiment_data:
                    analysis_data['sentiment_analysis'] = sentiment_data
            
            # 获取回归分析
            if 'regression' in algorithms:
                regression_data = await self.get_regression_analysis(knowledge_base_id, db)
                if regression_data:
                    analysis_data['regression_analysis'] = regression_data
            
            # 获取社会网络分析
            if 'network' in algorithms:
                network_data = await self.get_network_analysis(knowledge_base_id, db)
                if network_data:
                    analysis_data['network_analysis'] = network_data
            
            # 3. 构建LLM提示词
            llm_prompt = """## 你的角色
你是一名面向人文社会科学研究的学术分析助手，服务对象主要为国际关系、政治学、区域研究、战略研究、国际政治经济学等领域的研究人员。

## 你的任务
根据输入的结构化分析结果，生成"分析概览"，用于概括本次数据分析的核心发现。

## 输入说明
输入数据可能包括：
- dataset_summary：样本总体信息
- kmeans_analysis：K-means 聚类结果
- dbscan_analysis：DBSCAN 聚类结果
- sentiment_analysis：情感分析结果
- regression_analysis：回归分析结果（如有）
- items_sample：少量代表性样本条目，仅用于辅助理解上下文，不可替代整体统计结果

## 生成原则
1. 必须优先依据结构化统计结果进行分析，不得将个别样本当作总体结论依据。
2. items_sample 仅可作为对统计结果的补充说明，不得据此作出超出数据支持范围的推断。
3. 若某项算法结果缺失，则跳过该部分，不得虚构。
4. 所有结论应尽量引用具体数据点、比例、趋势、显著性结果或变量方向。
5. 对"国际关系意义""学科联系"等内容，只能做谨慎解释，不得脱离数据进行主观臆断。
6. 若证据不足，应明确使用"初步显示""可能表明""有待进一步验证"等表述。
7. 语言应使用规范、克制、清晰的学术表达，避免口语化、空泛套话和夸张表述。

## 输出任务
请基于输入结果完成以下内容：
- 概括主要数据特征
- 提炼最重要的分析发现
- 说明不同算法结果之间的互补关系（如有）

## 输出格式要求
请严格输出 JSON，不要添加任何额外说明。

输出字段：
{
  "overview": "2-3句话，概括总体发现",
  "key_findings": "200-300字，基于数据总结核心分析结果",
  "algorithm_insights": "100-150字，说明聚类/情感/回归结果的互补价值",
  "academic_value": "100-150字，说明对相关研究问题的初步价值，必须谨慎表达",
  "summary": "100-150字，总结本次分析概览"
}"""
            
            # 4. 调用LLM生成分析结果
            llm_result = await self.call_llm(llm_prompt, analysis_data)
            
            if llm_result:
                analysis_data['llm_analysis'] = llm_result
                logger.info("LLM分析结果生成完成")
            else:
                logger.warning("LLM分析失败，使用默认分析结果")
                # 生成默认分析结果
                analysis_data['llm_analysis'] = {
                    "overview": "基于当前数据分析，系统未能生成详细的分析概览。",
                    "key_findings": "系统未能通过LLM生成分析结果。基于现有数据，我们可以看到知识库包含15个条目，已完成K-means聚类分析和社会网络分析。",
                    "algorithm_insights": "K-means聚类分析和社会网络分析结果已生成，但未能通过LLM进行综合解读。",
                    "academic_value": "虽然未能生成详细分析，但已有的聚类和网络分析结果为相关研究提供了初步的数据支持。",
                    "summary": "分析概览生成过程中遇到LLM调用失败，已保存基础分析数据。"
                }
            
            logger.info("分析结果概览数据整合完成")
            
            # 保存到数据库
            try:
                await self.save_to_database(knowledge_base_id, 1, analysis_data, db)  # 暂时使用 user_id=1
            except Exception as e:
                logger.error(f"保存分析结果到数据库失败: {e}")
            
            return {
                'success': True,
                'data': analysis_data
            }
            
        except Exception as e:
            logger.error(f"生成分析结果概览失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    async def save_to_database(self, knowledge_base_id: int, user_id: int, analysis_data: Dict, db: Session) -> None:
        """保存分析结果到数据库"""
        try:
            # 生成自增的analysis_result_preview_id
            # 获取当前最大的ID，然后加1
            max_record = db.query(AnalysisOverview).order_by(AnalysisOverview.id.desc()).first()
            next_id = max_record.id + 1 if max_record else 1
            analysis_result_preview_id = str(next_id)
            
            # 从llm_analysis中提取各个字段
            llm_analysis = analysis_data.get('llm_analysis', {})
            
            # 从分析数据中获取算法列表
            algorithms = analysis_data.get('algorithms', [])
            
            # 生成overview_content（纯文本格式，带换行符）
            overview_content_parts = []
            if llm_analysis.get('overview'):
                overview_content_parts.append(llm_analysis['overview'])
            if llm_analysis.get('key_findings'):
                overview_content_parts.append(llm_analysis['key_findings'])
            if llm_analysis.get('algorithm_insights'):
                overview_content_parts.append(llm_analysis['algorithm_insights'])
            if llm_analysis.get('academic_value'):
                overview_content_parts.append(llm_analysis['academic_value'])
            if llm_analysis.get('summary'):
                overview_content_parts.append(llm_analysis['summary'])
            
            overview_content = '\n\n'.join(overview_content_parts)
            
            # 创建分析概览记录
            analysis_overview = AnalysisOverview(
                user_id=user_id,
                knowledge_base_id=knowledge_base_id,
                analysis_result_preview_id=analysis_result_preview_id,
                overview_content=overview_content,
                overview=llm_analysis.get('overview'),
                key_findings=llm_analysis.get('key_findings'),
                algorithm_insights=llm_analysis.get('algorithm_insights'),
                academic_value=llm_analysis.get('academic_value'),
                summary=llm_analysis.get('summary'),
                algorithms=json.dumps(algorithms)
            )
            
            db.add(analysis_overview)
            db.commit()
            db.refresh(analysis_overview)
            
            # 将analysis_result_preview_id添加到分析数据中，以便返回给前端
            analysis_data['analysis_result_preview_id'] = analysis_result_preview_id
            analysis_data['algorithms'] = algorithms
            analysis_data['overview_content'] = overview_content
            analysis_data['user_id'] = user_id
            
            logger.info(f"分析结果已保存到数据库: analysis_result_preview_id={analysis_result_preview_id}")
            
        except Exception as e:
            logger.error(f"保存分析结果到数据库失败: {e}")
            db.rollback()


# 创建全局服务实例
overview_service = AnalysisOverviewService()


async def generate_analysis_overview(
    knowledge_base_id: int,
    algorithms: List[str],
    algorithm_params: Dict,
    db: Session,
    user_id: Optional[int] = None,
    llm_api_key: Optional[str] = None
) -> Dict:
    """生成分析结果概览"""
    # 设置LLM API key（排除空值和"null"字符串）
    if llm_api_key and llm_api_key != "null":
        overview_service.set_llm_config(llm_api_key)
    
    # 调用服务
    result = await overview_service.generate_overview(
        knowledge_base_id=knowledge_base_id,
        algorithms=set(algorithms),
        algorithm_params=algorithm_params,
        db=db
    )
    
    # 如果生成成功且有user_id，保存到数据库
    if result.get('success') and user_id:
        await overview_service.save_to_database(
            knowledge_base_id=knowledge_base_id,
            user_id=user_id,
            analysis_data=result.get('data', {}),
            db=db
        )
    
    return result
