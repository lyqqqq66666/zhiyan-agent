import os
import re
import json
import math
from collections import Counter, defaultdict
from itertools import combinations
from typing import Any, Dict, List, Optional, Set, Tuple

import jieba
import jieba.analyse
import pandas as pd
import networkx as nx
import matplotlib.pyplot as plt

# Louvain 社区发现
try:
    import community.community_louvain as community_louvain
    HAS_LOUVAIN = True
except ImportError:
    HAS_LOUVAIN = False
    print("未检测到 python-louvain 库。可执行: pip install python-louvain")

# ECharts HTML 导出
try:
    from pyecharts import options as opts
    from pyecharts.charts import Graph
    from pyecharts.commons.utils import JsCode
    HAS_PYECHARTS = True
except ImportError:
    HAS_PYECHARTS = False
    print("未检测到 pyecharts 库。若需要导出 HTML，可执行: pip install pyecharts")

# 英文 TF-IDF
try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False
    print("未检测到 scikit-learn。若需要增强英文关键词提取，可执行: pip install scikit-learn")

plt.rcParams["font.sans-serif"] = ["SimHei", "Arial Unicode MS", "Microsoft YaHei", "Heiti TC"]
plt.rcParams["axes.unicode_minus"] = False


class SemanticNetworkEngine:
    """
    新闻语料语义共现网络分析引擎（中英分离显示 + 社区主题版）

    设计目标：
    1. 中文显示中文，英文显示英文，不互相转化
    2. 社区自动生成主题名
    3. 关键词尽量细致，压制过宽泛词
    4. 无强关联社区不强行绑在一起
    """

    VALID_MODES = {"balanced", "showcase", "extended"}
    VALID_DOMAINS = {"general", "politics", "economy", "culture", "international", "mixed"}

    def __init__(
        self,
        article_dir: Optional[str] = None,
        articles: Optional[List[Dict[str, Any]]] = None,
        language: str = "auto",
        min_word_len: int = 2,
        stopwords_dir: Optional[str] = None,
        user_dict_dir: Optional[str] = None,
        keep_alnum: bool = True,
    ):
        self.article_dir = os.path.abspath(article_dir) if article_dir else None
        self.articles = articles  # 直接传入文章列表
        self.language = language
        self.min_word_len = max(1, int(min_word_len))
        self.keep_alnum = bool(keep_alnum)

        self.package_dir = os.path.dirname(os.path.abspath(__file__))
        self.project_root = os.path.dirname(self.package_dir)

        self.stopwords_dir = os.path.abspath(
            stopwords_dir if stopwords_dir else os.path.join(self.project_root, "resources", "stopwords")
        )
        self.user_dict_dir = os.path.abspath(
            user_dict_dir if user_dict_dir else os.path.join(self.project_root, "resources", "user_dict")
        )

        self.stopwords = self._load_stopwords()
        self.en_stopwords = self._load_english_stopwords()
        self.blacklist_words = self._load_blacklist_words()
        self.priority_keywords = self._load_priority_keywords()
        self.domain_features = self._load_domain_features()
        self.en_phrase_dict = self._load_english_phrase_dict()

        self._load_common_user_dict()

        # 必须在 _load_articles() 之前初始化，因为 _load_articles 会写入这些属性
        self.article_title_map = {}
        self.article_text_map = {}

        self.detected_domain = "general"
        self.df = self._load_articles()
        self._auto_detect_domain()
        self._load_detected_domain_dict()

        self.G = nx.Graph()
        self.top_words = set()
        self.partition = None
        self.community_topics = {}
        self.last_metrics = pd.DataFrame()
        self.last_payload = None
        self.node_article_map = defaultdict(set)
        self.node_article_freq_map = defaultdict(dict)

    # ====================================================
    # 基础工具
    # ====================================================
    def _ensure_parent_dir(self, path: str) -> None:
        out_dir = os.path.dirname(path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

    def _read_word_file(self, path: str) -> Set[str]:
        words = set()
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    for line in f:
                        word = line.strip()
                        if word and not word.startswith("#"):
                            words.add(word)
            except Exception as e:
                print(f"读取词表失败 {path}: {e}")
        return words


    def _extract_article_title(self, file_name: str, text: str) -> str:
        candidates = [line.strip() for line in str(text).splitlines() if line.strip()]
        for line in candidates[:5]:
            clean_line = re.sub(r"\s+", " ", line)
            if 4 <= len(clean_line) <= 80:
                return clean_line
        return os.path.splitext(file_name)[0]

    def _sanitize_article_label(self, value: str, max_len: int = 60) -> str:
        value = re.sub(r"\s+", " ", str(value or "")).strip()
        if len(value) <= max_len:
            return value
        return value[: max_len - 3] + "..."

    def _validate_mode(self, mode: str) -> str:
        return mode if mode in self.VALID_MODES else "balanced"

    def _has_chinese(self, text: str) -> bool:
        return bool(re.search(r"[\u4e00-\u9fa5]", text))

    def _is_english_word(self, word: str) -> bool:
        return bool(re.fullmatch(r"[a-zA-Z][a-zA-Z\-\s\.]{1,}", word))

    # ====================================================
    # 资源加载
    # ====================================================
    def _load_stopwords(self) -> Set[str]:
        fallback = {"的", "了", "在", "是", "和", "与", "及", "对", "将", "把", "被"}
        stopwords = set(fallback)

        for name in ["stopwords_base.txt", "stopwords_news.txt"]:
            stopwords |= self._read_word_file(os.path.join(self.stopwords_dir, name))

        return stopwords

    def _load_english_stopwords(self) -> Set[str]:
        return self._read_word_file(os.path.join(self.stopwords_dir, "stopwords_en.txt"))

    def _load_blacklist_words(self) -> Set[str]:
        zh_words = self._read_word_file(os.path.join(self.stopwords_dir, "stopwords_blacklist.txt"))
        en_words = self._read_word_file(os.path.join(self.stopwords_dir, "stopwords_blacklist_en.txt"))
        return zh_words | en_words

    def _load_priority_keywords(self) -> Set[str]:
        zh_words = self._read_word_file(os.path.join(self.user_dict_dir, "priority_keywords.txt"))
        en_words = self._read_word_file(os.path.join(self.user_dict_dir, "priority_keywords_en.txt"))
        return zh_words | en_words

    def _load_domain_features(self) -> Dict[str, Set[str]]:
        feature_map = {
            "politics": "user_dict_politics.txt",
            "economy": "user_dict_economy.txt",
            "culture": "user_dict_culture.txt",
            "international": "user_dict_international.txt",
        }
        result = {}
        for domain, filename in feature_map.items():
            result[domain] = self._read_word_file(os.path.join(self.user_dict_dir, filename))
        return result

    def _load_english_phrase_dict(self) -> Set[str]:
        """
        从英文优先词和领域词里抽取英文多词短语，优先整体提取。
        """
        phrases = set()

        for word in self.priority_keywords:
            if self._is_english_word(word) and " " in word.strip():
                phrases.add(word.lower().strip())

        for domain_words in self.domain_features.values():
            for word in domain_words:
                if self._is_english_word(word) and " " in word.strip():
                    phrases.add(word.lower().strip())

        return phrases

    def _load_common_user_dict(self) -> None:
        common_dict = os.path.join(self.user_dict_dir, "user_dict_news.txt")
        if os.path.exists(common_dict):
            try:
                jieba.load_userdict(common_dict)
                print(f"已加载公共用户词典: {common_dict}")
            except Exception as e:
                print(f"公共用户词典加载失败: {e}")

    def _load_detected_domain_dict(self) -> None:
        domain_map = {
            "politics": "user_dict_politics.txt",
            "economy": "user_dict_economy.txt",
            "culture": "user_dict_culture.txt",
            "international": "user_dict_international.txt",
        }
        filename = domain_map.get(self.detected_domain)
        if filename:
            path = os.path.join(self.user_dict_dir, filename)
            if os.path.exists(path):
                try:
                    jieba.load_userdict(path)
                    print(f"已按自适应领域加载词典: {path}")
                except Exception as e:
                    print(f"自适应领域词典加载失败: {e}")


    def _load_articles(self) -> pd.DataFrame:
        # 如果直接传入了文章列表（如从数据库查询结果），直接转换为DataFrame
        if self.articles:
            files, titles, texts = [], [], []
            for article in self.articles:
                article_id = article.get("id", "")
                title = article.get("title", "")
                content = article.get("content", "")
                if content:
                    files.append(str(article_id))
                    titles.append(title)
                    texts.append(content)
                    self.article_title_map[str(article_id)] = title
                    self.article_text_map[str(article_id)] = content
            print(f"从传入列表读取文章 {len(texts)} 篇")
            return pd.DataFrame({"file": files, "title": titles, "text": texts})

        # 如果没有article_dir，返回空DataFrame
        if not self.article_dir:
            print("❌ 未指定文章目录且未传入文章列表")
            return pd.DataFrame(columns=["file", "title", "text"])

        if not os.path.exists(self.article_dir):
            print(f"❌ 数据目录不存在: {self.article_dir}")
            return pd.DataFrame(columns=["file", "title", "text"])

        files, titles, texts = [], [], []
        for file in sorted(os.listdir(self.article_dir)):
            if file.lower().endswith(".txt"):
                path = os.path.join(self.article_dir, file)
                try:
                    with open(path, encoding="utf-8") as f:
                        text = f.read().strip()
                    if text:
                        title = self._extract_article_title(file, text)
                        files.append(file)
                        titles.append(title)
                        texts.append(text)
                        self.article_title_map[file] = title
                        self.article_text_map[file] = text
                except Exception as e:
                    print(f"跳过文件 {file}: {e}")

        print(f"成功读取文本 {len(texts)} 篇")
        return pd.DataFrame({"file": files, "title": titles, "text": texts})

    # ====================================================
    # 文本处理
    # ====================================================
    # 文本处理
    # ====================================================
    def _clean_text(self, text: str) -> str:
        if not isinstance(text, str):
            return ""
        if self.keep_alnum:
            text = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9\-\.\s]+", " ", text)
        else:
            text = re.sub(r"[^\u4e00-\u9fa5]+", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    def _split_sentences(self, text: str) -> List[str]:
        if not isinstance(text, str):
            return []
        text = re.sub(r"[\r\n]+", " ", text)
        sentences = re.split(r"(?<=[。！？；!?;])|(?<=[\.!?])\s+(?=[A-Z\"'])", text)
        return [s.strip() for s in sentences if s.strip()]

    def _detect_text_language(self, text: str) -> str:
        if not isinstance(text, str) or not text.strip():
            return "unknown"

        chinese_chars = len(re.findall(r"[\u4e00-\u9fa5]", text))
        english_chars = len(re.findall(r"[A-Za-z]", text))

        if chinese_chars > english_chars * 0.8:
            return "zh"
        elif english_chars > chinese_chars * 0.8:
            return "en"
        else:
            return "mixed"

    def _is_valid_word(self, word: str) -> bool:
        if not word:
            return False
        if len(word) < self.min_word_len:
            return False
        if word in self.stopwords:
            return False
        if word.lower() in self.en_stopwords:
            return False
        if re.fullmatch(r"\d+", word):
            return False
        return True

    def _normalize_word(self, word: str) -> str:
        """
        只做同语言内部轻归一化，不做中英互转。
        """
        if not word:
            return word

        word_strip = word.strip()
        word_lower = word_strip.lower()

        mapping = {
            # 中文内部
            "新能源车": "新能源汽车",
            "纪检监察工作": "纪检监察",
            "纪检监察机关": "纪检监察",
            "人工智能技术": "人工智能",

            # 英文内部
            "u.s.": "united states",
            "u.s": "united states",
            "us": "united states",
            "ai": "artificial intelligence",
            "donald trump": "trump",
            "american": "america"
        }

        return mapping.get(word_strip, mapping.get(word_lower, word_strip))

    def _lemmatize_english_word(self, word: str) -> str:
        if len(word) <= 3:
            return word
        if word.endswith("ies") and len(word) > 4:
            return word[:-3] + "y"
        if word.endswith("ing") and len(word) > 5:
            return word[:-3]
        if word.endswith("ed") and len(word) > 4:
            return word[:-2]
        if word.endswith("es") and len(word) > 4:
            return word[:-2]
        if word.endswith("s") and len(word) > 3:
            return word[:-1]
        return word



    def _extract_english_phrases(self, text: str) -> List[str]:
        text_lower = text.lower()
        found = []

        for phrase in sorted(self.en_phrase_dict, key=len, reverse=True):
            if phrase in text_lower:
                found.append(self._normalize_word(phrase))

        return found

    def _english_sequence_tokens(self, text: str) -> List[str]:
        raw_words = re.findall(r"[a-zA-Z][a-zA-Z\-']{1,}", text.lower())
        words = []
        for w in raw_words:
            w = self._lemmatize_english_word(w)
            w = self._normalize_word(w)
            if len(w) < self.min_word_len:
                continue
            if w.lower() in self.en_stopwords:
                continue
            if w in self.stopwords:
                continue
            words.append(w)
        return words

    def _is_meaningful_english_phrase(self, parts: List[str]) -> bool:
        if not parts or len(parts) < 2:
            return False
        if any((p.lower() in self.en_stopwords) for p in parts):
            return False
        if all(len(p) <= 3 for p in parts):
            return False
        return True

    def _extract_dynamic_english_phrases(self, words: List[str]) -> List[str]:
        phrases = []
        n_words = len(words)
        for n in (3, 2):
            for i in range(n_words - n + 1):
                parts = words[i:i+n]
                if not self._is_meaningful_english_phrase(parts):
                    continue
                phrase = " ".join(parts).strip()
                if len(phrase) < max(self.min_word_len, 5):
                    continue
                phrases.append(self._normalize_word(phrase))
        return phrases

    def _extract_english_candidates(self, text: str) -> Counter:
        words = self._english_sequence_tokens(text)
        counter = Counter(words)
        for phrase in self._extract_english_phrases(text):
            counter[phrase] += 2.6
        for phrase in self._extract_dynamic_english_phrases(words):
            counter[phrase] += 2.1
        return counter

    def _tokenize_english(self, text: str) -> List[str]:
        words = self._english_sequence_tokens(text)
        phrase_counter = self._extract_english_candidates(text)
        result = list(words)
        for phrase, score in phrase_counter.items():
            if " " in phrase and score >= 2:
                result.extend([phrase] * max(1, int(round(score / 2.0))))
        return result

    def _tokenize(self, text: str) -> List[str]:
        lang = self._detect_text_language(text)
        clean_text = self._clean_text(text)

        if lang == "zh":
            words = []
            for w in jieba.cut(clean_text):
                w = self._normalize_word(w.strip())
                if self._is_valid_word(w):
                    words.append(w)
            return words

        elif lang == "en":
            return self._tokenize_english(clean_text)

        else:
            zh_words = []
            for w in jieba.cut(clean_text):
                w = self._normalize_word(w.strip())
                if self._is_valid_word(w):
                    zh_words.append(w)

            en_words = self._tokenize_english(clean_text)
            return zh_words + en_words

    # ====================================================
    # 自适应领域识别
    # ====================================================
    def _auto_detect_domain(self) -> None:
        if self.df.empty:
            self.detected_domain = "general"
            return

        full_tokens = []
        for text in self.df["text"].astype(str):
            full_tokens.extend(self._tokenize(text))

        token_counter = Counter(full_tokens)

        scores = {}
        for domain, features in self.domain_features.items():
            score = 0
            for word in features:
                score += token_counter.get(self._normalize_word(word), 0)
            scores[domain] = score

        if not scores or max(scores.values()) == 0:
            self.detected_domain = "general"
            print("未识别到明显领域特征，使用 general")
            return

        sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        best_domain, best_score = sorted_scores[0]
        second_score = sorted_scores[1][1] if len(sorted_scores) > 1 else 0

        if best_score > 0 and second_score > 0 and best_score / max(second_score, 1) < 1.3:
            self.detected_domain = "mixed"
        else:
            self.detected_domain = best_domain

        print(f"自适应识别领域: {self.detected_domain}，得分: {scores}")

    # ====================================================
    # 模式参数
    # ====================================================
    def _get_mode_params(self, mode: str = "balanced") -> Dict[str, float]:
        mode = self._validate_mode(mode)
        presets = {
            "balanced": {
                "top_k_doc": 18,
                "min_doc_freq": 1,
                "max_doc_freq_ratio": 0.85,
                "min_edge_weight": 1,
                "window_size": 3,
                "plot_max_labels": 18,
                "core_top_n": 48,
                "core_min_degree": 1,
                "core_min_edge_weight": 1,
                "display_keep_ratio": 0.55,
                "display_min_freq": 2,
                "display_min_degree": 2,
                "edge_top_k": 3,
                "bridge_quantile": 0.85,
            },
            "showcase": {
                "top_k_doc": 15,
                "min_doc_freq": 2,
                "max_doc_freq_ratio": 0.70,
                "min_edge_weight": 2,
                "window_size": 3,
                "plot_max_labels": 12,
                "core_top_n": 32,
                "core_min_degree": 2,
                "core_min_edge_weight": 2,
                "display_keep_ratio": 0.50,
                "display_min_freq": 2,
                "display_min_degree": 2,
                "edge_top_k": 3,
                "bridge_quantile": 0.90,
            },
            "extended": {
                "top_k_doc": 22,
                "min_doc_freq": 1,
                "max_doc_freq_ratio": 0.92,
                "min_edge_weight": 1,
                "window_size": 4,
                "plot_max_labels": 20,
                "core_top_n": 70,
                "core_min_degree": 1,
                "core_min_edge_weight": 1,
                "display_keep_ratio": 0.65,
                "display_min_freq": 1,
                "display_min_degree": 1,
                "edge_top_k": 4,
                "bridge_quantile": 0.80,
            },
        }
        return presets[mode]

    # ====================================================
    # 英文关键词提取
    # ====================================================


    def _extract_english_keywords(self, text: str, top_k: int = 15) -> List[Tuple[str, float]]:
        candidate_counter = self._extract_english_candidates(text)
        if not candidate_counter:
            return []

        if HAS_SKLEARN:
            try:
                expanded_tokens = []
                for word, score in candidate_counter.items():
                    expanded_tokens.extend([word] * max(1, int(round(score))))
                joined_text = " ".join(expanded_tokens)
                vectorizer = TfidfVectorizer(
                    stop_words=list(self.en_stopwords),
                    ngram_range=(1, 3),
                    max_features=max(top_k * 6, 80),
                    token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z\-]{1,}\b",
                )
                X = vectorizer.fit_transform([joined_text])
                scores = X.toarray()[0]
                words = vectorizer.get_feature_names_out()
                pairs = []
                for w, s in zip(words, scores):
                    norm_w = self._normalize_word(w)
                    boost = 1.35 if " " in norm_w else 1.0
                    if norm_w in self.priority_keywords:
                        boost *= 1.20
                    pairs.append((norm_w, float(s) * boost))
                pairs.sort(key=lambda x: x[1], reverse=True)
                return pairs[:top_k]
            except Exception:
                pass

        pairs = []
        for word, score in candidate_counter.items():
            norm_w = self._normalize_word(word)
            boost = 1.35 if " " in norm_w else 1.0
            if norm_w in self.priority_keywords:
                boost *= 1.20
            pairs.append((norm_w, float(score) * boost))
        pairs.sort(key=lambda x: x[1], reverse=True)
        return pairs[:top_k]

    # ====================================================
    # 关键词提取
    # ====================================================
    # 关键词提取
    # ====================================================
    def extract_keywords(
        self,
        mode: str = "balanced",
        allow_pos: Optional[Tuple[str, ...]] = None,
        top_k_doc: Optional[int] = None,
        min_doc_freq: Optional[int] = None,
        max_doc_freq_ratio: Optional[float] = None,
    ) -> Set[str]:
        if self.df.empty:
            print("没有可用文本，无法提取关键词")
            self.top_words = set()
            return set()

        params = self._get_mode_params(mode)
        top_k_doc = params["top_k_doc"] if top_k_doc is None else int(top_k_doc)
        min_doc_freq = params["min_doc_freq"] if min_doc_freq is None else int(min_doc_freq)
        max_doc_freq_ratio = params["max_doc_freq_ratio"] if max_doc_freq_ratio is None else float(max_doc_freq_ratio)

        if allow_pos is None:
            allow_pos = ("n", "nr", "ns", "nt", "nz", "vn")

        doc_occurrence = Counter()
        total_tfidf = Counter()
        total_textrank = Counter()

        for text in self.df["text"].astype(str):
            clean_text = self._clean_text(text)
            if not clean_text:
                continue

            lang = self._detect_text_language(clean_text)
            merged_words = set()

            if lang == "zh":
                try:
                    tfidf_tags = jieba.analyse.extract_tags(
                        clean_text, topK=top_k_doc, withWeight=True, allowPOS=allow_pos
                    )
                except Exception:
                    tfidf_tags = []

                try:
                    textrank_tags = jieba.analyse.textrank(
                        clean_text, topK=top_k_doc, withWeight=True, allowPOS=allow_pos
                    )
                except Exception:
                    textrank_tags = []

                for word, score in tfidf_tags:
                    word = self._normalize_word(word)
                    if self._is_valid_word(word):
                        total_tfidf[word] += float(score)
                        merged_words.add(word)

                for word, score in textrank_tags:
                    word = self._normalize_word(word)
                    if self._is_valid_word(word):
                        total_textrank[word] += float(score)
                        merged_words.add(word)

            elif lang == "en":
                en_tags = self._extract_english_keywords(clean_text, top_k=top_k_doc)

                for word, score in en_tags:
                    word = self._normalize_word(word)
                    if self._is_valid_word(word) or word in self.priority_keywords:
                        total_tfidf[word] += float(score)
                        merged_words.add(word)

            else:
                try:
                    tfidf_tags = jieba.analyse.extract_tags(
                        clean_text, topK=top_k_doc, withWeight=True, allowPOS=allow_pos
                    )
                except Exception:
                    tfidf_tags = []

                try:
                    textrank_tags = jieba.analyse.textrank(
                        clean_text, topK=top_k_doc, withWeight=True, allowPOS=allow_pos
                    )
                except Exception:
                    textrank_tags = []

                en_tags = self._extract_english_keywords(clean_text, top_k=top_k_doc)

                for word, score in tfidf_tags:
                    word = self._normalize_word(word)
                    if self._is_valid_word(word):
                        total_tfidf[word] += float(score)
                        merged_words.add(word)

                for word, score in textrank_tags:
                    word = self._normalize_word(word)
                    if self._is_valid_word(word):
                        total_textrank[word] += float(score)
                        merged_words.add(word)

                for word, score in en_tags:
                    word = self._normalize_word(word)
                    if self._is_valid_word(word) or word in self.priority_keywords:
                        total_tfidf[word] += float(score)
                        merged_words.add(word)

            for pw in self.priority_keywords:
                if pw.lower() in clean_text.lower():
                    merged_words.add(self._normalize_word(pw))

            doc_occurrence.update(merged_words)

        doc_count = max(len(self.df), 1)
        final_scores = {}
        candidate_words = set(total_tfidf) | set(total_textrank) | self.priority_keywords

        for word in candidate_words:
            freq = doc_occurrence.get(word, 0)

            if word not in self.priority_keywords:
                if freq < min_doc_freq:
                    continue
                if freq / doc_count > max_doc_freq_ratio:
                    continue

            tfidf_score = total_tfidf.get(word, 0.0)
            textrank_score = total_textrank.get(word, 0.0)

            score = 0.65 * tfidf_score + 0.35 * textrank_score
            score *= (1 + math.log1p(freq))

            # 宽泛词惩罚
            coverage = freq / doc_count if doc_count else 0.0
            if word not in self.priority_keywords:
                if coverage >= 0.7:
                    score *= 0.35
                elif coverage >= 0.5:
                    score *= 0.55

            # 黑名单惩罚
            if word in self.blacklist_words or word.lower() in self.blacklist_words:
                score *= 0.30

            # 偏好更细的词：更长、非纯模板词
            if self._has_chinese(word):
                if len(word) >= 4:
                    score *= 1.15
            else:
                if " " in word:
                    score *= 1.20
                elif len(word) >= 8:
                    score *= 1.10

            if word in self.priority_keywords:
                score = max(score, 3.0) * 1.35

            final_scores[word] = score

        ranked_words = sorted(final_scores, key=final_scores.get, reverse=True)
        self.top_words = set(ranked_words)

        print(
            f"关键词提取完成：候选 {len(final_scores)} 个，"
            f"保留 {len(self.top_words)} 个，自适应领域={self.detected_domain}"
        )
        return self.top_words

    # ====================================================
    # 构图
    # ====================================================
    def build_network(
        self,
        mode: str = "balanced",
        min_edge_weight: Optional[float] = None,
        window_size: Optional[int] = None,
    ) -> str:
        self.G.clear()

        if self.df.empty:
            return "没有文本数据，网络构建失败"

        if not self.top_words:
            raise ValueError("请先执行 extract_keywords() 提取关键词，再构建网络")

        params = self._get_mode_params(mode)
        min_edge_weight = params["min_edge_weight"] if min_edge_weight is None else float(min_edge_weight)
        window_size = params["window_size"] if window_size is None else int(window_size)

        edge_counts = Counter()
        node_counts = Counter()
        self.node_article_map = defaultdict(set)
        self.node_article_freq_map = defaultdict(dict)

        for _, row in self.df.iterrows():
            article_file = row.get("file", "")
            text = str(row.get("text", ""))
            sentences = self._split_sentences(text)

            # 句子级共现
            for sent in sentences:
                words = [w for w in self._tokenize(sent) if w in self.top_words]

                dedup_words = []
                seen = set()
                for w in words:
                    if w not in seen:
                        dedup_words.append(w)
                        seen.add(w)

                for w in dedup_words:
                    node_counts[w] += 1
                    if article_file:
                        self.node_article_map[w].add(article_file)

                if len(dedup_words) >= 2:
                    dedup_words = dedup_words[:6]

                    for u, v in combinations(sorted(dedup_words), 2):
                        weight = 1.0

                        if u in self.blacklist_words or v in self.blacklist_words:
                            weight *= 0.55
                        if u in self.priority_keywords or v in self.priority_keywords:
                            weight *= 1.25

                        edge_counts[(u, v)] += weight

            # 窗口补充共现（更弱）
            words_all = [w for w in self._tokenize(text) if w in self.top_words]
            article_word_counts = Counter(words_all)
            for w, freq in article_word_counts.items():
                if article_file:
                    self.node_article_map[w].add(article_file)
                    self.node_article_freq_map[w][article_file] = int(freq)
            for i in range(len(words_all)):
                for j in range(i + 1, min(i + 1 + window_size, len(words_all))):
                    u, v = words_all[i], words_all[j]
                    if u == v:
                        continue

                    edge = tuple(sorted((u, v)))
                    weight = 0.18

                    if u in self.blacklist_words or v in self.blacklist_words:
                        weight *= 0.55
                    if u in self.priority_keywords or v in self.priority_keywords:
                        weight *= 1.10

                    edge_counts[edge] += weight

        for node, count in node_counts.items():
            self.G.add_node(node, frequency=count)

        for (u, v), w in edge_counts.items():
            if w >= min_edge_weight:
                self.G.add_edge(u, v, weight=round(float(w), 3))

        for word in self.top_words:
            if word not in self.G and word in self.priority_keywords:
                self.G.add_node(word, frequency=1)

        return f"网络构建完成：{self.G.number_of_nodes()} 节点, {self.G.number_of_edges()} 边"

    # ====================================================
    # 指标
    # ====================================================
    def calculate_metrics(self, approx_threshold: int = 250, approx_k: int = 60) -> pd.DataFrame:
        if self.G.number_of_nodes() == 0:
            print("当前网络为空，无法计算指标")
            self.last_metrics = pd.DataFrame()
            return self.last_metrics

        degree = nx.degree_centrality(self.G)
        closeness = nx.closeness_centrality(self.G)

        try:
            if self.G.number_of_nodes() > approx_threshold:
                betweenness = nx.betweenness_centrality(
                    self.G,
                    k=min(approx_k, self.G.number_of_nodes()),
                    seed=42,
                    weight="weight",
                )
            else:
                betweenness = nx.betweenness_centrality(self.G, weight="weight")
        except Exception as e:
            print(f"中介中心性计算失败，降级为 0: {e}")
            betweenness = {n: 0 for n in self.G.nodes()}

        try:
            pagerank = nx.pagerank(self.G, weight="weight")
        except Exception as e:
            print(f"PageRank 计算失败，降级为度数比例: {e}")
            total_degree = sum(dict(self.G.degree()).values()) or 1
            pagerank = {n: self.G.degree(n) / total_degree for n in self.G.nodes()}

        frequency = {n: self.G.nodes[n].get("frequency", 0) for n in self.G.nodes()}

        df = pd.DataFrame({
            "degree": pd.Series(degree),
            "betweenness": pd.Series(betweenness),
            "closeness": pd.Series(closeness),
            "pagerank": pd.Series(pagerank),
            "raw_degree": pd.Series(dict(self.G.degree())),
            "frequency": pd.Series(frequency),
        })

        self.partition = None
        if HAS_LOUVAIN and self.G.number_of_edges() > 0:
            try:
                self.partition = community_louvain.best_partition(self.G, weight="weight")
                df["community_group"] = pd.Series(self.partition)
            except Exception as e:
                print(f"Louvain 社区发现失败: {e}")

        self.last_metrics = df.sort_values(by=["pagerank", "degree"], ascending=False)
        self.community_topics = self._build_community_topics()
        return self.last_metrics

    # ====================================================
    # 社区主题命名
    # ====================================================


    def _build_community_topics(self) -> Dict[int, str]:
        if self.last_metrics.empty or "community_group" not in self.last_metrics.columns:
            return {}
        topics = {}
        total_docs = max(len(self.df), 1)
        for cid, group_df in self.last_metrics.groupby("community_group"):
            candidates = []
            for word, row in group_df.iterrows():
                if word in self.blacklist_words or word.lower() in self.blacklist_words:
                    continue
                support = len(self.node_article_map.get(word, set()))
                coverage = support / total_docs if total_docs else 0.0
                specificity = max(0.15, 1.0 - coverage)
                phrase_boost = 1.18 if (" " in word or len(word) >= 4) else 1.0
                score = (float(row.get("pagerank",0.0))*4.0 + float(row.get("degree",0.0))*1.8 + float(row.get("frequency",0.0))*0.08) * specificity * phrase_boost
                candidates.append((word, score))
            candidates.sort(key=lambda x: x[1], reverse=True)
            refined = [w for w,_ in candidates[:3]]
            if not refined:
                refined = group_df.sort_values(by=["pagerank","degree","frequency"], ascending=False).head(3).index.tolist()
            topics[int(cid)] = " / ".join(refined[:3]) if refined else f"主题簇 {cid}"
        return topics

    # ====================================================
    # 摘要
    # ====================================================
    # 摘要
    # ====================================================
    def get_network_summary(self) -> Dict[str, float]:
        if self.G.number_of_nodes() == 0:
            return {
                "nodes": 0,
                "edges": 0,
                "density": 0,
                "avg_clustering": 0,
                "connected_components": 0,
                "largest_component_size": 0,
                "avg_degree": 0,
                "detected_domain": self.detected_domain,
            }

        degrees = [d for _, d in self.G.degree()]
        largest_component_size = max((len(c) for c in nx.connected_components(self.G)), default=0)

        summary = {
            "nodes": self.G.number_of_nodes(),
            "edges": self.G.number_of_edges(),
            "density": round(nx.density(self.G), 6),
            "avg_clustering": round(nx.average_clustering(self.G), 6) if self.G.number_of_edges() > 0 else 0,
            "connected_components": nx.number_connected_components(self.G),
            "largest_component_size": largest_component_size,
            "avg_degree": round(sum(degrees) / len(degrees), 4) if degrees else 0,
            "detected_domain": self.detected_domain,
        }

        if self.partition:
            try:
                summary["modularity"] = round(
                    community_louvain.modularity(self.partition, self.G, weight="weight"),
                    6,
                )
            except Exception:
                summary["modularity"] = None

        return summary

    def get_community_keywords(self, top_n: int = 5) -> Dict[int, List[str]]:
        if self.last_metrics.empty or "community_group" not in self.last_metrics.columns:
            return {}

        result = defaultdict(list)
        for cid, group_df in self.last_metrics.groupby("community_group"):
            top_words = group_df.sort_values(
                by=["pagerank", "degree", "frequency"],
                ascending=False,
            ).head(top_n).index.tolist()
            result[int(cid)] = top_words
        return dict(result)

    # ====================================================
    # 展示过滤
    # ====================================================
    def _filter_display_nodes(
        self,
        H: nx.Graph,
        keep_ratio: float = 0.55,
        min_freq: int = 2,
        min_degree: int = 2,
    ) -> nx.Graph:
        if H.number_of_nodes() == 0:
            return H

        try:
            pr = nx.pagerank(H, weight="weight")
        except Exception:
            pr = {n: H.degree(n) for n in H.nodes()}

        pr_values = sorted(pr.values(), reverse=True)
        threshold_index = max(0, min(len(pr_values) - 1, int(len(pr_values) * keep_ratio) - 1))
        pr_threshold = pr_values[threshold_index] if pr_values else 0

        keep_nodes = []
        for n in H.nodes():
            freq = H.nodes[n].get("frequency", 0)
            deg = H.degree(n)
            strong_enough = (
                freq >= min_freq
                or deg >= min_degree
                or pr.get(n, 0) >= pr_threshold
                or n in self.priority_keywords
            )
            if strong_enough:
                keep_nodes.append(n)

        if not keep_nodes:
            return H

        H2 = H.subgraph(keep_nodes).copy()

        weak_nodes = []
        for n in H2.nodes():
            if H2.degree(n) == 0:
                weak_nodes.append(n)
            elif H2.degree(n) == 1 and H2.nodes[n].get("frequency", 0) <= 1 and n not in self.priority_keywords:
                weak_nodes.append(n)

        H2.remove_nodes_from(weak_nodes)
        H2.remove_nodes_from(list(nx.isolates(H2)))

        return H2

    def _filter_edges_topk(self, H: nx.Graph, top_k: int = 3) -> nx.Graph:
        if H.number_of_edges() == 0:
            return H

        keep_edges = set()

        for node in H.nodes():
            neighbor_edges = []
            for nbr in H.neighbors(node):
                w = H[node][nbr].get("weight", 1.0)
                edge = tuple(sorted((node, nbr)))
                neighbor_edges.append((edge, w))

            neighbor_edges.sort(key=lambda x: x[1], reverse=True)
            for edge, _ in neighbor_edges[:top_k]:
                keep_edges.add(edge)

        H2 = nx.Graph()
        for n, attrs in H.nodes(data=True):
            H2.add_node(n, **attrs)

        for u, v in keep_edges:
            if H.has_edge(u, v):
                H2.add_edge(u, v, **H[u][v])

        H2.remove_nodes_from(list(nx.isolates(H2)))
        return H2

    def _filter_cross_community_bridges(
        self,
        H: nx.Graph,
        partition: Dict[str, int],
        quantile: float = 0.85,
    ) -> nx.Graph:
        """
        对跨社区边做更严格的筛选，避免不相关社区被弱桥接边强行绑一起。
        """
        if H.number_of_edges() == 0:
            return H

        cross_edges = []
        for u, v, d in H.edges(data=True):
            if partition.get(u) != partition.get(v):
                cross_edges.append((u, v, d.get("weight", 1.0)))

        if not cross_edges:
            return H

        weights = sorted([w for _, _, w in cross_edges])
        idx = min(len(weights) - 1, max(0, int(len(weights) * quantile)))
        threshold = weights[idx]

        remove_edges = []
        for u, v, w in cross_edges:
            if w < threshold:
                remove_edges.append((u, v))

        H2 = H.copy()
        H2.remove_edges_from(remove_edges)
        H2.remove_nodes_from(list(nx.isolates(H2)))

        return H2

    # ====================================================
    # 可视化图准备
    # ====================================================
    def _get_core_subgraph(
        self,
        top_n_nodes: int = 48,
        min_degree: int = 1,
        min_edge_weight: float = 1.0,
    ) -> Optional[nx.Graph]:
        if self.G.number_of_nodes() == 0:
            return None

        H = self.G.copy()

        weak_edges = [
            (u, v) for u, v, d in H.edges(data=True)
            if d.get("weight", 1) < min_edge_weight
        ]
        H.remove_edges_from(weak_edges)
        H.remove_nodes_from(list(nx.isolates(H)))

        if H.number_of_nodes() == 0:
            return None

        try:
            pr = nx.pagerank(H, weight="weight")
        except Exception:
            pr = {n: H.degree(n) for n in H.nodes()}

        ranked_nodes = sorted(pr, key=pr.get, reverse=True)
        selected_nodes = [
            n for n in ranked_nodes
            if H.degree(n) >= min_degree or n in self.priority_keywords
        ][:top_n_nodes]

        if not selected_nodes:
            return None

        core_H = H.subgraph(selected_nodes).copy()
        return core_H

    def _compute_partition_for_graph(self, H: nx.Graph) -> Dict[str, int]:
        if HAS_LOUVAIN and H.number_of_edges() > 0:
            try:
                partition = community_louvain.best_partition(H, weight="weight")
                if len(set(partition.values())) >= 2:
                    return partition
            except Exception:
                pass
        return {n: 0 for n in H.nodes()}

    def _prepare_visual_graph(self, mode: str = "balanced", use_core_graph: bool = True) -> Optional[nx.Graph]:
        if self.G.number_of_nodes() < 2:
            return None

        params = self._get_mode_params(mode)

        if use_core_graph:
            H = self._get_core_subgraph(
                top_n_nodes=params["core_top_n"],
                min_degree=params["core_min_degree"],
                min_edge_weight=params["core_min_edge_weight"],
            )
        else:
            H = self.G.copy()

        if H is None or H.number_of_nodes() < 2:
            return None

        H = self._filter_display_nodes(
            H,
            keep_ratio=params["display_keep_ratio"],
            min_freq=params["display_min_freq"],
            min_degree=params["display_min_degree"],
        )

        if H.number_of_nodes() < 2:
            return None

        H = self._filter_edges_topk(H, top_k=params["edge_top_k"])

        if H.number_of_nodes() < 2:
            return None

        partition = self._compute_partition_for_graph(H)
        H = self._filter_cross_community_bridges(
            H,
            partition=partition,
            quantile=params["bridge_quantile"],
        )

        if H.number_of_nodes() < 2:
            return None

        return H

    # ====================================================
    # 图数据输出
    # ====================================================


    def _build_node_article_meta(self, node: str, limit: int = 8) -> Dict[str, object]:
        freq_map = dict(self.node_article_freq_map.get(node, {}))
        if freq_map:
            ranked = sorted(
                freq_map.items(),
                key=lambda x: (-int(x[1]), self.article_title_map.get(x[0], os.path.splitext(x[0])[0]), x[0]),
            )
            files = [file_name for file_name, _ in ranked]
        else:
            files = sorted(self.node_article_map.get(node, set()))
            ranked = [(file_name, None) for file_name in files]

        items = []
        for file_name, freq in ranked[:limit]:
            items.append({
                "file": file_name,
                "title": self._sanitize_article_label(self.article_title_map.get(file_name, os.path.splitext(file_name)[0]), 70),
                "count": int(freq) if freq is not None else None,
            })
        
        # 提取全量文章 ID 列表
        all_article_ids = []
        for f in files:
            try:
                # 假设文件名是 1.txt 这种格式
                aid = int(os.path.splitext(f)[0])
                all_article_ids.append(aid)
            except:
                continue

        return {
            "article_count": len(files),
            "all_article_ids": all_article_ids,
            "article_files": files[:limit],
            "article_titles": [item["title"] for item in items],
            "articles": items,
            "more_article_count": max(0, len(files)-len(items)),
        }

    def build_graph_payload(self, mode: str = "balanced", use_core_graph: bool = True) -> Optional[Dict]:
        H = self._prepare_visual_graph(mode=mode, use_core_graph=use_core_graph)
        if H is None or H.number_of_nodes() < 2:
            print("网络过小，无法生成图数据")
            return None

        partition = self._compute_partition_for_graph(H)
        params = self._get_mode_params(mode)

        try:
            pagerank = nx.pagerank(H, weight="weight")
        except Exception:
            pagerank = {n: H.degree(n) for n in H.nodes()}

        degree_centrality = nx.degree_centrality(H)

        categories_raw = sorted(set(partition.values()))
        category_map = {c: i for i, c in enumerate(categories_raw)}

        # 社区主题标签
        community_labels = {}
        for cid in categories_raw:
            community_nodes = [n for n in H.nodes() if partition[n] == cid]
            community_nodes = sorted(
                community_nodes,
                key=lambda x: pagerank.get(x, 0),
                reverse=True
            )[:5]

            refined = []
            for w in community_nodes:
                if w in self.blacklist_words or w.lower() in self.blacklist_words:
                    continue
                refined.append(w)

            if not refined:
                refined = community_nodes[:3]

            community_labels[cid] = " / ".join(refined[:3]) if refined else f"主题簇 {cid}"

        # 标签节点：每社区 3 个 + 全局桥接 4 个
        label_nodes = set()
        for cid in categories_raw:
            community_nodes = [n for n in H.nodes() if partition[n] == cid]
            community_nodes = sorted(
                community_nodes,
                key=lambda x: degree_centrality.get(x, 0),
                reverse=True,
            )[:3]
            label_nodes.update(community_nodes)

        global_top = sorted(degree_centrality, key=degree_centrality.get, reverse=True)[:4]
        label_nodes.update(global_top)

        for pw in self.priority_keywords:
            if pw in H and len(label_nodes) < params["plot_max_labels"] + 6:
                label_nodes.add(pw)

        # 删除无意义弱节点
        final_keep = set(label_nodes)
        for n in H.nodes():
            if H.degree(n) >= 2 or n in self.priority_keywords:
                final_keep.add(n)

        H = H.subgraph(final_keep).copy()
        partition = self._compute_partition_for_graph(H)
        categories_raw = sorted(set(partition.values()))
        category_map = {c: i for i, c in enumerate(categories_raw)}

        try:
            pagerank = nx.pagerank(H, weight="weight")
        except Exception:
            pagerank = {n: H.degree(n) for n in H.nodes()}
        degree_centrality = nx.degree_centrality(H)

        community_labels = {}
        for cid in categories_raw:
            community_nodes = [n for n in H.nodes() if partition[n] == cid]
            scored_nodes = []
            for n in community_nodes:
                support = len(self.node_article_map.get(n, set()))
                coverage = support / max(len(self.df), 1)
                specificity = max(0.15, 1.0 - coverage)
                score = pagerank.get(n, 0.0) * 3.5 + degree_centrality.get(n, 0.0) * 1.5
                if " " in n or len(n) >= 4:
                    score *= 1.12
                score *= specificity
                if n in self.blacklist_words or n.lower() in self.blacklist_words:
                    score *= 0.15
                scored_nodes.append((n, score))
            scored_nodes.sort(key=lambda x: x[1], reverse=True)
            refined = [n for n, _ in scored_nodes[:3]]
            community_labels[cid] = " / ".join(refined) if refined else f"主题簇 {cid}"

        pr_values = list(pagerank.values()) or [0]
        pr_min, pr_max = min(pr_values), max(pr_values)

        def scale_node_size(v):
            if pr_max == pr_min:
                return 32
            scaled = 20 + (v - pr_min) / (pr_max - pr_min) * 50
            return round(max(18, min(85, scaled)), 2)

        edge_weights = [H[u][v].get("weight", 1.0) for u, v in H.edges()]
        ew_min = min(edge_weights) if edge_weights else 1.0
        ew_max = max(edge_weights) if edge_weights else 1.0

        def scale_edge_width(w):
            if ew_max == ew_min:
                return 1.4
            scaled = 1.0 + (w - ew_min) / (ew_max - ew_min) * 3.5
            return round(max(1.0, min(5.0, scaled)), 2)

        nodes = []
        for node in H.nodes():
            pr = float(pagerank.get(node, 0.0))
            deg = int(H.degree(node))
            freq = int(H.nodes[node].get("frequency", 0))
            comm = int(partition.get(node, 0))

            nodes.append({
                "name": node,
                "symbolSize": scale_node_size(pr),
                "value": round(pr, 6),
                "category": category_map[comm],
                "draggable": True,
                "label": {"show": True, "fontSize": 12},
                "emphasis": {"focus": "adjacency"},
                "meta": {
                    "degree": deg,
                    "frequency": freq,
                    "pagerank": round(pr, 6),
                    "community": comm,
                    "community_topic": community_labels.get(comm, f"主题簇 {comm}"),
                    "is_priority": node in self.priority_keywords,
                    "is_blacklist": node in self.blacklist_words,
                    **self._build_node_article_meta(node),
                },
            })

        links = []
        for u, v, data in H.edges(data=True):
            w = float(data.get("weight", 1.0))
            links.append({
                "source": u,
                "target": v,
                "value": round(w, 3),
                "lineStyle": {"width": scale_edge_width(w), "opacity": 0.38},
                "meta": {"weight": round(w, 3)},
            })

        categories = [
            {"name": community_labels.get(c, f"主题簇 {c}")} for c in categories_raw
        ]

        payload = {
            "title": "语义共现网络结构分析",
            "mode": mode,
            "detected_domain": self.detected_domain,
            "nodes": nodes,
            "links": links,
            "categories": categories,
            "summary": self.get_network_summary(),
            "community_keywords": self.get_community_keywords(top_n=5),
            "community_topics": community_labels,
        }

        self.last_payload = payload
        self.community_topics = community_labels
        return payload

    # ====================================================
    # 静态图
    # ====================================================
    def plot_network(
        self,
        save_path: str,
        mode: str = "balanced",
        figsize: Tuple[int, int] = (16, 12),
        dpi: int = 300,
        use_core_graph: bool = True,
    ) -> bool:
        H = self._prepare_visual_graph(mode=mode, use_core_graph=use_core_graph)
        if H is None or H.number_of_nodes() < 2:
            print("网络过小，跳过绘图")
            return False

        partition = self._compute_partition_for_graph(H)
        num_communities = len(set(partition.values()))

        plt.figure(figsize=figsize, facecolor="white")
        ax = plt.gca()

        if num_communities >= 2:
            cmap = plt.cm.get_cmap("Set3", max(num_communities, 1))
            node_colors = [cmap(partition[n]) for n in H.nodes()]
            title_suffix = "(Louvain 主题社区)"
        else:
            d_centrality = nx.degree_centrality(H)
            node_colors = [d_centrality[n] for n in H.nodes()]
            cmap = plt.cm.viridis_r
            title_suffix = "(度中心性热力图)"

        try:
            pr = nx.pagerank(H, weight="weight")
            node_sizes = [max(700, min(11000, pr[n] * 15000 + 700)) for n in H.nodes()]
        except Exception:
            node_sizes = [max(700, min(8500, H.degree(n) * 120 + 700)) for n in H.nodes()]

        try:
            k_value = 1.8 if H.number_of_nodes() < 60 else 1.3
            pos = nx.spring_layout(
                H,
                k=k_value,
                seed=42,
                iterations=180 if H.number_of_nodes() <= 80 else 120,
                weight="weight",
            )
        except Exception:
            pos = nx.random_layout(H, seed=42)

        weights = [H[u][v].get("weight", 1) for u, v in H.edges()]
        max_w = max(weights) if weights else 1
        edge_widths = [0.35 + (w / max_w) * 2.0 for w in weights]

        nx.draw_networkx_edges(
            H,
            pos,
            width=edge_widths,
            alpha=0.18,
            edge_color="#9a9a9a",
            connectionstyle="arc3,rad=0.03",
        )

        nodes = nx.draw_networkx_nodes(
            H,
            pos,
            node_size=node_sizes,
            node_color=node_colors,
            cmap=cmap if num_communities < 2 else None,
            alpha=0.95,
            edgecolors="white",
            linewidths=1.3,
        )

        if num_communities < 2:
            plt.colorbar(nodes, label="核心程度", shrink=0.8)

        try:
            centrality = nx.degree_centrality(H)
            label_nodes = set()

            for cid in set(partition.values()):
                community_nodes = [n for n in H.nodes() if partition[n] == cid]
                community_nodes = sorted(
                    community_nodes,
                    key=lambda x: centrality.get(x, 0),
                    reverse=True,
                )[:3]
                label_nodes.update(community_nodes)

            global_top = sorted(centrality, key=centrality.get, reverse=True)[:4]
            label_nodes.update(global_top)

            for pw in self.priority_keywords:
                if pw in H and len(label_nodes) < 28:
                    label_nodes.add(pw)

            for node in label_nodes:
                x, y = pos[node]
                score = centrality.get(node, 0)
                fontsize = min(15, max(10, 10 + score * 14))
                ax.text(
                    x, y, node,
                    fontsize=fontsize,
                    fontweight="bold",
                    color="#333333",
                    ha="center",
                    va="center",
                    bbox=dict(
                        boxstyle="round,pad=0.2",
                        fc="white",
                        alpha=0.80,
                        ec="#DDDDDD",
                        lw=0.7,
                    ),
                )
        except Exception as e:
            print(f"节点标签绘制失败: {e}")

        plt.title(
            f"语义共现网络结构分析 {title_suffix}",
            fontsize=20,
            fontweight="heavy",
            pad=20,
            color="#2c3e50",
        )
        plt.axis("off")

        try:
            self._ensure_parent_dir(save_path)
            plt.savefig(save_path, dpi=dpi, bbox_inches="tight")
            print(f"网络图已保存：{save_path}")
            return True
        except Exception as e:
            print(f"保存图片失败: {e}")
            return False
        finally:
            plt.close()

    # ====================================================
    # ECharts JSON
    # ====================================================
    def export_echarts_json(
        self,
        save_path: str = "output/semantic_network.json",
        mode: str = "balanced",
        use_core_graph: bool = True,
    ) -> bool:
        payload = self.build_graph_payload(mode=mode, use_core_graph=use_core_graph)
        if payload is None:
            return False

        try:
            self._ensure_parent_dir(save_path)
            with open(save_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            print(f"ECharts JSON 已导出：{save_path}")
            return True
        except Exception as e:
            print(f"ECharts JSON 导出失败: {e}")
            return False

    # ====================================================
    # ECharts HTML
    # ====================================================


    def export_echarts_html(
        self,
        save_path: str = "output/semantic_network.html",
        mode: str = "balanced",
        use_core_graph: bool = True,
        width: str = "1400px",
        height: str = "900px",
        title: str = "语义共现网络结构分析",
        subtitle: str = "ECharts 交互式图谱",
    ) -> bool:
        if not HAS_PYECHARTS:
            print("未安装 pyecharts，跳过 HTML 导出")
            return False
        payload = self.build_graph_payload(mode=mode, use_core_graph=use_core_graph)
        if payload is None:
            return False
        tooltip_formatter = JsCode("""
        function(params) {
            if (params.dataType === 'node') {
                const meta = params.data.meta || {};
                const titles = (meta.articles || []).map(function(item, idx) {
                    var cnt = (item.count !== undefined && item.count !== null) ? ('（' + item.count + '次）') : '';
                    return (idx + 1) + '. ' + (item.file || '') + ' ｜ ' + (item.title || '') + cnt;
                });
                const more = meta.more_article_count ? ('<br/>其余 ' + meta.more_article_count + ' 篇未展开') : '';
                return ['<div style="max-width:520px;white-space:normal;line-height:1.7;">','<b>关键词：</b>' + (params.data.name || '') + '<br/>','<b>主题：</b>' + (meta.community_topic || '-') + '<br/>','<b>度数：</b>' + (meta.degree ?? '-') + '　','<b>出现篇数：</b>' + (meta.article_count ?? 0) + '<br/>', titles.length ? ('<b>涉及文章：</b><br/>' + titles.join('<br/>') + more) : '<b>涉及文章：</b>暂无','</div>'].join('');
            }
            if (params.dataType === 'edge') {
                return '共现关系：' + params.data.source + ' × ' + params.data.target + '<br/>权重：' + (params.data.value || '-');
            }
            return '';
        }
        """)
        graph = (Graph(init_opts=opts.InitOpts(width=width, height=height, page_title=title)).add(series_name="语义网络",nodes=payload["nodes"],links=payload["links"],categories=payload["categories"],layout="force",is_roam=True,is_draggable=True,repulsion=1550,edge_length=[120, 320],gravity=0.05,linestyle_opts=opts.LineStyleOpts(curve=0.08, opacity=0.38),label_opts=opts.LabelOpts(is_show=True, position="right"),).set_global_opts(title_opts=opts.TitleOpts(title=title, subtitle=subtitle),legend_opts=opts.LegendOpts(is_show=True,orient="vertical",pos_left="2%",pos_top="10%",),tooltip_opts=opts.TooltipOpts(is_show=True, trigger="item", formatter=tooltip_formatter),))
        side_panel_html = """
        var chartRoot = document.querySelector('body');
        var infoPanel = document.createElement('div');
        infoPanel.id = 'node-info-panel';
        infoPanel.style.cssText = 'max-width:1380px;margin:16px auto 0;padding:14px 18px;border:1px solid #e5e7eb;background:#fafafa;border-radius:10px;font-family:Arial,"Microsoft YaHei",sans-serif;line-height:1.8;color:#222;';
        infoPanel.innerHTML = '<b>节点详情面板</b><br/>点击任意关键词节点，可查看其对应的文章标题、文件名、主题簇与中心性信息。';
        chartRoot.appendChild(infoPanel);
        """
        graph.add_js_funcs(side_panel_html)
        graph.add_js_funcs("""
        chart_%s.on('click', function(params) {
            if (params.dataType !== 'node') { return; }
            var meta = params.data.meta || {};
            var articles = meta.articles || [];
            var html = ['<b>关键词：</b>' + (params.data.name || '') + '<br/>','<b>所属主题：</b>' + (meta.community_topic || '-') + '<br/>','<b>度数：</b>' + (meta.degree ?? '-') + '　','<b>出现频次：</b>' + (meta.frequency ?? '-') + '　','<b>PageRank：</b>' + (meta.pagerank ?? '-') + '<br/>','<b>涉及文章数：</b>' + (meta.article_count ?? 0) + '<br/>'];
            if (articles.length) {
                html.push('<b>相关文章：</b><br/>');
                for (var i = 0; i < articles.length; i++) {
                    var cnt = (articles[i].count !== undefined && articles[i].count !== null) ? ('（' + articles[i].count + '次）') : '';
                    html.push((i + 1) + '. ' + (articles[i].file || '') + ' ｜ ' + (articles[i].title || '') + cnt + '<br/>');
                }
                if (meta.more_article_count) {
                    html.push('其余 ' + meta.more_article_count + ' 篇未展开');
                }
            } else {
                html.push('<b>相关文章：</b>暂无');
            }
            var panel = document.getElementById('node-info-panel');
            if (panel) { panel.innerHTML = html.join(''); }
        });
        """ % graph.chart_id)
        try:
            self._ensure_parent_dir(save_path)
            graph.render(save_path)
            print(f"ECharts 交互式图已导出：{save_path}")
            return True
        except Exception as e:
            print(f"ECharts HTML 导出失败: {e}")
            return False

    # ====================================================
    # CSV
    # ====================================================
    # CSV
    # ====================================================
    def export_metrics(self, save_path: str = "metrics.csv") -> bool:
        if self.last_metrics.empty:
            print("没有节点指标可导出，请先执行 calculate_metrics()")
            return False
        try:
            self._ensure_parent_dir(save_path)
            self.last_metrics.to_csv(save_path, encoding="utf-8-sig")
            print(f"节点指标已导出: {save_path}")
            return True
        except Exception as e:
            print(f"导出节点指标失败: {e}")
            return False

    def export_edges(self, save_path: str = "edge_list.csv") -> bool:
        if self.G.number_of_edges() == 0:
            print("当前网络无边可导出")
            return False
        try:
            edges_df = nx.to_pandas_edgelist(self.G)
            self._ensure_parent_dir(save_path)
            edges_df.to_csv(save_path, index=False, encoding="utf-8-sig")
            print(f"边表已导出: {save_path}")
            return True
        except Exception as e:
            print(f"导出边表失败: {e}")
            return False

    def export_summary(self, save_path: str = "network_summary.csv") -> bool:
        try:
            summary_df = pd.DataFrame([self.get_network_summary()])
            self._ensure_parent_dir(save_path)
            summary_df.to_csv(save_path, index=False, encoding="utf-8-sig")
            print(f"网络摘要已导出: {save_path}")
            return True
        except Exception as e:
            print(f"导出网络摘要失败: {e}")
            return False

    # ====================================================
    # 一键运行
    # ====================================================
    def run_pipeline(
        self,
        mode: str = "balanced",
        image_path: str = "output/semantic_network.png",
        html_path: str = "output/semantic_network.html",
        json_path: str = "output/semantic_network.json",
        metrics_path: str = "output/metrics.csv",
        edges_path: str = "output/edge_list.csv",
        summary_path: str = "output/network_summary.csv",
    ) -> pd.DataFrame:
        mode = self._validate_mode(mode)

        print("=" * 50)
        print(f"开始执行语义网络分析流程（mode={mode}）")
        print("=" * 50)

        self.extract_keywords(mode=mode)
        print(self.build_network(mode=mode))
        metrics = self.calculate_metrics()

        self.plot_network(save_path=image_path, mode=mode, use_core_graph=True)
        self.export_echarts_html(save_path=html_path, mode=mode, use_core_graph=True)
        self.export_echarts_json(save_path=json_path, mode=mode, use_core_graph=True)
        self.export_metrics(metrics_path)
        self.export_edges(edges_path)
        self.export_summary(summary_path)

        summary = self.get_network_summary()
        print("\n网络整体摘要：")
        for k, v in summary.items():
            print(f"{k}: {v}")

        if self.community_topics:
            print("\n社区主题：")
            for cid, topic in self.community_topics.items():
                print(f"{cid}: {topic}")

        print("=" * 50)
        print("分析完成")
        print("=" * 50)

        return metrics