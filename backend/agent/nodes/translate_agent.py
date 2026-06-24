"""
翻译节点 - Translate Agent
使用 Qwen3.6-plus 进行真实翻译
"""

import logging
from langchain_core.messages import AIMessage
from ..state import AgentState

logger = logging.getLogger(__name__)


async def _get_news_article(article_id: int):
    try:
        from config.database import SessionLocal
        from models.models import News

        db = SessionLocal()
        try:
            news = db.query(News).filter(News.id == article_id).first()
            if not news:
                return None
            return {
                "id": news.id,
                "title": news.title or "",
                "content": news.content_text_clean or news.content_text or "",
                "source": news.name or "",
                "date": news.publish_time or "",
            }
        finally:
            db.close()
    except Exception as e:
        logger.error(f"读取文章正文失败: {e}")
        return None


async def translate_agent(state: AgentState) -> AgentState:
    """
    翻译 Agent（真实版本）
    使用 Qwen3.6-plus 进行文本翻译
    """
    target_lang = state.get("translate_target_lang", "zh")
    messages = state.get("messages", [])
    context_payload = state.get("context_payload") or {}
    
    # 获取需要翻译的内容
    user_input = ""
    if messages:
        last_msg = messages[-1]
        user_input = last_msg.content if hasattr(last_msg, "content") else str(last_msg)

    article_id = context_payload.get("news_id") or context_payload.get("article_id")
    article_title = context_payload.get("article_title") or ""
    article_content = context_payload.get("article_content") or ""
    article_source = context_payload.get("article_source") or ""
    article_date = context_payload.get("article_date") or ""

    if article_id and not article_content:
        article = await _get_news_article(int(article_id))
        if article:
            article_title = article.get("title", "")
            article_content = article.get("content", "")
            article_source = article.get("source", "")
            article_date = article.get("date", "")
    
    if not article_content and (not user_input or not user_input.strip()):
        return {
            **state,
            "messages": [AIMessage(content="请提供需要翻译的文本，或者先选择一篇英文文章。")],
            "recommended_actions": ["输入翻译内容"],
        }
    
    try:
        from ..tools import translate_text, translate_article, LANGUAGE_MAP
        
        translation_subject = article_title or (user_input[:40] if user_input else "文本")
        logger.info(f"开始翻译: target_lang={target_lang}, subject={translation_subject}")
        
        if article_content:
            result = await translate_article(
                title=article_title or "未命名文章",
                content=article_content,
                target_lang=target_lang,
            )
        else:
            result = await translate_text(
                text=user_input,
                target_lang=target_lang,
                source_lang='auto',
                preserve_formatting=True
            )
        
        if result.get('success'):
            translated = result.get('translated_content') or result.get('translated', '')
            translated_title = result.get('translated_title', '')
            source_lang = result.get('source_lang', 'auto')
            target_lang_name = result.get('target_lang_name', target_lang)
            original_text = article_content or user_input
            
            result_text = (
                f"✅ 翻译完成 ({target_lang_name})\n\n"
                f"**原文：**\n{original_text[:500]}\n\n"
                f"**译文：**\n{translated}\n\n"
                f"如果需要调整翻译风格或术语，请告诉我。"
            )
            
            return {
                **state,
                "translate_result": translated,
                "messages": [AIMessage(content=result_text)],
                "recommended_actions": [
                    "调整翻译风格",
                    "保存译文",
                    "继续翻译其他内容",
                    "翻译为其他语言",
                ],
                "cards": [
                    {
                        "type": "translation",
                        "title": translated_title or article_title or f"翻译结果 ({target_lang_name})",
                        "summary": (
                            f"{article_source} · {article_date}" if article_source or article_date
                            else f"翻译结果 ({target_lang_name})"
                        ),
                        "original": original_text,
                        "translated": translated,
                        "translated_title": translated_title,
                        "original_title": article_title,
                        "source_lang": source_lang,
                        "target_lang": target_lang,
                        "actions": [
                            {"label": "复制译文", "action": "copy"},
                            {"label": "保存到知识库", "action": "save"},
                            {"label": "翻译为中文", "action": "translate_zh"},
                            {"label": "翻译为英文", "action": "translate_en"},
                        ],
                    }
                ],
            }
        else:
            error_msg = result.get('error', '未知错误')
            logger.error(f"翻译失败: {error_msg}")
            
            return {
                **state,
                "messages": [AIMessage(content=f"❌ 翻译失败: {error_msg}\n\n请稍后重试。")],
                "recommended_actions": ["重试翻译", "检查网络连接"],
            }
            
    except Exception as e:
        logger.error(f"翻译异常: {e}")
        return {
            **state,
            "messages": [AIMessage(content=f"❌ 翻译过程中发生错误: {str(e)}\n\n请稍后重试。")],
            "recommended_actions": ["重试翻译"],
        }
