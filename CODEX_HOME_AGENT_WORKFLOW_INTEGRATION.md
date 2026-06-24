# 知砚 Agent 首页工作流整合执行指南

> 本文档供 Codex 执行，完整描述首页 Agent 与知识库精读、数据分析、报告生成的整合修改方案。
> 项目路径：`/Users/LYQ/Desktop/大三资料/李宇耀老师项目/搭建知砚agent/zhiyan-agent/`

---

## 一、修改目标

1. **首页 Agent 升级为研究工作流入口**：不只做单次搜索，而是支持“找资料 → 收藏到知识库 → 精读 → 推荐分析 → 生成报告”的连续链路
2. **保留页面独立使用能力**：知识库页、分析页、报告页继续使用 `ContextAgentDrawer`，不改原页面主流程
3. **补齐知识库精读深度**：从“摘要型精读”升级为“文章级解释 / 多文对比 / 主题扩展 / 证据抽取”
4. **补齐分析规划能力**：从“静态算法推荐”升级为“结合研究问题、材料规模、数据结构的算法与参数建议”
5. **统一报告生成链路**：首页 Agent 负责组织参数和跳转，报告页负责流式生成、历史保存、编辑、导出
6. **输出结构化阶段卡片**：首页 Agent 需要返回阶段结果、下一步建议和可执行动作，而不是只返回一段说明文本

---

## 二、整体设计原则

### 2.1 产品结构不改

保留现有结构：

- 首页：总入口
- 知识库页：精读与整理
- 数据分析页：配置与执行
- 报告页：流式写作与编辑

本次修改不新增独立页面，不替换现有导航结构。

### 2.2 首页做“编排”，页面做“深做”

- 首页 Agent：识别复合任务、拆分步骤、组织下一步动作
- 知识库页 Agent：围绕当前知识库做深度精读
- 分析页 Agent：围绕当前知识库和算法做推荐与解释
- 报告页 Agent：围绕当前报告上下文做大纲、改写、补证据

### 2.3 优先复用现有能力

优先复用：

- `backend/agent/graph.py`
- `backend/agent/state.py`
- `backend/agent/nodes/*.py`
- `backend/agent/tools/*.py`
- `frontend/src/components/Agent/*.vue`
- `frontend/src/views/MainContent/DataReport.vue`

不另起一套平行的 agent 接口和页面。

---

## 三、现状问题总结

### 3.1 首页 Agent 只有单节点分流，没有多步编排

当前流程是：

- `intent_router`
- 路由到 `search_agent / kb_agent / analyze_agent / report_agent`
- 最后 `next_actions`

问题：

- 用户一句话里如果同时包含检索、精读、分析、报告需求，当前只能落到其中一个节点
- 首页无法保存“已经完成到哪一步”

### 3.2 知识库精读能力不够细

当前 `kb_agent` 基本只支持：

- 列知识库
- 创建知识库
- 收藏文章
- 知识库级摘要

缺少：

- 解释某篇文章
- 比较几篇文章
- 根据问题抽证据
- 基于知识库找相关主题文章

### 3.3 分析推荐还是静态模板

当前 `analyze_agent` 基本是：

- 没指定算法：给固定推荐
- 指定算法：确认执行

缺少：

- 结合材料规模给参数建议
- 结合研究问题解释为什么选这个算法
- 对“多算法联合分析”给出统一入口

### 3.4 首页 Agent 的报告能力和报告页是两套链路

当前：

- 报告页支持 SSE 流式生成、历史记录、编辑
- Agent 侧 `generate_report` 走同步确认式生成

问题：

- 体验不一致
- 首页无法复用报告页的成熟能力

---

## 四、修改文件清单

| # | 文件路径 | 修改类型 | 说明 |
|---|---------|----------|------|
| 1 | `backend/agent/state.py` | 修改 | 新增首页工作流编排状态字段 |
| 2 | `backend/agent/nodes/intent_router.py` | 修改 | 细化首页复合任务识别参数 |
| 3 | `backend/agent/graph.py` | 修改 | 增加首页编排节点 |
| 4 | `backend/agent/nodes/home_workflow_agent.py` | 新增 | 首页工作流编排节点 |
| 5 | `backend/agent/nodes/kb_agent.py` | 重写 | 增加文章级精读、主题扩展、证据抽取子流程 |
| 6 | `backend/agent/nodes/analyze_agent.py` | 重写 | 增加分析规划与参数建议 |
| 7 | `backend/agent/nodes/report_agent.py` | 修改 | 首页报告任务改为参数组织与跳转提示 |
| 8 | `backend/agent/tools/kb_tools.py` | 修改 | 新增文章读取、文章对比、知识库问答、主题扩展工具 |
| 9 | `backend/agent/tools/analysis_tools.py` | 修改 | 新增分析规划工具、综合分析建议工具 |
|10 | `backend/agent/api.py` | 修改 | 支持首页工作流卡片和报告页接管参数 |
|11 | `backend/agent/nodes/next_actions.py` | 修改 | 支持阶段性推荐动作输出 |
|12 | `frontend/src/api/agent.ts` | 修改 | 扩展返回结构类型定义 |
|13 | `frontend/src/components/Agent/AgentResultCard.vue` | 重写 | 支持阶段卡、工作流卡、报告接管卡、分析规划卡 |
|14 | `frontend/src/components/Agent/HomeAgentPanel.vue` | 修改 | 处理首页工作流动作、跳转与状态展示 |
|15 | `frontend/src/components/Agent/ContextAgentDrawer.vue` | 修改 | 同步支持新的卡片和动作 |
|16 | `frontend/src/views/MainContent/DataReport.vue` | 修改 | 支持接收首页 Agent 传入的报告参数并自动填充 |
|17 | `frontend/src/views/MainContent/KnowledgeBaseContent.vue` | 小改 | 传递更多上下文给知识库精读助手 |
|18 | `frontend/src/views/MainContent/DataAnalyse.vue` | 小改 | 传递更多上下文给分析助手 |

---

## 五、目标交互流程

### 5.1 首页单独使用模式

适合用户只做某一步：

- “帮我总结我的知识库”
- “推荐适合这批文本的分析方法”
- “基于已有材料生成报告提纲”

此时：

- 仍然走单节点
- 但输出卡片结构要更强

### 5.2 首页编排模式

适合复合任务：

- “帮我找近一年中美贸易摩擦文章，整理争议点并推荐分析方法”
- “基于知识库找相关主题材料，再给我一份报告提纲”

此时首页流程应变成：

1. 识别是否为复合任务
2. 生成 `workflow_plan`
3. 执行当前第一步
4. 返回阶段结果卡
5. 用户点击下一步动作，继续推进

示例链路：

```text
用户输入
  ↓
intent_router 判断：home_workflow
  ↓
home_workflow_agent 产出步骤计划
  ↓
执行搜索 / 知识库精读 / 分析规划中的第一步
  ↓
返回：
- 阶段说明
- 当前结果
- 下一步可执行动作
```

---

## 六、后端详细修改方案

### 6.1 `backend/agent/state.py` — 扩展工作流状态

在 `AgentState` 中新增以下字段：

```python
# ===== 首页工作流编排 =====
workflow_mode: Optional[str]  # "single" | "multi_step"
workflow_plan: Optional[List[Dict[str, Any]]]  # 阶段计划
workflow_step: Optional[str]  # 当前阶段，如 "search" | "kb_read" | "analysis_plan" | "report_handoff"
workflow_context: Optional[Dict[str, Any]]  # 首页阶段间共享上下文

# ===== 知识库精读细化 =====
knowledge_sub_intent: Optional[str]  # "list" | "read" | "article_explain" | "compare" | "topic_expand" | "collect"
knowledge_article_ids: Optional[List[int]]
knowledge_question: Optional[str]
knowledge_evidence: Optional[List[Dict[str, Any]]]

# ===== 分析规划 =====
analysis_mode: Optional[str]  # "plan" | "run" | "overview"
analysis_candidates: Optional[List[Dict[str, Any]]]
analysis_handoff: Optional[Dict[str, Any]]

# ===== 报告接管 =====
report_handoff: Optional[Dict[str, Any]]
```

同时在 `create_initial_state()` 中补默认值。

目的：

- 首页 Agent 需要记住步骤
- 知识库精读需要区分不同子任务
- 报告页跳转需要统一传参

---

### 6.2 `backend/agent/nodes/intent_router.py` — 细化首页复合任务识别

当前意图只有：

- `search`
- `analyze`
- `knowledge_base`
- `report`
- `general`

需要增加一个逻辑：

- 当 `page_context == "home"` 且用户语义中同时出现两个及以上目标时，返回 `general` 但在 `params` 里打上 `workflow_mode = "multi_step"`
- 或直接新增内部意图：`home_workflow`

建议做法：

- 不暴露新的顶层公共意图类型给前端
- 在 `params` 中补：

```json
{
  "workflow_mode": "multi_step",
  "steps": ["search", "knowledge_base", "analyze"]
}
```

识别规则建议：

- 同时出现“找/搜索/检索” + “总结/精读/争议点”
- 同时出现“搜索/知识库” + “分析/算法”
- 同时出现“分析/知识库” + “报告/提纲/综述”

并在更新状态时写入：

- `workflow_mode`
- `workflow_plan`

---

### 6.3 `backend/agent/graph.py` — 新增首页编排节点

新增节点：

- `home_workflow_agent`

修改路由逻辑：

- 如果 `page_context == "home"` 且 `workflow_mode == "multi_step"`，优先路由到 `home_workflow_agent`
- 否则按原有单节点路由

推荐图结构：

```python
graph.add_node("home_workflow_agent", home_workflow_agent)
```

在 `route_by_intent()` 中增加判断：

```python
if state.get("page_context") == "home" and state.get("workflow_mode") == "multi_step":
    return "home_workflow_agent"
```

---

### 6.4 `backend/agent/nodes/home_workflow_agent.py` — 新增首页工作流编排节点

新增文件，职责是：

1. 读取 `workflow_plan`
2. 判断当前该执行哪一步
3. 调用对应工具逻辑
4. 构建阶段卡片
5. 给出下一步动作

建议支持的阶段：

- `search`
- `collect`
- `kb_read`
- `topic_expand`
- `analysis_plan`
- `report_handoff`

返回结构示例：

```python
{
    **state,
    "workflow_step": "search",
    "cards": [
        {
            "type": "workflow_stage",
            "title": "阶段 1：资料检索完成",
            "summary": "已找到 10 篇本地文章和 3 篇外部补充材料",
            "stage": "search",
            "completed": True,
            "next_stage": "collect",
            "actions": [
                {"label": "收藏选中文章到知识库", "action": "collect_articles"},
                {"label": "直接精读这些材料", "action": "workflow_continue", "payload": {"next_stage": "kb_read"}}
            ]
        }
    ]
}
```

注意：

- 不要求 `home_workflow_agent` 真正递归调用 LangGraph 节点
- 第一版可以直接复用工具层函数
- 重点是先把状态编排和结果卡片做出来

---

### 6.5 `backend/agent/tools/kb_tools.py` — 新增精读工具

在现有基础上新增以下函数：

#### 函数 1：`get_kb_articles_for_reading(kb_id, article_ids=None, limit=10)`

作用：

- 从知识库中读取文章标题、内容摘要、来源
- 支持指定文章 ID 列表

返回：

```python
[
  {
    "item_id": 1,
    "title": "...",
    "content": "...",
    "source_title": "...",
    "source_publisher": "..."
  }
]
```

#### 函数 2：`explain_kb_articles(kb_id, question, article_ids=None)`

作用：

- 围绕用户问题解释一篇或多篇文章
- 输出：
  - 核心观点
  - 论证方式
  - 关键证据
  - 争议点

#### 函数 3：`compare_kb_articles(kb_id, article_ids, question=None)`

作用：

- 对多篇文章做观点对比

输出建议：

```json
{
  "common_points": [],
  "differences": [],
  "controversies": [],
  "evidence": []
}
```

#### 函数 4：`expand_kb_topic(kb_id, query)`

作用：

- 先从知识库内部找相关材料
- 再用 `search_tools.hybrid_search` 补外部材料
- 返回本地与外部结果分组

#### 函数 5：`rag_answer_for_kb(kb_id, question, article_ids=None)`

作用：

- 基于知识库内容做问题式回答
- 如果有 RAG 条件则优先召回证据段

说明：

- 第一版可以不直接深度接入现有 `RAGService` 查询接口
- 先用知识库文章内容 + LLM 生成证据化回答
- 后续再升级成精确段落召回

---

### 6.6 `backend/agent/nodes/kb_agent.py` — 重写为细分子意图

当前 `kb_agent` 的子意图太粗，建议重构成：

- `list`
- `read`
- `article_explain`
- `compare`
- `topic_expand`
- `collect`
- `create`

推荐判断规则：

- 包含“解释/解读/怎么看/是什么意思” → `article_explain`
- 包含“比较/对比/异同/分歧” → `compare`
- 包含“相关主题/延伸/补充/再找” → `topic_expand`
- 包含“精读/总结/争议点/核心观点” → `read`
- 包含“收藏” → `collect`

重写后的输出结构应包含：

- 知识库精读卡 `kb_reading`
- 文章对比卡 `kb_compare`
- 证据卡 `kb_evidence`
- 主题扩展卡 `kb_topic_expand`

每类卡片都应带动作：

- `run_analysis`
- `generate_report_handoff`
- `workflow_continue`

---

### 6.7 `backend/agent/tools/analysis_tools.py` — 增加分析规划工具

当前 `get_algorithm_recommendations()` 太静态，需要新增：

#### 函数 1：`plan_analysis_for_kb(kb_id, research_goal=None)`

作用：

- 读取知识库文章数量
- 判断是否存在结构化字段或已有分析结果
- 输出适合的算法、理由、推荐参数

返回结构建议：

```python
{
    "recommended_mode": "overview",
    "algorithms": [
        {
            "key": "kmeans",
            "name": "K-Means 聚类",
            "reason": "适合先做主题摸底",
            "params": {"k_value": 6}
        },
        {
            "key": "sentiment",
            "name": "情感分析",
            "reason": "适合分析立场与倾向",
            "params": {}
        }
    ]
}
```

#### 函数 2：`build_overview_analysis_payload(kb_id, recommendations)`

作用：

- 把多算法建议整理成一个综合分析入口

输出：

- 推荐联合分析的算法列表
- 默认参数
- 前端确认文案

---

### 6.8 `backend/agent/nodes/analyze_agent.py` — 改成“规划 + 执行”

重构逻辑：

#### 情况 A：用户在问“适合什么分析”

输出：

- `analysis_planning` 卡片
- 推荐算法
- 推荐参数
- 为什么适合
- “一键开始综合分析”

#### 情况 B：用户明确要执行某个算法

输出：

- 保留当前确认执行逻辑
- 但要把参数一起带上

#### 情况 C：用户说“多个算法都做”

输出：

- 综合分析卡
- 默认联合 `kmeans + sentiment + network`

返回卡示例：

```python
{
    "type": "analysis_planning",
    "title": "分析方案建议",
    "recommended_mode": "overview",
    "algorithms": [...],
    "actions": [
        {
            "label": "启动综合分析",
            "action": "run_analysis",
            "payload": {
                "analysis_type": "overview",
                "algorithms": ["kmeans", "sentiment", "network"],
                "knowledge_base_id": kb_id
            }
        }
    ]
}
```

---

### 6.9 `backend/agent/nodes/report_agent.py` — 改成报告接管而不是首页直接生成整篇

首页 Agent 中的报告节点，建议区分两种情况：

#### 情况 A：在报告页上下文中

- 保持现有逻辑
- 可继续用确认式报告动作

#### 情况 B：在首页上下文中

- 不直接同步生成整篇报告
- 返回“报告任务准备完成”卡
- 带好：
  - `knowledge_base_id`
  - `analysis_goal`
  - `analysis_result_preview_ids`
  - 可选 `suggested_title`

卡片动作：

- `open_report_builder`

前端收到后跳转到报告页，并自动填充参数。

---

### 6.10 `backend/agent/api.py` — 扩展返回结构和确认动作

需要扩展 `AgentChatResponse` 支持：

```python
workflow_plan: Optional[List[Dict[str, Any]]]
workflow_step: Optional[str]
report_handoff: Optional[Dict[str, Any]]
analysis_handoff: Optional[Dict[str, Any]]
```

并在 `/confirm` 中支持新动作：

- `open_report_builder`
- `workflow_continue`

注意：

- `open_report_builder` 不一定需要后端执行任何重操作
- 可以直接返回带 `report_handoff` 的响应，让前端跳转

---

### 6.11 `backend/agent/nodes/next_actions.py` — 支持阶段化建议

当前如果 `next_actions.py` 只是补推荐语句，需要扩展成：

- 如果已有 `workflow_step`，就输出与当前阶段匹配的推荐动作
- 不要覆盖前面节点生成的结构化卡片

规则：

- 首页编排模式下优先保留 `workflow_stage` 卡
- 页面助手模式下优先保留业务卡

---

## 七、前端详细修改方案

### 7.1 `frontend/src/api/agent.ts` — 扩展类型定义

新增响应字段：

```ts
workflow_plan?: Record<string, any>[]
workflow_step?: string
report_handoff?: Record<string, any>
analysis_handoff?: Record<string, any>
```

并扩展 `AgentAction` 支持：

- `workflow_continue`
- `open_report_builder`
- `open_analysis_builder`

---

### 7.2 `frontend/src/components/Agent/AgentResultCard.vue` — 支持新卡片类型

新增卡片类型渲染：

- `workflow_stage`
- `analysis_planning`
- `kb_compare`
- `kb_topic_expand`
- `report_handoff`

推荐展示方式：

#### `workflow_stage`

- 标题：阶段名称
- 摘要：当前已完成什么
- 展示下一步标签
- 下方按钮执行动作

#### `analysis_planning`

- 列出算法名
- 每个算法显示：
  - 推荐理由
  - 默认参数
- 下面放“一键开始综合分析”

#### `report_handoff`

- 展示知识库、目标、证据数
- 提供“去报告页继续生成”

注意：

- 不使用 Markdown 渲染
- 继续保持纯文本和结构卡混合展示

---

### 7.3 `frontend/src/components/Agent/HomeAgentPanel.vue` — 支持首页编排动作

需要新增动作处理：

#### 动作 1：`workflow_continue`

- 把当前 `conversation_id` 保留
- 将 `next_stage` 作为下一条 agent 请求的 `context_payload`
- 自动继续下一阶段，或提示用户确认继续

#### 动作 2：`open_report_builder`

- 跳转到报告页
- 带 query 或 store 状态：
  - `knowledge_base_id`
  - `analysis_goal`
  - `analysis_result_preview_ids`

#### 动作 3：`open_analysis_builder`

- 跳转到分析页
- 带：
  - `knowledge_base_id`
  - `algorithms`
  - `recommended_params`

此外：

- 首页结果区应允许展示阶段卡片序列
- 首页确认弹窗继续沿用现有 `AgentConfirmDialog`

---

### 7.4 `frontend/src/components/Agent/ContextAgentDrawer.vue` — 同步支持新卡片

上下文助手与首页共享大部分动作处理逻辑。

需要同步支持：

- `open_report_builder`
- `open_analysis_builder`
- 新卡片类型

但注意：

- `workflow_continue` 只在首页上下文里启用
- 在页面抽屉中尽量保持单任务风格

---

### 7.5 `frontend/src/views/MainContent/DataReport.vue` — 支持首页接管

目标：

- 当首页 Agent 准备好报告参数后，跳到报告页自动填充

建议实现：

1. 从 `route.query` 或临时 store 读取：
   - `knowledge_base_id`
   - `analysis_goal`
   - `analysis_result_preview_ids`
2. 自动填充：
   - `dataset`
   - `goal`
   - `evidenceList` 中对应证据选中状态
3. 如参数完整，可给一个按钮：
   - “继续生成报告”

不要在路由进入时自动直接开跑，避免用户没有确认就消耗资源。

---

### 7.6 `frontend/src/views/MainContent/KnowledgeBaseContent.vue` — 传更多上下文

当前已传：

- `knowledge_base_id`
- `knowledge_base_name`

建议再补：

- 当前选中文章 ID 列表
- 当前列表中文章标题列表

这样知识库精读助手才能直接回答：

- “解释我勾选的这几篇文章”
- “比较选中的文章”

---

### 7.7 `frontend/src/views/MainContent/DataAnalyse.vue` — 传更多上下文

建议补：

- 当前选中的知识库 ID
- 当前研究目标
- 当前算法选择

这样分析页助手能更准确给建议。

---

## 八、实施顺序建议

### 阶段 1：先补首页编排骨架

目标：

- 新增 `workflow_mode`
- 新增 `home_workflow_agent`
- 首页能返回阶段卡片

这一阶段先不追求知识库精读极深，只要能把步骤串起来。

### 阶段 2：升级知识库精读

目标：

- 增加文章级解释
- 增加多文对比
- 增加主题扩展

### 阶段 3：升级分析规划

目标：

- 支持参数建议
- 支持综合分析入口

### 阶段 4：统一报告接管

目标：

- 首页 Agent 不再自己同步生成整篇报告
- 报告页接收参数并流式生成

---

## 九、测试方案

### 9.1 后端测试场景

#### 场景 1：首页单任务搜索

输入：

- “帮我找关于中美贸易摩擦的文章”

预期：

- 仍走搜索节点
- 返回搜索结果卡

#### 场景 2：首页复合任务

输入：

- “帮我找中美贸易摩擦近一年文章，整理争议点，并推荐分析方法”

预期：

- 进入首页编排模式
- 返回 `workflow_stage` 卡
- 含搜索结果和下一步动作

#### 场景 3：知识库文章解释

输入：

- 在知识库页发“解释这几篇文章的核心观点”

预期：

- `kb_agent` 进入 `article_explain`
- 返回核心观点与证据卡

#### 场景 4：知识库主题扩展

输入：

- “基于这个知识库找相关主题的补充文章”

预期：

- 本地知识库结果 + 外部补充结果

#### 场景 5：分析规划

输入：

- “这批材料适合做什么分析”

预期：

- 返回分析规划卡
- 有算法理由和默认参数

#### 场景 6：首页发起报告

输入：

- “基于这些材料给我生成研究报告提纲”

预期：

- 返回报告接管卡
- 带跳转参数

### 9.2 前端测试场景

#### 首页

- 阶段卡能正确显示
- 选中文章后能触发收藏动作
- 报告接管按钮能正确跳转
- 分析接管按钮能正确跳转

#### 知识库页

- 选中文章后，Agent 能围绕所选文章回答

#### 报告页

- 从首页跳入时能自动填充知识库和目标
- 用户手动确认后仍能正常流式生成

---

## 十、验收标准

满足以下条件即可认为本次整合完成：

1. 首页 Agent 能识别至少 3 类复合任务
2. 首页 Agent 能返回阶段化工作流卡片
3. 知识库精读支持文章级解释和多文对比
4. 分析助手支持算法理由和默认参数建议
5. 首页 Agent 发起报告时，能跳转到报告页并自动带入参数
6. 原有单任务能力不回退：
   - 搜索还能用
   - 收藏还能用
   - 分析确认还能用
   - 报告页流式生成还能用

---

## 十一、实现注意事项

1. 不要在首页直接复制一整套报告流式生成逻辑
2. 不要破坏 `ContextAgentDrawer` 的轻量使用方式
3. 不要在前端引入新的全局复杂状态管理，优先用现有 `conversation_id + context_payload + route.query`
4. 不要让首页编排节点变成超大杂糅模块，尽量把业务能力放回 `tools`
5. 新卡片类型要优先保证结构清晰，不要重新退回长段落回答

---

## 十二、推荐先看的代码

后端：

- `backend/agent/graph.py`
- `backend/agent/state.py`
- `backend/agent/api.py`
- `backend/agent/nodes/intent_router.py`
- `backend/agent/nodes/search_agent.py`
- `backend/agent/nodes/kb_agent.py`
- `backend/agent/nodes/analyze_agent.py`
- `backend/agent/nodes/report_agent.py`
- `backend/agent/tools/search_tools.py`
- `backend/agent/tools/kb_tools.py`
- `backend/agent/tools/analysis_tools.py`
- `backend/agent/tools/report_tools.py`

前端：

- `frontend/src/api/agent.ts`
- `frontend/src/components/Agent/HomeAgentPanel.vue`
- `frontend/src/components/Agent/ContextAgentDrawer.vue`
- `frontend/src/components/Agent/AgentResultCard.vue`
- `frontend/src/views/MainContent/KnowledgeBaseContent.vue`
- `frontend/src/views/MainContent/DataAnalyse.vue`
- `frontend/src/views/MainContent/DataReport.vue`

---

## 十三、推荐的实际开发顺序

Codex 执行时，建议按这个顺序提交改动：

1. 改 `state.py`、`intent_router.py`、`graph.py`
2. 新增 `home_workflow_agent.py`
3. 扩展 `kb_tools.py` 和 `kb_agent.py`
4. 扩展 `analysis_tools.py` 和 `analyze_agent.py`
5. 改 `report_agent.py` 和 `api.py`
6. 改 `agent.ts`、`AgentResultCard.vue`
7. 改 `HomeAgentPanel.vue`、`ContextAgentDrawer.vue`
8. 最后接 `DataReport.vue` 的参数接管

这样风险最低，也最方便逐步验证。
