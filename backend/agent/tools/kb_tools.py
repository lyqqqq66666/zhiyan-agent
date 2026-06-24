"""
知识库工具 - 调用真实数据库进行知识库管理
"""

import logging
import json
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


async def create_knowledge_base(
    name: str,
    description: str = "",
    user_id: int = 1,
    is_default: bool = False,
) -> Dict[str, Any]:
    """
    创建知识库
    """
    try:
        from config.database import SessionLocal
        from models.models import KnowledgeBase, KnowledgeItem

        db = SessionLocal()
        try:
            existing = db.query(KnowledgeBase).filter(
                KnowledgeBase.user_id == user_id,
                KnowledgeBase.name == name,
            ).first()

            if existing:
                return {
                    "success": False,
                    "error": "知识库名称已存在",
                    "kb_id": existing.knowledge_base_id,
                }

            if is_default:
                db.query(KnowledgeBase).filter(
                    KnowledgeBase.user_id == user_id
                ).update({"is_default": False})

            kb = KnowledgeBase(
                user_id=user_id,
                name=name,
                description=description,
                is_default=is_default,
            )
            db.add(kb)
            db.commit()
            db.refresh(kb)

            return {
                "success": True,
                "kb_id": kb.knowledge_base_id,
                "kb_name": kb.name,
                "description": kb.description or "",
            }
        finally:
            db.close()
    except Exception as e:
        logger.error(f"创建知识库失败: {e}")
        return {"success": False, "error": str(e)}


async def list_knowledge_bases(user_id: int = 1) -> List[Dict[str, Any]]:
    """
    获取知识库列表
    
    Args:
        user_id: 用户ID
        
    Returns:
        知识库列表
    """
    try:
        from config.database import SessionLocal
        from models.models import KnowledgeBase, KnowledgeItem
        
        db = SessionLocal()
        try:
            kbs = db.query(KnowledgeBase).filter(
                KnowledgeBase.user_id == user_id
            ).all()
            
            result = []
            for kb in kbs:
                article_count = db.query(KnowledgeItem).filter(
                    KnowledgeItem.knowledge_base_id == kb.knowledge_base_id
                ).count()
                result.append({
                    "id": kb.knowledge_base_id,
                    "name": kb.name,
                    "description": kb.description or "",
                    "article_count": article_count,
                    "created_at": kb.created_at.isoformat() if kb.created_at else None,
                })
            
            logger.info(f"获取到 {len(result)} 个知识库")
            return result
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"获取知识库列表失败: {e}")
        return []


async def get_knowledge_base_detail(kb_id: int) -> Optional[Dict[str, Any]]:
    """
    获取知识库详情
    
    Args:
        kb_id: 知识库ID
        
    Returns:
        知识库详情
    """
    try:
        from config.database import SessionLocal
        from models.models import KnowledgeBase, KnowledgeItem
        
        db = SessionLocal()
        try:
            kb = db.query(KnowledgeBase).filter(
                KnowledgeBase.knowledge_base_id == kb_id
            ).first()
            
            if not kb:
                return None
            
            # 获取文章列表
            items = db.query(KnowledgeItem).filter(
                KnowledgeItem.knowledge_base_id == kb_id
            ).all()
            
            articles = []
            for item in items:
                articles.append({
                    "item_id": item.item_id,
                    "title": item.title,
                    "status": item.status,
                    "created_at": item.created_at.isoformat() if item.created_at else None,
                })
            
            return {
                "id": kb.knowledge_base_id,
                "name": kb.name,
                "description": kb.description or "",
                "article_count": kb.article_count or 0,
                "articles": articles,
                "created_at": kb.created_at.isoformat() if kb.created_at else None,
            }
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"获取知识库详情失败: {e}")
        return None


async def read_knowledge_base_summary(kb_id: int) -> Dict[str, Any]:
    """
    精读知识库 - 生成知识库摘要
    
    Args:
        kb_id: 知识库ID
        
    Returns:
        知识库摘要
    """
    try:
        from config.database import SessionLocal
        from models.models import KnowledgeBase, KnowledgeItem
        
        db = SessionLocal()
        try:
            kb = db.query(KnowledgeBase).filter(
                KnowledgeBase.knowledge_base_id == kb_id
            ).first()
            
            if not kb:
                return {"error": "知识库不存在"}
            
            # 获取文章列表
            items = db.query(KnowledgeItem).filter(
                KnowledgeItem.knowledge_base_id == kb_id
            ).all()
            
            if not items:
                return {
                    "kb_id": kb_id,
                    "kb_name": kb.name,
                    "article_count": 0,
                    "summary": "知识库为空，请先添加文章",
                }
            
            # 收集文章标题和内容摘要
            titles = []
            contents = []
            for item in items:
                titles.append(item.title)
                # 取前200字作为摘要
                content = item.clean_content or item.content or ""
                if content:
                    contents.append(content[:200])

            summary = f"知识库「{kb.name}」包含 {len(items)} 篇文章。"
            structured_summary = {
                "core_points": [],
                "controversies": [],
                "next_steps": [],
            }

            if titles:
                summary += f"\n\n主要文章：\n"
                for i, title in enumerate(titles[:5], 1):
                    summary += f"{i}. {title}\n"
                if len(titles) > 5:
                    summary += f"...还有 {len(titles) - 5} 篇文章\n"

            if contents:
                try:
                    from ..llm import get_agent_llm
                    from langchain_core.messages import HumanMessage, SystemMessage

                    llm = get_agent_llm(temperature=0.2, max_tokens=1200)
                    prompt = (
                        "你是文科学术研究助手。请根据给定知识库材料，输出三部分："
                        "1. 核心观点 2-4 条；2. 主要争议点 1-3 条；3. 建议下一步研究动作 2-3 条。"
                        "请使用中文，输出 JSON，格式为"
                        '{"core_points":[""],"controversies":[""],"next_steps":[""]}。'
                    )
                    material = "\n\n".join(
                        f"标题：{title}\n摘要：{content}"
                        for title, content in zip(titles[:8], contents[:8])
                    )
                    response = await llm.ainvoke([
                        SystemMessage(content=prompt),
                        HumanMessage(content=material),
                    ])

                    import json
                    import re

                    parsed = None
                    try:
                        parsed = json.loads(response.content)
                    except Exception:
                        match = re.search(r'\{.*\}', response.content, re.DOTALL)
                        if match:
                            parsed = json.loads(match.group())

                    if parsed:
                        structured_summary = {
                            "core_points": parsed.get("core_points", [])[:4],
                            "controversies": parsed.get("controversies", [])[:3],
                            "next_steps": parsed.get("next_steps", [])[:3],
                        }
                        if structured_summary["core_points"]:
                            summary += "\n\n核心观点：\n"
                            for idx, point in enumerate(structured_summary["core_points"], 1):
                                summary += f"{idx}. {point}\n"
                        if structured_summary["controversies"]:
                            summary += "\n争议点：\n"
                            for idx, point in enumerate(structured_summary["controversies"], 1):
                                summary += f"{idx}. {point}\n"
                except Exception as llm_error:
                    logger.warning(f"LLM 精读摘要生成失败，回退到基础摘要: {llm_error}")
            
            return {
                "kb_id": kb_id,
                "kb_name": kb.name,
                "article_count": len(items),
                "titles": titles,
                "structured_summary": structured_summary,
                "summary": summary,
            }
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"精读知识库失败: {e}")
        return {"error": str(e)}


async def collect_articles_to_kb(
    article_ids: List[int],
    kb_id: int,
    user_id: int = 1
) -> Dict[str, Any]:
    """
    收藏文章到知识库
    
    Args:
        article_ids: 文章ID列表
        kb_id: 知识库ID
        user_id: 用户ID
        
    Returns:
        操作结果
    """
    try:
        from config.database import SessionLocal
        from models.models import IndexTask, News, NewsCollection, KnowledgeItem, KnowledgeBase
        from datetime import datetime
        from sqlalchemy import text
        import uuid

        db = SessionLocal()
        try:
            # 检查知识库是否存在
            kb = db.query(KnowledgeBase).filter(
                KnowledgeBase.knowledge_base_id == kb_id,
                KnowledgeBase.user_id == user_id,
            ).first()
            
            if not kb:
                return {"success": False, "error": "知识库不存在"}
            
            collected_count = 0
            skipped_ids: List[int] = []
            for article_id in article_ids:
                news = db.query(News).filter(News.id == article_id).first()
                if not news:
                    skipped_ids.append(article_id)
                    continue

                existing_item = db.query(KnowledgeItem).filter(
                    KnowledgeItem.knowledge_base_id == kb_id,
                    KnowledgeItem.news_id == article_id
                ).first()

                if existing_item:
                    skipped_ids.append(article_id)
                    continue

                content = news.content_text_clean or news.content_text or ""

                insert_sql = text("""
                    INSERT INTO knowledge_items
                    (knowledge_base_id, title, content, clean_content, source_type, source_url,
                     source_title, source_publisher, source_date, file_type, news_id, status, created_at, updated_at)
                    VALUES (:kb_id, :title, :content, :clean_content, :source_type, :source_url,
                           :source_title, :source_publisher, :source_date, :file_type, :news_id, :status, NOW(), NOW())
                """)

                db.execute(insert_sql, {
                    "kb_id": kb_id,
                    "title": news.title,
                    "content": content,
                    "clean_content": news.content_text_clean,
                    "source_type": "news",
                    "source_url": news.detail_url,
                    "source_title": news.title,
                    "source_publisher": news.name,
                    "source_date": news.publish_time,
                    "file_type": "news",
                    "news_id": news.id,
                    "status": "pending",
                })

                item_id = db.execute(text("SELECT LAST_INSERT_ID()")).scalar()
                kb.version = (kb.version or 0) + 1

                db.add(IndexTask(
                    task_id=str(uuid.uuid4()),
                    knowledge_base_id=kb_id,
                    document_id=item_id,
                    task_type="add",
                    status="pending",
                ))

                collection = db.query(NewsCollection).filter(
                    NewsCollection.user_id == user_id,
                    NewsCollection.news_id == article_id,
                ).first()
                if not collection:
                    db.add(NewsCollection(
                        user_id=user_id,
                        news_id=article_id,
                        created_at=datetime.now(),
                    ))

                collected_count += 1

            db.commit()
            
            logger.info(f"成功收藏 {collected_count} 篇文章到知识库 {kb_id}")
            return {
                "success": True,
                "collected_count": collected_count,
                "kb_id": kb_id,
                "kb_name": kb.name,
                "skipped_ids": skipped_ids,
            }
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"收藏文章失败: {e}")
        return {"success": False, "error": str(e)}


async def get_kb_articles_for_reading(
    kb_id: int,
    article_ids: Optional[List[int]] = None,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    """读取知识库文章，支持指定条目列表。"""
    try:
        from config.database import SessionLocal
        from models.models import KnowledgeItem

        db = SessionLocal()
        try:
            query = db.query(KnowledgeItem).filter(KnowledgeItem.knowledge_base_id == kb_id)
            if article_ids:
                query = query.filter(KnowledgeItem.item_id.in_(article_ids))
            items = query.order_by(KnowledgeItem.created_at.desc()).limit(limit).all()
            return [
                {
                    "item_id": item.item_id,
                    "title": item.title,
                    "content": (item.clean_content or item.content or "")[:4000],
                    "source_title": item.source_title or item.title,
                    "source_publisher": item.source_publisher or "",
                    "source_date": item.source_date or "",
                    "news_id": item.news_id,
                }
                for item in items
            ]
        finally:
            db.close()
    except Exception as e:
        logger.error(f"读取知识库文章失败: {e}")
        return []


async def _llm_json_response(system_prompt: str, user_prompt: str) -> Optional[Dict[str, Any]]:
    try:
        from langchain_core.messages import HumanMessage, SystemMessage
        from ..llm import get_agent_llm

        llm = get_agent_llm(temperature=0.2, max_tokens=1800)
        response = await llm.ainvoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ])
        content = response.content if isinstance(response.content, str) else str(response.content)
        try:
            return json.loads(content)
        except Exception:
            import re

            match = re.search(r"\{.*\}", content, re.DOTALL)
            if match:
                return json.loads(match.group())
    except Exception as e:
        logger.warning(f"LLM 结构化输出失败: {e}")
    return None


async def explain_kb_articles(
    kb_id: int,
    question: str,
    article_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """围绕问题解释知识库文章。"""
    articles = await get_kb_articles_for_reading(kb_id, article_ids=article_ids)
    if not articles:
        return {"core_points": [], "controversies": [], "evidence": [], "summary": "没有找到可解释的文章。"}

    material = "\n\n".join(
        f"文章{i+1}：{item['title']}\n来源：{item.get('source_publisher', '')}\n内容：{item['content'][:1200]}"
        for i, item in enumerate(articles[:6])
    )
    parsed = await _llm_json_response(
        system_prompt=(
            "你是文科学术研究助手。请基于给定材料和用户问题，输出 JSON："
            '{"summary":"","core_points":[],"controversies":[],"evidence":[{"title":"","quote":"","reason":""}]}。'
            "evidence 中 quote 控制在 40 字内，用中文概括，不要抄长文。"
        ),
        user_prompt=f"用户问题：{question or '请解释这些文章'}\n\n材料：\n{material}",
    )
    if parsed:
        return {
            "summary": parsed.get("summary", ""),
            "core_points": parsed.get("core_points", [])[:4],
            "controversies": parsed.get("controversies", [])[:3],
            "evidence": parsed.get("evidence", [])[:5],
            "articles": articles,
        }

    return {
        "summary": f"已读取 {len(articles)} 篇文章，可进一步围绕具体问题深挖。",
        "core_points": [item["title"] for item in articles[:4]],
        "controversies": [],
        "evidence": [],
        "articles": articles,
    }


async def compare_kb_articles(
    kb_id: int,
    article_ids: List[int],
    question: Optional[str] = None,
) -> Dict[str, Any]:
    """比较多篇知识库文章的异同。"""
    articles = await get_kb_articles_for_reading(kb_id, article_ids=article_ids, limit=max(len(article_ids), 2))
    if len(articles) < 2:
        return {"common_points": [], "differences": [], "controversies": [], "evidence": []}

    material = "\n\n".join(
        f"文章{i+1}：{item['title']}\n内容：{item['content'][:1000]}"
        for i, item in enumerate(articles[:6])
    )
    parsed = await _llm_json_response(
        system_prompt=(
            "你是文科学术研究助手。请比较多篇材料并输出 JSON："
            '{"common_points":[],"differences":[],"controversies":[],"evidence":[{"title":"","reason":""}]}.'
        ),
        user_prompt=f"比较问题：{question or '请比较这些文章的异同'}\n\n材料：\n{material}",
    )
    if parsed:
        return {
            "common_points": parsed.get("common_points", [])[:4],
            "differences": parsed.get("differences", [])[:4],
            "controversies": parsed.get("controversies", [])[:3],
            "evidence": parsed.get("evidence", [])[:5],
            "articles": articles,
        }
    return {
        "common_points": [item["title"] for item in articles[:2]],
        "differences": [],
        "controversies": [],
        "evidence": [],
        "articles": articles,
    }


async def expand_kb_topic(kb_id: int, query: str) -> Dict[str, Any]:
    """围绕知识库主题做站内外扩展。"""
    local_articles = await get_kb_articles_for_reading(kb_id, limit=8)
    local_results = [
        {
            "id": item["item_id"],
            "title": item["title"],
            "summary": item["content"][:160],
            "publisher": item.get("source_publisher", ""),
            "publishDate": item.get("source_date", ""),
            "origin": "knowledge_base",
            "language": "zh",
        }
        for item in local_articles
        if query[:8] in item["title"] or query[:8] in item["content"]
    ]
    from .search_tools import hybrid_search

    external = await hybrid_search(query=query, local_limit=5, external_limit=5, search_scope="external")
    return {
        "local_results": local_results,
        "external_results": external.get("external_results", []),
    }


async def rag_answer_for_kb(
    kb_id: int,
    question: str,
    article_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """第一版证据化问答，先基于知识库文章内容生成。"""
    result = await explain_kb_articles(kb_id, question, article_ids=article_ids)
    return {
        "answer": result.get("summary", ""),
        "evidence": result.get("evidence", []),
        "core_points": result.get("core_points", []),
        "controversies": result.get("controversies", []),
    }
