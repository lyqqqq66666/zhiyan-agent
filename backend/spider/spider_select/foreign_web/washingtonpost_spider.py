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
from datetime import datetime, timedelta
import json
import re
import os
import sys

# 配置项
CONFIG = {
    "base_url": "https://www.washingtonpost.com/politics/",
    "page_param": "page",
    "start_page": 1,
    "end_page": 10,
    "request_delay": (2, 4),
    "page_load_timeout": 60,  # 增加超时时间以适应VPN连接
    "news_card_selector": "a[data-pb-local-content-field='web_headline']",
    "title_selector": "h3[data-qa='card-title']",
    "site_code": "washingtonpost",
    "site_name": "华盛顿邮报_政治"
}

def load_db_config(config_file="db_config.json"):
    """读取数据库配置文件"""
    if not os.path.isabs(config_file):
        # 获取当前脚本所在目录（foreign_web），然后向上两级到 spider_select 目录
        current_dir = os.path.dirname(os.path.abspath(__file__))
        # 配置文件在上级目录：/home/ubuntu/projects/spider_select/db_config.json
        spider_select_dir = os.path.dirname(current_dir)
        config_file = os.path.join(spider_select_dir, config_file)
    with open(config_file, "r", encoding="utf-8") as f:
        return json.load(f)

def get_matched_keyword(title, keywords):
    """根据标题找到匹配的关键字"""
    for keyword in keywords:
        if keyword.lower() in title.lower():
            return keyword
    return None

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
            print("✅ 数据库连接成功")
        except Exception as e:
            print(f"❌ 数据库连接失败: {e}")
            raise
    
    def get_keywords(self):
        """获取所有关键词"""
        try:
            sql = "SELECT keyword FROM news_param"
            self.cursor.execute(sql)
            results = self.cursor.fetchall()
            keywords = [row[0] for row in results]
            print(f"✅ 从数据库加载到 {len(keywords)} 个关键词")
            return keywords
        except Exception as e:
            print(f"❌ 读取关键词失败: {e}")
            raise
    
    def insert_article(self, site_code, name, title, detail_url, publish_time, keyword):
        """插入文章到detail_url_international表"""
        try:
            sql = """INSERT INTO detail_url_international 
                     (`site_code`, `name`, `title`, `detail_url`, `publish_time`, `catch_date`, `keyword`) 
                     VALUES (%s, %s, %s, %s, %s, %s, %s)
                     ON DUPLICATE KEY UPDATE 
                     `catch_date`=VALUES(`catch_date`),
                     `keyword`=VALUES(`keyword`)"""
            self.cursor.execute(sql, (site_code, name, title, detail_url, publish_time, datetime.now(), keyword))
            self.connection.commit()
            return True
        except Exception as e:
            self.connection.rollback()
            return False
    
    def disconnect(self):
        """断开数据库连接"""
        try:
            if self.cursor:
                self.cursor.close()
            if self.connection:
                self.connection.close()
            print("✅ 数据库连接已关闭")
        except Exception as e:
            print(f"关闭数据库连接失败: {e}")

class ForeignNewsSpider:
    def __init__(self, config, db_manager, keywords, target_date=None, date_mode="yesterday"):
        self.config = config
        self.db_manager = db_manager
        self.keywords = keywords
        self.target_date = target_date
        self.date_mode = date_mode
        self.driver = None
        self._init_driver()

    def _init_driver(self):
        """初始化Selenium WebDriver"""
        chrome_options = Options()
        # 服务器环境必须使用 headless 模式（无头模式）
        chrome_options.add_argument('--headless')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')  # 无头模式需要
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

    def extract_date_from_url(self, url):
        """从URL中提取发布日期，格式：/YYYY/MM/DD/"""
        try:
            pattern = r'/(\d{4})/(\d{1,2})/(\d{1,2})/'
            match = re.search(pattern, url)
            if match:
                year, month, day = match.groups()
                return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
        except:
            pass
        return None

    def should_include_article(self, publish_time):
        """判断文章是否应该被包含（根据日期模式）"""
        if not publish_time or publish_time == "未获取到日期":
            return False
        
        try:
            publish_date = datetime.strptime(publish_time, "%Y-%m-%d")
            
            if self.date_mode == "yesterday":
                yesterday = datetime.now() - timedelta(days=1)
                return publish_date.date() == yesterday.date()
            elif self.date_mode == "specific":
                return self.target_date and publish_date.date() == self.target_date.date()
            elif self.date_mode == "before":
                return self.target_date and publish_date.date() <= self.target_date.date()
            return True
        except:
            return False

    def get_page_content(self, url, max_retries=3):
        """加载页面并返回HTML内容，带重试机制"""
        for retry in range(max_retries):
            try:
                if retry > 0:
                    time.sleep(random.uniform(5, 8))
                    print(f"重试加载页面 (尝试 {retry + 1}/{max_retries})...")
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
                print(f"页面加载失败: {e}")
        
        return None

    def parse_news_card(self, card):
        """解析新闻卡片，提取标题、链接、发布日期"""
        news_item = {}
        
        title_elem = card.select_one(self.config["title_selector"])
        news_item["title"] = title_elem.get_text(strip=True) if title_elem else card.get_text(strip=True)[:100]

        link = card.get("href", "")
        if link:
            if link.startswith("/"):
                link = "https://www.washingtonpost.com" + link
            elif not link.startswith("http"):
                link = "https://www.washingtonpost.com/" + link
        news_item["link"] = link

        news_item["publish_time"] = self.extract_date_from_url(link) or "未获取到日期"
        
        return news_item

    def crawl_page(self, page_num):
        """爬取指定页码的新闻列表"""
        page_url = f"{self.config['base_url']}?{self.config['page_param']}={page_num}"
        print(f"\n开始爬取第 {page_num} 页: {page_url}")
        
        html_content = self.get_page_content(page_url)
        if not html_content:
            return False
        
        soup = BeautifulSoup(html_content, "html.parser")
        news_cards = soup.select(self.config["news_card_selector"])
        
        if not news_cards:
            return False
        
        print(f"找到 {len(news_cards)} 个新闻卡片")
        
        valid_count = 0
        for idx, card in enumerate(news_cards, 1):
            news_item = self.parse_news_card(card)
            title = news_item.get("title", "")
            publish_time = news_item.get("publish_time", "")
            link = news_item.get("link", "")
            
            if not title or not link:
                continue
            
            matched_keyword = get_matched_keyword(title, self.keywords)
            if not matched_keyword:
                continue
            
            if not self.should_include_article(publish_time):
                continue
            
            if self.db_manager.insert_article(
                self.config["site_code"],
                self.config["site_name"],
                title,
                link,
                publish_time,
                matched_keyword
            ):
                valid_count += 1
                print(f"[{idx}/{len(news_cards)}] ✅ {title[:60]}... | {publish_time} | 关键字: {matched_keyword}")
        
        print(f"第 {page_num} 页处理完成，有效文章数: {valid_count}")
        
        # 如果是指定日期模式且本页无有效数据，返回False表示可以停止
        if valid_count == 0 and self.date_mode in ["specific", "yesterday"]:
            return False
        
        return True

    def run(self):
        """执行爬虫主逻辑"""
        print(f"\n华盛顿邮报政治版块爬虫")
        print(f"日期模式: {self.date_mode}")
        if self.target_date:
            print(f"目标日期: {self.target_date.strftime('%Y-%m-%d')}")
        print(f"页码范围: {self.config['start_page']}-{self.config['end_page']}\n")
        
        for page in range(self.config["start_page"], self.config["end_page"] + 1):
            if not self.crawl_page(page):
                print(f"第 {page} 页没有符合条件的数据，停止爬取")
                break
            if page < self.config["end_page"]:
                time.sleep(random.uniform(3, 5))
        
        print(f"\n✅ 爬取完成！")

    def close(self):
        """关闭浏览器"""
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass

def print_usage():
    """打印使用说明"""
    print("华盛顿邮报政治版块爬虫 - 使用说明：")
    print("=" * 60)
    print("  python washingtonpost_spider.py                    # 爬取昨天的新闻（默认）")
    print("  python washingtonpost_spider.py YYYYMMDD          # 爬取指定日期的新闻（如：20240115）")
    print("  python washingtonpost_spider.py before:YYYYMMDD   # 爬取指定日期之前的新闻（如：before:20240115）")
    print("  python washingtonpost_spider.py --help            # 显示此帮助信息")
    print("=" * 60)

def parse_arguments():
    """解析命令行参数"""
    if len(sys.argv) == 1:
        # 默认：爬取昨天的新闻
        target_date = datetime.now() - timedelta(days=1)
        date_mode = "yesterday"
        print(f"\n默认模式：将爬取昨天 ({target_date.strftime('%Y-%m-%d')}) 的新闻")
        return target_date, date_mode
    
    elif len(sys.argv) == 2:
        arg = sys.argv[1]
        
        if arg in ["--help", "-h", "help"]:
            print_usage()
            return None, None
        
        elif arg.startswith("before:"):
            # 爬取指定日期之前的新闻
            date_str = arg.replace("before:", "")
            try:
                target_date = datetime.strptime(date_str, '%Y%m%d')
                date_mode = "before"
                print(f"\n日期之前模式：将爬取 {target_date.strftime('%Y-%m-%d')} 之前的新闻")
                return target_date, date_mode
            except ValueError:
                print("错误：日期格式不正确，请使用YYYYMMDD格式（如：before:20240115）")
                return None, None
        
        elif len(arg) == 8 and arg.isdigit():
            # 指定日期格式：YYYYMMDD
            try:
                target_date = datetime.strptime(arg, '%Y%m%d')
                date_mode = "specific"
                print(f"\n指定日期模式：将爬取 {target_date.strftime('%Y-%m-%d')} 的新闻")
                return target_date, date_mode
            except ValueError:
                print("错误：日期格式不正确，请使用YYYYMMDD格式（如：20240115）")
                return None, None
        
        else:
            print("错误：参数格式不正确")
            print_usage()
            return None, None
    
    else:
        print("错误：参数过多")
        print_usage()
        return None, None

def main():
    """主函数"""
    try:
        # 解析命令行参数
        target_date, date_mode = parse_arguments()
        if target_date is None and date_mode is None:
            return
        
        # 连接数据库
        db_manager = DatabaseManager()
        db_manager.connect()
        
        # 加载关键词
        keywords = db_manager.get_keywords()
        if not keywords:
            print("❌ 没有找到关键词，程序退出")
            return
        
        # 初始化爬虫
        spider = ForeignNewsSpider(CONFIG, db_manager, keywords, target_date, date_mode)
        
        try:
            spider.run()
        finally:
            spider.close()
            db_manager.disconnect()
        
    except KeyboardInterrupt:
        print("\n\n⚠️  程序被用户中断")
    except Exception as e:
        print(f"\n❌ 程序执行出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
