import logging
import json
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import and_

from models.models import (
    PersonalVisualization, AnalysisTask, AnalysisSubtask,
    ClusterAnalysis, SentimentAnalysis, RegressionAnalysis, KnowledgeBase,
    AnalysisOverview
)
from models.schemas import DEFAULT_AREA_TAGS

logger = logging.getLogger(__name__)


def save_personal_visualization(
    db: Session,
    user_id: int,
    task_id: str,
    title: str,
    area: Optional[str] = None
) -> Dict[str, Any]:
    if area is None:
        area = DEFAULT_AREA_TAGS[0]
    
    task = db.query(AnalysisTask).filter(AnalysisTask.task_id == task_id).first()
    if not task:
        return {"success": False, "message": "任务不存在"}
    
    if task.status != "completed":
        return {"success": False, "message": f"任务状态为 {task.status}，尚未完成"}
    
    if task.user_id != user_id:
        return {"success": False, "message": "无权限保存该任务"}
    
    subtasks = db.query(AnalysisSubtask).filter(AnalysisSubtask.task_id == task_id).all()
    if not subtasks:
        return {"success": False, "message": "该任务没有子任务"}
    
    # 获取分析结果概览数据
    overview_data = None
    overview = db.query(AnalysisOverview).filter(
        AnalysisOverview.user_id == user_id,
        AnalysisOverview.knowledge_base_id == task.knowledge_base_id
    ).order_by(AnalysisOverview.analysis_date.desc()).first()
    
    if overview:
        overview_data = {
            "overview": overview.overview,
            "key_findings": overview.key_findings,
            "algorithm_insights": overview.algorithm_insights,
            "academic_value": overview.academic_value,
            "summary": overview.summary,
            "overview_content": overview.overview_content
        }
    
    results = []
    algorithm_results = {}
    
    for subtask in subtasks:
        if subtask.status != "completed":
            continue
        
        algorithm = subtask.algorithm
        result_id = subtask.result_id
        
        chart_data = _get_chart_data(db, algorithm, result_id)
        algorithm_results[algorithm] = chart_data
        
        existing = db.query(PersonalVisualization).filter(
            and_(
                PersonalVisualization.user_id == user_id,
                PersonalVisualization.task_id == task_id,
                PersonalVisualization.algorithm == algorithm
            )
        ).first()
        
        if existing:
            results.append({
                "visualization_id": existing.visualization_id,
                "algorithm": algorithm,
                "message": "该算法类型已保存"
            })
            continue
        
        visualization = PersonalVisualization(
            user_id=user_id,
            knowledge_base_id=task.knowledge_base_id,
            task_id=task_id,
            title=title,
            algorithm=algorithm,
            area=area,
            chart_data=json.dumps(chart_data, ensure_ascii=False) if chart_data else None
        )
        db.add(visualization)
        db.flush()
        
        results.append({
            "visualization_id": visualization.visualization_id,
            "algorithm": algorithm,
            "message": "保存成功"
        })
    
    if not results:
        return {"success": False, "message": "没有已完成的子任务可保存"}
    
    db.commit()
    
    # 构建返回数据
    return {
        "success": True,
        "message": "保存成功",
        "data": {
            "visualization_ids": [r["visualization_id"] for r in results],
            "title": title,
            "area": area,
            "algorithm_results": algorithm_results,
            "llm_analysis": overview_data
        },
        "results": results
    }


def _get_chart_data(db: Session, algorithm: str, result_id: int) -> Optional[Dict[str, Any]]:
    if algorithm == "kmeans":
        cluster = db.query(ClusterAnalysis).filter(
            ClusterAnalysis.analysis_id == result_id,
            ClusterAnalysis.algorithm == "kmeans"
        ).first()
        if cluster:
            return {
                "scatter_plot_data": json.loads(cluster.scatter_plot_data) if cluster.scatter_plot_data else None,
                "wordcloud_data": json.loads(cluster.wordcloud_data) if cluster.wordcloud_data else None,
                "bar_chart_data": json.loads(cluster.bar_chart_data) if cluster.bar_chart_data else None,
                "clusters_data": json.loads(cluster.clusters_data) if cluster.clusters_data else None,
                "k_value": cluster.k_value,
                "article_count": cluster.article_count
            }
    
    elif algorithm == "dbscan":
        cluster = db.query(ClusterAnalysis).filter(
            ClusterAnalysis.analysis_id == result_id,
            ClusterAnalysis.algorithm == "dbscan"
        ).first()
        if cluster:
            return {
                "macro_view_data": json.loads(cluster.macro_view_data) if cluster.macro_view_data else None,
                "content_view_data": json.loads(cluster.content_view_data) if cluster.content_view_data else None,
                "outlier_view_data": json.loads(cluster.outlier_view_data) if cluster.outlier_view_data else None,
                "clusters_data": json.loads(cluster.clusters_data) if cluster.clusters_data else None,
                "eps": cluster.eps,
                "min_samples": cluster.min_samples,
                "total_clusters": cluster.total_clusters,
                "noise_count": cluster.noise_count,
                "article_count": cluster.article_count
            }
    
    elif algorithm == "sentiment":
        sentiment = db.query(SentimentAnalysis).filter(
            SentimentAnalysis.analysis_id == result_id
        ).first()
        if sentiment:
            chart_data = {
                "sentiment_trend_data": json.loads(sentiment.sentiment_trend_data) if sentiment.sentiment_trend_data else None,
                "wordcloud_data": json.loads(sentiment.wordcloud_data) if sentiment.wordcloud_data else None,
                "article_count": sentiment.article_count
            }
            # 精简 articles_sentiment_data，移除文章内容
            if sentiment.articles_sentiment_data:
                try:
                    articles_data = json.loads(sentiment.articles_sentiment_data)
                    # 只保留必要字段，移除 content 字段
                    simplified_articles = []
                    for article in articles_data:
                        simplified = {
                            "article_id": article.get("article_id"),
                            "title": article.get("title"),
                            "sentiment": article.get("sentiment"),
                            "sentiment_score": article.get("sentiment_score"),
                            "sentiment_label": article.get("sentiment_label"),
                            "themes": article.get("themes")
                            # 移除 content 字段以减小数据大小
                        }
                        simplified_articles.append(simplified)
                    chart_data["articles_sentiment_data"] = simplified_articles
                except Exception as e:
                    logger.warning(f"处理 articles_sentiment_data 失败: {e}")
            return chart_data
    
    elif algorithm == "regression":
        regression = db.query(RegressionAnalysis).filter(
            RegressionAnalysis.analysis_id == result_id
        ).first()
        if regression:
            return {
                "coefficient_chart_data": json.loads(regression.coefficient_chart_data) if regression.coefficient_chart_data else None,
                "robustness_chart_data": json.loads(regression.robustness_chart_data) if regression.robustness_chart_data else None,
                "marginal_chart_data": json.loads(regression.marginal_chart_data) if regression.marginal_chart_data else None,
                "cooks_chart_data": json.loads(regression.cooks_chart_data) if regression.cooks_chart_data else None,
                "residual_chart_data": json.loads(regression.residual_chart_data) if regression.residual_chart_data else None,
                "interpretations": json.loads(regression.interpretations) if regression.interpretations else None,
                "y_var": regression.y_var,
                "x_vars": json.loads(regression.x_vars) if regression.x_vars else None,
                "model_type": regression.model_type,
                "r2": regression.r2,
                "n_obs": regression.n_obs
            }
    
    elif algorithm == "network":
        from models.models import NetworkAnalysis
        network = db.query(NetworkAnalysis).filter(
            NetworkAnalysis.id == result_id
        ).first()
        if network:
            return {
                "nodes": json.loads(network.nodes) if network.nodes else None,
                "links": json.loads(network.links) if network.links else None,
                "categories": json.loads(network.categories) if network.categories else None,
                "summary": json.loads(network.summary) if network.summary else None,
                "detected_domain": network.detected_domain
            }
    
    return None


def get_personal_visualizations(
    db: Session,
    user_id: int,
    knowledge_base_id: Optional[int] = None
) -> Dict[str, Any]:
    query = db.query(PersonalVisualization).filter(
        PersonalVisualization.user_id == user_id
    )
    
    if knowledge_base_id:
        query = query.filter(PersonalVisualization.knowledge_base_id == knowledge_base_id)
    
    visualizations = query.order_by(PersonalVisualization.created_at.desc()).all()
    
    results = []
    for viz in visualizations:
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == viz.knowledge_base_id
        ).first()
        
        chart_data = None
        if viz.chart_data:
            try:
                chart_data = json.loads(viz.chart_data)
            except:
                chart_data = None
        
        # 获取分析结果概览数据
        overview_data = None
        # 排除生成失败的默认内容，获取有效的概览
        overviews = db.query(AnalysisOverview).filter(
            AnalysisOverview.user_id == user_id,
            AnalysisOverview.knowledge_base_id == viz.knowledge_base_id,
            ~AnalysisOverview.overview.contains("未能生成")
        ).order_by(AnalysisOverview.analysis_date.desc()).all()
        
        if overviews:
            overview = overviews[0]
            overview_data = {
                "overview": overview.overview,
                "key_findings": overview.key_findings,
                "algorithm_insights": overview.algorithm_insights,
                "academic_value": overview.academic_value,
                "summary": overview.summary,
                "overview_content": overview.overview_content
            }
        
        results.append({
            "visualization_id": viz.visualization_id,
            "algorithm": viz.algorithm,
            "title": viz.title,
            "area": viz.area,
            "chart_data": chart_data,
            "knowledge_base_id": viz.knowledge_base_id,
            "knowledge_base_name": kb.name if kb else None,
            "created_at": viz.created_at.isoformat() if viz.created_at else None,
            "llm_analysis": overview_data
        })
    
    return {
        "success": True,
        "visualizations": results,
        "total": len(results)
    }


def delete_personal_visualization(
    db: Session,
    user_id: int,
    visualization_id: int
) -> Dict[str, Any]:
    visualization = db.query(PersonalVisualization).filter(
        PersonalVisualization.visualization_id == visualization_id
    ).first()
    
    if not visualization:
        return {
            "success": False,
            "message": "可视化不存在"
        }
    
    if visualization.user_id != user_id:
        return {
            "success": False,
            "message": "无权限删除该可视化"
        }
    
    db.delete(visualization)
    db.commit()
    
    return {
        "success": True,
        "message": "删除成功"
    }
