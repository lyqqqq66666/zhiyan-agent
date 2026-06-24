# 知砚Agent Skill 编排优化方案

## 1. 文档目标

这份方案用于明确：

- 当前知砚 Agent 已经具备哪些可复用的编排基础
- 为什么现在适合从“节点能力”继续演进到“Skill 编排”
- Skill 编排在当前项目里应该怎么拆、怎么接、怎么落
- Hermes 爬虫智能体如何作为外部检索 Skill 融入现有工作流

---

## 2. 当前结论

当前知砚 Agent 不适合再额外造一套完全独立的 Skill 系统，更合适的路线是：

1. 保留现有 LangGraph 节点编排结构
2. 在节点之上抽出更稳定的场景 Skill 层
3. 把页面上下文、业务对象、确认机制、卡片输出统一成 Skill 协议
4. 让首页、知识库、分析、报告这些场景共享同一套执行链路

也就是说，下一步重点不是继续扩张聊天能力，而是把现有能力进一步规范化：

- 从“能跑的 Agent”
- 演进成“可复用、可沉淀、可维护的 Skill 编排 Agent”

---

## 3. 当前项目结构与 Agent 基础

当前后端 Agent 目录已经具备标准分层：

```text
backend/agent/
├── api.py
├── graph.py
├── llm.py
├── state.py
├── nodes/
│   ├── intent_router.py
│   ├── search_agent.py
│   ├── kb_agent.py
│   ├── kb_grounded_chat_agent.py
│   ├── analyze_agent.py
│   ├── report_agent.py
│   ├── translate_agent.py
│   ├── home_workflow_agent.py
│   └── next_actions.py
└── tools/
    ├── search_tools.py
    ├── kb_tools.py
    ├── analysis_tools.py
    ├── report_tools.py
    └── translate_tools.py
```

这套结构已经满足继续做 Skill 编排的三个前提：

- 有路由层：`intent_router.py`
- 有执行层：`nodes/*.py`
- 有工具层：`tools/*.py`

换句话说，当前已经具备把“节点”再抽象成“Skill”的基础。

---

## 4. 当前上下文与工作台基础

当前前端工作台已经拆成独立结构：

- `AgentWorkspaceView.vue`
- `AgentWorkspaceShell.vue`
- `AgentMessageList.vue`
- `AgentContextRail.vue`
- `AgentResearchRail.vue`
- `AgentResultCard.vue`
- `AgentConfirmDialog.vue`
- `useAgentSession.ts`

当前系统已经不是简单聊天框，而是具备：

- 会话承接
- 卡片渲染
- 上下文展示
- 行为确认
- 页面跳转与任务续接

在上下文传递上，当前已经大量使用：

- `page_context`
- `context_payload`
- `knowledge_base_id`
- `knowledge_base_name`
- `selected_article_ids`
- `analysis_goal`
- `analysis_result_preview_ids`

可以把现有上下文理解成三层：

### 页面场景上下文

- `home`
- `knowledge_base`
- `analyze`
- `report`
- `visualise`

### 业务对象上下文

- `knowledge_base_id`
- `analysis_task_id`
- `report_id`
- `article_id`

### 临时执行上下文

- `selected_article_ids`
- `workflow_plan`
- `workflow_step`
- `knowledge_sub_intent`

这一套已经很适合升级成 Skill 协议。

---

## 5. 当前 Skill 编排仍然存在的问题

虽然已经有基础，但目前整体更像：

- 节点编排

还没有完全收成：

- 可声明触发条件
- 可定义输入输出
- 可在多个页面复用
- 可组合调用的场景 Skill

当前主要问题包括：

### 5.1 首页复合流程和页面动作耦合较深

`home_workflow_agent.py` 已经在处理：

- `search -> knowledge_base -> analyze -> report`

但它更像首页专用流程，还不是可在多个页面复用的 Skill 链。

### 5.2 动作协议分散

当前很多行为同时散落在：

- 节点输出 action
- 前端手工处理 action
- `next_actions.py` 再补下一步建议

这会导致流程虽然能跑，但复用性不够好。

### 5.3 Hermes 还是偏后端服务，不是标准 Skill 层

`services/hermes_crawler_service.py` 已经具备：

- 危险操作过滤
- 搜索意图提取
- 时间 / 语种 / 学术参数提取
- 来源可靠性分级
- 调用日志

但它当前更偏后端服务能力，还没有完全收束成：

- Agent 内部可声明、可组合、可降级的外部检索 Skill

---

## 6. 建议拆分的第一批 Skill

当前最适合落地的不是很多 Skill，而是 4 类核心场景 Skill。

## 6.1 `search_collect_skill`

负责：

- 资料检索
- 本地 / 外部搜索结果整理
- 文章勾选
- 收藏入知识库

对应现有能力：

- `search_agent.py`
- `search_tools.py`
- 部分 `kb_tools.py`

## 6.2 `kb_read_skill`

负责：

- 精读知识库
- 总结核心观点
- 提取争议点
- 文章比较
- 主题扩展

对应现有能力：

- `kb_agent.py`
- `kb_grounded_chat_agent.py`
- `kb_tools.py`

## 6.3 `analysis_plan_skill`

负责：

- 推荐分析算法
- 返回推荐参数
- 生成分析确认卡
- 衔接分析任务创建

对应现有能力：

- `analyze_agent.py`
- `analysis_tools.py`
- `analysis_task_manager.py`

## 6.4 `report_generate_skill`

负责：

- 报告生成准备
- 报告证据衔接
- 工作台确认卡
- 跳转报告页或直接生成

对应现有能力：

- `report_agent.py`
- `report_tools.py`
- `report_service.py`

---

## 7. Hermes 在 Skill 编排中的定位

Hermes 最适合的定位不是“单纯爬虫接口”，而是：

- 外部资料检索增强层
- 外部文章抓取执行层
- 来源可用性与失败状态反馈层

建议后续抽成三类外部 Skill：

### `external_search_skill`

负责：

- 外部新闻 / 文献搜索
- 时间、语种、数量、学术意图参数提取
- 来源可靠性标记

### `article_fetch_skill`

负责：

- 正文抓取
- 图片提取
- 抓取失败降级
- 原文链接保底返回

### `source_monitor_skill`

负责：

- 心跳状态检测
- 抓取成功率波动监控
- 异常来源标记
- 管理员监控面板联动

Hermes 在当前项目里的真正价值，不是替代本地搜索，而是：

- 补齐平台对外部资料的覆盖
- 处理国内外复杂页面与部分反爬场景
- 通过持续调整来源和策略增强外部数据获取能力

---

## 8. 建议的落地结构

建议在现有 `backend/agent/` 下增加一层轻量 Skill 注册结构：

```text
backend/agent/
├── skills/
│   ├── __init__.py
│   ├── registry.py
│   ├── search_collect_skill.py
│   ├── kb_read_skill.py
│   ├── analysis_plan_skill.py
│   ├── report_generate_skill.py
│   └── external_search_skill.py
```

第一阶段不建议马上把所有逻辑全部迁进去，更稳的做法是：

1. 先把 Skill 元数据建起来
2. Skill 仍然调用现有节点 / tools
3. 等协议稳定后，再逐步把流程逻辑下沉

---

## 9. 实施建议

### P0

- 补 Skill 注册层 `registry.py`
- 标准化 `context_payload` 协议
- 明确 4 类核心 Skill 的输入输出

### P1

- 将 `home_workflow_agent` 抽成 Skill Chain
- 统一卡片输出协议
- 统一 confirm / action 跳转协议

### P2

- 把 Hermes 升级为外部检索 Skill 层
- 增加来源失败标签与抓取降级标签
- 打通 Hermes 心跳监控与管理后台

---

## 10. 一句话总结

知砚 Agent 下一步最合适的方向，是在现有 LangGraph 节点、结构化上下文和阶段卡片基础上，抽象出可复用的场景 Skill 层，并把 Hermes 进一步升级成外部检索增强 Skill，从而让多步骤任务真正具备稳定执行与持续复用的能力。
