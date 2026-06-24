"""
停用词加载模块
提供停用词加载和管理功能
"""
import os


class StopwordsLoader:
    def __init__(self):
        """初始化停用词加载器"""
        self.stopwords = set()
        self.loaded = False

    def load_stopwords(self, filepath=None):
        """
        加载停用词表

        Args:
            filepath: 停用词文件路径，如果为None则使用默认路径
        """
        if self.loaded:
            return self.stopwords

        # 默认停用词文件路径
        if filepath is None:
            filepath = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                'stopwords.txt'
            )

        # 如果文件存在，加载停用词
        if os.path.exists(filepath):
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    self.stopwords = set(line.strip() for line in f if line.strip())
                self.loaded = True
                print(f"已加载 {len(self.stopwords)} 个停用词")
            except Exception as e:
                print(f"加载停用词失败: {e}")
                self.stopwords = self._get_default_stopwords()
        else:
            print(f"停用词文件不存在: {filepath}，使用默认停用词")
            self.stopwords = self._get_default_stopwords()

        self.loaded = True
        return self.stopwords

    def _get_default_stopwords(self):
        """
        返回默认的中文停用词列表
        """
        return set([
            '的', '了', '在', '是', '我', '有', '和', '就', '不', '人',
            '都', '一', '一个', '上', '也', '很', '到', '说', '要', '去',
            '你', '会', '着', '没有', '看', '好', '自己', '这', '那', '个',
            '们', '中', '来', '为', '能', '对', '生', '和', '与', '及',
            '以', '等', '但', '而', '或', '因为', '所以', '如果', '这样',
            '那样', '什么', '怎么', '多少', '哪里', '谁', '吗', '呢', '吧',
            '啊', '呀', '哦', '嗯', '哈', '嘿'
        ])

    def get_stopwords(self):
        """
        获取停用词集合
        如果还没加载，则先加载
        """
        if not self.loaded:
            self.load_stopwords()
        return self.stopwords


# 创建全局单例
stopwords_loader = StopwordsLoader()
