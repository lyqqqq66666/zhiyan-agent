# coding: utf-8
import json
import os
from bs4 import BeautifulSoup
import pymysql
import chardet
import requests
import re
from datetime import datetime,timedelta
import logging 
import sys

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('news_spider.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)
import logging

def get_matched_keyword(title, keywords):
    """
    根据标题找到匹配的关键字
    返回匹配到的第一个关键字，如果没有匹配则返回None
    """
    for keyword in keywords:
        if keyword in title:
            return keyword
    return None

def get_user_date_choice():
    """

    如果用户指定了日期，则爬取该日的日期
    如果用户不选择日期，则爬取当天的前一天的内容
    """
    print("=" * 60)
    print("舆论网站爬虫系统")
    print("=" * 60)
    print("请选择爬取日期：")
    print("1. 爬取指定日期")
    print("2. 爬取昨天的内容（默认）")
    print("3. 爬取今天的内容")
    print("4. 爬取最近3个月的内容")
    
    while True:
        try:
            choice = input("请输入选择 (1-4): ").strip()
            if not choice:
                choice = "2"
            
            if choice == "1":
                # 用户指定日期
                while True:
                    date_str = input("请输入日期 (格式: YYYY-MM-DD，例如: 2024-01-15): ").strip()
                    try:
                        target_date = datetime.strptime(date_str, "%Y-%m-%d")
                        return target_date, "specific"
                    except ValueError:
                        print("日期格式错误，请重新输入！")
            
            elif choice == "2":
                # 爬取昨天的内容
                target_date = datetime.now() - timedelta(days=1)
                return target_date, "yesterday"
            
            elif choice == "3":
                # 爬取今天的内容
                target_date = datetime.now()
                return target_date, "today"
            
            elif choice == "4":
                # 爬取最近3个月的内容
                return None, "three_months"
            
            else:
                print("无效选择，请输入 1-4 之间的数字！")
                
        except KeyboardInterrupt:
            print("\n程序被用户中断")
            exit()
        except Exception as e:
            print(f"输入错误: {e}")


# 关键词列表 - 从数据库读取
def load_keywords_from_db(db_manager):
    """
    从数据库加载关键词列表
    """
    try:
        sql = "SELECT keyword FROM news_param"
        db_manager.cursor.execute(sql)
        results = db_manager.cursor.fetchall()
        keywords = [row[0] for row in results]
        logger.info(f"从数据库加载到 {len(keywords)} 个关键词")
        return keywords
    except Exception as e:
        logger.error(f"从数据库加载关键词失败: {e}")
        raise

# 关键词列表 - 从外部JSON文件读取（保留作为备用方案）
def load_keywords_from_file(config_file="keywords.json"):
    try:
        with open(config_file, "r", encoding="utf-8") as f:
            config = json.load(f)
            if "keywords" not in config:
                raise ValueError("关键词配置文件缺少 'keywords' 字段")
            return config["keywords"]
    except FileNotFoundError:
        logger.error(f"关键词配置文件 {config_file} 不存在")
        raise
    except json.JSONDecodeError:
        logger.error(f"关键词配置文件 {config_file} 格式错误")
        raise
    except Exception as e:
        logger.error(f"读取关键词配置文件失败: {e}")
        raise

# 全局关键词列表，将在main函数中初始化
keywords = []

# 特殊网站列表
special_sites=[
    "cmbchina",
    "cmbc",
    "sxccb",
    "nbcb"
]

# 读取数据库配置文件，此处暂时先配置成了本地数据库，之后本地测试好再到公司的数据库测试
def load_db_config(config_file="db_config.json"):
    try:
        config_path = config_file
        if not os.path.isabs(config_file):
            base_dir = os.path.dirname(os.path.abspath(__file__))
            config_path = os.path.join(base_dir, config_file)
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
            # 检查必要的配置项
            required_fields = ["host", "port", "user", "passwd", "db", "charset"]
            for field in required_fields:
                if field not in config:
                    raise ValueError(f"数据库配置文件缺少必要字段: {field}")
            return config
    except FileNotFoundError:
        logger.error(f"数据库配置文件 {config_path} 不存在")
        raise
    except json.JSONDecodeError:
        logger.error(f"数据库配置文件 {config_file} 格式错误")
        raise
    except Exception as e:
        logger.error(f"读取数据库配置文件失败: {e}")
        raise
    
#数据库管理类，负责连接、插入数据和断开数据库连接
class DatabaseManager:
    # 初始化数据库连接
    def __init__(self, config_file="db_config.json"):
        self.config = load_db_config(config_file)
        self.connection = None
        self.cursor = None
     #数据库的连接
    def connect(self):
        try:
            self.connection = pymysql.connect(**self.config)
            self.cursor = self.connection.cursor()
            logger.info("数据库连接成功")
        except Exception as e:
            logger.error(f"数据库连接失败: {e}")
            raise

    def insert_announcement(self, site_code, name, title, official_website, link, publish_time, keyword=None, prefix_number=None, suffix=None):
        # 处理SQL特殊字符，避免SQL注入
        print(f"🔍 准备写入数据库: {title}")
        def escape_sql_string(s):
            if s is None:
                return ''
            return str(s).replace("'", "''").replace("\\", "\\\\")
        
        # 拼接完整的详情链接URL
        detail_url = ""
        if official_website and link:
            # 如果link已经是完整URL，直接使用
            if link.startswith('http'):
                detail_url = link
            else:
                # 拼接官网和详情链接
                if link.startswith('/'):
                    detail_url = official_website + link
                else:
                    detail_url = official_website + '/' + link
        elif link:
            detail_url = link
        else:
            detail_url = ""
        
        try:
            # 写入数据库,游标cursor.execute()执行sql语句，connection.commit()提交事务
            db_sql = "INSERT INTO news_info (`site_code`,`name`, `title`, `detail_url`,`publish_time`, `catch_date`, `keyword`) VALUES (%s,%s, %s, %s,%s,%s,%s)"
            print(f"🔍 执行SQL: {db_sql}")
            self.cursor.execute(
                db_sql, (site_code, name, title, detail_url, publish_time, datetime.now(), keyword)
            )
            self.connection.commit()
            print(f"✅ 成功写入数据库: {site_code} - {title[:50]}...")
            logger.info(f"成功写入数据库: {site_code} - {title}")
        except Exception as e:
            self.connection.rollback()
            print(f"❌ 写入数据失败: {e}")
            logger.error(f"写入数据失败: {e}")

    def get_sites_info(self, condition=None):
        try:
            if condition:
                sql = "SELECT * FROM site_data WHERE " + condition
            else:
                sql = "SELECT * FROM site_data"

            self.cursor.execute(sql)#执行SQL语句
            results = self.cursor.fetchall()#获取site_data的所有数据
            logger.info(f"从数据库读取到 {len(results)} 条网站配置信息")
            return results
        except Exception as e:
            logger.error(f"读取网站配置信息失败: {e}")
            raise

    def get_keywords(self):
        """
        获取所有关键词
        """
        try:
            sql = "SELECT keyword FROM news_param"
            self.cursor.execute(sql)
            results = self.cursor.fetchall()
            keywords = [row[0] for row in results]
            logger.info(f"从数据库读取到 {len(keywords)} 个关键词")
            return keywords
        except Exception as e:
            logger.error(f"读取关键词失败: {e}")
            raise

     #清楚三个月前的数据
    def clean_news_info(self, condition=None):
        try:
            sql = "DELETE FROM news_info WHERE catch_date < now() - interval 3 month"
            self.cursor.execute(sql)
            self.connection.commit()
            logger.info("清理3个月前的数据完成")
        except Exception as e:
            self.connection.rollback()
            logger.error(f"清理数据失败: {e}")

    #断开数据库的链连接
    def disconnect(self):
        try:
            if self.cursor:
                self.cursor.close()
            if self.connection:
                self.connection.close()
            logger.info("数据库连接已关闭")
        except Exception as e:
            logger.error(f"关闭数据库连接失败: {e}")

    def insert_news_content(self, site_code, name, title, detail_url, publish_time, content_text, content_html, image_url=None):
        """
        将正文内容写入 news 表
        """
        sql = """
            INSERT INTO news
            (site_code, name, title, detail_url, publish_time, content_text, content_html, image_url, fetched_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW())
            ON DUPLICATE KEY UPDATE
                name=VALUES(name),
                publish_time=VALUES(publish_time),
                content_text=VALUES(content_text),
                content_html=VALUES(content_html),
                image_url=VALUES(image_url),
                fetched_at=VALUES(fetched_at)
        """
        try:
            self.cursor.execute(sql, (site_code, name, title, detail_url, publish_time, content_text, content_html, image_url))
            self.connection.commit()
            logger.info("news 表写入成功: %s", title[:50])
        except Exception as e:
            self.connection.rollback()
            logger.error("news 表写入失败: %s", e)
            raise

    def insert_test_news(
        self,
        site_code,
        name,
        title,
        detail_url,
        publish_time,
        content_with_images,
        image_urls_json,
    ):
        """
        将带图片 URL 的正文写入 test_news 表（仅用于国内新增站点测试）
        """
        sql = """
            INSERT INTO test_news
            (site_code, name, title, detail_url, publish_time, content_with_images, image_urls, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
            ON DUPLICATE KEY UPDATE
                name=VALUES(name),
                publish_time=VALUES(publish_time),
                content_with_images=VALUES(content_with_images),
                image_urls=VALUES(image_urls),
                created_at=VALUES(created_at)
        """
        try:
            self.cursor.execute(
                sql,
                (
                    site_code,
                    name,
                    title,
                    detail_url,
                    publish_time,
                    content_with_images,
                    image_urls_json,
                ),
            )
            self.connection.commit()
            logger.info("test_news 表写入成功: %s", title[:50])
        except Exception as e:
            self.connection.rollback()
            logger.error("test_news 表写入失败: %s", e)
            raise


def get_official_website(url):
    #定义匹配的正则表达式
    pattern = r"(https?://(?:www\.)?[^/]+)"
    match = re.search(pattern, url)
    if match:
        return match.group(1)
    return None


#Site类定义，存储网站相关信息
class Site:
    def __init__(
        self,
        site_code,
        name,
        base_url,
        prefix_number,
        middle_part,
        suffix,
        headers,
        params,
        method,
        respones_url,
        respones_title,
        respones_data,
        date_class,
        date_class_parent,
        date_key,
        first_page
    ):
        self.site_code = site_code
        self.name = name
        self.base_url = base_url
        self.prefix_number = prefix_number
        self.middle_part = middle_part
        self.suffix = suffix
        self.headers = headers
        self.params = params
        self.method = method
        self.respones_data = respones_data
        self.respones_url = respones_url
        self.respones_title = respones_title
        self.date_class = date_class
        self.date_class_parent = date_class_parent
        self.date_key = date_key
        self.first_page = first_page

    def __repr__(self):
        return (
            f"Site(name={self.name}, site_code={self.site_code}, base_url={self.base_url}, "
            f"prefix_number={self.prefix_number}, middle_part={self.middle_part}, suffix={self.suffix}, "
            f"respones_url={self.respones_url}, respones_title={self.respones_title}, respones_data={self.respones_data}, "
            f"headers={self.headers}, params={self.params}, method={self.method},first_page={self.first_page})"
        )

#创建Site对象列表，从一个包含网站信息的site_info中解析出网站信息，并创建Site对象，然后将这些储存到site_objects列表中
def create_site_objects_from_db(sites_info):
    site_objects = []
    for site_info in sites_info:
        try:
            site_object = Site(
                site_code=site_info[1],  # site_code
                name=site_info[2],  # name
                base_url=site_info[3],  # base_url
                prefix_number=site_info[4],  # prefix_number
                middle_part=site_info[5],  # middle_part
                suffix=site_info[6],  # suffix
                headers=json.loads(
                    site_info[7]
                ),  # headers (converted from JSON string to dictionary)
                params=json.loads(
                    site_info[8]
                ),  # params (converted from JSON string to dictionary)
                method=site_info[9],  # method
                respones_url=site_info[10],  # respones_url
                respones_title=site_info[11],  # respones_title
                respones_data=site_info[12],  # respones_data
                date_class=site_info[13],  #date_class 用于记录获取日期的样式名或html结构
                date_class_parent=site_info[14],  #date_class 用于记录获取日期的样式名或html结构
                date_key=site_info[15],
                first_page=site_info[16]
            )
            site_objects.append(site_object)
        except Exception as e:
            logger.error(f"创建网站对象失败: {e}, 网站信息: {site_info}")
            continue
    return site_objects


# 打印格式化网站信息
def print_site_info(site):
    print(f"{'Site Code':<15}: {site.site_code}")
    print(f"{'Name':<15}: {site.name}")
    print("-" * 80)


def dynamic_access(data, path):#适合动态处理不确定的嵌套数据，处理json数据
    if path is None or path == "":
        return data
    else:
        keys = path.split(".")
        try:
            for key in keys:
                if isinstance(data, dict):
                    data = data.get(key, {})
                elif isinstance(data, list):
                    data = data[int(key)]
            return data
        except (KeyError, IndexError, ValueError, TypeError):
            return []

#正则匹配日期 作用是来源不同的日期结构，转化为统一的格式YYYY-MM-DD
def match_date(text,site_code):#
    # 如果text为None或空字符串，返回None
    if text is None or text == "":
        return None
        
    if isinstance(text,int):
        if site_code == 'nbcb':
            text = str(text)
            pattern = r'\d{4}\d{1,2}\d{1,2}'  # 匹配YYYYMMDD格式的日期
            dates = re.findall(pattern, text)
            date_obj = datetime.strptime(dates[0],"%Y%m%d")
            formatted_date_str = date_obj.strftime("%Y-%m-%d")
            return formatted_date_str
        else:    
            tm = text/1000.0 # 毫秒转为秒
            return datetime.fromtimestamp(tm).strftime("%Y-%m-%d")
    else:
        # 处理人民网格式：[2025年10月15日]
        if "年" in text and "月" in text and "日" in text:
            # 提取年月日
            pattern = r'(\d{4})年(\d{1,2})月(\d{1,2})日'
            match = re.search(pattern, text)
            if match:
                year, month, day = match.groups()
                return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
        
        # 处理中国日报格式：YYYY-MM-DD HH:mm，需要提取日期部分
        if site_code.startswith('chinadaily'):
            pattern_chinadaily = r'(\d{4})-(\d{2})-(\d{2})\s+\d{2}:\d{2}'
            match_chinadaily = re.search(pattern_chinadaily, str(text))
            if match_chinadaily:
                year, month, day = match_chinadaily.groups()
                return f"{year}-{month}-{day}"
        
        # 处理英文月份格式：Nov. 17, 2025 或 November 17, 2025 或 Nov 20, 2025
        if site_code in ['war_gov', 'rand_org']:
            # 匹配格式：Jan. 1, 2025 或 January 1, 2025 或 Nov 20, 2025
            pattern_en = r'([A-Za-z]+)\.?\s+(\d{1,2}),\s+(\d{4})'
            match_en = re.search(pattern_en, str(text))
            if match_en:
                month_str, day, year = match_en.groups()
                # 月份名称映射
                month_map = {
                    'jan': '01', 'january': '01',
                    'feb': '02', 'february': '02',
                    'mar': '03', 'march': '03',
                    'apr': '04', 'april': '04',
                    'may': '05',
                    'jun': '06', 'june': '06',
                    'jul': '07', 'july': '07',
                    'aug': '08', 'august': '08',
                    'sep': '09', 'september': '09',
                    'oct': '10', 'october': '10',
                    'nov': '11', 'november': '11',
                    'dec': '12', 'december': '12'
                }
                month_num = month_map.get(month_str.lower(), '01')
                return f"{year}-{month_num}-{day.zfill(2)}"
        
        text = str(text).replace("-","").replace("/","").replace(".","").replace(" ","")

    pattern_y = r'\d{4}'  # 判断当前日期是否缺少年份，缺少则补上当前年份
    if len(re.findall(pattern_y,text)) == 0:
        text = str(datetime.now().year) + "-" + text


    if "-" in text:
        pattern = r'\d{4}-\d{2}-\d{2}'  # 匹配YYYY-MM-DD格式的日期
    elif "/" in text:
        pattern = r'\d{4}\\/\d{1,2}\\/\d{1,2}'  # 匹配YYYY/MM/DD格式的日期
    else: 
        pattern = r'\d{4}\d{1,2}\d{1,2}'  # 匹配YYYYMMDD格式的日期
    dates = re.findall(pattern, text)
    print(dates)
    if len(dates) >0:
        if "-" not in text:   #同一返回日期格式YYYY-MM-DD
            date_obj = datetime.strptime(dates[0],"%Y%m%d")
            formatted_date_str = date_obj.strftime("%Y-%m-%d")
            return formatted_date_str
        else:
            return dates[0]  
    

def date_pattern(date_str):
    # 处理人民网格式
    if "年" in date_str and "月" in date_str and "日" in date_str:
        return re.findall(r'\d{4}年\d{1,2}月\d{1,2}日', date_str)
    elif "-" in date_str:
        return re.findall(r'\d{4}-\d{2}-\d{2}',date_str)  # 匹配YYYY-MM-DD格式的日期
    elif "/" in date_str:
        return  re.findall(r'\d{4}\\/\d{1,2}\\/\d{1,2}',date_str)  # 匹配YYYY/MM/DD格式的日期
    elif "." in date_str:
        return re.findall(r'\d{4}.\d{1,2}.\d{1,2}',date_str)  # 匹配YYYY.MM.DD格式的日期
    else: 
        return re.findall(r'\d{4}\d{2}\d{2}',date_str)  # 匹配YYYYMMDD格式的日期



class newsRspInfo:#这个类是用来封装新闻数据的，方便后续处理
    def __init__(
        self,
        title,
        href,
        pub_time,
    ):
        self.title = title
        self.href = href
        self.pub_time = pub_time

    def __repr__(self):
        return (
            f"newsRspInfo(title={self.title}, href={self.href}, pub_time={self.pub_time})"
        )

#该代码用于从html结构中提取数据，并封装成newsRspInfo对象
def handle_data(resp,date_class,date_class_parent,site_code,encode_str):
    # 处理编码问题
    if site_code == "hebnx":
        htmlCont = BeautifulSoup(resp, "html.parser",from_encoding=encode_str)
    elif site_code in ["people_military", "stats_gov", "pbc_gov"] or site_code.startswith('chinadaily'):
        # 人民网军事频道、国家统计局、中国人民银行和中国日报（所有版块）使用UTF-8编码
        # 如果resp是字符串，确保它是UTF-8编码的
        if isinstance(resp, str):
            # 如果已经是字符串，直接使用
            htmlCont = BeautifulSoup(resp, "html.parser")
        else:
            # 如果是字节，使用UTF-8解码
            htmlCont = BeautifulSoup(resp, "html.parser", from_encoding="utf-8")
    else:
        # 如果有检测到的编码，使用它；否则使用默认编码
        if encode_str:
            htmlCont = BeautifulSoup(resp, "html.parser", from_encoding=encode_str)
        else:
            htmlCont = BeautifulSoup(resp, "html.parser")
    
    # 对于pbc_gov，需要特殊处理：找到包含table的td[colspan="2"]
    if site_code == 'pbc_gov':
        print(f"🔍 pbc_gov特殊处理: 查找包含table的td[colspan=\"2\"]")
        all_tds = htmlCont.find_all('td', colspan="2")
        container = None
        for td in all_tds:
            tables = td.find_all('table')
            if len(tables) > 0:
                container = td
                print(f"🔍 找到包含{len(tables)}个table的td[colspan=\"2\"]")
                break
        if container:
            # 从容器中找到所有table，然后从每个table中找到包含a和span.hui12的td
            tables = container.find_all('table')
            uldata = []
            for table in tables:
                tds = table.find_all('td')
                for td in tds:
                    link = td.find('a')
                    date_elem = td.find('span', class_='hui12')
                    if link and date_elem:
                        uldata.append(td)
                        break
            print(f"🔍 从{len(tables)}个table中提取到{len(uldata)}个新闻项")
        else:
            print(f"⚠️  未找到包含table的td[colspan=\"2\"]，使用默认选择器")
            uldata = htmlCont.select(date_class_parent)
    elif site_code.startswith('chinadaily'):
        # 中国日报（所有版块）：需要先找到数据容器div.lft_art#left，然后从容器中查找div.tw3_01_2
        print(f"🔍 chinadaily特殊处理: 查找数据容器div.lft_art#left")
        container = htmlCont.select_one('div.lft_art#left')
        if not container:
            container = htmlCont.find('div', id='left')
        if not container:
            container = htmlCont.find('div', class_='lft_art')
        
        if container:
            print(f"🔍 找到数据容器，从容器中查找新闻项: div.tw3_01_2")
            # 使用CSS选择器，可以匹配class="mb10 tw3_01_2"这种情况
            uldata = container.select('div.tw3_01_2')
            print(f"🔍 从数据容器中提取到{len(uldata)}个新闻项")
        else:
            print(f"⚠️  未找到数据容器div.lft_art#left，使用默认选择器")
            uldata = htmlCont.select(date_class_parent)
    else:
        print(f"🔍 使用CSS选择器: {date_class_parent}")
        uldata = htmlCont.select(date_class_parent)  #获取数据列表
    print(f"🔍 找到父级元素: {len(uldata)}个")
    
    aTag = date_class
    resList = []
    timeList=[]
    aList=[]
    # print(uldata)
    for ul in uldata:
        print(f"🔍 处理父级元素: {ul.name}")
        if site_code == "mycc-bank":   #获取数据中的a标签
            aList = ul.find_all("li")
        else:
            aList = ul.find_all("a")
        print(f"🔍 找到链接: {len(aList)}个")
        # print(match_date(str(ul),site_code=site_code))
        if date_class and date_class.strip():
            timeList = ul.select(date_class)   #获取数据中的日志标签
            print(f"🔍 找到时间: {len(timeList)}个")

        if site_code == 'hebnx':
            timeList = []
            timeList.append(ul)
        elif site_code == 'fmprc':
            # 外交部网站：时间信息在链接文本中，格式为（2025-07-04）
            timeList = []
            for aData in aList:
                # 从链接文本中提取时间
                link_text = aData.get_text()
                # 查找（YYYY-MM-DD）格式的时间
                time_match = re.search(r'（(\d{4}-\d{2}-\d{2})）', link_text)
                if time_match:
                    # 创建一个模拟的时间元素
                    time_element = BeautifulSoup(f'<span>{time_match.group(1)}</span>', 'html.parser').span
                    timeList.append(time_element)
                else:
                    # 如果没有找到时间，添加空元素
                    time_element = BeautifulSoup('<span></span>', 'html.parser').span
                    timeList.append(time_element)
        elif site_code == 'war_gov':
            # 美国国防部网站：时间信息在time标签的data-dateap属性中，格式为"Nov. 17, 2025"
            # 需要确保链接和时间一一对应，从每个新闻项中分别获取
            timeList = []
            # 重新获取链接列表，确保顺序一致
            aList = []
            for ul_item in uldata:
                # 从每个新闻项中获取链接和时间
                item_links = ul_item.select('a.link-overlay')
                item_times = ul_item.select('time')
                # 确保链接和时间数量一致
                for i, link in enumerate(item_links):
                    aList.append(link)
                    if i < len(item_times):
                        timeList.append(item_times[i])
                    else:
                        # 如果没有时间，添加空元素
                        time_element = BeautifulSoup('<time></time>', 'html.parser').time
                        timeList.append(time_element)
        elif site_code == 'people_military':
            # 人民网军事频道：每个li中包含一个a标签和一个em标签（日期）
            # 需要确保链接和时间一一对应
            timeList = []
            aList = []
            for li_item in uldata:
                # 从每个li中获取链接和日期
                link = li_item.select_one('a')
                date_elem = li_item.select_one('em')
                if link:
                    aList.append(link)
                    if date_elem:
                        timeList.append(date_elem)
                    else:
                        # 如果没有日期，添加空元素
                        date_element = BeautifulSoup('<em></em>', 'html.parser').em
                        timeList.append(date_element)
        elif site_code == 'stats_gov':
            # 国家统计局：每个li中包含多个a标签（不同屏幕尺寸）和一个span标签（日期）
            # 需要确保链接和时间一一对应，使用第一个a标签
            timeList = []
            aList = []
            for li_item in uldata:
                # 从每个li中获取第一个a标签和日期
                link = li_item.select_one('a')
                date_elem = li_item.select_one('span')
                if link:
                    aList.append(link)
                    if date_elem:
                        timeList.append(date_elem)
                    else:
                        # 如果没有日期，添加空元素
                        date_element = BeautifulSoup('<span></span>', 'html.parser').span
                        timeList.append(date_element)
        elif site_code == 'pbc_gov':
            # 中国人民银行：每个td中包含一个a标签和一个span.hui12标签（日期）
            # uldata已经是包含a和span.hui12的td列表，需要从每个td中提取链接和日期
            timeList = []
            aList = []
            for td_item in uldata:
                # 从每个td中获取a标签和日期
                link = td_item.find('a')
                date_elem = td_item.find('span', class_='hui12')
                if link:
                    aList.append(link)
                    if date_elem:
                        timeList.append(date_elem)
                    else:
                        # 如果没有日期，添加空元素
                        date_element = BeautifulSoup('<span></span>', 'html.parser').span
                        timeList.append(date_element)
        elif site_code.startswith('chinadaily'):
            # 中国日报（所有版块）：每个div.tw3_01_2中包含h4 > a（链接和标题）和b（日期）
            timeList = []
            aList = []
            for item in uldata:
                # 从每个div中获取h4 > a标签和日期
                h4 = item.find('h4')
                if h4:
                    link = h4.find('a')
                    if link:
                        aList.append(link)
                        # 查找日期（在b标签中）
                        date_elem = item.find('b')
                        if date_elem:
                            timeList.append(date_elem)
                        else:
                            # 如果没有日期，添加空元素
                            date_element = BeautifulSoup('<b></b>', 'html.parser').b
                            timeList.append(date_element)

        print(f"🔍 时间列表: {timeList}")
        # print(aList)
        i = 0
        print(f"🔍 开始处理循环: 链接数={len(aList)}, 时间数={len(timeList)}")
        for aData in aList:
            print(f"🔍 处理第{i+1}个链接: {aData.get('href', '')[:50]}...")
            try:
                if date_class is not None:
                    if i >= len(timeList):
                        print(f"🔍 时间索引超出范围: i={i}, timeList长度={len(timeList)}")
                        break
                    # 对于war_gov网站，从time标签的data-dateap属性获取日期
                    if site_code == 'war_gov':
                        date_attr = timeList[i].get('data-dateap', '')
                        print(f"🔍 检查时间属性: {date_attr}")
                        if date_attr:
                            pubTme = match_date(date_attr, site_code=site_code)
                            print(f"🔍 时间匹配成功: {pubTme}")
                            i = i + 1
                        else:
                            print(f"🔍 未找到data-dateap属性")
                            i = i + 1
                            continue
                    else:
                        print(f"🔍 检查时间: {timeList[i].text}")
                        if len(date_pattern(timeList[i].text)) >0:  #这里处理：当存在与日期内容相同标签但非日期内容的数据进行排除
                            print(f"🔍 时间匹配成功")
                            if aTag != "a":
                                # pubTme = timeList[i].text.replace(".","-").replace("/","-").replace("[","").replace("]","").replace("发布时间：","").replace("：","")
                                pubTme = match_date(timeList[i].text,site_code=site_code)
                            else:
                                pubTme = match_date(aData.get("href"),site_code=site_code)
                            i=i+1    
                        else:
                            i=i+1
                            continue

                    # 获取标题数据
                    if site_code == 'war_gov':
                        # 对于war_gov，标题在h3.title span中，需要从父级元素获取
                        parent = aData.find_parent()
                        if parent:
                            title_elem = parent.select_one('h3.title span')
                            if title_elem:
                                tltVal = title_elem.get_text().strip()
                            else:
                                tltVal = aData.get("title") or aData.text
                        else:
                            tltVal = aData.get("title") or aData.text
                    elif site_code in ['stats_gov', 'pbc_gov']:
                        # 国家统计局和中国人民银行：优先使用title属性，如果没有则使用文本
                        tltVal = aData.get("title") or aData.get_text().strip()
                    elif aData.get("title") is None:
                        tltVal = aData.text
                    else:
                        tltVal = aData.get("title")
                    
                    if site_code == "mycc-bank":    # 获取明细链接
                        loca = aData.get("onclick")
                        loca = loca.replace("window.location=","").replace("'","")
                    elif site_code == "ccb":
                        loca = aData.get("hrefurl")
                    else:
                        loca = aData.get("href")
                        # 处理相对路径链接
                        if loca and not loca.startswith('http'):
                            if site_code == 'rand_org':
                                loca = 'https://www.rand.org' + loca
                            elif site_code == 'people_military':
                                loca = 'http://military.people.com.cn' + loca
                            elif site_code == 'stats_gov':
                                # 处理相对路径，如 ./202511/t20251114_1961863.html
                                if loca.startswith('./'):
                                    loca = 'https://www.stats.gov.cn/sj/sjjd/' + loca[2:]  # 去掉 ./
                                else:
                                    loca = 'https://www.stats.gov.cn/sj/sjjd/' + loca
                            elif site_code == 'pbc_gov':
                                # 处理相对路径，如 /goutongjiaoliu/113456/113469/5903922/index.html
                                loca = 'http://www.pbc.gov.cn' + loca
                            elif site_code.startswith('chinadaily'):
                                # 处理相对路径，如 //www.chinadaily.com.cn/a/202511/17/...
                                if loca.startswith('//'):
                                    loca = 'https:' + loca
                                elif loca.startswith('/'):
                                    loca = 'https://www.chinadaily.com.cn' + loca
                    newsInfo = newsRspInfo(   # 把数据封装成newsRspInfo对象，放入结果列表resList并返回
                        title=tltVal.strip(),
                        href=loca,
                        pub_time=pubTme.strip()
                    )
                    resList.append(newsInfo)
                else:
                    newsInfo = newsRspInfo(   # 把数据封装成newsRspInfo对象，放入结果列表resList并返回
                        title=aData.text,
                        href=aData.get("href"),
                        pub_time=""
                    )
                    resList.append(newsInfo)
            except Exception as e:
                logger.error(f"处理数据时发生错误: {str(e)}, 行数：{e.__traceback__.tb_lineno}")
            finally:
                print("-" * 80)

        # print("end")
    return resList


def handle_post(response,respones_data,site_code,respones_url,respones_title,date_key,name,official_website,db_manager,target_date=None,date_mode="three_months", prefix_number=None, suffix=None):
    # content = response.content
    # detected_encoding = chardet.detect(content)["encoding"]
    # response.encoding = detected_encoding
    
    #当前日期
    current_date = datetime.now()
    #获取一周前的日期
    one_week_ago = current_date - timedelta(days=7)
    #获取三个月前的日期
    three_months_ago = current_date - timedelta(days=90)


    if site_code == 'icbc':  #中国工商银行特殊处理，详情链接为全路径名
        official_website = ""
    elif site_code == 'bankcomm':  #建设银行特殊处理，详情页请求为post请求
        official_website = official_website+"/espuser/register/noticePage"
    elif site_code == 'cmbc':
        official_website = official_website+"/purchase/details.html?fdId="
    elif site_code == 'bankofbeijing':
        official_website = official_website+"/cms/default/webfile"
    elif site_code == 'nbcb':
        official_website = official_website+"/cpms/ananymous/cms/content?id="

    if response.status_code in [200]:
        # 适配各种嵌套返回的数据
        # print(response.json())
        rows = dynamic_access(response.json(), respones_data)
        # print(rows)
        for row in rows:
            # 获取链接和标题
            href = row.get(respones_url, "")
            if site_code == "citicbank":
                href = "#/article/"+str(href)
            title = row.get(respones_title, "")
            publish_time = match_date(row.get(date_key,""),site_code=site_code)
            print(publish_time)
            # 在关键词中的
            if any(keyword in title for keyword in keywords):
                # 获取匹配的关键字
                matched_keyword = get_matched_keyword(title, keywords)
                
                # 根据用户选择的日期模式进行过滤
                should_insert = False
                if date_mode == "one_week":
                    # 近一周内的公告进库
                    should_insert = one_week_ago <= datetime.strptime(publish_time,"%Y-%m-%d")
                elif date_mode == "three_months":
                    # 原逻辑：近3个月内的公告进库
                    should_insert = three_months_ago <= datetime.strptime(publish_time,"%Y-%m-%d")
                elif date_mode in ["specific", "yesterday", "today"]:
                    # 新逻辑：只爬取指定日期的公告
                    publish_date = datetime.strptime(publish_time,"%Y-%m-%d")
                    should_insert = publish_date.date() == target_date.date()
                #判断是否输入到数据库当中
                if should_insert:
                    db_manager.insert_announcement(site_code, name, title, official_website, href, publish_time, matched_keyword, prefix_number, suffix)
                    print(
                        f"网站：{name}, 标题: {title}, 详情链接: {href}, 发布时间：{publish_time}, 匹配关键字：{matched_keyword}"
                    )


def handle_get(response,site_code,date_key,date_class,date_class_parent,name,official_website,headers,db_manager,target_date=None,date_mode="three_months", prefix_number=None, suffix=None):
    print(f"🔍 进入handle_get函数: site_code={site_code}, name={name}")
    content = response.content
    detected_encoding = chardet.detect(content)["encoding"]
    # print(detected_encoding)
    if site_code == 'hebnx':
        detected_encoding = 'gb2312'
    elif site_code in ['people_military', 'stats_gov', 'pbc_gov'] or site_code.startswith('chinadaily'):
        # 人民网军事频道、国家统计局、中国人民银行和中国日报（所有版块）使用UTF-8编码
        detected_encoding = 'utf-8'
    # print(detected_encoding)    
    response.encoding = detected_encoding
    
    #当前日期
    current_date = datetime.now()
    #获取一周前的日期
    one_week_ago = current_date - timedelta(days=7)
    #获取三个月前的日期
    three_months_ago = current_date - timedelta(days=90)

    if site_code == 'hebnx':
        official_website = official_website+"/"
                
    if response.status_code in [200]:
        # 对于people_military、stats_gov、pbc_gov和chinadaily（所有版块），直接使用content并指定UTF-8编码，避免编码检测错误
        if site_code in ['people_military', 'stats_gov', 'pbc_gov'] or site_code.startswith('chinadaily'):
            response_text = response.content.decode('utf-8', errors='ignore')
        else:
            response_text = response.text

        if date_key is None:
            list = handle_data(response_text,date_class=date_class,date_class_parent=date_class_parent,site_code=site_code,encode_str=detected_encoding)
        else:
            list = handle_data(response_text,date_class=date_key,date_class_parent=date_class_parent,site_code=site_code,encode_str=detected_encoding)

        if site_code == 'snccb':  #遂宁银行特殊处理，公告首页列表没有日期信息，进入详情页获取
            for info in list:
                try:
                    response = requests.get(official_website+info.href, headers=headers, params={}, verify=True, timeout=30)
                    dateRegxList = re.findall(r'\d{4}年\d{1,2}月\d{1,2}日',response.text)
                    if dateRegxList:
                        pub_time = dateRegxList[len(dateRegxList)-1].replace("年","/").replace("月","/").replace("日","")
                        info.pub_time = match_date(pub_time,site_code=site_code)
                except requests.exceptions.SSLError:
                    # SSL错误时尝试不验证证书
                    try:
                        response = requests.get(official_website+info.href, headers=headers, params={}, verify=False, timeout=30)
                        dateRegxList = re.findall(r'\d{4}年\d{1,2}月\d{1,2}日',response.text)
                        if dateRegxList:
                            pub_time = dateRegxList[len(dateRegxList)-1].replace("年","/").replace("月","/").replace("日","")
                            info.pub_time = match_date(pub_time,site_code=site_code)
                    except Exception as e:
                        logger.error(f"遂宁银行详情页获取失败: {str(e)}")
                except Exception as e:
                    logger.error(f"遂宁银行详情页获取失败: {str(e)}")
                #print(match_date(info.pub_time))

        print(f"🔍 开始处理数据: 共{len(list)}条")
        
        # 如果没有数据，返回False表示应该停止爬取
        if len(list) == 0:
            print("⚠️  本页没有数据，停止爬取")
            return False
        
        # 检查是否所有数据的日期都太旧（超出目标日期范围）
        all_too_old = True
        has_valid_data = False
        
        for info in list:
            title = info.title
            print(f"🔍 处理数据: 标题={title[:30]}..., 时间={info.pub_time}, 链接={info.href}")
            if title:
                title = title.strip()
                href = info.href
                publish_time = info.pub_time
                
                # 检查日期是否在范围内
                if publish_time:
                    try:
                        publish_date = datetime.strptime(publish_time, "%Y-%m-%d")
                        if date_mode == "one_week":
                            # 如果日期在一周内，说明还有有效数据
                            if publish_date >= one_week_ago:
                                all_too_old = False
                                has_valid_data = True
                        elif date_mode == "three_months":
                            # 如果日期在3个月内，说明还有有效数据
                            if publish_date >= three_months_ago:
                                all_too_old = False
                                has_valid_data = True
                        elif date_mode in ["specific", "yesterday", "today"]:
                            # 如果日期匹配目标日期，说明还有有效数据
                            if publish_date.date() == target_date.date():
                                all_too_old = False
                                has_valid_data = True
                    except:
                        pass
                
                # 在关键词中的
                print(f"🔍 检查关键词匹配: 标题='{title[:50]}...', 关键词={keywords}")
                matched = any(keyword in title for keyword in keywords)
                print(f"🔍 匹配结果: {matched}")
                if matched:
                    # 获取匹配的关键字
                    matched_keyword = get_matched_keyword(title, keywords)
                    
                    # 根据用户选择的日期模式进行过滤
                    should_insert = False
                    if publish_time:
                        if date_mode == "one_week":
                            # 近一周内的公告进库
                            should_insert = one_week_ago <= datetime.strptime(publish_time,"%Y-%m-%d")
                        elif date_mode == "three_months":
                            # 原逻辑：近3个月内的公告进库
                            should_insert = three_months_ago <= datetime.strptime(publish_time,"%Y-%m-%d")
                        elif date_mode in ["specific", "yesterday", "today"]:
                            # 新逻辑：只爬取指定日期的公告
                            publish_date = datetime.strptime(publish_time,"%Y-%m-%d")
                            should_insert = publish_date.date() == target_date.date()
                    
                    print(f"🔍 日期过滤结果: {should_insert}")
                    if should_insert:
                        print(f"✅ 准备写入数据库")
                        db_manager.insert_announcement(site_code, name, title, official_website, href, publish_time, matched_keyword, prefix_number, suffix)
                        print(
                            f"网站：{name}, 标题: {title}, 详情链接: {href}, 发布时间：{publish_time}, 匹配关键字：{matched_keyword}"
                        )
                    else:
                        print(f"❌ 数据被日期过滤掉")
                else:
                    print(f"❌ 关键词不匹配")
        
        # 如果所有数据都太旧，返回False表示应该停止爬取
        if all_too_old and not has_valid_data:
            print("⚠️  本页所有数据日期都超出范围，停止爬取")
            return False
        
        # 返回True表示应该继续爬取
        return True
    else:
        # 状态码不是200，返回False表示应该停止爬取
        print(f"⚠️  响应状态码不是200: {response.status_code}，停止爬取")
        return False


def get_token(site_code,url,headers):
    resp = requests.get(url,headers=headers,verify=True)
    htmlCont = BeautifulSoup(resp.text, "html.parser")
    if site_code == 'nbcb':
        return htmlCont.find('meta',{'name':'_csrf'}).get('content')

# 获取并存储新闻的方法
def fetch_and_store_announcements(
    db_manager,
    site_code,
    name,
    base_url,
    prefix_number,
    middle_part,
    suffix,
    headers,
    params,
    method,
    respones_data,
    respones_title,
    respones_url,
    date_class,
    date_class_parent,
    date_key,
    first_page,
    target_date=None,
    date_mode="three_months"
):

    official_website = get_official_website(base_url)
    publish_time = ""
    
    # 发送HTTP GET请求
    if method == "GET":
        logger.info(f"开始处理网站 {name} ({site_code}) 的GET请求")
        # 遍历前10页公告
        for i in range(0, 10):
            # 处理url
            if i == 0:
                # baseUrl = base_url + prefix_number +'zone'+ suffix
                if first_page is None:
                    baseUrl = base_url + prefix_number + suffix
                else:
                    # 对于stats_gov，first_page已经是完整的文件名（index.html），不需要再加suffix
                    if site_code == 'stats_gov' and first_page.endswith('.html'):
                        baseUrl = base_url + prefix_number + first_page
                    elif site_code.startswith('chinadaily'):
                        # 中国日报（所有版块）：第一页是page_1.html
                        baseUrl = base_url + prefix_number + middle_part + first_page + suffix
                    else:
                        baseUrl = base_url + prefix_number + first_page +suffix

            elif i == 1:
                # 对于rand_org，分页是递增12的（12, 24, 36...）
                if site_code == 'rand_org' and first_page:
                    try:
                        start_value = int(first_page) * (i + 1)  # 第二页是 12*2=24
                        baseUrl = base_url + prefix_number + middle_part + str(start_value) + suffix
                    except:
                        baseUrl = base_url + prefix_number + middle_part + "1" + suffix
                elif site_code == 'pbc_gov':
                    # 中国人民银行：第一页是index1.html，第二页是index2.html
                    baseUrl = base_url + prefix_number + middle_part + "2" + suffix
                elif site_code.startswith('chinadaily'):
                    # 中国日报（所有版块）：第一页是page_1.html，第二页是page_2.html
                    baseUrl = base_url + prefix_number + middle_part + "2" + suffix
                else:
                    baseUrl = base_url + prefix_number + middle_part + "1" + suffix
            else:
                # 对于rand_org，分页是递增12的
                if site_code == 'rand_org' and first_page:
                    try:
                        start_value = int(first_page) * (i + 1)  # 第三页是 12*3=36, 第四页是 12*4=48
                        baseUrl = base_url + prefix_number + middle_part + str(start_value) + suffix
                    except:
                        baseUrl = base_url + prefix_number + middle_part + str(i) + suffix
                elif site_code == 'pbc_gov':
                    # 中国人民银行：第一页是index1.html，第二页是index2.html，第三页是index3.html
                    baseUrl = base_url + prefix_number + middle_part + str(i + 1) + suffix
                elif site_code.startswith('chinadaily'):
                    # 中国日报（所有版块）：第一页是page_1.html，第二页是page_2.html，第三页是page_3.html
                    baseUrl = base_url + prefix_number + middle_part + str(i + 1) + suffix
                else:
                    baseUrl = base_url + prefix_number + middle_part + str(i) + suffix


            try:#因为很多网站的ssl证书有问题，所以需要尝试多种ssl配置
                # 打印URL用于调试（特别是chinadaily）
                if site_code.startswith('chinadaily'):
                    print(f"🔍 构建的URL: {baseUrl}")
                # 增强headers以处理403错误（特别是war_gov和rand_org）
                enhanced_headers = headers.copy() if headers else {}
                if site_code in ['war_gov', 'rand_org']:
                    # 为war_gov和rand_org添加更完整的headers
                    enhanced_headers.update({
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                        "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
                        "Accept-Encoding": "gzip, deflate, br",
                        "Connection": "keep-alive",
                        "Upgrade-Insecure-Requests": "1",
                        "Sec-Fetch-Dest": "document",
                        "Sec-Fetch-Mode": "navigate",
                        "Sec-Fetch-Site": "none",
                        "Cache-Control": "max-age=0"
                    })
                    # 更新User-Agent为最新版本
                    if "User-Agent" in enhanced_headers:
                        enhanced_headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                    # 为war_gov添加Referer（可能有助于绕过403）
                    if site_code == 'war_gov':
                        enhanced_headers["Referer"] = "https://www.war.gov/"
                
                if site_code == 'sxccb':
                    response = requests.get(baseUrl, headers=enhanced_headers, verify=False)
                else:
                    # 尝试多种SSL配置
                    try:
                        response = requests.get(baseUrl, headers=enhanced_headers, params=params, verify=True, timeout=30)
                    except requests.exceptions.SSLError:
                        # SSL错误时尝试不验证证书
                        logger.warning(f"网站 {name} SSL验证失败，尝试不验证证书")
                        response = requests.get(baseUrl, headers=enhanced_headers, params=params, verify=False, timeout=30)
                    except requests.exceptions.ConnectionError:
                        # 连接错误时重试
                        logger.warning(f"网站 {name} 连接失败，尝试重试")
                        response = requests.get(baseUrl, headers=enhanced_headers, params=params, verify=False, timeout=30)
                # print(response.text)
            
                if any(keyword in site_code for keyword in special_sites):
                    handle_post(response,respones_data,site_code,respones_url,respones_title,date_key,name,official_website,db_manager,target_date,date_mode, prefix_number, suffix)
                else:
                    should_continue = handle_get(response,site_code,date_key,date_class,date_class_parent,name,official_website,headers,db_manager,target_date,date_mode, prefix_number, suffix)
                    # 如果返回False，表示应该停止爬取
                    if not should_continue:
                        print(f"⚠️  网站 {name} 停止爬取（无数据或日期超出范围）")
                        break
            except requests.exceptions.SSLError as e:
                logger.error(f"网站 {name} SSL连接错误: {str(e)}")
                print(f"SSL连接错误: {str(e)}")
            except requests.exceptions.ConnectionError as e:
                logger.error(f"网站 {name} 连接错误: {str(e)}")
                print(f"连接错误: {str(e)}")
            except requests.exceptions.Timeout as e:
                logger.error(f"网站 {name} 请求超时: {str(e)}")
                print(f"请求超时: {str(e)}")
            except Exception as e:
                logger.error(f"处理网站 {name} 第 {i+1} 页时发生错误: {str(e)}")
                print("程序运行时发生错误:", str(e))
                print("行数：",e.__traceback__.tb_lineno)
            finally:
                print("-" * 80)
                

    # 发送HTTP POST请求
    elif method == "POST":
        logger.info(f"开始处理网站 {name} ({site_code}) 的POST请求")
        baseUrl = base_url + prefix_number
        print(baseUrl)
        token=""
        if site_code == 'nbcb':
            token = get_token(site_code=site_code,url=base_url,headers=headers)
            print(token)

        if token is not None:
            headers = {
                'X-Csrf-Token':token,
                'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)'
            }

        try:
            # 尝试多种SSL配置
            try:
                response = requests.post(baseUrl, headers=headers, json=params, verify=True, timeout=30)
            except requests.exceptions.SSLError:
                # SSL错误时尝试不验证证书
                logger.warning(f"网站 {name} POST请求SSL验证失败，尝试不验证证书")
                response = requests.post(baseUrl, headers=headers, json=params, verify=False, timeout=30)
            except requests.exceptions.ConnectionError:
                # 连接错误时重试
                logger.warning(f"网站 {name} POST请求连接失败，尝试重试")
                response = requests.post(baseUrl, headers=headers, json=params, verify=False, timeout=30)
            # print(response.text)
            
            handle_post(response,respones_data,site_code,respones_url,respones_title,date_key,name,official_website,db_manager,target_date,date_mode, prefix_number, suffix)
        except requests.exceptions.SSLError as e:
            logger.error(f"网站 {name} POST请求SSL连接错误: {str(e)}")
            print(f"POST请求SSL连接错误: {str(e)}")
        except requests.exceptions.ConnectionError as e:
            logger.error(f"网站 {name} POST请求连接错误: {str(e)}")
            print(f"POST请求连接错误: {str(e)}")
        except requests.exceptions.Timeout as e:
            logger.error(f"网站 {name} POST请求超时: {str(e)}")
            print(f"POST请求超时: {str(e)}")
        except Exception as e:
            logger.error(f"处理网站 {name} POST请求时发生错误: {str(e)}")
            print("程序运行时发生错误:", str(e))
            print("行数：",e.__traceback__.tb_lineno)
        finally:
            print("-" * 80)
            


def print_usage():
    """打印使用说明"""
    print("舆论网站爬虫系统 - 使用说明：")
    print("=" * 60)
    print("  python news_spider.py                    # 爬取昨天的新闻（默认）")
    print("  python news_spider.py YYYYMMDD           # 爬取指定日期的新闻（如：20240115）")
    print("  python news_spider.py one_week            # 爬取近一周的新闻")
    print("  python news_spider.py 1week              # 爬取近一周的新闻（简写）")
    print("  python news_spider.py three_months        # 爬取近三个月的新闻")
    print("  python news_spider.py 3months             # 爬取近三个月的新闻（简写）")
    print("  python news_spider.py --help             # 显示此帮助信息")
    print("=" * 60)

def main():
    try:
        # 解析命令行参数
        if len(sys.argv) == 1:
            # 默认情况：爬取昨天的数据
            target_date = (datetime.now() - timedelta(days=1)).strftime('%Y%m%d')
            date_mode = "yesterday"
            print(f"\n默认模式：将爬取昨天 ({target_date}) 的新闻")
        elif len(sys.argv) == 2:
            # 只有一个参数：检查是否为日期格式或特殊命令
            arg = sys.argv[1]
            if arg in ["--help", "-h", "help"]:
                # 显示帮助信息
                print_usage()
                return
            elif arg == "one_week" or arg == "1week":
                # 爬取近一周的数据
                target_date = None
                date_mode = "one_week"
                print(f"\n近一周模式：将爬取近一周的新闻")
            elif arg == "three_months" or arg == "3months":
                # 爬取近三个月的数据
                target_date = None
                date_mode = "three_months"
                print(f"\n近三个月模式：将爬取近三个月的新闻")
            elif len(arg) == 8 and arg.isdigit():
                # 格式为YYYYMMDD的日期参数
                try:
                    # 验证日期格式
                    datetime.strptime(arg, '%Y%m%d')
                    target_date = arg
                    date_mode = "specific"
                    print(f"\n指定日期模式：将爬取 {target_date} 的新闻")
                except ValueError:
                    print("错误：日期格式不正确，请使用YYYYMMDD格式（如：20240115）")
                    return
            else:
                print("错误：参数格式不正确")
                print_usage()
                return
            
        
        db_manager = DatabaseManager()
        db_manager.connect()

        # 从数据库加载关键词列表
        global keywords
        try:
            keywords = db_manager.get_keywords()
        except Exception as e:
            logger.warning(f"从数据库加载关键词失败，尝试从文件加载: {e}")
            try:
                keywords = load_keywords_from_file()
            except Exception as e2:
                logger.error(f"从文件加载关键词也失败: {e2}")
                print("错误：无法加载关键词列表，程序退出")
                return

        # 从数据库读取网站配置信息
        site_data_loaded = db_manager.get_sites_info()
        # 创建 Site 对象列表
        site_objects = create_site_objects_from_db(site_data_loaded)

        # 将target_date转换为datetime对象（如果是字符串格式）
        if date_mode in ["one_week", "three_months"]:
            # 近一周和近三个月模式不需要特定的target_date
            target_date_obj = None
        elif isinstance(target_date, str):
            if date_mode == "specific":
                # 将YYYYMMDD格式转换为datetime对象
                target_date_obj = datetime.strptime(target_date, '%Y%m%d')
            else:
                # 其他模式已经是YYYYMMDD格式的字符串，转换为datetime对象
                target_date_obj = datetime.strptime(target_date, '%Y%m%d')
        else:
            target_date_obj = target_date

        # 遍历所有网站对象，获取并存储新闻
        for site in site_objects:
            print_site_info(site)
            fetch_and_store_announcements(
                db_manager,
                site.site_code,
                site.name,
                site.base_url,
                site.prefix_number,
                site.middle_part,
                site.suffix,
                site.headers,
                site.params,
                site.method,
                site.respones_data,
                site.respones_title,
                site.respones_url,
                site.date_class,
                site.date_class_parent,
                site.date_key,
                site.first_page,
                target_date_obj,
                date_mode
            )
        db_manager.disconnect()
        if date_mode == "one_week":
            print("\n爬取完成！近一周的新闻数据已写入数据库")
        elif date_mode == "three_months":
            print("\n爬取完成！近三个月的新闻数据已写入数据库")
        else:
            print("\n爬取完成！数据已写入数据库")
        
    except Exception as e:
        logger.error(f"程序执行过程中发生错误: {e}")
        print(f"程序执行失败: {e}")
        if 'db_manager' in locals():
            db_manager.disconnect()

if __name__ == "__main__":
    main()
