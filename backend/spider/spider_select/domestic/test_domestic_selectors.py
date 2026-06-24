import os
import sys
import argparse
import json
from collections import defaultdict
from urllib.parse import urljoin

from bs4 import BeautifulSoup

# 确保可以导入上级目录里的模块
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(CURRENT_DIR)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

from spider_selc import DatabaseManager  # noqa: E402
from content_fetcher import (  # noqa: E402
    fetch_detail_content_from_news_info,
    _load_site_selectors,
    _print_sample,
)


# domestic 目录下使用 test_news 的站点（只保留国内新增的几个）
DOMESTIC_SITE_CODES = {
    "gmw_politics",
    "gov_cn_toutiao",
    "qstheory",
}


def main():
    parser = argparse.ArgumentParser(
        description="domestic 站点正文/图片选择器测试脚本（不对比关键词，每个站点固定取若干条）"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="每个站点最大抓取条数（从 news_info 未抓取记录中选，默认 20）",
    )
    parser.add_argument(
        "--site",
        type=str,
        default=None,
        help="只测试某一个 site_code，例如: sina_ent；不填则测试所有 domestic 站点",
    )
    parser.add_argument(
        "--preview-length",
        type=int,
        default=120,
        help="控制台打印的正文预览长度（默认 120 字符）",
    )
    args = parser.parse_args()

    if args.site:
        target_sites = {args.site}
    else:
        target_sites = DOMESTIC_SITE_CODES

    db = DatabaseManager()
    try:
        db.connect()

        # 加载 selectors.json 中的正文 / 图片选择器
        site_selectors, site_image_selectors = _load_site_selectors(None)

        # 抓取 news_info 未抓取的详情页正文（不写入 news 表）
        results = fetch_detail_content_from_news_info(
            db_manager=db,
            # 这里的 limit 是整体上限，后面再按站点各取 args.limit 条
            limit=args.limit * len(target_sites),
            site_selectors=site_selectors,
            site_image_selectors=site_image_selectors,
        )

        # 只保留 domestic 相关站点
        filtered = [item for item in results if item["site_code"] in target_sites]

        # 每个站点最多取 args.limit 条
        limited_filtered = []
        per_site_count = defaultdict(int)
        for item in filtered:
            sc = item["site_code"]
            if per_site_count[sc] >= args.limit:
                continue
            limited_filtered.append(item)
            per_site_count[sc] += 1

        if not limited_filtered:
            print(f"\n没有匹配到目标站点的数据：{', '.join(sorted(target_sites))}")
            print("请确认 news_info 表中有这些 site_code 的未抓取记录。")
            return

        # 明细样本
        _print_sample(limited_filtered, preview_length=args.preview_length)

        # 站点级统计，方便快速看出哪个站点配置可能有问题
        site_stats = defaultdict(lambda: {"count": 0, "short": 0, "no_image": 0, "total_len": 0})
        SHORT_THRESHOLD = 80  # 判断“正文过短”的阈值

        for item in limited_filtered:
            sc = item["site_code"]
            text = item.get("content_text") or ""
            text_len = len(text)
            images = item.get("image_urls") or []

            stat = site_stats[sc]
            stat["count"] += 1
            stat["total_len"] += text_len
            if text_len < SHORT_THRESHOLD:
                stat["short"] += 1
            if not images:
                stat["no_image"] += 1

        print("\n==== 每个站点的抓取效果汇总（用于检查 selectors 配置） ====")
        for sc in sorted(target_sites):
            stat = site_stats.get(sc)
            if not stat:
                print(f"- {sc}: 本次未抓取到记录（可能 news_info 里没有该站点的未抓取数据）")
                continue
            avg_len = stat["total_len"] // stat["count"] if stat["count"] else 0
            print(
                f"- {sc}: 总记录 {stat['count']} 条，"
                f"平均正文长度 {avg_len} 字，"
                f"短正文(<{SHORT_THRESHOLD}字) {stat['short']} 条，"
                f"无图片 {stat['no_image']} 条"
            )
        print("\n提示：某个站点如果“平均正文长度很小”或者“短正文、无图片占多数”，基本可以判断 selectors 需要再调。")

        # 将带图片 URL 的正文写入 test_news 表
        print("\n==== 开始写入 test_news 表（正文中已插入图片 URL） ====")
        saved = 0
        for item in limited_filtered:
            site_code = item["site_code"]
            name = item["name"]
            title = item["title"]
            detail_url = item["detail_url"]
            publish_time = item["publish_time"]
            content_html = item["content_html"]
            image_urls = item.get("image_urls") or []

            # 基于正文 HTML，把 <img> 替换成对应的图片 URL 文本，保留原位置
            soup = BeautifulSoup(content_html, "html.parser")
            for img in soup.find_all("img"):
                src = (
                    img.get("data-uploadpic") or
                    img.get("oldsrc") or
                    img.get("data-src") or
                    img.get("data-original") or
                    img.get("data-lazy-src") or
                    img.get("src")
                )
                if not src:
                    img.decompose()
                    continue
                full_url = urljoin(detail_url, src)
                img.replace_with(full_url)

            content_with_images = soup.get_text("\n", strip=True)
            image_urls_json = json.dumps(image_urls, ensure_ascii=False) if image_urls else None

            db.insert_test_news(
                site_code=site_code,
                name=name,
                title=title,
                detail_url=detail_url,
                publish_time=publish_time,
                content_with_images=content_with_images,
                image_urls_json=image_urls_json,
            )
            saved += 1

        print(f"写入 test_news 完成，共写入 {saved} 条记录。")
    finally:
        db.disconnect()


if __name__ == "__main__":
    main()
