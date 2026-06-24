# 知砚 Agent 搜索流程升级指南

> 本文档供 Codex 执行，完整描述首页 Agent 搜索流程的修改方案。
> 项目路径：`/Users/LYQ/Desktop/大三资料/李宇耀老师项目/搭建知砚agent/zhiyan-agent/`

---

## 一、修改目标

1. **搜索增强**：接入 Tavily Search API，作为外部搜索引擎，补充本地 Whoosh 搜不到的文章（特别是国外 news）
2. **输出格式**：LLM 回复不再显示 `###` 等 Markdown 标记，改为纯文本段落
3. **搜索流程完善**：本地搜索优先 → 无结果时自动扩展到 Tavily → 中英文分类 → 翻译/收藏引导

---

## 二、修改文件清单

| # | 文件路径 | 修改类型 | 说明 |
|---|---------|----------|------|
| 1 | `backend/config/config.py` | 修改 | 新增 TAVILY_API_KEY 配置 |
| 2 | `backend/agent/tools/search_tools.py` | 重写 | 新增 Tavily 搜索函数 + 混合搜索逻辑 |
| 3 | `backend/agent/nodes/search_agent.py` | 重写 | 完整搜索流程：本地→外部→中英文分类→引导 |
| 4 | `backend/agent/state.py` | 修改 | 新增搜索相关状态字段 |
| 5 | `backend/agent/nodes/next_actions.py` | 修改 | 去掉 Markdown `###`，改为纯文本推荐 |
| 6 | `backend/agent/nodes/intent_router.py` | 小改 | search 意图增加 `search_scope` 参数 |
| 7 | `frontend/src/components/Agent/AgentResultCard.vue` | 修改 | Markdown→纯文本渲染 + 交互按钮 |

---

## 三、详细修改方案

### 3.1 `backend/config/config.py` — 新增 Tavily 配置

在文件末尾追加：

```python
# Tavily Search API 配置
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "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")
```

---

### 3.2 `backend/agent/tools/search_tools.py` — 重写

在保留原有 Whoosh 函数的基础上，新增：

#### 新增函数 1：`search_external(query, topic, max_results)`

```python
async def search_external(
    query: str,
    topic: str = "news",
    max_results: int = 5,
    time_range: str = "month",
    include_domains: Optional[List[str]] = None,
    exclude_domains: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    使用 Tavily Search API 搜索外部文章
    
    Args:
        query: 搜索关键词
        topic: 搜索主题 ("general" | "news")
        max_results: 最大返回数量
        time_range: 时间范围 ("day" | "week" | "month" | "year")
        include_domains: 限定搜索域名列表
        exclude_domains: 排除域名列表
    
    Returns:
        外部搜索结果列表
    """
    import httpx
    from config.config import TAVILY_API_KEY
    
    try:
        payload = {
            "api_key": TAVILY_API_KEY,
            "query": query,
            "search_depth": "advanced",
            "topic": topic,
            "max_results": max_results,
            "include_answer": False,
            "include_raw_content": False,
        }
        if time_range:
            payload["days"] = {"day": 1, "week": 7, "month": 30, "year": 365}.get(time_range, 30)
        if include_domains:
            payload["include_domains"] = include_domains
        if exclude_domains:
            payload["exclude_domains"] = exclude_domains
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post("https://api.tavily.com/search", json=payload)
            resp.raise_for_status()
            data = resp.json()
        
        results = []
        for item in data.get("results", []):
            results.append({
                "id": None,  # 外部文章无本地ID
                "title": item.get("title", ""),
                "summary": item.get("content", "")[:200],
                "url": item.get("url", ""),
                "publishDate": item.get("published_date", ""),
                "publisher": item.get("raw_content", "")[:50] if item.get("raw_content") else "",
                "source": "external",
                "language": _detect_language(item.get("title", "") + item.get("content", "")),
            })
        
        logger.info(f"Tavily搜索 '{query}' 返回 {len(results)} 条结果")
        return results
    
    except Exception as e:
        logger.error(f"Tavily搜索失败: {e}")
        return []


def _detect_language(text: str) -> str:
    """简单检测文本语言：中文返回 'zh'，英文返回 'en'"""
    import re
    chinese_chars = re.findall(r'[\u4e00-\u9fff]', text)
    total_chars = len(re.findall(r'\w', text)) + len(chinese_chars)
    if total_chars == 0:
        return "unknown"
    return "zh" if len(chinese_chars) / total_chars > 0.3 else "en"
```

#### 新增函数 2：`hybrid_search(query, local_limit, external_limit)`

```python
async def hybrid_search(
    query: str,
    local_limit: int = 10,
    external_limit: int = 5,
    topic: str = "news",
) -> Dict[str, Any]:
    """
    混合搜索：先搜本地 Whoosh，再搜外部 Tavily
    
    Returns:
        {
            "local_results": [...],
            "external_results": [...],
            "total_count": int,
            "has_local": bool,
            "has_external": bool,
        }
    """
    # 1. 本地搜索
    local_results = await search_articles(query, limit=local_limit, with_details=True)
    
    # 2. 外部搜索（无论本地是否有结果都搜，让用户有更多选择）
    external_results = await search_external(query, topic=topic, max_results=external_limit)
    
    return {
        "local_results": local_results,
        "external_results": external_results,
        "total_count": len(local_results) + len(external_results),
        "has_local": len(local_results) > 0,
        "has_external": len(external_results) > 0,
    }
```

#### 保留原有函数

`search_articles`、`get_search_suggestions`、`build_search_index`、`get_hot_articles`、`increment_view_count` 保持不变。

---

### 3.3 `backend/agent/state.py` — 新增状态字段

在 `AgentState` 类中搜索相关区域（约第 25-27 行）新增：

```python
# ===== 搜索相关 =====
search_query: Optional[str]
search_results: Optional[List[Dict]]  # 搜索到的文章列表
selected_article_ids: Optional[List[int]]  # 用户选中的文章
search_scope: Optional[str]          # "local" | "external" | "hybrid" — 搜索范围
local_results: Optional[List[Dict]]  # 本地搜索结果
external_results: Optional[List[Dict]]  # 外部搜索结果
articles_by_language: Optional[Dict[str, List[Dict]]]  # 按语言分组 {"zh": [...], "en": [...]}
```

同时在 `create_initial_state` 函数中为新增字段添加默认值：

```python
"search_scope": None,
"local_results": None,
"external_results": None,
"articles_by_language": None,
```

---

### 3.4 `backend/agent/nodes/search_agent.py` — 完整重写

这是核心修改。完整流程：

```
用户输入
    │
    ▼
① 提取搜索关键词（从 messages 或 search_query）
    │
    ▼
② 调用 hybrid_search(本地 + 外部)
    │
    ├── 全部为空 → 建议换关键词 / 检查拼写
    │
    └── 有结果 → ③ LLM 判断中英文分组
         │
         ▼
    ④ 构建回复（纯文本，不带 Markdown 标记）
         - 本地文章列表（标记为"本地收录"）
         - 外部文章列表（标记为"网络搜索"）
         - 英文文章带翻译提示
         - 推荐操作：收藏到知识库 / 翻译 / 提问
         │
         ▼
    ⑤ 返回状态（含 cards、recommended_actions）
```

完整代码：

```python
"""
文献检索节点 - Search Agent
支持本地 Whoosh + 外部 Tavily 混合搜索
"""

import logging
import re
from langchain_core.messages import AIMessage
from ..state import AgentState
from ..tools.search_tools import search_articles, get_hot_articles, hybrid_search

logger = logging.getLogger(__name__)


def _detect_language(text: str) -> str:
    """检测文本语言"""
    chinese_chars = re.findall(r'[\u4e00-\u9fff]', text)
    total = len(re.findall(r'\w', text)) + len(chinese_chars)
    if total == 0:
        return "unknown"
    return "zh" if len(chinese_chars) / total > 0.3 else "en"


def _group_by_language(results: list) -> dict:
    """按语言分组文章"""
    groups = {"zh": [], "en": []}
    for r in results:
        text = r.get("title", "") + " " + r.get("summary", "")
        lang = _detect_language(text)
        if lang in groups:
            groups[lang].append(r)
        else:
            groups["en"].append(r)  # 默认归为英文
    return groups


def _build_result_text(
    query: str,
    local_results: list,
    external_results: list,
) -> str:
    """
    构建回复文本（纯文本格式，不使用 Markdown 标记）
    """
    total = len(local_results) + len(external_results)
    
    if total == 0:
        return (
            f"没有找到与「{query}」相关的文章。\n\n"
            f"你可以尝试：\n"
            f"- 换一个关键词或主题\n"
            f"- 检查输入内容是否有拼写错误\n"
            f"- 用更宽泛的关键词搜索"
        )
    
    lines = [f"共找到 {total} 篇相关文章："]
    
    # 本地文章
    if local_results:
        lines.append("")
        lines.append("【本地收录】")
        for i, r in enumerate(local_results, 1):
            title = r.get("title", "未知标题")
            date = r.get("publishDate", "")
            source = r.get("publisher", "")
            summary = r.get("summary", "")
            lines.append(f"{i}. {title}")
            if source or date:
                lines.append(f"   来源: {source}  日期: {date}")
            if summary:
                lines.append(f"   摘要: {summary[:100]}")
            lines.append("")
    
    # 外部文章
    if external_results:
        lines.append("【网络搜索】")
        offset = len(local_results)
        for i, r in enumerate(external_results, offset + 1):
            title = r.get("title", "未知标题")
            url = r.get("url", "")
            summary = r.get("summary", "")
            lang = r.get("language", "unknown")
            lang_tag = " [英文]" if lang == "en" else ""
            lines.append(f"{i}. {title}{lang_tag}")
            if url:
                lines.append(f"   链接: {url}")
            if summary:
                lines.append(f"   摘要: {summary[:100]}")
            lines.append("")
    
    # 引导文字
    has_english = any(r.get("language") == "en" for r in external_results)
    
    lines.append("你可以：")
    lines.append("- 选择文章收藏到知识库")
    if has_english:
        lines.append("- 对英文文章进行翻译")
    lines.append("- 对某篇文章提问，我会帮你解读")
    lines.append("- 基于这些文章进行数据分析")
    
    return "\n".join(lines)


def _build_cards(
    query: str,
    local_results: list,
    external_results: list,
    kb_id,
) -> list:
    """构建前端卡片数据"""
    cards = []
    
    all_results = []
    
    # 本地结果卡片
    if local_results:
        local_cards = []
        for r in local_results:
            local_cards.append({
                "id": r.get("id"),
                "title": r.get("title", ""),
                "source": r.get("publisher", ""),
                "date": r.get("publishDate", ""),
                "abstract": r.get("summary", "")[:100] if r.get("summary") else "",
                "origin": "local",
            })
        all_results.extend(local_cards)
        cards.append({
            "type": "search_results",
            "title": f"本地收录 - {query}",
            "results": local_cards,
        })
    
    # 外部结果卡片
    if external_results:
        ext_cards = []
        for r in external_results:
            ext_cards.append({
                "id": None,
                "title": r.get("title", ""),
                "source": r.get("url", ""),
                "date": r.get("publishDate", ""),
                "abstract": r.get("summary", "")[:100] if r.get("summary") else "",
                "url": r.get("url", ""),
                "language": r.get("language", "unknown"),
                "origin": "external",
            })
        all_results.extend(ext_cards)
        cards.append({
            "type": "search_results",
            "title": f"网络搜索 - {query}",
            "results": ext_cards,
        })
    
    # 收藏按钮（需要有本地文章才有意义）
    local_ids = [r.get("id") for r in local_results if r.get("id") is not None]
    if local_ids:
        cards.append({
            "type": "search_actions",
            "title": "快捷操作",
            "actions": [
                {
                    "label": "收藏前3篇到知识库",
                    "action": "collect_articles",
                    "payload": {
                        "article_ids": local_ids[:3],
                        "knowledge_base_id": kb_id,
                    },
                },
                {
                    "label": "收藏全部本地文章",
                    "action": "collect_articles",
                    "payload": {
                        "article_ids": local_ids,
                        "knowledge_base_id": kb_id,
                    },
                },
            ],
        })
    
    return cards


async def search_agent(state: AgentState) -> AgentState:
    """
    文献检索 Agent（混合搜索版本）
    优先本地 Whoosh，同时查询外部 Tavily
    """
    # 获取搜索查询
    query = state.get("search_query")
    if not query:
        messages = state.get("messages", [])
        if messages:
            last_msg = messages[-1]
            query = last_msg.content if hasattr(last_msg, "content") else str(last_msg)
    
    if not query:
        return {
            **state,
            "messages": [AIMessage(content="请提供搜索关键词")],
        }
    
    # 获取知识库ID
    kb_id = state.get("knowledge_base_id") or (
        state.get("context_payload", {}).get("knowledge_base_id")
        if state.get("context_payload") else None
    )
    
    # 执行混合搜索
    logger.info(f"开始混合搜索: {query}")
    search_result = await hybrid_search(query, local_limit=10, external_limit=5)
    
    local_results = search_result["local_results"]
    external_results = search_result["external_results"]
    
    # 全部为空时的处理
    if not local_results and not external_results:
        hot_articles = await get_hot_articles(limit=5)
        
        recommend_text = (
            f"没有找到与「{query}」相关的文章。\n\n"
            f"建议你：\n"
            f"- 换一个关键词或主题\n"
            f"- 检查输入内容是否有拼写错误\n"
            f"- 用更宽泛的关键词搜索"
        )
        
        if hot_articles:
            recommend_text += "\n\n以下是当前热门文章，或许你感兴趣："
            for i, article in enumerate(hot_articles, 1):
                title = article.get("title", "")
                source = article.get("publisher", "")
                recommend_text += f"\n{i}. {title}（{source}）"
        
        hot_cards = [{
            "type": "hot_articles",
            "title": "热门文章推荐",
            "results": [{
                "id": a.get("id"),
                "title": a.get("title", ""),
                "source": a.get("publisher", ""),
                "date": a.get("publishDate", ""),
                "viewCount": a.get("viewCount", 0),
            } for a in hot_articles],
        }] if hot_articles else []
        
        return {
            **state,
            "search_results": hot_articles,
            "local_results": [],
            "external_results": [],
            "articles_by_language": None,
            "messages": [AIMessage(content=recommend_text)],
            "recommended_actions": ["尝试其他关键词", "查看热门文章"],
            "cards": hot_cards,
        }
    
    # 按语言分组
    all_results = local_results + external_results
    lang_groups = _group_by_language(all_results)
    
    # 构建回复文本（纯文本，无 Markdown）
    result_text = _build_result_text(query, local_results, external_results)
    
    # 构建卡片
    cards = _build_cards(query, local_results, external_results, kb_id)
    
    # 推荐操作
    recommended_actions = [
        "选择文章收藏到知识库",
        "对文章进行数据分析",
    ]
    if lang_groups.get("en"):
        recommended_actions.insert(1, "翻译英文文章")
    
    return {
        **state,
        "search_results": all_results,
        "local_results": local_results,
        "external_results": external_results,
        "articles_by_language": lang_groups,
        "messages": [AIMessage(content=result_text)],
        "recommended_actions": recommended_actions,
        "cards": cards,
    }
```

---

### 3.5 `backend/agent/nodes/next_actions.py` — 去掉 Markdown 标记

将第 72 行的：
```python
action_text = "### 推荐下一步\n\n"
```
改为：
```python
action_text = "推荐下一步：\n\n"
```

同时将编号列表的格式从 Markdown 列表保持为纯文本编号（当前已经是 `{i}. {action}` 格式，无需改动）。

---

### 3.6 `backend/agent/nodes/intent_router.py` — 小改

在 `INTENT_ROUTER_SYSTEM_PROMPT` 中 search 意图的 params 说明部分（约第 31 行），将：
```
- search: {"query": "搜索关键词"}
```
改为：
```
- search: {"query": "搜索关键词", "search_scope": "local|external|hybrid"}
```

这样 LLM 可以根据用户意图决定搜索范围（"帮我搜本地库"→local，"帮我找网上的文章"→external，默认 hybrid）。

---

### 3.7 `frontend/src/components/Agent/AgentResultCard.vue` — 渲染优化

找到渲染 `reply` 文本的部分，确保：

1. **不用 v-html 渲染 Markdown**，直接用 `{{ reply }}` 或 `<pre>` 纯文本显示
2. 如果当前使用了 markdown-it 或类似库，改为纯文本渲染
3. 保留卡片（cards）的结构化渲染

具体修改取决于当前模板实现，核心原则：reply 文本以 `<p>` 段落或 `<div>` 纯文本形式展示，不解析 `#`、`##`、`**` 等 Markdown 语法。

---

## 四、搜索流程图（完整链路）

```
用户在首页输入问题/关键词
        │
        ▼
  intent_router (Qwen LLM)
  识别意图 = search
  提取 search_scope
        │
        ▼
  search_agent
        │
        ├── 1. 调用 hybrid_search(query)
        │       │
        │       ├── Whoosh 本地搜索 (search_articles)
        │       └── Tavily 外部搜索 (search_external)
        │
        ├── 2. 结果全部为空？
        │       ├── 是 → 建议换关键词 + 展示热门文章
        │       └── 否 → 继续
        │
        ├── 3. _group_by_language() 中英文分组
        │
        ├── 4. _build_result_text() 纯文本回复
        │       - 本地文章: 标记【本地收录】
        │       - 外部文章: 标记【网络搜索】
        │       - 英文文章: 标记 [英文]
        │
        ├── 5. _build_cards() 结构化卡片
        │       - search_results 卡片
        │       - search_actions 快捷操作
        │
        └── 6. 返回 state
                │
                ▼
          next_actions (纯文本推荐，无 Markdown)
                │
                ▼
          返回前端 AgentResultCard
          纯文本渲染 + 卡片按钮交互
```

---

## 五、前端交互按钮说明

搜索结果卡片需要支持以下交互（由前端 `AgentResultCard.vue` 处理）：

| 按钮 | 触发动作 | 说明 |
|------|----------|------|
| 收藏到知识库 | `collect_articles` action | 弹出知识库选择列表 |
| 翻译 | `translate` action | 仅英文文章显示，调用 Qwen 翻译 |
| 提问 | 用户继续输入 | LLM 解读文章内容 |
| 数据分析 | `run_analysis` action | 跳转分析流程 |
| 生成报告 | `run_report` action | 跳转报告生成流程 |

---

## 六、测试验证

修改完成后，按以下步骤验证：

1. **启动后端**：确保 5001 端口正常启动，无 import 错误
2. **本地搜索测试**：输入"中美贸易"，确认 Whoosh 本地搜索正常返回
3. **外部搜索测试**：输入一个本地库没有的关键词（如"OpenAI GPT-5"），确认 Tavily 返回外部结果
4. **混合搜索测试**：输入"人工智能"，确认本地+外部结果都展示
5. **空结果测试**：输入乱码如"xyzabc123"，确认提示换关键词+热门推荐
6. **输出格式测试**：确认回复中不出现 `###`、`**` 等 Markdown 标记
7. **英文文章测试**：确认英文文章有 `[英文]` 标记

---

## 七、注意事项

- Tavily API Key 已提供：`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`
- Whoosh 必须保持可用，作为本地搜索的主要引擎
- `httpx` 库需要确保已安装（FastAPI 项目通常已有）
- 外部搜索结果的 `id` 字段为 `None`，前端需要处理这种情况（收藏按钮仅对本地文章可用）
- 所有回复文本必须使用纯文本格式，禁止 Markdown 标记
