# 知砚Agent — AI 协作入口

## 项目概述
知砚Agent 是为知砚平台构建的智能分析系统，支持新闻搜索、情感分析、
知识库管理、LangGraph Agent 工作台、Hermes 飞书爬虫集成等功能。

## 技术栈
- 后端: FastAPI + SQLAlchemy + uvicorn (Python 3.11)
- 前端: Vue 3 + Vite + Element Plus + ECharts
- Agent: LangGraph 1.2.0 + LangChain 1.3.1
- 数据库: MySQL (clustering_api, 31 表, 3347 条新闻) + ChromaDB
- LLM: Qwen3.6-plus (DashScope, Agent全节点+分析+报告) + MiniMax-M2.7 (情感分析+实体提取)
- 爬虫: Hermes Agent (飞书 Bot, 运行于 106.52.8.176)

## 快速链接
- [工程管理方案](docs/HARNESS_ENGINEERING_方案.md) — Harness Engineering 落地路线图
- [Architecture（待创建）](docs/ARCHITECTURE.md) — 分层架构、数据流、模块边界
- [Development（待创建）](docs/DEVELOPMENT.md) — 本地启动、构建、测试命令
- [Agent 工作台（待创建）](docs/AGENT_WORKBENCH.md) — LangGraph 节点、意图路由、工具

## 开发命令
```bash
# 后端 (端口 5001)
cd backend && MPLCONFIGDIR=./.matplotlib_cache LITELLM_LOCAL_MODEL_COST_MAP=True venv/bin/python start.py

# 前端 (端口 5173)
cd frontend && npx vite --port 5173

# Docker MySQL (端口 3307)
docker start zhiyan-mysql
```

## 分层规则
- `backend/config/` — 配置层，无内部依赖
- `backend/models/` — 数据模型层，依赖 config
- `backend/services/` — 业务逻辑层，依赖 models
- `backend/modules/` — 算法模块，独立于业务
- `backend/agent/` — Agent 工作台，依赖 services
- `backend/main.py` — 路由入口层，依赖以上所有
- `frontend/src/views/` — 页面组件
- `frontend/src/api/` — API 调用层

## 质量约束
- 单文件不超过 800 行（当前 main.py 超标，逐步拆分）
- Python: 新代码需要类型注解
- Vue: Composition API + TypeScript
- 禁止在 main.py 新增路由（走独立 router 文件）
- 禁止跨层直接操作数据库（通过 Service 层）

## 禁止事项
- ❌ 不要修改 venv/ 或 node_modules/ 内容
- ❌ 不要硬编码 API Key（走 config/llm_config.py）
- ❌ 不要在 frontend/ 目录启动后端服务
- ❌ 不要删除 .workbuddy/ 目录
- ❌ 不要跳过 Pre-commit Hooks

## 上下文管理
- 新功能开发: 新对话 + Plan Mode 先出方案
- 每完成一个功能点: git commit + 更新对应 docs/
- 发现错误/踩坑: 更新 AGENTS.md 下方"已知陷阱"
- 长期记忆: 写入 .workbuddy/memory/MEMORY.md

## 已知陷阱
- macOS TCC 阻止 Python 写入 ~/.matplotlib，必须设置 MPLCONFIGDIR=./.matplotlib_cache
- macOS AirPlay 占用 5000 端口，后端用 5001
- opencv-python-headless/easyocr 未安装（macOS 编译问题），PDF OCR 不可用
- scheduler 模块缺失，已添加优雅跳过处理
