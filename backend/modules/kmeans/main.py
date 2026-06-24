import os
import json
import logging
import numpy as np
from sklearn.decomposition import PCA
from kmeans.analyzer import ClusteringAnalyzer

def main(knowledge_base_id=None):
    analyzer = ClusteringAnalyzer()

    # 1. Fetch Data
    if knowledge_base_id:
        articles = analyzer.fetch_articles_from_knowledge_base(knowledge_base_id)
    else:
        articles = analyzer.fetch_articles(limit=50)

    if not articles:
        logging.error("No articles found.")
        return

    texts = [a['content'] for a in articles]
    titles = [a['title'] for a in articles]
    ids = [a['id'] for a in articles]

    # 2. Generate Embeddings
    embeddings = analyzer.get_embeddings(texts)

    # 3. K-Means Clustering
    n_clusters = 5 # Default
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import config
    if hasattr(config, 'N_CLUSTERS'):
        n_clusters = config.N_CLUSTERS
        
    logging.info(f"Clustering into {n_clusters} clusters...")
    from sklearn.cluster import KMeans
    kmeans = KMeans(n_clusters=n_clusters, random_state=42)
    labels = kmeans.fit_predict(embeddings)
    
    # 4. Dimensionality Reduction (2D)
    pca = PCA(n_components=2)
    coords_2d = pca.fit_transform(embeddings)

    # 5. Organising Data
    nodes = []
    cluster_indices = {i: [] for i in range(n_clusters)}
    for idx, label in enumerate(labels):
        cluster_indices[label].append(idx)
        nodes.append({
            "id": ids[idx],
            "title": titles[idx],
            "cluster": int(label),
            "x": float(coords_2d[idx][0]),
            "y": float(coords_2d[idx][1]),
            "content": texts[idx][:500] + "..." # More context for details
        })

    final_clusters = []
    for label, indices in cluster_indices.items():
        if not indices: continue
        cluster_texts = [texts[i] for i in indices]
        keywords = analyzer.extract_keywords(cluster_texts)

        # 生成具体的主题名称
        topic_name = analyzer.generate_topic_name(keywords)

        centroid = kmeans.cluster_centers_[label]
        distances = [(np.linalg.norm(embeddings[i] - centroid), i) for i in indices]
        distances.sort()

        representatives = [{"title": titles[idx], "id": ids[idx]} for _, idx in distances[:3]]

        final_clusters.append({
            "id": int(label),
            "name": topic_name,
            "keywords": keywords,
            "representatives": representatives
        })

    output_data = {"nodes": nodes, "clusters": final_clusters}

    # 6. Save Data and Exports
    base_dir = os.path.dirname(os.path.abspath(__file__))
    vis_dir = os.path.join(base_dir, "visualization")
    os.makedirs(vis_dir, exist_ok=True)
    
    with open(os.path.join(vis_dir, "data.json"), 'w', encoding='utf-8') as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)
    
    export_dir = os.path.join(base_dir, "export")
    analyzer.export_svgs(nodes, final_clusters, texts, export_dir)

    logging.info("Analysis and Export complete.")

if __name__ == "__main__":
    main()
