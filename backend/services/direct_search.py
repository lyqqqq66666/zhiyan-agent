"""
直接搜索脚本：不经过 LLM，直接调用搜索 API + requests 抓取正文
用于知砚爬虫智能体，大幅降低 token 消耗

搜索降级策略：Tavily → Bing RSS → Google News RSS
"""
import re
import os
import logging
import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Optional
from datetime import datetime
from urllib.parse import urlparse, unquote

logger = logging.getLogger(__name__)

# 请求头
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
}

DOI_METADATA_HEADERS = {
    **HEADERS,
    'Accept': 'application/vnd.citationstyles.csl+json, application/json;q=0.9, text/html;q=0.8',
}

# 中文新闻源域名（优先爬取正文）
CHINESE_NEWS_DOMAINS = [
    'people.com.cn', 'xinhuanet.com', 'chinadaily.com.cn',
    'thepaper.cn', 'caixin.com', 'yicai.com', '21jingji.com',
    'jiemian.com', 'cls.cn', 'stcn.com', 'stockstar.com',
    'gov.cn', 'cctv.com', 'cankaoxiaoxi.com',
    'bbc.com', 'reuters.com', 'rfi.fr',
]


def search_news(keywords: str, max_results: int = 10) -> List[Dict]:
    """
    搜索新闻（多引擎降级：百度 → Bing → DuckDuckGo → Google）
    
    Args:
        keywords: 搜索关键词
        max_results: 最大返回数量
    
    Returns:
        [{title, url, source, publish_date, snippet}, ...]
    """
    # 优先尝试百度（国内最稳定）
    results = _search_baidu(keywords, max_results)
    if results:
        return results
    
    # 降级到 Bing
    results = _search_bing(keywords, max_results)
    if results:
        return results
    
    # 降级到 DuckDuckGo
    results = _search_ddg(keywords, max_results)
    if results:
        return results
    
    # 降级到 Google
    results = _search_google(keywords, max_results)
    return results


def _search_baidu(keywords: str, max_results: int) -> List[Dict]:
    """百度搜索（国内最稳定）"""
    try:
        url = "https://www.baidu.com/s"
        params = {
            'wd': keywords,
            'rn': max_results,
            'tn': 'news',
            'rtt': 1,  # 只搜索新闻
            'bsst': 1,
        }
        
        resp = requests.get(url, params=params, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        resp.encoding = 'utf-8'
        
        soup = BeautifulSoup(resp.text, 'html.parser')
        
        articles = []
        # 百度新闻搜索结果
        for item in soup.find_all('div', class_=re.compile(r'result|result-op', re.I)):
            # 提取标题
            title_tag = item.find('h3') or item.find('a')
            if not title_tag:
                continue
            title = title_tag.get_text(strip=True)
            
            # 提取链接
            link_tag = item.find('a', href=True)
            url = link_tag['href'] if link_tag else ''
            
            # 提取来源和时间
            source = ''
            pub_date = ''
            source_tag = item.find('span', class_=re.compile(r'source|author|c-color-gray', re.I))
            if source_tag:
                source_text = source_tag.get_text(strip=True)
                # 格式通常是 "来源 - 时间"
                parts = re.split(r'\s*[-–—]\s*', source_text)
                if len(parts) >= 1:
                    source = parts[0]
                if len(parts) >= 2:
                    pub_date = parts[1]
            
            # 提取摘要
            snippet = ''
            snippet_tag = item.find('span', class_=re.compile(r'content-right|c-gap-top-small', re.I))
            if snippet_tag:
                snippet = snippet_tag.get_text(strip=True)[:300]
            
            if title and url:
                articles.append({
                    'title': title,
                    'url': url,
                    'source': source or '百度新闻',
                    'publish_date': pub_date,
                    'snippet': snippet,
                })
            
            if len(articles) >= max_results:
                break
        
        logger.info(f"百度搜索 '{keywords}' 返回 {len(articles)} 条结果")
        return articles
        
    except Exception as e:
        logger.warning(f"百度搜索失败: {e}")
        return []


def _search_ddg(keywords: str, max_results: int) -> List[Dict]:
    """DuckDuckGo 搜索"""
    try:
        from duckduckgo_search import DDGS
        
        with DDGS(timeout=15) as ddgs:
            results = list(ddgs.news(keywords, max_results=max_results))
        
        articles = []
        for r in results:
            articles.append({
                'title': r.get('title', ''),
                'url': r.get('url', ''),
                'source': r.get('source', ''),
                'publish_date': r.get('date', ''),
                'snippet': r.get('body', ''),
            })
        
        logger.info(f"DuckDuckGo 搜索 '{keywords}' 返回 {len(articles)} 条结果")
        return articles
        
    except Exception as e:
        logger.warning(f"DuckDuckGo 搜索失败: {e}")
        return []


def _search_bing(keywords: str, max_results: int) -> List[Dict]:
    """Bing 搜索（降级方案）"""
    try:
        url = f"https://www.bing.com/news/search?q={keywords}&format=rss"
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        
        soup = BeautifulSoup(resp.text, 'html.parser')
        items = soup.find_all('item')[:max_results]
        
        articles = []
        for item in items:
            title = item.find('title').get_text(strip=True) if item.find('title') else ''
            link = item.find('link').get_text(strip=True) if item.find('link') else ''
            source = item.find('source').get_text(strip=True) if item.find('source') else ''
            pub_date = item.find('pubdate').get_text(strip=True) if item.find('pubdate') else ''
            desc = item.find('description').get_text(strip=True) if item.find('description') else ''
            
            articles.append({
                'title': title,
                'url': link,
                'source': source or 'Bing',
                'publish_date': pub_date,
                'snippet': desc[:300],
            })
        
        logger.info(f"Bing 搜索 '{keywords}' 返回 {len(articles)} 条结果")
        return articles
        
    except Exception as e:
        logger.warning(f"Bing 搜索失败: {e}")
        return []


def _search_google(keywords: str, max_results: int) -> List[Dict]:
    """Google 搜索（最终降级）"""
    try:
        url = f"https://news.google.com/rss/search?q={keywords}&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        
        soup = BeautifulSoup(resp.text, 'html.parser')
        items = soup.find_all('item')[:max_results]
        
        articles = []
        for item in items:
            title = item.find('title').get_text(strip=True) if item.find('title') else ''
            link = item.find('link').get_text(strip=True) if item.find('link') else ''
            source_tag = item.find('source')
            source = source_tag.get_text(strip=True) if source_tag else 'Google News'
            pub_date = item.find('pubdate').get_text(strip=True) if item.find('pubdate') else ''
            
            articles.append({
                'title': title,
                'url': link,
                'source': source,
                'publish_date': pub_date,
                'snippet': '',
            })
        
        logger.info(f"Google News 搜索 '{keywords}' 返回 {len(articles)} 条结果")
        return articles
        
    except Exception as e:
        logger.warning(f"Google News 搜索失败: {e}")
        return []


# ── 反爬增强请求头池 ──
ENHANCED_HEADERS_POOL = [
    {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        'Cache-Control': 'no-cache',
        'Pragma': 'no-cache',
    },
    {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh-Hans;q=0.9',
    },
    {
        'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9,zh-CN;q=0.8',
    },
]


def fetch_article_content(url: str, max_length: int = 5000) -> Dict:
    """
    抓取文章正文内容（v6.2 三级降级策略）
    
    1. DOI 优先：如果是学术文献，走 Crossref API 获取元数据
    2. 简单请求：快速抓取（适合大多数网站）
    3. 增强请求：延长超时 + 更换 UA + Referer 伪装
    4. 失败降级：返回原文链接提示（避免前端报错）

    Args:
        url: 文章 URL
        max_length: 正文最大长度
    
    Returns:
        {title, content, images, success, degraded, publish, date, authors, doi}
    """
    doi = _extract_doi(url)
    if doi:
        doi_metadata = _fetch_doi_metadata(doi)
        if doi_metadata:
            return {**doi_metadata, 'images': [], 'degraded': False, 'success': True}

    # 第1级：简单请求（快速通道）
    result = _simple_fetch(url, max_length)
    if result['success']:
        return {**result, 'degraded': False}

    # 第2级：增强请求（反爬绕过）
    result = _enhanced_fetch(url, max_length)
    if result['success']:
        return {**result, 'degraded': False}

    # 第3级：失败降级 — 标记该网站不可用
    logger.warning(f"三级降级均失败: {url}")
    return _build_degraded_response(url, (doi_metadata if doi else None))


def _simple_fetch(url: str, max_length: int) -> Dict:
    """第1级：简单 requests（当前位置逻辑）"""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10, allow_redirects=True)
        resp.raise_for_status()
        if resp.encoding and resp.encoding.lower() == 'iso-8859-1':
            resp.encoding = resp.apparent_encoding
        soup = BeautifulSoup(resp.text, 'html.parser')
        return _parse_article_html(soup, url, max_length)
    except Exception:
        return {'success': False, 'title': '', 'content': '', 'images': []}


def _enhanced_fetch(url: str, max_length: int) -> Dict:
    """第2级：增强请求（更换 UA + 长超时 + Referer）"""
    from urllib.parse import urlparse
    
    for ua_headers in ENHANCED_HEADERS_POOL:
        try:
            headers = {**ua_headers}
            parsed = urlparse(url)
            headers['Referer'] = f"{parsed.scheme}://{parsed.netloc}/"
            
            resp = requests.get(url, headers=headers, timeout=20, allow_redirects=True)
            if resp.status_code in (403, 503, 451):
                continue  # 这个 UA 被拦了，换下一个
            resp.raise_for_status()
            
            if resp.encoding and resp.encoding.lower() == 'iso-8859-1':
                resp.encoding = resp.apparent_encoding
            
            soup = BeautifulSoup(resp.text, 'html.parser')
            result = _parse_article_html(soup, url, max_length)
            if result['success']:
                return result
        except Exception:
            continue
    
    return {'success': False, 'title': '', 'content': '', 'images': []}


def _parse_article_html(soup: BeautifulSoup, url: str, max_length: int) -> Dict:
    """从 HTML 中提取结构化信息（提取自原 fetch_article_content 逻辑）"""
    # 提取标题
    title = ''
    if soup.title:
        title = soup.title.string or ''
    og_title = soup.find('meta', property='og:title')
    if og_title:
        title = og_title.get('content', title)
    h1 = soup.find('h1')
    if h1:
        title = h1.get_text(strip=True) or title
    title = _clean_text(title)
    
    # 提取正文
    content = _extract_main_content(soup)
    content = content[:max_length]
    
    # v6.2: 提取图片
    images = _extract_images(soup, url, title)
    
    return {
        'title': title,
        'content': content,
        'images': images,
        'publish': '',
        'date': '',
        'authors': [],
        'doi': _extract_doi(url) or '',
        'success': bool(content and len(content.strip()) >= 80),
    }


def _build_degraded_response(url: str, doi_metadata: Optional[Dict] = None) -> Dict:
    """第3级：不可抓取时的优雅降级响应"""
    if doi_metadata:
        return {**doi_metadata, 'images': [], 'degraded': False, 'success': True}
    
    domain = urlparse(url).netloc
    return {
        'title': f'原文暂不可抓取',
        'content': (
            f'该网站（{domain}）设置了访问限制，无法自动抓取正文内容。\n\n'
            f'🔗 原文链接：{url}\n\n'
            f'💡 建议：请点击链接在浏览器中查看原文'
        ),
        'images': [],
        'publish': '',
        'date': '',
        'authors': [],
        'doi': _extract_doi(url) or '',
        'success': True,       # ← 标记成功避免前端500
        'degraded': True,      # ← 前端据此显示原文链接按钮
    }


def _extract_doi(url: str) -> str:
    """从 DOI URL 或普通链接中尽量提取 DOI。"""
    if not url:
        return ''

    decoded = unquote(url).strip()
    parsed = urlparse(decoded)

    if parsed.netloc.lower() in {'doi.org', 'dx.doi.org'}:
        path = parsed.path.lstrip('/')
        return path if path.startswith('10.') else ''

    match = re.search(r'(10\.\d{4,9}/[-._;()/:A-Z0-9]+)', decoded, re.I)
    return match.group(1) if match else ''


def _fetch_doi_metadata(doi: str) -> Optional[Dict]:
    """通过 DOI content negotiation 获取论文元数据，避免直接抓出版社页面。"""
    if not doi:
        return None

    try:
        resp = requests.get(f'https://doi.org/{doi}', headers=DOI_METADATA_HEADERS, timeout=10, allow_redirects=True)
        resp.raise_for_status()
        data = resp.json()

        authors = []
        for author in data.get('author', []):
            given = (author.get('given') or '').strip()
            family = (author.get('family') or '').strip()
            full_name = ' '.join(part for part in [given, family] if part)
            if full_name:
                authors.append(full_name)

        abstract = _strip_html_tags(data.get('abstract', '') or '')
        issued = data.get('issued', {}) or {}
        date = _format_issued_date(issued)
        container = data.get('container-title') or []
        publish = container[0] if container else (data.get('publisher') or '')

        content_parts = []
        if abstract:
            content_parts.append(f"摘要：{abstract}")
        if authors:
            content_parts.append(f"作者：{', '.join(authors[:10])}")
        if publish:
            content_parts.append(f"来源：{publish}")
        if date:
            content_parts.append(f"日期：{date}")
        content_parts.append(f"DOI：{doi}")
        content_parts.append("说明：该页面可能存在出版社访问限制，当前展示的是 DOI 元数据与摘要。")

        return {
            'title': _clean_text(data.get('title', '') or ''),
            'content': '\n\n'.join(part for part in content_parts if part),
            'publish': _clean_text(publish),
            'date': date,
            'authors': authors,
        }
    except Exception as e:
        logger.warning(f"DOI 元数据获取失败 {doi}: {e}")
        return None


def _strip_html_tags(text: str) -> str:
    if not text:
        return ''
    return _clean_text(BeautifulSoup(text, 'html.parser').get_text(' ', strip=True))


def _format_issued_date(issued: Dict) -> str:
    parts = ((issued or {}).get('date-parts') or [[]])[0]
    if not parts:
        return ''
    return '-'.join(str(part) for part in parts if part)


def _extract_main_content(soup: BeautifulSoup) -> str:
    """从 HTML 中提取正文内容"""
    # 移除不需要的标签
    for tag in soup(['nav', 'header', 'footer', 'script', 'style', 
                     'aside', 'iframe', 'noscript', 'svg']):
        tag.decompose()
    
    # 移除广告和导航相关 class
    for tag in soup.find_all(class_=re.compile(r'ad|banner|nav|sidebar|comment|footer|header', re.I)):
        tag.decompose()
    
    # 尝试从 article 标签提取
    article = soup.find('article')
    if article:
        return article.get_text(separator='\n', strip=True)
    
    # 尝试从 main 标签提取
    main = soup.find('main') or soup.find(id=re.compile(r'content|article|main', re.I))
    if main:
        return main.get_text(separator='\n', strip=True)
    
    # 尝试从 class 包含 content/article 的 div 提取
    for cls in ['content', 'article', 'post-content', 'entry-content', 'news-content']:
        div = soup.find('div', class_=re.compile(cls, re.I))
        if div:
            return div.get_text(separator='\n', strip=True)
    
    # 兜底：提取所有 p 标签
    paragraphs = soup.find_all('p')
    if paragraphs:
        text = '\n'.join(p.get_text(strip=True) for p in paragraphs if len(p.get_text(strip=True)) > 20)
        if len(text) > 100:
            return text
    
    # 最终兜底：body 的文本
    body = soup.find('body')
    if body:
        return body.get_text(separator='\n', strip=True)[:5000]
    
    return ''


def _extract_images(soup: BeautifulSoup, base_url: str, article_title: str = "") -> List[str]:
    """
    提取文章图片 URL（v6.2 四层过滤）
    
    第1层：限定在正文区域内搜索
    第2层：路径关键词过滤
    第3层：尺寸过滤（<200px 视为图标）
    第4层：alt 文本与标题相关性检查
    """
    images = []
    
    # 第1层：限定在正文区域
    content_container = _find_content_container(soup)
    search_root = content_container if content_container else soup
    
    for img in search_root.find_all('img', src=True):
        src = img['src']
        
        # 第2层：路径关键词过滤
        if any(skip in src.lower() for skip in ['logo', 'icon', 'avatar', 'pixel', 'track', '1x1', 'qr-code']):
            continue
        
        # 第3层：尺寸过滤
        width = img.get('width', '')
        height = img.get('height', '')
        if width and width.isdigit() and int(width) < 200:
            continue
        if height and height.isdigit() and int(height) < 200:
            continue
        
        # 第4层：alt 文本与标题相似度
        alt_text = img.get('alt', '')
        if alt_text and article_title:
            if _text_disjoint(alt_text, article_title):
                continue
        
        # URL 补全
        if src.startswith('//'):
            src = 'https:' + src
        elif src.startswith('/'):
            parsed = urlparse(base_url)
            src = f"{parsed.scheme}://{parsed.netloc}{src}"
        
        if src.startswith('http'):
            images.append(src)
        if len(images) >= 3:  # v6.2: 减少到3张降低无关图概率
            break
    
    return images


def _find_content_container(soup: BeautifulSoup):
    """定位正文容器（<article>, <main>, .post-content 等）"""
    for selector, find_attr in [
        ('article', None),
        ('[role="main"]', None),
        ('.post-content', 'class'),
        ('.article-content', 'class'),
        ('.news-content', 'class'),
        ('.entry-content', 'class'),
        ('main', None),
    ]:
        if find_attr == 'class':
            el = soup.find(class_=re.compile(selector[1:].replace('-', '[-_]?'), re.I))
        elif selector.startswith('['):
            key = selector[1:selector.index('=')]
            val = selector[selector.index('"')+1:selector.rindex('"')]
            el = soup.find(attrs={key: val})
        else:
            el = soup.find(selector)
        if el:
            return el
    return None


def _text_disjoint(text1: str, text2: str) -> bool:
    """判断两个文本是否完全无交集（简单字符级别）"""
    if not text1 or not text2:
        return False
    words1 = set(c for c in text1 if c.strip())
    words2 = set(c for c in text2 if c.strip())
    if not words1 or not words2:
        return False
    return not bool(words1 & words2)


def _clean_text(text: str) -> str:
    """清理文本"""
    if not text:
        return ''
    # 去除多余空白
    text = re.sub(r'\s+', ' ', text).strip()
    # 去除特殊字符
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    return text


def search_and_fetch(
    keywords: str,
    max_results: int = 5,
    fetch_content: bool = True,
    max_content_length: int = 3000
) -> List[Dict]:
    """
    搜索新闻并抓取正文（一步到位）
    
    Args:
        keywords: 搜索关键词
        max_results: 最大返回数量
        fetch_content: 是否抓取正文（False 只返回摘要）
        max_content_length: 正文最大长度
    
    Returns:
        [{title, summary, source, source_url, publish_date, keywords, content}, ...]
    """
    # 1. 搜索
    search_results = search_news(keywords, max_results=max_results)
    
    articles = []
    for r in search_results:
        article = {
            'title': r['title'],
            'summary': r['snippet'][:300] if r['snippet'] else '',
            'source': r['source'],
            'source_url': r['url'],
            'publish_date': _parse_date(r['publish_date']),
            'keywords': _extract_keywords(keywords),
            'content': '',
            'images': [],
        }
        
        # 2. 抓取正文（可选）
        if fetch_content and r['url']:
            detail = fetch_article_content(r['url'], max_length=max_content_length)
            if detail['success']:
                article['content'] = detail['content']
                article['images'] = detail['images']
                # 如果标题为空，用抓取的标题
                if not article['title'] and detail['title']:
                    article['title'] = detail['title']
                # 如果摘要为空，用正文前 300 字
                if not article['summary'] and detail['content']:
                    article['summary'] = detail['content'][:300]
        
        articles.append(article)
    
    logger.info(f"搜索完成：'{keywords}' → {len(articles)} 篇文章")
    return articles


def _parse_date(date_str: str) -> str:
    """解析日期格式"""
    if not date_str:
        return datetime.now().strftime('%Y-%m-%d')
    
    # DuckDuckGo 返回的日期格式
    try:
        # 尝试 ISO 格式
        if 'T' in date_str:
            dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
            return dt.strftime('%Y-%m-%d')
        # 尝试 YYYY-MM-DD
        if re.match(r'\d{4}-\d{2}-\d{2}', date_str):
            return date_str[:10]
        # 尝试其他格式
        for fmt in ['%Y年%m月%d日', '%Y/%m/%d', '%m/%d/%Y']:
            try:
                dt = datetime.strptime(date_str, fmt)
                return dt.strftime('%Y-%m-%d')
            except ValueError:
                continue
    except Exception:
        pass
    
    return datetime.now().strftime('%Y-%m-%d')


def _extract_keywords(query: str) -> List[str]:
    """从搜索查询中提取关键词"""
    # 简单分词
    words = re.split(r'[\s,，、；;]+', query)
    return [w.strip() for w in words if w.strip() and len(w.strip()) > 1][:5]


# 命令行测试
if __name__ == '__main__':
    import json
    import sys
    
    query = sys.argv[1] if len(sys.argv) > 1 else "人工智能新闻"
    max_results = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    
    print(f"搜索: {query} (最多 {max_results} 篇)")
    results = search_and_fetch(query, max_results=max_results, fetch_content=True)
    
    print(f"\n找到 {len(results)} 篇文章:")
    for i, article in enumerate(results, 1):
        print(f"\n--- 第 {i} 篇 ---")
        print(f"标题: {article['title']}")
        print(f"来源: {article['source']}")
        print(f"日期: {article['publish_date']}")
        print(f"链接: {article['source_url']}")
        print(f"摘要: {article['summary'][:100]}...")
        print(f"正文: {article['content'][:200]}...")
