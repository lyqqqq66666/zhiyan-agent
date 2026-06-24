# schemas.py
from pydantic import BaseModel, Field, validator, root_validator, model_validator
from typing import Optional, List, Literal, Dict, Any
from datetime import datetime
from datetime import datetime


class SendCodeRequest(BaseModel):
    """发送验证码请求"""
    phone: str = Field(..., description="手机号", example="13800138000")
    
    @validator('phone')
    def validate_phone(cls, v):
        if not v.isdigit() or len(v) != 11:
            raise ValueError('手机号必须是11位数字')
        if not v.startswith('1'):
            raise ValueError('手机号必须以1开头')
        return v


class SendCodeResponse(BaseModel):
    """发送验证码响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="消息")
    data: Optional[dict] = None


class VerifyCodeRequest(BaseModel):
    """验证验证码请求"""
    phone: str = Field(..., description="手机号", example="13800138000")
    code: str = Field(..., description="验证码", example="123456")
    purpose: str = Field(default="register", description="用途：register-注册, login-登录")
    
    @validator('phone')
    def validate_phone(cls, v):
        if not v.isdigit() or len(v) != 11:
            raise ValueError('手机号必须是11位数字')
        return v
    
    @validator('code')
    def validate_code(cls, v):
        if not v.isdigit() or len(v) != 6:
            raise ValueError('验证码必须是6位数字')
        return v


class VerifyCodeResponse(BaseModel):
    """验证验证码响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="消息")
    data: Optional[dict] = None
    token: Optional[str] = Field(None, description="验证令牌（用于后续设置密码）")


class RegisterRequest(BaseModel):
    """注册请求（设置密码）"""
    phone: str = Field(..., description="手机号", example="13800138000")
    password: str = Field(..., description="密码", min_length=6, max_length=20, example="123456")
    token: str = Field(..., description="验证令牌（从验证验证码接口获取）")
    
    @validator('phone')
    def validate_phone(cls, v):
        if not v.isdigit() or len(v) != 11:
            raise ValueError('手机号必须是11位数字')
        return v


class RegisterResponse(BaseModel):
    """注册响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="消息")
    data: Optional[dict] = None


class UserLoginRequest(BaseModel):
    """用户登录请求"""
    phone: str = Field(..., description="手机号", example="13800138000")
    password: Optional[str] = Field(None, description="密码（密码登录时必填）", example="123456")
    code: Optional[str] = Field(None, description="验证码（验证码登录时必填）", example="123456")
    login_type: str = Field(..., description="登录类型：password-密码登录, code-验证码登录")
    
    @validator('phone')
    def validate_phone(cls, v):
        if not v.isdigit() or len(v) != 11:
            raise ValueError('手机号必须是11位数字')
        return v
    
    @validator('login_type')
    def validate_login_type(cls, v):
        if v not in ['password', 'code']:
            raise ValueError('登录类型必须是password或code')
        return v


class UserLoginResponse(BaseModel):
    """用户登录响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="消息")
    data: Optional[dict] = None
    token: Optional[str] = Field(None, description="登录令牌")


class ResetPasswordRequest(BaseModel):
    """重置密码请求"""
    phone: str = Field(..., description="手机号", example="13800138000")
    code: str = Field(..., description="验证码", example="123456")
    new_password: str = Field(..., description="新密码", min_length=6, max_length=20, example="newpass123")
    
    @validator('phone')
    def validate_phone(cls, v):
        if not v.isdigit() or len(v) != 11:
            raise ValueError('手机号必须是11位数字')
        return v
    
    @validator('code')
    def validate_code(cls, v):
        if not v.isdigit() or len(v) != 6:
            raise ValueError('验证码必须是6位数字')
        return v


class ResetPasswordResponse(BaseModel):
    """重置密码响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="消息")
    data: Optional[dict] = None


class AdminLoginRequest(BaseModel):
    """管理员登录请求"""
    username: str = Field(..., description="管理员账号", example="admin")
    password: str = Field(..., description="密码", example="admin123")


class AdminLoginResponse(BaseModel):
    """管理员登录响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="消息")
    data: Optional[dict] = None
    token: Optional[str] = Field(None, description="登录令牌")


class ArticlePayload(BaseModel):
    """用户上传文章"""
    title: Optional[str] = Field(None, description="文章标题")
    content: str = Field(..., description="文章正文")
    url: Optional[str] = Field(None, description="文章来源URL")


class ClusteringJobRequest(BaseModel):
    """聚类任务提交请求"""
    algorithm: Literal["kmeans", "dbscan"] = Field(..., description="聚类算法")
    articles: Optional[List[ArticlePayload]] = Field(None, description="文章列表")
    dataset_path: Optional[str] = Field(None, description="服务器上的数据文件路径")
    job_name: Optional[str] = Field(None, description="任务名称")
    metadata: Optional[Dict[str, Any]] = Field(None, description="附加元信息")
    n_clusters: Optional[int] = Field(None, ge=2, le=50, description="K-Means聚类数")
    dbscan_eps: Optional[float] = Field(None, gt=0, description="DBSCAN eps参数")
    dbscan_min_samples: Optional[int] = Field(None, ge=1, description="DBSCAN min_samples参数")
    dbscan_auto_tune: Optional[bool] = Field(True, description="是否自动调参DBSCAN")
    generate_visualizations: Optional[bool] = Field(True, description="是否生成可视化图表")

    @model_validator(mode='after')
    def validate_payload(self):
        if not self.articles and not self.dataset_path:
            raise ValueError("必须提供 articles 或 dataset_path")
        return self


class ClusteringJobResponse(BaseModel):
    """任务提交响应"""
    job_id: str = Field(..., description="任务ID")
    status: str = Field(..., description="任务状态")
    job_name: str = Field(..., description="任务名称")
    algorithm: str = Field(..., description="算法")
    submitted_at: datetime = Field(..., description="提交时间")


class ClusteringJobStatusResponse(BaseModel):
    """任务状态响应"""
    job_id: str
    job_name: str
    algorithm: str
    status: str
    submitted_at: datetime
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    params: Dict[str, Any]
    metadata: Dict[str, Any]
    result: Optional[Dict[str, Any]]
    error: Optional[str]


class ClusteringJobListResponse(BaseModel):
    """任务列表响应"""
    jobs: List[ClusteringJobStatusResponse]


# 数据库查询响应模型
class UserInfo(BaseModel):
    """用户信息"""
    id: int
    phone: str
    nickname: Optional[str] = None
    email: Optional[str] = None
    institution: Optional[str] = None
    login_count: int = 0
    created_at: datetime
    updated_at: Optional[datetime]
    is_active: bool
    
    class Config:
        from_attributes = True


class AdminInfo(BaseModel):
    """管理员信息"""
    id: int
    username: str
    created_at: datetime
    is_active: bool
    
    class Config:
        from_attributes = True


class VerificationCodeInfo(BaseModel):
    """验证码信息"""
    id: int
    phone: str
    code: str
    created_at: datetime
    expires_at: datetime
    is_used: bool
    purpose: str
    
    class Config:
        from_attributes = True


class UserListResponse(BaseModel):
    """用户列表响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="消息")
    data: List[UserInfo]
    total: int = Field(..., description="总数")


class AdminListResponse(BaseModel):
    """管理员列表响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="消息")
    data: List[AdminInfo]
    total: int = Field(..., description="总数")


class VerificationCodeListResponse(BaseModel):
    """验证码列表响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="消息")
    data: List[VerificationCodeInfo]
    total: int = Field(..., description="总数")


# 新闻相关Schema
class NewsListItem(BaseModel):
    """新闻列表项"""
    id: int = Field(..., description="新闻ID")
    title: str = Field(..., description="新闻标题")
    summary: str = Field(..., description="新闻摘要")
    url: str = Field(..., description="新闻链接")
    publishDate: str = Field(..., description="发布日期")
    publisher: str = Field(..., description="发布者/来源")
    region: Optional[str] = Field(None, description="地区")
    is_collected: bool = Field(False, description="是否已收藏")

    class Config:
        from_attributes = True


class NewsDetailItem(BaseModel):
    """新闻详情"""
    title: str = Field(..., description="标题")
    content: str = Field(..., description="正文内容")
    publish: str = Field(..., description="来源")
    country: Optional[str] = Field(None, description="国家")
    date: str = Field(..., description="发布日期")
    image_url: Optional[str] = Field(None, description="新闻图片URL")
    image_data: Optional[str] = Field(None, description="新闻图片Base64数据")
    url: str = Field(..., description="新闻详情链接")
    is_collected: bool = Field(False, description="是否已收藏")

    class Config:
        from_attributes = True


class NewsSearchRequest(BaseModel):
    """新闻搜索请求"""
    keyword: Optional[str] = Field(None, description="关键词（可选）")
    StartDate: Optional[str] = Field(None, description="开始日期 YYYY-MM-DD（与EndDate一起使用）")
    EndDate: Optional[str] = Field(None, description="结束日期 YYYY-MM-DD（与StartDate一起使用）")
    DateRange: Optional[str] = Field(None, description="日期范围：3days/week/month/year（与StartDate+EndDate二选一）")
    Publish: Optional[str] = Field(None, description="发布者/来源（可选）")
    Region: Optional[str] = Field(None, description="地区（可选）")
    page: Optional[int] = Field(default=1, ge=1, description="页码（可选，默认1）")
    page_size: Optional[int] = Field(default=20, ge=1, le=100, description="每页数量（可选，默认20）")
    
    @model_validator(mode='after')
    def validate_date_params(self):
        """验证日期参数：如果提供了日期参数，必须是 StartDate+EndDate 或 DateRange 中的一种"""
        from datetime import datetime
        
        # 检查自定义日期：排除空字符串
        has_custom_date = bool(self.StartDate and self.StartDate.strip()) or bool(self.EndDate and self.EndDate.strip())
        # 检查预设日期范围：排除 None 和空字符串
        has_date_range = bool(self.DateRange and self.DateRange.strip())
        
        if has_custom_date and has_date_range:
            raise ValueError("不能同时提供 StartDate/EndDate 和 DateRange，请选择其中一种方式")
        
        if has_custom_date:
            if not self.StartDate or not self.StartDate.strip() or not self.EndDate or not self.EndDate.strip():
                raise ValueError("使用自定义日期时，必须同时提供 StartDate 和 EndDate")
            
            # 验证日期格式
            try:
                datetime.strptime(self.StartDate.strip(), "%Y-%m-%d")
                datetime.strptime(self.EndDate.strip(), "%Y-%m-%d")
            except ValueError:
                raise ValueError("日期格式错误，应为 YYYY-MM-DD")
            
            # 验证开始日期不能晚于结束日期
            start = datetime.strptime(self.StartDate.strip(), "%Y-%m-%d").date()
            end = datetime.strptime(self.EndDate.strip(), "%Y-%m-%d").date()
            if start > end:
                raise ValueError("开始日期不能晚于结束日期")
        
        if has_date_range:
            valid_ranges = ["3days", "week", "month", "year"]
            if self.DateRange.strip() not in valid_ranges:
                raise ValueError(f"DateRange 必须是以下值之一: {', '.join(valid_ranges)}")
        
        return self


class NewsListResponse(BaseModel):
    """新闻列表响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="消息")
    data: List[NewsListItem] = Field(..., description="新闻列表")
    total: int = Field(..., description="总数")
    page: int = Field(..., description="当前页码")
    page_size: int = Field(..., description="每页数量")


class NewsDetailResponse(BaseModel):
    """新闻详情响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="消息")
    data: NewsDetailItem = Field(..., description="新闻详情")


class CrawlRequest(BaseModel):
    """爬虫任务请求"""
    date_range: Optional[str] = Field("year", description="日期范围：3days, week, month, year")
    target_date: Optional[str] = Field(None, description="指定日期 YYYY-MM-DD")


class CrawlResponse(BaseModel):
    """爬虫任务响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="消息")
    data: dict = Field(..., description="任务信息")


class HotNewsGroupItem(BaseModel):
    """热门新闻分组项"""
    group_name: str = Field(..., description="分组名称（网站名称或国家）")
    group_type: str = Field(..., description="分组类型：publisher（网站）或 region（国家）")
    news: List[NewsListItem] = Field(..., description="该分组的新闻列表")
    
    class Config:
        from_attributes = True


class HotNewsRequest(BaseModel):
    """热门新闻请求"""
    group_by: str = Field(default="publisher", description="分组方式：publisher（按网站）或 region（按国家）")
    top_n: Optional[int] = Field(default=10, ge=1, le=50, description="每个分组取前N条（可选，默认10，最大50）")
    page: Optional[int] = Field(default=1, ge=1, description="页码（可选，默认1）")
    page_size: Optional[int] = Field(default=10, ge=1, le=50, description="每页分组数量（可选，默认10，最大50）")


class HotNewsResponse(BaseModel):
    """热门新闻响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="消息")
    data: List[HotNewsGroupItem] = Field(..., description="分组新闻列表")
    total_groups: int = Field(..., description="分组总数")
    page: int = Field(..., description="当前页码")
    page_size: int = Field(..., description="每页分组数量")


class TestCleanRequest(BaseModel):
    """新闻清洗测试请求"""
    news_id: int = Field(..., description="新闻ID", example=15)
    language: str = Field("auto", description="语言类型：auto-自动检测, chinese-中文, english-英文", example="auto")

    @model_validator(mode='after')
    def validate_language(self):
        if self.language not in ["auto", "chinese", "english"]:
            raise ValueError('language必须是auto、chinese或english')
        return self


class TestCleanResponse(BaseModel):
    """新闻清洗测试响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Dict[str, Any] = Field(..., description="响应数据")


class CleanUncleanedRequest(BaseModel):
    """批量清洗未清洗文章请求"""
    batch_size: int = Field(100, description="每批处理的文章数量", ge=1, le=500, example=100)
    limit: Optional[int] = Field(None, description="最多处理的文章数量，不填则处理所有", example=None)


class CleanUncleanedResponse(BaseModel):
    """批量清洗未清洗文章响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Dict[str, Any] = Field(..., description="响应数据")


class TranslateNewsRequest(BaseModel):
    """新闻翻译请求"""
    news_id: int = Field(..., description="新闻ID", example=15)


class TranslateNewsResponse(BaseModel):
    """新闻翻译响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[Dict[str, Any]] = Field(None, description="响应数据")


class TranslateTextRequest(BaseModel):
    """文本翻译请求"""
    title: Optional[str] = Field(None, description="文本标题", example="Sample title")
    content: str = Field(..., description="待翻译正文", example="Hello world")
    source_lang: str = Field('auto', description="源语言", example="en")
    target_lang: str = Field('zh', description="目标语言", example="zh")


class TranslateTextResponse(BaseModel):
    """文本翻译响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[Dict[str, Any]] = Field(None, description="响应数据")


class KMeansAnalysisRequest(BaseModel):
    """K-means聚类分析请求"""
    knowledge_base_id: int = Field(..., description="知识库ID", example=1)
    k_value: int = Field(..., ge=2, le=20, description="K值（聚类数量，必须≥2且≤20）", example=5)

    @model_validator(mode='after')
    def validate_k_value(self):
        """验证K值不能为1或0"""
        if self.k_value in [0, 1]:
            raise ValueError('K值不能为0或1，请选择2-20之间的数值')
        return self


class ClusterInfo(BaseModel):
    """聚类信息"""
    cluster_id: int = Field(..., description="聚类ID")
    document_count: int = Field(..., description="文档数量")
    keywords: List[str] = Field(..., description="关键词列表")
    sample_titles: List[str] = Field(..., description="示例标题")


class KMeansVisualizationData(BaseModel):
    """K-means可视化数据"""
    wordcloud_image: str = Field(..., description="词云图Base64编码")
    scatter_plot_image: str = Field(..., description="散点图Base64编码")
    clusters: List[ClusterInfo] = Field(..., description="聚类结果详情")


class KMeansAnalysisResponse(BaseModel):
    """K-means聚类分析响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[KMeansVisualizationData] = Field(None, description="可视化数据")


# ============================ 知识库相关模型 ============================

class KnowledgeBaseCreateRequest(BaseModel):
    """创建知识库请求"""
    name: str = Field(..., min_length=1, max_length=255, description="知识库名称")
    description: Optional[str] = Field(None, description="知识库描述")
    is_default: Optional[bool] = Field(False, description="是否设为默认知识库")


class KnowledgeBaseUpdateRequest(BaseModel):
    """更新知识库请求"""
    name: Optional[str] = Field(None, min_length=1, max_length=255, description="知识库名称")
    description: Optional[str] = Field(None, description="知识库描述")
    is_default: Optional[bool] = Field(None, description="是否设为默认知识库")


class KnowledgeBaseItem(BaseModel):
    """知识库项"""
    knowledge_base_id: int = Field(..., description="知识库业务ID（整型自增）")
    name: str = Field(..., description="知识库名称")
    description: Optional[str] = Field(None, description="知识库描述")
    is_default: bool = Field(False, description="是否为默认知识库")
    item_count: Optional[int] = Field(0, description="条目数量")
    created_at: Optional[str] = Field(None, description="创建时间")
    updated_at: Optional[str] = Field(None, description="更新时间")

    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }

    @classmethod
    def from_orm(cls, obj):
        """从ORM对象创建时，兼容旧的 from_orm 调用"""
        data = {
            'knowledge_base_id': obj.knowledge_base_id,
            'name': obj.name,
            'description': obj.description,
            'is_default': obj.is_default,
            'item_count': getattr(obj, 'item_count', 0),
            'created_at': obj.created_at.isoformat() if obj.created_at else None,
            'updated_at': obj.updated_at.isoformat() if obj.updated_at else None
        }
        return cls(**data)


class KnowledgeItemCreateRequest(BaseModel):
    """创建知识库条目请求"""
    knowledge_base_id: int = Field(..., description="知识库ID（整型自增）")
    title: str = Field(..., min_length=1, max_length=500, description="标题")
    content: str = Field(..., description="内容")
    source_type: str = Field("manual", description="来源类型：news-新闻文章，upload-文件上传，manual-手动添加")
    source_url: Optional[str] = Field(None, description="来源URL")
    source_title: Optional[str] = Field(None, description="来源标题")
    source_publisher: Optional[str] = Field(None, description="来源发布者")
    source_date: Optional[str] = Field(None, description="来源日期")
    file_name: Optional[str] = Field(None, description="文件名")
    file_size: Optional[int] = Field(None, description="文件大小")
    file_type: Optional[str] = Field(None, description="文件类型")
    news_id: Optional[int] = Field(None, description="关联新闻ID")
    external_content_id: Optional[int] = Field(None, description="关联外部内容 content_id（整型）")
    tags: Optional[List[str]] = Field(None, description="标签列表")


class KnowledgeItemUpdateRequest(BaseModel):
    """更新知识库条目请求"""
    title: Optional[str] = Field(None, min_length=1, max_length=500, description="标题")
    content: Optional[str] = Field(None, description="内容")
    tags: Optional[List[str]] = Field(None, description="标签列表")


class KnowledgeItem(BaseModel):
    """知识库条目"""
    item_id: int = Field(..., description="条目业务ID（整型自增）")
    knowledge_base_id: int = Field(..., description="知识库ID（整型自增）")
    title: str = Field(..., description="标题")
    content: str = Field(..., description="原始内容")
    clean_content: Optional[str] = Field(None, description="清洗后内容")
    source_type: str = Field(..., description="来源类型")
    source_url: Optional[str] = Field(None, description="来源URL")
    source_title: Optional[str] = Field(None, description="来源标题")
    source_publisher: Optional[str] = Field(None, description="来源发布者")
    source_date: Optional[str] = Field(None, description="来源日期")
    file_name: Optional[str] = Field(None, description="文件名")
    file_size: Optional[int] = Field(None, description="文件大小")
    file_type: Optional[str] = Field(None, description="文件类型")
    news_id: Optional[int] = Field(None, description="关联新闻ID")
    external_content_id: Optional[int] = Field(None, description="关联外部内容 content_id（整型）")
    tags: Optional[List[str]] = Field(None, description="标签列表")
    created_at: Optional[str] = Field(None, description="创建时间")
    updated_at: Optional[str] = Field(None, description="更新时间")
    region: Optional[str] = Field(None, description="地区")
    is_collected: bool = Field(True, description="是否已收藏")
    image_url: Optional[str] = Field(None, description="图片URL")
    image_data: Optional[str] = Field(None, description="图片Base64数据")

    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }

    @classmethod
    def from_orm(cls, obj):
        """从ORM对象创建时，正确处理tags字段和时间字段"""
        import json
        
        # 手动构建数据字典
        tags_value = None
        if obj.tags and isinstance(obj.tags, str):
            try:
                tags_value = json.loads(obj.tags)
            except:
                tags_value = None
        elif isinstance(obj.tags, list):
            tags_value = obj.tags
            
        data = {
            'item_id': obj.item_id,
            'knowledge_base_id': obj.knowledge_base_id,
            'title': obj.title,
            'content': obj.content,
            'clean_content': obj.clean_content,
            'source_type': obj.source_type,
            'source_url': obj.source_url,
            'source_title': obj.source_title,
            'source_publisher': obj.source_publisher,
            'source_date': obj.source_date,
            'file_name': obj.file_name,
            'file_size': obj.file_size,
            'file_type': obj.file_type,
            'news_id': obj.news_id,
            'external_content_id': obj.external_content_id,
            'tags': tags_value,
            'created_at': obj.created_at.isoformat() if obj.created_at else None,
            'updated_at': obj.updated_at.isoformat() if obj.updated_at else None,
            'image_url': None,  # 默认为None，在详情接口中动态填充
            'image_data': None  # 默认为None，在详情接口中动态填充
        }
        
        return cls(**data)


class CollectNewsRequest(BaseModel):
    """收藏新闻到知识库请求"""
    news_id: int = Field(..., description="新闻ID")
    knowledge_base_id: int = Field(..., description="目标知识库ID（整型自增）")


class KnowledgeBaseListResponse(BaseModel):
    """知识库列表响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: List[KnowledgeBaseItem] = Field(..., description="知识库列表")
    total: int = Field(..., description="总数")


class KnowledgeItemListResponse(BaseModel):
    """知识库条目列表响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: List[KnowledgeItem] = Field(..., description="条目列表")
    total: int = Field(..., description="总数")
    page: int = Field(..., description="当前页码")
    page_size: int = Field(..., description="每页数量")


class KnowledgeBaseResponse(BaseModel):
    """知识库操作响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[KnowledgeBaseItem] = Field(None, description="知识库信息")


class KnowledgeItemResponse(BaseModel):
    """知识库条目操作响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[KnowledgeItem] = Field(None, description="条目信息")


class CollectNewsResponse(BaseModel):
    """收藏新闻响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[KnowledgeItem] = Field(None, description="收藏的条目信息")


class BatchDeleteKnowledgeItemsRequest(BaseModel):
    """批量删除知识库条目请求"""
    source_knowledge_base_id: int = Field(..., description="源知识库ID")
    item_ids: List[int] = Field(..., description="要删除的条目ID列表")


class BatchDeleteKnowledgeItemsResponse(BaseModel):
    """批量删除知识库条目响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    deleted_count: int = Field(..., description="成功删除的数量")
    failed_ids: List[int] = Field(default=[], description="删除失败的ID列表")


class BatchMoveKnowledgeItemsRequest(BaseModel):
    """批量移动知识库条目请求"""
    source_knowledge_base_id: int = Field(..., description="源知识库ID")
    item_ids: List[int] = Field(..., description="要移动的条目ID列表")
    target_knowledge_base_id: int = Field(..., description="目标知识库ID")


class MoveResultItem(BaseModel):
    """移动结果条目"""
    item_id: int = Field(..., description="条目ID")
    success: bool = Field(..., description="是否成功")
    message: str = Field(..., description="结果信息")


class BatchMoveKnowledgeItemsResponse(BaseModel):
    """批量移动知识库条目响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    success_count: int = Field(..., description="成功移动的数量")
    failed_count: int = Field(..., description="移动失败的数量")
    results: List[MoveResultItem] = Field(..., description="每个条目的移动结果")


# ==================== 聚类分析相关 Schema ====================

class ClusterAnalysisRequest(BaseModel):
    """聚类分析请求"""
    knowledge_base_id: int = Field(..., description="知识库ID", example=1)
    algorithm: str = Field(default="kmeans", description="聚类算法：kmeans或dbscan", example="kmeans")

    # K-means参数
    k_value: Optional[int] = Field(None, description="K值（聚类数量，kmeans使用），不指定则自动计算", ge=2, le=20, example=5)

    # DBSCAN参数
    eps: Optional[float] = Field(
        None,
        description="DBSCAN的eps参数（邻域半径，余弦距离）。范围：0.3-1.0，推荐0.6-0.9。不指定则根据数据集大小自动设置",
        ge=0.3,
        le=1.0,
        example=0.8
    )
    min_samples: Optional[int] = Field(
        None,
        description="DBSCAN的min_samples参数（最小样本数）。范围：2-10，推荐2-5。不指定则根据数据集大小自动设置",
        ge=2,
        le=10,
        example=3
    )

    @validator('algorithm')
    def validate_algorithm(cls, v):
        if v not in ['kmeans', 'dbscan']:
            raise ValueError('algorithm必须是kmeans或dbscan')
        return v

    @validator('k_value')
    def validate_k_value(cls, v):
        if v is not None and (v < 2 or v > 20):
            raise ValueError('K值必须在2-20之间')
        return v


class ClusterInfo(BaseModel):
    """单个聚类信息"""
    cluster_id: int = Field(..., description="聚类ID")
    name: str = Field(..., description="聚类主题名称")
    article_count: int = Field(..., description="文章数量")
    keywords: List[Dict[str, Any]] = Field(..., description="关键词列表")
    representatives: List[Dict[str, Any]] = Field(..., description="代表性文章")


class ClusterAnalysisData(BaseModel):
    """聚类分析结果数据"""
    analysis_id: int = Field(..., description="分析ID")
    knowledge_base_id: int = Field(..., description="知识库ID")
    algorithm: str = Field(..., description="聚类算法：kmeans或dbscan")

    # K-means参数和结果
    k_value: Optional[int] = Field(None, description="K值（kmeans使用）")
    scatter_plot_data: Optional[List[Dict[str, Any]]] = Field(None, description="散点图数据（kmeans使用，包含节点坐标和聚类标签）")
    wordcloud_data: Optional[List[Dict[str, Any]]] = Field(None, description="词云图数据（kmeans使用，格式：[{name: 关键词, value: 权重}]）")
    bar_chart_data: Optional[Dict[str, Any]] = Field(None, description="柱状图数据（kmeans使用，格式：{categories: [类别], values: [数量]}）")

    # DBSCAN参数和结果
    eps: Optional[str] = Field(None, description="DBSCAN的eps参数")
    min_samples: Optional[int] = Field(None, description="DBSCAN的min_samples参数")
    total_clusters: Optional[int] = Field(None, description="聚类总数（不含噪声点）")
    noise_count: Optional[int] = Field(None, description="噪声点数量")
    macro_view_data: Optional[List[Dict[str, Any]]] = Field(None, description="宏观视图数据（dbscan使用，散点图坐标列表）")
    content_view_data: Optional[List[Dict[str, Any]]] = Field(None, description="内容视图数据（dbscan使用）")
    outlier_view_data: Optional[List[Dict[str, Any]]] = Field(None, description="独特视角数据（dbscan使用）")

    article_count: int = Field(..., description="分析的文章数量")
    clusters: List[ClusterInfo] = Field(..., description="聚类详情列表")
    status: str = Field(..., description="分析状态")
    created_at: datetime = Field(..., description="创建时间")
    completed_at: Optional[datetime] = Field(None, description="完成时间")

    # 分析概览相关字段
    task_id: Optional[str] = Field(None, description="综合分析任务ID")
    analysis_result_preview_id: Optional[str] = Field(None, description="分析结果预览ID")
    overview_content: Optional[str] = Field(None, description="概览内容文本")
    overview: Optional[str] = Field(None, description="简要分析概览")
    key_findings: Optional[str] = Field(None, description="基于数据总结核心分析结果")
    algorithm_insights: Optional[str] = Field(None, description="算法角度的分析")
    academic_value: Optional[str] = Field(None, description="对相关研究问题的初步价值")
    summary: Optional[str] = Field(None, description="整体摘要")


class ClusterAnalysisResponse(BaseModel):
    """聚类分析响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[ClusterAnalysisData] = Field(None, description="分析结果")


class ClusterAnalysisListItem(BaseModel):
    """聚类分析列表项"""
    analysis_id: int = Field(..., description="分析ID")
    knowledge_base_id: int = Field(..., description="知识库ID")
    knowledge_base_name: Optional[str] = Field(None, description="知识库名称")
    algorithm: str = Field(..., description="聚类算法")
    k_value: Optional[int] = Field(None, description="K值（kmeans使用）")
    eps: Optional[str] = Field(None, description="eps参数（dbscan使用）")
    min_samples: Optional[int] = Field(None, description="min_samples参数（dbscan使用）")
    article_count: int = Field(..., description="文章数量")
    status: str = Field(..., description="状态")
    created_at: datetime = Field(..., description="创建时间")
    completed_at: Optional[datetime] = Field(None, description="完成时间")


class ClusterAnalysisListResponse(BaseModel):
    """聚类分析列表响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: List[ClusterAnalysisListItem] = Field(..., description="分析列表")
    total: int = Field(..., description="总数")


# ==================== 公开可视化相关模型 ====================
class PublicVisualizationResponse(BaseModel):
    """公开可视化响应"""
    code: int = Field(..., description="状态码")
    data: Dict[str, Any] = Field(..., description="可视化数据")


# ======================== 情感分析相关 ========================

class SentimentAnalysisRequest(BaseModel):
    """情感分析请求"""
    knowledge_base_id: int = Field(..., description="知识库ID", example=1)


class SentimentAnalysisData(BaseModel):
    """情感分析数据"""
    analysis_id: int = Field(..., description="分析ID")
    knowledge_base_id: int = Field(..., description="知识库ID")
    article_count: int = Field(..., description="分析的文章数量")

    # ECharts 可视化数据
    sentiment_trend_data: Optional[Dict[str, Any]] = Field(
        None,
        description="情感演变堆叠面积图数据（按年-月/年-周聚合）。格式：{times: [], positive: [], negative: [], neutral: [], granularity: 'month'|'week', key_events: [{time, type, value, keywords, label}], data_quality: {time_points, time_span_days, total_articles, sentiment_distribution}}"
    )
    wordcloud_data: Optional[List[Dict[str, Any]]] = Field(None, description="词云图数据（语义着色）")
    articles_sentiment_data: Optional[List[Dict[str, Any]]] = Field(None, description="每篇文章的情感分析详情")

    status: str = Field(..., description="分析状态")
    created_at: datetime = Field(..., description="创建时间")
    completed_at: Optional[datetime] = Field(None, description="完成时间")

    # 分析概览相关字段
    task_id: Optional[str] = Field(None, description="综合分析任务ID")
    analysis_result_preview_id: Optional[str] = Field(None, description="分析结果预览ID")
    overview_content: Optional[str] = Field(None, description="概览内容文本")
    overview: Optional[str] = Field(None, description="简要分析概览")
    key_findings: Optional[str] = Field(None, description="基于数据总结核心分析结果")
    algorithm_insights: Optional[str] = Field(None, description="算法角度的分析")
    academic_value: Optional[str] = Field(None, description="对相关研究问题的初步价值")
    summary: Optional[str] = Field(None, description="整体摘要")


class SentimentAnalysisResponse(BaseModel):
    """情感分析响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: SentimentAnalysisData = Field(..., description="分析数据")


class SentimentAnalysisListItem(BaseModel):
    """情感分析列表项"""
    analysis_id: int = Field(..., description="分析ID")
    knowledge_base_id: int = Field(..., description="知识库ID")
    knowledge_base_name: Optional[str] = Field(None, description="知识库名称")
    article_count: int = Field(..., description="分析的文章数量")
    status: str = Field(..., description="分析状态")
    created_at: datetime = Field(..., description="创建时间")
    completed_at: Optional[datetime] = Field(None, description="完成时间")


class SentimentAnalysisListResponse(BaseModel):
    """情感分析列表响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: List[SentimentAnalysisListItem] = Field(..., description="分析列表")
    total: int = Field(..., description="总数")


# ======================== 回归分析相关 ========================

class RegressionAnalysisRequest(BaseModel):
    """回归分析请求"""
    knowledge_base_id: int = Field(..., description="知识库ID", example=1)
    y_var: str = Field(..., description="因变量", example="DataCount")
    x_vars: List[str] = Field(..., description="自变量列表", example=["ArticleLength", "SentimentScore"])
    algorithm: str = Field(default="auto", description="回归算法：auto/ols/logit/probit/poisson/nb", example="auto")

    @validator('algorithm')
    def validate_algorithm(cls, v):
        if v not in ['auto', 'ols', 'logit', 'probit', 'poisson', 'nb']:
            raise ValueError('algorithm必须是auto、ols、logit、probit、poisson或nb')
        return v


class RegressionAnalysisData(BaseModel):
    """回归分析结果数据"""
    analysis_id: int = Field(..., description="分析ID")
    knowledge_base_id: int = Field(..., description="知识库ID")
    y_var: str = Field(..., description="因变量")
    x_vars: List[str] = Field(..., description="自变量列表")
    algorithm: str = Field(..., description="回归算法")
    model_type: str = Field(..., description="使用的模型类型")
    r2: float = Field(..., description="R²或伪R²")
    n_obs: int = Field(..., description="样本量")



    # ECharts 可视化数据
    coefficient_chart_data: Optional[Dict[str, Any]] = Field(None, description="回归系数图数据")
    robustness_chart_data: Optional[Dict[str, Any]] = Field(None, description="稳健性对比图数据")
    marginal_chart_data: Optional[Dict[str, Any]] = Field(None, description="边际效应图数据")
    cooks_chart_data: Optional[Dict[str, Any]] = Field(None, description="Cook's Distance图数据")
    residual_chart_data: Optional[Dict[str, Any]] = Field(None, description="残差诊断图数据")

    interpretations: Optional[List[str]] = Field(None, description="分析解读")
    status: str = Field(..., description="分析状态")
    created_at: datetime = Field(..., description="创建时间")
    completed_at: Optional[datetime] = Field(None, description="完成时间")

    # 分析概览相关字段
    task_id: Optional[str] = Field(None, description="综合分析任务ID")
    analysis_result_preview_id: Optional[str] = Field(None, description="分析结果预览ID")
    overview_content: Optional[str] = Field(None, description="概览内容文本")
    overview: Optional[str] = Field(None, description="简要分析概览")
    key_findings: Optional[str] = Field(None, description="基于数据总结核心分析结果")
    algorithm_insights: Optional[str] = Field(None, description="算法角度的分析")
    academic_value: Optional[str] = Field(None, description="对相关研究问题的初步价值")
    summary: Optional[str] = Field(None, description="整体摘要")


class RegressionAnalysisResponse(BaseModel):
    """回归分析响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: RegressionAnalysisData = Field(..., description="分析数据")


class RegressionAnalysisListItem(BaseModel):
    """回归分析列表项"""
    analysis_id: int = Field(..., description="分析ID")
    knowledge_base_id: int = Field(..., description="知识库ID")
    knowledge_base_name: Optional[str] = Field(None, description="知识库名称")
    y_var: str = Field(..., description="因变量")
    x_vars: List[str] = Field(..., description="自变量列表")
    algorithm: str = Field(..., description="回归算法")
    model_type: str = Field(..., description="使用的模型类型")
    r2: float = Field(..., description="R²或伪R²")
    n_obs: int = Field(..., description="样本量")
    status: str = Field(..., description="分析状态")
    created_at: datetime = Field(..., description="创建时间")
    completed_at: Optional[datetime] = Field(None, description="完成时间")


class RegressionAnalysisListResponse(BaseModel):
    """回归分析列表响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: List[RegressionAnalysisListItem] = Field(..., description="分析列表")
    total: int = Field(..., description="总数")


# ======================== 社会网络分析相关 ========================
class BatchIds(BaseModel):
    """批量获取文章请求"""
    ids: List[int] = Field(..., description="文章ID列表")


class NetworkAnalysisResponse(BaseModel):
    """网络分析响应"""
    status: str = Field(..., description="状态：success/empty/error")
    analysis_id: Optional[int] = Field(None, description="分析ID")
    data: Optional[Dict[str, Any]] = Field(None, description="分析数据")
    message: Optional[str] = Field(None, description="错误或提示信息")
    article_ids: Optional[List[int]] = Field(None, description="分析使用的文章ID列表")

    # 分析概览相关字段
    task_id: Optional[str] = Field(None, description="综合分析任务ID")
    analysis_result_preview_id: Optional[str] = Field(None, description="分析结果预览ID")
    overview_content: Optional[str] = Field(None, description="概览内容文本")
    overview: Optional[str] = Field(None, description="简要分析概览")
    key_findings: Optional[Any] = Field(None, description="基于数据总结核心分析结果")
    algorithm_insights: Optional[Any] = Field(None, description="算法角度的分析")
    academic_value: Optional[Any] = Field(None, description="对相关研究问题的初步价值")
    summary: Optional[Any] = Field(None, description="整体摘要")

    class Config:
        json_schema_extra = {
            "example": {
                "status": "success",
                "analysis_id": 1,
                "data": {
                    "title": "社会网络分析",
                    "nodes": [{"name": "中国", "symbolSize": 30, "category": 0}],
                    "links": [{"source": "中国", "target": "美国", "value": 5}],
                    "categories": [{"name": "国家"}],
                    "summary": {"nodes": 100, "edges": 200},
                    "detected_domain": "international"
                },
                "article_ids": [1, 2, 3, 4],
                "message": None
            }
        }

class ArticleInfo(BaseModel):
    """文章信息"""
    article_id: int = Field(..., description="文章ID")
    title: str = Field(..., description="文章标题")

class ArticlesBatchResponse(BaseModel):
    """批量文章响应"""
    status: str = Field(..., description="状态：success/error")
    articles: List[ArticleInfo] = Field(default_factory=list, description="文章列表")
    
    class Config:
        json_schema_extra = {
            "example": {
                "status": "success",
                "articles": [
                    {"article_id": 1, "title": "中美关系新进展"},
                    {"article_id": 2, "title": "全球经济复苏趋势"}
                ]
            }
        }

class ArticleDetailResponse(BaseModel):
    """文章详情响应"""
    id: int = Field(..., description="文章ID")
    content: str = Field(..., description="文章内容")
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": 1,
                "content": "中美两国领导人会晤，就双边关系达成重要共识..."
            }
        }        










# ======================== 个人中心相关 ========================

# 预定义的研究领域列表
RESEARCH_FIELDS = ["经济", "金融", "公共管理", "语言学", "国际关系", "军事", "政治"]


class UserProfileUpdateRequest(BaseModel):
    """用户个人资料更新请求"""
    nickname: Optional[str] = Field(None, description="昵称（10字以内）", example="张三")
    email: Optional[str] = Field(None, description="邮箱地址", example="zhangsan@example.com")
    research_field: Optional[str] = Field(None, description="研究领域（可选：经济、金融、公共管理、语言学、国际关系、军事、政治，或自定义）", example="经济")
    bio: Optional[str] = Field(None, description="个人简介（200字以内）", example="从事经济学研究多年，专注于宏观经济分析")
    institution: Optional[str] = Field(None, description="所属机构", example="北京大学经济学院")

    @validator('nickname')
    def validate_nickname(cls, v):
        if v is not None:
            if len(v) > 10:
                raise ValueError('昵称不能超过10个字符')
        return v

    @validator('email')
    def validate_email(cls, v):
        if v is not None:
            import re
            email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            if not re.match(email_pattern, v):
                raise ValueError('邮箱格式不正确')
        return v

    @validator('bio')
    def validate_bio(cls, v):
        if v is not None:
            if len(v) > 200:
                raise ValueError('个人简介不能超过200个字符')
        return v

    @validator('institution')
    def validate_institution(cls, v):
        if v is not None:
            if len(v) > 100:
                raise ValueError('所属机构不能超过100个字符')
        return v


class UserProfileData(BaseModel):
    """用户个人资料数据"""
    user_id: int = Field(..., description="用户ID")
    phone: str = Field(..., description="手机号")
    nickname: Optional[str] = Field(None, description="昵称")
    email: Optional[str] = Field(None, description="邮箱地址")
    research_field: Optional[str] = Field(None, description="研究领域")
    avatar_url: Optional[str] = Field(None, description="头像URL")
    bio: Optional[str] = Field(None, description="个人简介")
    institution: Optional[str] = Field(None, description="所属机构")
    created_at: datetime = Field(..., description="账号创建时间")
    updated_at: Optional[datetime] = Field(None, description="资料更新时间")


class UserProfileResponse(BaseModel):
    """用户个人资料响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[UserProfileData] = Field(None, description="用户资料数据")


class UserAvatarUploadResponse(BaseModel):
    """用户头像上传响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[Dict[str, str]] = Field(None, description="头像URL信息")


class ResearchFieldListResponse(BaseModel):
    """研究领域列表响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: List[str] = Field(..., description="研究领域列表")


# ======================== 模型配置相关 ========================

class ModelConfigCreateRequest(BaseModel):
    """创建模型配置请求"""
    provider: str = Field(..., description="模型供应商", example="minimax")
    model_name: str = Field(..., description="模型名称", example="MiniMax-M2.7")
    api_key: str = Field(..., description="API Key", example="your-api-key")
    base_url: Optional[str] = Field(None, description="Base URL", example="https://api.minimax.chat")
    is_default: Optional[bool] = Field(False, description="是否设为默认模型")


class ModelConfigUpdateRequest(BaseModel):
    """更新模型配置请求"""
    provider: Optional[str] = Field(None, description="模型供应商")
    model_name: Optional[str] = Field(None, description="模型名称")
    api_key: Optional[str] = Field(None, description="API Key")
    base_url: Optional[str] = Field(None, description="Base URL")
    is_default: Optional[bool] = Field(None, description="是否设为默认模型")


class ModelConfigItem(BaseModel):
    """模型配置项"""
    id: int = Field(..., description="配置ID")
    provider: str = Field(..., description="模型供应商")
    model_name: str = Field(..., description="模型名称")
    api_key: str = Field(..., description="API Key")
    base_url: Optional[str] = Field(None, description="Base URL")
    is_default: bool = Field(False, description="是否为默认模型")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")

    class Config:
        from_attributes = True


class ModelConfigResponse(BaseModel):
    """模型配置响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[ModelConfigItem] = Field(None, description="模型配置信息")


class ModelConfigListResponse(BaseModel):
    """模型配置列表响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: List[ModelConfigItem] = Field(..., description="模型配置列表")
    total: int = Field(..., description="总数")


class ModelSelectRequest(BaseModel):
    """模型选择请求"""
    model_id: Optional[int] = Field(None, description="模型配置ID，不提供则使用默认模型")


class ModelSelectResponse(BaseModel):
    """模型选择响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[ModelConfigItem] = Field(None, description="选中的模型配置")


class ReportSaveData(BaseModel):
    """保存报告标题数据"""
    report_id: int = Field(..., description="报告ID")
    title: str = Field(..., description="报告标题")
    knowledge_base_id: int = Field(..., description="知识库ID")


class ReportSaveResponse(BaseModel):
    """保存报告标题响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[ReportSaveData] = Field(None, description="保存结果")


class ReportHistoryItem(BaseModel):
    """报告历史记录项"""
    report_id: int = Field(..., description="报告ID")
    title: Optional[str] = Field(None, description="报告标题")
    knowledge_base_id: int = Field(..., description="知识库ID")
    analysis_goal: str = Field(..., description="分析目标")
    report_content: str = Field(..., description="报告内容")
    document_count: int = Field(..., description="文档数量")
    overview_count: int = Field(..., description="概览数量")
    generated_at: Optional[str] = Field(None, description="生成时间")


class ReportHistoryData(BaseModel):
    """报告历史数据"""
    reports: List[ReportHistoryItem] = Field(..., description="报告列表")
    total: int = Field(..., description="总数")


class ReportHistoryResponse(BaseModel):
    """报告历史响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[ReportHistoryData] = Field(None, description="报告历史数据")


# ======================== 个人可视化相关 ========================

DEFAULT_AREA_TAGS = ["政治", "经济", "社会治理"]


class PersonalVisualizationSaveRequest(BaseModel):
    """个人可视化保存请求"""
    task_id: str = Field(..., description="综合分析任务ID")
    title: str = Field(..., min_length=1, max_length=255, description="可视化标题")
    area: Optional[str] = Field(None, description="分类标签（可选，默认为政治、经济、社会治理三个分类标签之一）")


class PersonalVisualizationSaveData(BaseModel):
    """个人可视化保存响应数据"""
    visualization_ids: List[int] = Field(..., description="可视化ID列表")
    title: str = Field(..., description="可视化标题")
    area: str = Field(..., description="分类标签")
    algorithm_results: Dict[str, Any] = Field(..., description="所有算法的可视化图数据")
    llm_analysis: Optional[Dict[str, Any]] = Field(None, description="分析结果概览数据")


class PersonalVisualizationSaveResponse(BaseModel):
    """个人可视化保存响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[PersonalVisualizationSaveData] = Field(None, description="保存结果")


class PersonalVisualizationItem(BaseModel):
    """个人可视化项"""
    visualization_id: int = Field(..., description="可视化ID")
    algorithm: str = Field(..., description="算法类型")
    title: str = Field(..., description="可视化标题")
    area: Optional[str] = Field(None, description="分类标签")
    chart_data: Optional[Dict[str, Any]] = Field(None, description="图表数据")
    knowledge_base_id: int = Field(..., description="知识库ID")
    knowledge_base_name: Optional[str] = Field(None, description="知识库名称")
    created_at: Optional[str] = Field(None, description="创建时间")
    llm_analysis: Optional[Dict[str, Any]] = Field(None, description="分析结果概览数据")

    class Config:
        from_attributes = True


class PersonalVisualizationListData(BaseModel):
    """个人可视化列表数据"""
    visualizations: List[PersonalVisualizationItem] = Field(..., description="可视化列表")
    total: int = Field(..., description="总数")


class PersonalVisualizationListResponse(BaseModel):
    """个人可视化列表响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[PersonalVisualizationListData] = Field(None, description="可视化列表数据")


class PersonalVisualizationDeleteResponse(BaseModel):
    """删除可视化响应"""
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[dict] = Field(None, description="删除结果")



