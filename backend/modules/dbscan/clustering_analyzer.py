# clustering_analyzer.py - DBSCAN聚类分析器
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import DBSCAN
from sklearn.metrics import silhouette_score
import pandas as pd
import numpy as np
import sys
import os

# 添加backend根目录到路径，以便导入共享模块
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from config.config import TFIDF_MAX_FEATURES


class DBSCANClusteringAnalyzer:
    def __init__(self, eps=0.8, min_samples=2):
        """
        初始化DBSCAN聚类分析器

        参数:
            eps: 邻域半径（余弦距离），控制聚类的紧密程度。默认0.8适合大多数文本聚类场景
            min_samples: 形成核心点所需的最小样本数
        """
        self.vectorizer = TfidfVectorizer(
            max_features=TFIDF_MAX_FEATURES,
            max_df=0.8,
            min_df=2,
            stop_words=None  # 我们已经预处理过去停用词
        )
        self.dbscan = None
        self.eps = eps
        self.min_samples = min_samples

    def vectorize_texts(self, processed_texts):
        """将文本转换为TF-IDF向量"""
        print("正在转换文本为TF-IDF向量...")

        tfidf_matrix = self.vectorizer.fit_transform(processed_texts)
        feature_names = self.vectorizer.get_feature_names_out()

        print(f"TF-IDF矩阵形状: {tfidf_matrix.shape}")
        print(f"特征词数量: {len(feature_names)}")

        return tfidf_matrix, feature_names

    def find_optimal_parameters(self, tfidf_matrix, eps_range=None, min_samples_range=None):
        """
        寻找最佳DBSCAN参数

        参数:
            tfidf_matrix: TF-IDF矩阵
            eps_range: eps参数范围，如果为None则使用默认值
            min_samples_range: min_samples参数范围，如果为None则使用默认值
        """
        print("寻找最佳DBSCAN参数...")

        if eps_range is None:
            # 针对余弦距离优化的eps范围：0.5-1.0
            eps_range = [round(x, 2) for x in np.arange(0.5, 1.01, 0.1)]
        if min_samples_range is None:
            min_samples_range = [2, 3, 4, 5]
        
        best_candidate = None
        
        for eps in eps_range:
            for min_samples in min_samples_range:
                try:
                    dbscan = DBSCAN(eps=eps, min_samples=min_samples, metric='cosine')
                    labels = dbscan.fit_predict(tfidf_matrix)
                    
                    # 计算有效聚类数量（排除噪声点）
                    n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
                    n_noise = list(labels).count(-1)

                    # 对于小数据集允许运行结果为 1 个簇，但噪音点不能超过50%
                    if n_clusters == 0 or n_noise > len(labels) * 0.5:
                        continue
                    
                    # 计算轮廓系数（只对非噪声点）
                    score = None
                    if n_clusters > 1:
                        mask = labels != -1
                        if np.sum(mask) > 1:
                            score = silhouette_score(tfidf_matrix[mask], labels[mask])

                    score_msg = f"{score:.4f}" if score is not None else "N/A"
                    print(f"eps={eps:.2f}, min_samples={min_samples}, 聚类数={n_clusters}, "
                          f"噪声点={n_noise}, 轮廓系数={score_msg}")

                    candidate_key = (
                        0 if score is None else 1,  # 首选有评分的组合
                        score if score is not None else 0,
                        -n_noise,
                        -n_clusters
                    )

                    if best_candidate is None or candidate_key > best_candidate[0]:
                        best_candidate = (candidate_key, eps, min_samples, labels, score, n_clusters, n_noise)
                except Exception as e:
                    print(f"参数 eps={eps}, min_samples={min_samples} 失败: {e}")
                    continue
        
        if best_candidate is not None:
            _, best_eps, best_min_samples, best_labels, best_score, best_clusters, best_noise = best_candidate
            score_text = f"{best_score:.4f}" if best_score is not None else "N/A"
            print(f"\n最佳参数: eps={best_eps:.2f}, min_samples={best_min_samples}")
            print(f"对应聚类数: {best_clusters}, 噪声点: {best_noise}, 轮廓系数: {score_text}")
            self.eps = best_eps
            self.min_samples = best_min_samples
            return best_labels
        else:
            print("未找到合适的参数，使用默认参数")
            return None

    def perform_clustering(self, tfidf_matrix, eps=None, min_samples=None, auto_tune=False):
        """
        执行DBSCAN聚类
        
        参数:
            tfidf_matrix: TF-IDF矩阵
            eps: 邻域半径，如果为None则使用初始化时的值
            min_samples: 最小样本数，如果为None则使用初始化时的值
            auto_tune: 是否自动调参
        """
        if auto_tune:
            labels = self.find_optimal_parameters(tfidf_matrix)
            if labels is not None:
                self.dbscan = DBSCAN(eps=self.eps, min_samples=self.min_samples, metric='cosine')
                self.dbscan.fit(tfidf_matrix)
                print("DBSCAN聚类完成（自动调参）!")
                return labels
        
        if eps is not None:
            self.eps = eps
        if min_samples is not None:
            self.min_samples = min_samples
        
        print(f"开始DBSCAN聚类，eps={self.eps:.2f}, min_samples={self.min_samples}")

        cluster_labels = self._run_dbscan(tfidf_matrix)
        
        # 如果全部为噪声点或噪音点过多，逐步放宽参数再试
        attempt = 0
        while cluster_labels is not None:
            n_clusters = len(set(cluster_labels)) - (1 if -1 in cluster_labels else 0)
            n_noise = list(cluster_labels).count(-1)
            noise_ratio = n_noise / len(cluster_labels)

            # 如果聚类效果可接受（有聚类且噪音点不超过40%），则停止调整
            if n_clusters > 0 and noise_ratio <= 0.4:
                break

            # 如果eps已经很大或尝试次数过多，停止调整
            if self.eps >= 0.95 or attempt >= 5:
                if noise_ratio > 0.4:
                    print(f"⚠️  当前噪音点比例 {noise_ratio*100:.1f}%，可能需要调整参数或数据质量")
                break

            # 逐步增大eps（每次增加0.05）
            self.eps = round(min(self.eps + 0.05, 0.95), 2)
            print(f"噪音点过多({noise_ratio*100:.1f}%)，尝试放宽eps到 {self.eps}")
            cluster_labels = self._run_dbscan(tfidf_matrix)
            attempt += 1

        return cluster_labels

    def _run_dbscan(self, tfidf_matrix):
        """执行一次DBSCAN并打印统计信息"""
        self.dbscan = DBSCAN(
            eps=self.eps,
            min_samples=self.min_samples,
            metric='cosine'
        )
        cluster_labels = self.dbscan.fit_predict(tfidf_matrix)
        n_clusters = len(set(cluster_labels)) - (1 if -1 in cluster_labels else 0)
        n_noise = list(cluster_labels).count(-1)
        print("DBSCAN聚类完成!")
        print(f"  聚类数量: {n_clusters}")
        print(f"  噪声点数量: {n_noise} ({n_noise/len(cluster_labels)*100:.1f}%)")
        return cluster_labels

    def analyze_clusters(self, cluster_labels, tfidf_matrix, feature_names, original_articles):
        """分析聚类结果"""
        print("分析聚类结果...")

        results = {}
        
        # 获取所有聚类ID（排除噪声点-1）
        unique_labels = sorted(set(cluster_labels))
        if -1 in unique_labels:
            unique_labels.remove(-1)
            # 单独处理噪声点
            noise_indices = np.where(cluster_labels == -1)[0]
            if len(noise_indices) > 0:
                results[-1] = {
                    'cluster_id': -1,
                    'article_count': len(noise_indices),
                    'keywords': ['噪声点'],
                    'articles': [original_articles[i] for i in noise_indices],
                    'sample_titles': [original_articles[i]['title'] for i in noise_indices[:3]]
                }

        for cluster_id in unique_labels:
            # 获取该簇的文章索引
            cluster_indices = np.where(cluster_labels == cluster_id)[0]

            if len(cluster_indices) == 0:
                continue

            # 获取该簇的关键词
            cluster_keywords = self.get_cluster_keywords(
                tfidf_matrix, cluster_indices, feature_names, top_n=10
            )

            # 获取该簇的代表性文章
            cluster_articles = [original_articles[i] for i in cluster_indices]
            sample_titles = [article['title'] for article in cluster_articles[:3]]

            # 构建簇信息
            cluster_info = {
                'cluster_id': cluster_id,
                'article_count': len(cluster_articles),
                'keywords': cluster_keywords,
                'articles': cluster_articles,
                'sample_titles': sample_titles
            }

            results[cluster_id] = cluster_info

        return results

    def get_cluster_keywords(self, tfidf_matrix, cluster_indices, feature_names, top_n=10):
        """获取簇的关键词"""
        if len(cluster_indices) == 0:
            return []

        # 计算该簇中每个特征的平均TF-IDF值
        cluster_matrix = tfidf_matrix[cluster_indices]
        feature_scores = np.asarray(cluster_matrix.mean(axis=0)).flatten()

        # 获取最重要的特征
        top_indices = feature_scores.argsort()[::-1][:top_n]
        keywords = [feature_names[i] for i in top_indices if feature_scores[i] > 0]

        return keywords

    def calculate_outlier_metrics(self, tfidf_matrix, cluster_labels, outlier_idx):
        """
        计算离群点的基础指标（数值部分）

        参数:
            tfidf_matrix: TF-IDF矩阵
            cluster_labels: 聚类标签
            outlier_idx: 离群点的索引

        返回:
            dict: 包含三个维度的基础分数
        """
        from sklearn.metrics.pairwise import cosine_similarity

        # 获取离群点的向量
        outlier_vector = tfidf_matrix[outlier_idx]

        # 获取所有非噪声点的索引
        normal_indices = np.where(cluster_labels != -1)[0]

        if len(normal_indices) == 0:
            # 如果没有正常簇，返回默认值
            return {
                "uniqueness_score": 50.0,
                "isolation_score": 50.0,
                "value_score": 50.0
            }

        # 1. 计算主题独特性（与所有正常簇的平均相似度的反向）
        normal_vectors = tfidf_matrix[normal_indices]
        similarities = cosine_similarity(outlier_vector, normal_vectors).flatten()
        avg_similarity = np.mean(similarities)
        # 相似度越低，独特性越高（转换为0-100分数）
        uniqueness_score = (1 - avg_similarity) * 100

        # 2. 计算孤立性指标（与最近邻居的距离）
        min_similarity = np.max(similarities)  # 最大相似度 = 最小距离
        # 距离越远，孤立性越高
        isolation_score = (1 - min_similarity) * 100

        # 3. 计算潜在价值度（基于向量的稀疏性和独特性）
        # 使用TF-IDF向量的非零元素数量和平均值
        outlier_array = outlier_vector.toarray().flatten()
        non_zero_count = np.count_nonzero(outlier_array)
        avg_tfidf = np.mean(outlier_array[outlier_array > 0]) if non_zero_count > 0 else 0

        # 综合独特性和内容丰富度
        value_score = (uniqueness_score * 0.6 + (avg_tfidf * 100) * 0.4)

        # 确保分数在0-100范围内
        return {
            "uniqueness_score": float(np.clip(uniqueness_score, 0, 100)),
            "isolation_score": float(np.clip(isolation_score, 0, 100)),
            "value_score": float(np.clip(value_score, 0, 100))
        }

    def save_results(self, results, filename="dbscan/clustering_results.csv"):
        """保存聚类结果到CSV"""
        rows = []

        for cluster_id, info in results.items():
            cluster_name = "噪声点" if cluster_id == -1 else f"聚类{cluster_id}"
            for article in info['articles']:
                rows.append({
                    'cluster_id': cluster_id,
                    'cluster_name': cluster_name,
                    'cluster_size': info['article_count'],
                    'keywords': ' '.join(info['keywords'][:5]) if cluster_id != -1 else '噪声点',
                    'title': article['title'],
                    'url': article['url']
                })

        df = pd.DataFrame(rows)
        os.makedirs(os.path.dirname(filename), exist_ok=True)
        df.to_csv(filename, index=False, encoding='utf-8-sig')
        print(f"聚类结果已保存到: {filename}")

        return df

    def print_cluster_summary(self, results):
        """打印聚类摘要"""
        print("\n" + "=" * 80)
        print("DBSCAN聚类分析结果摘要")
        print("=" * 80)
        
        # 先打印正常聚类
        normal_clusters = {k: v for k, v in results.items() if k != -1}
        noise_info = results.get(-1, None)

        for cluster_id in sorted(normal_clusters.keys()):
            info = normal_clusters[cluster_id]
            print(f"\n🔹 簇 {cluster_id} - {info['article_count']}篇文章")
            print(f"   关键词: {', '.join(info['keywords'][:5])}")
            print(f"   样例标题:")
            for i, title in enumerate(info['sample_titles'], 1):
                print(f"     {i}. {title}")
        
        # 打印噪声点信息
        if noise_info:
            print(f"\n⚠️  噪声点 - {noise_info['article_count']}篇文章")
            print(f"   样例标题:")
            for i, title in enumerate(noise_info['sample_titles'][:5], 1):
                print(f"     {i}. {title}")

    def get_frontend_data(self, tfidf_matrix, cluster_labels, results, method='tsne'):
        """
        生成前端交互所需的完整数据结构
        包含三个核心视图的数据：
        1. 宏观视图 (散点图坐标)
        2. 内容视图 (排行榜)
        3. 独特视角 (离群点)
        """
        print(f"正在生成前端交互数据 (降维方法: {method})...")
        
        # 1. 计算降维坐标 (宏观视图数据)
        from sklearn.manifold import TSNE
        from sklearn.decomposition import PCA
        
        coords = None
        if method == 'tsne':
            # 先用PCA降维到50维 (如果特征很多)，再用t-SNE
            n_samples = tfidf_matrix.shape[0]
            if tfidf_matrix.shape[1] > 50:
                pca_50 = PCA(n_components=min(50, n_samples), random_state=42)
                pca_result = pca_50.fit_transform(tfidf_matrix.toarray())
            else:
                pca_result = tfidf_matrix.toarray()
            
            # 使用t-SNE降维到2维
            perplexity = min(30, max(5, n_samples - 1))
            tsne = TSNE(n_components=2, perplexity=perplexity, random_state=42)
            coords = tsne.fit_transform(pca_result)
        else:
            pca = PCA(n_components=2, random_state=42)
            coords = pca.fit_transform(tfidf_matrix.toarray())
            
        # 2. 构建宏观视图数据点 (Scatter Plot Data)
        scatter_points = []
        # results 结构中包含了 articles，我们需要反向映射或者直接遍历 results
        # 但为了保持和 coords 的索引对应，最好基于 labels 遍历
        
        # 创建索引到文章信息的映射
        # 注意：results中的articles是对象列表，我们需要知道它们在原始列表中的位置
        # 这里假设 tfidf_matrix 的行顺序对应 cluster_labels 的顺序
        # 我们可以遍历所有簇来重建信息，但为了坐标对应，我们需要保证顺序一致。
        # 这里最简单的方式是重新遍历所有文章（如果外面传入了 particles）。
        # 由于这里参数里没有 articles 列表，我们利用 results 里的数据来构建，
        # 但 results 里已经按簇分组了。
        # 更好的方式是：在 analyze_clusters 时记录 article_index。
        # 既然我们无法获知原始 articles 的顺序（除非传入），我们只能尽量匹配。
        # 实际上 analyze_clusters 里用的 indices 就是原始索引。
        
        # 让我们稍微修改一下逻辑，不仅仅依赖 results，而是同时利用 results 和 labels
        # 我们需要知道 results 里每个 article 对应的原始索引，或者直接把坐标附加上去。
        
        # 为了简单起见，我们重新构建一个扁平的列表
        # 我们需要 results 里的 articles 带有原始信息，或者通过 cluster_labels 的索引来找
        # 补救：analyze_clusters 使用了 original_articles[i] for i in cluster_indices
        # 我们可以传入 original_articles 到这个函数，或者假设 results 里的 articles 足够用来展示
        
        # 方案：返回的数据以簇为单位结构化，每个点带有坐标
        # 但前端画散点图通常需要一个扁平数组。
        # 我们利用 cluster_labels 的索引 i，对应 coords[i]
        
        # 我们需要原始文章列表来获取标题等信息。
        # 由于函数签名限制，我们且从 results 中提取所有文章，但这会丢失原始顺序对应坐标的问题。
        # 因此，我们需要修改 analyze_clusters 或者要求传入 articles。
        # 这里的权宜之计：通过 results 里的 articles 无法直接对应 coords。
        # *** 必须传入 original_articles 才能正确对应 coords ***
        pass # Placeholder for thought flow
    
    def get_frontend_data_with_articles(self, tfidf_matrix, cluster_labels, results, articles, method='tsne'):
        """
        生成前端所需数据，需要传入原始文章列表以对应坐标
        """
        # 1. 计算坐标 (同上)
        from sklearn.manifold import TSNE
        from sklearn.decomposition import PCA
        
        print(f"正在生成可视化坐标数据 ({method})...")
        coords = None
        try:
            if method == 'tsne':
                n_samples = tfidf_matrix.shape[0]
                perplexity = min(30, max(5, n_samples - 1))
                tsne = TSNE(n_components=2, perplexity=perplexity, random_state=42, init='pca', learning_rate='auto')
                coords = tsne.fit_transform(tfidf_matrix.toarray())
            else:
                pca = PCA(n_components=2, random_state=42)
                coords = pca.fit_transform(tfidf_matrix.toarray())
        except Exception as e:
            print(f"降维失败: {e}, 回退到PCA")
            pca = PCA(n_components=2, random_state=42)
            coords = pca.fit_transform(tfidf_matrix.toarray())

        # 2. 构建宏观视图数据 (Points)
        points = []
        for i, article in enumerate(articles):
            label = int(cluster_labels[i])
            points.append({
                "id": i,
                "x": float(coords[i, 0]),
                "y": float(coords[i, 1]),
                "cluster_id": label,
                "is_noise": label == -1,
                "title": article['title'],
                "url": article.get('url', ''),
                "date": article.get('publish_time', '')
            })

        # 3. 构建内容视图数据 (Rankings)
        # 提取正常簇并排序
        clusters_list = []
        if results:
            normal_clusters = [info for cid, info in results.items() if cid != -1]
            # 按文章数量降序排序
            normal_clusters.sort(key=lambda x: x['article_count'], reverse=True)
            
            for info in normal_clusters:
                clusters_list.append({
                    "cluster_id": int(info['cluster_id']),
                    "article_count": int(info['article_count']),
                    "keywords": info['keywords'][:5], # 前5个关键词
                    "representative_title": info['sample_titles'][0] if info['sample_titles'] else "",
                    # 计算该簇的平均热度或综合分数 (示例：数量即热度)
                    "heat_score": int(info['article_count']) 
                })

        # 4. 构建独特视角数据 (Outliers)
        outliers_list = []
        if -1 in results:
            noise_info = results[-1]
            noise_indices = np.where(cluster_labels == -1)[0]

            # 计算每个噪声点的三个维度指标
            for idx, article in enumerate(noise_info['articles']):
                article_idx = noise_indices[idx]

                # 计算基础的数值指标
                metrics = self.calculate_outlier_metrics(tfidf_matrix, cluster_labels, article_idx)

                # 构建离群点数据（包含基础分数和LLM描述占位符）
                outliers_list.append({
                    "title": article['title'],
                    "url": article.get('url', ''),
                    "article_id": int(article_idx),  # 文章索引，用于后续LLM分析
                    "content": article.get('content_text', ''),  # 文章内容，供LLM分析使用
                    "details": {
                        "uniqueness": "",  # 主题独特性描述（由LLM生成）
                        "isolation": "",   # 孤立性指标描述（由LLM生成）
                        "value": ""        # 潜在价值度描述（由LLM生成）
                    },
                    "scores": {
                        "uniqueness": metrics["uniqueness_score"],   # 主题独特性分数 0-100
                        "isolation": metrics["isolation_score"],     # 孤立性指标分数 0-100
                        "value": metrics["value_score"]              # 潜在价值度分数 0-100
                    }
                })

        return {
            "meta": {
                "total_articles": len(articles),
                "total_clusters": len(clusters_list),
                "noise_count": len(outliers_list),
                "eps": self.eps,
                "min_samples": self.min_samples
            },
            "macro_view": points,      # 散点图数据
            "content_view": clusters_list, # 排行榜数据
            "outlier_view": outliers_list  # 离群点数据
        }

