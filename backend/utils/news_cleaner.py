#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import trafilatura
import requests
import re
import logging
import json
from urllib.parse import urljoin, urlparse
from typing import Optional, Dict, Any, List, Tuple
from bs4 import BeautifulSoup
import pymysql
from io import BytesIO
try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    # 注意：这里logger可能还没初始化，使用print
    import sys
    if sys.stderr:
        print("警告: PIL/Pillow未安装，无法通过下载获取图片实际尺寸。安装命令: pip install Pillow", file=sys.stderr)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DatabaseManager:
    """数据库管理类"""
    
    def __init__(self, config_path: Optional[str] = None):
        """
        初始化数据库连接
        
        Args:
            config_path: 数据库配置文件路径；默认使用与本模块同目录下的 db_config.json
                         （避免 cron 等工作目录非项目目录时找不到配置）
        """
        if config_path is None:
            config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'db_config.json')
        self.config = self._load_config(config_path)
        self.connection = None
    
    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """加载数据库配置"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            logger.error(f"配置文件不存在: {config_path}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"配置文件格式错误: {e}")
            raise
    
    def connect(self):
        """建立数据库连接"""
        try:
            self.connection = pymysql.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['passwd'],
                database=self.config['db'],
                charset=self.config.get('charset', 'utf8mb4'),
                cursorclass=pymysql.cursors.DictCursor
            )
            logger.info("数据库连接成功")
            return True
        except Exception as e:
            logger.error(f"数据库连接失败: {e}")
            return False
    
    def close(self):
        """关闭数据库连接"""
        if self.connection:
            self.connection.close()
            logger.info("数据库连接已关闭")
    
    def get_news_list(self, limit: Optional[int] = None, offset: int = 0, 
                      where_clause: str = None) -> List[Dict[str, Any]]:
        """
        获取新闻列表
        
        Args:
            limit: 限制数量，None表示获取所有记录
            offset: 偏移量
            where_clause: 额外的WHERE条件（不包含WHERE关键字）
        
        Returns:
            List[Dict]: 新闻列表
        """
        if not self.connection:
            if not self.connect():
                return []
        
        try:
            with self.connection.cursor() as cursor:
                sql = "SELECT id, site_code, name, title, detail_url, publish_time, "
                sql += "content_text, content_html, content_text_clean, image_url, image_data "
                sql += "FROM news"
                
                if where_clause:
                    sql += f" WHERE {where_clause}"
                
                if limit is not None:
                    sql += f" LIMIT {limit} OFFSET {offset}"
                elif offset > 0:
                    sql += f" LIMIT 18446744073709551615 OFFSET {offset}"  # MySQL获取所有记录但跳过offset
                
                cursor.execute(sql)
                results = cursor.fetchall()
                logger.info(f"获取到 {len(results)} 条新闻记录")
                return results
        except Exception as e:
            logger.error(f"查询新闻列表失败: {e}")
            return []
    
    def get_news_by_id(self, news_id: int) -> Optional[Dict[str, Any]]:
        """
        根据ID获取单条新闻
        
        Args:
            news_id: 新闻ID
        
        Returns:
            Dict: 新闻信息，如果不存在返回None
        """
        if not self.connection:
            if not self.connect():
                return None
        
        try:
            with self.connection.cursor() as cursor:
                sql = "SELECT id, site_code, name, title, detail_url, publish_time, "
                sql += "content_text, content_html, content_text_clean, image_url "
                sql += "FROM news WHERE id = %s"
                cursor.execute(sql, (news_id,))
                result = cursor.fetchone()
                return result
        except Exception as e:
            logger.error(f"查询新闻失败: {e}")
            return None
    
    def update_news_cleaned_content(self, news_id: int, 
                                    content_text_clean: str,
                                    image_url: str = None,
                                    image_data: str = None) -> bool:
        """
        更新新闻的清洗后内容和图片信息
        
        Args:
            news_id: 新闻ID
            content_text_clean: 清洗后的文本内容
            image_url: 第一张图片URL（可选）
            image_data: 图片数据JSON字符串（可选）
        
        Returns:
            bool: 是否更新成功
        """
        if not self.connection:
            if not self.connect():
                return False
        
        try:
            with self.connection.cursor() as cursor:
                # 检查是否有image_data字段，如果没有则只更新现有字段
                sql = "UPDATE news SET content_text_clean = %s"
                params = [content_text_clean]
                
                if image_url is not None:
                    sql += ", image_url = %s"
                    params.append(image_url)
                
                # 尝试更新image_data字段（如果表中有这个字段）
                if image_data is not None:
                    try:
                        sql += ", image_data = %s"
                        params.append(image_data)
                    except:
                        pass  # 如果字段不存在，忽略
                
                sql += " WHERE id = %s"
                params.append(news_id)
                
                cursor.execute(sql, params)
                self.connection.commit()
                logger.info(f"成功更新新闻ID {news_id} 的清洗内容")
                return True
        except Exception as e:
            logger.error(f"更新新闻失败: {e}")
            self.connection.rollback()
            return False
    
    def batch_update_news(self, updates: List[Dict[str, Any]]) -> int:
        """
        批量更新新闻
        
        Args:
            updates: 更新列表，每个元素包含 {'id': int, 'content_text_clean': str, 'image_url': str, 'image_data': str}
        
        Returns:
            int: 成功更新的数量
        """
        if not self.connection:
            if not self.connect():
                return 0
        
        success_count = 0
        try:
            with self.connection.cursor() as cursor:
                for update in updates:
                    sql = "UPDATE news SET content_text_clean = %s"
                    params = [update.get('content_text_clean', '')]
                    
                    if 'image_url' in update:
                        sql += ", image_url = %s"
                        params.append(update['image_url'])
                    
                    if 'image_data' in update:
                        try:
                            sql += ", image_data = %s"
                            params.append(update['image_data'])
                        except:
                            pass
                    
                    sql += " WHERE id = %s"
                    params.append(update['id'])
                    
                    cursor.execute(sql, params)
                    success_count += 1
                
                self.connection.commit()
                logger.info(f"批量更新成功: {success_count}/{len(updates)} 条")
                return success_count
        except Exception as e:
            logger.error(f"批量更新失败: {e}")
            self.connection.rollback()
            return success_count


class NewsCleaner:
    """新闻内容清洗器"""

    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.8,en-US;q=0.5,en;q=0.3',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        }
        # 常见的导航/尾部关键词，清洗时需要剔除
        self.navigation_keywords = [
            "网站地图", "无障碍浏览", "English Version", "信息公开", "新闻发布", "法律法规", "货币政策", "宏观审慎",
            "信贷政策", "金融市场", "金融稳定", "调查统计", "支付体系", "金融科技", "人民币", "国际交往",
            "人员招录", "学术交流", "征信管理", "反洗钱", "党建工作", "政务公开", "政策解读", "公告信息",
            "图文直播", "央行研究", "音频视频", "市场动态", "网上展厅", "报告下载", "报刊年鉴", "网送文告",
            "办事大厅", "在线申报", "下载中心", "网上调查", "意见征集", "金融知识", "关于我们", "术语表",
            "字号", "打印本页", "关闭窗口", "法律声明", "联系我们", "设为首页", "加入收藏", "最佳分辨率",
            "网站标识码", "京ICP备", "京公网安备", "网站主办单位", "常见问题", "更新日志", "我的位置", "沟通交流",
            # 门户/分享/侧栏常见噪声（光明网等）
            "点击右上角", "点击浏览器下方", "分享微信", "微信好友", "朋友圈", "Safari浏览器", "全部导航",
            "正在阅读", "调查问题加载中", "若长时间无响应", "阅读剩余全文", "值班总编推荐", "文化人 天下事",
        ]
        self.navigation_keywords_lower = [kw.lower() for kw in self.navigation_keywords]

        # 整行仅为站点导航词时丢弃（避免误伤正文中的“文化”等词，仅匹配整行）
        self._nav_only_lines = frozenset({
            "时政", "国际", "时评", "理论", "文化", "科技", "教育", "经济", "生活", "法治", "专题",
            "ENGLISH", "English", "english", "首页", "更多", "关闭", "分享", "翻译",
        })
        
        # 图片排除关键词（用于过滤导航栏、logo等非正文图片）
        self.image_exclude_keywords = [
            'header', 'logo', 'nav', 'footer', 'banner', 'icon', 
            'button', 'arrow', 'bg', 'background', 'advertisement', 'ad',
            'counter', 'count', 'stat', 'track', 'analytics',  # 统计/计数器
            'copy', 'copyright', 'py2',  # 版权图标
            'sound', 'audio', 'voice', 'play',  # 音频图标
            'share', 'sns', 'social',  # 分享图标
            'search', 'sousuo', 'find',  # 搜索图标
            'language', 'lang', 'translate',  # 语言图标
            'login', 'denglu', 'signin', 'user',  # 登录图标
            'look', 'view', 'eye',  # 查看图标
            'static', 'common', 'template',  # 静态资源
            'img/2016', 'img/2019', 'img/2020', 'img/2021',  # 旧版资源路径
            # 注意：不要整段排除 NMediaFile，人民网等正文图也在该路径下；见 _is_decorative_or_stock_image
        ]

    def _preprocess_html_for_extraction(self, html_content: str) -> str:
        """
        在交给 trafilatura 之前去掉明显非正文结构，减少导航/分享/页脚进入正文。
        """
        if not html_content:
            return html_content
        try:
            soup = BeautifulSoup(html_content, 'lxml')
            for tag in soup.find_all(['script', 'style', 'noscript', 'iframe', 'svg']):
                tag.decompose()
            for name in ('header', 'footer', 'nav'):
                for t in soup.find_all(name):
                    t.decompose()
            for t in soup.find_all(True, class_=re.compile(
                r'(navbar|nav-bar|nav_top|topnav|toolbar|tool-bar|breadcrumb|crumb|'
                r'share|sharebox|social|sidebar|side-bar|footer|header|fixed-nav)', re.I)):
                t.decompose()
            for t in soup.find_all(True, id=re.compile(
                r'(nav|navbar|toolbar|breadcrumb|share|footer|header|sidebar)', re.I)):
                t.decompose()
            return str(soup)
        except Exception as e:
            logger.debug(f"HTML 预处理跳过: {e}")
            return html_content

    def _resolve_media_url(self, src: str, base_url: Optional[str]) -> str:
        """将图片 src 转为绝对 URL（便于展示与下游使用）。"""
        if not src or not src.strip():
            return src
        s = src.strip()
        if s.startswith('//'):
            return 'https:' + s
        if s.startswith('http://') or s.startswith('https://'):
            return s
        if s.startswith('/') and base_url:
            return urljoin(base_url, s)
        if base_url:
            return urljoin(base_url, s)
        return s

    def _is_decorative_or_stock_image(self, src: str) -> bool:
        """
        站点 UI 图、CMS 占位图（如 NMediaFile 下 MAIN 前缀长数字文件名）等与正文无关的图片。
        注意：不过滤所有 NMediaFile，避免误删人民网等站点正文配图。
        """
        low = src.lower()
        # 人民网等 CMS：MAIN + 长数字 多为版式/占位资源
        if re.search(r'/nmediafile/.+main\d{8,}\.(png|jpe?g|gif|webp)(\?|$)', low):
            return True
        if re.search(r'[/\\\\]main\d{10,}\.(png|jpe?g|gif|webp)(\?|$)', low):
            return True
        # 光明网 UI 资源
        if 'img.gmw.cn' in low:
            if any(k in low for k in (
                'contentlogo', 'm_pc_btn', 'mclose', 'conimages/m_pc', '/pic/mgmw/', 'gmw_ico',
            )):
                return True
        # 求是网等：URL 中含 zxcode（路径或查询参数）多为版式/占位，不写入 image_data
        if 'zxcode' in low:
            return True
        return False

    def clean_from_url(self, url: str, timeout: int = 30) -> Dict[str, Any]:
        """
        从URL清洗新闻内容

        Args:
            url: 新闻URL
            timeout: 请求超时时间

        Returns:
            dict: 清洗结果
        """
        try:
            logger.info(f"开始清洗URL: {url}")

            # 下载HTML内容
            response = requests.get(url, headers=self.headers, timeout=timeout)
            response.raise_for_status()

            # 处理编码问题
            response.encoding = 'utf-8'
            html_content = response.text

            # 如果检测到编码问题，尝试用GBK重新解码
            if self._has_encoding_issues(html_content):
                try:
                    html_content = response.content.decode('gbk', errors='ignore')
                    logger.info("使用GBK编码重新解码")
                except Exception as e:
                    logger.warning(f"GBK解码失败: {e}")

            # 复用 clean_from_html 逻辑
            return self.clean_from_html(html_content, url=url)

        except requests.RequestException as e:
            logger.error(f"网络请求失败: {e}")
            return {
                "success": False,
                "error": f"网络请求失败: {str(e)}",
                "url": url
            }
        except Exception as e:
            logger.error(f"清洗失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "url": url
            }

    def clean_content(self, text_content: str, is_english: bool = None) -> str:
        """
        清洗纯文本内容（非HTML）

        Args:
            text_content: 纯文本内容
            is_english: 是否为英文，可选（自动检测）

        Returns:
            str: 清洗后的文本内容
        """
        if not text_content or not text_content.strip():
            return ""

        try:
            logger.debug("开始清洗纯文本内容")

            # 自动检测语言
            if is_english is None:
                is_english = self._detect_is_english(text_content)

            # 后处理内容（这个方法会处理段落分割、去噪等）
            cleaned_content = self._post_process_content(text_content, is_english)

            if cleaned_content:
                logger.debug(f"文本清洗完成，原长度: {len(text_content)}, 清洗后: {len(cleaned_content)}")
                return cleaned_content
            else:
                logger.warning("清洗后内容为空")
                return ""

        except Exception as e:
            logger.error(f"清洗纯文本内容失败: {e}")
            return ""

    def clean_from_html(self, html_content: str, url: Optional[str] = None,
                       is_english: Optional[bool] = None,
                       fetch_image_size: bool = True) -> Dict[str, Any]:
        """
        从HTML字符串清洗新闻内容

        Args:
            html_content: HTML内容
            url: 可选的URL信息
            is_english: 是否英文正文；None 表示根据正文自动检测（默认）
            fetch_image_size: 是否下载图片获取实际尺寸（默认True）

        Returns:
            dict: 清洗结果，包含content、images、image_count等字段
        """
        try:
            logger.info("开始清洗HTML内容")

            html_content = self._preprocess_html_for_extraction(html_content)

            # 使用trafilatura提取内容
            # 根据是否为英文文章调整参数
            extract_params = {
                'include_comments': False,
                'include_tables': False,
                'include_images': False,
                'include_formatting': False,
                'include_links': False,
            }

            # 提取前根据 HTML 纯文本样本判断中英文，用于 trafilatura 参数（避免二次提取）
            sample_plain = re.sub(r'\s+', ' ', self._strip_html_tags(html_content) or '')[:8000]
            lang_for_extract = is_english if is_english is not None else self._detect_is_english(sample_plain)

            if lang_for_extract:
                # 英文文章参数优化
                extract_params.update({
                    'favor_recall': True,  # 英文文章优先召回率
                    'prune_xpath': ['//div[@class="advertisement"]', '//div[contains(@class, "ad-")]', '//script', '//style'],  # 移除广告和样式
                })
            else:
                # 中文文章参数优化
                extract_params['favor_precision'] = True  # 中文文章优先精确度

            cleaned_content = trafilatura.extract(html_content, **extract_params)
            text_for_processing = cleaned_content

            # fallback：如果 trafilatura 提取失败，则退化为简单去标签文本
            if not text_for_processing:
                text_for_processing = self._strip_html_tags(html_content)

            if not text_for_processing:
                return {
                    "success": False,
                    "error": "无法提取新闻内容",
                    "url": url,
                    "html_length": len(html_content)
                }

            # 以实际提取的正文为准再次判定（调用方未指定时）
            if is_english is None:
                is_english = self._detect_is_english(text_for_processing)

            # 后处理内容
            processed_content = self._post_process_content(text_for_processing, is_english)

            # 如果后处理结果为空，尝试更宽松的处理：只做基本清理，不进行噪声过滤
            if not processed_content and text_for_processing:
                logger.warning("标准后处理结果为空，尝试宽松处理...")
                # 基本清理：只移除多余空白，不进行段落过滤
                basic_cleaned = re.sub(r'\n\s*\n\s*\n+', '\n', text_for_processing)
                basic_cleaned = re.sub(r'[ \t]+', ' ', basic_cleaned)
                basic_cleaned = basic_cleaned.strip()

                if basic_cleaned:
                    processed_content = basic_cleaned
                    logger.info(f"宽松处理获得 {len(processed_content)} 字符内容")

            if not processed_content:
                return {
                    "success": False,
                    "error": "清洗后的正文为空",
                    "url": url,
                    "html_length": len(html_content)
                }

            # ========== 方案B：图片提取和位置定位 ==========
            # 1. 提取图片信息
            images = self._extract_images_from_html(html_content, url=url, fetch_image_size=fetch_image_size)
            logger.info(f"提取到 {len(images)} 张图片")
            
            # 2. 定位图片在文本中的位置
            images_with_positions = self._locate_images_in_text(
                html_content, processed_content, images, base_url=url
            )
            
            # 3. 在文本中插入图片URL
            text_with_images, image_data = self._insert_image_urls_to_text(
                processed_content, images_with_positions, base_url=url
            )

            result = {
                "success": True,
                "url": url,
                "content": text_with_images,  # 包含图片标记的文本
                "content_length": len(text_with_images),
                "html_length": len(html_content),
                "compression_ratio": round(len(html_content) / len(text_with_images), 1) if text_with_images else 0,
                "retention_rate": round((len(text_with_images) / len(html_content)) * 100, 2) if html_content else 0,
                # 新增图片相关字段
                "images": image_data,
                "image_count": len(image_data),
                "first_image_url": image_data[0]['url'] if image_data else None
            }

            logger.info(f"清洗完成，压缩比例: {result['compression_ratio']}:1，保留率: {result['retention_rate']}%，图片数量: {result['image_count']}")
            return result

        except Exception as e:
            logger.error(f"清洗失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "url": url
            }

    def _has_encoding_issues(self, text: str) -> bool:
        """检测是否有编码问题"""
        # 检查是否有典型的UTF-8编码错误字符
        return 'Ã' in text or 'å' in text or 'æ' in text

    def _post_process_content(self, content: str, is_english: bool = False) -> str:
        """后处理清洗后的内容"""
        if not content:
            return ""

        # 清理多余的空白字符（合并多重空行为单一换行，与段间单换行策略一致）
        content = re.sub(r'\n\s*\n\s*\n+', '\n', content)
        content = re.sub(r'[ \t]+', ' ', content)  # 多个空格合并为一个

        # 清理首尾空白
        content = content.strip()

        # 对于英文文章，移除标题
        if is_english:
            lines = content.split('\n')
            if len(lines) >= 2:
                first_line = lines[0].strip()
                second_line = lines[1].strip() if len(lines) > 1 else ""

                # 检查是否是标题的条件：
                # 1. 第一行长度适中（20-100字符）
                # 2. 第一行以大写字母开头
                # 3. 第二行存在且以大写字母开头（表示正文开始）
                # 4. 第一行不包含句号，或者即使包含句号也很可能是标题
                is_title = (20 <= len(first_line) <= 100 and
                           first_line[0].isupper() and
                           second_line and second_line[0].isupper())

                if is_title:
                    # 移除标题行和空行
                    content_lines = lines[1:]  # 移除第一行
                    # 移除开头的空行
                    while content_lines and content_lines[0].strip() == "":
                        content_lines = content_lines[1:]
                    content = '\n'.join(content_lines)

        # 移除网站添加的元信息（时间、来源等）
        # 匹配类似 "2025年11月25日08:22 来源：人民网－人民日报222" 的模式
        content = re.sub(r'^\d{4}年\d{1,2}月\d{1,2}日\d{1,2}:\d{1,2}\s*来源：.*?$\n?', '', content, flags=re.MULTILINE)

        # 移除网站交互元素
        # 匹配类似 "点击播报本文，约" 的模式
        content = re.sub(r'^点击播报本文，约$\n?', '', content, flags=re.MULTILINE)

        # 移除多余的数字和特殊字符（比如末尾的222）
        content = re.sub(r'(\w+)(\d{3,})$', r'\1', content, flags=re.MULTILINE)

        # 再次清理首尾空白
        content = content.strip()

        # 确保段落格式正确
        # 按换行符分割段落（保留原始段落结构）
        paragraphs = content.split('\n')
        processed_paragraphs = []

        body_started = False

        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if paragraph:
                if self._is_noise_line(paragraph, is_english):
                    continue
                if not body_started:
                    if self._is_body_start(paragraph, is_english):
                        body_started = True
                    else:
                        continue
                if is_english:
                    # 英文：去掉段首尾各类空白与误加的全角空格，不缩进
                    p = paragraph.strip(' \t\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u200b\u202f\u205f\u3000\ufeff')
                    if p:
                        processed_paragraphs.append(p)
                else:
                    # 中文：先去掉段首已有全角空格再判断/拼接，避免原文已有「　　」时再补「　　」变成四字宽
                    normalized = re.sub(r'^[　\s]+', '', paragraph)
                    if not normalized:
                        continue
                    if self._should_indent_paragraph(normalized):
                        # 首行缩进两个汉字宽（两个 U+3000）
                        processed_paragraphs.append('　　' + normalized)
                    else:
                        processed_paragraphs.append(normalized)

        # 去掉连续重复段落（标题在 HTML 中多次出现时常导致重复）
        processed_paragraphs = self._collapse_consecutive_duplicates(processed_paragraphs)

        # 单换行分段，段间不插入空行（避免「一段与一段之间多出一行空白」）
        return '\n'.join(processed_paragraphs)

    def _collapse_consecutive_duplicates(self, paragraphs: List[str]) -> List[str]:
        if not paragraphs:
            return paragraphs
        out = [paragraphs[0]]
        for p in paragraphs[1:]:
            if p == out[-1]:
                continue
            out.append(p)
        return out

    def _paragraph_looks_english(self, paragraph: str) -> bool:
        """
        段落是否主要为英文书写。用于在「中文模式」下避免对英文段做首行缩进
        （例如 is_english 误判，或以弯引号 / 专名开头的英文段）。
        """
        if not paragraph or len(paragraph.strip()) < 10:
            return False
        cjk = sum(1 for c in paragraph if '\u4e00' <= c <= '\u9fff')
        latin = sum(1 for c in paragraph if 'a' <= c <= 'z' or 'A' <= c <= 'Z')
        if cjk >= 14:
            return False
        if latin >= 20 and latin >= max(1, cjk) * 3:
            return True
        return False

    def _is_noise_line(self, paragraph: str, is_english: bool) -> bool:
        """判断段落是否为导航/尾部等无关内容"""
        if not paragraph:
            return True

        stripped = paragraph.strip()
        lower = stripped.lower()

        # 纯数字或单字符的行（常见于脚注标号）
        if stripped.isdigit() and len(stripped) <= 2:
            return True

        # 只有符号或非常短的提示语
        if len(stripped) <= 4 and stripped in {"大", "中", "小", "|", ">", "→"}:
            return True

        if stripped.startswith('|') or '-->' in stripped:
            return True

        # 整行仅为 URL（分享图、logo 等被当成文本抽出时）
        if re.fullmatch(r'https?://\S+', stripped):
            return True

        # 面包屑碎片：单独一行的「首页」「>」「翻译」等（「翻译」不作子串匹配，避免误删正文）
        if stripped in self._nav_only_lines:
            return True
        if stripped in {'>', '>>', '|'}:
            return True

        # 报纸版次尾注、责编行
        if re.match(r'^[《]?光明日报[》]?[（(].*版[）)]', stripped):
            return True
        if re.match(r'^《\s*人民日报\s*》', stripped):
            return True
        if re.match(r'^[\[【]?\s*责编[：:]', stripped):
            return True

        # 导航关键词匹配
        for kw, kw_lower in zip(self.navigation_keywords, self.navigation_keywords_lower):
            if kw in stripped or kw_lower in lower:
                return True

        # 以“文章来源”、“打印”、“关闭”等开头的行
        if stripped.startswith(("文章来源", "打印本页", "关闭窗口", "来源：", "作者：", "责任编辑")):
            return True

        # 包含网站版权/备案信息
        if "版权所有" in stripped or "ICP备" in stripped or "公网安备" in stripped:
            return True

        # 英文文章的导航词
        if is_english:
            english_noise = [
                "site map", "accessibility", "english version", "legal statement",
                "contact us", "print this page", "close window"
            ]
            for kw in english_noise:
                if kw in lower:
                    return True
            # 文末记者邮箱一行
            if re.match(r'^[^\s@]+@[^\s@]+\.[^\s@]+$', stripped):
                return True

        return False

    def _is_chinese_heading_no_indent(self, s: str) -> bool:
        """
        中文排版中通常不做段首缩进的一行：职务报道小标题（以——结尾）、
        「关键词」、短而无句读的栏目标题等。
        """
        t = s.strip()
        if not t:
            return True
        if re.search(r'——\s*$', t):
            return True
        if t in ('关键词', '关键字', '编者按', '短评', '相关链接'):
            return True
        if re.match(r'^《\s*人民日报\s*》', t):
            return True
        # 较短且整行无常见句读，多为「科技赋能」「做强做优做大…」类标题
        if len(t) <= 26:
            if not any(x in t for x in ('，', '。', '；', '？', '！', '、')):
                if '：' not in t and '"' not in t and '\u201c' not in t and '「' not in t:
                    cjk = sum(1 for c in t if '\u4e00' <= c <= '\u9fff')
                    if cjk >= 4 and cjk >= len(t.replace(' ', '')) - 1:
                        return True
        return False

    def _should_indent_paragraph(self, paragraph: str) -> bool:
        """
        判断中文段落是否需要首行缩进（两个全角空格）。
        支持：汉字开头、日期数字开头（如 3月5日）、直接引语（以引号/书名号开头）。
        """
        if not paragraph or len(paragraph.strip()) == 0:
            return False

        if self._paragraph_looks_english(paragraph):
            return False

        # 去掉段首已有全角空格，避免重复叠加；再统一决定是否加「　　」
        cleaned = paragraph.strip()
        cleaned = re.sub(r'^[　\s]+', '', cleaned)
        if not cleaned:
            return False

        cjk = sum(1 for c in cleaned if '\u4e00' <= c <= '\u9fff')
        if cjk < 6:
            return False
        if len(cleaned) < 10:
            return False

        if self._is_chinese_heading_no_indent(cleaned):
            return False

        fc = cleaned[0]

        # 汉字开头：沿用原有「非正文」排除
        # 注意：不要用「前 2～4 字+逗号」一类过宽规则，会误伤「在雄安时，习近平…」「过去一周，…」等正文段。
        if '\u4e00' <= fc <= '\u9fff':
            if re.match(r'^[一二三四五六七八九十]+[、，,]?\s*', cleaned):
                return False
            if re.match(r'^[(（]\s*[一二三四五六七八九十\d]+\s*[）)]\s*', cleaned):
                return False
            if re.match(r'^[\u4e00-\u9fa5\s]{1,30}[：:]$', cleaned):
                return False
            return True

        # 日期/数字开头：如「3月5日上午」「2025年，我国」
        if fc.isdigit() or fc in '０１２３４５６７８９':
            norm = cleaned.replace('０', '0').replace('１', '1').replace('２', '2').replace('３', '3').replace('４', '4').replace('５', '5').replace('６', '6').replace('７', '7').replace('８', '8').replace('９', '9')
            if re.match(r'^(\d{1,4}\s*月|\d{4}\s*年|\d{1,2}\s*月\s*\d)', norm):
                return len(cleaned) >= 18
            if re.match(r'^20\d{2}', norm):
                return len(cleaned) >= 18
            return False

        # 引号、书名号、括号开头的直接引语或引文
        if fc in ('"', '\u201c', '\u2018', '「', '『', '《', '（', '('):
            return len(cleaned) >= 16

        return False

    def _is_body_start(self, paragraph: str, is_english: bool) -> bool:
        """判断该段落是否可视为正文开头"""
        if not paragraph:
            return False

        if is_english:
            # 英文：包含句号且长度足够
            if len(paragraph) >= 40 and '.' in paragraph:
                return True
            return False

        # 中文：包含常见标点或章节编号
        if any(punct in paragraph for punct in ['。', '，', '；', '：', '？', '！']):
            return True
        if re.match(r'^[一二三四五六七八九十]+[、.．]', paragraph):
            return True
        if re.match(r'^（[一二三四五六七八九十]+）', paragraph):
            return True
        # 导语/电头：无句号但已是正文
        if len(paragraph) >= 12 and ('记者' in paragraph or '本报讯' in paragraph):
            return True
        if len(paragraph) >= 12 and ('新华社发' in paragraph or '光明图片' in paragraph):
            return True
        # 较长中文段落（避免把导语卡在 body_started 外）
        if len(paragraph) >= 36:
            chinese_chars = sum(1 for c in paragraph if '\u4e00' <= c <= '\u9fff')
            if chinese_chars >= 22:
                return True
        # 常见标题型图片说明（含破折号）
        if len(paragraph) >= 12 and '——' in paragraph:
            cc = sum(1 for c in paragraph if '\u4e00' <= c <= '\u9fff')
            if cc >= 8:
                return True
        return False

    def _strip_html_tags(self, html: str) -> str:
        """移除HTML标签，保留纯文本"""
        if not html:
            return ""
        # 移除脚本和样式
        html = re.sub(r'<script.*?</script>', ' ', html, flags=re.S | re.I)
        html = re.sub(r'<style.*?</style>', ' ', html, flags=re.S | re.I)
        # 移除所有标签
        text = re.sub(r'<[^>]+>', ' ', html)
        # 替换HTML实体
        text = text.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>')
        return text

    def _sample_for_language_detection(self, text: str) -> str:
        """
        去掉开头若干行典型「时间/来源」元数据，再用于中英文判断。
        避免正文前只有一行「2025-11-25」等纯数字日期时，短窗口内没有汉字而误判。
        """
        if not text:
            return text
        lines = text.split('\n')
        out: List[str] = []
        skip_budget = 14
        skipped = 0
        for line in lines:
            if skipped >= skip_budget:
                out.append(line)
                continue
            s = line.strip()
            if not s:
                out.append(line)
                continue
            meta = (
                re.match(r'^20\d{2}\s*年', s)
                or re.match(r'^20\d{2}[-/.年]\d{1,2}', s)
                or re.match(r'^\d{1,2}\s*月\s*\d{1,2}', s)
                or re.match(r'^来源[：:]', s)
                or re.match(r'^(发布时间|刊登时间|本报讯|新华网|人民网|央视网|光明网|中新社|新华社)[：:]?', s)
            )
            if meta and len(s) < 120:
                skipped += 1
                continue
            out.append(line)
        core = '\n'.join(out).strip()
        return core if core else text

    def _detect_is_english(self, text: str) -> bool:
        """
        是否为英文正文为主。会多读一段字符（约 1.2 万）并统计汉字与拉丁字母比例，
        避免开头为日期行、或中英混排专名导致误判。
        """
        if not text:
            return False
        core = self._sample_for_language_detection(text)
        sample = core[:12000]
        cjk = sum(1 for c in sample if '\u4e00' <= c <= '\u9fff')
        latin = sum(1 for c in sample if 'a' <= c <= 'z' or 'A' <= c <= 'Z')
        # 汉字足够多 → 中文稿
        if cjk >= 12:
            return False
        # 几乎无汉字且拉丁字母足够 → 英文稿
        if cjk == 0 and latin >= 18:
            return True
        # 有少量汉字（专名、日期中的「年」等）时看比例
        if latin >= 30 and cjk <= 6:
            return True
        if cjk > 0 and latin > 0:
            return (latin / cjk) >= 5.0
        return False

    def _image_src_match(self, html_src: str, stored_src: str, base_url: Optional[str]) -> bool:
        """HTML 中的 src 与已规范化后的图片 URL 是否同一资源。"""
        if not html_src or not stored_src:
            return False
        html_src, stored_src = html_src.strip(), stored_src.strip()
        if html_src == stored_src:
            return True
        ra = self._resolve_media_url(html_src, base_url)
        rb = self._resolve_media_url(stored_src, base_url)
        if ra == rb:
            return True
        try:
            if urlparse(ra).path and urlparse(ra).path == urlparse(rb).path:
                return True
        except Exception:
            pass
        return False

    def _find_article_root(self, soup: BeautifulSoup):
        """尽量定位正文容器，减少侧栏/导航里的 img 进入结果。"""
        return (
            soup.find('div', class_='zoom1')
            or soup.find('div', id='articleBox')
            or soup.find('div', id=re.compile(r'contentZoom|artical|article', re.I))
            or soup.find('div', class_=re.compile(
                r'conText|articleText|u-mainText|mainText|text_con|article[_-]?content', re.I))
            or soup.find('article')
            or soup.find('main')
            or soup.find('div', class_='content')
            or soup.find('div', id='zoom')
            or soup.find('div', class_=re.compile(r'content|article|main', re.I))
            or soup.find('body')
        )

    def _extract_images_from_html(self, html_content: str, url: Optional[str] = None, 
                                   fetch_image_size: bool = True) -> List[Dict[str, Any]]:
        """
        从HTML中提取所有图片信息（方案B完整实现）
        
        Args:
            html_content: HTML内容
        
        Returns:
            List[Dict]: 图片信息列表，每个字典包含：
                - src: 图片URL
                - width: 宽度
                - height: 高度
                - alt: 替代文本
                - style: 样式信息
                - class: CSS类名
                - id: 元素ID
        """
        images = []
        try:
            soup = BeautifulSoup(html_content, 'lxml')
            content_div = self._find_article_root(soup)
            if not content_div:
                logger.warning("未找到正文区域，尝试从整个HTML提取图片")
                content_div = soup.find('body')
            
            # 查找所有图片，但优先从正文区域提取
            # 如果正文区域存在，只从正文区域提取
            if content_div and content_div.name != 'body':
                img_tags = content_div.find_all('img')
                logger.debug(f"从正文区域提取图片，找到 {len(img_tags)} 张")
            else:
                # 如果找不到正文区域，从整个HTML提取，但会严格过滤
                img_tags = soup.find_all('img')
                logger.debug(f"从整个HTML提取图片，找到 {len(img_tags)} 张")
            
            for img_tag in img_tags:
                img_src = img_tag.get('src', '') or img_tag.get('data-src', '')
                if not img_src:
                    continue
                
                img_info = {
                    'src': img_src,
                    'alt': img_tag.get('alt', ''),
                    'width': img_tag.get('width', ''),
                    'height': img_tag.get('height', ''),
                    'style': img_tag.get('style', ''),
                    'class': ' '.join(img_tag.get('class', [])),
                    'id': img_tag.get('id', ''),
                }
                
                # 从style中提取宽高
                if img_info['style']:
                    width_match = re.search(r'width\s*:\s*(\d+)px', img_info['style'])
                    height_match = re.search(r'height\s*:\s*(\d+)px', img_info['style'])
                    if width_match and not img_info['width']:
                        img_info['width'] = width_match.group(1)
                    if height_match and not img_info['height']:
                        img_info['height'] = height_match.group(1)
                
                # 尝试从图片URL或文件名推断尺寸（如果HTML中没有）
                # 某些网站会在URL中包含尺寸信息，如: image_800x600.jpg
                if not img_info['width'] or not img_info['height']:
                    size_match = re.search(r'[_-](\d+)x(\d+)[_-]', img_info['src'])
                    if size_match:
                        if not img_info['width']:
                            img_info['width'] = size_match.group(1)
                        if not img_info['height']:
                            img_info['height'] = size_match.group(2)
                
                # 获取图片在HTML结构中的位置信息
                html_structure_info = self._get_image_html_structure(img_tag, content_div)
                img_info.update(html_structure_info)
                
                # 尝试获取图片实际像素尺寸（如果HTML中没有且允许下载）
                if fetch_image_size and (not img_info['width'] or not img_info['height']):
                    actual_size = self._get_image_actual_size(img_src, news_url=url)
                    if actual_size:
                        if not img_info['width']:
                            img_info['width'] = str(actual_size[0])
                        if not img_info['height']:
                            img_info['height'] = str(actual_size[1])
                        img_info['actual_size_source'] = 'downloaded'  # 标记尺寸来源
                    else:
                        img_info['actual_size_source'] = 'html'  # 标记尺寸来源
                else:
                    img_info['actual_size_source'] = 'html'  # 标记尺寸来源
                
                # 只保留有src的图片，且过滤掉导航栏、logo等
                if img_info['src'] and self._is_content_image(img_info):
                    img_info['src'] = self._resolve_media_url(img_info['src'], url)
                    images.append(img_info)
            
            logger.debug(f"从HTML中提取到 {len(images)} 张有效图片")
        except Exception as e:
            logger.error(f"提取图片失败: {e}")
        
        return images
    
    def _get_image_html_structure(self, img_tag, content_div) -> Dict[str, Any]:
        """
        获取图片在HTML结构中的位置信息
        
        Args:
            img_tag: BeautifulSoup图片标签对象
            content_div: 正文容器
        
        Returns:
            Dict: HTML结构信息
        """
        structure_info = {
            'html_position': None,  # 在HTML字符串中的字符位置
            'parent_tag': None,     # 父元素标签名
            'parent_class': None,   # 父元素class
            'sibling_index': 0,     # 在同级元素中的索引
            'paragraph_index': None, # 在第几个段落附近
        }
        
        try:
            # 获取图片在HTML中的字符位置
            html_str = str(content_div)
            img_html = str(img_tag)
            structure_info['html_position'] = html_str.find(img_html)
            
            # 获取父元素信息
            parent = img_tag.parent
            if parent and hasattr(parent, 'name'):
                structure_info['parent_tag'] = parent.name
                if parent.get('class'):
                    structure_info['parent_class'] = ' '.join(parent.get('class', []))
            
            # 获取在同级元素中的索引
            if parent:
                siblings = [s for s in parent.children if hasattr(s, 'name') and s.name]
                try:
                    structure_info['sibling_index'] = siblings.index(img_tag)
                except (ValueError, AttributeError):
                    pass
            
            # 尝试确定图片在第几个段落附近
            # 查找最近的p标签或包含文本的div
            current = img_tag
            para_count = 0
            for _ in range(10):  # 最多向上查找10层
                if current == content_div:
                    break
                # 查找前面的段落
                if hasattr(current, 'find_all_previous'):
                    prev_paras = current.find_all_previous(['p', 'div'], limit=20)
                    para_count = len([p for p in prev_paras if p.get_text(strip=True)])
                current = current.parent if hasattr(current, 'parent') else None
                if not current:
                    break
            structure_info['paragraph_index'] = para_count
            
        except Exception as e:
            logger.debug(f"获取HTML结构信息失败: {e}")
        
        return structure_info
    
    def _get_image_actual_size(self, img_url: str, news_url: Optional[str] = None) -> Optional[Tuple[int, int]]:
        """
        获取图片的实际像素尺寸
        
        Args:
            img_url: 图片URL（可能是相对路径）
            news_url: 新闻页面URL（用于解析相对路径）
        
        Returns:
            Tuple[int, int]: (width, height) 或 None
        """
        if not PIL_AVAILABLE:
            return None
        
        try:
            # 处理相对路径
            if img_url.startswith('//'):
                img_url = 'https:' + img_url
            elif img_url.startswith('/'):
                if news_url:
                    img_url = urljoin(news_url, img_url)
                else:
                    return None
            
            # 下载图片头部信息（只下载前几KB，不下载完整图片）
            headers = {
                'User-Agent': self.headers.get('User-Agent', ''),
                'Range': 'bytes=0-8192'  # 只下载前8KB，通常包含图片头信息
            }
            
            response = requests.get(img_url, headers=headers, timeout=5, stream=True)
            if response.status_code in [200, 206]:  # 200正常，206部分内容
                # 读取图片数据
                img_data = BytesIO(response.content)
                try:
                    img = Image.open(img_data)
                    width, height = img.size
                    logger.debug(f"成功获取图片尺寸: {img_url} -> {width}x{height}")
                    return (width, height)
                except Exception as e:
                    logger.debug(f"无法解析图片尺寸: {img_url}, 错误: {e}")
            
        except requests.RequestException as e:
            logger.debug(f"下载图片失败: {img_url}, 错误: {e}")
        except Exception as e:
            logger.debug(f"获取图片尺寸失败: {img_url}, 错误: {e}")
        
        return None
    
    def _is_content_image(self, img_info: Dict[str, Any]) -> bool:
        """
        判断是否为正文中的图片（排除导航、logo等）
        
        Args:
            img_info: 图片信息字典
        
        Returns:
            bool: True表示是正文图片，False表示是导航/logo等
        """
        src = img_info['src'].lower()
        class_name = img_info['class'].lower()
        id_name = img_info.get('id', '').lower()
        alt = img_info.get('alt', '').lower()

        if self._is_decorative_or_stock_image(img_info['src']):
            logger.debug(f"过滤图片（站点 UI / CMS 占位）: {img_info['src']}")
            return False
        
        # 排除导航栏、logo等图片 - 检查URL路径
        for keyword in self.image_exclude_keywords:
            if keyword in src or keyword in class_name or keyword in id_name or keyword in alt:
                logger.debug(f"过滤图片（关键词匹配）: {img_info['src']}")
                return False
        
        # 排除统计/计数器图片（通常包含 counter、track、stat 等）
        if any(kw in src for kw in ['counter', 'track', 'stat', 'analytics', 'beacon']):
            logger.debug(f"过滤图片（统计/计数器）: {img_info['src']}")
            return False
        
        # 排除常见的图标文件扩展名和路径模式
        icon_patterns = [
            '/static/', '/common/', '/template/', '/images/', '/img/',
            '.gif',  # GIF通常是图标或装饰
            'icon', 'ico', 'btn', 'button'
        ]
        for pattern in icon_patterns:
            if pattern in src and not any(kw in src for kw in ['photo', 'image', 'pic', 'photo']):
                # 如果路径包含图标相关关键词，且不包含照片相关关键词，则过滤
                if any(kw in src for kw in ['icon', 'btn', 'button', 'arrow', 'share', 'search']):
                    logger.debug(f"过滤图片（图标模式）: {img_info['src']}")
                    return False
        
        # 排除非常小的图片（通常是图标）
        try:
            width = int(img_info.get('width', 0) or 0)
            height = int(img_info.get('height', 0) or 0)
            if width > 0 and height > 0:
                # 如果宽高都小于100像素，很可能是图标
                if width < 100 and height < 100:
                    logger.debug(f"过滤图片（尺寸太小）: {img_info['src']} ({width}x{height})")
                    return False
        except (ValueError, TypeError):
            pass
        
        # 排除没有尺寸信息且路径可疑的图片
        if not img_info.get('width') and not img_info.get('height'):
            # 如果URL包含明显的图标路径，则过滤
            if any(kw in src for kw in ['/static/', '/common/', '/template/', '/img/202', '/img/201']):
                logger.debug(f"过滤图片（无尺寸且路径可疑）: {img_info['src']}")
                return False
        
        # 如果图片URL是GIF格式，且尺寸很小或没有尺寸，很可能是装饰性图片
        if src.endswith('.gif'):
            try:
                width = int(img_info.get('width', 0) or 0)
                height = int(img_info.get('height', 0) or 0)
                if width <= 0 or height <= 0 or (width < 200 and height < 200):
                    logger.debug(f"过滤图片（GIF装饰图）: {img_info['src']}")
                    return False
            except (ValueError, TypeError):
                logger.debug(f"过滤图片（GIF无尺寸）: {img_info['src']}")
                return False
        
        return True
    
    def _locate_images_in_text(self, html_content: str, cleaned_text: str, 
                               images: List[Dict[str, Any]],
                               base_url: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        确定图片在清洗后文本中的位置（方案B完整实现）
        
        Args:
            html_content: 原始HTML
            cleaned_text: 清洗后的文本
            images: 图片信息列表
        
        Returns:
            List[Dict]: 包含位置信息的图片列表
        """
        images_with_positions = []
        
        try:
            soup = BeautifulSoup(html_content, 'lxml')
            content_div = self._find_article_root(soup)
            if not content_div:
                content_div = soup.find('body')
            
            if not content_div:
                logger.warning("未找到正文区域，无法精确定位图片位置")
                # 如果无法定位，将图片追加到文本末尾
                for img in images:
                    img['text_position'] = len(cleaned_text)
                    images_with_positions.append(img)
                return images_with_positions
            
            # 改进的位置定位算法
            # 方法：提取HTML中的文本和图片顺序，然后在清洗后的文本中匹配
            html_text_parts = []  # 存储HTML中的文本片段
            image_positions_in_html = []  # 存储图片在HTML文本序列中的位置
            
            def extract_text_and_images(element):
                """提取文本和图片的顺序"""
                if not hasattr(element, 'name') or element.name is None:
                    # 文本节点
                    if hasattr(element, 'string') and element.string:
                        text = element.string.strip()
                        if text:
                            html_text_parts.append(text)
                    return
                
                if element.name == 'img':
                    img_src = element.get('src', '') or element.get('data-src', '')
                    if img_src:
                        # 记录图片在文本序列中的位置
                        image_positions_in_html.append({
                            'src': img_src,
                            'index': len(html_text_parts),  # 图片前的文本片段数量
                            'before_text': html_text_parts[-1] if html_text_parts else ''
                        })
                elif hasattr(element, 'string') and element.string and element.string.strip():
                    text = element.string.strip()
                    if text:
                        html_text_parts.append(text)
                
                # 递归处理子元素
                if hasattr(element, 'children'):
                    for child in element.children:
                        try:
                            extract_text_and_images(child)
                        except (AttributeError, TypeError):
                            continue
            
            # 提取HTML中的文本和图片顺序
            extract_text_and_images(content_div)
            
            # 在清洗后的文本中定位图片位置
            # 改进的定位策略：使用文本匹配 + 顺序分配
            cleaned_paragraphs = [p.strip() for p in re.split(r'\n+', cleaned_text) if p.strip()]
            
            for img_idx, img in enumerate(images):
                img_src = img['src']
                position = None
                
                # 方法1：通过图片前的文本在清洗后文本中定位
                for img_pos_info in image_positions_in_html:
                    if self._image_src_match(img_pos_info['src'], img_src, base_url):
                        before_text = img_pos_info.get('before_text', '').strip()
                        if before_text and len(before_text) > 15:  # 至少15个字符才匹配
                            # 在清洗后的文本中搜索这段文本
                            # 尝试完整匹配
                            pos = cleaned_text.find(before_text)
                            if pos < 0 and len(before_text) > 30:
                                # 如果完整匹配失败，尝试匹配前30个字符
                                pos = cleaned_text.find(before_text[:30])
                            
                            if pos >= 0:
                                # 找到文本后，图片应插在本段之后（单换行或双换行分段均支持）
                                after = pos + len(before_text)
                                para_end = cleaned_text.find('\n\n', after)
                                if para_end < 0:
                                    para_end = cleaned_text.find('\n', after)
                                if para_end >= after:
                                    position = para_end + (2 if cleaned_text[para_end:para_end + 2] == '\n\n' else 1)
                                else:
                                    position = after
                                break
                
                # 方法2：如果方法1失败，使用顺序定位（按段落分配）
                if position is None:
                    img_index_in_html = next((i for i, img_pos in enumerate(image_positions_in_html)
                                            if self._image_src_match(img_pos['src'], img_src, base_url)), -1)
                    
                    if img_index_in_html >= 0 and len(cleaned_paragraphs) > 0:
                        # 根据图片在HTML中的顺序，在清洗后的段落中分配位置
                        # 假设图片均匀分布在段落之间
                        total_paragraphs = len(cleaned_paragraphs)
                        # 计算图片应该插入到第几个段落之后
                        para_index = min(img_index_in_html, total_paragraphs - 1)
                        
                        # 在原文中顺序定位各段，插入点在该段末尾换行之后
                        current_pos = 0
                        for i, para in enumerate(cleaned_paragraphs):
                            idx = cleaned_text.find(para, current_pos)
                            if idx < 0:
                                idx = cleaned_text.find(para.strip(), current_pos)
                            if idx < 0:
                                break
                            if i == para_index:
                                end = idx + len(para)
                                if end < len(cleaned_text) and cleaned_text[end] == '\n':
                                    position = end + 1
                                else:
                                    position = end
                                break
                            current_pos = idx + len(para)
                            while current_pos < len(cleaned_text) and cleaned_text[current_pos] == '\n':
                                current_pos += 1
                
                # 方法3：如果都失败，使用备用方法
                if position is None:
                    position = self._find_image_position_by_text(cleaned_text, img)
                
                # 确保位置不重复且递增：如果位置相同或更小，递增
                existing_positions = [img_pos.get('text_position', 0) for img_pos in images_with_positions]
                if position is not None:
                    while position in existing_positions or position <= max(existing_positions, default=-1):
                        position += 50  # 如果位置重复或更小，向后移动50个字符
                
                img['text_position'] = position if position is not None else len(cleaned_text)
                images_with_positions.append(img)
            
            # 按位置排序
            images_with_positions.sort(key=lambda x: x.get('text_position', 0))
            
            logger.debug(f"成功定位 {len(images_with_positions)} 张图片的位置")
        except Exception as e:
            logger.error(f"定位图片位置失败: {e}")
            # 失败时，将所有图片追加到末尾
            for img in images:
                img['text_position'] = len(cleaned_text)
                images_with_positions.append(img)
        
        return images_with_positions
    
    def _find_image_position_by_text(self, cleaned_text: str, img_info: Dict[str, Any]) -> int:
        """
        通过文本匹配查找图片位置（备用方法）
        
        Args:
            cleaned_text: 清洗后的文本
            img_info: 图片信息
        
        Returns:
            int: 图片在文本中的位置
        """
        # 如果图片有alt文本，尝试在清洗后的文本中查找
        alt_text = img_info.get('alt', '')
        if alt_text and len(alt_text) > 3:
            position = cleaned_text.find(alt_text)
            if position >= 0:
                return position + len(alt_text)
        
        # 如果找不到，返回文本末尾
        return len(cleaned_text)
    
    def _insert_image_urls_to_text(self, cleaned_text: str,
                                   images_with_positions: List[Dict[str, Any]],
                                   base_url: Optional[str] = None) -> Tuple[str, List[Dict[str, Any]]]:
        """
        在正文中插入图片：使用 Markdown 图片语法，便于前端/阅读器直接渲染。
        
        Args:
            cleaned_text: 清洗后的文本
            images_with_positions: 包含位置信息的图片列表
            base_url: 文章页 URL（补全相对路径，一般提取阶段已规范化）
        
        Returns:
            Tuple[str, List[Dict]]: (插入图片后的文本, 图片详细信息列表)
        """
        if not images_with_positions:
            return cleaned_text, []
        
        # 按位置倒序排列，从后往前插入，避免位置偏移
        sorted_images = sorted(
            images_with_positions,
            key=lambda x: x.get('text_position', 0),
            reverse=True
        )
        
        result_text = cleaned_text
        image_data = []
        
        for idx, img_info in enumerate(sorted_images):
            position = img_info.get('text_position', 0)
            
            abs_u = self._resolve_media_url(img_info['src'], base_url)
            alt_text = (img_info.get('alt', '') or '').strip()
            if alt_text:
                alt_safe = alt_text.replace('\n', ' ').replace(']', ' ').replace('(', '（').replace(')', '）')
                if len(alt_safe) > 280:
                    alt_safe = alt_safe[:277] + '...'
                img_marker = f"\n![{alt_safe}]({abs_u})\n"
            else:
                img_marker = f"\n![]({abs_u})\n"
            
            # 在指定位置插入
            if position < len(result_text):
                # 检查插入位置是否在段落中间，如果是，在段落末尾插入
                if position > 0 and result_text[position-1] not in ['\n', '。', '！', '？', '.', '!', '?']:
                    para_end = result_text.find('\n\n', position)
                    if para_end < 0:
                        para_end = result_text.find('\n', position)
                    if para_end > position:
                        position = para_end
                
                result_text = result_text[:position] + img_marker + result_text[position:]
            else:
                # 如果位置超出文本长度，追加到末尾
                result_text += img_marker
            
            # 保存图片详细信息
            # 处理宽高：空字符串转为None，数字字符串转为整数
            width = img_info.get('width', '') or None
            height = img_info.get('height', '') or None
            try:
                if width:
                    width = int(width)
            except (ValueError, TypeError):
                width = None
            try:
                if height:
                    height = int(height)
            except (ValueError, TypeError):
                height = None
            
            # 处理alt：空字符串转为None
            alt = img_info.get('alt', '') or None
            if alt and alt.strip():
                alt = alt.strip()
            else:
                alt = None
            
            # 提取HTML结构信息
            html_structure = {
                'html_position': img_info.get('html_position'),
                'parent_tag': img_info.get('parent_tag'),
                'parent_class': img_info.get('parent_class'),
                'sibling_index': img_info.get('sibling_index', 0),
                'paragraph_index': img_info.get('paragraph_index'),
            }
            
            image_data.append({
                'url': abs_u,
                'width': width,  # None 或整数（像素）
                'height': height,  # None 或整数（像素）
                'alt': alt,  # None 或字符串
                'position': position,  # 在清洗后文本中的位置
                'index': len(images_with_positions) - idx,  # 保持原始顺序
                'html_structure': html_structure,  # HTML结构信息
                'actual_size_source': img_info.get('actual_size_source', 'html')  # 尺寸来源
            })
        
        # 反转image_data以保持原始顺序
        image_data.reverse()
        
        return result_text, image_data


    def clean_from_database(self, db_manager: DatabaseManager, 
                           news_id: int = None, 
                           limit: Optional[int] = None,
                           update_db: bool = True,
                           allcover: bool = False) -> Dict[str, Any]:
        """
        从数据库读取新闻并清洗，自动更新到content_text_clean列（方案B完整实现）
        
        Args:
            db_manager: 数据库管理对象
            news_id: 新闻ID，如果指定则只处理单条
            limit: 如果未指定news_id，则处理的数量限制，None表示处理所有记录
            update_db: 是否更新数据库（默认为True，直接覆盖content_text_clean列）
            allcover: 为 True 时强制重洗：即使 content_text_clean 与 image_data 已有数据也重新清洗并覆盖
        
        Returns:
            Dict: 处理结果统计
        """
        results = {
            'total': 0,
            'success': 0,
            'failed': 0,
            'skipped': 0,  # 跳过的记录数（已清洗过）
            'with_images': 0,
            'details': []
        }
        
        try:
            if allcover:
                logger.info("allcover=True：不跳过已有 content_text_clean/image_data，对选中记录强制重新清洗")
            
            if news_id:
                # 处理单条新闻
                news = db_manager.get_news_by_id(news_id)
                if not news:
                    logger.error(f"未找到ID为 {news_id} 的新闻")
                    results['failed'] = 1
                    return results
                
                news_list = [news]
            else:
                # 批量处理（limit=None表示处理所有记录）
                news_list = db_manager.get_news_list(limit=limit)
            
            results['total'] = len(news_list)
            
            updates = []
            for news in news_list:
                try:
                    news_id = news['id']
                    
                    # 检查是否已经清洗过：如果 content_text_clean 和 image_data 都不为空，则跳过
                    content_text_clean = news.get('content_text_clean')
                    image_data = news.get('image_data')
                    
                    # 检查两列是否都不为空（空字符串、None、空数组都视为空）
                    has_content = content_text_clean and content_text_clean.strip()
                    has_image_data = image_data and (
                        (isinstance(image_data, str) and image_data.strip() and image_data.strip() != '[]') or
                        (isinstance(image_data, (list, dict)) and len(image_data) > 0)
                    )
                    
                    if has_content and has_image_data and not allcover:
                        # 两列都有数据，跳过清洗（allcover 时一律重洗）
                        logger.info(f"新闻ID {news_id} 已清洗过（content_text_clean和image_data都不为空），跳过")
                        results['skipped'] += 1
                        results['details'].append({
                            'id': news_id,
                            'title': news.get('title', '')[:50],
                            'success': True,
                            'skipped': True,
                            'reason': '已清洗过'
                        })
                        continue
                    
                    html_content = news.get('content_html', '')
                    
                    if not html_content:
                        logger.warning(f"新闻ID {news_id} 没有HTML内容，跳过")
                        results['failed'] += 1
                        continue
                    
                    # 清洗内容
                    clean_result = self.clean_from_html(html_content, url=news.get('detail_url'))
                    
                    if clean_result['success']:
                        # 准备更新数据
                        # 确保JSON序列化时None转为null，而不是空字符串
                        images_data = clean_result.get('images', [])
                        update_data = {
                            'id': news_id,
                            'content_text_clean': clean_result['content'],
                            'image_url': clean_result.get('first_image_url', '') or None,
                            # 即使没有图片也保存空数组，而不是None
                            'image_data': json.dumps(images_data, ensure_ascii=False)
                        }
                        
                        if update_db:
                            updates.append(update_data)
                        
                        # 统计信息
                        results['success'] += 1
                        if clean_result.get('image_count', 0) > 0:
                            results['with_images'] += 1
                        
                        results['details'].append({
                            'id': news_id,
                            'title': news.get('title', '')[:50],
                            'success': True,
                            'image_count': clean_result.get('image_count', 0),
                            'content_length': clean_result.get('content_length', 0)
                        })
                        
                        logger.info(f"成功处理新闻ID {news_id}，图片数量: {clean_result.get('image_count', 0)}")
                    else:
                        results['failed'] += 1
                        results['details'].append({
                            'id': news_id,
                            'title': news.get('title', '')[:50],
                            'success': False,
                            'error': clean_result.get('error', '未知错误')
                        })
                        logger.error(f"处理新闻ID {news_id} 失败: {clean_result.get('error')}")
                
                except Exception as e:
                    results['failed'] += 1
                    logger.error(f"处理新闻ID {news.get('id', 'unknown')} 时发生异常: {e}")
            
            # 批量更新数据库
            if update_db and updates:
                success_count = db_manager.batch_update_news(updates)
                logger.info(f"数据库更新完成: {success_count}/{len(updates)} 条")
            
        except Exception as e:
            logger.error(f"批量处理失败: {e}")
        
        return results


if __name__ == "__main__":
    import sys
    cleaner = NewsCleaner()
    
    if len(sys.argv) > 1 and sys.argv[1] == 'db':
        # 测试数据库清洗
        db_manager = DatabaseManager()
        if db_manager.connect():
            result = cleaner.clean_from_database(db_manager, news_id=124, update_db=False)
            print(f"处理结果: 成功 {result['success']}/{result['total']}, 图片 {result['with_images']}")
            db_manager.close()
    else:
        # 测试URL清洗
        test_url = "https://cpc.people.com.cn/n1/2025/1125/c64387-40610797.html"
        result = cleaner.clean_from_url(test_url)
        if result["success"]:
            print(f"✅ 清洗成功! 长度: {result['content_length']}, 图片: {result.get('image_count', 0)}")
        else:
            print(f"❌ 清洗失败: {result['error']}")
