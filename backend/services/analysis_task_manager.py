"""
综合分析任务管理器
支持多算法串行执行、实时进度推送、并发控制

作者：后端优化
日期：2026-03-15
"""
import uuid
import json
import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional, Callable
from sqlalchemy.orm import Session

from models.models import AnalysisTask, AnalysisSubtask
from utils.async_executor import run_in_cpu_thread

logger = logging.getLogger(__name__)


class AnalysisTaskManager:
    """综合分析任务管理器"""

    # 算法执行优先级（数字越小优先级越高）
    ALGORITHM_PRIORITY = {
        "network": 1,  # 社会网络分析（最优先）
        "kmeans": 2,  # 聚类分析
        "dbscan": 2,  # 与kmeans同级
        "sentiment": 3,  # 情感分析
        "regression": 4,  # 最后，可能依赖情感分析
    }

    # 算法中文名称映射
    ALGORITHM_NAMES = {
        "kmeans": "K-means聚类分析",
        "dbscan": "DBSCAN聚类分析",
        "sentiment": "情感分析",
        "network": "社会网络分析",
        "regression": "回归分析",
    }

    def __init__(self):
        # 并发控制信号量（最多2个综合分析任务同时执行）
        self.semaphore = asyncio.Semaphore(2)
        # 存储WebSocket连接
        self.websocket_connections: Dict[str, List] = {}
        # 存储进度回调函数
        self.progress_callbacks: Dict[str, List[Callable]] = {}

    def _sort_algorithms(self, algorithms: List[str]) -> List[str]:
        """按优先级排序算法"""
        return sorted(algorithms, key=lambda x: self.ALGORITHM_PRIORITY.get(x, 99))

    def _get_algo_name(self, algorithm: str) -> str:
        """获取算法中文名称"""
        return self.ALGORITHM_NAMES.get(algorithm, algorithm)

    async def create_task(
        self,
        user_id: int,
        knowledge_base_id: int,
        algorithms: List[str],
        algorithm_params: Optional[Dict],
        db: Session
    ) -> str:
        """
        创建综合分析任务
        支持缓存：如果相同知识库、相同算法、相同参数且知识库内容未变，直接返回缓存结果

        Args:
            user_id: 用户ID
            knowledge_base_id: 知识库ID
            algorithms: 算法列表，如 ["kmeans", "sentiment", "regression"]
            algorithm_params: 各算法参数配置
            db: 数据库会话

        Returns:
            task_id: 任务ID
        """
        import json
        from models.models import KnowledgeBase, AnalysisTask

        # 1. 获取知识库当前版本
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == knowledge_base_id
        ).first()
        if not kb:
            raise ValueError("知识库不存在")
        
        kb_version = kb.version

        # 2. 检查是否有缓存的已完成任务
        sorted_algorithms = self._sort_algorithms(algorithms)
        algorithms_json = json.dumps(sorted_algorithms)
        params_json = json.dumps(algorithm_params) if algorithm_params else None

        cached_task = db.query(AnalysisTask).filter(
            AnalysisTask.user_id == user_id,
            AnalysisTask.knowledge_base_id == knowledge_base_id,
            AnalysisTask.algorithms == algorithms_json,
            AnalysisTask.algorithm_params == params_json,
            AnalysisTask.kb_version == kb_version,
            AnalysisTask.status == "completed"
        ).order_by(AnalysisTask.created_at.desc()).first()

        if cached_task:
            logger.info(f"命中缓存，复用已完成任务: task_id={cached_task.task_id}")
            return cached_task.task_id

        # 3. 没有缓存，创建新任务
        task_id = str(uuid.uuid4())

        # 创建主任务记录
        task = AnalysisTask(
            task_id=task_id,
            user_id=user_id,
            knowledge_base_id=knowledge_base_id,
            algorithms=algorithms_json,
            algorithm_params=params_json,
            kb_version=kb_version,
            status="pending",
            progress=0,
            current_step="等待执行",
        )
        db.add(task)

        # 创建子任务记录
        for algo in sorted_algorithms:
            subtask = AnalysisSubtask(
                subtask_id=str(uuid.uuid4()),
                task_id=task_id,
                algorithm=algo,
                status="pending",
                progress=0,
            )
            db.add(subtask)

        db.commit()
        logger.info(f"创建综合分析任务: task_id={task_id}, algorithms={sorted_algorithms}")

        # 启动异步任务（不等待，立即返回task_id）
        asyncio.create_task(self._run_task_with_semaphore(task_id, db))

        return task_id

    async def _run_task_with_semaphore(self, task_id: str, db: Session):
        """使用信号量控制并发执行任务"""
        async with self.semaphore:
            await self._run_task(task_id, db)

    async def _run_task(self, task_id: str, db: Session):
        """执行综合分析任务"""
        try:
            # 重新获取数据库会话（避免跨线程问题）
            from config.database import SessionLocal

            db = SessionLocal()

            task = db.query(AnalysisTask).filter(AnalysisTask.task_id == task_id).first()
            if not task:
                logger.error(f"任务不存在: {task_id}")
                return

            # 更新任务状态为运行中
            task.status = "running"
            task.started_at = datetime.now()
            db.commit()

            algorithms = json.loads(task.algorithms)
            params = json.loads(task.algorithm_params) if task.algorithm_params else {}

            results = {}
            total_steps = len(algorithms) + 1  # +1 for overview generation

            # 按顺序执行各算法
            for i, algo in enumerate(algorithms):
                step_num = i + 1
                task.current_step = f"正在执行{self._get_algo_name(algo)} ({step_num}/{len(algorithms)})..."
                task.progress = int((step_num - 1) / total_steps * 100)
                db.commit()

                # 推送进度更新
                await self._notify_progress(task_id, {
                    "type": "subtask_start",
                    "algorithm": algo,
                    "name": self._get_algo_name(algo),
                    "step": step_num,
                    "total_steps": len(algorithms),
                    "overall_progress": task.progress,
                    "current_step": task.current_step,
                })

                try:
                    result = await self._run_subtask(task_id, algo, params.get(algo, {}), db)
                    results[algo] = result

                    # 更新子任务完成状态
                    subtask = db.query(AnalysisSubtask).filter(
                        AnalysisSubtask.task_id == task_id,
                        AnalysisSubtask.algorithm == algo
                    ).first()
                    if subtask:
                        subtask.status = "completed"
                        subtask.progress = 100
                        subtask.completed_at = datetime.now()
                        db.commit()

                    # 推送完成通知
                    await self._notify_progress(task_id, {
                        "type": "subtask_complete",
                        "algorithm": algo,
                        "result_id": subtask.result_id if subtask else None,
                        "overall_progress": task.progress,
                    })

                except Exception as e:
                    logger.error(f"子任务执行失败: {task_id}, algorithm={algo}, error={e}")

                    # 更新子任务失败状态
                    subtask = db.query(AnalysisSubtask).filter(
                        AnalysisSubtask.task_id == task_id,
                        AnalysisSubtask.algorithm == algo
                    ).first()
                    if subtask:
                        subtask.status = "failed"
                        subtask.error_message = str(e)
                        subtask.completed_at = datetime.now()
                        db.commit()

                    # 推送失败通知
                    await self._notify_progress(task_id, {
                        "type": "subtask_failed",
                        "algorithm": algo,
                        "error": str(e),
                    })

                    # 继续执行其他算法，不中断整个任务
                    results[algo] = {"error": str(e)}

            # 检查是否有有效的分析结果
            valid_results = {k: v for k, v in results.items() if not isinstance(v, dict) or "error" not in v}

            # 不再自动生成分析概览，由单独的接口处理
            results["analysis_overview"] = {"message": "分析概览请通过单独的接口生成"}

            # 更新最终状态
            task.status = "completed"
            task.progress = 100
            task.completed_at = datetime.now()
            task.result = json.dumps(results, ensure_ascii=False, default=str)
            task.current_step = "分析完成"
            db.commit()

            # 推送完成通知
            await self._notify_progress(task_id, {
                "type": "complete",
                "overall_progress": 100,
                "current_step": "分析完成",
                "result": results,
            })

            logger.info(f"综合分析任务完成: {task_id}")

        except Exception as e:
            logger.error(f"任务执行失败: {task_id}, error={e}")

            try:
                task = db.query(AnalysisTask).filter(AnalysisTask.task_id == task_id).first()
                if task:
                    task.status = "failed"
                    task.error_message = str(e)
                    task.completed_at = datetime.now()
                    db.commit()

                await self._notify_progress(task_id, {
                    "type": "failed",
                    "error": str(e),
                })
            except Exception as notify_error:
                logger.error(f"推送失败通知失败: {notify_error}")

        finally:
            db.close()

    async def _run_subtask(
        self,
        task_id: str,
        algorithm: str,
        params: Dict,
        db: Session
    ) -> Dict:
        """执行单个子任务"""
        # 获取任务信息
        task = db.query(AnalysisTask).filter(AnalysisTask.task_id == task_id).first()
        if not task:
            raise ValueError(f"任务不存在: {task_id}")

        # 更新子任务状态为运行中
        subtask = db.query(AnalysisSubtask).filter(
            AnalysisSubtask.task_id == task_id,
            AnalysisSubtask.algorithm == algorithm
        ).first()
        if subtask:
            subtask.status = "running"
            subtask.started_at = datetime.now()
            db.commit()

        user_id = task.user_id
        knowledge_base_id = task.knowledge_base_id
        kb_version = task.kb_version

        # 根据算法类型执行不同的分析
        if algorithm == "kmeans":
            from services.cluster_analysis_service import perform_cluster_analysis

            analysis_obj = await perform_cluster_analysis(
                user_id=user_id,
                knowledge_base_id=knowledge_base_id,
                algorithm="kmeans",
                k_value=params.get("k_value"),
                kb_version=kb_version,
                db=db
            )
            # 返回的是 SQLAlchemy 模型对象，需要转换为字典
            result = {
                "analysis_id": analysis_obj.analysis_id,
                "algorithm": analysis_obj.algorithm,
                "k_value": analysis_obj.k_value,
                "article_count": analysis_obj.article_count,
                "status": analysis_obj.status,
            }
            if subtask:
                subtask.result_id = analysis_obj.analysis_id

        elif algorithm == "dbscan":
            from services.cluster_analysis_service import perform_cluster_analysis

            analysis_obj = await perform_cluster_analysis(
                user_id=user_id,
                knowledge_base_id=knowledge_base_id,
                algorithm="dbscan",
                eps=params.get("eps"),
                min_samples=params.get("min_samples"),
                kb_version=kb_version,
                db=db
            )
            # 返回的是 SQLAlchemy 模型对象，需要转换为字典
            result = {
                "analysis_id": analysis_obj.analysis_id,
                "algorithm": analysis_obj.algorithm,
                "eps": analysis_obj.eps,
                "min_samples": analysis_obj.min_samples,
                "total_clusters": analysis_obj.total_clusters,
                "noise_count": analysis_obj.noise_count,
                "article_count": analysis_obj.article_count,
                "status": analysis_obj.status,
            }
            if subtask:
                subtask.result_id = analysis_obj.analysis_id

        elif algorithm == "sentiment":
            from services.sentiment_analysis_service import perform_sentiment_analysis_with_progress

            # 保存引用以便回调函数使用
            current_task = task
            current_subtask = subtask
            manager = self

            # 创建进度回调函数（与单独情感分析WebSocket格式一致）
            def sentiment_progress_callback(progress: int, message: str, partial_data: dict = None):
                """情感分析进度回调，推送细粒度进度"""
                # 更新子任务进度
                if current_subtask:
                    current_subtask.progress = progress
                    try:
                        db.commit()
                    except:
                        pass

                # 推送进度到 WebSocket
                try:
                    # 直接使用当前的事件循环
                    import asyncio
                    loop = asyncio.get_event_loop()
                    if loop.is_running():
                        progress_msg = {
                            "type": "subtask_progress",
                            "algorithm": algorithm,
                            "subtask_progress": progress,
                            "message": message,
                            "overall_progress": current_task.progress,
                        }
                        if partial_data:
                            progress_msg["partial_data"] = partial_data
                        
                        # 确保在事件循环中执行
                        def send_message():
                            asyncio.create_task(manager._notify_progress(task_id, progress_msg))
                        
                        loop.call_soon_threadsafe(send_message)
                except Exception as e:
                    logger.warning(f"推送进度失败: {e}")

            analysis_result = await perform_sentiment_analysis_with_progress(
                user_id=user_id,
                knowledge_base_id=knowledge_base_id,
                kb_version=kb_version,
                db=db,
                progress_callback=sentiment_progress_callback
            )
            result = {
                "analysis_id": analysis_result.analysis_id,
                "article_count": analysis_result.article_count,
                "status": analysis_result.status,
            }
            if subtask:
                subtask.result_id = analysis_result.analysis_id

        elif algorithm == "network":
            from services.semantic_engine import SemanticNetworkEngine
            from models.models import KnowledgeItem as KnowledgeItemModel

            # 获取知识库文章列表
            articles = db.query(KnowledgeItemModel).filter(
                KnowledgeItemModel.knowledge_base_id == knowledge_base_id
            ).all()

            # 转换为字典格式
            article_list = []
            for article in articles:
                article_dict = {
                    "id": str(article.item_id),  # 确保id是字符串类型
                    "title": article.title,
                    "content": article.clean_content or article.content,
                    "source": article.source_publisher or article.source_title or "未知来源",
                    "publish_date": str(article.source_date) if article.source_date else None,
                }
                article_list.append(article_dict)

            # 更新任务进度
            if subtask:
                subtask.progress = 20
                db.commit()
                await self._notify_progress(task_id, {
                    "type": "subtask_progress",
                    "algorithm": "network",
                    "subtask_progress": 20,
                    "message": "正在提取关键词...",
                    "overall_progress": task.progress,
                })

            # 执行社会网络分析
            semantic_engine = SemanticNetworkEngine(articles=article_list)
            keywords = semantic_engine.extract_keywords()

            if subtask:
                subtask.progress = 40
                db.commit()
                await self._notify_progress(task_id, {
                    "type": "subtask_progress",
                    "algorithm": "network",
                    "subtask_progress": 40,
                    "message": "正在构建语义网络...",
                    "overall_progress": task.progress,
                })

            semantic_engine.build_network()

            if subtask:
                subtask.progress = 60
                db.commit()
                await self._notify_progress(task_id, {
                    "type": "subtask_progress",
                    "algorithm": "network",
                    "subtask_progress": 60,
                    "message": "正在计算网络指标...",
                    "overall_progress": task.progress,
                })

            semantic_engine.calculate_metrics()
            payload = semantic_engine.build_graph_payload(mode="balanced", use_core_graph=True)

            if subtask:
                subtask.progress = 80
                db.commit()
                await self._notify_progress(task_id, {
                    "type": "subtask_progress",
                    "algorithm": "network",
                    "subtask_progress": 80,
                    "message": "正在保存分析结果...",
                    "overall_progress": task.progress,
                })

            # 保存到数据库
            from sqlalchemy import text

            result_proxy = db.execute(text("""
                INSERT INTO network_analysis (knowledge_base_id, user_id, kb_version, task_name, detected_domain, nodes, links, categories, summary, created_at)
                VALUES (:knowledge_base_id, :user_id, :kb_version, :task_name, :detected_domain, :nodes, :links, :categories, :summary, :created_at)
            """), {
                "knowledge_base_id": knowledge_base_id,
                "user_id": user_id,
                "kb_version": kb_version,
                "task_name": "社会网络分析",
                "detected_domain": payload.get("detected_domain", "unknown"),
                "nodes": json.dumps(payload.get("nodes", [])),
                "links": json.dumps(payload.get("links", [])),
                "categories": json.dumps(payload.get("categories", [])),
                "summary": json.dumps(payload.get("summary", {})),
                "created_at": datetime.now()
            })

            db.commit()
            analysis_id = result_proxy.lastrowid

            result = {
                "analysis_id": analysis_id,
                "algorithm": "network",
                "node_count": len(payload.get("nodes", [])),
                "edge_count": len(payload.get("links", [])),
                "status": "completed",
            }
            if subtask:
                subtask.result_id = str(analysis_id)

        elif algorithm == "regression":
            from services.regression_analysis_service import perform_regression_analysis

            analysis_obj = await perform_regression_analysis(
                user_id=user_id,
                knowledge_base_id=knowledge_base_id,
                y_var=params.get("y_var"),
                x_vars=params.get("x_vars", []),
                algorithm=params.get("algorithm", "auto"),
                db=db
            )
            # 返回的是 SQLAlchemy 模型对象，需要转换为字典
            result = {
                "analysis_id": analysis_obj.analysis_id,
                "model_type": analysis_obj.model_type,
                "r2": analysis_obj.r2,
                "n_obs": analysis_obj.n_obs,
                "y_var": analysis_obj.y_var,
                "x_vars": analysis_obj.x_vars,
                "status": analysis_obj.status,
            }
            if subtask:
                subtask.result_id = analysis_obj.analysis_id

        else:
            raise ValueError(f"不支持的算法类型: {algorithm}")

        db.commit()
        return result

    async def _generate_overview(self, task: AnalysisTask, results: Dict, db: Session) -> Dict:
        """生成分析概览"""
        from services.analysis_overview_service import AnalysisOverviewService

        algorithms = json.loads(task.algorithms)

        service = AnalysisOverviewService()
        overview_result = await service.generate_overview(
            knowledge_base_id=task.knowledge_base_id,
            algorithms=set(algorithms),
            algorithm_params=json.loads(task.algorithm_params) if task.algorithm_params else {},
            db=db
        )

        return overview_result

    async def get_task_status(self, task_id: str, db: Session) -> Dict:
        """获取任务状态"""
        task = db.query(AnalysisTask).filter(AnalysisTask.task_id == task_id).first()
        if not task:
            return {"error": "Task not found"}

        subtasks = db.query(AnalysisSubtask).filter(AnalysisSubtask.task_id == task_id).all()

        # 统计完成/失败的算法
        completed_algorithms = [st.algorithm for st in subtasks if st.status == "completed"]
        failed_algorithms = [st.algorithm for st in subtasks if st.status == "failed"]

        return {
            "task_id": task.task_id,
            "status": task.status,
            "progress": task.progress,
            "current_step": task.current_step,
            "knowledge_base_id": task.knowledge_base_id,
            "created_at": task.created_at.isoformat() if task.created_at else None,
            "started_at": task.started_at.isoformat() if task.started_at else None,
            "completed_at": task.completed_at.isoformat() if task.completed_at else None,
            "error_message": task.error_message,
            "algorithms": json.loads(task.algorithms) if task.algorithms else [],
            "completed_algorithms": completed_algorithms,
            "failed_algorithms": failed_algorithms,
            "subtasks": [
                {
                    "subtask_id": st.subtask_id,
                    "algorithm": st.algorithm,
                    "name": self._get_algo_name(st.algorithm),
                    "status": st.status,
                    "progress": st.progress,
                    "result_id": st.result_id,
                    "error_message": st.error_message,
                    "started_at": st.started_at.isoformat() if st.started_at else None,
                    "completed_at": st.completed_at.isoformat() if st.completed_at else None,
                }
                for st in subtasks
            ],
            "result": json.loads(task.result) if task.result else None,
        }

    def register_websocket(self, task_id: str, websocket):
        """注册WebSocket连接"""
        if task_id not in self.websocket_connections:
            self.websocket_connections[task_id] = []
        self.websocket_connections[task_id].append(websocket)
        logger.info(f"注册WebSocket连接: task_id={task_id}, connections={len(self.websocket_connections[task_id])}")

    def unregister_websocket(self, task_id: str, websocket):
        """注销WebSocket连接"""
        if task_id in self.websocket_connections:
            if websocket in self.websocket_connections[task_id]:
                self.websocket_connections[task_id].remove(websocket)
                logger.info(f"注销WebSocket连接: task_id={task_id}, connections={len(self.websocket_connections[task_id])}")

    async def _notify_progress(self, task_id: str, data: Dict):
        """推送进度更新到所有WebSocket连接"""
        if task_id not in self.websocket_connections:
            return

        message = {
            "task_id": task_id,
            "timestamp": datetime.now().isoformat(),
            **data
        }

        # 发送给所有连接的客户端
        disconnected = []
        for websocket in self.websocket_connections[task_id]:
            try:
                await websocket.send_json(message)
            except Exception as e:
                logger.warning(f"WebSocket发送失败: {e}")
                disconnected.append(websocket)

        # 清理断开的连接
        for websocket in disconnected:
            self.unregister_websocket(task_id, websocket)


# 全局任务管理器实例
task_manager = AnalysisTaskManager()
