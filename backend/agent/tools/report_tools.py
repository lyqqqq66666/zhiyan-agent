"""
报告生成工具 - 调用真实 ReportService
"""

import logging
import json
from typing import Dict, List, Optional, Any
from datetime import datetime

logger = logging.getLogger(__name__)


async def generate_report(
    kb_id: int,
    analysis_goal: str,
    analysis_result_preview_ids: List[str] = None,
    user_id: int = 1,
    stream: bool = False
) -> Dict[str, Any]:
    """
    生成分析报告
    
    Args:
        kb_id: 知识库ID
        analysis_goal: 分析目标
        analysis_result_preview_ids: 分析结果预览ID列表
        user_id: 用户ID
        stream: 是否流式输出
        
    Returns:
        报告生成结果
    """
    try:
        from services.report_service import report_service
        from config.database import SessionLocal
        from models.models import KnowledgeItem
        
        db = SessionLocal()
        try:
            # 获取知识库中的文章作为检索文档
            articles = db.query(KnowledgeItem).filter(
                KnowledgeItem.knowledge_base_id == kb_id
            ).limit(50).all()
            
            retrieved_documents = []
            for article in articles:
                retrieved_documents.append({
                    'id': article.item_id,
                    'title': article.title or '未命名文章',
                    'content': article.content[:1000] if article.content else '',
                    'source': article.source_type or '未知来源',
                    'relevance_score': 1.0
                })
            
            if not analysis_result_preview_ids:
                analysis_result_preview_ids = []
            
            # 调用报告服务
            result = await report_service.generate_report(
                user_id=user_id,
                knowledge_base_id=kb_id,
                analysis_goal=analysis_goal,
                retrieved_documents=retrieved_documents,
                analysis_result_preview_ids=analysis_result_preview_ids,
                db=db,
                stream=stream
            )
            
            if result.get("success") and not stream:
                report_data = result.get("data") or {}
                if report_data:
                    from sqlalchemy import text

                    generated_at = report_data.get("generated_at")
                    if isinstance(generated_at, str):
                        generated_at = datetime.fromisoformat(generated_at)
                    elif generated_at is None:
                        generated_at = datetime.now()

                    insert_data = {
                        "user_id": user_id,
                        "knowledge_base_id": kb_id,
                        "analysis_goal": analysis_goal,
                        "analysis_result_preview_ids": json.dumps(analysis_result_preview_ids or []),
                        "report_content": report_data.get("report_content"),
                        "document_count": report_data.get("document_count", 0),
                        "overview_count": report_data.get("overview_count", 0),
                        "generated_at": generated_at,
                    }

                    insert_result = db.execute(text("""
                        INSERT INTO reports (user_id, knowledge_base_id, analysis_goal,
                                            analysis_result_preview_ids, report_content,
                                            document_count, overview_count, generated_at)
                        VALUES (:user_id, :knowledge_base_id, :analysis_goal,
                                :analysis_result_preview_ids, :report_content,
                                :document_count, :overview_count, :generated_at)
                    """), insert_data)
                    db.commit()

                    report_data["report_id"] = insert_result.lastrowid
                    report_data["knowledge_base_id"] = kb_id
                    result["data"] = report_data

            return result
            
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"生成报告失败: {e}")
        return {
            'success': False,
            'error': str(e)
        }


async def generate_report_stream(
    kb_id: int,
    analysis_goal: str,
    analysis_result_preview_ids: List[str] = None,
    user_id: int = 1
) -> Dict[str, Any]:
    """
    流式生成分析报告
    
    Returns:
        包含流式生成器的结果
    """
    return await generate_report(
        kb_id=kb_id,
        analysis_goal=analysis_goal,
        analysis_result_preview_ids=analysis_result_preview_ids,
        user_id=user_id,
        stream=True
    )


def get_report_status(report_id: str) -> Dict[str, Any]:
    """
    获取报告状态（预留接口）
    
    当前实现：报告生成是同步的，直接返回完成状态
    """
    return {
        'success': True,
        'report_id': report_id,
        'status': 'completed',
        'message': '报告已生成完成'
    }
