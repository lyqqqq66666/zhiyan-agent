# coding: utf-8
"""
光明网时政频道（https://politics.gmw.cn/）爬虫
- 使用 requests + BeautifulSoup 抓取列表页
- 支持翻页：自动识别"下一页"链接继续抓取
- 从 span.channel-newsTime 提取日期，遇到日期小于目标日期的新闻立即停止后续翻页
- 按照 defense_news_spider 的风格集成 DatabaseManager 和 关键词过滤
- 通过 --days 参数控制"前几天"的数据范围
"""

import os
import sys
import logging
import re
from datetime import datetime, timedelta
from typing import List, Tuple, Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
import pymysql

# ====== 保证可以导入 spider_selc ======
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(CURRENT_DIR)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

from spider_selc import DatabaseManager, get_official_website  # noqa: E402

# ====== 日志配置 ======
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# ====== 站点配置（光明网时政） ======
SITE_CODE = "gmw_politics"
SITE_NAME = "光明网-时政频道"
BASE_URL = "https://politics.gmw.cn"
POLITICS_URL = "https://politics.gmw.cn/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


# ====== 从文本中提取日期（适配 YYYY-MM-DD 格式） ======
def extract_date_from_text(text: str) -> Optional[str]:
    """
    从文本中提取日期，格式：YYYY-MM-DD
    例如：span.channel-newsTime 中的 "2026-02-02"
    """
    if not text:
        return None

    # 匹配 YYYY-MM-DD 格式
    m = re.search(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", text)
    if m:
        y, mth, d = m.groups()
        try:
            dt = datetime(int(y), int(mth), int(d))
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            return None

    return None


# ====== 关键词大小写处理，复用 defense_news_spider 的风格 ======
def is_english_keyword(keyword: str) -> bool:
    try:
        keyword.encode("ascii")
        return True
    except UnicodeEncodeError:
        return False


def match_keyword_case_insensitive(title: str, keyword: str) -> bool:
    if is_english_keyword(keyword):
        return keyword.lower() in title.lower()
    else:
        return keyword in title


def get_matched_keyword_case_insensitive(title: str, keywords: List[str]) -> Optional[str]:
    for kw in keywords:
        if match_keyword_case_insensitive(title, kw):
            return kw
    return None


# ====== 解析单个列表页 ======
def parse_list_page(
    html: str,
    page_url: str,
) -> List[Tuple[str, str, Optional[str]]]:
    """
    解析光明网时政频道列表页，返回 [(title, href, pub_date_str), ...]
    - 专门针对 <ul class="channel-newsGroup"> 下的 <li> 元素
    - 从 <a> 标签提取标题和href（相对路径，需要补全）
    - 从同级的 <span class="channel-newsTime"> 提取日期
    """
    soup = BeautifulSoup(html, "html.parser")

    results: List[Tuple[str, str, Optional[str]]] = []

    # 查找 <ul class="channel-newsGroup">
    ul = soup.find("ul", class_="channel-newsGroup")
    if not ul:
        logger.warning("未找到 <ul class=\"channel-newsGroup\">，尝试扫描所有 li")
        # 回退：扫描所有 li
        li_list = soup.find_all("li")
    else:
        li_list = ul.find_all("li")

    for li in li_list:
        # 查找 <a> 标签
        a = li.find("a", href=True)
        if not a:
            continue

        href_raw = a["href"].strip()
        title = a.get_text(strip=True)

        # 过滤无效标题
        if not title or len(title) < 4:
            continue

        # 补全相对路径
        href = urljoin(page_url, href_raw)

        # 验证域名
        parsed = urlparse(href)
        if not parsed.netloc or "gmw.cn" not in parsed.netloc:
            continue

        # 从同级的 <span class="channel-newsTime"> 提取日期
        time_span = li.find("span", class_="channel-newsTime")
        pub_date = None
        if time_span:
            date_text = time_span.get_text(strip=True)
            pub_date = extract_date_from_text(date_text)

        results.append((title, href, pub_date))

    return results


# ====== 查找"下一页"链接 ======
def find_next_page_url(html: str, current_url: str) -> Optional[str]:
    """
    在当前页面中查找"下一页"链接，返回完整 URL
    - 常见情况：文本包含"下一页"或 rel/aria-label 标记为 next
    """
    soup = BeautifulSoup(html, "html.parser")

    # 1. 文本包含"下一页"的链接
    for a in soup.find_all("a", href=True):
        text = a.get_text(strip=True)
        if text and ("下一页" in text or "下页" in text or text.lower() in ("next", "下一页>")):
            href = a["href"].strip()
            return urljoin(current_url, href)

    # 2. rel="next"
    a_next = soup.find("a", attrs={"rel": "next"})
    if a_next and a_next.get("href"):
        return urljoin(current_url, a_next["href"].strip())

    # 3. 查找包含"下一页"的 class 或 id
    next_elements = soup.find_all(["a", "span", "div"], class_=re.compile(r"next|下一页", re.I))
    for elem in next_elements:
        if elem.name == "a" and elem.get("href"):
            href = elem["href"].strip()
            return urljoin(current_url, href)
        # 如果是其他元素，查找其父级或子级的 a 标签
        parent_a = elem.find_parent("a", href=True)
        if parent_a:
            href = parent_a["href"].strip()
            return urljoin(current_url, href)
        child_a = elem.find("a", href=True)
        if child_a:
            href = child_a["href"].strip()
            return urljoin(current_url, href)

    return None


# ====== 按日期抓取：支持翻页，遇到小于目标日期立即停止 ======
def fetch_list_by_date(days: int = 1, max_pages: int = 20) -> List[Tuple[str, str, Optional[str]]]:
    """
    抓取光明网时政频道：
    - 使用 days 计算停止日期
    - 从频道首页开始，自动沿着"下一页"翻页，最多翻 max_pages 页
    - 按时间顺序遍历新闻，遇到日期 < 停止日期，立刻停止后续页的抓取
    """
    stop_date = datetime.now().date() - timedelta(days=days)
    logger.info("开始爬取光明网时政频道，停止日期: %s (前 %d 天)", stop_date, days)

    all_items: List[Tuple[str, str, Optional[str]]] = []
    seen_urls = set()

    page_url = POLITICS_URL
    page_num = 1
    should_stop = False

    while page_url and page_num <= max_pages and not should_stop:
        logger.info("请求第 %d 页: %s", page_num, page_url)
        try:
            resp = requests.get(page_url, headers=HEADERS, timeout=15)
        except Exception as e:
            logger.error("请求失败: %s | %s", page_url, e)
            break

        if resp.status_code != 200:
            logger.info("状态码 %s，请求失败: %s", resp.status_code, page_url)
            break

        resp.encoding = resp.apparent_encoding or "utf-8"
        html = resp.text

        items = parse_list_page(html, page_url)
        logger.info("第 %d 页解析到 %d 条候选记录", page_num, len(items))

        for title, href, pub_date in items:
            if href in seen_urls:
                continue
            seen_urls.add(href)

            # 如果有日期，按规则判断是否停止
            if pub_date:
                try:
                    pub_date_obj = datetime.strptime(pub_date, "%Y-%m-%d").date()
                    if pub_date_obj < stop_date:
                        logger.info(
                            "遇到日期 %s (< %s)，停止翻页 | %s",
                            pub_date,
                            stop_date,
                            title[:50],
                        )
                        should_stop = True
                        break
                except Exception:
                    logger.warning("日期解析异常: %s", pub_date)

            all_items.append((title, href, pub_date))

        if should_stop:
            break

        # 查找下一页
        next_url = find_next_page_url(html, page_url)
        if not next_url or next_url == page_url:
            logger.info("未找到下一页链接或下一页与当前页相同，停止翻页")
            break

        page_url = next_url
        page_num += 1

    logger.info("抓取完成，共得到 %d 条记录（最多翻页 %d 页）", len(all_items), max_pages)
    return all_items


# ====== 入库 ======
def save_to_db(
    db_manager: DatabaseManager,
    items: List[Tuple[str, str, Optional[str]]],
    keywords: List[str],
):
    official = get_official_website(BASE_URL)

    def exists_detail(detail_url: str) -> bool:
        sql = "SELECT 1 FROM news_info WHERE detail_url = %s LIMIT 1"
        db_manager.cursor.execute(sql, (detail_url,))
        return db_manager.cursor.fetchone() is not None

    saved_count = 0
    skipped_count = 0

    for title, href, pub_date in items:
        if keywords:
            matched = any(
                match_keyword_case_insensitive(title, kw) for kw in keywords
            )
            if not matched:
                skipped_count += 1
                continue
            matched_keyword = get_matched_keyword_case_insensitive(title, keywords)
        else:
            matched_keyword = None

        if not pub_date:
            logger.warning("无日期信息，使用今天日期: %s", href)
            safe_pub_date = datetime.now().strftime("%Y-%m-%d")
        else:
            safe_pub_date = pub_date

        try:
            if exists_detail(href):
                logger.info("已存在，跳过: %s", href)
                skipped_count += 1
                continue

            db_manager.insert_announcement(
                site_code=SITE_CODE,
                name=SITE_NAME,
                title=title,
                official_website=official,
                link=href,
                publish_time=safe_pub_date,
                keyword=matched_keyword,
                prefix_number=None,
                suffix=None,
            )
            saved_count += 1
            logger.info(
                "写入成功: %s | 日期: %s | 关键词: %s",
                title[:50],
                safe_pub_date,
                matched_keyword,
            )
        except pymysql.err.IntegrityError:
            logger.info("唯一约束冲突，跳过: %s", href)
            skipped_count += 1
        except Exception as exc:
            logger.error("写入失败: %s | %s", href, exc)
            skipped_count += 1

    logger.info("入库完成：成功 %d 条，跳过 %d 条", saved_count, skipped_count)


# ====== 主入口 ======
def run_gmw_politics(days: int = 1, max_pages: int = 20):
    db = DatabaseManager()
    try:
        db.connect()

        # 读关键词
        try:
            keywords = db.get_keywords()
            logger.info("从数据库加载到 %d 个关键词", len(keywords))
        except Exception as e:
            logger.error("加载关键词失败: %s，默认不过滤所有记录", e)
            keywords = []

        items = fetch_list_by_date(days=days, max_pages=max_pages)
        logger.info("共抓取 %d 条记录，准备入库", len(items))

        save_to_db(db, items, keywords)
    finally:
        db.disconnect()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="光明网时政频道爬虫")
    parser.add_argument(
        "--days",
        type=int,
        default=1,
        help="爬取前几天的数据（默认1天）",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=20,
        help="最多翻页数量（默认20页）",
    )
    args = parser.parse_args()

    run_gmw_politics(days=args.days, max_pages=args.max_pages)
