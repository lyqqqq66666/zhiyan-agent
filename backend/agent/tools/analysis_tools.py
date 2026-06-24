"""
分析工具 - 调用真实的 AnalysisTaskManager 进行数据分析
"""

import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


# 算法信息映射
ALGORITHM_INFO = {
    "kmeans": {
        "name": "K-Means 聚类",
        "desc": "适合发现主题分布",
        "params": ["k_value"],
    },
    "dbscan": {
        "name": "DBSCAN 聚类",
        "desc": "适合发现异常和噪声",
        "params": ["eps", "min_samples"],
    },
    "sentiment": {
        "name": "情感分析",
        "desc": "适合舆情研究",
        "params": [],
    },
    "network": {
        "name": "社会网络分析",
        "desc": "适合关键词关联分析",
        "params": [],
    },
    "regression": {
        "name": "回归分析",
        "desc": "适合因果关系研究",
        "params": ["y_var", "x_vars"],
    },
}


def get_algorithm_recommendations(kb_id: int = None) -> Dict[str, Any]:
    """
    根据知识库获取分析方法推荐
    
    Args:
        kb_id: 知识库ID
        
    Returns:
        推荐结果
    """
    recommendations = []
    
    # 基础推荐算法
    recommended_algos = ["kmeans", "sentiment", "network"]
    
    for algo in recommended_algos:
        info = ALGORITHM_INFO.get(algo, {})
        recommendations.append({
            "key": algo,
            "name": info.get("name", algo),
            "desc": info.get("desc", ""),
            "recommended": algo == "kmeans",  # 默认推荐K-Means
        })
    
    return {
        "recommendations": recommendations,
        "default": "kmeans",
        "default_mode": "single",
        "recommended_algorithms": ["kmeans", "sentiment"],
        "recommended_params": {"kmeans": {"k_value": 5}},
        "message": (
            "根据您的知识库内容，我推荐以下分析方法：\n\n"
            "1. **K-Means 聚类** - 发现主题分布（推荐）\n"
            "2. **情感分析** - 了解舆论倾向\n"
            "3. **社会网络分析** - 发现关键词关联\n\n"
            "建议从 K-Means 聚类开始，它能帮您快速了解这批材料的主要主题。"
        ),
    }


def plan_analysis_for_kb(kb_id: int = None, research_goal: str | None = None) -> Dict[str, Any]:
    """
    基于知识库规模和研究目标给出更细的分析规划建议。
    """
    article_count = 0
    try:
        if kb_id:
            from config.database import SessionLocal
            from models.models import KnowledgeItem

            db = SessionLocal()
            try:
                article_count = db.query(KnowledgeItem).filter(
                    KnowledgeItem.knowledge_base_id == kb_id
                ).count()
            finally:
                db.close()
    except Exception as e:
        logger.warning(f"读取知识库规模失败，回退默认推荐: {e}")

    if article_count >= 80:
        k_value = 8
    elif article_count >= 30:
        k_value = 6
    else:
        k_value = 4

    goal_text = research_goal or ""
    include_network = any(keyword in goal_text for keyword in ["关系", "网络", "关联", "主体"])
    include_regression = any(keyword in goal_text for keyword in ["因果", "影响", "变量", "回归"])

    recommendations = [
        {
            "key": "kmeans",
            "name": "K-Means 聚类",
            "desc": "适合先做主题摸底，快速看到材料的主题分布。",
            "reason": f"当前材料规模约 {article_count or '未知'} 篇，适合先用聚类看整体结构。",
            "params": {"k_value": k_value},
            "recommended": True,
        },
        {
            "key": "sentiment",
            "name": "情感分析",
            "desc": "适合识别立场、倾向和舆情变化。",
            "reason": "如果材料中存在明显立场差异，情感分析能补充聚类结果。",
            "params": {},
            "recommended": True,
        },
    ]

    recommended_algorithms = ["kmeans", "sentiment"]
    recommended_params = {"kmeans": {"k_value": k_value}}

    if include_network or article_count >= 20:
        recommendations.append({
            "key": "network",
            "name": "社会网络分析",
            "desc": "适合看关键词、主体或议题之间的关系。",
            "reason": "材料数量足够时，网络分析能展示关键词与主体之间的结构关联。",
            "params": {},
            "recommended": include_network,
        })
        recommended_algorithms.append("network")

    if include_regression:
        recommendations.append({
            "key": "regression",
            "name": "回归分析",
            "desc": "适合有明确变量和结构化指标的研究问题。",
            "reason": "你提到了因果或变量关系，但是否能做回归还取决于是否有结构化变量。",
            "params": {"y_var": "", "x_vars": []},
            "recommended": False,
        })

    return {
        "recommendations": recommendations,
        "default": "kmeans",
        "default_mode": "overview",
        "recommended_algorithms": recommended_algorithms,
        "recommended_params": recommended_params,
        "message": (
            f"结合当前材料规模{f'（约 {article_count} 篇）' if article_count else ''}和研究目标，"
            "我建议先用 K-Means 做主题摸底，再配合情感分析；如果需要看主体或关键词关系，可补社会网络分析。"
        ),
    }


async def create_analysis_task(
    kb_id: int,
    algorithms: List[str],
    algorithm_params: Optional[Dict] = None,
    user_id: int = 1
) -> Dict[str, Any]:
    """
    创建分析任务
    
    Args:
        kb_id: 知识库ID
        algorithms: 算法列表
        algorithm_params: 算法参数
        user_id: 用户ID
        
    Returns:
        任务创建结果
    """
    try:
        from config.database import SessionLocal
        from services.analysis_task_manager import task_manager
        
        db = SessionLocal()
        try:
            task_id = await task_manager.create_task(
                user_id=user_id,
                knowledge_base_id=kb_id,
                algorithms=algorithms,
                algorithm_params=algorithm_params,
                db=db
            )
            
            logger.info(f"创建分析任务成功: task_id={task_id}")
            return {
                "success": True,
                "task_id": task_id,
                "kb_id": kb_id,
                "algorithms": algorithms,
                "message": f"分析任务已创建，任务ID: {task_id}",
            }
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"创建分析任务失败: {e}")
        return {
            "success": False,
            "error": str(e),
        }


async def get_analysis_task_status(task_id: str) -> Dict[str, Any]:
    """
    获取分析任务状态
    
    Args:
        task_id: 任务ID
        
    Returns:
        任务状态
    """
    try:
        from config.database import SessionLocal
        from services.analysis_task_manager import task_manager
        
        db = SessionLocal()
        try:
            status = await task_manager.get_task_status(task_id, db)
            return status
        finally:
            db.close()

    except Exception as e:
        logger.error(f"获取任务状态失败: {e}")
        return {"error": str(e)}


async def generate_analysis_overview(task_id: str, user_id: int = 1) -> Dict[str, Any]:
    """
    基于已完成的分析任务生成 LLM 摘要

    Args:
        task_id: 分析任务 UUID
        user_id: 用户 ID

    Returns:
        摘要生成结果
    """
    try:
        from config.database import SessionLocal
        from models.models import AnalysisTask
        from services.analysis_overview_service import generate_analysis_overview
        import json

        db = SessionLocal()
        try:
            task = db.query(AnalysisTask).filter(AnalysisTask.task_id == task_id).first()
            if not task:
                return {"success": False, "error": "任务不存在"}
            if task.status != "completed":
                return {"success": False, "error": f"任务状态为 {task.status}，尚未完成"}

            algorithms = json.loads(task.algorithms) if task.algorithms else []
            algorithm_params = json.loads(task.algorithm_params) if task.algorithm_params else {}

            result = await generate_analysis_overview(
                knowledge_base_id=task.knowledge_base_id,
                algorithms=algorithms,
                algorithm_params=algorithm_params,
                db=db,
                user_id=user_id,
            )

            if result.get("success"):
                analysis_data = result.get("data", {})
                response_data = {
                    "task_id": task_id,
                    "knowledge_base_id": task.knowledge_base_id,
                    "algorithms": algorithms,
                    "algorithm_results": {},
                    "llm_analysis": analysis_data.get("llm_analysis", {}),
                }
                # 映射算法结果
                algo_key_map = {
                    "kmeans_analysis": "kmeans",
                    "dbscan_analysis": "dbscan",
                    "sentiment_analysis": "sentiment",
                    "regression_analysis": "regression",
                    "network_analysis": "network",
                }
                for src_key, algo_name in algo_key_map.items():
                    if src_key in analysis_data:
                        response_data["algorithm_results"][algo_name] = analysis_data[src_key]

                return {"success": True, "data": response_data}
            else:
                return result

        finally:
            db.close()

    except Exception as e:
        logger.error(f"生成分析概览失败: {e}", exc_info=True)
        return {"success": False, "error": str(e)}
