# DBSCAN 聚类分析接口设计文档

本文档详细说明了如何构建支持交互式 DBSCAN 分析的后端接口。该设计旨在支持三个核心视图：**宏观视图**（t-SNE/UMAP 分布图）、**内容视图**（热点排行榜）和**独特视角**（离群点发现）。

## 1. 系统架构概述

后端基于 Python (`scikit-learn`) 进行计算，前端通过 API 获取 JSON 数据进行渲染。

- **后端职责**：接收 `eps` 和 `min_samples` 参数，运行 DBSCAN，计算 t-SNE 坐标，提取关键词，返回结构化数据。
- **前端职责**：渲染散点图（可以使用 ECharts 或 D3.js），渲染卡片列表，处理用户交互（滑块拖动请求新数据）。

---

## 2. 后端接口定义 (API Reference)

建议使用 Flask 或 FastAPI 封装 `DBSCANClusteringAnalyzer`。

### 核心接口：获取分析结果

**Endpoint**: `POST /api/analyze`

**Request Body (JSON)**:
```json
{
  "eps": 0.5,           // 聚类松散度 (用户滑块对应值)
  "min_samples": 5      // 成团门槛 (用户输入值)
}
```

**Response (JSON)**:
返回一个包含三个视图所需数据的全量 JSON 对象。

```json
{
  "meta": {
    "total_articles": 100,
    "total_clusters": 5,
    "noise_count": 10,
    "eps": 0.5,
    "min_samples": 5
  },
  
  // 1. 宏观视图数据：用于绘制交互式散点图
  "macro_view": [
    {
      "id": 0,
      "x": -15.23,          // t-SNE X坐标
      "y": 8.45,            // t-SNE Y坐标
      "cluster_id": 1,      // 簇ID (用于颜色编码)
      "is_noise": false,    // 是否为噪声点 (Label = -1)
      "title": "SpaceX 发射最新进展...",  // 鼠标悬停显示
      "url": "http://...",
      "date": "2023-10-01"
    },
    {
      "id": 1,
      "x": 2.11,
      "y": -3.55,
      "cluster_id": -1,
      "is_noise": true,     // 噪声点，前端应渲染为灰色/空心
      "title": "某地发现稀有矿产...",
      "url": "http://...",
      "date": "2023-10-02"
    }
    // ... 更多点
  ],

  // 2. 内容视图数据：用于渲染热点排行榜
  "content_view": [
    {
      "cluster_id": 1,
      "article_count": 25,
      "heat_score": 25,     // 热度值，可用于进度条长度
      "keywords": ["SpaceX", "发射", "火星", "轨道", "成功"], // 提取的公共关键词
      "representative_title": "SpaceX 星舰第四次试飞取得圆满成功" // 距离中心最近的文章
    },
    {
      "cluster_id": 2,
      "article_count": 12,
      "heat_score": 12,
      "keywords": ["人工智能", "OpenAI", "模型", "安全"],
      "representative_title": "OpenAI 发布最新安全指南"
    }
    // ... 按热度排序
  ],

  // 3. 独特视角数据：离群/冷门新闻列表
  "outlier_view": [
    {
      "title": "某偏远地区发现新物种",
      "url": "http://...",
      "reason": "未归类到任何主要事件簇"
    },
    {
      "title": "本地社区举办慈善义卖",
      "url": "http://...",
      "reason": "未归类到任何主要事件簇"
    }
    // ... 所有噪声点文章
  ]
}
```

---

## 3. 后端实现指南 (Python)

### 3.1 核心逻辑集成

在您现有的 `dbscan/clustering_analyzer.py` 中，我已经添加了 `get_frontend_data_with_articles` 方法。您可以在 Web 服务中这样调用它：

```python
# app.py 伪代码示例 (Flask/FastAPI)

from dbscan.clustering_analyzer import DBSCANClusteringAnalyzer
# 假设您已经有了预处理后的数据
# processed_texts, articles, tfidf_matrix = load_cached_data() 

@app.post("/api/analyze")
def analyze(data: dict):
    eps = data.get("eps", 0.5)
    min_samples = data.get("min_samples", 5)
    
    analyzer = DBSCANClusteringAnalyzer(eps=eps, min_samples=min_samples)
    
    # 1. 执行聚类
    # 注意：这里我们重用已有的 tfidf_matrix 以提高性能，不需要每次重新向量化
    labels = analyzer.perform_clustering(tfidf_matrix, eps=eps, min_samples=min_samples)
    
    # 2. 分析结果
    # 注意：这里需要传入 feature_names (如果需要提取关键词)
    results = analyzer.analyze_clusters(labels, tfidf_matrix, feature_names, articles)
    
    # 3. 生成前端数据
    # 这是新增的核心方法
    response_data = analyzer.get_frontend_data_with_articles(
        tfidf_matrix, 
        labels, 
        results, 
        articles, 
        method='tsne'  # 支持 'tsne' 或 'pca'
    )
    
    return response_data
```

### 3.2 性能优化建议

1.  **缓存 TF-IDF 矩阵**: 不要每次请求都重新计算 TF-IDF。在服务启动时加载一次，或者缓存它。
2.  **异步计算**: 对于大数据集，t-SNE 计算可能较慢（几秒钟）。考虑使用 `method='pca'` 作为快速响应模式，或者在后台计算 t-SNE。
3.  **结果缓存**: 对于常见的 `eps`/`min_samples` 组合（如默认值），缓存结果 JSON。

---

## 4. 前端交互参数说明

为了让非技术用户理解参数，前端 UI 字样应由技术参数映射而来：

### 参数一：eps (邻域半径)
*   **数学含义**: 两个点被视为“邻居”的最大距离。
*   **前端展示**: **“聚类松散度”** 滑块。
*   **范围建议**: 0.1 (Strict) 到 1.0 (Loose)，步长 0.05。
*   **逻辑**:
    *   滑向左 (Strict/小值): 只有极其相似的文章才聚在一起。**结果：碎片化，噪声多。**
    *   滑向右 (Loose/大值): 稍微沾边就算一伙。**结果：大一统，噪声少，但可能混杂。**

### 参数二：min_samples (最小样本数)
*   **数学含义**: 形成一个核心簇所需的最小邻居数量。
*   **前端展示**: **“成团门槛 (最少报道数)”** 输入框/滑块。
*   **范围建议**: 2 到 10，整数。
*   **逻辑**:
    *   值越小: 小道消息也能成团。
    *   值越大: 只有大规模报道的大事件才会被识别，小事件会被过滤为噪声。

---

## 5. 前端渲染建议

### 5.1 宏观视图 (t-SNE Scatter)
*   使用 **ECharts** 散点图。
*   **颜色映射**: 
    *   `cluster_id: -1` -> 灰色 (`#cccccc`)，设置透明度较低，表示噪声。
    *   其他 `cluster_id` -> 使用高饱和度调色板 (如 `Set2` 或 `Category10`)。
*   **交互**:
    *   `tooltip`: 显示 `title`。
    *   `click`: 点击点后，在侧边栏显示该文章详情或高亮所属簇的所有点。

### 5.2 内容视图 (Ranking)
*   使用卡片列表布局。
*   每个卡片展示 `keywords` 作为 Tag。
*   显示 `article_count` 作为热度条（Progress Bar），最大值为列表第一名的 count。

### 5.3 独特视角 (Outliers)
*   简单列表，强调“这些是被算法过滤掉的独特声音”。
*   可以添加“为什么？”的 tooltip，解释“因为周围没有足够多的相似文章”。
