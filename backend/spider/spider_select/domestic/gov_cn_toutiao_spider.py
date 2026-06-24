# coding: utf-8
"""
中国政府网头条新闻列表（https://www.gov.cn/toutiao/liebiao/）爬虫
- 使用 requests + BeautifulSoup 抓取列表页
- 支持翻页：自动识别"下一页"链接继续抓取
- 从标题后的日期文本提取日期，遇到日期小于目标日期的新闻立即停止后续翻页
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

# ====== 站点配置（中国政府网头条） ======
SITE_CODE = "gov_cn_toutiao"
SITE_NAME = "中国政府网-头条新闻"
BASE_URL = "https://www.gov.cn"
LIST_URL = "https://www.gov.cn/toutiao/liebiao/"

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
    例如：标题后的 "2026-02-05"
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
    解析中国政府网头条新闻列表页，返回 [(title, href, pub_date_str), ...]
    - 查找包含标题和日期的列表项（通常是 h4 或其他标题标签）
    - 从链接提取标题和href
    - 从同一元素或父容器中提取日期（格式：YYYY-MM-DD）
    """
    soup = BeautifulSoup(html, "html.parser")

    results: List[Tuple[str, str, Optional[str]]] = []

    # 策略1：查找所有包含链接的标题元素（h4, h3, h2等）
    # 通常格式：<h4><a href="...">标题</a> 2026-02-05</h4>
    for heading in soup.find_all(["h4", "h3", "h2", "h1"]):
        a = heading.find("a", href=True)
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
        if not parsed.netloc or "gov.cn" not in parsed.netloc:
            continue

        # 从整个 heading 文本中提取日期（标题后面通常跟着日期）
        heading_text = heading.get_text(" ", strip=True)
        pub_date = extract_date_from_text(heading_text)

        # 如果没找到，尝试从父容器或兄弟元素中查找
        if not pub_date:
            parent = heading.find_parent(["li", "div", "article"])
            if parent:
                parent_text = parent.get_text(" ", strip=True)
                pub_date = extract_date_from_text(parent_text)

        results.append((title, href, pub_date))

    # 策略2：如果策略1没找到，尝试查找所有链接，筛选出新闻链接
    if not results:
        logger.warning("策略1未找到数据，尝试策略2：扫描所有链接")
        for a in soup.find_all("a", href=True):
            href_raw = a["href"].strip()
            title = a.get_text(strip=True)

            # 过滤无效标题
            if not title or len(title) < 4:
                continue

            # 补全相对路径
            href = urljoin(page_url, href_raw)

            # 验证域名
            parsed = urlparse(href)
            if not parsed.netloc or "gov.cn" not in parsed.netloc:
                continue

            # 只保留看起来像新闻详情的链接（包含 /toutiao/ 或 /zhengce/ 等）
            if "/toutiao/" not in href and "/zhengce/" not in href:
                # 检查是否是相对路径的新闻链接
                if not href.startswith("http") and not href.startswith("/toutiao/"):
                    continue

            # 从父容器文本中提取日期
            parent = a.find_parent(["li", "div", "article", "h4", "h3", "h2"])
            pub_date = None
            if parent:
                parent_text = parent.get_text(" ", strip=True)
                pub_date = extract_date_from_text(parent_text)

            results.append((title, href, pub_date))

    return results


# ====== 查找"下一页"链接 ======
def find_next_page_url(html: str, current_url: str) -> Optional[str]:
    """
    在当前页面中查找"下一页"链接，返回完整 URL
    - 优先查找文本包含"下一页"的链接
    - 如果找不到，尝试从 URL 模式推断（home_2.htm, home_3.htm 等）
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

    # 4. 如果以上都没找到，尝试从 URL 模式推断下一页
    # 格式：https://www.gov.cn/toutiao/liebiao/home_2.htm, home_3.htm 等
    parsed = urlparse(current_url)
    current_path = parsed.path
    
    # 检查当前 URL 是否是首页（没有数字后缀）
    # 首页可能是：/toutiao/liebiao/ 或 /toutiao/liebiao/index.htm 或 /toutiao/liebiao/home.htm
    if (current_path.endswith("/liebiao/") or 
        current_path.endswith("/liebiao") or 
        current_path.endswith("/liebiao/index.htm") or 
        current_path.endswith("/liebiao/home.htm") or
        current_path == "/toutiao/liebiao/"):
        # 首页，下一页应该是 home_2.htm
        next_path = "/toutiao/liebiao/home_2.htm"
        return urljoin(BASE_URL, next_path)
    
    # 检查是否是 home_X.htm 格式
    match = re.search(r"home_(\d+)\.htm", current_path)
    current_page_num = None
    if match:
        current_page_num = int(match.group(1))
        next_page_num = current_page_num + 1
        # 替换 URL 中的页码
        next_path = re.sub(r"home_\d+\.htm", f"home_{next_page_num}.htm", current_path)
        return urljoin(BASE_URL, next_path)
    
    # 5. 查找所有匹配 home_\d+\.htm 模式的链接，选择数字最大的作为下一页
    # 如果知道当前页码，优先选择当前页码+1
    max_page_num = 0
    next_href = None
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        # 检查是否是 home_X.htm 格式
        href_match = re.search(r"home_(\d+)\.htm", href)
        if href_match:
            page_num = int(href_match.group(1))
            # 如果知道当前页码，优先选择当前页码+1
            if current_page_num and page_num == current_page_num + 1:
                return urljoin(current_url, href)
            # 否则记录最大的页码
            if page_num > max_page_num:
                max_page_num = page_num
                next_href = href
    
    if next_href:
        return urljoin(current_url, next_href)

    return None


# ====== 按日期抓取：支持翻页，遇到小于目标日期立即停止 ======
def fetch_list_by_date(days: int = 1, max_pages: int = 20) -> List[Tuple[str, str, Optional[str]]]:
    """
    抓取中国政府网头条新闻列表：
    - 使用 days 计算停止日期
    - 从列表首页开始，自动沿着"下一页"翻页，最多翻 max_pages 页
    - 按时间顺序遍历新闻，遇到日期 < 停止日期，立刻停止后续页的抓取
    """
    stop_date = datetime.now().date() - timedelta(days=days)
    logger.info("开始爬取中国政府网头条新闻，停止日期: %s (前 %d 天)", stop_date, days)

    all_items: List[Tuple[str, str, Optional[str]]] = []
    seen_urls = set()

    page_url = LIST_URL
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
def run_gov_cn_toutiao(days: int = 1, max_pages: int = 20):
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

    parser = argparse.ArgumentParser(description="中国政府网头条新闻爬虫")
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

    run_gov_cn_toutiao(days=args.days, max_pages=args.max_pages)
