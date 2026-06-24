# report_service.py - 分析报告生成服务

import json
import logging
import asyncio
from datetime import datetime
from typing import List, Dict, Optional, Set
import numpy as np
from sqlalchemy.orm import Session

import litellm
from models.models import AnalysisOverview
from config.llm_config import get_model_config, get_litellm_model_name, REPORT_GENERATION_MODEL, get_experiment_model_config, get_experiment_model_litellm_name

logger = logging.getLogger(__name__)


class ReportService:
    """分析报告生成服务"""
    
    def __init__(self):
        """初始化服务"""
        self.llm_config = REPORT_GENERATION_MODEL
        self.llm_api_key = self.llm_config.get("api_key")
        self.llm_model = get_litellm_model_name(self.llm_config)  # 使用LiteLLM格式
        self.llm_base_url = self.llm_config.get("base_url")
        
    def set_llm_config(self, api_key: str, model: str = None, base_url: Optional[str] = None):
        """设置LLM配置"""
        self.llm_api_key = api_key
        if model:
            self.llm_model = model
        if base_url:
            self.llm_base_url = base_url
    
    async def get_analysis_overviews(self, analysis_result_preview_ids: List[str], db: Session) -> List[Dict]:
        """获取分析概览"""
        if not analysis_result_preview_ids:
            return []
        
        analyses = db.query(AnalysisOverview).filter(
            AnalysisOverview.analysis_result_preview_id.in_(analysis_result_preview_ids)
        ).all()
        
        result = []
        for analysis in analyses:
            result.append({
                'analysis_result_preview_id': analysis.analysis_result_preview_id,
                'overview': analysis.overview,
                'key_findings': analysis.key_findings,
                'algorithm_insights': analysis.algorithm_insights,
                'academic_value': analysis.academic_value,
                'summary': analysis.summary
            })
        
        logger.info(f"获取到分析概览数: {len(result)}")
        return result
    
    async def call_llm(self, prompt: str, report_data: Dict, stream: bool = False):
        """调用LLM生成分析报告"""
        try:
            if not self.llm_api_key:
                logger.error("未设置LLM API key")
                return None
            
            # 定义JSON序列化器，处理datetime对象
            def default_serializer(obj):
                if isinstance(obj, datetime):
                    return obj.isoformat()
                raise TypeError(f"Object of type {obj.__class__.__name__} is not JSON serializable")
            
            messages = [
                {
                    "role": "system",
                    "content": "你是一个专业的学术研究综述专家，擅长整合多源信息，生成高质量的研究综述报告。你的报告应该面向文科老师和学者，帮助他们的研究和探索。"
                },
                {
                    "role": "user",
                    "content": f"{prompt}\n\n## 报告数据\n{json.dumps(report_data, ensure_ascii=False, indent=2, default=default_serializer)}"
                }
            ]
            
            # 使用LiteLLM调用模型（支持流式输出）
            response = await litellm.acompletion(
                model=self.llm_model,  # 直接使用设置的模型名称
                messages=messages,
                temperature=0.3,
                api_key=self.llm_api_key,
                base_url=self.llm_base_url,
                stream=stream
            )
            
            if stream:
                # 流式输出
                return response
            else:
                # 非流式输出
                llm_response = response.choices[0].message.content
                logger.info("LLM报告生成完成")
                return llm_response
            
        except Exception as e:
            logger.error(f"调用LLM失败: {e}")
            return None
    
    async def generate_report(self, user_id: int, knowledge_base_id: int, 
                            analysis_goal: str, retrieved_documents: List[Dict],
                            analysis_result_preview_ids: List[str], db: Session, stream: bool = False):
        """生成分析报告"""
        try:
            logger.info(f"开始生成分析报告: user_id={user_id}, knowledge_base_id={knowledge_base_id}")
            
            # 1. 获取分析概览
            analysis_overviews = await self.get_analysis_overviews(analysis_result_preview_ids, db)
            
            # 2. 构建报告数据
            report_data = {
                'user_id': user_id,
                'knowledge_base_id': knowledge_base_id,
                'analysis_goal': analysis_goal,
                'retrieved_documents': retrieved_documents,
                'analysis_overviews': analysis_overviews,
                'document_count': len(retrieved_documents),
                'overview_count': len(analysis_overviews),
                'generated_at': datetime.now()
            }
            
            # 3. 构建LLM提示词
            llm_prompt = """## 你的任务

作为一名专业的学术研究综述专家，你需要基于提供的报告数据，生成一篇高质量的研究综述报告。

## 输入数据

- **检索文档**: 从知识库中检索到的相关文章，包含标题、内容和相关度得分
- **分析目标**: 用户输入的分析目标文本
- **分析概览**: 之前生成的分析概览结果（如果有）

## 报告要求

1. **报告结构**:
   - 标题: 与分析目标相关的研究综述标题
   - 摘要: 简要概括报告内容和主要发现
   - 引言: 介绍研究背景和分析目标
   - 文献综述: 基于检索的文档进行综合分析，体现关键主题或领域，要包含每篇文献的作者提出的一些观点（如果有的话），不能只是阐述某篇文献指出xxx内容，要对应到人
   - 分析结果: 结合分析概览的结果（如果有）
   - 研究价值: 分析研究的学术价值和应用意义
   - 结论与建议: 总结主要发现并提出研究建议
   - 参考文献: 列出使用的检索文档

2. **写作风格**:
   - 使用学术、专业的语言
   - 逻辑清晰，结构严谨
   - 面向文科老师和学者，方便他们的研究和探索
   - 体现批判性思维和综合分析能力

3. **内容要求**:
   - 突出检索文档的整体分析，体现关键主题或领域
   - 结合分析概览的分析结果（如果有）
   - 紧密围绕用户输入的分析目标
   - 分析研究价值和学术意义
   - 与研究综述相关
   - 整体不超过2000字，每部分的字数要合理

## 输出格式

生成完整的研究综述报告，使用Markdown格式，包含所有必要的章节。
"""
            
            # 4. 调用LLM生成报告
            if stream:
                # 流式输出
                report_stream = await self.call_llm(llm_prompt, report_data, stream=True)
                if report_stream:
                    # 返回流式生成器
                    async def generate_stream():
                        full_content = ""
                        in_think_tag = False
                        try:
                            async for chunk in report_stream:
                                if hasattr(chunk, 'choices') and chunk.choices:
                                    delta = chunk.choices[0].delta
                                    if hasattr(delta, 'content') and delta.content:
                                        content = delta.content
                                        
                                        # 过滤think标签内容（支持尖括号和方括号格式）
                                        if '<think>' in content or '\n\n<think>' in content:
                                            in_think_tag = True
                                            # 只保留标签前的内容
                                            if '<think>' in content:
                                                content = content.split('<think>')[0]
                                            else:
                                                content = content.split('\n\n<think>')[0]
                                        elif in_think_tag and '</think>' in content:
                                            in_think_tag = False
                                            # 只保留标签后的内容
                                            content = content.split('</think>')[1]
                                        elif in_think_tag:
                                            # 跳过think标签内的内容
                                            continue
                                        
                                        if content:
                                            full_content += content
                                            yield content
                            logger.info("LLM流式报告生成完成")
                        except Exception as e:
                            logger.error(f"流式生成报告失败: {e}")
                            yield f"\n\n[生成失败: {str(e)}]"
                    
                    return {
                        'success': True,
                        'stream': generate_stream(),
                        'data': {
                            'document_count': len(retrieved_documents),
                            'overview_count': len(analysis_overviews),
                            'generated_at': datetime.now().isoformat()
                        }
                    }
                else:
                    return {
                        'success': False,
                        'error': '无法启动流式生成'
                    }
            else:
                # 非流式输出
                report_content = await self.call_llm(llm_prompt, report_data, stream=False)
                
                # 过滤think标签内容（支持尖括号和方括号格式）
                if report_content:
                    import re
                    # 移除<think>...</think>标签及其内容
                    report_content = re.sub(r'\n?\n?<think>.*?</think>', '', report_content, flags=re.DOTALL)
                    # 移除[think]...[/think]标签及其内容（兼容旧格式）
                    report_content = re.sub(r'\n?\n?\[think\].*?\[/think\]', '', report_content, flags=re.DOTALL)
                
                if not report_content:
                    logger.warning("LLM报告生成失败，使用默认报告")
                    report_content = f"# 研究综述报告\n\n## 摘要\n本报告基于用户的分析目标和检索的文档生成。\n\n## 分析目标\n{analysis_goal}\n\n## 检索文档数量\n{len(retrieved_documents)}\n\n## 分析概览数量\n{len(analysis_overviews)}\n\n## 结论\n报告生成失败，请稍后重试。"
                
                # 5. 构建最终结果
                final_result = {
                    'success': True,
                    'data': {
                        'report_content': report_content,
                        'document_count': len(retrieved_documents),
                        'overview_count': len(analysis_overviews),
                        'generated_at': datetime.now().isoformat()
                    }
                }
                
                logger.info("分析报告生成完成")
                return final_result
            
        except Exception as e:
            logger.error(f"生成分析报告失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }


# 创建全局服务实例
report_service = ReportService()


async def generate_report(
    user_id: int,
    knowledge_base_id: int,
    analysis_goal: str,
    retrieved_documents: List[Dict],
    analysis_result_preview_ids: List[str],
    db: Session,
    llm_api_key: Optional[str] = None,
    llm_model: Optional[str] = None,
    llm_base_url: Optional[str] = None,
    stream: bool = False
) -> Dict:
    """生成分析报告"""
    # 设置LLM配置
    if llm_api_key:
        report_service.set_llm_config(llm_api_key, llm_model, llm_base_url)
    
    # 调用服务
    result = await report_service.generate_report(
        user_id=user_id,
        knowledge_base_id=knowledge_base_id,
        analysis_goal=analysis_goal,
        retrieved_documents=retrieved_documents,
        analysis_result_preview_ids=analysis_result_preview_ids,
        db=db,
        stream=stream
    )
    
    return result


async def generate_report_by_model(
    model_name: str,
    knowledge_base_id: int,
    analysis_goal: str,
    retrieved_documents: List[Dict],
    analysis_result_preview_ids: List[str] = None,
    db: Session = None,
    stream: bool = False,
    user_id: int = 1
) -> Dict:
    """
    统一模型调度入口 - 实验评测专用
    
    根据模型名称自动获取配置并生成报告，用于多模型对比实验。
    
    Args:
        model_name: 模型名称
            - "kimi-k2.5": Kimi K2.5
            - "minimax-m2.7": MiniMax M2.7
            - "qwen3.5-plus": Qwen3.5-Plus
        knowledge_base_id: 知识库ID
        analysis_goal: 分析目标
        retrieved_documents: 检索到的文档列表
        analysis_result_preview_ids: 分析结果预览ID列表（可选）
        db: 数据库会话（可选）
        stream: 是否流式输出（默认False）
        user_id: 用户ID（默认1，用于实验）
    
    Returns:
        Dict: 包含 success, data/error 的结果字典
    """
    if analysis_result_preview_ids is None:
        analysis_result_preview_ids = []
    
    try:
        config = get_experiment_model_config(model_name)
        litellm_model_name = get_experiment_model_litellm_name(model_name)
        
        report_service.set_llm_config(
            api_key=config["api_key"],
            model=litellm_model_name,
            base_url=config["base_url"]
        )
        
        logger.info(f"实验评测 - 使用模型: {model_name} (LiteLLM: {litellm_model_name})")
        
        result = await report_service.generate_report(
            user_id=user_id,
            knowledge_base_id=knowledge_base_id,
            analysis_goal=analysis_goal,
            retrieved_documents=retrieved_documents,
            analysis_result_preview_ids=analysis_result_preview_ids,
            db=db,
            stream=stream
        )
        
        return result
        
    except ValueError as e:
        logger.error(f"模型配置错误: {e}")
        return {
            'success': False,
            'error': str(e)
        }
    except Exception as e:
        logger.error(f"报告生成失败: {e}")
        return {
            'success': False,
            'error': str(e)
        }