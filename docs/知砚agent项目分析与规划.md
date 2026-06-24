# 知砚 Agent 项目分析与规划

> 生成时间：2026-05-17
> 服务器：43.139.48.60（Ubuntu，Python 3 + FastAPI）
> 数据库：MySQL `clustering_api`

---

## 一、服务器现有项目结构总览

```
/home/ubuntu/projects/
├── backend/                    # 主后端（FastAPI + SQLAlchemy）
│   ├── main.py                 # 主入口，8000+ 行，220+ 个函数/路由
│   ├── config.py               # 数据库 & API Key 配置
│   ├── llm_config.py           # 多模型统一配置（LiteLLM）
│   ├── database.py             # SQLAlchemy 引擎
│   ├── models.py               # ORM 模型定义（30+ 张表）
│   ├── schemas.py              # Pydantic 请求/响应模型
│   ├── auth.py                 # 认证相关
│   │
│   ├── ── 搜索 & 爬虫 ──
│   ├── search_service.py       # Whoosh 全文搜索（中文 jieba 分词）
│   ├── spider_service.py       # 爬虫调度服务
│   ├── lightweight_search.py   # 轻量搜索
│   │
│   ├── ── RAG & 知识库 ──
│   ├── rag_service.py          # RAG 检索增强生成（ChromaDB + Embedding + Rerank）
│   ├── embedding_service.py    # 向量化服务（text-embedding-v4）
│   ├── file_upload_service.py  # 文件上传解析（PDF/Word/TXT + OCR）
│   │
│   ├── ── 分析服务 ──
│   ├── cluster_analysis_service.py   # 聚类分析（K-means / DBSCAN）
│   ├── sentiment_analysis_service.py # 情感分析（5 级情感词典 + HuggingFace）
│   ├── regression_analysis_service.py # 回归分析（statsmodels）
│   ├── analysis_overview_service.py   # 分析总览（LLM 总结）
│   ├── news_summary_service.py        # 新闻摘要（MiniMax-M2.7 + BERT）
│   ├── report_service.py              # 报告生成（LLM 流式）
│   ├── international_relations_service.py # 国际关系网络分析
│   │
│   ├── ── 可视化 ──
│   ├── personal_visualization_service.py # 个人可视化管理
│   ├── semantic_engine.py                # 语义网络分析（TF-IDF + NetworkX）
│   │
│   ├── ── 情绪分析模块 ──
│   ├── emotion/                 # 情绪分析子模块
│   │   ├── main.py              # GranularSentimentEngine（HuggingFace pipeline）
│   │   └── Sentiment_Analysis_Project/
│   │
│   ├── ── 聚类算法 ──
│   ├── kmeans/                  # K-means 实现
│   ├── dbscan/                  # DBSCAN 实现
│   │
│   ├── ── 数据层 ──
│   ├── search_index/            # Whoosh 索引文件
│   ├── vector_db/               # ChromaDB 向量数据库
│   ├── uploads/                 # 上传文件存储
│   ├── SQL/                     # 数据库迁移脚本
│   │
│   └── venv/                    # Python 虚拟环境
│
├── frontend/                    # 前端（Vue 3 + Vite，已编译）
│   ├── index.html
│   └── assets/                  # 编译后的 JS/CSS
│
├── spider_select/               # 爬虫选择器模块
│   ├── spider_selc.py           # 列表页爬虫
│   ├── content_fetcher.py       # 详情页内容抓取
│   ├── domestic/                # 国内新闻源
│   └── foreign_web/             # 国外新闻源
│
├── SQL/                         # 数据库 SQL 文件
│
├── experiments/                 # 实验模块
│
├── zhiyan_backend/              # 知砚支付登录模块（支付宝）
│
└── vector_db/                   # 全局向量数据库
```

---

## 二、数据库结构（30 张表）

| 表名 | 用途 | 数据量 |
|------|------|--------|
| `users` | 用户表 | — |
| `admins` | 管理员表 | — |
| `news` | 新闻正文（含 content_text_clean） | **3332 条** |
| `news_info` | 新闻元信息（列表页） | — |
| `news_param` | 爬虫关键词参数 | — |
| `site_data` | 爬虫站点配置 | **31 个站点** |
| `external_content` | 外部上传内容（PDF/Word/TXT） | **23 条** |
| `knowledge_bases` | 知识库 | **14 个** |
| `knowledge_items` | 知识库条目 | **58 条** |
| `sentiment_analysis` | 情感分析结果 | — |
| `cluster_analysis` | 聚类分析结果 | — |
| `regression_analysis` | 回归分析结果 | — |
| `analysis_overview` | 分析总览 | — |
| `analysis_task` | 分析任务（异步） | — |
| `analysis_subtask` | 分析子任务 | — |
| `reports` | 生成的报告 | — |
| `public_visualization` | 公共可视化看板 | — |
| `personal_visualization` | 个人可视化 | — |
| `retrieval_result` | RAG 检索结果 | — |
| `index_tasks` | 向量化索引任务 | — |
| `user_model_config` | 用户模型配置 | — |
| `user_detail` | 用户详细信息 | — |
| `user_login_log` | 登录日志 | — |
| `verification_codes` | 验证码 | — |
| `network_analysis` | 社交网络分析 | — |
| `detail_content_international` | 国外新闻详情 | — |
| `detail_url_international` | 国外新闻 URL | — |

---

## 三、现有后端技术栈

### 3.1 核心框架
- **FastAPI** 0.122.1 — 主后端框架
- **Uvicorn** 0.38.0 — ASGI 服务器（端口 5000）
- **SQLAlchemy** 2.0.44 — ORM
- **MySQL** — 主数据库

### 3.2 AI/ML 模型使用情况

| 功能模块 | 使用的模型 | API 提供商 |
|----------|-----------|-----------|
| **文本生成/报告** | MiniMax-M2.7 | MiniMax API |
| **分析总览** | MiniMax-M2.7 | MiniMax API |
| **情感分析（LLM）** | MiniMax-M2.7 | MiniMax API |
| **实体抽取** | MiniMax-M2.7 | MiniMax API |
| **新闻摘要** | MiniMax-M2.7 + BERT | MiniMax + 本地 |
| **Embedding** | text-embedding-v4 | DashScope（阿里云） |
| **Rerank** | qwen3-rerank | DashScope（阿里云） |
| **情感分析（本地）** | HuggingFace pipeline | 本地模型 |
| **BERT 特征** | bert-base-chinese | 本地模型 |
| **聚类/回归** | scikit-learn / statsmodels | 本地计算 |
| **全文搜索** | Whoosh + jieba | 本地 |

### 3.3 已配置但未完全启用的模型
- **Qwen3-Max** — DashScope
- **Qwen3.5-Plus** — DashScope
- **DeepSeek** — 未配置 API Key
- **Kimi K2.5** — 已配置 API Key

### 3.4 向量数据库
- **ChromaDB** 1.4.1 — 本地持久化存储

### 3.5 已安装的关键包
```
langchain 1.2.10 / langgraph 1.0.8 / langgraph-prebuilt 1.0.7
litellm 1.82.0 / openai 2.9.0 / dashscope 1.25.2
chromadb 1.4.1 / PyMuPDF 1.26.7 / python-docx 1.2.0
easyocr 1.7.2 / jieba 0.42.1 / Whoosh 2.7.4
scikit-learn 1.8.0 / pandas 2.3.3 / matplotlib 3.10.8
transformers（含 BERT）/ torch
```

---

## 四、文件上传问题分析

### 4.1 当前上传流程
1. 用户通过 `/api/v1/upload-file` 上传 PDF/Word/TXT
2. 后端保存到 `uploads/` 目录
3. `file_upload_service.py` 解析文本（支持 OCR）
4. 保存到 `external_content` 表
5. 如果指定了 `knowledge_base_id`，同时写入 `knowledge_items`
6. 异步触发向量化（`embedding_service.py`）
7. 处理完成后删除临时文件

### 4.2 代码层面：上传功能是完整的
- **PDF 解析**：PyMuPDF（文本提取）+ EasyOCR（扫描件 OCR）
- **Word 解析**：python-docx
- **TXT 解析**：UTF-8/GBK 双编码支持
- **图片提取**：PDF/Word 中的图片提取为 Base64

### 4.3 可能的问题原因
1. **EasyOCR 首次加载慢**：首次调用需要加载模型，可能超时
2. **PyMuPDF/EasyOCR 依赖问题**：需要确认 venv 中是否正确安装
3. **磁盘空间**：检查 `/home/ubuntu/projects/backend/uploads/` 权限
4. **前端调用问题**：前端是编译后的 Vue，需要检查前端上传组件是否正确调用 API
5. **大文件超时**：50MB 限制 + OCR 处理可能耗时较长

### 4.4 建议排查步骤
```bash
# 1. 测试 PyMuPDF 是否可用
source /home/ubuntu/projects/backend/venv/bin/activate
python -c "import fitz; print('PyMuPDF OK')"

# 2. 测试 EasyOCR 是否可用
python -c "import easyocr; print('EasyOCR OK')"

# 3. 测试 python-docx 是否可用
python -c "from docx import Document; print('python-docx OK')"

# 4. 测试上传 API（用 curl）
curl -X POST http://localhost:5000/api/v1/upload-file \
  -H "Authorization: Bearer <token>" \
  -F "file=@test.pdf" \
  -F "knowledge_base_id=1"
```

---

## 五、知砚 Agent 可行性评估

### 5.1 新文科/人文社科/教育方向的研究需求

| 需求方向 | 具体场景 | 技术匹配度 |
|----------|---------|-----------|
| **文献检索与综述** | 搜索中英文学术文章、政策文件 | ⭐⭐⭐⭐ 已有 Whoosh + 爬虫 |
| **知识库管理** | 上传论文/报告，建立个人知识库 | ⭐⭐⭐⭐ 已有 ChromaDB + RAG |
| **文本分析** | 情感分析、主题聚类、关键词提取 | ⭐⭐⭐⭐ 已有完整分析链 |
| **数据可视化** | 生成图表、网络图、趋势图 | ⭐⭐⭐ 已有 ECharts |
| **报告生成** | 结构化研究报告、Word/PDF 输出 | ⭐⭐⭐ 有 LLM 但缺模板引擎 |
| **对话式交互** | 用户提问 → Agent 回答 | ⭐ 需要全新构建 |
| **多轮对话** | 带上下文的连续对话 | ⭐ 需要全新构建 |
| **工具调用** | Agent 自主决定调用搜索/分析/可视化 | ⭐ 需要 LangGraph 编排 |

### 5.2 Agent 架构建议（基于 LangGraph）

```
用户提问
   ↓
┌─────────────────────────────────────────┐
│           LangGraph State Machine        │
│                                          │
│  ┌──────────┐    ┌──────────────────┐   │
│  │ 意图识别  │───→│ 路由决策节点      │   │
│  └──────────┘    └────────┬─────────┘   │
│                           │              │
│         ┌─────────┬───────┼───────┐      │
│         ↓         ↓       ↓       ↓      │
│    ┌────────┐ ┌────────┐ ┌────┐ ┌────┐  │
│    │搜索文章│ │知识库  │ │分析│ │报告│  │
│    │(爬虫)  │ │(RAG)   │ │数据│ │生成│  │
│    └────────┘ └────────┘ └────┘ └────┘  │
│         │         │       │       │      │
│         └─────────┴───────┴───────┘      │
│                    ↓                      │
│            ┌──────────────┐              │
│            │  结果整合输出  │              │
│            └──────────────┘              │
└─────────────────────────────────────────┘
```

### 5.3 核心模块拆分

#### 模块 1：对话引擎（需新建）
- **LangGraph** 编排多步推理
- 意图分类（搜索/知识库/分析/报告/闲聊）
- 工具注册与调用
- 多轮对话上下文管理

#### 模块 2：搜索模块（已有，可复用）
- Whoosh 全文搜索
- 爬虫服务（国内 31 个站点 + 国外站点）
- 关键词搜索 + 热点新闻

#### 模块 3：知识库模块（已有，可复用）
- ChromaDB 向量存储
- text-embedding-v4 向量化
- qwen3-rerank 重排序
- PDF/Word/TXT 上传解析

#### 模块 4：数据分析模块（已有，可复用）
- 情感分析（5 级 + HuggingFace）
- 聚类分析（K-means / DBSCAN）
- 回归分析（statsmodels）
- 语义网络分析（TF-IDF + NetworkX）

#### 模块 5：报告生成模块（已有，需增强）
- LLM 生成 Markdown 报告
- **需新增**：Markdown → Word/PDF 转换（python-docx / reportlab）
- **需新增**：报告模板系统

#### 模块 6：可视化模块（已有，可复用）
- ECharts 图表生成
- 个人/公共可视化看板

---

## 六、后端大模型评估与更换建议

### 6.1 当前模型使用评估

| 模型 | 用途 | 评价 |
|------|------|------|
| **MiniMax-M2.7** | 报告生成、情感分析、实体抽取、分析总览 | ⭐⭐⭐ 中文能力尚可，但非一线模型 |
| **text-embedding-v4** | 向量化 | ⭐⭐⭐⭐ 阿里云顶级 Embedding，无需更换 |
| **qwen3-rerank** | 重排序 | ⭐⭐⭐⭐ 阿里云顶级 Rerank，无需更换 |
| **bert-base-chinese** | 特征提取 | ⭐⭐⭐ 经典模型，够用 |

### 6.2 Agent 场景模型建议

**Agent 需要的模型能力**：
1. **意图识别 + 工具调用**：需要 function calling / tool use 能力强的模型
2. **多轮对话**：需要长上下文、指令遵循好的模型
3. **推理规划**：需要思维链（CoT）能力

**推荐方案（按优先级）**：

| 优先级 | 模型 | 用途 | 理由 |
|--------|------|------|------|
| **首选** | **Qwen3-Max** | Agent 主脑 | 阿里云最强模型，tool use 能力优秀，中文顶级，已有 DashScope API Key |
| **备选** | **Kimi K2.5** | Agent 主脑 | 长上下文 128K+，tool use 能力强，已有 API Key |
| **轻量** | **Qwen3.5-Plus** | 意图识别/简单任务 | 速度快、成本低，适合路由判断 |
| **报告** | **Qwen3-Max** 或 **MiniMax-M2.7** | 报告生成 | 两者均可，Qwen3-Max 质量更高 |

### 6.3 是否需要更换模型？

**结论：不建议大规模更换，建议增量升级**

- **保留**：text-embedding-v4、qwen3-rerank、bert-base-chinese（已是最优选择）
- **升级**：将 Agent 主脑从 MiniMax-M2.7 升级为 **Qwen3-Max**（已有 API Key，直接可用）
- **保留**：MiniMax-M2.7 作为轻量任务的备选（成本更低）
- **新增**：DeepSeek API Key 配置（作为备选方案）

---

## 七、开发计划建议

### 阶段一：本地环境搭建（1-2 天）
1. 从服务器 SCP 代码到本地
2. 搭建本地 Python 虚拟环境
3. 配置本地 MySQL 数据库
4. 确认所有依赖正常安装

### 阶段二：Agent 核心框架（3-5 天）
1. 搭建 LangGraph State Machine
2. 实现意图识别节点（Qwen3-Max）
3. 实现工具注册（搜索/知识库/分析/报告）
4. 实现路由决策逻辑

### 阶段三：工具集成（3-5 天）
1. 接入搜索服务（Whoosh + 爬虫）
2. 接入知识库 RAG（ChromaDB + Embedding）
3. 接入数据分析（情感/聚类/回归）
4. 接入报告生成 + Word/PDF 输出

### 阶段四：前端交互（3-5 天）
1. 对话界面（流式输出）
2. 工具调用过程可视化
3. 报告预览与下载

### 阶段五：优化与部署（2-3 天）
1. 多轮对话上下文优化
2. 错误处理与降级策略
3. 部署到服务器

**预计总工期：12-20 天**

---

## 八、关键风险与注意事项

| 风险 | 级别 | 应对措施 |
|------|------|---------|
| 服务器文件上传失败 | 中 | 先排查 OCR/PyMuPDF 依赖，确认前端调用 |
| LangGraph 学习曲线 | 中 | 已安装 langgraph 1.0.8，有 prebuilt 模块 |
| Qwen3-Max API 成本 | 低 | 可用 Qwen3.5-Plus 做轻量路由降低成本 |
| 大文件解析超时 | 中 | 可增加异步队列 + 进度回调 |
| 前端需要重新开发 | 高 | 现有前端是编译后的 Vue，Agent 对话界面需新建 |

---

## 九、总结

### 好不好做？

**整体评价：中等偏易，基础很好**

- ✅ **已有的优势**：完整的内容管理、知识库、RAG、分析、报告生成链条已经存在，不需要从零开始
- ✅ **技术栈匹配**：LangGraph 已安装，LangChain 已安装，Embedding/Rerank 已配置
- ✅ **数据基础**：3332 条新闻、14 个知识库、58 条知识条目，已有可检索数据
- ⚠️ **主要工作量**：Agent 对话引擎（LangGraph 编排）是全新开发
- ⚠️ **次要工作量**：报告输出为 Word/PDF 需要新增转换模块

**核心结论**：这不是一个从零开始的项目，而是在已有成熟后端上"加一层 Agent 交互层"。现有服务都可以作为 LangGraph 的 Tool 直接调用，开发量主要集中在 Agent 编排逻辑和对话界面上。
