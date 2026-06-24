from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException
from bs4 import BeautifulSoup
import pymysql
import time
import random
from datetime import datetime
import json
import os
import urllib.parse

# 配置项
CONFIG = {
    "page_load_timeout": 60,
    "request_delay": (2, 4),
    "title_selector": "h1#main-content[data-qa='headline']",
    "content_selector": "p[data-apitype='text']",
    "image_selector": "img[srcset]"
}

def load_db_config(config_file="db_config.json"):
    """读取数据库配置文件"""
    if not os.path.isabs(config_file):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        config_file = os.path.join(base_dir, config_file)
    with open(config_file, "r", encoding="utf-8") as f:
        return json.load(f)

class DatabaseManager:
    """数据库管理类"""
    def __init__(self, config_file="db_config.json"):
        self.config = load_db_config(config_file)
        self.connection = None
        self.cursor = None
    
    def connect(self):
        """连接数据库"""
        try:
            self.connection = pymysql.connect(**self.config)
            self.cursor = self.connection.cursor()
            print("数据库连接成功")
        except Exception as e:
            print(f"数据库连接失败: {e}")
            raise
    
    def get_urls_to_fetch(self, limit=None):
        """获取需要抓取的URL列表（排除已抓取的）"""
        sql = """
            SELECT d.detail_url 
            FROM detail_url_international d
            LEFT JOIN detail_content_international c ON d.detail_url = c.detail_url
            WHERE d.detail_url IS NOT NULL 
              AND d.detail_url <> ''
              AND c.detail_url IS NULL
            ORDER BY d.catch_date DESC
        """
        if limit:
            sql += " LIMIT %s"
            self.cursor.execute(sql, (limit,))
        else:
            self.cursor.execute(sql)
        
        urls = [row[0] for row in self.cursor.fetchall()]
        print(f"找到 {len(urls)} 个待抓取的URL")
        return urls
    
    def insert_content(self, detail_url, title, content_text, content_html, image_url):
        """插入文章内容到detail_content_international表"""
        sql = """INSERT INTO detail_content_international 
                 (`detail_url`, `title`, `content_text`, `content_html`, `image_url`, `fetched_at`) 
                 VALUES (%s, %s, %s, %s, %s, %s)
                 ON DUPLICATE KEY UPDATE 
                 `title`=VALUES(`title`),
                 `content_text`=VALUES(`content_text`),
                 `content_html`=VALUES(`content_html`),
                 `image_url`=VALUES(`image_url`),
                 `fetched_at`=VALUES(`fetched_at`)"""
        try:
            self.cursor.execute(sql, (detail_url, title, content_text, content_html, image_url, datetime.now()))
            self.connection.commit()
            return True
        except Exception as e:
            self.connection.rollback()
            print(f"插入数据失败: {e}")
            return False
    
    def disconnect(self):
        """断开数据库连接"""
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()
        print("数据库连接已关闭")

class ContentFetcher:
    def __init__(self, config, db_manager):
        self.config = config
        self.db_manager = db_manager
        self.driver = None
        self._init_driver()

    def _init_driver(self):
        """初始化Selenium WebDriver"""
        chrome_options = Options()
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        chrome_options.add_argument('--ignore-certificate-errors')
        chrome_options.add_argument('--ignore-ssl-errors')
        chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        chrome_options.add_argument('--window-size=1920,1080')
        chrome_options.add_argument('--log-level=3')
        
        self.driver = webdriver.Chrome(options=chrome_options)
        self.driver.set_page_load_timeout(self.config["page_load_timeout"])
        self.driver.implicitly_wait(10)
        
        self.driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
            'source': 'Object.defineProperty(navigator, "webdriver", {get: () => undefined})'
        })

    def extract_image_url(self, img_tag):
        """从img标签中提取原始图片URL"""
        def get_original_url(url):
            """从imrs.php URL中提取原始图片URL"""
            if 'imrs.php' in url:
                parsed = urllib.parse.urlparse(url)
                params = urllib.parse.parse_qs(parsed.query)
                return params.get('src', [url])[0]
            return url
        
        # 优先从srcset中提取
        srcset = img_tag.get('srcset', '')
        if srcset:
            urls_with_size = []
            for item in srcset.split(','):
                parts = item.strip().rsplit(' ', 1)
                if len(parts) == 2:
                    url = get_original_url(parts[0].strip())
                    try:
                        size = int(parts[1].strip().rstrip('w'))
                        urls_with_size.append((url, size))
                    except:
                        urls_with_size.append((url, 0))
            if urls_with_size:
                return max(urls_with_size, key=lambda x: x[1])[0]
        
        # 如果没有srcset，使用src属性
        src = img_tag.get('src', '')
        return get_original_url(src) if src else None

    def get_page_content(self, url, max_retries=3):
        """加载页面并返回HTML内容，带重试机制"""
        for retry in range(max_retries):
            try:
                if retry > 0:
                    time.sleep(random.uniform(5, 8))
                    print(f"  重试加载页面 (尝试 {retry + 1}/{max_retries})...")
                else:
                    time.sleep(random.uniform(*self.config["request_delay"]))
                
                self.driver.get(url)
                
                try:
                    WebDriverWait(self.driver, self.config["page_load_timeout"]).until(
                        EC.presence_of_element_located((By.TAG_NAME, "body"))
                    )
                except TimeoutException:
                    pass  # 即使超时也尝试获取内容
                
                time.sleep(3)  # 等待动态内容加载
                
                page_source = self.driver.page_source
                if page_source and len(page_source) > 1000:
                    return page_source
                    
            except Exception as e:
                if retry < max_retries - 1:
                    continue
                print(f"  页面加载失败: {e}")
        
        return None

    def extract_content(self, url):
        """从详情页提取标题、正文和图片"""
        html_content = self.get_page_content(url)
        if not html_content:
            return None
        
        soup = BeautifulSoup(html_content, "html.parser")
        
        # 提取标题
        title_elem = soup.select_one(self.config["title_selector"])
        title = title_elem.get_text(strip=True) if title_elem else None
        
        # 提取正文（所有p[data-apitype="text"]标签）
        content_paragraphs = soup.select(self.config["content_selector"])
        content_text_list = []
        content_html_list = []
        
        for p in content_paragraphs:
            text = p.get_text(strip=True)
            if text:
                content_text_list.append(text)
                content_html_list.append(str(p))
        
        content_text = "\n\n".join(content_text_list) if content_text_list else None
        content_html = "\n".join(content_html_list) if content_html_list else None
        
        # 提取图片（优先选择fetchpriority="high"的图片）
        image_url = None
        img_tags = soup.select(self.config["image_selector"])
        for img in img_tags:
            if img.get('fetchpriority') == 'high' or not image_url:
                image_url = self.extract_image_url(img)
                if image_url and img.get('fetchpriority') == 'high':
                    break
        
        return {
            "title": title,
            "content_text": content_text,
            "content_html": content_html,
            "image_url": image_url
        }

    def fetch_url(self, url):
        """抓取单个URL的内容"""
        try:
            print(f"\n正在抓取: {url}")
            result = self.extract_content(url)
            
            if not result or not result.get("content_text"):
                print(f"无法提取内容")
                return False
            
            if self.db_manager.insert_content(
                detail_url=url,
                title=result.get("title", ""),
                content_text=result.get("content_text", ""),
                content_html=result.get("content_html", ""),
                image_url=result.get("image_url", "")
            ):
                title = result.get("title", "")[:60] or "无标题"
                content_len = len(result.get("content_text", ""))
                image_info = "有图片" if result.get("image_url") else "无图片"
                print(f"成功 | 标题: {title}... | 正文长度: {content_len} | {image_info}")
                return True
            else:
                print(f"保存失败")
                return False
        except Exception as e:
            print(f"抓取失败: {e}")
            return False

    def run(self, limit=None):
        """执行抓取主逻辑"""
        print(f"\n华盛顿邮报内容抓取程序\n")
        
        urls = self.db_manager.get_urls_to_fetch(limit=limit)
        if not urls:
            print("没有待抓取的URL")
            return
        
        total = len(urls)
        success_count = fail_count = 0
        
        for idx, url in enumerate(urls, 1):
            print(f"[{idx}/{total}]", end="")
            if self.fetch_url(url):
                success_count += 1
            else:
                fail_count += 1
            
            if idx % 10 == 0:
                print(f"\n进度统计: 成功 {success_count}, 失败 {fail_count}, 总计 {idx}/{total}")
        
        print(f"\n\n抓取完成！总计: {total} 条 | 成功: {success_count} 条 | 失败: {fail_count} 条")

    def close(self):
        """关闭浏览器"""
        if self.driver:
            self.driver.quit()

def main():
    """主函数"""
    try:
        db_manager = DatabaseManager()
        db_manager.connect()
        fetcher = ContentFetcher(CONFIG, db_manager)
        try:
            fetcher.run(limit=None)
        finally:
            fetcher.close()
            db_manager.disconnect()
    except KeyboardInterrupt:
        print("\n程序被用户中断")
    except Exception as e:
        print(f"\n程序执行出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()

