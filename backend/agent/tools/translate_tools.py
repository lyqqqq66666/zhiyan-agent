"""
翻译工具 - 使用 Qwen3.6-plus 进行翻译
"""

import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

# 语言代码到语言名称的映射
LANGUAGE_MAP = {
    'en': 'English',
    'zh': '中文',
    'ja': '日本語',
    'ko': '한국어',
    'fr': 'Français',
    'de': 'Deutsch',
    'es': 'Español',
    'ru': 'Русский',
    'ar': 'العربية',
    'pt': 'Português',
    'it': 'Italiano',
    'nl': 'Nederlands',
    'th': 'ภาษาไทย',
    'vi': 'Tiếng Việt',
}


def _translate_with_baidu(text: str, target_lang: str, source_lang: str = 'auto') -> Optional[str]:
    if target_lang != 'zh':
        return None

    try:
        from utils.baidu_translate_client import BaiduTranslateClient

        client = BaiduTranslateClient()
        result = client.translate_to_chinese(text, from_lang=source_lang or 'auto', use_proxy=False)
        if result.get('success'):
            return result.get('translated_text', '').strip()
        logger.warning("百度翻译兜底失败: %s", result.get('error'))
    except Exception as error:
        logger.warning("百度翻译兜底异常: %s", error)
    return None


async def translate_text(
    text: str,
    target_lang: str = 'en',
    source_lang: str = 'auto',
    preserve_formatting: bool = True
) -> Dict[str, Any]:
    """
    翻译文本
    
    Args:
        text: 需要翻译的文本
        target_lang: 目标语言代码 (en/zh/ja/ko/fr/de/es 等)
        source_lang: 源语言代码 (auto 表示自动检测)
        preserve_formatting: 是否保留原文格式
        
    Returns:
        翻译结果
    """
    qwen_error = None

    try:
        import litellm
        from config.llm_config import QWEN36_PLUS_CONFIG
        
        if not text or not text.strip():
            return {
                'success': False,
                'error': '翻译文本不能为空'
            }
        
        target_lang_name = LANGUAGE_MAP.get(target_lang, target_lang)
        
        # 构建翻译提示词
        system_prompt = f"""你是一个专业的翻译专家。请将用户提供的文本翻译成{target_lang_name}。

要求：
1. 准确传达原文含义
2. 保持专业术语的准确性
3. 译文要通顺自然，符合目标语言的表达习惯
{"4. 保留原文的格式（段落、列表、标题等）" if preserve_formatting else ""}
5. 如果原文是学术内容，保持学术风格

请直接输出翻译结果，不要添加任何解释或前缀。"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text}
        ]
        
        # 调用 Qwen3.6-plus
        response = await litellm.acompletion(
            model="openai/qwen3.6-plus",
            messages=messages,
            temperature=0.1,
            api_key=QWEN36_PLUS_CONFIG.get("api_key"),
            base_url=QWEN36_PLUS_CONFIG.get("base_url")
        )
        
        translated_text = response.choices[0].message.content
        
        # 过滤 think 标签
        import re
        translated_text = re.sub(r'<think>.*?</think>', '', translated_text, flags=re.DOTALL)
        translated_text = translated_text.strip()
        
        if translated_text:
            return {
                'success': True,
                'original': text,
                'translated': translated_text,
                'source_lang': source_lang,
                'target_lang': target_lang,
                'target_lang_name': target_lang_name,
                'provider': 'qwen3.6-plus',
            }
        
    except Exception as e:
        qwen_error = str(e)
        logger.error(f"Qwen 翻译失败: {e}")

    fallback_text = _translate_with_baidu(text, target_lang=target_lang, source_lang=source_lang)
    if fallback_text:
        return {
            'success': True,
            'original': text,
            'translated': fallback_text,
            'source_lang': source_lang,
            'target_lang': target_lang,
            'target_lang_name': LANGUAGE_MAP.get(target_lang, target_lang),
            'provider': 'baidu_translate',
        }

    return {
        'success': False,
        'error': qwen_error or '翻译失败'
    }


async def translate_article(
    title: str,
    content: str,
    target_lang: str = 'en',
    max_length: int = 5000
) -> Dict[str, Any]:
    """
    翻译文章
    
    Args:
        title: 文章标题
        content: 文章内容
        target_lang: 目标语言
        max_length: 最大翻译长度
        
    Returns:
        翻译结果
    """
    # 截断过长的内容
    if len(content) > max_length:
        content = content[:max_length] + "..."
    
    # 翻译标题
    title_result = await translate_text(title, target_lang)
    if not title_result.get('success'):
        return title_result
    
    # 翻译内容
    content_result = await translate_text(content, target_lang)
    if not content_result.get('success'):
        return content_result
    
    return {
        'success': True,
        'original_title': title,
        'translated_title': title_result.get('translated', ''),
        'original_content': content,
        'translated_content': content_result.get('translated', ''),
        'target_lang': target_lang,
        'target_lang_name': LANGUAGE_MAP.get(target_lang, target_lang),
        'provider': content_result.get('provider') or title_result.get('provider') or 'qwen3.6-plus',
    }


async def detect_language(text: str) -> Dict[str, Any]:
    """
    检测文本语言
    
    Args:
        text: 需要检测的文本
        
    Returns:
        语言检测结果
    """
    try:
        import litellm
        from config.llm_config import QWEN36_PLUS_CONFIG
        
        if not text or not text.strip():
            return {
                'success': False,
                'error': '文本不能为空'
            }
        
        # 截取前 200 字符进行检测
        sample = text[:200]
        
        messages = [
            {
                "role": "system",
                "content": "你是一个语言检测专家。请检测用户提供的文本是什么语言。只输出语言代码，不要其他内容。常用语言代码：en=英语, zh=中文, ja=日语, ko=韩语, fr=法语, de=德语, es=西班牙语, ru=俄语, ar=阿拉伯语"
            },
            {"role": "user", "content": sample}
        ]
        
        response = await litellm.acompletion(
            model="openai/qwen3.6-plus",
            messages=messages,
            temperature=0,
            api_key=QWEN36_PLUS_CONFIG.get("api_key"),
            base_url=QWEN36_PLUS_CONFIG.get("base_url")
        )
        
        lang_code = response.choices[0].message.content.strip().lower()
        
        return {
            'success': True,
            'language': lang_code,
            'language_name': LANGUAGE_MAP.get(lang_code, lang_code)
        }
        
    except Exception as e:
        logger.error(f"语言检测失败: {e}")
        return {
            'success': False,
            'error': str(e)
        }
