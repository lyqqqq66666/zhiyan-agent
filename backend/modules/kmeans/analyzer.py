import os
import sys
import json
import logging
import numpy as np
import pymysql
import torch
import re
from transformers import BertTokenizer, BertModel
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE
from sklearn.feature_extraction.text import TfidfVectorizer
import jieba

# Add backend root directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import config.config as config

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# ==========================================
# 全局模型单例（第二阶段优化）
# ==========================================
_sentence_model_instance = None
_bert_model_instance = None
_bert_tokenizer_instance = None

def get_sentence_model():
    """
    获取多语言向量编码器单例
    模型只加载一次，后续请求复用
    """
    global _sentence_model_instance
    if _sentence_model_instance is None:
        try:
            from sentence_transformers import SentenceTransformer
            local_model_path = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                'models',
                'paraphrase-multilingual-MiniLM-L12-v2'
            )
            if os.path.exists(local_model_path):
                logging.info(f"首次加载本地多语言模型: {local_model_path}")
                _sentence_model_instance = SentenceTransformer(local_model_path)
            else:
                logging.info("首次加载在线多语言模型...")
                _sentence_model_instance = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
            logging.info("多语言向量编码器加载完成")
        except Exception as e:
            logging.error(f"加载多语言模型失败: {e}")
            return None
    return _sentence_model_instance

_bert_load_failed = False

def get_bert_model():
    """获取BERT模型单例（加载失败时返回None，不会阻塞服务启动）"""
    global _bert_model_instance, _bert_tokenizer_instance, _bert_load_failed
    if _bert_load_failed:
        return None, None
    if _bert_model_instance is None:
        try:
            logging.info("首次加载BERT模型...")
            model_path = config.BERT_MODEL_NAME
            # 如果本地路径不存在，尝试使用HuggingFace模型ID
            if not os.path.exists(model_path):
                model_path = "bert-base-chinese"
                logging.info(f"本地模型不存在，使用HuggingFace模型: {model_path}")
            _bert_tokenizer_instance = BertTokenizer.from_pretrained(model_path)
            _bert_model_instance = BertModel.from_pretrained(model_path)
            _bert_model_instance.eval()
            logging.info("BERT模型加载完成")
        except Exception as e:
            logging.warning(f"BERT模型加载失败，将使用TF-IDF作为embedding方案: {e}")
            _bert_load_failed = True
            return None, None
    return _bert_model_instance, _bert_tokenizer_instance


class ClusteringAnalyzer:
    def __init__(self, use_multilingual=True):
        """
        初始化聚类分析器（使用单例模式）

        Args:
            use_multilingual: 是否使用多语言模型（支持中英文混合）
        """
        self.use_multilingual = use_multilingual
        self.use_bert = False
        self.model = None
        self.tokenizer = None

        if use_multilingual:
            # 使用单例获取多语言模型
            self.sentence_model = get_sentence_model()
            if self.sentence_model is None:
                logging.warning("多语言模型加载失败，尝试BERT模型")
                self.use_multilingual = False
                self._init_bert_model()
            else:
                logging.info("使用多语言向量编码器单例")
        else:
            self._init_bert_model()

        # 如果BERT也失败，使用TF-IDF（无需任何模型）
        if not self.use_multilingual and not self.use_bert:
            logging.info("所有深度学习模型不可用，使用TF-IDF作为embedding方案")

    def _init_bert_model(self):
        """初始化 BERT 模型（使用单例）"""
        self.model, self.tokenizer = get_bert_model()
        if self.model is not None:
            self.use_bert = True
            logging.info("使用BERT模型作为embedding方案")
        else:
            self.use_bert = False

    def get_db_connection(self):
        return pymysql.connect(
            host=config.DB_HOST,
            user=config.DB_USER,
            password=config.DB_PASSWORD,
            database=config.DB_NAME,
            cursorclass=pymysql.cursors.DictCursor
        )

    def fetch_articles_from_knowledge_base(self, knowledge_base_id):
        """从指定知识库获取所有文章"""
        logging.info(f"Fetching articles from knowledge base {knowledge_base_id}...")
        try:
            conn = self.get_db_connection()
            with conn.cursor() as cursor:
                sql = """
                    SELECT item_id as id, title,
                           COALESCE(clean_content, content) as content
                    FROM knowledge_items
                    WHERE knowledge_base_id = %s
                """
                cursor.execute(sql, (knowledge_base_id,))
                result = cursor.fetchall()
                logging.info(f"Fetched {len(result)} articles from knowledge base.")
                return result
        except Exception as e:
            logging.error(f"Failed to fetch from knowledge base: {e}")
            return []
        finally:
            try: conn.close()
            except: pass

    def fetch_articles(self, limit=50):
        logging.info(f"Fetching top {limit} articles...")
        try:
            conn = self.get_db_connection()
            with conn.cursor() as cursor:
                sql = """
                    SELECT id, title,
                           COALESCE(content_text_clean, content_text) as content
                    FROM news
                    WHERE id BETWEEN 1 AND 50
                """
                cursor.execute(sql)
                result = cursor.fetchall()
                logging.info(f"Fetched {len(result)} articles from DB.")
                return result
        except Exception as e:
            logging.warning(f"Database connection failed: {e}. Trying local file fallback.")
            return self.parse_local_file()
        finally:
            try: conn.close()
            except: pass

    def parse_local_file(self, filename="people_news_100.txt"):
        filepath = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), filename)
        if not os.path.exists(filepath):
            logging.error(f"Local file not found: {filepath}")
            return []
        
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()

        articles = []
        raw_articles = re.split(r'=== 文章 \d+ ===', content)
        for i, raw in enumerate(raw_articles):
            if not raw.strip(): continue
            title_match = re.search(r'标题:\s*(.*)', raw)
            content_match = re.search(r'内容:\s*(.*)', raw, re.DOTALL)
            title = title_match.group(1).strip() if title_match else f"Article {i}"
            context = content_match.group(1).strip() if content_match else ""
            context = context.split('==================================================')[0].strip()
            if not title: title = context[:20] + "..." if context else f"Article {i}"
            if context:
                articles.append({"id": i, "title": title, "content": context})
        return articles[:50]

    def get_embeddings(self, texts):
        """
        生成文本的向量表示（支持中英文混合）
        降级策略: 多语言模型 → BERT → TF-IDF

        Args:
            texts: 文本列表

        Returns:
            numpy array: 文本向量矩阵
        """
        if self.use_multilingual:
            logging.info("使用多语言模型生成 embeddings...")
            # 使用 sentence-transformers，自动处理中英文混合
            embeddings = self.sentence_model.encode(texts, show_progress_bar=True, convert_to_numpy=True)
            logging.info(f"生成了 {len(embeddings)} 个向量，维度: {embeddings.shape[1]}")
            return embeddings
        elif self.use_bert:
            logging.info("使用 BERT 模型生成 embeddings...")
            embeddings = []
            with torch.no_grad():
                for i, text in enumerate(texts):
                    if i % 10 == 0: logging.info(f"Processing {i+1}/{len(texts)}")
                    inputs = self.tokenizer(text, return_tensors="pt", max_length=512, truncation=True, padding=True)
                    outputs = self.model(**inputs)
                    embeddings.append(outputs.last_hidden_state[:, 0, :].numpy()[0])
            return np.array(embeddings)
        else:
            # TF-IDF 降级方案：无需深度学习模型，速度快
            logging.info("使用 TF-IDF 生成 embeddings（降级方案）...")
            import jieba
            tfidf = TfidfVectorizer(
                tokenizer=lambda x: list(jieba.cut(x)),
                max_features=500,
                token_pattern=None
            )
            matrix = tfidf.fit_transform(texts)
            logging.info(f"TF-IDF 生成了 {matrix.shape[0]} 个向量，维度: {matrix.shape[1]}")
            return matrix.toarray()

    def extract_keywords(self, texts, top_k=20):
        tfidf = TfidfVectorizer(tokenizer=jieba.lcut, max_features=1000, token_pattern=None)
        try:
            matrix = tfidf.fit_transform(texts)
            feature_names = tfidf.get_feature_names_out()
            scores = np.asarray(matrix.sum(axis=0)).flatten()
            indices = scores.argsort()[::-1][:top_k * 3]  # 获取更多候选词以便过滤
            # 过滤标点符号 - 扩展标点符号列表
            import string
            punctuation = string.punctuation + '，。！？；：""''（）【】《》、·…—「」『』〈〉〔〕〖〗〘〙〚〛""''‹›«»‐‑‒–—―‖‗''‛""„‟…‧﹏﹑﹔·！？｡。'
            keywords = []
            for i in indices:
                word = feature_names[i]
                # 更严格的过滤：
                # 1. 过滤掉纯标点符号
                # 2. 过滤掉包含任何标点符号的词
                # 3. 过滤掉包含换行符、空格的词
                # 4. 过滤掉长度小于2的词
                if (word and
                    len(word) >= 2 and
                    not any(c in punctuation for c in word) and
                    '\n' not in word and
                    '\r' not in word and
                    '\t' not in word and
                    word.strip() == word and
                    word.strip()):
                    keywords.append({"name": word, "value": float(scores[i])})
                    if len(keywords) >= top_k:
                        break
            return keywords
        except:
            return []

    def generate_topic_name(self, keywords):
        """根据关键词生成主题名称"""
        if not keywords:
            return "未分类主题"

        # 过滤掉无意义的词和标点符号
        import string
        punctuation = string.punctuation + '，。！？；：""''（）【】《》、·…—「」『』〈〉〔〕〖〗〘〙〚〛""''‹›«»‐‑‒–—―‖‗''‛""„‟…‧﹏﹑﹔·！？｡。'
        stop_words = {'的', 'the', 'and', 'to', 'of', 'in', 'a', 'is', 'that', 'for', 'on', 'with', 'as', 'was', 'at', 'by', 'an', 'be', 'this', 'which', 'or', 'from', 'are', 'it', 'not', 'but', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', '了', '在', '和', '是', '有', '个', '为', '与', '等', '中', '也', '就', '都', '而', '及', '着', '之', '于', '对', '把', '被', '从', '向', '以', '让', '给', '用', '由', '使', '将', '到', '得', '过', '起', '去', '来', '上', '下', '出', '可', '能', '会', '要', '说', '看', '想', '知', '道', '成', '做', '没', '很', '更', '最', '还', '再', '又', '才', '只', '已', '却', '但', '或', '因', '所', '如', '比', '像', '同', '当', '若', '则', '便', '即', '虽', '然', '而且', '并且', '或者', '不过', '然而', '因此', '所以', '但是', '如果', '那么', '这样', '那样', '怎么', '什么', '哪里', '谁', '怎样', '多少', 's'}

        # 获取有意义的关键词(过滤停用词和标点)
        meaningful_keywords = []
        for kw in keywords[:10]:  # 检查前10个关键词
            word = kw['name']
            if (word not in stop_words and
                not all(c in punctuation for c in word) and
                len(word) > 1 and
                word.strip()):
                meaningful_keywords.append(word)
            if len(meaningful_keywords) >= 5:  # 最多取5个有意义的关键词
                break

        if not meaningful_keywords:
            return "综合主题"

        # 定义主题模式匹配规则
        topic_patterns = {
            '国际关系': ['国际', '全球', '世界', '外交', '合作', '国家', '地区', '非洲', '亚太', '东盟', '印尼', '韩国', 'china', 'africa', 'taiwan', 'kenya'],
            '经济发展': ['经济', '发展', '增长', '市场', '投资', '金融', '贸易', 'GDP', '自贸区', '班列'],
            '科技创新': ['科技', '技术', '创新', '研发', '数字', '智能', '互联网', 'AI', '人工智能'],
            '能源建设': ['能源', '水电站', '电力', '电站', '发电', '绿色', '可持续'],
            '文化交流': ['文化', '艺术', '传统', '历史', '遗产', '文明', '精神', '戏剧', '种子'],
            '社会治理': ['社会', '民生', '就业', '教育', '医疗', '养老', '住房', '福利', '志愿', '服务', '治理'],
            '政策倡议': ['政治', '政府', '政策', '改革', '治理', '法律', '制度', '党', '倡议', '方案'],
            '青年教育': ['青年', '学习', '思想', '教育', '培养', '人才'],
        }

        # 统计每个主题的匹配分数
        topic_scores = {}
        all_keywords_text = ' '.join(meaningful_keywords)

        for topic, patterns in topic_patterns.items():
            score = sum(1 for pattern in patterns if pattern in all_keywords_text.lower())
            if score > 0:
                topic_scores[topic] = score

        # 如果有匹配的主题,返回得分最高的
        if topic_scores:
            best_topic = max(topic_scores.items(), key=lambda x: x[1])[0]
            # 添加最相关的关键词作为副标题
            return f"{best_topic} - {meaningful_keywords[0]}"

        # 如果没有匹配,直接用关键词组合
        if len(meaningful_keywords) >= 2:
            return f"{meaningful_keywords[0]}与{meaningful_keywords[1]}"
        elif len(meaningful_keywords) == 1:
            return f"{meaningful_keywords[0]}相关"
        else:
            return "综合主题"

    def generate_wordcloud_data(self, all_texts, top_k=50):
        """
        生成词云图数据（供前端 ECharts echarts-wordcloud 使用）

        返回格式：[{"name": "关键词1", "value": 权重数值}, {"name": "关键词2", "value": 权重数值}, ...]
        """
        logging.info("Generating wordcloud data for frontend...")

        # 提取所有文章的关键词
        all_keywords = self.extract_keywords(all_texts, top_k=top_k)

        if not all_keywords:
            logging.warning("No keywords extracted for wordcloud")
            return []

        # 扩展标点符号列表，确保过滤所有标点
        import string
        punctuation = string.punctuation + '，。！？；：""''（）【】《》、·…—「」『』〈〉〔〕〖〗〘〙〚〛""''‹›«»‐‑‒–—―‖‗''‛""„‟…‧﹏﹑﹔·！？｡。'

        # 过滤并格式化数据
        wordcloud_data = []
        for kw in all_keywords:
            word = kw['name']
            # 严格过滤：不包含任何标点符号、换行符、空格等
            if (word and
                len(word) >= 2 and
                not any(c in punctuation for c in word) and
                '\n' not in word and
                '\r' not in word and
                '\t' not in word and
                ' ' not in word and
                word.strip() == word):
                wordcloud_data.append({
                    "name": word,
                    "value": float(kw['value'])
                })

        logging.info(f"Generated {len(wordcloud_data)} keywords for wordcloud")
        return wordcloud_data

    def generate_bar_chart_data(self, nodes, clusters):
        """
        生成柱状图数据（供前端 ECharts 使用）

        返回格式：
        {
            "categories": ["类别A", "类别B", "类别C"],  // X 轴（聚类标签）
            "values": [12, 8, 15]  // Y 轴（该类别的文章数量）
        }
        """
        logging.info("Generating bar chart data for frontend...")

        # 统计每个聚类的文章数量
        cluster_counts = {}
        for node in nodes:
            # 兼容新旧格式：优先使用 cluster_id，回退到 cluster
            cluster_id = node.get('cluster_id', node.get('cluster'))
            cluster_counts[cluster_id] = cluster_counts.get(cluster_id, 0) + 1

        # 获取每个聚类的名称
        cluster_names = {}
        for cluster in clusters:
            cluster_id = cluster.get('cluster_id', cluster.get('id'))
            cluster_names[cluster_id] = cluster.get('name', f"主题 {cluster_id}")

        # 按聚类ID排序
        sorted_cluster_ids = sorted(cluster_counts.keys())

        # 构造返回数据
        bar_chart_data = {
            "categories": [cluster_names.get(i, f"主题 {i}") for i in sorted_cluster_ids],
            "values": [cluster_counts[i] for i in sorted_cluster_ids]
        }

        logging.info(f"Generated bar chart data with {len(bar_chart_data['categories'])} categories")
        return bar_chart_data
