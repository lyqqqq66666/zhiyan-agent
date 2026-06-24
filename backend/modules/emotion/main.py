import os
import re
import csv
import torch
import jieba
import numpy as np
import pandas as pd
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import seaborn as sns
from tqdm import tqdm
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from transformers import pipeline
from nltk.tokenize import sent_tokenize
from wordcloud import WordCloud
from collections import Counter

# ==========================================
# 1. 全局配置
# ==========================================

# 获取当前文件所在目录的绝对路径
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.join(CURRENT_DIR, "Sentiment_Analysis_Project")
INPUT_FOLDER = os.path.join(BASE_DIR, "news_articles")
OUTPUT_FOLDER = os.path.join(BASE_DIR, "analysis_results")
DICT_DIR = os.path.join(BASE_DIR, "dictionaries")
LOCAL_MODEL_PATH = os.path.join(BASE_DIR, "local_model")

IMG_DIRS = {
    'pie': os.path.join(OUTPUT_FOLDER, "Charts_Pie"),
    'bar': os.path.join(OUTPUT_FOLDER, "Charts_Bar"),
    'line': os.path.join(OUTPUT_FOLDER, "Charts_Line"),
    'cloud': os.path.join(OUTPUT_FOLDER, "Charts_WordCloud"),
    'data': os.path.join(OUTPUT_FOLDER, "Data_Reports"),
    'summary': os.path.join(OUTPUT_FOLDER, "Summary_Global")
}

for d in [INPUT_FOLDER] + list(IMG_DIRS.values()):
    os.makedirs(d, exist_ok=True)

# 5级情感色谱
COLOR_PALETTE = {
    'Strong Positive': '#2E7D32', 'Leaning Positive': '#81C784',
    'Neutral': '#90A4AE',
    'Leaning Negative': '#FF8A65', 'Strong Negative': '#C62828',
}

CN_LABELS = {
    'Strong Positive': '强积极', 'Leaning Positive': '偏积极',
    'Neutral': '中立',
    'Leaning Negative': '偏消极', 'Strong Negative': '强消极'
}

# 配置中文字体
font_path = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
if os.path.exists(font_path):
    # 直接添加字体文件
    fm.fontManager.addfont(font_path)
    # 获取字体属性
    font_prop = fm.FontProperties(fname=font_path)
    font_name = font_prop.get_name()
    # 设置为默认字体
    plt.rcParams['font.sans-serif'] = [font_name, 'DejaVu Sans']
    plt.rcParams['font.family'] = 'sans-serif'
else:
    plt.rcParams['font.sans-serif'] = ['DejaVu Sans']

plt.rcParams['axes.unicode_minus'] = False


# ==========================================
# 2. 语义感知情感引擎（单例模式）
# ==========================================

# 全局单例实例
_sentiment_engine_instance = None
_sentiment_engine_load_failed = False

def get_sentiment_engine():
    """
    获取情感分析引擎单例
    模型只加载一次，后续请求复用
    加载失败时返回None，不会阻塞服务
    """
    global _sentiment_engine_instance, _sentiment_engine_load_failed
    if _sentiment_engine_load_failed:
        return None
    if _sentiment_engine_instance is None:
        try:
            print("首次加载情感分析模型...")
            _sentiment_engine_instance = GranularSentimentEngine()
            print("情感分析模型加载完成")
        except Exception as e:
            print(f"情感分析模型加载失败: {e}")
            _sentiment_engine_load_failed = True
            return None
    return _sentiment_engine_instance

class GranularSentimentEngine:
    def __init__(self):
        if not os.path.exists(LOCAL_MODEL_PATH):
            raise RuntimeError(f"未找到本地模型: {LOCAL_MODEL_PATH}")
        device = 0 if torch.cuda.is_available() else -1

        self.tokenizer = AutoTokenizer.from_pretrained(LOCAL_MODEL_PATH)
        self.model = AutoModelForSequenceClassification.from_pretrained(LOCAL_MODEL_PATH)
        self.pipeline = pipeline("sentiment-analysis", model=self.model, tokenizer=self.tokenizer, top_k=None,device=device)
        self.init_knowledge_base()

    def load_dict(self, filename, default_score):
        path = os.path.join(DICT_DIR, filename)
        if not os.path.exists(path): return {}
        d = {}
        with open(path, 'r', encoding='utf-8') as f:
            for line in f:
                parts = line.strip().split(',')
                if parts[0]: d[parts[0]] = float(parts[1]) if len(parts) > 1 else default_score
        return d

    def init_knowledge_base(self):
        self.negation_words = {'不', '没', '无', '非', '未', '否', '勿', '别', '难以', '放弃', '停止', 'no', 'not', 'never'}
        self.degree_words = {'很', '非常', '特别', '极其', '超', '太', '最', '极度', '分外', '万分', '严重', 'very', 'extremely', 'highly'}
        self.topic_ontology = {
            '国际局势': {
                'strong': {'东盟', '非洲', '亚太', '印尼', '肯尼亚', '一带一路', '制裁', '维和', '撤侨', '地缘', 'asean', 'africa', 'kenya', 'geopolitics', 'sanction'},
                'weak': {'国际', '全球', '外交', '合作', '冲突', 'international', 'global', 'diplomacy'}
            },
            '经济金融': {
                'strong': {'GDP', 'CPI', 'A股', '美联储', '通胀', '自贸区', '中欧班列', '外汇', '融资', '上市','人民币', '央行', '逆回购', '汇率', 'rmb', 'central bank'},
                'weak': {'经济', '市场', '投资', '贸易', '消费', 'economy', 'market', 'investment'}
            },
            '能源环境': {
                'strong': {'碳中和', '水电站', '光伏', '风电', '电网', '储能', '碳达峰', '排放', '绿化', '林草', '植树', 'hydropower', 'greening'},
                'weak': {'能源', '环保', '电力', '生态', '绿色', 'energy', 'environment'}
            },
            '科技创新': {
                'strong': {'芯片', '半导体', '5G', 'AI', 'ChatGPT', '元宇宙', '区块链', '光刻机', '算法', 'chip','semiconductor', 'algorithm'},
                'weak': {'科技', '研发', '数字', '智能', 'tech', 'innovation'}
            },
            '时政外交': {
                'strong': {'二十大', '两会', '国务院', '党', '制度', '倡议', '改革', '建交', '征兵', '国考', '公务员', 'congress', 'party', 'reform'},
                'weak': {'政治', '政府', '政策', '会议', 'politics', 'government', 'policy'}
            },
            '社会治理': {
                'strong': {'治理', '网格化', '基层', '户籍', '老龄化', '社保', '志愿', 'governance', 'grid', 'grassroots'},
                'weak': {'社会', '民生', '社区', '服务', '福利', 'society', 'livelihood'}
            },
            '文化历史': {
                'strong': {'非遗', '遗产', '考古', '文物', '儒家', '汉学', '文明', 'heritage', 'archaeology', 'relic'},
                'weak': {'文化', '艺术', '传统', '历史', 'culture', 'art'}
            },
            '教育科研': {
                'strong': {'双一流', '考研', '博导', '硕导', '学术', '智库', '立德树人', 'academic', 'research'},
                'weak': {'教育', '高校', '学生', '论文', 'education', 'university'}
            },
            '医疗健康': {
                'strong': {'新冠', '疫苗', '肿瘤', 'ICU', '临床', '核酸', '疾控', '中医药', 'vaccine', 'cancer'},
                'weak': {'医疗', '医院', '医生', '健康', 'medical', 'hospital'}
            },
            '法治建设': {
                'strong': {'宪法', '民法典', '反垄断', '知识产权', '最高法', '立案', 'constitution', 'civil code'},
                'weak': {'法律', '法规', '司法', '执法', 'law', 'legal'}
            },
            '国防军事': {
                'strong': {'航母', '核弹', '战区', '演习', '实弹', '歼-20', 'missile', 'nuclear', 'carrier'},
                'weak': {'军队', '国防', '武器', '部队', 'military', 'defense'}
            },
            '三农问题': {
                'strong': {'乡村振兴', '脱贫', '耕地', '农产品', '种子', 'revitalization', 'poverty'},
                'weak': {'农业', '农村', '农民', '粮食', 'agriculture', 'rural'}
            },
            '房产楼市': {
                'strong': {'保交楼', '房贷', '公积金', '烂尾', '限购', 'mortgage', 'housing'},
                'weak': {'房地产', '房价', '物业', '租房', 'real estate'}
            },
            '职场就业': {
                'strong': {'裁员', '996', '内卷', '大厂', '年终奖', 'layoff', 'burnout'},
                'weak': {'招聘', '薪资', '职业', '简历', 'recruitment'}
            },
            '交通出行': {
                'strong': {'高铁', '新能源车', '自动驾驶', '春运', 'high-speed rail', 'ev'},
                'weak': {'交通', '铁路', '航班', '地铁', 'transport'}
            },
            '灾害事故': {
                'strong': {'地震', '台风', '坍塌', '坠机', '泥石流', 'earthquake', 'typhoon'},
                'weak': {'灾害', '事故', '救援', '伤亡', 'disaster', 'accident'}
            },
            '文体娱乐': {
                'strong': {'奥运会', '世界杯', '票房', '影帝', '格莱美', '奥斯卡', '首映', '夺冠', '棋圣', '围棋',
                           '锦标赛', 'olympic', 'champion', 'chess', 'go game'},
                'weak': {'电影', '音乐', '比赛', '明星', '对弈', '棋手', 'movie', 'game'}
            }
        }
        self.sentiment_dict = {}
        self.sentiment_dict.update(self.load_dict("en_pos.txt", 1.5))
        self.sentiment_dict.update(self.load_dict("zh_pos.txt", 1.5))
        neg_en = self.load_dict("en_neg.txt", 1.5)
        neg_zh = self.load_dict("zh_neg.txt", 1.5)
        for w, s in {**neg_en, **neg_zh}.items(): self.sentiment_dict[w] = -abs(s)
        self.domain_rules = {
            '灾害事故': {'neg_whitelist': {'伤亡', '遇难', '失联', '摧毁', '死亡', 'death', 'killed'}},
            '国防军事': {'pos_keywords': {'演习', '试射', '列装', '突破', '成功', 'success', 'drill'}},
            '医疗健康': {'neg_whitelist': {'死亡', '重症', '无效', '恶化', 'death', 'fail'}}
        }
        self.tragic_events = {'病逝', '逝世', '去世', '讣告', '遇难', '身亡', '牺牲', 'passed away', 'died', 'obituary','killed'}
    def detect_topic(self, text, filename):
        scores = {k: 0 for k in self.topic_ontology}
        text_lower = text.lower()
        words = set(jieba.lcut(text_lower, cut_all=False))
        filename_lower = filename.lower()

        for topic, keywords in self.topic_ontology.items():
            strong_keys = keywords['strong']
            weak_keys = keywords['weak']
            strong_hits = len(words.intersection(strong_keys))
            weak_hits = len(words.intersection(weak_keys))
            title_hits = 0
            for key in strong_keys:
                if key in filename_lower: title_hits += 5
            for key in weak_keys:
                if key in filename_lower: title_hits += 2
            scores[topic] = (strong_hits * 3) + weak_hits + title_hits

        best_topic = max(scores, key=scores.get)
        if scores[best_topic] == 0:
            return '综合其他'
        return best_topic

    def calculate_semantic_score(self, sentence, topic):
        words = jieba.lcut(sentence.lower())
        dict_score = 0
        for i, word in enumerate(words):
            if word in self.sentiment_dict:
                base_score = self.sentiment_dict[word]
                modifier = 1.0
                window = words[max(0, i - 2):i]
                for prev in window:
                    if prev in self.negation_words: modifier *= -1.0
                    if prev in self.degree_words: modifier *= 1.8
                dict_score += (base_score * modifier)

        dict_score = max(min(dict_score, 3.0), -3.0)

        try:
            res = self.pipeline(sentence)[0]
            model_score = res.get('score', 0)
            if res['label'] == 'negative': model_score = -model_score
        except:
            model_score = 0

        if topic in ['灾害事故', '医疗健康']:
            fatal = self.domain_rules.get(topic, {}).get('neg_whitelist', set())
            if not any(w in fatal for w in words):
                model_score = max(0, model_score)
                dict_score = max(0, dict_score)

        if topic == '国防军事':
            pos_keys = self.domain_rules['国防军事']['pos_keywords']
            if any(w in sentence.lower() for w in pos_keys):
                model_score = max(0, model_score)

        if dict_score != 0:
            final_score = (model_score * 0.4) + (dict_score * 0.6)  # 增加词典权重
        else:
            final_score = model_score

        return max(min(final_score, 1.0), -1.0)

    def batch_calculate_semantic_scores(self, sentences, topic, batch_size=32):
        """
        批量计算句子情感分数（优化版）
        
        Args:
            sentences: 句子列表
            topic: 主题
            batch_size: 批处理大小
            
        Returns:
            list: 情感分数列表
        """
        if not sentences:
            return []
        
        # 批量模型推理
        model_scores = []
        try:
            # 分批处理，避免内存溢出
            for i in range(0, len(sentences), batch_size):
                batch = sentences[i:i + batch_size]
                # 过滤过长的句子
                valid_batch = [s[:512] if len(s) > 512 else s for s in batch]
                results = self.pipeline(valid_batch)
                for res in results:
                    score = res.get('score', 0)
                    if res['label'] == 'negative':
                        score = -score
                    model_scores.append(score)
        except Exception as e:
            model_scores = [0] * len(sentences)
        
        # 批量计算词典分数
        dict_scores = []
        for sentence in sentences:
            words = jieba.lcut(sentence.lower())
            dict_score = 0
            for i, word in enumerate(words):
                if word in self.sentiment_dict:
                    base_score = self.sentiment_dict[word]
                    modifier = 1.0
                    window = words[max(0, i - 2):i]
                    for prev in window:
                        if prev in self.negation_words:
                            modifier *= -1.0
                        if prev in self.degree_words:
                            modifier *= 1.8
                    dict_score += (base_score * modifier)
            dict_score = max(min(dict_score, 3.0), -3.0)
            dict_scores.append(dict_score)
        
        # 合并分数
        final_scores = []
        for i, sentence in enumerate(sentences):
            model_score = model_scores[i] if i < len(model_scores) else 0
            dict_score = dict_scores[i] if i < len(dict_scores) else 0
            
            # 应用领域规则
            words = set(jieba.lcut(sentence.lower()))
            if topic in ['灾害事故', '医疗健康']:
                fatal = self.domain_rules.get(topic, {}).get('neg_whitelist', set())
                if not any(w in fatal for w in words):
                    model_score = max(0, model_score)
                    dict_score = max(0, dict_score)
            
            if topic == '国防军事':
                pos_keys = self.domain_rules['国防军事']['pos_keywords']
                if any(w in sentence.lower() for w in pos_keys):
                    model_score = max(0, model_score)
            
            if dict_score != 0:
                final_score = (model_score * 0.4) + (dict_score * 0.6)
            else:
                final_score = model_score
            
            final_scores.append(max(min(final_score, 1.0), -1.0))
        
        return final_scores

    def analyze_article(self, filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            text = f.read()
        filename = os.path.basename(filepath)
        topic = self.detect_topic(text, filename)

        sentences = [s.strip() for s in re.split(r'[。！？；\n.!?]', text) if len(s.strip()) > 5]
        scores = []
        counts = Counter({k: 0 for k in COLOR_PALETTE})

        # --- 丧讯检测 ---
        is_tragic = False
        first_sentence = sentences[0] if sentences else ""
        combined_check = (filename + first_sentence).lower()
        for kw in self.tragic_events:
            if kw in combined_check:
                is_tragic = True
                break

        for i, s in enumerate(sentences):
            pos_weight = 1.2 if (i < 3 or i > len(sentences) - 3) else 1.0
            raw_score = self.calculate_semantic_score(s, topic)
            weighted_score = raw_score * pos_weight

            # 丧讯文章：大幅压制正面句子得分
            if is_tragic:
                if weighted_score > 0:
                    weighted_score *= 0.1
                else:
                    weighted_score *= 1.5
                weighted_score -= 0.3  # 全局扣分

            final_sent_score = max(min(weighted_score, 1.0), -1.0)
            scores.append(final_sent_score)

            if final_sent_score >= 0.4:
                label = 'Strong Positive'
            elif final_sent_score >= 0.1:
                label = 'Leaning Positive'
            elif final_sent_score > -0.1:
                label = 'Neutral'
            elif final_sent_score > -0.4:
                label = 'Leaning Negative'
            else:
                label = 'Strong Negative'
            counts[label] += 1

        avg = np.mean(scores) if scores else 0

        # 根据平均分定性，而不是根据句子投票
        # 这样 -0.6 就会稳稳地被判为 Strong Negative
        if avg >= 0.4:
            dom_label = 'Strong Positive'
        elif avg >= 0.1:
            dom_label = 'Leaning Positive'
        elif avg > -0.1:
            dom_label = 'Neutral'
        elif avg > -0.4:
            dom_label = 'Leaning Negative'
        else:
            dom_label = 'Strong Negative'
        # 丧讯特判：强制锁定
        if is_tragic:
            dom_label = 'Strong Negative'
            if avg > -0.8: avg = -0.9  # 强制改分
        return {
            'filename': filename,
            'topic': topic,
            'avg_score': avg,
            'dominant_label': dom_label,
            'counts': counts,
            'text_content': text
        }

# ==========================================
# 3. 可视化
# ==========================================

class Visualizer:
    def __init__(self):
        # 使用已配置的中文字体，而不是硬编码 Microsoft YaHei
        current_font = plt.rcParams.get('font.sans-serif', ['DejaVu Sans'])[0]
        sns.set_theme(style="whitegrid", font=current_font)
        self.log = []

    def save_log(self):
        path = os.path.join(OUTPUT_FOLDER, "Chart_Titles.csv")
        pd.DataFrame(self.log).to_csv(path, index=False, encoding='utf-8-sig')

    def draw_pie(self, d):
        plt.figure(figsize=(9, 9))
        labels = [CN_LABELS[k] for k in COLOR_PALETTE]
        sizes = [d['counts'][k] for k in COLOR_PALETTE]
        valid = [(l, s, COLOR_PALETTE[k]) for l, s, k in zip(labels, sizes, COLOR_PALETTE) if s > 0]
        if valid:
            l, s, c = zip(*valid)
            plt.pie(s, labels=l, autopct='%1.1f%%', colors=c, startangle=90,
                    wedgeprops=dict(width=0.4, edgecolor='w'), textprops={'fontsize': 12})
            center_text = f"主题:\n{d['topic']}\n\n得分:\n{d['avg_score']:.2f}"
            plt.text(0, 0, center_text, ha='center', va='center', fontsize=12, fontweight='bold', color='#555')
            self.log.append({'文件': d['filename'], '类型': '饼图', '标题': f"单篇情感成分-{d['filename']}"})
            plt.tight_layout()
            plt.savefig(os.path.join(IMG_DIRS['pie'], f"{d['filename']}_pie.png"))
        plt.close()

    def draw_summary_charts(self, summaries):
        labels = [s['dominant_label'] for s in summaries]
        c = Counter(labels)
        counts = [c[k] for k in COLOR_PALETTE]

        plt.figure(figsize=(10, 6))
        ax = sns.barplot(x=[CN_LABELS[k] for k in COLOR_PALETTE], y=counts, palette=list(COLOR_PALETTE.values()))
        plt.ylabel("文章数量 (篇)", fontsize=12)
        plt.xlabel("情感倾向", fontsize=12)
        plt.grid(axis='y', alpha=0.3)
        for i, v in enumerate(counts):
            if v > 0: ax.text(i, v + 0.1, str(v), ha='center', fontweight='bold')
        self.log.append({'文件': 'GLOBAL', '类型': '柱状图', '标题': '全站文章情感倾向统计'})
        plt.savefig(os.path.join(IMG_DIRS['summary'], "Global_Sentiment_Count.svg"), format='svg',
                    bbox_inches='tight')
        plt.close()

        topics = [s['topic'] for s in summaries]
        t_counts = Counter(topics).most_common(10)
        if t_counts:
            t_names, t_vals = zip(*t_counts)
            plt.figure(figsize=(12, 6))
            ax = sns.barplot(x=list(t_names), y=list(t_vals), palette='viridis')
            plt.ylabel("文章热度 (篇数)", fontsize=12)
            plt.xlabel("主题类别", fontsize=12)
            plt.xticks(rotation=0, fontsize=11)
            for i, v in enumerate(t_vals):
                ax.text(i, v + 0.1, str(v), ha='center', fontsize=11)
            self.log.append({'文件': 'GLOBAL', '类型': '柱状图', '标题': '全站热门主题排行榜TOP10'})
            plt.savefig(os.path.join(IMG_DIRS['summary'], "Global_Hot_Topics.svg"), format='svg',
                        bbox_inches='tight')
            plt.close()

        all_text = " ".join([s['text_content'] for s in summaries])
        stopwords = {
            "的", "了", "在", "是", "和", "也", "就", "都", "而", "及", "与", "这", "那", "有", "为", "之", "等", "对",
            "中", "以",
            "the", "a", "an", "in", "on", "at", "to", "of", "and", "is", "are", "was", "were", "be", "it", "that",
            "this", "for", "with"
        }
        words = [w for w in jieba.lcut(all_text) if len(w) > 1 and w.lower() not in stopwords]

        if words:
            font_path = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
            if not os.path.exists(font_path):
                font_path = "./msyh.ttc" if os.path.exists("./msyh.ttc") else "C:/Windows/Fonts/msyh.ttc"

            if os.path.exists(font_path):
                wc = WordCloud(
                    font_path=font_path, width=1600, height=900,
                    background_color='white', colormap='tab10',
                    max_words=150, random_state=42
                )
                wc.generate(" ".join(words))
                # 直接保存为PNG（快速）
                wc.to_file(os.path.join(IMG_DIRS['summary'], "Global_Hot_Keywords.png"))
                self.log.append({'文件': 'GLOBAL', '类型': '词云', '标题': '全站核心议题词云'})
            else:
                print("[WARN] 未找到中文字体文件，跳过词云生成。")

        scores = [s['avg_score'] for s in summaries]
        plt.figure(figsize=(14, 6))
        plt.plot(scores, marker='o', linewidth=2, color='#455A64', label='单篇得分')
        plt.axhspan(0.4, 1, color=COLOR_PALETTE['Strong Positive'], alpha=0.1, label='积极区间')
        plt.axhspan(-1, -0.4, color=COLOR_PALETTE['Strong Negative'], alpha=0.1, label='消极区间')
        plt.axhline(0, linestyle='--', color='black', alpha=0.5)
        plt.ylabel("情感得分 (负 -> 正)", fontsize=12)
        plt.xlabel("文章发布序列", fontsize=12)
        plt.legend(loc='upper right')
        self.log.append({'文件': 'GLOBAL', '类型': '折线图', '标题': '全站舆论情感演变趋势'})
        plt.savefig(os.path.join(IMG_DIRS['summary'], "Global_Sentiment_Trend.svg"), format='svg',
                    bbox_inches='tight')
        plt.close()


# ==========================================
# 4. 主程序入口
# ==========================================

if __name__ == "__main__":
    if not os.path.exists(os.path.join(DICT_DIR, "zh_pos.txt")):
        print("未找到词典文件，请先运行 build_dictionary.py")
        exit()

    files = [f for f in os.listdir(INPUT_FOLDER) if f.endswith(".txt")]
    files.sort()

    engine = GranularSentimentEngine()
    viz = Visualizer()
    summaries = []

    for file in tqdm(files):
        try:
            res = engine.analyze_article(os.path.join(INPUT_FOLDER, file))
            summaries.append(res)
            # 单篇绘图
            viz.draw_pie(res)
        except Exception as e:
            print(f"处理 {file} 失败: {e}")

    if summaries:
        viz.draw_summary_charts(summaries)
        viz.save_log()

        # 保存详细数据表
        df = pd.DataFrame([{
            '文件名': s['filename'],
            '所属主题': s['topic'],
            '情感倾向': CN_LABELS[s['dominant_label']],
            '情感得分': round(s['avg_score'], 3)
        } for s in summaries])

        csv_path = os.path.join(IMG_DIRS['data'], "Final_Analysis_Report.csv")
        df.to_csv(csv_path, index=False, encoding='utf-8-sig')
        print(f"\n\n热门主题与词云: {IMG_DIRS['summary']}\n数据报表: {csv_path}")