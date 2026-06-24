"""
聚类分析接口实现（支持K-means和DBSCAN）

修复记录：
- 2026-03-14: 使用线程池执行CPU密集型操作，解决阻塞问题
"""
import os
import json
import base64
import logging
from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException

# 导入异步执行器
from utils.async_executor import run_in_cpu_thread

logger = logging.getLogger(__name__)


async def perform_cluster_analysis(
    user_id: int,
    knowledge_base_id: int,
    algorithm: str = "kmeans",
    k_value: Optional[int] = None,
    eps: Optional[float] = None,
    min_samples: Optional[int] = None,
    kb_version: int = 1,
    db: Session = None
):
    """
    执行聚类分析（支持K-means和DBSCAN）

    Args:
        user_id: 用户ID
        knowledge_base_id: 知识库ID
        algorithm: 聚类算法（kmeans或dbscan）
        k_value: K值（kmeans使用，可选，不指定则自动计算）
        eps: DBSCAN的eps参数（dbscan使用）
        min_samples: DBSCAN的min_samples参数（dbscan使用）
        kb_version: 知识库版本号
        db: 数据库会话

    Returns:
        分析结果数据
    """
    from models.models import KnowledgeBase, KnowledgeItem, ClusterAnalysis
    import numpy as np

    # 1. 验证知识库是否存在且属于该用户
    kb = db.query(KnowledgeBase).filter(
        KnowledgeBase.knowledge_base_id == knowledge_base_id,
        KnowledgeBase.user_id == user_id
    ).first()

    if not kb:
        raise HTTPException(status_code=404, detail="知识库不存在或无权访问")

    # 2. 获取知识库中的文章
    articles = db.query(KnowledgeItem).filter(
        KnowledgeItem.knowledge_base_id == knowledge_base_id
    ).all()

    if len(articles) < 2:
        raise HTTPException(status_code=400, detail=f"知识库文章数量不足（至少需要2篇，当前{len(articles)}篇）")

    # 3. 根据算法类型执行不同的聚类分析
    if algorithm == "kmeans":
        return await perform_kmeans_analysis(user_id, knowledge_base_id, k_value, articles, kb_version, db)
    elif algorithm == "dbscan":
        return await perform_dbscan_analysis(user_id, knowledge_base_id, eps, min_samples, articles, kb_version, db)
    else:
        raise HTTPException(status_code=400, detail=f"不支持的算法类型: {algorithm}")


async def perform_kmeans_analysis(
    user_id: int,
    knowledge_base_id: int,
    k_value: Optional[int],
    articles: list,
    kb_version: int,
    db: Session
):
    """执行K-means聚类分析（支持中英文混合，使用 PCA 降维）"""
    from models.models import ClusterAnalysis
    from modules.kmeans.analyzer import ClusteringAnalyzer
    from sklearn.cluster import KMeans
    import numpy as np

    # 计算或验证K值
    if k_value is None:
        from main import calculate_optimal_k
        k_value = calculate_optimal_k(len(articles))
        logger.info(f"自动计算K值: {k_value}")
    else:
        if k_value > len(articles):
            raise HTTPException(status_code=400, detail=f"K值({k_value})不能大于文章数量({len(articles)})")

    # 创建分析记录
    analysis = ClusterAnalysis(
        user_id=user_id,
        knowledge_base_id=knowledge_base_id,
        kb_version=kb_version,
        algorithm="kmeans",
        k_value=k_value,
        article_count=len(articles),
        status="processing"
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    try:
        logger.info(f"开始K-means聚类分析: analysis_id={analysis.analysis_id}, k={k_value}, articles={len(articles)}")

        # 准备数据
        texts = [a.clean_content or a.content for a in articles]
        titles = [a.title for a in articles]
        ids = [a.item_id for a in articles]
        topics = [a.topic if hasattr(a, 'topic') and a.topic else "未分类" for a in articles]

        # 定义在线程池中执行的CPU密集型函数
        def do_kmeans_analysis():
            """在线程池中执行的同步聚类分析"""
            # 使用多语言模型的分析器
            analyzer = ClusteringAnalyzer(use_multilingual=True)

            # 生成embeddings（支持中英文混合）
            embeddings = analyzer.get_embeddings(texts)

            # K-means聚类
            kmeans = KMeans(n_clusters=k_value, random_state=42, n_init=3, max_iter=100)
            labels = kmeans.fit_predict(embeddings)

            # 使用 PCA 降维到 2D（用于 ECharts 散点图可视化）
            logger.info("使用 PCA 进行降维...")
            from sklearn.decomposition import PCA
            pca = PCA(n_components=2, random_state=42)
            coords_2d = pca.fit_transform(embeddings)
            logger.info("PCA 降维完成")

            return analyzer, embeddings, labels, coords_2d, kmeans

        # 在线程池中执行CPU密集型分析，不阻塞主事件循环
        analyzer, embeddings, labels, coords_2d, kmeans = await run_in_cpu_thread(do_kmeans_analysis)

        # 组织数据 - 符合 ECharts 散点图格式
        scatter_data = []
        cluster_indices = {i: [] for i in range(k_value)}

        for idx, label in enumerate(labels):
            cluster_indices[label].append(idx)
            scatter_data.append({
                "article_id": ids[idx],
                "title": titles[idx],
                "topic": topics[idx],
                "cluster_id": int(label),
                "x": float(coords_2d[idx][0]),
                "y": float(coords_2d[idx][1])
            })

        # 生成聚类详情
        clusters = []
        cluster_topic_names = {}  # 存储每个聚类的主题名称
        for label, indices in cluster_indices.items():
            if not indices:
                continue
            cluster_texts = [texts[i] for i in indices]
            keywords = analyzer.extract_keywords(cluster_texts, top_k=10)
            topic_name = analyzer.generate_topic_name(keywords)
            cluster_topic_names[label] = topic_name  # 保存主题名称

            centroid = kmeans.cluster_centers_[label]
            distances = [(np.linalg.norm(embeddings[i] - centroid), i) for i in indices]
            distances.sort()
            representatives = [{"title": titles[idx], "id": ids[idx]} for _, idx in distances[:3]]

            clusters.append({
                "cluster_id": int(label),
                "name": topic_name,
                "article_count": len(indices),
                "keywords": keywords,
                "representatives": representatives
            })

        # 更新散点图数据中的 topic 字段为生成的主题名称
        for point in scatter_data:
            cluster_id = point["cluster_id"]
            point["topic"] = cluster_topic_names.get(cluster_id, "未分类")

        # 生成前端 ECharts 所需的其他数据
        # 1. 词云图数据
        wordcloud_data = analyzer.generate_wordcloud_data(texts, top_k=50)

        # 2. 柱状图数据
        bar_chart_data = analyzer.generate_bar_chart_data(scatter_data, clusters)

        # 更新分析记录，保存 JSON 数据
        analysis.wordcloud_data = json.dumps(wordcloud_data, ensure_ascii=False)
        analysis.bar_chart_data = json.dumps(bar_chart_data, ensure_ascii=False)
        analysis.scatter_plot_data = json.dumps(scatter_data, ensure_ascii=False)  # 散点图数据（ECharts 格式）
        analysis.clusters_data = json.dumps(clusters, ensure_ascii=False)
        analysis.status = "completed"
        analysis.completed_at = datetime.now()

        db.commit()
        db.refresh(analysis)

        logger.info(f"K-means聚类分析完成: analysis_id={analysis.analysis_id}")
        return analysis

    except Exception as e:
        logger.error(f"K-means聚类分析失败: {e}")
        analysis.status = "failed"
        analysis.error_message = str(e)
        analysis.completed_at = datetime.now()
        db.commit()
        raise HTTPException(status_code=500, detail=f"K-means聚类分析失败: {str(e)}")


async def perform_dbscan_analysis(
    user_id: int,
    knowledge_base_id: int,
    eps: Optional[float],
    min_samples: Optional[int],
    articles: list,
    kb_version: int,
    db: Session
):
    """执行DBSCAN聚类分析"""
    from models.models import ClusterAnalysis
    from modules.dbscan.clustering_analyzer import DBSCANClusteringAnalyzer
    from utils.text_preprocessor import TextPreprocessor
    from utils.stopwords_loader import stopwords_loader
    import sys
    import os

    # 添加父目录到路径
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    # 参数验证和自动调整
    original_eps = eps
    original_min_samples = min_samples

    # 验证和调整eps参数（用户可设置范围：0.3-1.0）
    if eps is not None:
        if eps < 0.3:
            logger.warning(f"eps={eps} 过小，自动调整为0.3")
            eps = 0.3
        elif eps > 1.0:
            logger.warning(f"eps={eps} 过大，自动调整为1.0")
            eps = 1.0

    # 验证和调整min_samples参数（用户可设置范围：2-10）
    if min_samples is not None:
        if min_samples < 2:
            logger.warning(f"min_samples={min_samples} 过小，自动调整为2")
            min_samples = 2
        elif min_samples > 10:
            logger.warning(f"min_samples={min_samples} 过大，自动调整为10")
            min_samples = 10

    # 设置默认参数（针对余弦距离优化）
    # 对于小数据集，使用更宽松的参数
    if eps is None:
        # 根据数据集大小动态调整eps
        if len(articles) < 30:
            eps = 0.8  # 小数据集使用更大的eps
        else:
            eps = 0.7  # 大数据集使用适中的eps

    if min_samples is None:
        # 根据数据集大小动态调整min_samples
        if len(articles) < 20:
            min_samples = 2  # 小数据集使用更小的min_samples
        else:
            min_samples = 3

    # 记录参数调整信息
    if original_eps is not None and original_eps != eps:
        logger.info(f"eps参数已从 {original_eps} 自动调整为 {eps}")
    if original_min_samples is not None and original_min_samples != min_samples:
        logger.info(f"min_samples参数已从 {original_min_samples} 自动调整为 {min_samples}")

    # 创建分析记录
    analysis = ClusterAnalysis(
        user_id=user_id,
        knowledge_base_id=knowledge_base_id,
        kb_version=kb_version,
        algorithm="dbscan",
        eps=str(eps),
        min_samples=min_samples,
        article_count=len(articles),
        status="processing"
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    try:
        logger.info(f"开始DBSCAN聚类分析: analysis_id={analysis.analysis_id}, eps={eps}, min_samples={min_samples}, articles={len(articles)}")

        # 加载停用词
        stopwords_loader.load_stopwords()

        # 准备数据
        article_data = []
        for a in articles:
            article_data.append({
                'title': a.title,
                'content': a.clean_content or a.content,
                'url': a.source_url or '',
                'publish_time': a.source_date or ''
            })

        # 定义在线程池中执行的CPU密集型函数
        def do_dbscan_analysis():
            """在线程池中执行的同步聚类分析"""
            # 文本预处理
            preprocessor = TextPreprocessor()
            processed_texts, valid_articles = preprocessor.preprocess_articles(article_data)

            if len(processed_texts) < 2:
                raise ValueError("预处理后的有效文章数量不足")

            # 初始化DBSCAN分析器
            analyzer = DBSCANClusteringAnalyzer(eps=eps, min_samples=min_samples)

            # 向量化
            tfidf_matrix, feature_names = analyzer.vectorize_texts(processed_texts)

            # 执行聚类
            labels = analyzer.perform_clustering(tfidf_matrix, eps=eps, min_samples=min_samples)

            # 分析结果
            results = analyzer.analyze_clusters(labels, tfidf_matrix, feature_names, valid_articles)

            # 生成前端数据（三个视图）
            frontend_data = analyzer.get_frontend_data_with_articles(
                tfidf_matrix,
                labels,
                results,
                valid_articles,
                method='pca'  # 使用 PCA 代替 t-SNE，更好地保留全局距离关系
            )

            return frontend_data, valid_articles

        # 在线程池中执行CPU密集型分析，不阻塞主事件循环
        frontend_data, valid_articles = await run_in_cpu_thread(do_dbscan_analysis)

        # 提取聚类详情
        clusters = []
        for cluster_info in frontend_data['content_view']:
            clusters.append({
                "cluster_id": cluster_info['cluster_id'],
                "name": f"主题 {cluster_info['cluster_id']}",
                "article_count": cluster_info['article_count'],
                "keywords": [{"name": kw, "value": 1.0} for kw in cluster_info['keywords']],
                "representatives": [{"title": cluster_info['representative_title'], "id": 0}]
            })

        # 更新分析记录，保存三个视图的JSON数据
        # 提取meta信息到单独的字段
        analysis.total_clusters = frontend_data['meta']['total_clusters']
        analysis.noise_count = frontend_data['meta']['noise_count']
        analysis.macro_view_data = json.dumps(frontend_data['macro_view'], ensure_ascii=False)  # 直接保存points数组
        analysis.content_view_data = json.dumps(frontend_data['content_view'], ensure_ascii=False)
        analysis.outlier_view_data = json.dumps(frontend_data['outlier_view'], ensure_ascii=False)
        analysis.clusters_data = json.dumps(clusters, ensure_ascii=False)
        analysis.status = "completed"
        analysis.completed_at = datetime.now()

        db.commit()
        db.refresh(analysis)

        logger.info(f"DBSCAN聚类分析完成: analysis_id={analysis.analysis_id}, 聚类数={analysis.total_clusters}, 噪声点={analysis.noise_count}")
        return analysis

    except Exception as e:
        import traceback
        logger.error(f"DBSCAN聚类分析失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        analysis.status = "failed"
        analysis.error_message = str(e)
        analysis.completed_at = datetime.now()
        db.commit()
        raise HTTPException(status_code=500, detail=f"DBSCAN聚类分析失败: {str(e)}")
