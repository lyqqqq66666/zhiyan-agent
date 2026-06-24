# 知砚 Agent

知砚 Agent 是在知砚平台原有数据采集、知识库管理、数据分析与报告生成能力基础上扩展出的智能体工作流系统。

当前项目重点包括：

- 基于 LangGraph 的 Agent 编排
- 知识库、分析、报告等多场景上下文承接
- Hermes 爬虫智能体接入与外部检索增强
- 工作台式前端交互与 Human-in-the-Loop 确认机制

## 项目结构

```text
zhiyan-agent/
├── backend/   # FastAPI + LangGraph + 业务服务
├── frontend/  # Vue 3 + Vite 工作台与业务页面
└── docs/      # 项目方案与设计文档
```

## 核心能力

### 1. Agent 工作流

后端位于 `backend/agent/`，当前已具备：

- `intent_router` 意图识别
- `search_agent` 资料检索
- `kb_agent` / `kb_grounded_chat_agent` 知识库精读与问答
- `analyze_agent` 分析推荐与任务确认
- `report_agent` 报告生成衔接
- `home_workflow_agent` 首页多步任务编排

### 2. 上下文管理

当前 Agent 已采用结构化上下文传递：

- `page_context` 区分首页、知识库、分析、报告等页面场景
- `context_payload` 传递 `knowledge_base_id`、`analysis_task_id`、`report_id`、已选材料等业务状态
- `workflow_plan`、`workflow_step` 承接多步骤任务状态

### 3. Hermes 集成

Hermes 用于承担外部资料检索与文章抓取任务，当前已经接入：

- 搜索意图过滤
- 时间 / 语种 / 学术意图参数提取
- 来源可靠性分级
- 调用日志记录
- 管理端监控面板

## 本地启动

### 后端

```bash
cd backend
NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost \
MPLCONFIGDIR=./.matplotlib_cache \
LITELLM_LOCAL_MODEL_COST_MAP=True \
venv/bin/python start.py
```

说明：

- 默认使用 `5001` 端口
- 本地如存在异常代理配置，建议显式覆盖 `NO_PROXY`
- 项目依赖本地 MySQL Docker 实例，默认数据库端口为 `3307`

### 前端

```bash
cd frontend
npx vite --port 5173
```

## 相关文档

- [知砚agent项目分析与规划](./docs/知砚agent项目分析与规划.md)
- [知砚Agent Skill 编排优化方案](./docs/知砚Agent_Skill编排优化方案.md)

## 当前建议

当前最适合继续推进的方向不是新增更多零散能力，而是把现有：

- LangGraph 节点
- 页面上下文
- 确认机制
- 阶段卡片
- Hermes 检索增强

进一步收束成更稳定的 Skill 编排结构，提升多步骤任务的复用性、稳定性和可维护性。
