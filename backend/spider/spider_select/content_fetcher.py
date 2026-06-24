import logging
import os
from typing import List, Optional, Dict
from urllib.parse import urljoin, urlparse

import chardet
import requests
from bs4 import BeautifulSoup

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)
DEFAULT_SELECTOR_FILE = "selectors.json"

DEFAULT_CONTENT_SELECTORS = [
    "article",
    "div.article",
    "div.article-content",
    "div.content",
    "div.main-content",
    "div#article",
    "div#artibody",
    "div.rich_media_content",
    "div#ContentRegion",
]

DEFAULT_IMAGE_SELECTORS = [
    "img",
    "picture img",
    "figure img",
    ".article-image img",
    ".content img",
]


def _extract_images_from_container(soup: BeautifulSoup, selector: str, base_url: str) -> List[str]:
    """
    从指定的选择器中提取所有图片URL
    支持两种模式：
    1. 容器选择器（如 "div.article-image"）- 在容器内查找img标签
    2. 直接img选择器（如 "img"）- 直接提取img的src
    :param soup: BeautifulSoup对象
    :param selector: CSS选择器（可以是容器选择器或img选择器）
    :param base_url: 基础URL，用于将相对URL转换为绝对URL
    :return: 图片URL列表
    """
    image_urls = []
    try:
        elements = soup.select(selector)
        for element in elements:
            # 如果选择器直接匹配的是img标签，直接提取
            if element.name == "img":
                _add_image_url(element, image_urls, base_url)
            else:
                # 否则在容器内查找img标签
                img_tags = element.find_all("img")
                for img in img_tags:
                    _add_image_url(img, image_urls, base_url)
    except Exception as e:
        logger.warning(f"提取图片失败 (选择器: {selector}): {e}")
    return image_urls


def _add_image_url(img, image_urls: List[str], base_url: str):
    """
    从img标签中提取URL并添加到列表中
    :param img: BeautifulSoup的img标签对象
    :param image_urls: 图片URL列表
    :param base_url: 基础URL
    """
    # 按优先级检查各种可能的图片URL属性
    # 优先使用 data-uploadpic（光明网等站点使用）和 oldsrc（可能是原始图片路径）
    img_url = (
        img.get("data-uploadpic") or
        img.get("oldsrc") or
        img.get("data-src") or
        img.get("data-original") or
        img.get("data-lazy-src") or
        img.get("src")
    )
    if img_url:
        # 将相对URL转换为绝对URL
        absolute_url = urljoin(base_url, img_url)
        # 过滤掉data URI和无效URL
        if absolute_url.startswith(("http://", "https://")):
            if absolute_url not in image_urls:
                image_urls.append(absolute_url)


def _inline_image_urls_in_text(content_html: str, base_url: str) -> str:
    """
    将正文 HTML 中的 <img> 标签替换为对应的图片 URL 文本，保持在原来的位置。
    这样生成的纯文本中就包含了图片 URL，方便后续使用。
    """
    soup = BeautifulSoup(content_html, "html.parser")
    for img in soup.find_all("img"):
        img_url = (
            img.get("data-uploadpic")
            or img.get("oldsrc")
            or img.get("data-src")
            or img.get("data-original")
            or img.get("data-lazy-src")
            or img.get("src")
        )
        if not img_url:
            img.decompose()
            continue
        full_url = urljoin(base_url, img_url)
        img.replace_with(full_url)

    return soup.get_text("\n", strip=True)


def fetch_detail_content_from_news_info(
    db_manager,
    limit: Optional[int] = None,
    selectors: Optional[List[str]] = None,
    timeout: int = 30,
    site_selectors: Optional[Dict[str, List[str]]] = None,
    site_image_selectors: Optional[Dict[str, List[str]]] = None,
):
    """
    从 news_info 表读取 detail_url，抓取正文并返回内容列表。
    :param db_manager: 已连接的 DatabaseManager
    :param limit: 每次处理的最大记录数，None表示抓取所有未抓取的记录
    :param selectors: 自定义正文 CSS 选择器列表
    :param timeout: 请求超时时间
    :param site_selectors: 针对特定站点的正文选择器映射
    :param site_image_selectors: 针对特定站点的图片容器选择器映射
    :return: 包含正文文本、HTML和图片URL的列表
    """
    selectors = selectors or DEFAULT_CONTENT_SELECTORS
    # 排除已经抓取过的记录（在news表中已存在）
    sql = """
        SELECT ni.site_code, ni.name, ni.title, ni.detail_url, ni.publish_time
        FROM news_info ni
        LEFT JOIN news n ON ni.detail_url = n.detail_url
        WHERE ni.detail_url IS NOT NULL 
          AND ni.detail_url <> ''
          AND n.detail_url IS NULL
        ORDER BY ni.catch_date DESC
    """
    if limit:
        sql += " LIMIT %s"
        db_manager.cursor.execute(sql, (limit,))
    else:
        db_manager.cursor.execute(sql)
    rows = db_manager.cursor.fetchall()
    
    total = len(rows)
    logger.info(f"找到 {total} 条未抓取的记录，开始抓取...")
    
    results = []
    success_count = 0
    fail_count = 0
    
    for idx, (site_code, name, title, detail_url, publish_time) in enumerate(rows, 1):
        if not detail_url:
            continue
        
        # 显示进度
        if idx % 10 == 0 or idx == total:
            logger.info(f"进度: {idx}/{total} ({idx*100//total}%) - 成功: {success_count}, 失败: {fail_count}")
        
        try:
            response = requests.get(detail_url, timeout=timeout, verify=False)
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.error("获取正文失败: %s, 错误: %s", detail_url, exc)
            fail_count += 1
            continue

        detected = chardet.detect(response.content).get("encoding")
        if detected:
            response.encoding = detected

        soup = BeautifulSoup(response.text, "html.parser")
        for tag in soup(["script", "style", "noscript", "iframe"]):
            tag.decompose()

        active_selectors = selectors
        if site_selectors and site_code in site_selectors:
            custom = site_selectors[site_code]
            if isinstance(custom, str):
                active_selectors = [custom]
            elif isinstance(custom, list) and custom:
                active_selectors = custom

        content_node = None
        for selector in active_selectors:
            node = soup.select_one(selector)
            if node and node.get_text(strip=True):
                content_node = node
                break
        if content_node is None:
            content_node = soup.body or soup

        content_text = content_node.get_text("\n", strip=True)
        content_html = str(content_node)

        # 提取图片
        image_urls = []
        if site_image_selectors and site_code in site_image_selectors:
            image_selectors = site_image_selectors[site_code]
            if isinstance(image_selectors, str):
                image_selectors = [image_selectors]
            elif isinstance(image_selectors, list):
                pass
            else:
                image_selectors = []
        else:
            image_selectors = DEFAULT_IMAGE_SELECTORS

        # 尝试从每个图片容器选择器中提取图片
        for img_selector in image_selectors:
            extracted_images = _extract_images_from_container(soup, img_selector, detail_url)
            image_urls.extend(extracted_images)
        
        # 去重
        image_urls = list(dict.fromkeys(image_urls))

        results.append(
            {
                "site_code": site_code,
                "name": name,
                "title": title,
                "publish_time": publish_time,
                "detail_url": detail_url,
                "content_text": content_text,
                "content_html": content_html,
                "image_urls": image_urls,
            }
        )
        success_count += 1
    
    logger.info(f"抓取完成: 总计 {total} 条，成功 {success_count} 条，失败 {fail_count} 条")
    return results


def store_results_to_news_table(db_manager, results: List[dict]):
    """
    将抓取结果写入 news 表
    """
    for item in results:
        # 处理图片URL：
        # - 为了避免字段过长，这里统一只保留「第一张图片」的 URL
        # - 所有图片的 URL 仍然会按原位置嵌入到 content_text_with_images 中
        image_urls = item.get("image_urls", [])
        image_url = None
        if image_urls:
            image_url = image_urls[0]

        # 在正文文本中内嵌图片 URL（将 <img> 替换成对应的 URL 文本，出现在原来的位置）
        content_text_with_images = _inline_image_urls_in_text(
            item["content_html"],
            item["detail_url"],
        )

        db_manager.insert_news_content(
            site_code=item["site_code"],
            name=item["name"],
            title=item["title"],
            detail_url=item["detail_url"],
            publish_time=item["publish_time"],
            content_text=content_text_with_images,
            content_html=item["content_html"],
            image_url=image_url,
        )


def _print_sample(results: List[dict], preview_length: int = 120):
    print(f"\n共抓取 {len(results)} 条记录")
    for idx, item in enumerate(results, 1):
        snippet = item["content_text"][:preview_length].replace("\n", " ")
        print(f"[{idx}] {item['name']} | {item['title']} | {item['detail_url']}")
        print(f"    正文预览: {snippet}{'...' if len(item['content_text']) > preview_length else ''}")
        image_urls = item.get("image_urls", [])
        if image_urls:
            print(f"    图片数量: {len(image_urls)}")
            for img_idx, img_url in enumerate(image_urls[:3], 1):  # 只显示前3张
                print(f"      图片{img_idx}: {img_url}")
            if len(image_urls) > 3:
                print(f"      ... 还有 {len(image_urls) - 3} 张图片")


def _load_site_selectors(path: Optional[str]) -> tuple[Optional[Dict[str, List[str]]], Optional[Dict[str, List[str]]]]:
    """
    加载站点选择器配置
    :param path: 配置文件路径
    :return: (正文选择器字典, 图片选择器字典)
    """
    import json

    candidate = path
    if not candidate:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        candidate = os.path.join(script_dir, DEFAULT_SELECTOR_FILE)
        if not os.path.exists(candidate):
            candidate = os.path.join(os.getcwd(), DEFAULT_SELECTOR_FILE)

    if not os.path.exists(candidate):
        logger.info("未找到选择器配置文件: %s", candidate)
        return None, None

    with open(candidate, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    # 分离正文选择器和图片选择器
    # 如果配置中有 image_selectors 字段，则使用它；否则使用原有的格式作为正文选择器
    content_selectors = {}
    image_selectors = {}
    
    if isinstance(data, dict):
        # 检查是否有 image_selectors 字段
        if "image_selectors" in data:
            image_selectors = data.get("image_selectors", {})
            # 其余字段作为正文选择器（排除 image_selectors）
            content_selectors = {k: v for k, v in data.items() if k != "image_selectors"}
        else:
            # 兼容旧格式：所有字段都作为正文选择器
            content_selectors = data
            image_selectors = {}
    
    logger.info("已加载选择器配置: %s (正文选择器: %d个站点, 图片选择器: %d个站点)", 
                candidate, len(content_selectors), len(image_selectors))
    
    return content_selectors if content_selectors else None, image_selectors if image_selectors else None


if __name__ == "__main__":
    import argparse
    from spider_selc import DatabaseManager

    parser = argparse.ArgumentParser(description="news_info 正文抓取测试")
    parser.add_argument("--limit", type=int, default=None, help="本次抓取的最大记录数（默认None表示抓取所有未抓取的记录）")
    parser.add_argument("--timeout", type=int, default=30, help="请求超时时间 (秒)")
    parser.add_argument(
        "--preview-length",
        type=int,
        default=120,
        help="控制台打印的正文预览长度",
    )
    parser.add_argument(
        "--selector-file",
        type=str,
        help="指定站点正文选择器配置文件(JSON)，格式如 {\"site_code\": [\"div.article-body\"]}",
    )
    args = parser.parse_args()

    db_manager = DatabaseManager()
    try:
        db_manager.connect()
        logger.info("连接数据库成功，开始抓取 news_info.detail_url 正文")
        site_selectors, site_image_selectors = _load_site_selectors(args.selector_file)
        results = fetch_detail_content_from_news_info(
            db_manager,
            limit=args.limit,
            timeout=args.timeout,
            site_selectors=site_selectors,
            site_image_selectors=site_image_selectors,
        )
        if results:
            store_results_to_news_table(db_manager, results)
            logger.info("成功写入 %d 条记录到 news 表", len(results))
        else:
            logger.info("没有可写入的数据")
        _print_sample(results, args.preview_length)
    except Exception as exc:
        logger.error("正文抓取测试失败: %s", exc)
        raise
    finally:
        db_manager.disconnect()

