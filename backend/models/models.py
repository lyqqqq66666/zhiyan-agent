# models.py
from sqlalchemy import Column, Integer, String, DateTime, Boolean, BigInteger, Text, Date, Float, LargeBinary  # type: ignore
from sqlalchemy.dialects.mysql import LONGTEXT  # type: ignore
from sqlalchemy.sql import func  # type: ignore
from config.database import Base
import hashlib
import secrets
import uuid


class User(Base):
    """用户表"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    phone = Column(String(11), unique=True, index=True, nullable=False, comment="手机号")
    password_hash = Column(String(255), nullable=False, comment="密码哈希")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), comment="更新时间")
    is_active = Column(Boolean, default=True, comment="是否激活")
    
    @staticmethod
    def hash_password(password: str) -> str:
        """密码哈希"""
        return hashlib.sha256(password.encode()).hexdigest()
    
    def verify_password(self, password: str) -> bool:
        """验证密码"""
        return self.password_hash == self.hash_password(password)


class Admin(Base):
    """管理员表"""
    __tablename__ = "admins"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False, comment="管理员账号")
    password_hash = Column(String(255), nullable=False, comment="密码哈希")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    is_active = Column(Boolean, default=True, comment="是否激活")
    
    @staticmethod
    def hash_password(password: str) -> str:
        """密码哈希"""
        return hashlib.sha256(password.encode()).hexdigest()
    
    def verify_password(self, password: str) -> bool:
        """验证密码"""
        return self.password_hash == self.hash_password(password)


class VerificationCode(Base):
    """验证码表"""
    __tablename__ = "verification_codes"
    
    id = Column(Integer, primary_key=True, index=True)
    phone = Column(String(11), index=True, nullable=False, comment="手机号")
    code = Column(String(6), nullable=False, comment="验证码")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    expires_at = Column(DateTime(timezone=True), nullable=False, comment="过期时间")
    is_used = Column(Boolean, default=False, comment="是否已使用")
    purpose = Column(String(20), default="register", comment="用途：register-注册, login-登录")
    @staticmethod
    def generate_code() -> str:
        """生成6位数字验证码"""
        return ''.join([str(secrets.randbelow(10)) for _ in range(6)])


class News(Base):
    """新闻正文表"""
    __tablename__ = "news"
    
    id = Column(BigInteger, primary_key=True, index=True, autoincrement=True, comment="主键")
    site_code = Column(String(64), nullable=False, index=True, comment="站点代码")
    name = Column(String(255), nullable=False, comment="站点名称")
    title = Column(String(500), nullable=False, comment="标题")
    detail_url = Column(String(1000), nullable=False, unique=True, index=True, comment="详情链接")
    publish_time = Column(String(64), nullable=True, index=True, comment="发布时间")
    content_text = Column(Text, nullable=True, comment="正文文本（原始内容）")
    content_text_clean = Column(Text, nullable=True, comment="正文文本（清洗后内容）")
    content_html = Column(Text, nullable=True, comment="正文HTML")
    summary = Column(Text, nullable=True, comment="新闻摘要")
    image_url = Column(String(1000), nullable=True, comment="新闻图片URL")
    image_data = Column(Text, nullable=True, comment="新闻图片Base64数据")
    fetched_at = Column(DateTime(timezone=True), server_default=func.now(), comment="抓取时间")
    view_count = Column(Integer, default=0, comment="浏览次数")


class NewsInfo(Base):
    """新闻信息表"""
    __tablename__ = "news_info"
    
    # 注意：news_info表使用复合主键(title, publish_time)，没有id字段
    site_code = Column(String(255), nullable=True, index=True, comment="网站代码")
    name = Column(String(255), nullable=False, comment="网站名称")
    title = Column(String(255), primary_key=True, nullable=False, index=True, comment="标题")
    detail_url = Column(String(1000), nullable=True, index=True, comment="完整详情链接")
    publish_time = Column(String(255), primary_key=True, nullable=False, index=True, comment="发布日期")
    catch_date = Column(Date, nullable=True, index=True, comment="抓取日期")
    keyword = Column(String(255), nullable=True, index=True, comment="匹配的关键字")


class NewsParam(Base):
    """新闻参数表（关键词）"""
    __tablename__ = "news_param"
    
    keyword = Column(String(255), primary_key=True, comment="关键字")


class SiteData(Base):
    """站点配置表"""
    __tablename__ = "site_data"
    
    id = Column(Integer, primary_key=True, index=True)
    site_code = Column(String(255), nullable=True, index=True, comment="网站代码")
    name = Column(String(255), nullable=True, comment="网站名称")
    base_url = Column(String(255), nullable=True, comment="官网")
    prefix_number = Column(String(255), nullable=True, comment="链接拼接")
    middle_part = Column(String(255), nullable=True, comment="链接拼接")
    suffix = Column(String(255), nullable=True, comment="链接拼接")
    headers = Column(String(1000), nullable=True, comment="请求头")
    params = Column(String(255), nullable=True, comment="请求参数")
    method = Column(String(255), nullable=True, comment="请求方法")
    respones_url = Column(String(255), nullable=True, comment="响应字段-详情链接")
    respones_title = Column(String(255), nullable=True, comment="响应字段-标题")
    respones_data = Column(String(255), nullable=True, comment="响应字段-数据")
    date_class = Column(String(256), nullable=True, comment="日期样式名")
    date_class_parent = Column(String(256), nullable=True, comment="日期父级样式名")
    date_key = Column(String(256), nullable=True, comment="响应字段-发布日期")
    first_page = Column(String(256), nullable=True, comment="首页")
    country = Column(String(50), nullable=True, comment="国家")


class ExternalContent(Base):
    """用户上传文章表"""
    __tablename__ = "external_content"

    # 内容主键（自增）
    content_id = Column(BigInteger, primary_key=True, index=True, autoincrement=True, comment="自增主键（内部使用）")
    # 保留原来的业务ID（可选，兼容）
    external_content_id = Column(String(36), unique=True, index=True, nullable=True, comment="外部内容业务ID（UUID格式，兼容）")
    # 关联知识库：使用整数类型的业务ID
    knowledge_base_id = Column(Integer, nullable=True, index=True, comment="关联的知识库ID")
    # 用户ID 使用与 users.id 一致的整数类型
    user_id = Column(Integer, nullable=False, index=True, comment="用户ID")
    upload_time = Column(String(64), nullable=False, index=True, comment="上传时间")
    title = Column(String(500), nullable=True, comment="文章标题")
    content = Column(Text, nullable=False, comment="文章内容")
    clean_content = Column(Text, nullable=True, comment="清洗后内容")
    content_text_clean = Column(Text, nullable=True, comment="清洗后的纯文本（类似news表）")
    image_data = Column(Text, nullable=True, comment="图片数据JSON（包含URL和Base64）")
    embedding_status = Column(String(20), nullable=True, default="pending", comment="向量化状态：pending/processing/completed/failed")
    embedding_data = Column(Text, nullable=True, comment="向量数据JSON")
    file_name = Column(String(255), nullable=True, comment="原始文件名")
    file_size = Column(BigInteger, nullable=True, comment="文件大小（字节）")
    file_type = Column(String(10), nullable=True, comment="文件类型：txt,pdf,docx")
    source_url = Column(String(1000), nullable=True, comment="来源URL（如果有）")
    source_publisher = Column(String(255), nullable=True, comment="来源发布者")
    source_date = Column(String(64), nullable=True, comment="来源日期")
    tags = Column(Text, nullable=True, comment="标签数组JSON")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), comment="更新时间")
    
    @staticmethod
    def generate_external_content_id() -> str:
        """生成唯一的外部内容ID（UUID格式）"""
        return str(uuid.uuid4())


class KnowledgeBase(Base):
    """知识库表"""
    __tablename__ = "knowledge_bases"

    # 将业务ID改为整数自增，从1开始（业务层使用该字段标识知识库）
    knowledge_base_id = Column(Integer, primary_key=True, index=True, autoincrement=True, comment="知识库业务ID（自增整数）")
    # user_id 与 users.id 对齐为整数类型
    user_id = Column(Integer, nullable=False, index=True, comment="用户ID")
    name = Column(String(255), nullable=False, comment="知识库名称")
    description = Column(Text, nullable=True, comment="知识库描述")
    version = Column(Integer, nullable=False, default=1, comment="知识库版本号，内容变更时递增")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), comment="更新时间")
    is_default = Column(Boolean, default=False, comment="是否为默认知识库")
    


class KnowledgeItem(Base):
    """知识库条目表"""
    __tablename__ = "knowledge_items"

    # 使用整数自增的业务ID作为主键
    item_id = Column(Integer, primary_key=True, index=True, autoincrement=True, comment="条目业务ID（自增整数）")
    # 关联知识库业务ID（整数）
    knowledge_base_id = Column(Integer, nullable=False, index=True, comment="所属知识库ID")
    title = Column(String(500), nullable=False, comment="标题")
    content = Column(Text, nullable=False, comment="原始内容")
    clean_content = Column(Text, nullable=True, comment="清洗后内容")
    source_type = Column(String(20), nullable=False, default="manual", comment="来源类型：news-新闻文章，upload-文件上传，manual-手动添加")
    source_url = Column(String(1000), nullable=True, comment="来源URL（新闻文章）")
    source_title = Column(String(500), nullable=True, comment="来源标题（原始标题）")
    source_publisher = Column(String(255), nullable=True, comment="来源发布者")
    source_date = Column(String(64), nullable=True, comment="来源日期")
    file_name = Column(String(255), nullable=True, comment="原始文件名（上传文件）")
    file_size = Column(BigInteger, nullable=True, comment="文件大小（字节）")
    file_type = Column(String(10), nullable=True, comment="文件类型：txt,pdf,docx,news")
    news_id = Column(BigInteger, nullable=True, index=True, comment="关联的新闻ID")
    # 关联 external_content.content_id（整数自增主键）
    external_content_id = Column(BigInteger, nullable=True, index=True, comment="关联的外部内容 content_id")
    tags = Column(Text, nullable=True, comment="标签数组JSON")
    status = Column(String(20), nullable=False, default="pending", comment="文档状态：pending-待处理, processing-处理中, indexed-已索引, failed-失败")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), comment="更新时间")

    # 不再使用 UUID 生成，依赖数据库自增的 item_id


class ClusterAnalysis(Base):
    """聚类分析结果表"""
    __tablename__ = "cluster_analysis"

    analysis_id = Column(Integer, primary_key=True, index=True, autoincrement=True, comment="分析ID（自增整数）")
    user_id = Column(Integer, nullable=False, index=True, comment="用户ID")
    knowledge_base_id = Column(Integer, nullable=False, index=True, comment="知识库ID")

    # 知识库版本
    kb_version = Column(Integer, nullable=False, comment="分析时知识库的版本号")

    # 算法类型
    algorithm = Column(String(20), nullable=False, default="kmeans", comment="聚类算法：kmeans或dbscan")

    # K-means参数
    k_value = Column(Integer, nullable=True, comment="K值（聚类数量，kmeans使用）")

    # DBSCAN参数
    eps = Column(String(10), nullable=True, comment="DBSCAN的eps参数（邻域半径）")
    min_samples = Column(Integer, nullable=True, comment="DBSCAN的min_samples参数（最小样本数）")
    total_clusters = Column(Integer, nullable=True, comment="聚类总数（不含噪声点，dbscan使用）")
    noise_count = Column(Integer, nullable=True, comment="噪声点数量（dbscan使用）")

    article_count = Column(Integer, nullable=False, comment="分析的文章数量")

    # K-means存储JSON数据（供前端ECharts使用）
    scatter_plot_data = Column(Text, nullable=True, comment="散点图JSON数据（kmeans使用，包含节点坐标和聚类标签）")
    wordcloud_data = Column(Text, nullable=True, comment="词云图JSON数据（kmeans使用，格式：[{name: 关键词, value: 权重}]）")
    bar_chart_data = Column(Text, nullable=True, comment="柱状图JSON数据（kmeans使用，格式：{categories: [类别], values: [数量]}）")

    # DBSCAN存储三个视图的JSON数据
    macro_view_data = Column(Text, nullable=True, comment="宏观视图JSON数据（dbscan使用，t-SNE散点图坐标）")
    content_view_data = Column(Text, nullable=True, comment="内容视图JSON数据（dbscan使用，热点排行榜）")
    outlier_view_data = Column(Text, nullable=True, comment="独特视角JSON数据（dbscan使用，离群点列表，包含主题独特性、孤立性指标、潜在价值度三个维度）")

    # 存储聚类详情（JSON格式，通用）
    clusters_data = Column(Text, nullable=True, comment="聚类详情JSON（包含关键词、主题名称等）")

    status = Column(String(20), nullable=False, default="processing", comment="分析状态：processing-处理中，completed-完成，failed-失败")
    error_message = Column(Text, nullable=True, comment="错误信息（如果失败）")

    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    completed_at = Column(DateTime(timezone=True), nullable=True, comment="完成时间")


class UserDetail(Base):
    """用户详情表（个人中心）"""
    __tablename__ = "user_detail"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, comment="主键ID")
    user_id = Column(Integer, nullable=False, unique=True, index=True, comment="用户ID（关联users表）")
    phone = Column(String(20), nullable=True, comment="手机号")
    nickname = Column(String(10), nullable=True, comment="昵称（10字以内）")
    email = Column(String(255), nullable=True, comment="邮箱地址")
    research_field = Column(String(50), nullable=True, comment="研究领域")
    avatar_url = Column(String(500), nullable=True, comment="头像URL")
    bio = Column(String(200), nullable=True, comment="个人简介（200字以内）")
    institution = Column(String(100), nullable=True, comment="所属机构")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), comment="更新时间")


class UserLoginLog(Base):
    """用户登录日志表"""
    __tablename__ = "user_login_log"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, comment="主键ID")
    user_id = Column(Integer, nullable=False, index=True, comment="用户ID")
    login_time = Column(DateTime(timezone=True), server_default=func.now(), comment="登录时间")
    login_ip = Column(String(50), nullable=True, comment="登录IP")
    login_device = Column(String(255), nullable=True, comment="登录设备")
    login_success = Column(Boolean, default=True, comment="登录是否成功")


class NewsCollection(Base):
    """新闻收藏表"""
    __tablename__ = "news_collections"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, comment="收藏ID")
    user_id = Column(Integer, nullable=False, index=True, comment="用户ID")
    news_id = Column(BigInteger, nullable=False, index=True, comment="新闻ID")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="收藏时间")

    # 添加联合唯一索引，防止重复收藏
    __table_args__ = (
        {'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_unicode_ci'},
    )


class NetworkAnalysis(Base):
    """社会网络分析结果表"""
    __tablename__ = "network_analysis"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, comment="分析ID")
    knowledge_base_id = Column(Integer, nullable=False, index=True, comment="知识库ID")
    user_id = Column(Integer, nullable=False, index=True, comment="用户ID")

    # 知识库版本
    kb_version = Column(Integer, nullable=False, comment="分析时知识库的版本号")

    task_name = Column(String(255), nullable=True, comment="任务名称")
    detected_domain = Column(String(100), nullable=True, comment="检测到的领域")
    nodes = Column(Text, nullable=True, comment="节点数据JSON")
    links = Column(Text, nullable=True, comment="边数据JSON")
    categories = Column(Text, nullable=True, comment="分类数据JSON")
    summary = Column(Text, nullable=True, comment="摘要数据JSON")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")


class SentimentAnalysis(Base):
    """情感分析结果表"""
    __tablename__ = "sentiment_analysis"

    analysis_id = Column(Integer, primary_key=True, index=True, autoincrement=True, comment="分析ID（自增整数）")
    user_id = Column(Integer, nullable=False, index=True, comment="用户ID")
    knowledge_base_id = Column(Integer, nullable=False, index=True, comment="知识库ID")

    # 知识库版本
    kb_version = Column(Integer, nullable=False, comment="分析时知识库的版本号")

    article_count = Column(Integer, nullable=False, comment="分析的文章数量")

    # 存储 ECharts 可视化所需的 JSON 数据
    sentiment_trend_data = Column(Text, nullable=True, comment="情感演变堆叠面积图JSON数据（按年-月/年-周聚合，格式：{times: [], positive: [], negative: [], neutral: [], key_events: []}")
    wordcloud_data = Column(Text, nullable=True, comment="词云图JSON数据（语义着色，格式：[{name: 词, value: 权重, sentiment: 情感类型}]）")

    # 存储详细的分析结果数据
    articles_sentiment_data = Column(Text, nullable=True, comment="每篇文章的情感分析详情JSON（包含标题、主题、情感得分等）")

    status = Column(String(20), nullable=False, default="processing", comment="分析状态：processing-处理中，completed-完成，failed-失败")
    error_message = Column(Text, nullable=True, comment="错误信息（如果失败）")

    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    completed_at = Column(DateTime(timezone=True), nullable=True, comment="完成时间")


class AnalysisOverview(Base):
    """分析结果概览表"""
    __tablename__ = "analysis_overview"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, comment="自增主键")
    user_id = Column(Integer, nullable=False, index=True, comment="用户ID")
    knowledge_base_id = Column(Integer, nullable=False, index=True, comment="关联的知识库ID")
    analysis_result_preview_id = Column(String(100), nullable=False, comment="分析结果预览ID")
    overview_content = Column(Text, nullable=True, comment="概览内容")
    overview = Column(Text, nullable=True, comment="简要分析概览")
    key_findings = Column(Text, nullable=True, comment="基于数据总结核心分析结果")
    algorithm_insights = Column(Text, nullable=True, comment="算法角度的分析")
    academic_value = Column(Text, nullable=True, comment="对相关研究问题的初步价值")
    summary = Column(Text, nullable=True, comment="整体摘要")
    analysis_date = Column(DateTime(timezone=True), server_default=func.now(), comment="分析日期")
    title = Column(String(200), nullable=True, comment="概览标题")
    algorithms = Column(Text, nullable=True, comment="使用的算法列表JSON")


class RetrievalResult(Base):
    """检索结果表"""
    __tablename__ = "retrieval_results"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, comment="自增主键")
    user_id = Column(Integer, nullable=False, index=True, comment="用户ID")
    knowledge_base_id = Column(Integer, nullable=False, index=True, comment="知识库ID")
    query_text = Column(Text, nullable=False, comment="检索查询文本")
    item_id = Column(Integer, nullable=False, index=True, comment="知识库条目ID")
    article_title = Column(String(500), nullable=False, comment="文章标题")
    article_content = Column(Text, nullable=False, comment="文章内容")
    relevance_score = Column(Float, default=0, comment="相关度得分")
    retrieved_at = Column(DateTime(timezone=True), server_default=func.now(), comment="检索时间")


class RegressionAnalysis(Base):
    """回归分析结果表"""
    __tablename__ = "regression_analysis"

    analysis_id = Column(Integer, primary_key=True, index=True, autoincrement=True, comment="分析ID（自增整数）")
    user_id = Column(Integer, nullable=False, index=True, comment="用户ID")
    knowledge_base_id = Column(Integer, nullable=False, index=True, comment="知识库ID")

    # 分析配置
    y_var = Column(String(100), nullable=False, comment="因变量")
    x_vars = Column(Text, nullable=False, comment="自变量列表JSON")
    algorithm = Column(String(20), nullable=False, default="auto", comment="回归算法：auto/ols/logit/probit/poisson/nb")

    # 分析结果
    model_type = Column(String(100), nullable=True, comment="使用的模型类型")
    r2 = Column(Float, nullable=True, comment="R²或伪R²")
    n_obs = Column(Integer, nullable=True, comment="样本量")
    interpretations = Column(Text, nullable=True, comment="分析解读JSON")

    # 图表数据（ECharts配置）
    coefficient_chart_data = Column(Text, nullable=True, comment="回归系数图JSON")
    robustness_chart_data = Column(Text, nullable=True, comment="稳健性对比图JSON")
    marginal_chart_data = Column(Text, nullable=True, comment="边际效应图JSON")
    cooks_chart_data = Column(Text, nullable=True, comment="Cook's Distance图JSON")
    residual_chart_data = Column(Text, nullable=True, comment="残差诊断图JSON")

    status = Column(String(20), nullable=False, default="processing", comment="分析状态：processing-处理中，completed-完成，failed-失败")
    error_message = Column(Text, nullable=True, comment="错误信息（如果失败）")

    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    completed_at = Column(DateTime(timezone=True), nullable=True, comment="完成时间")


class UserModelConfig(Base):
    """用户模型配置表"""
    __tablename__ = "user_model_config"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, comment="主键ID")
    user_id = Column(Integer, nullable=False, index=True, comment="用户ID")
    provider = Column(String(50), nullable=False, comment="模型供应商")
    model_name = Column(String(100), nullable=False, comment="模型名称")
    api_key = Column(String(500), nullable=False, comment="API Key")
    base_url = Column(String(500), nullable=True, comment="Base URL")
    is_default = Column(Boolean, default=False, comment="是否为默认模型")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), comment="更新时间")


class PublicVisualization(Base):
    """公开可视化数据表 - 用于国际关系和宏观经济仪表盘"""
    __tablename__ = "public_visualization"

    id = Column(BigInteger, primary_key=True, index=True, autoincrement=True)
    dashboard_type = Column(String(50), nullable=False, index=True, comment="仪表盘类型: keyword_racing-关键词赛跑, cn_en_comparison-中英对比, confidence_index-信心指数, network_graph-网络图, world_sentiment-情感热力图, theme_river-议题演变")
    data_key = Column(String(100), nullable=False, index=True, comment="数据键，如: months_6, months_12_industry_制造业")
    data_value = Column(Text, nullable=False, comment="JSON数据")
    # 注意：Text 在 MySQL 中对应 LONGTEXT，支持最大 4GB 数据
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), comment="更新时间")


class AnalysisTask(Base):
    """综合分析任务主表"""
    __tablename__ = "analysis_task"

    task_id = Column(String(36), primary_key=True, index=True, comment="任务ID（UUID）")
    user_id = Column(Integer, nullable=False, index=True, comment="用户ID")
    knowledge_base_id = Column(Integer, nullable=False, index=True, comment="知识库ID")

    # 任务配置
    algorithms = Column(Text, nullable=False, comment="执行的算法列表JSON")
    algorithm_params = Column(Text, nullable=True, comment="各算法参数配置JSON")

    # 知识库版本
    kb_version = Column(Integer, nullable=False, comment="创建任务时知识库的版本号")

    # 任务状态
    status = Column(String(20), nullable=False, default="pending", comment="任务状态：pending-等待中，running-执行中，completed-完成，failed-失败")
    progress = Column(Integer, default=0, comment="整体进度 0-100")
    current_step = Column(String(100), nullable=True, comment="当前执行步骤描述")

    # 时间记录
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    started_at = Column(DateTime(timezone=True), nullable=True, comment="开始时间")
    completed_at = Column(DateTime(timezone=True), nullable=True, comment="完成时间")

    # 最终结果
    result = Column(Text, nullable=True, comment="综合分析结果JSON")
    error_message = Column(Text, nullable=True, comment="错误信息")

    # 索引
    __table_args__ = (
        {'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_unicode_ci'},
    )


class AnalysisSubtask(Base):
    """综合分析子任务表"""
    __tablename__ = "analysis_subtask"

    subtask_id = Column(String(36), primary_key=True, index=True, comment="子任务ID（UUID）")
    task_id = Column(String(36), nullable=False, index=True, comment="关联的主任务ID")

    algorithm = Column(String(50), nullable=False, comment="算法类型：kmeans/dbscan/sentiment/regression")
    status = Column(String(20), nullable=False, default="pending", comment="子任务状态：pending/running/completed/failed")
    progress = Column(Integer, default=0, comment="子任务进度 0-100")

    started_at = Column(DateTime(timezone=True), nullable=True, comment="开始时间")
    completed_at = Column(DateTime(timezone=True), nullable=True, comment="完成时间")

    result_id = Column(Integer, nullable=True, comment="关联到具体分析表的ID")
    error_message = Column(Text, nullable=True, comment="错误信息")

    # 索引
    __table_args__ = (
        {'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_unicode_ci'},
    )


class PersonalVisualization(Base):
    """个人可视化表"""
    __tablename__ = "personal_visualization"

    visualization_id = Column(Integer, primary_key=True, index=True, autoincrement=True, comment="可视化ID")
    user_id = Column(Integer, nullable=False, index=True, comment="用户ID")
    knowledge_base_id = Column(Integer, nullable=False, index=True, comment="知识库ID")
    task_id = Column(String(36), nullable=False, index=True, comment="综合分析任务ID")
    title = Column(String(255), nullable=False, comment="可视化标题")
    algorithm = Column(String(50), nullable=False, comment="算法类型")
    area = Column(String(100), nullable=True, comment="分类标签")
    chart_data = Column(LONGTEXT, nullable=True, comment="图表数据JSON")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), comment="更新时间")

    __table_args__ = (
        {'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_unicode_ci'},
    )


class IndexTask(Base):
    """索引任务表"""
    __tablename__ = "index_tasks"

    task_id = Column(String(36), primary_key=True, comment="任务ID（UUID）")
    knowledge_base_id = Column(Integer, nullable=False, index=True, comment="知识库ID")
    document_id = Column(Integer, nullable=False, comment="文档ID（knowledge_items.item_id）")
    task_type = Column(String(20), nullable=False, comment="任务类型：add-添加, update-更新, delete-删除, rebuild-重建")
    status = Column(String(20), nullable=False, default="pending", comment="任务状态：pending-待处理, running-执行中, completed-完成, failed-失败")
    error_message = Column(Text, nullable=True, comment="错误信息")
    start_time = Column(DateTime(timezone=True), nullable=True, comment="开始时间")
    end_time = Column(DateTime(timezone=True), nullable=True, comment="结束时间")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")

    __table_args__ = (
        {'mysql_charset': 'utf8mb4', 'mysql_collate': 'utf8mb4_unicode_ci'},
    )
