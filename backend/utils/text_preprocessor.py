"""
文本预处理模块（简化版）
数据已经在数据库中预处理好了，这里只做基本的分词处理
"""
import jieba


class TextPreprocessor:
    def __init__(self):
        """初始化文本预处理器"""
        pass

    def preprocess_articles(self, articles):
        """
        批量预处理文章（简化版）
        数据已经清洗过，只需要分词

        Args:
            articles: 文章列表，每个文章是字典，包含 title 和 content

        Returns:
            processed_texts: 预处理后的文本列表
            valid_articles: 有效的文章列表
        """
        processed_texts = []
        valid_articles = []

        for article in articles:
            # 获取标题和内容（内容已经是清洗后的）
            title = article.get('title', '')
            content = article.get('content', '')

            # 合并标题和内容
            full_text = f"{title} {content}".strip()

            # 如果文本太短，跳过
            if len(full_text) < 10:
                continue

            # 使用jieba分词，用空格连接
            words = jieba.cut(full_text)
            processed = ' '.join(words)

            processed_texts.append(processed)
            valid_articles.append(article)

        return processed_texts, valid_articles
