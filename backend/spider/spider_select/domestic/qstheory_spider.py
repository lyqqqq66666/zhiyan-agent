# coding: utf-8
"""
求是网政治频道（https://www.qstheory.cn/politics/index.htm）爬虫
- 使用 requests + BeautifulSoup 抓取政治频道列表页上的文章链接
- 识别页面上所有符合条件的文章 URL（不按日期停止、不做翻页）
- 按照 defense_news_spider 的风格集成 DatabaseManager 和 关键词过滤
"""

import os
import sys
import logging
import re
from datetime import datetime, timedelta
from typing import List, Tuple, Optional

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


# ====== 站点配置（求是网 - 政治频道） ======
SITE_CODE = "qstheory"
SITE_NAME = "求是网"
BASE_URL = "https://www.qstheory.cn"
INDEX_URL = "https://www.qstheory.cn/politics/index.htm"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


# ====== 从 URL 中提取日期（求是网常见格式） ======
def extract_date_from_href(href: str) -> Optional[str]:
    """
    从求是网 URL 中提取日期，常见格式类似：
    http://www.qstheory.cn/llqikan/2026-02/04/c_123456789.htm
    或 /2026/02/04/、/20260203/ 形式
    统一解析为 YYYY-MM-DD
    """
    if not href:
        return None

    # 1) 匹配 /YYYY-MM/DD/ 或 /YYYY/MM/DD/ 等形式
    m = re.search(r"/(\d{4})[-/](\d{2})[-/](\d{2})/", href)
    if m:
        y, mth, d = m.groups()
        try:
            dt = datetime(int(y), int(mth), int(d))
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            return None

    # 2) 匹配 /YYYYMMDD/ 形式（例如 /20260203/）
    m2 = re.search(r"/(\d{8})/", href)
    if m2:
        s = m2.group(1)
        try:
            dt = datetime.strptime(s, "%Y%m%d")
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


def get_matched_keyword_case_insensitive(
    title: str, keywords: List[str]
) -> Optional[str]:
    for kw in keywords:
        if match_keyword_case_insensitive(title, kw):
            return kw
    return None


# ====== 解析首页 ======
def parse_index_page(html: str) -> List[Tuple[str, str, Optional[str]]]:
    """
    解析求是网政治频道列表页，返回 [(title, href, pub_date_str), ...]
    - 遍历列表项 <li>，只处理包含 div.list-style1-info 的条目
    - 从 <a> 中取标题和链接
    - 日期从 URL 中解析（若无法解析则为 None）
    """
    soup = BeautifulSoup(html, "html.parser")

    results: List[Tuple[str, str, Optional[str]]] = []

    # 针对结构：
    # <li>
    #   <a href="../20260203/xxxx/c.html">标题</a>
    #   <div class="list-style1-info"><span>作者...</span><span>来源...</span><span>02-03</span></div>
    # </li>
    for li in soup.find_all("li"):
        info_div = li.find("div", class_="list-style1-info")
        if not info_div:
            continue

        a = li.find("a", href=True)
        if not a:
            continue

        href = a["href"].strip()
        title = a.get_text(strip=True)

        # 过滤无效标题
        if not title or len(title) < 4:
            continue

        # 补全相对路径
        if href.startswith("//"):
            href = "https:" + href
        elif href.startswith("/"):
            href = BASE_URL.rstrip("/") + href
        elif href.startswith("../"):
            # 处理类似 ../20260203/xxxx/c.html，相对于 politics/index.htm
            # 先去掉前缀 "../"
            href = href.lstrip(".")
            if href.startswith("/"):
                href = BASE_URL.rstrip("/") + href
            else:
                # 默认拼到 /politics/ 下面
                href = BASE_URL.rstrip("/") + "/politics/" + href

        # 最终仍需保证是求是网域名
        if "qstheory.cn" not in href:
            continue

        # 从 URL 中解析日期
        pub_date = extract_date_from_href(href)
        results.append((title, href, pub_date))

    return results


# ====== 按日期抓取：遇到小于目标日期立即停止 ======
def fetch_list_by_date(days: int = 1) -> List[Tuple[str, str, Optional[str]]]:
    """
    抓取求是网政治频道列表页：
    - 按页面中出现的顺序遍历文章链接
    - 识别所有符合条件的文章 URL（不按日期停止、不做翻页）
    - days 参数目前保留接口，不参与逻辑
    """
    logger.info(
        "开始爬取求是网政治频道列表页（不按日期停止、不做翻页），days 参数当前未使用: %d",
        days,
    )

    all_items: List[Tuple[str, str, Optional[str]]] = []
    seen_urls = set()

    url = INDEX_URL
    logger.info("请求求是网政治频道列表页: %s", url)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
    except Exception as e:
        logger.error("请求失败: %s | %s", url, e)
        return all_items

    if resp.status_code != 200:
        logger.info("状态码 %s，请求失败: %s", resp.status_code, url)
        return all_items

    resp.encoding = resp.apparent_encoding or "utf-8"
    items = parse_index_page(resp.text)
    logger.info("列表页解析到 %d 条候选文章", len(items))

    for title, href, pub_date in items:
        if href in seen_urls:
            continue
        seen_urls.add(href)

        all_items.append((title, href, pub_date))

    logger.info("抓取完成，共得到 %d 条记录", len(all_items))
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
def run_qstheory(days: int = 1):
    db = DatabaseManager()
    try:
        db.connect()

        try:
            keywords = db.get_keywords()
            logger.info("从数据库加载到 %d 个关键词", len(keywords))
        except Exception as e:
            logger.error("加载关键词失败: %s，默认不过滤所有记录", e)
            keywords = []

        items = fetch_list_by_date(days=days)
        logger.info("共抓取 %d 条记录，准备入库", len(items))

        save_to_db(db, items, keywords)
    finally:
        db.disconnect()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="求是网爬虫")
    parser.add_argument(
        "--days",
        type=int,
        default=1,
        help="爬取前几天的数据（默认1天）",
    )
    args = parser.parse_args()

    run_qstheory(days=args.days)

