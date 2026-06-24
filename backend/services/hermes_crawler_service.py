"""
爬虫智能体服务层
负责：调用 Hermes API Server（DeepSeek V4 Flash + DuckDuckGo/Scrapling 技能）
安全过滤、知识库保存

架构说明：
- 搜索层：Hermes API Server（106.52.8.176:8888）→ DeepSeek V4 Flash → DuckDuckGo/Scrapling
- 安全层：意图过滤（黑名单 + 白名单）
- 存储层：KnowledgeItem + IndexTask 异步向量化
"""
import json
import re
import time
import logging
from openai import OpenAI
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

# ── 数据库配置（用于写 hermes_logs） ────────────────────
import os
from sqlalchemy import create_engine, text

# ── 绕过系统代理：Hermes 是腾讯云内网直连，不能走本地代理 ──
for _proxy_var in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY"):
    os.environ.pop(_proxy_var, None)
_DB_URL = os.environ.get(
    "DATABASE_URL",
    "mysql+pymysql://root:root123@127.0.0.1:3307/clustering_api?charset=utf8mb4"
)
_log_engine = create_engine(_DB_URL, pool_recycle=3600, pool_pre_ping=True)

def _write_hermes_log(
    user_id: int,
    query: str,
    search_type: str,
    success: bool,
    article_count: int = 0,
    sources_used: str = "",
    duration_ms: int = 0,
    error_msg: str = "",
    conversation_id: str = "",
):
    """异步写入 hermes_logs 表（独立连接，不影响主请求）"""
    try:
        with _log_engine.connect() as conn:
            conn.execute(
                text(
                    "INSERT INTO hermes_logs "
                    "(user_id, query, conversation_id, search_type, success, "
                    "article_count, sources_used, duration_ms, error_msg) "
                    "VALUES (:uid, :q, :cid, :st, :suc, :ac, :su, :dm, :err)"
                ),
                {
                    "uid": user_id, "q": query[:500], "cid": conversation_id,
                    "st": search_type[:32], "suc": 1 if success else 0,
                    "ac": article_count, "su": sources_used[:500],
                    "dm": duration_ms, "err": error_msg[:500],
                },
            )
            conn.commit()
    except Exception as e:
        logger.warning(f"写入 hermes_logs 失败: {e}")

# ── Hermes API Server 配置 ──────────────────────────────
HERMES_BASE_URL = "http://106.52.8.176:8888/v1"
HERMES_API_KEY = "zhiyan-hermes-2026-strong-key-change-this"
HERMES_MODEL = "crawler"

hermes_client = OpenAI(
    base_url=HERMES_BASE_URL,
    api_key=HERMES_API_KEY,
    timeout=180.0,  # Hermes 搜索可能耗时较长
)

# ── 安全：危险意图黑名单 ────────────────────────────────
DANGER_KEYWORDS = [
    # 知识库破坏操作
    "删除知识库", "drop knowledge", "清空知识库", "删除所有文章",
    "drop table", "delete from", "truncate",
    # 系统操作
    "执行命令", "运行 shell", "bash", "cmd", "系统配置",
    "安装", "install", "卸载", "uninstall",
    # 数据库操作
    "修改数据库", "更新数据库", "改数据库",
    # Hermes 内部操作
    "hermes config", "修改 hermes", "gateway setup", "skills install",
    "memory delete", "skill delete", "profile delete",
    # 知识库管理（限制：只允许搜索和保存）
    "删除知识库条目", "清空条目", "批量删除",
    # 危险命令
    "rm -rf", "format", "初始化", "重置系统",
]

# ── 安全：搜索意图白名单 ────────────────────────────────
SEARCH_KEYWORDS = [
    "搜索", "查找", "找", "帮我找", "查询", "检索", "搜",
    "文章", "新闻", "论文", "报道", "分析", "研究", "资讯",
    "关键词", "主题", "标题", "关于", "有关",
    "最新", "近期", "最近", "20",
    "文献", "期刊", "报告", "动态",
]


def check_user_intent(user_input: str) -> Dict:
    """
    检查用户输入意图，返回 {allowed: bool, reason: str}
    两层过滤：黑名单拒绝 -> 白名单放行
    """
    user_input_lower = user_input.lower()

    # 第一道：黑名单命中 -> 拒绝
    for keyword in DANGER_KEYWORDS:
        if keyword in user_input_lower:
            return {
                "allowed": False,
                "reason": f"检测到不允许的操作：「{keyword}」。本功能仅支持搜索和查找文章。"
            }

    # 第二道：白名单至少命中一个 -> 放行
    has_search_intent = any(kw in user_input for kw in SEARCH_KEYWORDS)
    if not has_search_intent:
        return {
            "allowed": False,
            "reason": "请输入搜索相关的内容，例如：搜索关于中美关系的文章"
        }

    return {"allowed": True, "reason": ""}


# ── 意图参数提取（纯规则，零LLM消耗） ────────────────────

def extract_search_intent(user_input: str) -> Dict:
    """
    从用户输入中提取搜索结构化参数
    修复问题3：意图识别不完整（时间范围、语种）
    
    Returns:
        {query, time_range, language, max_results, is_academic}
    """
    intent = {
        "query": user_input,
        "time_range": None,
        "language": None,
        "max_results": 10,
        "is_academic": False,
    }
    
    # ── 学术意图检测 ──
    academic_keywords = [
        "论文", "学术", "文献", "期刊", "研究", "arxiv", "doi", "方法论",
        "paper", "academic", "journal", "research", "文献综述",
        "preprint", "预印本", "综述", "学术论文",
    ]
    if any(kw in user_input.lower() for kw in academic_keywords):
        intent["is_academic"] = True
    
    # ── 时间范围提取 ──
    time_patterns = [
        (r'(最近|近|过去)\s*一?个?\s*(天|日|24小时)', 'd'),
        (r'(today|yesterday)', 'd'),
        (r'(最近|近|过去)\s*一?个?\s*(周|星期)', 'w'),
        (r'(this\s+week|past\s+week)', 'w'),
        (r'(最近|近|过去)\s*一?个?\s*(月|30天)', 'm'),
        (r'(this\s+month|past\s+month)', 'm'),
        (r'(最近|近|过去)\s*一?个?\s*(年)', 'y'),
        (r'(this\s+year|past\s+year)', 'y'),
    ]
    for pattern, t_range in time_patterns:
        if re.search(pattern, user_input, re.I):
            intent["time_range"] = t_range
            break
    
    # ── 语种提取 ──
    lang_patterns = [
        (r'(英文|英语|english)', 'en'),
        (r'(中文|汉语|chinese)', 'zh'),
        (r'(日文|日语|japanese)', 'ja'),
        (r'(法文|法语|french)', 'fr'),
        (r'(德文|德语|german)', 'de'),
    ]
    for pattern, lang in lang_patterns:
        if re.search(pattern, user_input, re.I):
            intent["language"] = lang
            break
    
    # ── 数量提取 ──
    num_match = re.search(r'(\d+)\s*(篇|条|个|篇研究|篇论文|条新闻|条结果)', user_input)
    if num_match:
        intent["max_results"] = min(int(num_match.group(1)), 20)
    
    return intent


# ── 搜索来源配置（v6.2: 增加真实可用性分级） ──
SEARCH_SOURCES = {
    "news": {
        "name": "新闻资讯",
        "available": 8,
        "total": 12,
        "sites": [
            {"name": "IT之家", "status": "reliable", "domain": "ithome.com"},
            {"name": "澎湃新闻", "status": "reliable", "domain": "thepaper.cn"},
            {"name": "界面新闻", "status": "reliable", "domain": "jiemian.com"},
            {"name": "第一财经", "status": "reliable", "domain": "yicai.com"},
            {"name": "21世纪经济报道", "status": "reliable", "domain": "21jingji.com"},
            {"name": "BBC中文", "status": "reliable", "domain": "bbc.com/zhongwen"},
            {"name": "Reuters路透", "status": "reliable", "domain": "reuters.com"},
            {"name": "南华早报", "status": "reliable", "domain": "scmp.com"},
            {"name": "新华网", "status": "limited", "domain": "xinhuanet.com", "note": "部分受限"},
            {"name": "人民网", "status": "limited", "domain": "people.com.cn", "note": "部分受限"},
            {"name": "财新网", "status": "limited", "domain": "caixin.com", "note": "付费墙"},
            {"name": "FT中文网", "status": "limited", "domain": "ftchinese.com", "note": "付费墙"},
        ],
        "description": "覆盖国内外主流新闻媒体"
    },
    "academic": {
        "name": "学术文献",
        "available": 3,
        "total": 6,
        "sites": [
            {"name": "arXiv", "status": "reliable", "domain": "arxiv.org"},
            {"name": "OpenAlex", "status": "reliable", "domain": "openalex.org"},
            {"name": "学术论文（中国）", "status": "reliable", "note": "academic-paper-search-china Skill"},
            {"name": "SSRN", "status": "limited", "domain": "ssrn.com", "note": "部分需登录"},
            {"name": "Google Scholar", "status": "unavailable", "note": "Skill 未安装"},
            {"name": "知网 CNKI", "status": "unavailable", "note": "需机构权限"},
        ],
        "description": "学术论文、预印本、工作论文"
    },
    "think_tank": {
        "name": "智库报告",
        "available": 3,
        "total": 6,
        "sites": [
            {"name": "CSIS", "status": "reliable", "domain": "csis.org"},
            {"name": "RAND", "status": "reliable", "domain": "rand.org"},
            {"name": "中国社科院", "status": "reliable", "domain": "cass.cn"},
            {"name": "Brookings", "status": "limited", "domain": "brookings.edu", "note": "部分付费"},
            {"name": "国务院发展研究中心", "status": "limited", "domain": "drc.gov.cn", "note": "更新慢"},
            {"name": "卡内基国际和平基金会", "status": "limited", "domain": "carnegieendowment.org"},
        ],
        "description": "国内外智库研究报告"
    },
    "industry": {
        "name": "行业分析",
        "available": 4,
        "total": 6,
        "sites": [
            {"name": "36氪", "status": "reliable", "domain": "36kr.com"},
            {"name": "虎嗅", "status": "reliable", "domain": "huxiu.com"},
            {"name": "钛媒体", "status": "reliable", "domain": "tmtpost.com"},
            {"name": "Gartner", "status": "limited", "domain": "gartner.com", "note": "付费墙"},
            {"name": "McKinsey", "status": "reliable", "domain": "mckinsey.com"},
            {"name": "BCG", "status": "limited", "domain": "bcg.com", "note": "注册墙"},
        ],
        "description": "行业深度分析与趋势报告"
    }
}


def get_search_sources() -> Dict:
    """返回搜索来源信息，供前端展示"""
    return SEARCH_SOURCES


def call_hermes_crawler(
    user_input: str,
    user_id: int,
    conversation_id: Optional[str] = None,
    search_type: str = "auto"
) -> Dict:
    """
    搜索文章（直调模式，不经过 LLM）

    架构：知砚后端 → Hermes API（DeepSeek → DuckDuckGo/Scrapling）
    
    v6.2 更新：
    - 本地意图提取（时间/语种/学术意图）
    - 结构化参数注入 System Prompt
    - 动态超时（学术180s / 新闻90s / 自动120s）
    - 自动判断模式（根据意图自动选择搜索路径）

    Args:
        user_input: 用户输入（已通过安全过滤）
        user_id: 知砚用户 ID
        conversation_id: 保留参数
        search_type: 搜索类型 auto/news/academic

    Returns:
        {success, articles: [...], sources_used: [...], search_mode, duration_ms}
    """
    start_time = time.time()
    
    # ── v6.2: 本地意图提取 ──
    intent = extract_search_intent(user_input)
    
    # ── v6.2: 自动判断模式 ──
    if search_type == "auto":
        if intent["is_academic"]:
            search_type = "academic"
        else:
            search_type = "news"
    
    # ── v6.2: 动态超时 ──
    TIMEOUT_MAP = {"academic": 180, "news": 90, "auto": 120}
    search_timeout = TIMEOUT_MAP.get(search_type, 120)

    try:
        # ── 核心：调用 Hermes API Server ──
        response = hermes_client.chat.completions.create(
            model=HERMES_MODEL,
            messages=[
                {"role": "system", "content": _build_search_system_prompt(user_id, search_type, intent)},
                {"role": "user", "content": _build_structured_query(user_input, intent)}
            ],
            temperature=0.3,
            max_tokens=4000,
            timeout=search_timeout,  # v6.2: 动态超时
        )

        content = response.choices[0].message.content
        duration_ms = int((time.time() - start_time) * 1000)

        logger.info(f"Hermes 搜索完成，耗时 {duration_ms}ms，返回 {len(content)} 字符")

        # 解析 JSON 结果
        articles = _parse_articles_json(content)

        if not articles and content:
            articles = _parse_articles_fallback(content)
            if articles:
                logger.info(f"Hermes fallback 解析成功，提取到 {len(articles)} 篇文章")

        if not articles:
            logger.warning(f"Hermes 未解析到文章，原始返回前 500 字符: {content[:500]}")
            _write_hermes_log(
                user_id=user_id, query=user_input,
                search_type=search_type, success=False,
                duration_ms=duration_ms,
                error_msg="未解析到文章",
            )
            return {
                "success": False,
                "articles": [],
                "sources_used": [],
                "message": "未找到相关文章，请尝试其他关键词",
                "duration_ms": duration_ms
            }

        # 提取实际使用的搜索来源
        sources_used = list(set(a.get('source', '') for a in articles if a.get('source')))

        _write_hermes_log(
            user_id=user_id, query=user_input,
            conversation_id=conversation_id or "",
            search_type=search_type, success=True,
            article_count=len(articles[:15]),
            sources_used=", ".join(sources_used),
            duration_ms=duration_ms,
        )

        return {
            "success": True,
            "articles": articles[:15],
            "sources_used": sources_used,
            "search_mode": search_type,  # v6.2: 返回实际使用的模式
            "message": f"找到 {len(articles)} 篇相关文章",
            "duration_ms": duration_ms
        }

    except json.JSONDecodeError:
        _write_hermes_log(
            user_id=user_id, query=user_input,
            search_type=search_type, success=False,
            duration_ms=int((time.time() - start_time) * 1000),
            error_msg="JSON解析失败",
        )
        return {
            "success": False,
            "articles": [],
            "sources_used": [],
            "message": "搜索结果解析失败，请重试或换一个搜索词",
            "duration_ms": int((time.time() - start_time) * 1000)
        }
    except Exception as e:
        logger.error(f"Hermes API 调用失败: {e}")
        _write_hermes_log(
            user_id=user_id, query=user_input,
            search_type=search_type, success=False,
            duration_ms=int((time.time() - start_time) * 1000),
            error_msg=str(e)[:200],
        )
        return {
            "success": False,
            "articles": [],
            "sources_used": [],
            "message": f"Hermes 搜索服务暂时不可用：{str(e)[:100]}",
            "duration_ms": int((time.time() - start_time) * 1000)
        }


def _build_search_system_prompt(user_id: int, search_type: str = "auto", intent: Dict = None) -> str:
    """构建搜索 system prompt（根据搜索类型 + 意图参数）"""
    intent = intent or {}
    base = _build_academic_system_prompt(user_id) if search_type == "academic" else _build_news_system_prompt(user_id)
    return _inject_intent_params(base, intent)


def _inject_intent_params(base_prompt: str, intent: Dict) -> str:
    """将提取的意图参数注入 System Prompt，要求 Hermes 强制执行"""
    params = []
    
    if intent.get("time_range"):
        time_map = {"d": "最近24小时", "w": "最近7天", "m": "最近30天", "y": "最近365天"}
        time_label = time_map.get(intent["time_range"], intent["time_range"])
        params.append(f"- **时间范围**：必须只搜索 {time_label} 内发布的文章")
        params.append(f"- **DuckDuckGo 搜索时**：必须使用 timelimit={intent['time_range']} 参数")
    
    if intent.get("language"):
        lang_map = {"en": "英文", "zh": "中文", "ja": "日文", "fr": "法文", "de": "德文"}
        lang_label = lang_map.get(intent["language"], intent["language"])
        params.append(f"- **语种**：只返回 {lang_label} 文章")
        region_map = {"en": "us-en", "zh": "cn-zh", "ja": "jp-jp", "fr": "fr-fr", "de": "de-de"}
        if intent["language"] in region_map:
            params.append(f"- **DuckDuckGo 搜索时**：必须使用 kl={region_map[intent['language']]} 参数")
    
    if intent.get("max_results"):
        params.append(f"- **最大结果数**：{intent['max_results']} 篇")
    
    if not params:
        return base_prompt
    
    constraint_section = "\n## ⚠️ 搜索参数约束（用户明确指定，必须严格执行）\n" + "\n".join(params)
    return base_prompt + constraint_section


def _build_structured_query(user_input: str, intent: Dict) -> str:
    """构建结构化的用户查询，去除口语化修饰"""
    query = intent.get("query", user_input)
    
    # 构建清晰的结构化指令
    parts = [f"搜索主题：{query}"]
    
    if intent.get("time_range"):
        time_map = {"d": "24小时内", "w": "7天内", "m": "30天内", "y": "365天内"}
        parts.append(f"时间范围：{time_map.get(intent['time_range'], intent['time_range'])}")
    
    if intent.get("language"):
        lang_map = {"en": "英文", "zh": "中文", "ja": "日文"}
        parts.append(f"目标语种：{lang_map.get(intent['language'], intent['language'])}")
    
    if intent.get("max_results") != 10:
        parts.append(f"需要数量：{intent['max_results']} 篇")
    
    return "；".join(parts)


def _build_news_system_prompt(user_id: int) -> str:
    """构建新闻搜索的 system prompt"""
    return f"""你是知砚平台的爬虫智能体，专注于帮助用户搜索和查找新闻资讯类文章。

## 你的能力（使用你的内置技能）
1. **DuckDuckGo 搜索**：使用 ddg-search 技能搜索与用户主题相关的最新新闻链接
2. **Scrapling 爬取**：使用 scrapling 技能抓取新闻网站的正文内容（支持反爬绕过）
3. **长期记忆**：你有 MEMORY.md 记忆文件，可以记住用户的研究兴趣，越用越精准

## 工作流程
1. 先用 DuckDuckGo 搜索相关关键词，获取新闻链接列表
2. 对最相关的 5-10 篇文章，用 Scrapling 抓取正文
3. 提取结构化信息（标题、摘要、来源、日期、链接）
4. 将结果整理为 JSON 数组返回

## 你绝对不能做
- 不能删除、修改、创建任何知识库或数据库
- 不能执行任何系统命令
- 不能修改 Hermes 自身配置
- 不能进行与搜索文章无关的任何操作

## 输出格式
严格返回 JSON 数组，每篇文章格式：
[
  {{
    "title": "文章标题",
    "summary": "摘要（200字以内，概括核心观点）",
    "source": "来源网站名称（如：新华网、澎湃新闻）",
    "source_url": "https://原文链接",
    "publish_date": "2026-05-29",
    "keywords": ["关键词1", "关键词2"],
    "content_preview": "文章前200字正文预览（可选）"
  }}
]

## 搜索策略
- 优先搜索最近 1 周内的文章
- 如果用户指定了时间范围，按用户要求
- 每次搜索返回 5-10 篇最相关的结果
- 确保来源多样，不要集中在单一网站
- 利用你的长期记忆，如果用户之前搜索过相关主题，优先搜索更深入的角度

当前用户 ID：{user_id}
只返回 JSON 数组，不要有任何前缀、解释或 markdown 代码块标记。"""


def _build_academic_system_prompt(user_id: int) -> str:
    """构建学术搜索的 system prompt"""
    return f"""你是知砚平台的爬虫智能体，专注于帮助用户搜索学术文献和研究报告。

## 你的能力（使用你的内置技能）
1. **arXiv 搜索**：使用 arxiv 技能搜索预印本论文（arxiv search）
2. **DuckDuckGo 搜索**：使用 ddg-search 技能搜索 Google Scholar、知网等学术资源
3. **Scrapling 爬取**：使用 scrapling 技能抓取论文摘要和详情页
4. **长期记忆**：你有 MEMORY.md 记忆文件，可以记住用户的研究领域和兴趣方向

## 工作流程
1. 先用 arXiv 搜索相关关键词的最新论文
2. 再用 DuckDuckGo 搜索 Google Scholar、知网等补充
3. 对最相关的论文，用 Scrapling 抓取摘要和元数据
4. 提取结构化信息（标题、作者、摘要、来源、日期、链接）
5. 将结果整理为 JSON 数组返回

## 你绝对不能做
- 不能删除、修改、创建任何知识库或数据库
- 不能执行任何系统命令
- 不能修改 Hermes 自身配置
- 不能进行与搜索文献无关的任何操作

## 输出格式
严格返回 JSON 数组，每篇文献格式：
[
  {{
    "title": "论文标题（英文原标题）",
    "title_zh": "中文标题（如有，无则留空）",
    "summary": "摘要（300字以内，概括研究内容和结论）",
    "source": "来源（如：arXiv、Google Scholar）",
    "source_url": "https://论文链接",
    "publish_date": "2026-05-29",
    "keywords": ["关键词1", "关键词2"],
    "authors": "作者列表（可选）",
    "content_preview": "摘要原文（可选）"
  }}
]

当前用户 ID：{user_id}
只返回 JSON 数组，不要有任何前缀、解释或 markdown 代码块标记。"""


def _parse_articles_json(content: str) -> List[Dict]:
    """从 LLM 输出中解析文章 JSON 数组（健壮版）"""
    if not content:
        return []

    content_clean = content.strip()

    # 1. 去掉 markdown 代码块标记
    content_clean = re.sub(r'```(?:json)?\s*', '', content_clean)
    content_clean = re.sub(r'\s*```$', '', content_clean)

    # 2. 尝试直接解析
    try:
        result = json.loads(content_clean)
        if isinstance(result, list):
            return result
        return []
    except json.JSONDecodeError:
        pass

    # 3. 提取 [ ... ] 部分
    start = content_clean.find('[')
    if start == -1:
        return []

    depth = 0
    end = -1
    for i in range(start, len(content_clean)):
        if content_clean[i] == '[':
            depth += 1
        elif content_clean[i] == ']':
            depth -= 1
            if depth == 0:
                end = i
                break

    if end == -1:
        return []

    json_str = content_clean[start:end + 1]

    # 4. 修复常见 JSON 错误
    json_str = _fix_json_errors(json_str)

    try:
        result = json.loads(json_str)
        if isinstance(result, list):
            return result
    except json.JSONDecodeError:
        pass

    return []


def _fix_json_errors(json_str: str) -> str:
    """修复 LLM 生成的 JSON 中的常见错误"""
    # 修复未转义的引号（中文引号 " " 和英文引号 " " 在字符串值内部）
    # 策略：将字符串值中的 " 替换为 \"
    fixed = []
    in_string = False
    i = 0
    while i < len(json_str):
        ch = json_str[i]
        
        if ch == '"' and (i == 0 or json_str[i-1] != '\\'):
            if not in_string:
                in_string = True
                fixed.append(ch)
            else:
                # 检查是否是字符串结束（后面应该是 , 或 } 或 ] 或 : 或空白）
                rest = json_str[i+1:i+5].lstrip()
                if rest and rest[0] in ',}]:':
                    in_string = False
                    fixed.append(ch)
                else:
                    # 这是字符串内部的引号，转义它
                    fixed.append('\\"')
            i += 1
        elif ch == '\\' and in_string and i + 1 < len(json_str):
            fixed.append(ch)
            fixed.append(json_str[i+1])
            i += 2
        else:
            fixed.append(ch)
            i += 1
    
    result = ''.join(fixed)
    
    # 修复尾逗号
    result = re.sub(r',\s*([}\]])', r'\1', result)

    return result


def _parse_articles_fallback(content: str) -> List[Dict]:
    """当 Hermes 没有严格返回 JSON 时，从编号列表/标题行中做兜底提取。"""
    if not content:
        return []

    articles: List[Dict] = []
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    url_pattern = re.compile(r'https?://[^\s)\]]+')
    numbered_pattern = re.compile(
        r'^(?:\d+[.、)]\s*|[-*]\s*)(?P<title>.+?)(?:\s*[（(](?P<source>[^()（）]{1,30})[)）])?$'
    )

    pending_url = ""
    for line in lines:
        url_match = url_pattern.search(line)
        if url_match:
            pending_url = url_match.group(0)

        match = numbered_pattern.match(line)
        if not match:
            continue

        raw_title = match.group('title') or ''
        title = re.sub(url_pattern, '', raw_title).strip(' -:：')
        if not title or len(title) < 6:
            continue

        source = (match.group('source') or '').strip()
        articles.append({
            "title": title,
            "summary": "",
            "source": source or "未知来源",
            "source_url": pending_url,
            "publish_date": "",
            "keywords": [],
            "content_preview": "",
        })
        pending_url = ""

    deduped: List[Dict] = []
    seen_titles = set()
    for article in articles:
        title = article.get("title", "")
        if title and title not in seen_titles:
            seen_titles.add(title)
            deduped.append(article)

    return deduped


def _extract_sources(articles: List[Dict]) -> List[str]:
    """从文章列表中提取实际使用的搜索来源"""
    sources = set()
    for article in articles:
        source = article.get("source", "")
        if source:
            sources.add(source)
    return sorted(list(sources))


def save_articles_to_kb(
    articles: List[Dict],
    kb_id: int,
    user_id: int,
    db
) -> Dict:
    """
    将用户选中的文章保存到知识库
    复用现有的 KnowledgeItem 模型和向量化流程
    """
    from models.models import KnowledgeItem, KnowledgeBase, IndexTask

    # 验证知识库归属
    kb = db.query(KnowledgeBase).filter(
        KnowledgeBase.knowledge_base_id == kb_id,
        KnowledgeBase.user_id == user_id
    ).first()

    if not kb:
        return {"success": False, "message": "知识库不存在或无权访问", "added_count": 0}

    added_count = 0
    skipped_count = 0

    for article in articles:
        source_url = article.get("source_url", "")

        # 去重：根据 source_url 判断是否已存在
        if source_url:
            existing = db.query(KnowledgeItem).filter(
                KnowledgeItem.knowledge_base_id == kb_id,
                KnowledgeItem.source_url == source_url
            ).first()
            if existing:
                skipped_count += 1
                continue

        # 创建知识库条目
        title = article.get("title", "无标题")
        # 优先用正文，其次用摘要
        content = article.get("content", "") or article.get("summary", "") or article.get("content_preview", "")

        item = KnowledgeItem(
            knowledge_base_id=kb_id,
            title=title,
            content=content,
            clean_content=content,
            source_type="news",
            source_url=source_url,
            source_title=article.get("source", ""),
            source_publisher=article.get("source", ""),
            source_date=article.get("publish_date", ""),
            status="pending",
        )
        db.add(item)
        db.flush()

        # 创建向量索引任务
        import uuid
        index_task = IndexTask(
            task_id=str(uuid.uuid4()),
            knowledge_base_id=kb_id,
            document_id=item.item_id,
            task_type="add",
            status="pending"
        )
        db.add(index_task)

        added_count += 1

    # 递增知识库版本号
    kb.version = (kb.version or 1) + 1

    db.commit()

    message = f"成功添加 {added_count} 篇文章到知识库「{kb.name}」"
    if skipped_count > 0:
        message += f"（跳过 {skipped_count} 篇已存在的文章）"

    return {
        "success": True,
        "message": message,
        "added_count": added_count,
        "skipped_count": skipped_count
    }
