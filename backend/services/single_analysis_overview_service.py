#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单个算法分析概览服务
为每种算法（kmeans、sentiment、network、regression等）生成独立的分析概览
使用 Qwen3.6-plus 大模型生成专业分析综述，LLM 不可用时降级为静态模板
"""

import json
import logging
import asyncio
from typing import Dict, Optional, Tuple
from datetime import datetime

logger = logging.getLogger(__name__)

# ==================== Qwen3.6-plus LLM 配置 ====================
QWEN36_PLUS_CONFIG = {
    "model_name": "qwen3.6-plus",
    "api_key": "sk-53b5c18dfb554a6eb4533badc2efd6d0",
    "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
}


async def _call_llm(prompt: str, system_prompt: str = None) -> Optional[str]:
    """
    调用 Qwen3.6-plus 大模型

    Args:
        prompt: 用户提示
        system_prompt: 系统提示（可选）

    Returns:
        LLM 返回的文本，失败返回 None
    """
    try:
        import openai

        client = openai.AsyncOpenAI(
            api_key=QWEN36_PLUS_CONFIG["api_key"],
            base_url=QWEN36_PLUS_CONFIG["base_url"],
        )

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = await client.chat.completions.create(
            model=QWEN36_PLUS_CONFIG["model_name"],
            messages=messages,
            temperature=0.3,
            max_tokens=2000,
        )

        result = response.choices[0].message.content
        # 清理 <think> 标签（Qwen3 系列模型有时会输出思考过程）
        if "<think>" in result and "</think>" in result:
            result = result.split("</think>")[-1].strip()
        return result

    except Exception as e:
        logger.warning(f"LLM 调用失败: {e}")
        return None


def _summarize_analysis_data(algorithm: str, data: Dict) -> str:
    """
    将分析结果数据压缩为简洁摘要，作为 LLM 输入

    Args:
        algorithm: 算法名称
        data: 分析结果数据

    Returns:
        结构化摘要文本
    """
    parts = []

    if algorithm == "kmeans":
        article_count = data.get('article_count', 0)
        k_value = data.get('k_value', 0)
        clusters = data.get('clusters', [])
        parts.append(f"算法: K-means 聚类分析")
        parts.append(f"文章数量: {article_count} 篇")
        parts.append(f"聚类数 K={k_value}")
        if isinstance(clusters, list) and clusters:
            parts.append(f"聚类数量: {len(clusters)} 个")
            for i, c in enumerate(clusters[:10]):
                if isinstance(c, dict):
                    size = c.get('size', c.get('article_count', 0))
                    keywords = c.get('top_keywords', c.get('keywords', []))
                    kw_str = '、'.join([str(k) for k in keywords[:5]]) if keywords else '无'
                    parts.append(f"  聚类{i+1}: {size}篇文章, 关键词: {kw_str}")

    elif algorithm == "sentiment":
        article_count = data.get('article_count', 0)
        sentiment_data = data.get("sentiment_trend_data", {})
        if isinstance(sentiment_data, str):
            try:
                sentiment_data = json.loads(sentiment_data)
            except:
                sentiment_data = {}
        distribution = {}
        if isinstance(sentiment_data, dict):
            distribution = sentiment_data.get("data_quality", {}).get("sentiment_distribution", {})
        parts.append(f"算法: 情感分析")
        parts.append(f"文章数量: {article_count} 篇")
        if distribution:
            total = sum(distribution.values())
            if total > 0:
                pos = distribution.get("positive", 0)
                neg = distribution.get("negative", 0)
                neu = distribution.get("neutral", 0)
                parts.append(f"正面: {pos}篇({pos/total*100:.1f}%), 负面: {neg}篇({neg/total*100:.1f}%), 中立: {neu}篇({neu/total*100:.1f}%)")
        wordcloud_data = data.get("wordcloud_data", [])
        if isinstance(wordcloud_data, str):
            try:
                wordcloud_data = json.loads(wordcloud_data)
            except:
                wordcloud_data = []
        if isinstance(wordcloud_data, list) and wordcloud_data:
            top_words = [w.get('name', '') for w in wordcloud_data[:8] if isinstance(w, dict)]
            if top_words:
                parts.append(f"高频词汇: {'、'.join(top_words)}")
        # 时间趋势
        if isinstance(sentiment_data, dict):
            times = sentiment_data.get('times', [])
            if times:
                parts.append(f"时间跨度: {times[0]} ~ {times[-1]}，共 {len(times)} 个时间窗口")
            key_events = sentiment_data.get('key_events', [])
            if key_events:
                parts.append(f"关键事件: {len(key_events)} 个")

    elif algorithm == "network":
        nodes = data.get('nodes', [])
        links = data.get('links', [])
        categories = data.get('categories', [])
        summary_data = data.get('summary', {})
        if isinstance(summary_data, str):
            try:
                summary_data = json.loads(summary_data)
            except:
                summary_data = {}
        node_count = len(nodes) if isinstance(nodes, list) else 0
        link_count = len(links) if isinstance(links, list) else 0
        cat_count = len(categories) if isinstance(categories, list) else 0
        parts.append(f"算法: 语义网络分析")
        parts.append(f"节点数: {node_count}, 边数: {link_count}, 社区数: {cat_count}")
        if isinstance(nodes, list) and nodes:
            top_nodes = sorted(nodes, key=lambda n: n.get('symbolSize', n.get('value', 0)), reverse=True)[:10]
            top_names = [n.get('name', '') for n in top_nodes if n.get('name')]
            if top_names:
                parts.append(f"核心节点: {'、'.join(top_names)}")
        if isinstance(categories, list) and categories:
            cat_names = [c.get('name', '') for c in categories[:10] if isinstance(c, dict) and c.get('name')]
            if cat_names:
                parts.append(f"主题社区: {'、'.join(cat_names)}")
        if isinstance(links, list) and links:
            top_links = sorted(links, key=lambda l: l.get('value', l.get('lineStyle', {}).get('width', 0)), reverse=True)[:5]
            link_desc = []
            for l in top_links:
                src = l.get('source', '')
                tgt = l.get('target', '')
                val = l.get('value', 0)
                link_desc.append(f"{src}-{tgt}({val})")
            if link_desc:
                parts.append(f"最强关联: {', '.join(link_desc)}")

    elif algorithm == "regression":
        article_count = data.get('article_count', 0)
        regression_data = data.get('regression_result', {})
        if isinstance(regression_data, str):
            try:
                regression_data = json.loads(regression_data)
            except:
                regression_data = {}
        parts.append(f"算法: 回归分析")
        parts.append(f"文章数量: {article_count} 篇")
        if isinstance(regression_data, dict):
            r_squared = regression_data.get('r_squared', regression_data.get('r2'))
            if r_squared is not None:
                parts.append(f"R²={r_squared:.4f}")
            p_value = regression_data.get('p_value', regression_data.get('pvalue'))
            if p_value is not None:
                parts.append(f"p值={p_value:.4f}")
            coef = regression_data.get('coefficients', regression_data.get('coef'))
            if coef:
                parts.append(f"回归系数: {json.dumps(coef, ensure_ascii=False)[:500]}")

    elif algorithm == "dbscan":
        article_count = data.get('article_count', 0)
        eps = data.get('eps', None)
        min_samples = data.get('min_samples', None)
        clusters = data.get('clusters', [])
        noise_count = data.get('noise_count', 0)
        parts.append(f"算法: DBSCAN 聚类分析")
        parts.append(f"文章数量: {article_count} 篇")
        if eps is not None:
            parts.append(f"邻域半径 ε={eps}")
        if min_samples is not None:
            parts.append(f"最小样本数={min_samples}")
        if isinstance(clusters, list) and clusters:
            parts.append(f"聚类数量: {len(clusters)} 个")
            for i, c in enumerate(clusters[:10]):
                if isinstance(c, dict):
                    size = c.get('size', c.get('article_count', 0))
                    keywords = c.get('top_keywords', c.get('keywords', []))
                    kw_str = '、'.join([str(k) for k in keywords[:5]]) if keywords else '无'
                    parts.append(f"  聚类{i+1}: {size}篇文章, 关键词: {kw_str}")
        if noise_count:
            parts.append(f"噪声点: {noise_count} 篇")

    else:
        parts.append(f"算法: {algorithm}")
        parts.append(f"数据摘要: {json.dumps(data, ensure_ascii=False)[:800]}")

    return "\n".join(parts)


# ==================== 各算法 LLM Prompt 模板 ====================

ALGORITHM_PROMPTS = {
    "kmeans": {
        "system": "你是一位专业的文本数据分析师，擅长解读 K-means 聚类分析结果。你的分析应该学术严谨、洞察深刻，适合放入学术报告。",
        "task": """请基于以下 K-means 聚类分析数据，生成一份专业的分析概览报告。

要求：
1. **分析综述**（overview）：用2-3句话概括聚类分析的整体发现，说明数据被分成了哪些主题群组，各群组的大致特征。要求有具体数据支撑。
2. **关键发现**（key_findings）：列出3-5条具体的、有数据支撑的发现。每条发现要具体，包含数字和关键词，避免笼统描述。
3. **算法洞察**（algorithm_insights）：从方法论角度分析 K-means 聚类结果的质量和意义，包括聚类分布是否均匀、哪些聚类最有价值、方法的局限性等。
4. **学术价值**（academic_value）：说明这种分析方法在学术研究中的应用场景和价值。
5. **总结**（summary）：一段话的综合总结。

请严格按照以下 JSON 格式输出（不要输出其他内容）：
```json
{
  "overview": "分析综述内容",
  "key_findings": ["发现1", "发现2", "发现3"],
  "algorithm_insights": ["洞察1", "洞察2"],
  "academic_value": "学术价值描述",
  "summary": "综合总结"
}
```"""
    },

    "sentiment": {
        "system": "你是一位专业的情感分析与舆情研究专家，擅长解读文本情感分析结果。你的分析应该学术严谨、洞察深刻，适合放入学术报告。",
        "task": """请基于以下情感分析数据，生成一份专业的分析概览报告。

要求：
1. **分析综述**（overview）：用2-3句话概括情感分析的整体发现，说明整体情感倾向分布和趋势特征。要求有具体数据支撑。
2. **关键发现**（key_findings）：列出3-5条具体的、有数据支撑的发现。包括情感分布特征、时间趋势变化、关键事件影响、高频情感词汇等。
3. **算法洞察**（algorithm_insights）：从方法论角度分析情感分析结果的意义，包括模型分类逻辑、情感分布的合理性、时间趋势的解读等。
4. **学术价值**（academic_value）：说明情感分析在舆情研究、传播学等领域的学术应用价值。
5. **总结**（summary）：一段话的综合总结。

请严格按照以下 JSON 格式输出（不要输出其他内容）：
```json
{
  "overview": "分析综述内容",
  "key_findings": ["发现1", "发现2", "发现3"],
  "algorithm_insights": ["洞察1", "洞察2"],
  "academic_value": "学术价值描述",
  "summary": "综合总结"
}
```"""
    },

    "network": {
        "system": "你是一位跨学科的研究方法专家，精通社会网络分析（SNA）、传播学、舆论学和数字人文。你擅长从语义共现网络中提取文科研究视角的洞察，将图论指标转化为有学术意义的解读。你的分析应该学术严谨、视角独特，适合放入文科类学术论文或研究报告。",
        "task": """请基于以下语义网络分析数据，生成一份从文科研究视角出发的分析概览报告。这是一个新闻/文本语料的关键词共现网络分析结果，请从传播学、舆论学、知识图谱、文本挖掘等文科研究视角进行解读。

要求：
1. **分析综述**（overview）：用3-4句话从文科研究角度概括网络结构的整体特征。说明核心关键词反映了什么样的舆论焦点或知识结构，社区划分揭示了哪些议题领域或话语框架。要求结合具体节点名称和社区主题进行分析，不要泛泛而谈。
2. **关键发现**（key_findings）：列出4-6条具体的、有数据支撑的发现。每条发现要从文科研究视角解读，例如：
   - 核心节点分析：哪些关键词占据网络中心位置？这反映了什么样的舆论焦点或学术关注？
   - 社区主题解读：每个社区代表什么议题领域？社区之间有何关联或对立关系？
   - 关联强度分析：最强的共现关系揭示了什么？是否存在隐含的叙事逻辑？
   - 网络结构特征：密度、模块度等指标在文科研究中意味着什么？
   - 与传播学/舆论学理论的呼应：如议程设置、框架理论、沉默的螺旋等
3. **算法洞察**（algorithm_insights）：从方法论角度分析语义网络分析在文科研究中的价值，包括：共现分析如何揭示文本深层结构、社区发现如何辅助主题建模、网络指标的文科研究解读方式、该方法的适用场景和局限性。
4. **学术价值**（academic_value）：具体说明语义网络分析在以下领域的应用价值：传播学（议程设置、话语分析）、舆论学（舆情监测、公众认知结构）、数字人文（知识图谱构建、文本挖掘）、图书情报学（文献计量、主题演化）。结合本次分析结果举例说明。
5. **总结**（summary）：一段话的综合总结，强调本次分析对文科研究的启示和价值。

请严格按照以下 JSON 格式输出（不要输出其他内容）：
```json
{
  "overview": "分析综述内容",
  "key_findings": ["发现1", "发现2", "发现3"],
  "algorithm_insights": ["洞察1", "洞察2"],
  "academic_value": "学术价值描述",
  "summary": "综合总结"
}
```"""
    },

    "regression": {
        "system": "你是一位专业的统计分析专家，擅长解读回归分析和计量经济学模型。你的分析应该学术严谨、方法论清晰，适合放入学术报告。",
        "task": """请基于以下回归分析数据，生成一份专业的分析概览报告。

要求：
1. **分析综述**（overview）：用2-3句话概括回归分析的整体结果，说明模型拟合效果和主要发现。要求有具体数据支撑。
2. **关键发现**（key_findings）：列出3-5条具体的、有数据支撑的发现。包括R²拟合度、显著性检验结果、回归系数解读等。
3. **算法洞察**（algorithm_insights）：从统计学角度分析回归模型的质量和意义，包括模型假设检验、系数的统计显著性和实际意义、模型局限性等。
4. **学术价值**（academic_value）：说明回归分析在因果推断、假设验证等研究中的应用价值。
5. **总结**（summary）：一段话的综合总结。

请严格按照以下 JSON 格式输出（不要输出其他内容）：
```json
{
  "overview": "分析综述内容",
  "key_findings": ["发现1", "发现2", "发现3"],
  "algorithm_insights": ["洞察1", "洞察2"],
  "academic_value": "学术价值描述",
  "summary": "综合总结"
}
```"""
    },

    "dbscan": {
        "system": "你是一位专业的数据挖掘专家，擅长解读 DBSCAN 密度聚类分析结果。你的分析应该学术严谨、洞察深刻，适合放入学术报告。",
        "task": """请基于以下 DBSCAN 聚类分析数据，生成一份专业的分析概览报告。

要求：
1. **分析综述**（overview）：用2-3句话概括 DBSCAN 分析的整体发现，说明聚类结构和噪声分布。要求有具体数据支撑。
2. **关键发现**（key_findings）：列出3-5条具体的、有数据支撑的发现。包括聚类数量、各聚类特征、噪声点比例、关键词分布等。
3. **算法洞察**（algorithm_insights）：从方法论角度分析 DBSCAN 的聚类质量，包括参数选择的影响、密度可达性的意义、与 K-means 的对比等。
4. **学术价值**（academic_value）：说明 DBSCAN 在异常检测、噪声数据处理等领域的学术应用价值。
5. **总结**（summary）：一段话的综合总结。

请严格按照以下 JSON 格式输出（不要输出其他内容）：
```json
{
  "overview": "分析综述内容",
  "key_findings": ["发现1", "发现2", "发现3"],
  "algorithm_insights": ["洞察1", "洞察2"],
  "academic_value": "学术价值描述",
  "summary": "综合总结"
}
```"""
    },
}


async def _generate_overview_with_llm(algorithm: str, summary_text: str) -> Optional[Dict]:
    """
    调用 LLM 生成分析概览

    Args:
        algorithm: 算法名称
        summary_text: 数据摘要

    Returns:
        LLM 生成的结构化概览数据，失败返回 None
    """
    prompt_config = ALGORITHM_PROMPTS.get(algorithm)
    if not prompt_config:
        return None

    full_prompt = f"""以下是一次数据分析的原始结果数据：

---
{summary_text}
---

{prompt_config['task']}"""

    result_text = await _call_llm(
        prompt=full_prompt,
        system_prompt=prompt_config["system"]
    )

    if not result_text:
        return None

    # 解析 JSON 响应
    try:
        # 尝试提取 JSON 块
        if "```json" in result_text:
            json_str = result_text.split("```json")[1].split("```")[0].strip()
        elif "```" in result_text:
            json_str = result_text.split("```")[1].split("```")[0].strip()
        else:
            json_str = result_text.strip()

        parsed = json.loads(json_str)

        # 验证必要字段
        overview = parsed.get("overview", "")
        key_findings = parsed.get("key_findings", [])
        algorithm_insights = parsed.get("algorithm_insights", [])
        academic_value = parsed.get("academic_value", "")
        summary = parsed.get("summary", "")

        if overview and key_findings:
            return {
                "overview": overview,
                "key_findings": key_findings,
                "algorithm_insights": algorithm_insights,
                "academic_value": academic_value,
                "summary": summary,
            }
        else:
            logger.warning(f"LLM 返回的 JSON 缺少必要字段")
            return None

    except (json.JSONDecodeError, IndexError, KeyError) as e:
        logger.warning(f"LLM 返回内容解析失败: {e}")
        return None


# ==================== 主入口函数 ====================

async def generate_single_analysis_overview(
    knowledge_base_id: int,
    user_id: int,
    algorithm: str,
    analysis_data: Dict,
    db,
    llm_api_key: Optional[str] = None
) -> Dict:
    """
    为单个算法生成分析概览并保存到数据库

    流程：
    1. 用静态模板提取数据摘要
    2. 调用 Qwen3.6-plus 大模型生成专业分析
    3. LLM 失败时降级为静态模板

    Args:
        knowledge_base_id: 知识库ID
        user_id: 用户ID
        algorithm: 算法名称（kmeans/sentiment/network/regression/dbscan）
        analysis_data: 分析结果数据
        db: 数据库会话
        llm_api_key: LLM API密钥（可选，目前使用内置配置）

    Returns:
        Dict: 生成结果
    """
    try:
        from models.models import AnalysisOverview

        algorithm_names = {
            "kmeans": "K-means聚类分析",
            "sentiment": "情感分析",
            "network": "语义网络分析",
            "regression": "回归分析",
            "dbscan": "DBSCAN聚类分析"
        }

        algorithm_name = algorithm_names.get(algorithm, algorithm)
        title = f"{algorithm_name}概览"

        # 1. 先用静态模板提取数据摘要
        summary_text = _summarize_analysis_data(algorithm, analysis_data)

        # 2. 尝试调用 LLM 生成专业分析
        llm_result = await _generate_overview_with_llm(algorithm, summary_text)

        # 3. 如果 LLM 成功，使用 LLM 结果；否则降级为静态模板
        if llm_result:
            overview_content = llm_result["overview"]
            key_findings = llm_result["key_findings"]
            algorithm_insights = llm_result["algorithm_insights"]
            academic_value = llm_result["academic_value"]
            summary = llm_result["summary"]
            logger.info(f"LLM 分析概览生成成功: algorithm={algorithm}")
        else:
            logger.info(f"LLM 生成失败或不可用，使用静态模板: algorithm={algorithm}")
            overview_content, key_findings, algorithm_insights, academic_value, summary = \
                _build_static_overview(algorithm, analysis_data)

        # 4. 保存到数据库
        overview = AnalysisOverview(
            user_id=user_id,
            knowledge_base_id=knowledge_base_id,
            analysis_result_preview_id="0",
            title=title,
            overview_content=overview_content,
            overview=overview_content[:200] if overview_content else None,
            algorithms=json.dumps([algorithm]),
            analysis_date=datetime.now()
        )

        db.add(overview)
        db.commit()
        db.refresh(overview)

        overview.analysis_result_preview_id = str(overview.id)
        db.commit()

        logger.info(f"单算法概览生成成功: algorithm={algorithm}, id={overview.id}, source={'LLM' if llm_result else 'static'}")

        return {
            "success": True,
            "overview_id": overview.id,
            "algorithm": algorithm,
            "message": f"{algorithm_name}概览生成成功",
            "key_findings": key_findings,
            "algorithm_insights": algorithm_insights,
            "academic_value": academic_value,
            "summary": summary
        }

    except Exception as e:
        logger.error(f"生成单算法概览失败: {e}")
        return {
            "success": False,
            "algorithm": algorithm,
            "error": str(e)
        }


# ==================== 静态模板降级方案 ====================

def _build_static_overview(algorithm: str, analysis_data: Dict) -> Tuple[str, list, list, str, str]:
    """静态模板降级方案：当 LLM 不可用时使用"""
    try:
        if algorithm == "kmeans":
            return _build_kmeans_overview(analysis_data)
        elif algorithm == "sentiment":
            return _build_sentiment_overview(analysis_data)
        elif algorithm == "network":
            return _build_network_overview(analysis_data)
        elif algorithm == "regression":
            return _build_regression_overview(analysis_data)
        elif algorithm == "dbscan":
            return _build_dbscan_overview(analysis_data)
        else:
            content = f"分析算法: {algorithm}，数据已保存。"
            return content, [], [], "", content
    except Exception as e:
        logger.error(f"构建静态概览内容失败: {e}")
        content = f"概览生成过程中出现错误: {str(e)}"
        return content, [], [], "", content


def _build_kmeans_overview(data: Dict) -> Tuple[str, list, list, str, str]:
    """构建K-means聚类分析概览（静态模板）"""
    parts, key_findings, algorithm_insights = [], [], []
    article_count = data.get('article_count', 0)
    k_value = data.get('k_value', 0)
    clusters = data.get('clusters', [])

    if article_count:
        parts.append(f"共分析 {article_count} 篇文章")
    if k_value:
        parts.append(f"聚类数量 K={k_value}")

    total_in_clusters, cluster_sizes, top_keywords_all = 0, [], []
    if isinstance(clusters, list) and clusters:
        for c in clusters:
            if isinstance(c, dict):
                size = c.get('size', c.get('article_count', 0))
                total_in_clusters += size
                cluster_sizes.append(size)
                keywords = c.get('top_keywords', c.get('keywords', []))
                if isinstance(keywords, list):
                    top_keywords_all.extend([k if isinstance(k, str) else str(k) for k in keywords[:3]])
        parts.append(f"生成 {len(clusters)} 个聚类")
        key_findings.append(f"数据被分为 {len(clusters)} 个语义聚类，共覆盖 {total_in_clusters} 篇文章")
        if cluster_sizes:
            max_size, min_size = max(cluster_sizes), min(cluster_sizes)
            key_findings.append(f"最大聚类 {max_size} 篇，最小聚类 {min_size} 篇，差异 {max_size - min_size} 篇")
        if top_keywords_all:
            key_findings.append(f"跨聚类核心关键词：{'、'.join(list(dict.fromkeys(top_keywords_all))[:8])}")
        algorithm_insights.append(f"K-means 将文章按语义相似度分为 {k_value} 个簇")
    else:
        parts.append("聚类结果已生成")

    overview = "，".join(parts) + "。" if parts else "K-means聚类分析完成。"
    academic_value = "K-means聚类通过无监督学习揭示文本内在结构，适合发现潜在主题分布模式。"
    summary = overview + (f" {key_findings[0]}。" if key_findings else "")
    return overview, key_findings, algorithm_insights, academic_value, summary


def _build_sentiment_overview(data: Dict) -> Tuple[str, list, list, str, str]:
    """构建情感分析概览（静态模板）"""
    parts, key_findings, algorithm_insights = [], [], []
    article_count = data.get('article_count', 0)
    if article_count:
        parts.append(f"共分析 {article_count} 篇文章")

    sentiment_data = data.get("sentiment_trend_data", {})
    if isinstance(sentiment_data, str):
        try: sentiment_data = json.loads(sentiment_data)
        except: sentiment_data = {}
    distribution = {}
    if isinstance(sentiment_data, dict):
        distribution = sentiment_data.get("data_quality", {}).get("sentiment_distribution", {})

    if distribution:
        total = sum(distribution.values())
        if total > 0:
            pos, neg, neu = distribution.get("positive", 0), distribution.get("negative", 0), distribution.get("neutral", 0)
            pos_pct, neg_pct, neu_pct = pos/total*100, neg/total*100, neu/total*100
            parts.append(f"正面 {pos_pct:.1f}%，负面 {neg_pct:.1f}%，中立 {neu_pct:.1f}%")
            dominant = "正面" if pos_pct > neg_pct and pos_pct > neu_pct else ("负面" if neg_pct > pos_pct and neg_pct > neu_pct else "中立")
            key_findings.append(f"整体情感倾向以{dominant}为主，正面与负面比例为 {pos_pct:.1f}:{neg_pct:.1f}")
            algorithm_insights.append(f"情感分析基于BERT模型的5级情感分类，并结合领域规则校正")

    overview = "，".join(parts) + "。" if parts else "情感分析完成。"
    academic_value = "情感分析采用深度学习结合领域知识图谱，量化舆情走向、发现潜在风险与机遇。"
    summary = overview + (f" {key_findings[0]}。" if key_findings else "")
    return overview, key_findings, algorithm_insights, academic_value, summary


def _build_network_overview(data: Dict) -> Tuple[str, list, list, str, str]:
    """构建语义网络分析概览（静态模板，文科研究视角）"""
    parts, key_findings, algorithm_insights = [], [], []
    nodes, links, categories = data.get('nodes', []), data.get('links', []), data.get('categories', [])
    node_count = len(nodes) if isinstance(nodes, list) else 0
    link_count = len(links) if isinstance(links, list) else 0
    cat_count = len(categories) if isinstance(categories, list) else 0

    if node_count: parts.append(f"网络包含 {node_count} 个关键词节点")
    if link_count: parts.append(f"{link_count} 条共现关系边")
    if cat_count: parts.append(f"{cat_count} 个语义社区")

    if node_count and link_count:
        density = 2 * link_count / max(node_count * (node_count - 1), 1)
        key_findings.append(f"网络密度为 {density:.4f}，反映文本语料中关键词共现关系{'紧密，议题间关联度较高' if density > 0.1 else '较为稀疏，各议题相对独立'}")

    if isinstance(nodes, list) and nodes:
        top_nodes = sorted(nodes, key=lambda n: n.get('symbolSize', 0), reverse=True)[:5]
        top_names = [n.get('name', '') for n in top_nodes if n.get('name')]
        if top_names:
            kw_joined = "、".join(top_names)
            key_findings.append(f"网络核心节点为「{kw_joined}」，占据共现网络的中心位置，是文本语料中的舆论焦点或核心议题")

    if isinstance(categories, list) and categories:
        cat_names = [c.get('name', '') for c in categories[:5] if isinstance(c, dict) and c.get('name')]
        if cat_names:
            key_findings.append(f"社区发现识别出 {len(cat_names)} 个语义社区（{'、'.join(cat_names)}），反映了文本语料的多维度议题结构")

    if isinstance(links, list) and links:
        top_links = sorted(links, key=lambda l: l.get('value', 0), reverse=True)[:3]
        link_pairs = [f"{l.get('source', '')}—{l.get('target', '')}" for l in top_links if l.get('source') and l.get('target')]
        if link_pairs:
            key_findings.append(f"最强共现关系为 {'、'.join(link_pairs)}，揭示了文本中议题之间的深层关联")

    algorithm_insights.append("语义共现网络分析基于\"词频-逆文档频率\"（TF-IDF）提取核心关键词，通过共现矩阵构建网络拓扑，利用 Louvain 社区发现算法识别语义聚类")
    algorithm_insights.append("在传播学研究中，该方法可用于分析议程设置中的议题显著性、话语框架的结构特征、以及舆论焦点的演化规律")
    overview = "，".join(parts) + "。" if parts else "语义网络分析完成。"
    academic_value = "语义网络分析将文本数据转化为可视化知识图谱，适用于传播学中的议程设置研究、舆论学中的公众认知结构分析、数字人文中的知识关联挖掘，以及图书情报学中的文献主题演化追踪。"
    summary = overview + (f" {key_findings[0]}。" if key_findings else "")
    return overview, key_findings, algorithm_insights, academic_value, summary


def _build_regression_overview(data: Dict) -> Tuple[str, list, list, str, str]:
    """构建回归分析概览（静态模板）"""
    parts, key_findings, algorithm_insights = [], [], []
    article_count = data.get('article_count', 0)
    if article_count: parts.append(f"共分析 {article_count} 篇文章")

    regression_data = data.get('regression_result', {})
    if isinstance(regression_data, str):
        try: regression_data = json.loads(regression_data)
        except: regression_data = {}
    if isinstance(regression_data, dict):
        r_squared = regression_data.get('r_squared', regression_data.get('r2'))
        if r_squared is not None:
            parts.append(f"R²={r_squared:.4f}")
            key_findings.append(f"回归模型R²为 {r_squared:.4f}，{'拟合良好' if r_squared > 0.7 else '拟合一般' if r_squared > 0.4 else '拟合较差'}")
        p_value = regression_data.get('p_value', regression_data.get('pvalue'))
        if p_value is not None:
            key_findings.append(f"p={p_value:.4f}，{'显著' if p_value < 0.05 else '不显著'}")
        algorithm_insights.append("回归分析探讨文本特征与数值变量间的统计关系")

    overview = "，".join(parts) + "。" if parts else "回归分析完成。"
    academic_value = "回归分析通过统计建模量化变量间关系，为因果推断和预测提供依据。"
    summary = overview + (f" {key_findings[0]}。" if key_findings else "")
    return overview, key_findings, algorithm_insights, academic_value, summary


def _build_dbscan_overview(data: Dict) -> Tuple[str, list, list, str, str]:
    """构建DBSCAN聚类分析概览（静态模板）"""
    parts, key_findings, algorithm_insights = [], [], []
    article_count = data.get('article_count', 0)
    eps, min_samples = data.get('eps'), data.get('min_samples')
    clusters, noise_count = data.get('clusters', []), data.get('noise_count', 0)

    if article_count: parts.append(f"共分析 {article_count} 篇文章")
    if eps is not None: parts.append(f"ε={eps}")
    if min_samples is not None: parts.append(f"最小样本数={min_samples}")
    if isinstance(clusters, list) and clusters:
        parts.append(f"发现 {len(clusters)} 个聚类")
        key_findings.append(f"DBSCAN 自动识别出 {len(clusters)} 个密度可达聚类")
        if noise_count: key_findings.append(f"{noise_count} 篇文章为噪声点")
        algorithm_insights.append("DBSCAN 基于密度聚类，能发现任意形状的聚类并处理噪声数据")

    overview = "，".join(parts) + "。" if parts else "DBSCAN分析完成。"
    academic_value = "DBSCAN 能够发现任意形状聚类并处理噪声数据，适合主题边界模糊的文本聚类。"
    summary = overview + (f" {key_findings[0]}。" if key_findings else "")
    return overview, key_findings, algorithm_insights, academic_value, summary
