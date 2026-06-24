# main.py - FastAPI应用主文件
from fastapi import FastAPI, Depends, HTTPException, status, Query, UploadFile, File, WebSocket, WebSocketDisconnect  # type: ignore
from fastapi.middleware.cors import CORSMiddleware  # type: ignore
from fastapi.staticfiles import StaticFiles  # type: ignore
from fastapi.responses import StreamingResponse  # type: ignore
from sqlalchemy import text  # type: ignore
from sqlalchemy.orm import Session  # type: ignore
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any
import os
import re
import logging
from pydantic import BaseModel
import json
import asyncio

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

from config.database import get_db, init_db, engine
from models.models import User, Admin, VerificationCode, News, NewsInfo, NewsParam, SiteData, ExternalContent, KnowledgeBase, KnowledgeItem as KnowledgeItemModel, ClusterAnalysis, NewsCollection, SentimentAnalysis, AnalysisOverview, RetrievalResult, RegressionAnalysis, UserDetail, UserModelConfig, PublicVisualization, AnalysisTask, AnalysisSubtask, PersonalVisualization, UserLoginLog
from utils.news_cleaner import NewsCleaner
from utils.baidu_translate_client import BaiduTranslateClient
from services.hermes_crawler_service import (
    check_user_intent, call_hermes_crawler,
    save_articles_to_kb, get_search_sources
)

# ======================== 文件上传配置 ========================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB

# 创建上传目录
os.makedirs(UPLOAD_DIR, exist_ok=True)

# ======================== 头像上传配置 ========================
AVATAR_DIR = os.path.join(os.path.dirname(BASE_DIR), "images")
AVATAR_ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "gif", "webp"}
AVATAR_MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB
SERVER_HOST = "43.139.48.60"
SERVER_PORT = "5000"

# 创建头像上传目录
os.makedirs(AVATAR_DIR, exist_ok=True)

# K-means分析相关导入
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
import matplotlib

# 文件上传相关导入
import os
import json
import time
import pymysql
from docx import Document
from io import BytesIO
from PIL import Image

# OCR和PDF处理库
try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

# OCR引擎延迟加载（只在需要时才初始化，避免启动时崩溃）
ocr_reader = None

def get_ocr_reader():
    """获取OCR引擎实例（延迟加载）"""
    global ocr_reader
    if ocr_reader is None and EASYOCR_AVAILABLE:
        try:
            logger.info("正在初始化EasyOCR...")
            ocr_reader = easyocr.Reader(['ch_sim', 'en'], gpu=False)
            logger.info("EasyOCR初始化成功")
        except Exception as e:
            logger.error(f"EasyOCR初始化失败: {e}")
            ocr_reader = None
    return ocr_reader
matplotlib.use('Agg')  # 使用非GUI后端
import matplotlib.pyplot as plt
import seaborn as sns
from wordcloud import WordCloud
import base64
from io import BytesIO
import jieba
import re
from typing import List

# ======================== API Key 加密配置 ========================
from cryptography.fernet import Fernet
import base64

# 从环境变量获取加密密钥，如果没有则生成一个（生产环境应该从环境变量读取）
API_KEY_ENCRYPTION_KEY = os.environ.get("API_KEY_ENCRYPTION_KEY")
if not API_KEY_ENCRYPTION_KEY:
    # 生成一个固定的密钥（仅用于开发环境，生产环境应该使用环境变量）
    API_KEY_ENCRYPTION_KEY = "your-secret-encryption-key-32bytes-long!!!"

# 确保密钥是32字节长度，并进行base64编码
def get_encryption_key():
    """获取加密密钥"""
    key = API_KEY_ENCRYPTION_KEY.encode('utf-8')
    # 使用SHA256生成固定长度的密钥
    import hashlib
    key_hash = hashlib.sha256(key).digest()
    return base64.urlsafe_b64encode(key_hash)

# 创建Fernet加密实例
_fernet = Fernet(get_encryption_key())

def encrypt_api_key(api_key: str) -> str:
    """加密API Key"""
    if not api_key:
        return api_key
    try:
        encrypted = _fernet.encrypt(api_key.encode('utf-8'))
        return encrypted.decode('utf-8')
    except Exception as e:
        logger.error(f"加密API Key失败: {e}")
        return api_key

def decrypt_api_key(encrypted_key: str) -> str:
    """解密API Key"""
    if not encrypted_key:
        return encrypted_key
    try:
        decrypted = _fernet.decrypt(encrypted_key.encode('utf-8'))
        return decrypted.decode('utf-8')
    except Exception as e:
        logger.error(f"解密API Key失败: {e}")
        return encrypted_key

def mask_api_key(api_key: str) -> str:
    """隐藏API Key，只显示前4位和后4位"""
    if not api_key or len(api_key) < 8:
        return "****"
    return f"{api_key[:4]}****{api_key[-4:]}"

from models.schemas import (
    SendCodeRequest, SendCodeResponse,
    VerifyCodeRequest, VerifyCodeResponse,
    RegisterRequest, RegisterResponse,
    UserLoginRequest, UserLoginResponse,
    ResetPasswordRequest, ResetPasswordResponse,  # 找回密码相关
    AdminLoginRequest, AdminLoginResponse,
    ClusteringJobRequest, ClusteringJobResponse,
    ClusteringJobStatusResponse, ClusteringJobListResponse,
    UserListResponse, AdminListResponse, VerificationCodeListResponse,
    UserInfo, AdminInfo, VerificationCodeInfo,
    NewsSearchRequest, NewsListResponse, NewsDetailResponse, NewsListItem, NewsDetailItem,
    CrawlRequest, CrawlResponse,
    HotNewsRequest, HotNewsResponse, HotNewsGroupItem,
    TestCleanRequest, TestCleanResponse,
    CleanUncleanedRequest, CleanUncleanedResponse,
    TranslateNewsRequest, TranslateNewsResponse, TranslateTextRequest, TranslateTextResponse,
    KMeansAnalysisRequest, KMeansAnalysisResponse, KMeansVisualizationData, ClusterInfo,
    # 知识库相关
    KnowledgeBaseCreateRequest, KnowledgeBaseItem,
    KnowledgeItemCreateRequest, KnowledgeItemUpdateRequest, KnowledgeItem,
    CollectNewsRequest,
    KnowledgeBaseListResponse, KnowledgeItemListResponse,
    KnowledgeBaseResponse, KnowledgeItemResponse, CollectNewsResponse,
    BatchDeleteKnowledgeItemsRequest, BatchDeleteKnowledgeItemsResponse,
    BatchMoveKnowledgeItemsRequest, BatchMoveKnowledgeItemsResponse, MoveResultItem,
    # 聚类分析相关
    ClusterAnalysisRequest, ClusterAnalysisResponse, ClusterAnalysisData,
    ClusterAnalysisListResponse, ClusterAnalysisListItem,
    # 情感分析相关
    SentimentAnalysisRequest, SentimentAnalysisResponse, SentimentAnalysisData,
    SentimentAnalysisListResponse, SentimentAnalysisListItem,
    # 回归分析相关
    RegressionAnalysisRequest, RegressionAnalysisResponse, RegressionAnalysisData,
    RegressionAnalysisListResponse, RegressionAnalysisListItem,
    # 个人中心相关
    UserProfileUpdateRequest, UserProfileResponse, UserProfileData,
    UserAvatarUploadResponse, ResearchFieldListResponse, RESEARCH_FIELDS,
    # 模型配置相关
    ModelConfigCreateRequest, ModelConfigItem, ModelConfigListResponse,
    # 公开可视化相关
    PublicVisualizationResponse,
    # 报告相关
    ReportSaveResponse, ReportSaveData, ReportHistoryResponse, ReportHistoryItem, ReportHistoryData,
    # 个人可视化相关
    PersonalVisualizationSaveRequest, PersonalVisualizationSaveResponse, PersonalVisualizationSaveData,
    PersonalVisualizationItem, PersonalVisualizationListResponse, PersonalVisualizationListData,
    PersonalVisualizationDeleteResponse,
    # 社会网络分析相关
    BatchIds, NetworkAnalysisResponse, ArticlesBatchResponse, ArticleInfo, ArticleDetailResponse
)

# 分析结果概览相关模型
class AnalysisOverviewRequest(BaseModel):
    knowledge_base_id: int
    algorithms: List[str]
    algorithm_params: Dict
    llm_api_key: Optional[str] = None

class AnalysisOverviewByTaskRequest(BaseModel):
    task_id: str
    llm_api_key: Optional[str] = None

class AnalysisOverviewResponse(BaseModel):
    code: int
    message: str
    data: Optional[Dict] = None

class AnalysisOverviewListResponse(BaseModel):
    code: int
    message: str
    data: List[Dict]
# ==================== 保存分析概览相关模型 ====================
class SaveAnalysisOverviewRequest(BaseModel):
    id: int
    title: Optional[str] = None

class SaveAnalysisOverviewResponse(BaseModel):
    code: int
    message: str
    data: Optional[Dict] = None


# ==================== 报告生成相关模型 ====================
class ReportGenerateRequest(BaseModel):
    knowledge_base_id: int
    analysis_goal: str
    analysis_result_preview_ids: List[str] = []
    llm_api_key: Optional[str] = None

class ReportGenerateRequestWithModel(BaseModel):
    knowledge_base_id: int
    analysis_goal: str
    analysis_result_preview_ids: List[str] = []
    model_config_id: Optional[int] = None
    stream: Optional[bool] = False

class ReportGenerateResponse(BaseModel):
    code: int
    message: str
    data: Optional[Dict] = None

# ==================== 搜索相关模型 ====================
class SearchResultItem(BaseModel):
    title: str

class SearchResponse(BaseModel):
    code: int
    message: str
    data: List[SearchResultItem]

from config.auth import (
    create_access_token, create_verification_token,
    verify_verification_token, verify_token
)
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

# 创建FastAPI应用
app = FastAPI(
    title="文科实验平台",
    description="用户注册、登录和管理员登录接口",
    version="1.0.0"
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载静态文件目录（用于提供SVG图表）
STATIC_DIR = os.path.join(BASE_DIR, "static")
os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# ======================== 知砚Agent路由 ========================
try:
    from agent.api import router as agent_router
    app.include_router(agent_router)
    logger.info("知砚Agent路由已注册: /api/agent/*")
except Exception as e:
    import traceback
    logger.warning(f"知砚Agent路由注册失败: {e}")
    traceback.print_exc()

# JWT认证
security = HTTPBearer()

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    """获取当前登录用户"""
    token = credentials.credentials
    payload = verify_token(token)

    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的访问令牌",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="令牌中缺少用户ID",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 查询用户
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户已被禁用",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False)),
    db: Session = Depends(get_db)
) -> Optional[User]:
    """获取当前登录用户（可选，未登录时返回None）"""
    if not credentials:
        return None

    try:
        token = credentials.credentials
        payload = verify_token(token)
        if not payload:
            return None

        user_id = payload.get("sub")
        if not user_id:
            return None

        user = db.query(User).filter(User.id == int(user_id)).first()
        if not user or not user.is_active:
            return None

        return user
    except:
        return None


# 初始化数据库
@app.on_event("startup")
async def startup_event():
    """应用启动时初始化数据库和定时任务"""
    init_db()

    try:
        from services.article_semantic_search_service import article_semantic_search_service
        article_semantic_search_service.warmup_background()
        logger.info("已启动 ChromaDB 文章语义索引后台预热")
    except Exception as e:
        logger.warning(f"启动 ChromaDB 文章语义索引预热失败: {e}")

    # 创建默认管理员账号（如果不存在）
    db = next(get_db())
    admin = db.query(Admin).filter(Admin.username == "admin").first()
    if not admin:
        default_admin = Admin(
            username="admin",
            password_hash=Admin.hash_password("admin123")
        )
        db.add(default_admin)
        db.commit()
        print("默认管理员账号已创建: admin / admin123")
    db.close()

    # 启动定时任务调度器
    try:
        from scheduler_service import scheduler_service
        scheduler_service.start()
        print("定时任务调度器已启动")
    except Exception as e:
        print(f"启动定时任务调度器失败: {e}")


@app.get("/")
async def root():
    """根路径"""
    return {
        "message": "文科实验平台",
        "version": "1.0.0",
        "docs": "/docs"
    }


@app.post("/api/user/send-code", response_model=SendCodeResponse, tags=["用户注册"])
async def send_verification_code(request: SendCodeRequest, db: Session = Depends(get_db)):
    """
    发送验证码（用户注册）
    
    - **phone**: 手机号（11位数字）
    """
    # 检查手机号是否已注册
    existing_user = db.query(User).filter(User.phone == request.phone).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该手机号已注册"
        )
    
    # 生成验证码
    code = VerificationCode.generate_code()
    
    # 删除该手机号之前的验证码
    db.query(VerificationCode).filter(
        VerificationCode.phone == request.phone,
        VerificationCode.purpose == "register"
    ).delete()
    
    # 创建新验证码记录
    verification_code = VerificationCode(
        phone=request.phone,
        code=code,
        expires_at=datetime.utcnow() + timedelta(minutes=5),  # 5分钟有效
        purpose="register"
    )
    db.add(verification_code)
    db.commit()
    
    # 这里应该调用短信服务发送验证码，目前模拟
    logger.info("=" * 60)
    logger.info(f"📱 验证码发送 - 手机号: {request.phone}")
    logger.info(f"🔐 验证码: {code}")
    logger.info(f"⏰ 有效期: 5分钟")
    logger.info("=" * 60)
    print(f"\n{'='*60}")
    print(f"📱 验证码发送 - 手机号: {request.phone}")
    print(f"🔐 验证码: {code}")
    print(f"⏰ 有效期: 5分钟")
    print(f"{'='*60}\n")
    
    return SendCodeResponse(
        code=200,
        message="验证码发送成功",
        data={"expires_in": 300, "code": code}  # 开发环境：直接在响应中包含验证码
    )


@app.post("/api/user/verify-code", response_model=VerifyCodeResponse, tags=["用户注册"])
async def verify_code(request: VerifyCodeRequest, db: Session = Depends(get_db)):
    """
    验证验证码（用户注册）
    
    - **phone**: 手机号
    - **code**: 验证码（6位数字）
    - **purpose**: 用途（register-注册, login-登录）
    """
    # 查找验证码记录
    verification = db.query(VerificationCode).filter(
        VerificationCode.phone == request.phone,
        VerificationCode.code == request.code,
        VerificationCode.purpose == request.purpose,
        VerificationCode.is_used == False
    ).first()
    
    if not verification:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="验证码错误或已过期"
        )
    
    # 检查是否过期
    if datetime.utcnow() > verification.expires_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="验证码已过期"
        )
    
    # 标记为已使用
    verification.is_used = True
    db.commit()
    
    # 如果是注册流程，生成验证令牌
    token = None
    if request.purpose == "register":
        token = create_verification_token(request.phone)
    
    return VerifyCodeResponse(
        code=200,
        message="验证码验证成功",
        data={"phone": request.phone},
        token=token
    )


@app.post("/api/user/register", response_model=RegisterResponse, tags=["用户注册"])
async def register(request: RegisterRequest, db: Session = Depends(get_db)):
    """
    用户注册（设置密码）
    
    - **phone**: 手机号
    - **password**: 密码（6-20位）
    - **token**: 验证令牌（从验证验证码接口获取）
    """
    # 验证令牌
    phone = verify_verification_token(request.token)
    if not phone or phone != request.phone:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="验证令牌无效或已过期"
        )
    
    # 检查用户是否已存在
    existing_user = db.query(User).filter(User.phone == request.phone).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该手机号已注册"
        )
    
    # 创建新用户
    new_user = User(
        phone=request.phone,
        password_hash=User.hash_password(request.password)
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    return RegisterResponse(
        code=200,
        message="注册成功",
        data={
            "phone": new_user.phone,
            "user_id": new_user.id
        }
    )


@app.post("/api/user/login", response_model=UserLoginResponse, tags=["用户登录"])
async def user_login(request: UserLoginRequest, db: Session = Depends(get_db)):
    """
    用户登录
    
    支持两种登录方式：
    1. **密码登录**: login_type="password", 需要提供password
    2. **验证码登录**: login_type="code", 需要提供code（先调用发送验证码接口，purpose="login"）
    
    - **phone**: 手机号
    - **login_type**: 登录类型（password/code）
    """
    # 查找用户
    user = db.query(User).filter(User.phone == request.phone).first()
    
    if request.login_type == "password":
        # 密码登录
        if not request.password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="密码登录需要提供password参数"
            )
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="手机号或密码错误"
            )
        
        if not user.verify_password(request.password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="手机号或密码错误"
            )
        
        # 生成访问令牌
        access_token = create_access_token(data={"sub": str(user.id), "type": "user", "phone": user.phone})
        
        # 记录登录日志
        try:
            login_log = UserLoginLog(
                user_id=user.id,
                login_success=True
            )
            db.add(login_log)
            db.commit()
        except Exception as e:
            logger.error(f"记录登录日志失败: {e}")
            db.rollback()
        
        return UserLoginResponse(
            code=200,
            message="登录成功",
            data={
                "user_id": user.id,
                "phone": user.phone
            },
            token=access_token
        )
    
    elif request.login_type == "code":
        # 验证码登录
        if not request.code:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="验证码登录需要提供code参数"
            )
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="用户不存在"
            )
        
        # 验证验证码
        verification = db.query(VerificationCode).filter(
            VerificationCode.phone == request.phone,
            VerificationCode.code == request.code,
            VerificationCode.purpose == "login",
            VerificationCode.is_used == False
        ).first()
        
        if not verification:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="验证码错误或已过期"
            )
        
        if datetime.utcnow() > verification.expires_at:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="验证码已过期"
            )
        
        # 标记验证码为已使用
        verification.is_used = True
        db.commit()
        
        # 生成访问令牌
        access_token = create_access_token(data={"sub": str(user.id), "type": "user", "phone": user.phone})
        
        # 记录登录日志
        try:
            login_log = UserLoginLog(
                user_id=user.id,
                login_success=True
            )
            db.add(login_log)
            db.commit()
        except Exception as e:
            logger.error(f"记录登录日志失败: {e}")
            db.rollback()
        
        return UserLoginResponse(
            code=200,
            message="登录成功",
            data={
                "user_id": user.id,
                "phone": user.phone
            },
            token=access_token
        )


@app.post("/api/user/send-login-code", response_model=SendCodeResponse, tags=["用户登录"])
async def send_login_code(request: SendCodeRequest, db: Session = Depends(get_db)):
    """
    发送登录验证码
    
    - **phone**: 手机号（11位数字）
    """
    # 检查用户是否存在
    user = db.query(User).filter(User.phone == request.phone).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    # 生成验证码
    code = VerificationCode.generate_code()
    
    # 删除该手机号之前的登录验证码
    db.query(VerificationCode).filter(
        VerificationCode.phone == request.phone,
        VerificationCode.purpose == "login"
    ).delete()
    
    # 创建新验证码记录
    verification_code = VerificationCode(
        phone=request.phone,
        code=code,
        expires_at=datetime.utcnow() + timedelta(minutes=5),  # 5分钟有效
        purpose="login"
    )
    db.add(verification_code)
    db.commit()
    
    # 这里应该调用短信服务发送验证码，目前模拟
    logger.info("=" * 60)
    logger.info(f"📱 登录验证码发送 - 手机号: {request.phone}")
    logger.info(f"🔐 验证码: {code}")
    logger.info(f"⏰ 有效期: 5分钟")
    logger.info("=" * 60)
    print(f"\n{'='*60}")
    print(f"📱 登录验证码发送 - 手机号: {request.phone}")
    print(f"🔐 验证码: {code}")
    print(f"⏰ 有效期: 5分钟")
    print(f"{'='*60}\n")
    
    return SendCodeResponse(
        code=200,
        message="验证码发送成功",
        data={"expires_in": 300, "code": code}  # 开发环境：直接在响应中包含验证码
    )


@app.post("/api/user/send-reset-code", response_model=SendCodeResponse, tags=["找回密码"])
async def send_reset_password_code(request: SendCodeRequest, db: Session = Depends(get_db)):
    """
    发送重置密码验证码
    
    - **phone**: 手机号（11位数字）
    
    用户忘记密码时，通过此接口发送验证码到手机
    """
    # 检查用户是否存在
    user = db.query(User).filter(User.phone == request.phone).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="该手机号未注册"
        )
    
    # 生成验证码
    code = VerificationCode.generate_code()
    
    # 删除该手机号之前的重置密码验证码
    db.query(VerificationCode).filter(
        VerificationCode.phone == request.phone,
        VerificationCode.purpose == "reset_password"
    ).delete()
    
    # 创建新验证码记录
    verification_code = VerificationCode(
        phone=request.phone,
        code=code,
        expires_at=datetime.utcnow() + timedelta(minutes=5),  # 5分钟有效
        purpose="reset_password"
    )
    db.add(verification_code)
    db.commit()
    
    # 这里应该调用短信服务发送验证码，目前模拟
    logger.info("=" * 60)
    logger.info(f"📱 重置密码验证码发送 - 手机号: {request.phone}")
    logger.info(f"🔐 验证码: {code}")
    logger.info(f"⏰ 有效期: 5分钟")
    logger.info("=" * 60)
    print(f"\n{'='*60}")
    print(f"📱 重置密码验证码发送 - 手机号: {request.phone}")
    print(f"🔐 验证码: {code}")
    print(f"⏰ 有效期: 5分钟")
    print(f"{'='*60}\n")
    
    return SendCodeResponse(
        code=200,
        message="验证码发送成功",
        data={"expires_in": 300, "code": code}  # 开发环境：直接在响应中包含验证码
    )


@app.post("/api/user/reset-password", response_model=ResetPasswordResponse, tags=["找回密码"])
async def reset_password(request: ResetPasswordRequest, db: Session = Depends(get_db)):
    """
    重置密码（找回密码）
    
    - **phone**: 手机号
    - **code**: 验证码（从发送重置密码验证码接口获取）
    - **new_password**: 新密码（6-20位）
    
    验证手机验证码后，设置新密码
    """
    # 检查用户是否存在
    user = db.query(User).filter(User.phone == request.phone).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="该手机号未注册"
        )
    
    # 验证验证码
    verification = db.query(VerificationCode).filter(
        VerificationCode.phone == request.phone,
        VerificationCode.code == request.code,
        VerificationCode.purpose == "reset_password",
        VerificationCode.is_used == False
    ).first()
    
    if not verification:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="验证码错误或已过期"
        )
    
    # 检查是否过期
    if datetime.utcnow() > verification.expires_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="验证码已过期，请重新获取"
        )
    
    # 标记验证码为已使用
    verification.is_used = True
    
    # 更新用户密码
    user.password_hash = User.hash_password(request.new_password)
    
    db.commit()
    
    logger.info(f"✅ 用户 {request.phone} 密码重置成功")
    
    return ResetPasswordResponse(
        code=200,
        message="密码重置成功，请使用新密码登录",
        data={"phone": request.phone}
    )


@app.post("/api/admin/login", response_model=AdminLoginResponse, tags=["管理员登录"])
async def admin_login(request: AdminLoginRequest, db: Session = Depends(get_db)):
    """
    管理员登录
    
    - **username**: 管理员账号
    - **password**: 密码
    
    默认管理员账号: admin / admin123
    """
    # 查找管理员
    admin = db.query(Admin).filter(Admin.username == request.username).first()
    
    if not admin:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="账号或密码错误"
        )
    
    if not admin.verify_password(request.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="账号或密码错误"
        )
    
    if not admin.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="账号已被禁用"
        )
    
    # 生成访问令牌
    access_token = create_access_token(data={"sub": str(admin.id), "type": "admin", "username": admin.username})
    
    return AdminLoginResponse(
        code=200,
        message="登录成功",
        data={
            "admin_id": admin.id,
            "username": admin.username
        },
        token=access_token
    )


# ==================== 管理端用户管理接口 ====================

@app.get("/api/admin/users", response_model=UserListResponse, tags=["管理端"])
async def get_users(
    skip: int = Query(0, ge=0, description="跳过记录数"),
    limit: int = Query(100, ge=1, le=1000, description="返回记录数"),
    nickname: Optional[str] = Query(None, description="按用户名搜索"),
    phone: Optional[str] = Query(None, description="按手机号搜索"),
    email: Optional[str] = Query(None, description="按邮箱搜索"),
    institution: Optional[str] = Query(None, description="按所属机构搜索"),
    is_active: Optional[bool] = Query(None, description="按账号状态筛选"),
    db: Session = Depends(get_db)
):
    """
    查询用户列表
    
    - **skip**: 跳过记录数（分页用）
    - **limit**: 返回记录数（最大1000）
    - **nickname**: 按用户名搜索（可选）
    - **phone**: 按手机号搜索（可选）
    - **email**: 按邮箱搜索（可选）
    - **institution**: 按所属机构搜索（可选）
    - **is_active**: 按账号状态筛选（可选）
    """
    # 构建查询
    query = db.query(User)
    
    # 按条件筛选
    if nickname or phone or email or institution:
        # 先获取符合条件的用户ID列表
        user_ids = set()
        
        # 搜索nickname
        if nickname:
            nickname_users = db.query(UserDetail.user_id).filter(
                UserDetail.nickname.contains(nickname)
            ).all()
            user_ids.update([uid[0] for uid in nickname_users])
        
        # 搜索phone
        if phone:
            # 从users表搜索
            phone_users1 = db.query(User.id).filter(
                User.phone.contains(phone)
            ).all()
            user_ids.update([uid[0] for uid in phone_users1])
            
            # 从user_detail表搜索
            phone_users2 = db.query(UserDetail.user_id).filter(
                UserDetail.phone.contains(phone)
            ).all()
            user_ids.update([uid[0] for uid in phone_users2])
        
        # 搜索email
        if email:
            email_users = db.query(UserDetail.user_id).filter(
                UserDetail.email.contains(email)
            ).all()
            user_ids.update([uid[0] for uid in email_users])
        
        # 搜索institution
        if institution:
            institution_users = db.query(UserDetail.user_id).filter(
                UserDetail.institution.contains(institution)
            ).all()
            user_ids.update([uid[0] for uid in institution_users])
        
        # 如果有符合条件的用户，过滤查询
        if user_ids:
            query = query.filter(User.id.in_(user_ids))
        else:
            # 如果没有符合条件的用户，返回空结果
            query = query.filter(User.id == -1)
    
    if is_active is not None:
        query = query.filter(User.is_active == is_active)
    
    # 获取总数
    total = query.count()
    
    # 分页查询
    users = query.order_by(User.created_at.desc()).offset(skip).limit(limit).all()
    
    # 构建响应数据
    user_infos = []
    for user in users:
        # 获取用户详情
        user_detail = db.query(UserDetail).filter(UserDetail.user_id == user.id).first()
        
        # 获取登录次数
        login_count = db.query(UserLoginLog).filter(UserLoginLog.user_id == user.id).count()
        
        # 构建用户信息
        user_info = UserInfo(
            id=user.id,
            phone=user_detail.phone if (user_detail and user_detail.phone) else user.phone,
            nickname=user_detail.nickname if user_detail else None,
            email=user_detail.email if user_detail else None,
            institution=user_detail.institution if user_detail else None,
            login_count=login_count,
            created_at=user.created_at,
            updated_at=user.updated_at,
            is_active=user.is_active
        )
        user_infos.append(user_info)
    
    return UserListResponse(
        code=200,
        message="查询成功",
        data=user_infos,
        total=total
    )


@app.post("/api/admin/users/{user_id}/deactivate", tags=["管理端"])
async def deactivate_user(
    user_id: int,
    db: Session = Depends(get_db)
):
    """
    停用用户账号
    
    - **user_id**: 用户ID
    """
    # 查找用户
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    # 停用用户
    user.is_active = False
    db.commit()
    
    logger.info(f"用户 {user_id} 账号已停用")
    
    return {
        "code": 200,
        "message": "账号停用成功",
        "data": {"user_id": user_id, "is_active": False}
    }


@app.post("/api/admin/users/{user_id}/activate", tags=["管理端"])
async def activate_user(
    user_id: int,
    db: Session = Depends(get_db)
):
    """
    恢复用户账号
    
    - **user_id**: 用户ID
    """
    # 查找用户
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    # 恢复用户
    user.is_active = True
    db.commit()
    
    logger.info(f"用户 {user_id} 账号已恢复")
    
    return {
        "code": 200,
        "message": "账号恢复成功",
        "data": {"user_id": user_id, "is_active": True}
    }


@app.get("/api/admin/admins", response_model=AdminListResponse, tags=["数据查询"])
async def get_admins(
    skip: int = Query(0, ge=0, description="跳过记录数"),
    limit: int = Query(100, ge=1, le=1000, description="返回记录数"),
    username: Optional[str] = Query(None, description="按用户名搜索"),
    db: Session = Depends(get_db)
):
    """
    查询管理员列表
    
    - **skip**: 跳过记录数（分页用）
    - **limit**: 返回记录数（最大1000）
    - **username**: 按用户名搜索（可选）
    """
    query = db.query(Admin)
    
    # 按用户名搜索
    if username:
        query = query.filter(Admin.username.contains(username))
    
    # 获取总数
    total = query.count()
    
    # 分页查询
    admins = query.order_by(Admin.created_at.desc()).offset(skip).limit(limit).all()
    
    return AdminListResponse(
        code=200,
        message="查询成功",
        data=[AdminInfo.model_validate(admin) for admin in admins],
        total=total
    )


@app.get("/api/admin/verification-codes", response_model=VerificationCodeListResponse, tags=["数据查询"])
async def get_verification_codes(
    skip: int = Query(0, ge=0, description="跳过记录数"),
    limit: int = Query(100, ge=1, le=1000, description="返回记录数"),
    phone: Optional[str] = Query(None, description="按手机号搜索"),
    purpose: Optional[str] = Query(None, description="按用途筛选：register-注册, login-登录"),
    is_used: Optional[bool] = Query(None, description="按使用状态筛选"),
    db: Session = Depends(get_db)
):
    """
    查询验证码列表
    
    - **skip**: 跳过记录数（分页用）
    - **limit**: 返回记录数（最大1000）
    - **phone**: 按手机号搜索（可选）
    - **purpose**: 按用途筛选（可选）
    - **is_used**: 按使用状态筛选（可选）
    """
    query = db.query(VerificationCode)
    
    # 按手机号搜索
    if phone:
        query = query.filter(VerificationCode.phone.contains(phone))
    
    # 按用途筛选
    if purpose:
        query = query.filter(VerificationCode.purpose == purpose)
    
    # 按使用状态筛选
    if is_used is not None:
        query = query.filter(VerificationCode.is_used == is_used)
    
    # 获取总数
    total = query.count()
    
    # 分页查询
    codes = query.order_by(VerificationCode.created_at.desc()).offset(skip).limit(limit).all()
    
    return VerificationCodeListResponse(
        code=200,
        message="查询成功",
        data=[VerificationCodeInfo.model_validate(code) for code in codes],
        total=total
    )


# ==================== 新闻相关接口 ====================

def parse_news_search_request(
    keyword: Optional[str] = Query(None, description="关键词（可选）"),
    StartDate: Optional[str] = Query(None, description="开始日期 YYYY-MM-DD（与EndDate一起使用）"),
    EndDate: Optional[str] = Query(None, description="结束日期 YYYY-MM-DD（与StartDate一起使用）"),
    DateRange: Optional[str] = Query(None, description="日期范围：3days/week/month/year（与StartDate+EndDate二选一）"),
    Publish: Optional[str] = Query(None, description="发布者/来源（可选）"),
    Region: Optional[str] = Query(None, description="地区（可选）"),
    page: Optional[int] = Query(None, ge=1, description="页码（可选，默认1）"),
    page_size: Optional[int] = Query(None, ge=1, le=100, description="每页数量（可选，默认20）")
) -> NewsSearchRequest:
    """解析和验证新闻搜索请求参数"""
    try:
        # 设置默认值
        page_value = page if page is not None else 1
        page_size_value = page_size if page_size is not None else 20
        
        request = NewsSearchRequest(
            keyword=keyword,
            StartDate=StartDate,
            EndDate=EndDate,
            DateRange=DateRange,
            Publish=Publish,
            Region=Region,
            page=page_value,
            page_size=page_size_value
        )
        return request
    except ValueError as e:
        # 捕获验证错误并转换为 HTTPException
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/news/list", response_model=NewsListResponse, tags=["新闻"])
async def get_news_list(
    request: NewsSearchRequest = Depends(parse_news_search_request),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """获取新闻列表（支持筛选）
    
    - **keyword**: 关键词（可选）
    - **日期参数（可选，二选一）**:
      - 方式1: StartDate + EndDate（自定义日期范围）
      - 方式2: DateRange（预设范围：3days/week/month/year）
    - **Publish**: 发布者/来源（可选）
    - **Region**: 地区（可选）
    - **page**: 页码（可选，默认1）
    - **page_size**: 每页数量（可选，默认20）
    
    支持单独使用任意参数进行搜索，也可以混合使用多个参数。
    """
    try:
        query = db.query(News).filter(News.content_text.isnot(None))
        
        # 关键词搜索（可选）
        if request.keyword:
            query = query.filter(
                (News.title.contains(request.keyword)) |
                (News.content_text.contains(request.keyword))
            )
        
        start_date = None
        end_date = None
        
        # 处理日期参数
        if request.DateRange:
            # 使用预设日期范围
            today = datetime.now().date()
            if request.DateRange == "3days":
                start_date = today - timedelta(days=3)
            elif request.DateRange == "week":
                start_date = today - timedelta(days=7)
            elif request.DateRange == "month":
                start_date = today - timedelta(days=30)
            elif request.DateRange == "year":
                start_date = today - timedelta(days=365)
            end_date = today
        elif request.StartDate and request.EndDate:
            # 使用自定义日期范围
            start_date = datetime.strptime(request.StartDate, "%Y-%m-%d").date()
            end_date = datetime.strptime(request.EndDate, "%Y-%m-%d").date()
        
        # 应用日期过滤
        if start_date or end_date:
            date_filters = []
            for news in query.all():
                if news.publish_time:
                    try:
                        pub_date = None
                        if "-" in news.publish_time:
                            pub_date = datetime.strptime(news.publish_time[:10], "%Y-%m-%d").date()
                        elif "/" in news.publish_time:
                            pub_date = datetime.strptime(news.publish_time[:10], "%Y/%m/%d").date()
                        
                        if pub_date:
                            if start_date and pub_date < start_date:
                                continue
                            if end_date and pub_date > end_date:
                                continue
                            date_filters.append(news.id)
                    except:
                        pass
            
            if date_filters:
                query = query.filter(News.id.in_(date_filters))
            else:
                # 如果没有匹配的日期，返回空结果
                return NewsListResponse(
                    code=200,
                    message="查询成功",
                    data=[],
                    total=0,
                    page=request.page,
                    page_size=request.page_size
                )
        
        # 发布者筛选（可选）
        if request.Publish:
            query = query.filter(News.name.contains(request.Publish))
        
        # 地区筛选（可选）
        if request.Region:
            # 获取所有符合条件的新闻，然后根据地区进行筛选
            all_news = query.all()
            region_filtered_news = []

            # 先查询 SiteData 表获取网站名称到国家的映射
            site_country_map = {}
            sites = db.query(SiteData.name, SiteData.country).filter(SiteData.country.isnot(None)).all()
            for site in sites:
                site_country_map[site.name] = site.country

            for news in all_news:
                # 优先使用 SiteData 表中的国家映射
                region = site_country_map.get(news.name)
                if not region:
                    # 如果没有映射，使用推断函数作为 fallback
                    region = get_region_from_name(news.name or "")
                if region == request.Region:
                    region_filtered_news.append(news)

            # 如果有地区筛选结果，用这些结果替换query
            if region_filtered_news:
                # 创建一个基于地区筛选结果的查询
                region_news_ids = [news.id for news in region_filtered_news]
                query = db.query(News).filter(News.id.in_(region_news_ids))
            else:
                # 如果没有匹配的地区，返回空结果
                return NewsListResponse(
                    code=200,
                    message="查询成功",
                    data=[],
                    total=0,
                    page=request.page,
                    page_size=request.page_size
                )
        
        # 分页
        total = query.count()
        skip = (request.page - 1) * request.page_size
        news_list = query.order_by(News.fetched_at.desc()).offset(skip).limit(request.page_size).all()

        # 如果用户已登录，批量查询收藏状态
        collected_news_ids = set()
        if current_user:
            news_ids = [news.id for news in news_list]
            collected_items = db.query(KnowledgeItemModel.news_id).filter(
                KnowledgeItemModel.news_id.in_(news_ids),
                KnowledgeItemModel.knowledge_base_id.in_(
                    db.query(KnowledgeBase.knowledge_base_id).filter(
                        KnowledgeBase.user_id == current_user.id
                    )
                )
            ).all()
            collected_news_ids = {item.news_id for item in collected_items}

        # 构建返回结果
        # 获取网站名称到国家的映射（如果前面没有查询过）
        if 'site_country_map' not in locals():
            site_country_map = {}
            sites = db.query(SiteData.name, SiteData.country).filter(SiteData.country.isnot(None)).all()
            for site in sites:
                site_country_map[site.name] = site.country

        result = []
        for news in news_list:
            # 使用数据库中的摘要，如果没有则从内容生成简短摘要
            summary = ""
            if news.summary:
                summary = news.summary
            elif news.content_text:
                summary = news.content_text[:200].replace("\n", " ").strip()
                if len(news.content_text) > 200:
                    summary += "..."

            # 优先使用 SiteData 表中的国家映射
            region = site_country_map.get(news.name)
            if not region:
                # 如果没有映射，使用推断函数作为 fallback
                region = get_region_from_name(news.name or "")

            # 判断是否已收藏
            is_collected = news.id in collected_news_ids

            result.append(NewsListItem(
                id=news.id,
                title=news.title,
                summary=summary,
                url=news.detail_url,
                publishDate=news.publish_time or "",
                publisher=news.name,
                region=region,
                is_collected=is_collected
            ))
        
        # 确保返回符合 NewsListResponse 结构
        return NewsListResponse(
            code=200,
            message="查询成功",
            data=result,
            total=total,
            page=request.page,
            page_size=request.page_size
        )
        
    except ValueError as e:
        # 参数验证错误
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"获取新闻列表失败: {e}")
        # 确保异常时也返回正确的结构
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@app.get("/api/news/detail/{news_id}", response_model=NewsDetailResponse, tags=["新闻"])
async def get_news_detail(
    news_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """获取新闻详情"""
    news = db.query(News).filter(News.id == news_id).first()
    
    if not news:
        raise HTTPException(status_code=404, detail="新闻不存在")
    
    # 从site_data表获取国家信息
    country = None
    if news.name:
        site = db.query(SiteData).filter(SiteData.name == news.name).first()
        if site and site.country:
            country = site.country
        else:
            #  fallback: 基于名称推断
            if "中国" in news.name or "China" in news.name:
                country = "中国"
            elif "美国" in news.name or "America" in news.name:
                country = "美国"
            elif "欧洲" in news.name or "Europe" in news.name:
                country = "欧洲"

    # 查询收藏状态
    is_collected = False
    if current_user:
        collected_item = db.query(KnowledgeItemModel).filter(
            KnowledgeItemModel.news_id == news_id,
            KnowledgeItemModel.knowledge_base_id.in_(
                db.query(KnowledgeBase.knowledge_base_id).filter(
                    KnowledgeBase.user_id == current_user.id
                )
            )
        ).first()
        is_collected = collected_item is not None

    detail = NewsDetailItem(
        title=news.title,
        content=news.content_text_clean or news.content_text or "",
        publish=news.name,
        country=country,
        date=news.publish_time or "",
        image_url=news.image_url,
        image_data=news.image_data,
        url=news.detail_url,
        is_collected=is_collected
    )
    
    return NewsDetailResponse(
        code=200,
        message="查询成功",
        data=detail
    )


@app.get("/api/news/keywords", tags=["新闻"])
async def get_keywords(db: Session = Depends(get_db)):
    """获取所有关键词列表"""
    keywords = db.query(NewsParam.keyword).all()
    return {
        "code": 200,
        "message": "查询成功",
        "data": [kw[0] for kw in keywords]
    }


@app.get("/api/news/sites", tags=["新闻"])
async def get_news_sites(db: Session = Depends(get_db)):
    """获取网站-国家映射列表"""
    sites = db.query(SiteData.name, SiteData.country).filter(SiteData.country.isnot(None)).all()
    
    # 构建返回数据
    site_list = []
    for site in sites:
        site_list.append({
            "name": site.name,
            "country": site.country
        })
    
    return {
        "code": 200,
        "message": "查询成功",
        "data": site_list
    }


@app.get("/api/news/publishers", tags=["新闻"])
async def get_publishers(db: Session = Depends(get_db)):
    """获取所有发布者/来源列表"""
    publishers = db.query(News.name).distinct().all()
    return {
        "code": 200,
        "message": "查询成功",
        "data": [pub[0] for pub in publishers if pub[0]]
    }


@app.get("/api/news/suggest", tags=["新闻"])
async def get_search_suggestions(
    query: str = Query(..., description="搜索关键词"),
    limit: int = Query(10, ge=1, le=50, description="返回结果数量")
):
    """
    获取搜索联想提示
    
    根据关键词返回文章标题联想，按标题前缀匹配优先，然后是标题包含匹配，最后按发布时间倒序
    """
    try:
        from lightweight_search import get_search_suggestions
        
        suggestions = await get_search_suggestions(query, limit)
        
        return {
            "code": 200,
            "message": "查询成功",
            "data": suggestions
        }
    except Exception as e:
        logger.error(f"获取搜索建议失败: {e}")
        return {
            "code": 500,
            "message": f"获取搜索建议失败: {str(e)}",
            "data": []
        }


@app.get("/api/news/search", tags=["新闻"])
async def search_news(
    query: Optional[str] = Query(None, description="搜索关键词"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量")
):
    """
    搜索新闻
    
    根据关键词搜索新闻标题和内容，支持分页
    """
    try:
        from lightweight_search import search_news_lightweight
        
        results = await search_news_lightweight(query, page, page_size)
        
        return {
            "code": 200,
            "message": "查询成功",
            "data": results["data"],
            "total": results["total"],
            "page": results["page"],
            "page_size": results["page_size"]
        }
    except Exception as e:
        logger.error(f"搜索失败: {e}")
        return {
            "code": 500,
            "message": f"搜索失败: {str(e)}",
            "data": [],
            "total": 0,
            "page": page,
            "page_size": page_size
        }


@app.post("/api/news/crawl", response_model=CrawlResponse, tags=["新闻爬虫"])
async def crawl_news(request: CrawlRequest, db: Session = Depends(get_db)):
    """手动触发新闻爬取"""
    try:
        from spider_service import SpiderService
        
        service = SpiderService()
        result = service.crawl_news(
            date_range=request.date_range or "year",
            target_date=request.target_date
        )
        
        return CrawlResponse(
            code=200 if result.get("success") else 500,
            message=result.get("message", "爬取完成"),
            data=result
        )
    except Exception as e:
        logger.error(f"爬取失败: {e}")
        return CrawlResponse(
            code=500,
            message=f"爬取失败: {str(e)}",
            data={"success": False, "error": str(e)}
        )








def get_region_from_name(name: str) -> Optional[str]:
    """从网站名称推断地区/国家"""
    if not name:
        return None
    name_lower = name.lower()
    if "中国" in name or "china" in name_lower or "人民" in name or "新华" in name or "国家统计局" in name:
        return "中国"
    elif "美国" in name or "america" in name_lower or "usa" in name_lower or "兰德" in name or "rand" in name_lower or "Military.com" in name:
        return "美国"
    elif "欧洲" in name or "europe" in name_lower:
        return "欧洲"
    elif "日本" in name or "japan" in name_lower:
        return "日本"
    elif "非洲" in name or "africa" in name_lower:
        return "非洲"
    elif "英国" in name or "britain" in name_lower or "uk" in name_lower:
        return "英国"
    elif "法国" in name or "france" in name_lower:
        return "法国"
    elif "德国" in name or "germany" in name_lower:
        return "德国"
    else:
        return "其他"


@app.get("/api/news/hot", response_model=HotNewsResponse, tags=["新闻"])
async def get_hot_news(
    group_by: str = Query("publisher", description="分组方式：publisher（按网站）或 region（按国家）"),
    top_n: Optional[int] = Query(10, ge=1, le=50, description="每个分组取前N条（可选，默认10，最大50）"),
    page: Optional[int] = Query(1, ge=1, description="页码（可选，默认1）"),
    page_size: Optional[int] = Query(10, ge=1, le=50, description="每页分组数量（可选，默认10，最大50）"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """获取热门新闻（按网站或国家分组）
    
    - **group_by**: 分组方式，publisher（按网站）或 region（按国家）
    - **top_n**: 每个分组取前N条新闻（可选，默认10，最大50）
    - **page**: 页码（可选，默认1）
    - **page_size**: 每页分组数量（可选，默认10，最大50）
    
    返回最近一个月的数据，按抓取时间倒序排列（最新的优先）
    """
    try:
        # 验证分组方式
        if group_by not in ["publisher", "region"]:
            raise HTTPException(status_code=400, detail="group_by 必须是 'publisher' 或 'region'")
        
        # 设置默认值
        top_n_value = top_n if top_n is not None else 10
        page_value = page if page is not None else 1
        page_size_value = page_size if page_size is not None else 10
        
        # 计算最近一个月的日期范围
        today = datetime.now().date()
        one_month_ago = today - timedelta(days=30)
        
        # 查询最近一个月有内容的新闻
        query = db.query(News).filter(
            News.content_text.isnot(None),
            News.fetched_at >= datetime.combine(one_month_ago, datetime.min.time())
        )
        
        # 获取所有符合条件的新闻
        all_news = query.order_by(News.fetched_at.desc()).all()

        # 如果用户已登录，批量查询收藏状态
        logger.info(f"当前用户: {current_user}")
        collected_news_ids = set()
        if current_user:
            news_ids = [news.id for news in all_news]
            logger.info(f"用户 {current_user.id} 查询收藏状态，新闻ID列表: {news_ids[:5]}...")
            if news_ids:
                collected_items = db.query(NewsCollection.news_id).filter(
                    NewsCollection.user_id == current_user.id,
                    NewsCollection.news_id.in_(news_ids)
                ).all()
                collected_news_ids = {item.news_id for item in collected_items}
                logger.info(f"用户 {current_user.id} 已收藏的新闻ID: {collected_news_ids}")
            else:
                logger.info(f"用户 {current_user.id} 没有新闻可查询收藏状态")

        # 先查询 SiteData 表获取网站名称到国家的映射
        site_country_map = {}
        sites = db.query(SiteData.name, SiteData.country).filter(SiteData.country.isnot(None)).all()
        for site in sites:
            site_country_map[site.name] = site.country

        # 按分组方式组织数据
        groups_dict = {}

        for news in all_news:
            # 确定分组键
            if group_by == "publisher":
                group_key = news.name or "未知网站"
            else:  # region
                # 优先使用 SiteData 表中的国家映射
                region = site_country_map.get(news.name)
                if not region:
                    # 如果没有映射，使用推断函数作为 fallback
                    region = get_region_from_name(news.name or "")
                group_key = region or "其他"

            # 初始化分组
            if group_key not in groups_dict:
                groups_dict[group_key] = []

            # 添加到分组（限制每个分组最多top_n条）
            if len(groups_dict[group_key]) < top_n_value:
                # 使用数据库中的摘要，如果没有则从内容生成简短摘要
                summary = ""
                if news.summary:
                    summary = news.summary
                elif news.content_text:
                    summary = news.content_text[:200].replace("\n", " ").strip()
                    if len(news.content_text) > 200:
                        summary += "..."

                # 获取地区信息（优先使用 SiteData 映射）
                region = site_country_map.get(news.name)
                if not region:
                    region = get_region_from_name(news.name or "")

                # 判断是否已收藏
                is_collected = news.id in collected_news_ids

                groups_dict[group_key].append(NewsListItem(
                    id=news.id,
                    title=news.title,
                    summary=summary,
                    url=news.detail_url,
                    publishDate=news.publish_time or "",
                    publisher=news.name or "",
                    region=region,
                    is_collected=is_collected
                ))
        
        # 转换为列表并排序（按分组中的新闻数量或最新时间）
        groups_list = []
        for group_name, news_list in groups_dict.items():
            if news_list:  # 只包含有新闻的分组
                groups_list.append({
                    "group_name": group_name,
                    "group_type": group_by,
                    "news": news_list
                })
        
        # 按分组中最新新闻的抓取时间排序（降序）
        def get_latest_fetch_time(group):
            # 从新闻列表中获取最新的抓取时间
            # 由于我们已经按fetched_at排序，第一个就是最新的
            # 但这里我们需要从数据库查询，所以简化处理：按分组中新闻数量排序
            return len(group["news"])
        
        groups_list.sort(key=get_latest_fetch_time, reverse=True)
        
        # 分页处理
        total_groups = len(groups_list)
        skip = (page_value - 1) * page_size_value
        paginated_groups = groups_list[skip:skip + page_size_value]
        
        # 构建返回结果
        result = []
        for group in paginated_groups:
            result.append(HotNewsGroupItem(
                group_name=group["group_name"],
                group_type=group["group_type"],
                news=group["news"]
            ))
        
        return HotNewsResponse(
            code=200,
            message="查询成功",
            data=result,
            total_groups=total_groups,
            page=page_value,
            page_size=page_size_value
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取热门新闻失败: {e}")
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")

@app.post("/api/news/clean", tags=["新闻清洗"])
async def clean_news_content(url: str = Query(..., description="新闻URL"),
                           test_mode: bool = Query(True, description="测试模式，不修改数据库")):
    """
    清洗新闻内容

    使用trafilatura库去除广告、导航等无关HTML标签，只保留正文内容

    - **url**: 新闻URL（必填）
    - **test_mode**: 测试模式（默认True），不修改数据库中的内容

    返回清洗后的内容和统计信息
    """
    try:
        logger.info(f"收到新闻清洗请求: {url}, test_mode: {test_mode}")

        # 创建清洗器实例
        cleaner = NewsCleaner()

        # 清洗内容
        result = cleaner.clean_from_url(url)

        if result["success"]:
            response_data = {
                "url": url,
                "content": result["content"],
                "content_length": result["content_length"],
                "html_length": result["html_length"],
                "compression_ratio": result["compression_ratio"],
                "retention_rate": result["retention_rate"],
                "test_mode": test_mode,
                "message": "清洗成功"
            }

            if test_mode:
                response_data["note"] = "这是测试模式，内容未保存到数据库"

            return {
                "code": 200,
                "message": "清洗成功",
                "data": response_data
            }
        else:
            return {
                "code": 400,
                "message": f"清洗失败: {result['error']}",
                "data": result
            }

    except Exception as e:
        logger.error(f"新闻清洗接口异常: {e}")
        return {
            "code": 500,
            "message": f"清洗异常: {str(e)}",
            "data": {"url": url, "error": str(e)}
        }


@app.post("/api/news/test-clean", tags=["新闻清洗"], response_model=TestCleanResponse)
async def test_clean_news_by_id(request: TestCleanRequest):
    """
    根据新闻ID测试清洗功能

    从数据库读取新闻HTML内容，进行清洗测试，不修改数据库

    - **news_id**: 新闻ID（必填）
    - **language**: 语言类型（auto-自动检测, chinese-中文, english-英文）

    返回清洗后的内容和统计信息
    """
    try:
        logger.info(f"收到新闻清洗测试请求: news_id={request.news_id}, language={request.language}")

        # 获取数据库会话
        db = next(get_db())

        try:
            # 查询指定ID的新闻
            news = db.query(News).filter(News.id == request.news_id).first()

            if not news:
                return TestCleanResponse(
                    code=404,
                    message=f"未找到ID为{request.news_id}的新闻",
                    data={"news_id": request.news_id}
                )

            if not news.content_html:
                return TestCleanResponse(
                    code=400,
                    message="该新闻没有HTML内容",
                    data={"news_id": request.news_id, "title": news.title}
                )

            # 根据language参数确定is_english
            if request.language == "english":
                is_english = True
            elif request.language == "chinese":
                is_english = False
            else:  # auto
                # 简单自动检测：检查标题中是否包含中文字符
                title = news.title or ""
                has_chinese = any('\u4e00' <= char <= '\u9fff' for char in title)
                is_english = not has_chinese

            # 创建清洗器实例
            cleaner = NewsCleaner()

            # 清洗内容
            result = cleaner.clean_from_html(news.content_html, is_english=is_english)

            if result["success"]:
                # 自动检测语言结果
                detected_language = "英文" if is_english else "中文"

                response_data = {
                    "news_id": request.news_id,
                    "title": news.title,
                    "url": news.detail_url,
                    "detected_language": detected_language,
                    "content": result["content"],
                    "content_length": result["content_length"],
                    "html_length": result["html_length"],
                    "compression_ratio": result["compression_ratio"],
                    "retention_rate": result["retention_rate"],
                    "message": f"清洗成功 ({detected_language})"
                }

                return TestCleanResponse(
                    code=200,
                    message="测试清洗成功",
                    data=response_data
                )
            else:
                return TestCleanResponse(
                    code=400,
                    message=f"清洗失败: {result['error']}",
                    data={
                        "news_id": request.news_id,
                        "title": news.title,
                        "error": result['error']
                    }
                )

        finally:
            db.close()

    except Exception as e:
        logger.error(f"新闻清洗测试接口异常: {e}")
        return TestCleanResponse(
            code=500,
            message=f"测试异常: {str(e)}",
            data={"news_id": request.news_id, "error": str(e)}
        )


@app.post("/api/news/clean-uncleaned", tags=["新闻清洗"], response_model=CleanUncleanedResponse)
async def clean_uncleaned_articles(request: CleanUncleanedRequest):
    """
    清洗数据库中所有未清洗的文章（处理历史数据）

    自动检测并清洗所有 content_text_clean 为 NULL 的文章。
    优先使用 content_html 进行清洗，如果不存在则使用 content_text。

    - **batch_size**: 每批处理的文章数量（默认100，最大500）
    - **limit**: 最多处理的文章数量（不填则处理所有未清洗的文章）

    返回清洗统计信息
    """
    try:
        logger.info(f"收到批量清洗请求: batch_size={request.batch_size}, limit={request.limit}")

        # 导入爬虫服务
        from spider_service import SpiderService

        # 创建服务实例
        service = SpiderService()

        # 执行清洗
        result = service.clean_uncleaned_articles(
            batch_size=request.batch_size,
            limit=request.limit
        )

        if result.get("success"):
            return CleanUncleanedResponse(
                code=200,
                message=result.get("message", "清洗完成"),
                data={
                    "total_uncleaned": result.get("total_uncleaned", 0),
                    "processed": result.get("processed", 0),
                    "cleaned_count": result.get("cleaned_count", 0),
                    "failed_count": result.get("failed_count", 0)
                }
            )
        else:
            return CleanUncleanedResponse(
                code=500,
                message=f"清洗失败: {result.get('error', '未知错误')}",
                data=result
            )

    except Exception as e:
        logger.error(f"批量清洗接口异常: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return CleanUncleanedResponse(
            code=500,
            message=f"清洗异常: {str(e)}",
            data={"error": str(e)}
        )


@app.post("/api/news/translate", tags=["新闻翻译"], response_model=TranslateNewsResponse)
async def translate_news_by_id(request: TranslateNewsRequest, db: Session = Depends(get_db)):
    """
    根据新闻ID翻译文章为中文

    支持翻译任意非中文文章为中文，会自动检测语言。
    如果是中文文章会返回错误。
    支持翻译任意长度内容，通过分段翻译实现最大化翻译。

    - **news_id**: 新闻ID（必填）

    返回翻译后的完整中文内容，按字符数收费
    """
    try:
        logger.info(f"收到新闻翻译请求: news_id={request.news_id}")

        # 查询指定ID的新闻
        news = db.query(News).filter(News.id == request.news_id).first()

        if not news:
            return TranslateNewsResponse(
                code=404,
                message=f"未找到ID为{request.news_id}的新闻"
            )

        if not news.content_text:
            return TranslateNewsResponse(
                code=400,
                message="该新闻没有正文内容"
            )

        title = news.title or ""
        content = news.content_text

        logger.info(f"开始翻译文章: {title[:50]}...")
        logger.info(f"文章长度: {len(content)} 字符, {len(content.encode('utf-8'))} 字节")

        # 初始化百度翻译客户端
        translator = BaiduTranslateClient()

        # 翻译标题
        logger.info("翻译标题...")
        title_result = translator.translate_to_chinese(title, use_proxy=True)
        if not title_result["success"]:
            return TranslateNewsResponse(
                code=500,
                message=f"标题翻译失败: {title_result['error']}"
            )

        # 翻译内容（支持分段翻译）
        logger.info("翻译内容...")
        content_result = translator.translate_to_chinese(content, use_proxy=True)
        if not content_result["success"]:
            return TranslateNewsResponse(
                code=500,
                message=f"内容翻译失败: {content_result['error']}"
            )

        translated_title = title_result["translated_text"]
        translated_content = content_result["translated_text"]

        # 按照中文格式处理段落
        logger.info("格式化中文段落...")
        formatted_content = _format_chinese_content(translated_content)

        # 统计信息（百度翻译按字符收费，这里用字节数估算）
        translation_stats = {
            "title_chars": len(title),
            "content_chars": len(content),
            "translated_title_chars": len(translated_title),
            "translated_content_chars": len(formatted_content),
            "chunks_used": content_result.get("chunks_count", 1),
            "total_bytes": content_result.get("total_bytes", 0),
            "detected_language": content_result.get("detected_language", "unknown")
        }

        response_data = {
            "news_id": request.news_id,
            "original_title": news.title,
            "translated_title": translated_title,
            "original_content_length": len(content),
            "translated_content": formatted_content,
            "translated_content_length": len(formatted_content),
            "translation_stats": translation_stats,
            "api_provider": "baidu_translate",
            "translated_at": datetime.now().isoformat()
        }

        logger.info(f"翻译完成，共分{translation_stats['chunks_used']}段，总字节:{translation_stats['total_bytes']}")

        return TranslateNewsResponse(
            code=200,
            message="翻译成功",
            data=response_data
        )

    except Exception as e:
        logger.error(f"新闻翻译接口异常: {e}")
        return TranslateNewsResponse(
            code=500,
            message=f"翻译异常: {str(e)}"
        )


@app.post("/api/translate/text", tags=["新闻翻译"], response_model=TranslateTextResponse)
async def translate_text_content(request: TranslateTextRequest):
    """
    直接翻译任意文本内容为目标语言。

    当前工作台默认使用百度翻译处理中文目标语言，避免走对话链路产生额外延迟。
    """
    try:
        content = (request.content or "").strip()
        if not content:
            return TranslateTextResponse(
                code=400,
                message="待翻译正文不能为空",
            )

        if request.target_lang != 'zh':
            return TranslateTextResponse(
                code=400,
                message="当前仅支持翻译为中文",
            )

        translator = BaiduTranslateClient()

        translated_title = ""
        if request.title and request.title.strip():
            title_result = translator.translate_to_chinese(request.title.strip(), from_lang=request.source_lang or 'auto', use_proxy=True)
            if not title_result.get("success"):
                return TranslateTextResponse(
                    code=500,
                    message=f"标题翻译失败: {title_result.get('error', '未知错误')}",
                )
            translated_title = title_result.get("translated_text", "").strip()

        content_result = translator.translate_to_chinese(content, from_lang=request.source_lang or 'auto', use_proxy=True)
        if not content_result.get("success"):
            return TranslateTextResponse(
                code=500,
                message=f"正文翻译失败: {content_result.get('error', '未知错误')}",
            )

        translated_content = _format_chinese_content(content_result.get("translated_text", ""))
        return TranslateTextResponse(
            code=200,
            message="翻译成功",
            data={
                "original_title": request.title or "",
                "translated_title": translated_title,
                "original_content_length": len(content),
                "translated_content": translated_content,
                "translated_content_length": len(translated_content),
                "source_lang": request.source_lang or 'auto',
                "target_lang": request.target_lang,
                "api_provider": "baidu_translate",
                "translated_at": datetime.now().isoformat(),
            },
        )
    except Exception as e:
        logger.error(f"文本翻译接口异常: {e}")
        return TranslateTextResponse(
            code=500,
            message=f"翻译异常: {str(e)}",
        )


def _format_chinese_content(content: str) -> str:
    """
    按照中文文章格式处理翻译后的内容

    结合新闻清洗的中文格式逻辑：
    - 清理多余空白
    - 智能分割句子为段落
    - 添加中文首行缩进（两个全角空格）
    """
    if not content:
        return ""

    # 清理多余的空白字符
    import re
    content = re.sub(r'\n\s*\n\s*\n+', '\n\n', content)  # 多个空行合并为两个
    content = re.sub(r'[ \t]+', ' ', content)  # 多个空格合并为一个

    # 清理首尾空白
    content = content.strip()

    # 如果内容已经分段（包含换行符），直接处理
    if '\n' in content:
        paragraphs = [p.strip() for p in content.split('\n') if p.strip()]
    else:
        # 智能分割中文句子为段落
        # 按照句号、问号、感叹号分割句子
        sentences = re.split(r'([。？！])', content)
        paragraphs = []

        # 重新组合句子，每1-2个句子作为一个段落
        current_paragraph = ""
        sentence_count = 0

        for i in range(0, len(sentences) - 1, 2):
            sentence = sentences[i] + sentences[i + 1]
            current_paragraph += sentence
            sentence_count += 1

            # 如果积累了1-2个句子，或者段落长度超过80字符，创建新段落
            if sentence_count >= 2 or len(current_paragraph) > 80:
                paragraphs.append(current_paragraph.strip())
                current_paragraph = ""
                sentence_count = 0

        # 添加剩余内容
        if current_paragraph.strip():
            paragraphs.append(current_paragraph.strip())

        # 如果分割结果太少，尝试按逗号分割长段落
        if len(paragraphs) <= 1 and paragraphs:
            temp_paragraphs = []
            for para in paragraphs:
                if len(para) > 120:  # 长段落按逗号分割
                    sub_sentences = re.split(r'([，；])', para)
                    sub_para = ""
                    for j in range(0, len(sub_sentences) - 1, 2):
                        sub_para += sub_sentences[j] + sub_sentences[j + 1]
                        if len(sub_para) > 60:  # 较短的子段落
                            temp_paragraphs.append(sub_para.strip())
                            sub_para = ""
                    if sub_para.strip():
                        temp_paragraphs.append(sub_para.strip())
                else:
                    temp_paragraphs.append(para)
            paragraphs = temp_paragraphs

    # 处理每个段落，添加首行缩进
    processed_paragraphs = []

    for paragraph in paragraphs:
        paragraph = paragraph.strip()
        if paragraph:
            # 对于翻译后的中文内容，统一添加首行缩进
            # 这是标准的中文文章格式
            processed_paragraphs.append('　　' + paragraph)

    # 用双换行符重新连接段落
    return '\n\n'.join(processed_paragraphs)


def _should_indent_chinese_paragraph(paragraph: str) -> bool:
    """
    判断中文段落是否需要首行缩进

    基于新闻清洗逻辑的简化版本
    """
    import re

    if not paragraph or len(paragraph.strip()) == 0:
        return False

    # 清理段落开头，获取第一个非空白字符
    cleaned = paragraph.lstrip()
    if not cleaned:
        return False

    first_char = cleaned[0]

    # 不需要缩进的情况：

    # 1. 以数字或英文开头的段落（通常是列表项或编号）
    if first_char.isdigit() or first_char.isascii():
        return False

    # 2. 以中文括号或特殊符号开头的段落
    if first_char in ['（', '(', '【', '[', '《', '<', '•', '·', '※', '☆', '★', '◆', '◇']:
        return False

    # 3. 非常短的段落（通常是标题或列表项）
    if len(cleaned) < 15:  # 降低阈值，因为翻译后的句子可能较短
        return False

    # 4. 以人名或职务开头的段落（通常是署名或标题）
    # 检查是否以常见的中国人名模式开头
    if re.match(r'^[\u4e00-\u9fa5]{2,4}[，,]\s*', cleaned):
        return False

    # 5. 以章节编号开头的段落（如"一、"、"（一）"等）
    if re.match(r'^[一二三四五六七八九十]+[、，,]?\s*', cleaned):
        return False

    if re.match(r'^[(（]\s*[一二三四五六七八九十\d]+\s*[）)]\s*', cleaned):
        return False

    # 6. 看起来像标题的段落（全部大写或特定格式）
    if re.match(r'^[\u4e00-\u9fa5\s]{1,30}[：:]$', cleaned):
        return False

    # 其他情况默认需要缩进
    return True


# K-means分析相关函数





# ======================== 文件上传工具函数 ========================
def allowed_file(filename: str) -> bool:
    """验证文件类型是否合法"""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def extract_word_text(file_path: str) -> str:
    """提取Word（docx）文本"""
    try:
        doc = Document(file_path)
        text = "\n".join([para.text.strip() for para in doc.paragraphs if para.text.strip()])
        if not text:
            raise HTTPException(status_code=400, detail="Word文件无有效文本内容")
        return text
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Word提取失败：{str(e)}")


def extract_txt_text(file_path: str) -> str:
    """提取TXT文本"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            text = f.read()
        if not text.strip():
            raise HTTPException(status_code=400, detail="TXT文件无有效文本内容")
        return text
    except UnicodeDecodeError:
        # 尝试其他编码
        try:
            with open(file_path, 'r', encoding='gbk') as f:
                text = f.read()
            return text
        except Exception:
            raise HTTPException(status_code=400, detail="TXT文件编码格式不支持，请使用UTF-8或GBK编码")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TXT提取失败：{str(e)}")


def extract_pdf_text(file_path: str) -> str:
    """优先尝试直接提取文本（文本型PDF），失败则使用OCR（扫描版PDF）"""
    if not PYMUPDF_AVAILABLE:
        raise HTTPException(
            status_code=500,
            detail="PyMuPDF未安装"
        )

    ocr = get_ocr_reader()
    if not ocr:
        raise HTTPException(
            status_code=500,
            detail="OCR引擎未初始化，无法识别PDF中的文字."
        )

    try:
        # 使用PyMuPDF打开PDF
        doc = fitz.open(file_path)
        text_list = []
        total_pages = len(doc)

        for page_num in range(total_pages):
            page = doc[page_num]

            # 首先尝试直接提取文本（适用于文本型PDF，速度快）
            page_text = page.get_text()

            if page_text.strip():
                # 如果直接提取到文本，使用它
                text_list.append(f"【第{page_num + 1}页】\n{page_text.strip()}")
            else:
                # 如果是扫描版PDF，转换为图片后OCR识别
                # 将PDF页面转换为图片（300 DPI）
                mat = fitz.Matrix(300/72, 300/72)  # 缩放矩阵，300 DPI
                pix = page.get_pixmap(matrix=mat)
                img_bytes = pix.tobytes("png")

                # 使用OCR识别
                ocr_text = perform_ocr_on_image_bytes(img_bytes)
                if ocr_text.strip():
                    text_list.append(f"【第{page_num + 1}页】\n{ocr_text.strip()}")

        doc.close()

        if not text_list:
            raise HTTPException(status_code=400, detail="PDF文件无有效文本内容")

        return "\n\n".join(text_list)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF提取失败：{str(e)}")


def perform_ocr_on_image_bytes(image_bytes: bytes) -> str:
    """对图片字节数据进行OCR识别（使用EasyOCR）"""
    ocr = get_ocr_reader()
    if not ocr:
        raise RuntimeError("OCR引擎未初始化")

    try:
        # 将字节数据转换为numpy数组
        image = Image.open(BytesIO(image_bytes))
        img_array = np.array(image)

        # 使用EasyOCR识别
        result = ocr.readtext(img_array)

        if result:
            # 提取所有识别到的文本
            # EasyOCR返回格式: [[坐标, 文本, 置信度], ...]
            texts = [item[1] for item in result]
            return '\n'.join(texts)
        return ""
    except Exception as e:
        raise RuntimeError(f"OCR识别失败：{str(e)}")


def get_upload_db_connection():
    """获取文件上传使用的数据库连接"""
    config_path = "/home/ubuntu/projects/spider_select/db_config.json"
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)

        return pymysql.connect(
            host=config.get("host", "localhost"),
            port=config.get("port", 3306),
            user=config.get("user", "root"),
            password=config.get("passwd", ""),
            database=config.get("db", "external_content"),
            charset=config.get("charset", "utf8mb4")
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"数据库连接失败：{str(e)}")


def save_upload_to_db(text: str, user_id: int, file_name: str = None, file_size: int = None, file_type: str = None, title: str = None, knowledge_base_id: int = None, db: Session = None) -> dict:
    """保存上传内容到数据库"""
    try:
        upload_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

        # 生成外部内容业务ID
        external_content_id = str(uuid.uuid4())

        # 对内容进行清洗
        cleaner = NewsCleaner()
        clean_content = cleaner.clean_content(text)

        # 如果没有提供标题，从内容中提取第一行作为标题
        if not title and text.strip():
            lines = text.strip().split('\n')
            title = lines[0][:200] if lines[0].strip() else file_name or "未命名文档"

        # 创建外部内容记录
        ext_content = ExternalContent(
            external_content_id=external_content_id,
            knowledge_base_id=knowledge_base_id,
            user_id=user_id,
            upload_time=upload_time,
            title=title,
            content=text,
            clean_content=clean_content,
            file_name=file_name,
            file_size=file_size,
            file_type=file_type
        )

        db.add(ext_content)
        db.commit()
        db.refresh(ext_content)

        return {
            "external_content_id": external_content_id,
            "content_id": ext_content.content_id,
            "upload_time": upload_time,
            "clean_content": clean_content
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"数据库插入失败：{str(e)}")

# ============================ 文件上传接口 ============================

class UploadResponse(BaseModel):
    code: int
    msg: str
    data: dict = None


@app.post("/api/v1/upload-file", response_model=UploadResponse, tags=["文件上传"])
async def upload_file(
    knowledge_base_id: Optional[int] = None,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    上传PDF/Word/TXT文件，提取文本、图片并存入数据库，自动进行向量化处理
    
    - **knowledge_base_id**: 知识库ID（可选，直接添加到指定知识库）
    - **file**: 支持pdf、docx、txt格式，最大50MB
    - **Authorization**: Bearer token（请求头中提供）
    
    功能：
    1. 提取文本内容（OCR支持扫描版PDF）
    2. 提取图片（PDF和Word中的图片）
    3. 清洗文本内容（复用news_cleaner.py）
    4. 自动向量化处理（使用text-embedding-v4模型）
    5. 保存到数据库和知识库
    """
    user_id = current_user.id
    
    # 1. 校验文件
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名不能为空")

    if not allowed_file(file.filename):
        raise HTTPException(status_code=400, detail="仅支持PDF(.pdf)、Word(.docx)、TXT(.txt)文件")

    # 2. 读取并校验文件大小
    file_content = await file.read()
    file_size = len(file_content)
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail=f"文件大小超过限制（最大{MAX_FILE_SIZE//1024//1024}MB）")

    # 3. 保存临时文件
    file_path = os.path.join(UPLOAD_DIR, file.filename)
    try:
        with open(file_path, "wb") as f:
            f.write(file_content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件保存失败：{str(e)}")

    # 4. 使用新的文件上传服务处理文件
    file_suffix = file.filename.rsplit(".", 1)[1].lower()
    try:
        from services.file_upload_service import file_upload_service
        
        result = file_upload_service.process_uploaded_file(
            file_path=file_path,
            file_type=file_suffix,
            user_id=user_id,
            knowledge_base_id=knowledge_base_id,
            db=db
        )
        
        if not result.get("success"):
            raise HTTPException(status_code=500, detail=f"文件处理失败：{result.get('error')}")
        
        content_id = result["content_id"]
        
    except Exception as e:
        logger.error(f"文件处理失败: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"文件处理失败：{str(e)}")
    finally:
        # 处理完成后删除临时文件
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except:
                pass

    # 5. 如果提供了知识库ID，直接添加到知识库
    knowledge_item_id = None
    if knowledge_base_id is not None:
        try:
            # 验证知识库是否存在且属于用户
            kb = db.query(KnowledgeBase).filter(
                KnowledgeBase.knowledge_base_id == knowledge_base_id,
                KnowledgeBase.user_id == user_id
            ).first()

            if kb:
                # 创建知识库条目
                ext_content = db.query(ExternalContent).filter(
                    ExternalContent.content_id == content_id
                ).first()
                
                if ext_content:
                    kb_item = KnowledgeItemModel(
                        knowledge_base_id=knowledge_base_id,
                        title=ext_content.title,
                        content=ext_content.content,
                        clean_content=ext_content.content_text_clean,
                        source_type="upload",
                        file_name=ext_content.file_name,
                        file_size=ext_content.file_size,
                        file_type=ext_content.file_type,
                        external_content_id=content_id
                    )
                    db.add(kb_item)
                    # 注意：不在这里commit，在后面统一提交
                    db.flush()  # 刷新以获取自增ID
                    knowledge_item_id = kb_item.item_id
                    
                    logger.info(f"文件已自动添加到知识库 (ID: {knowledge_base_id})，条目ID: {knowledge_item_id}")
            else:
                logger.warning(f"知识库不存在或无权限: {knowledge_base_id}")

        except Exception as e:
            logger.error(f"添加到知识库失败: {e}")
            # 回滚事务
            db.rollback()
            raise HTTPException(status_code=500, detail=f"添加到知识库失败：{str(e)}")

    # 6. 统一提交事务（包括 ExternalContent 和 KnowledgeItem）
    try:
        db.commit()
        logger.info(f"事务提交成功: content_id={content_id}, knowledge_item_id={knowledge_item_id}")
    except Exception as e:
        logger.error(f"事务提交失败: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"数据库保存失败：{str(e)}")

    # 7. 异步进行向量化处理
    try:
        from services.embedding_service import vectorize_uploaded_file
        
        # 在后台异步执行向量化
        asyncio.create_task(vectorize_uploaded_file(content_id, db))
        logger.info(f"已启动向量化任务: content_id={content_id}")
        
    except Exception as e:
        logger.error(f"启动向量化任务失败: {e}")
        # 不影响文件上传的成功

    # 8. 返回结果
    return {
        "code": 200,
        "msg": "文件处理成功，正在后台进行向量化",
        "data": {
            "content_id": content_id,
            "external_content_id": result["external_content_id"],
            "upload_time": result["upload_time"],
            "file_name": file.filename,
            "file_size": file_size,
            "file_type": file_suffix,
            "text_length": result["text_length"],
            "clean_text_length": result["clean_text_length"],
            "image_count": result["image_count"],
            "embedding_status": result["embedding_status"],
            "knowledge_item_id": knowledge_item_id,
            "knowledge_base_id": knowledge_base_id
        }
    }


# ============================ 知识库相关接口 ============================

@app.post("/api/knowledge-base", response_model=KnowledgeBaseResponse, tags=["知识库"])
async def create_knowledge_base(
    request: KnowledgeBaseCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """创建知识库"""
    try:
        user_id = current_user.id

        # 检查是否已存在同名知识库
        existing = db.query(KnowledgeBase).filter(
            KnowledgeBase.user_id == user_id,
            KnowledgeBase.name == request.name
        ).first()

        if existing:
            raise HTTPException(status_code=400, detail="知识库名称已存在")

        # 如果设置为默认，先取消其他默认设置
        if request.is_default:
            db.query(KnowledgeBase).filter(
                KnowledgeBase.user_id == user_id
            ).update({"is_default": False})

        # 创建知识库
        kb = KnowledgeBase(
            user_id=user_id,
            name=request.name,
            description=request.description,
            is_default=request.is_default
        )

        db.add(kb)
        db.commit()
        db.refresh(kb)

        return KnowledgeBaseResponse(
            code=200,
            message="知识库创建成功",
            data=KnowledgeBaseItem.from_orm(kb)
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"创建知识库失败: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"创建知识库失败: {str(e)}")


@app.get("/api/knowledge-base", response_model=KnowledgeBaseListResponse, tags=["知识库"])
async def get_knowledge_bases(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取用户的所有知识库"""
    try:
        user_id = current_user.id
        kbs = db.query(KnowledgeBase).filter(KnowledgeBase.user_id == user_id).all()

        # 统计每个知识库的条目数量
        result = []
        for kb in kbs:
            item_count = db.query(KnowledgeItemModel).filter(
                KnowledgeItemModel.knowledge_base_id == kb.knowledge_base_id
            ).count()

            kb_item = KnowledgeBaseItem.from_orm(kb)
            kb_item.item_count = item_count
            result.append(kb_item)

        return KnowledgeBaseListResponse(
            code=200,
            message="查询成功",
            data=result,
            total=len(result)
        )

    except Exception as e:
        logger.error(f"获取知识库列表失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取知识库列表失败: {str(e)}")


@app.put("/api/knowledge-base/{kb_id}", response_model=KnowledgeBaseResponse, tags=["知识库"])
async def update_knowledge_base(
    kb_id: int,
    request: KnowledgeBaseCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """更新知识库"""
    try:
        user_id = current_user.id

        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == kb_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not kb:
            raise HTTPException(status_code=404, detail="知识库不存在或无权限访问")

        # 检查名称是否已被其他知识库使用
        existing = db.query(KnowledgeBase).filter(
            KnowledgeBase.user_id == user_id,
            KnowledgeBase.name == request.name,
            KnowledgeBase.knowledge_base_id != kb_id
        ).first()

        if existing:
            raise HTTPException(status_code=400, detail="知识库名称已存在")

        # 如果设置为默认，先取消其他默认设置
        if request.is_default:
            db.query(KnowledgeBase).filter(
                KnowledgeBase.user_id == user_id,
                KnowledgeBase.knowledge_base_id != kb_id
            ).update({"is_default": False})

        # 更新知识库
        kb.name = request.name
        kb.description = request.description
        kb.is_default = request.is_default

        db.commit()
        db.refresh(kb)

        return KnowledgeBaseResponse(
            code=200,
            message="知识库更新成功",
            data=KnowledgeBaseItem.from_orm(kb)
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"更新知识库失败: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"更新知识库失败: {str(e)}")


@app.delete("/api/knowledge-base/{kb_id}", tags=["知识库"])
async def delete_knowledge_base(kb_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """删除知识库"""
    try:
        user_id = current_user.id

        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == kb_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not kb:
            raise HTTPException(status_code=404, detail="知识库不存在或无权限访问")

        # 1. 获取知识库下的所有条目
        items = db.query(KnowledgeItemModel).filter(KnowledgeItemModel.knowledge_base_id == kb_id).all()

        # 2. 为每个条目创建删除索引任务
        from models.models import IndexTask
        import uuid
        task_ids = []
        for item in items:
            task_id = str(uuid.uuid4())
            index_task = IndexTask(
                task_id=task_id,
                knowledge_base_id=kb_id,
                document_id=item.item_id,
                task_type="delete",
                status="pending"
            )
            db.add(index_task)
            task_ids.append(task_id)

        # 3. 提交索引任务
        db.commit()

        # 4. 异步处理所有删除索引任务
        async def process_tasks():
            from services.rag_service import process_index_task
            for task_id in task_ids:
                await process_index_task(task_id, db)

        import asyncio
        asyncio.create_task(process_tasks())

        # 5. 删除知识库（级联删除会自动删除相关条目）
        db.delete(kb)
        db.commit()

        return {"code": 200, "message": "知识库删除成功，正在进行索引清理"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除知识库失败: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"删除知识库失败: {str(e)}")


@app.post("/api/knowledge-item", response_model=KnowledgeItemResponse, tags=["知识库"])
async def create_knowledge_item(
    request: KnowledgeItemCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """创建知识库条目"""
    try:
        user_id = current_user.id

        # 检查知识库是否存在且属于当前用户
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == request.knowledge_base_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not kb:
            raise HTTPException(status_code=404, detail="知识库不存在或无权限访问")

        # 对内容进行清洗
        cleaner = NewsCleaner()
        clean_content = cleaner.clean_content(request.content)

        # 创建条目（依赖数据库生成整型 item_id）
        item = KnowledgeItemModel(
            knowledge_base_id=request.knowledge_base_id,
            title=request.title,
            content=request.content,
            clean_content=clean_content,
            source_type=request.source_type,
            source_url=request.source_url,
            source_title=request.source_title,
            source_publisher=request.source_publisher,
            source_date=request.source_date,
            file_name=request.file_name,
            file_size=request.file_size,
            file_type=request.file_type,
            news_id=request.news_id,
            external_content_id=request.external_content_id,
            tags=str(request.tags) if request.tags else None,
            status="pending"
        )

        db.add(item)
        db.commit()
        db.refresh(item)

        # 创建索引任务
        from models.models import IndexTask
        import uuid
        task_id = str(uuid.uuid4())
        index_task = IndexTask(
            task_id=task_id,
            knowledge_base_id=request.knowledge_base_id,
            document_id=item.item_id,
            task_type="add",
            status="pending"
        )
        db.add(index_task)
        db.commit()

        # 异步处理索引任务
        async def process_task():
            from services.rag_service import process_index_task
            await process_index_task(task_id, db)

        import asyncio
        asyncio.create_task(process_task())

        return KnowledgeItemResponse(
            code=200,
            message="条目创建成功，正在进行索引处理",
            data=KnowledgeItem.from_orm(item)
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"创建知识库条目失败: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"创建知识库条目失败: {str(e)}")


@app.get("/api/knowledge-item", response_model=KnowledgeItemListResponse, tags=["知识库"])
async def get_knowledge_items(
    knowledge_base_id: int,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取知识库条目列表"""
    try:
        user_id = current_user.id

        # 检查知识库是否存在且属于当前用户
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == knowledge_base_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not kb:
            raise HTTPException(status_code=404, detail="知识库不存在或无权限访问")

        query = db.query(KnowledgeItemModel).filter(KnowledgeItemModel.knowledge_base_id == knowledge_base_id)

        # 搜索功能
        if search:
            search_filter = f"%{search}%"
            query = query.filter(
                (KnowledgeItemModel.title.like(search_filter)) |
                (KnowledgeItemModel.content.like(search_filter)) |
                (KnowledgeItemModel.clean_content.like(search_filter))
            )

        # 分页
        total = query.count()
        skip = (page - 1) * page_size
        items = query.order_by(KnowledgeItemModel.created_at.desc()).offset(skip).limit(page_size).all()

        # 构建返回结果，添加 region 字段
        result = []
        for item in items:
            knowledge_item = KnowledgeItem.from_orm(item)
            # 从 source_publisher 推断地区
            region = get_region_from_name(item.source_publisher or "")
            knowledge_item.region = region
            knowledge_item.is_collected = True  # 知识库条目都是已收藏的
            result.append(knowledge_item)

        return KnowledgeItemListResponse(
            code=200,
            message="查询成功",
            data=result,
            total=total,
            page=page,
            page_size=page_size
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取知识库条目失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取知识库条目失败: {str(e)}")


@app.get("/api/knowledge-item/{item_id}", response_model=KnowledgeItemResponse, tags=["知识库"])
async def get_knowledge_item_detail(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取知识库条目详情
    
    支持两种类型的条目：
    - 新闻类型（source_type='news'）：从 News 表获取完整内容和图片
    - 上传文件类型（source_type='upload'）：从 ExternalContent 表获取完整内容和图片
    """
    try:
        user_id = current_user.id
        
        # 查询条目并验证权限
        item = db.query(KnowledgeItemModel).join(
            KnowledgeBase,
            KnowledgeItemModel.knowledge_base_id == KnowledgeBase.knowledge_base_id
        ).filter(
            KnowledgeItemModel.item_id == item_id,
            KnowledgeBase.user_id == user_id
        ).first()
        
        if not item:
            raise HTTPException(status_code=404, detail="条目不存在或无权限访问")
        
        # 根据来源类型获取完整内容
        detail_content = item.content
        detail_clean_content = item.clean_content
        image_url = None
        image_data = None
        source_url = item.source_url
        
        if item.source_type == 'news' and item.news_id:
            # 新闻类型：从 News 表获取完整内容和图片
            news = db.query(News).filter(News.id == item.news_id).first()
            if news:
                detail_content = news.content_text_clean or news.content_text or item.content
                detail_clean_content = news.content_text_clean or item.clean_content
                image_url = news.image_url
                image_data = news.image_data
                source_url = news.detail_url or item.source_url
                
        elif item.source_type == 'upload' and item.external_content_id:
            # 上传文件类型：从 ExternalContent 表获取完整内容和图片
            ext_content = db.query(ExternalContent).filter(
                ExternalContent.content_id == item.external_content_id
            ).first()
            if ext_content:
                detail_content = ext_content.content_text_clean or ext_content.content or item.content
                detail_clean_content = ext_content.content_text_clean or item.clean_content
                
                # 解析图片数据
                if ext_content.image_data:
                    try:
                        images = json.loads(ext_content.image_data)
                        if images and len(images) > 0:
                            # 使用第一张图片
                            image_data = images[0].get('base64')
                    except:
                        pass
        
        # 构建返回数据
        knowledge_item = KnowledgeItem.from_orm(item)
        knowledge_item.content = detail_content
        knowledge_item.clean_content = detail_clean_content
        
        # 添加额外字段（通过动态属性）
        knowledge_item_dict = knowledge_item.model_dump()
        knowledge_item_dict['image_url'] = image_url
        knowledge_item_dict['image_data'] = image_data
        knowledge_item_dict['source_url'] = source_url
        
        return KnowledgeItemResponse(
            code=200,
            message="查询成功",
            data=knowledge_item_dict
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取知识库条目详情失败: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"获取知识库条目详情失败: {str(e)}")


@app.put("/api/knowledge-item/{item_id}", response_model=KnowledgeItemResponse, tags=["知识库"])
async def update_knowledge_item(
    item_id: int,
    request: KnowledgeItemUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """更新知识库条目"""
    try:
        user_id = current_user.id

        # 查询条目并验证权限（通过关联的知识库验证）
        item = db.query(KnowledgeItemModel).join(
            KnowledgeBase, 
            KnowledgeItemModel.knowledge_base_id == KnowledgeBase.knowledge_base_id
        ).filter(
            KnowledgeItemModel.item_id == item_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not item:
            raise HTTPException(status_code=404, detail="条目不存在或无权限访问")

        # 更新字段
        if request.title is not None:
            item.title = request.title
        if request.content is not None:
            item.content = request.content
            # 重新清洗内容
            cleaner = NewsCleaner()
            item.clean_content = cleaner.clean_content(request.content)
        if request.tags is not None:
            item.tags = str(request.tags) if request.tags else None

        # 更新状态为待处理
        item.status = "pending"

        db.commit()
        db.refresh(item)

        # 创建索引任务
        from models.models import IndexTask
        import uuid
        task_id = str(uuid.uuid4())
        index_task = IndexTask(
            task_id=task_id,
            knowledge_base_id=item.knowledge_base_id,
            document_id=item.item_id,
            task_type="update",
            status="pending"
        )
        db.add(index_task)
        db.commit()

        # 异步处理索引任务
        async def process_task():
            from services.rag_service import process_index_task
            await process_index_task(task_id, db)

        import asyncio
        asyncio.create_task(process_task())

        return KnowledgeItemResponse(
            code=200,
            message="条目更新成功，正在进行索引处理",
            data=KnowledgeItem.from_orm(item)
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"更新知识库条目失败: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"更新知识库条目失败: {str(e)}")


@app.delete("/api/knowledge-item/{item_id}", tags=["知识库"])
async def delete_knowledge_item(item_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """删除知识库条目"""
    try:
        user_id = current_user.id

        # 查询条目并验证权限（通过关联的知识库验证）
        item = db.query(KnowledgeItemModel).join(
            KnowledgeBase, 
            KnowledgeItemModel.knowledge_base_id == KnowledgeBase.knowledge_base_id
        ).filter(
            KnowledgeItemModel.item_id == item_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not item:
            raise HTTPException(status_code=404, detail="条目不存在或无权限访问")

        # 保存删除前的信息，用于索引任务
        knowledge_base_id = item.knowledge_base_id
        document_id = item.item_id

        # 递增知识库版本号
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == knowledge_base_id
        ).first()
        if kb:
            kb.version += 1
            db.add(kb)

        # 先创建删除索引任务
        from models.models import IndexTask
        import uuid
        task_id = str(uuid.uuid4())
        index_task = IndexTask(
            task_id=task_id,
            knowledge_base_id=knowledge_base_id,
            document_id=document_id,
            task_type="delete",
            status="pending"
        )
        db.add(index_task)
        db.commit()

        # 异步处理索引任务
        async def process_task():
            from services.rag_service import process_index_task
            await process_index_task(task_id, db)

        import asyncio
        asyncio.create_task(process_task())

        # 删除知识库条目
        db.delete(item)
        db.commit()

        return {"code": 200, "message": "条目删除成功，正在进行索引清理"}

    except Exception as e:
        logger.error(f"删除知识库条目失败: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"删除知识库条目失败: {str(e)}")


@app.post("/api/knowledge-items/batch-delete", response_model=BatchDeleteKnowledgeItemsResponse, tags=["知识库"])
async def batch_delete_knowledge_items(
    request: BatchDeleteKnowledgeItemsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """批量删除知识库条目"""
    try:
        user_id = current_user.id
        deleted_count = 0
        failed_ids = []

        # 验证源知识库存在且属于用户
        source_kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == request.source_knowledge_base_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not source_kb:
            raise HTTPException(status_code=404, detail="源知识库不存在或无权限访问")

        # 从指定知识库中查询要删除的条目
        items_to_delete = db.query(KnowledgeItemModel).filter(
            KnowledgeItemModel.knowledge_base_id == request.source_knowledge_base_id,
            KnowledgeItemModel.item_id.in_(request.item_ids)
        ).all()

        # 获取成功查询到的item_id
        valid_item_ids = {item.item_id for item in items_to_delete}

        # 递增知识库版本号（如果有要删除的条目）
        if valid_item_ids:
            source_kb.version += 1
            db.add(source_kb)

        # 检查哪些ID不存在
        for item_id in request.item_ids:
            if item_id not in valid_item_ids:
                failed_ids.append(item_id)
            else:
                # 创建删除索引任务
                from models.models import IndexTask
                import uuid
                item = next(i for i in items_to_delete if i.item_id == item_id)
                task_id = str(uuid.uuid4())
                index_task = IndexTask(
                    task_id=task_id,
                    knowledge_base_id=request.source_knowledge_base_id,
                    document_id=item.item_id,
                    task_type="delete",
                    status="pending"
                )
                db.add(index_task)
                db.delete(item)
                deleted_count += 1

        db.commit()

        # 异步处理索引任务
        async def process_tasks():
            from services.rag_service import process_index_task
            for _ in range(deleted_count):
                await asyncio.sleep(0.1)

        asyncio.create_task(process_tasks())

        return BatchDeleteKnowledgeItemsResponse(
            code=200,
            message=f"成功删除 {deleted_count} 个条目",
            deleted_count=deleted_count,
            failed_ids=failed_ids
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"批量删除知识库条目失败: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"批量删除知识库条目失败: {str(e)}")


@app.post("/api/knowledge-items/batch-move", response_model=BatchMoveKnowledgeItemsResponse, tags=["知识库"])
async def batch_move_knowledge_items(
    request: BatchMoveKnowledgeItemsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """批量移动知识库条目到其他知识库"""
    try:
        user_id = current_user.id
        results = []
        success_count = 0
        failed_count = 0

        # 验证源知识库存在且属于用户
        source_kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == request.source_knowledge_base_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not source_kb:
            raise HTTPException(status_code=404, detail="源知识库不存在或无权限访问")

        # 验证目标知识库存在且属于用户
        target_kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == request.target_knowledge_base_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not target_kb:
            raise HTTPException(status_code=404, detail="目标知识库不存在或无权限访问")

        # 不能移动到同一个知识库
        if request.source_knowledge_base_id == request.target_knowledge_base_id:
            raise HTTPException(status_code=400, detail="源知识库和目标知识库不能相同")

        # 查询源知识库中用户有权访问的要移动的条目
        user_items = db.query(KnowledgeItemModel).filter(
            KnowledgeItemModel.knowledge_base_id == request.source_knowledge_base_id,
            KnowledgeItemModel.item_id.in_(request.item_ids)
        ).all()

        # 创建ID到条目的映射
        item_map = {item.item_id: item for item in user_items}

        # 递增源知识库和目标知识库的版本号（如果有要移动的条目）
        if item_map:
            source_kb.version += 1
            target_kb.version += 1
            db.add(source_kb)
            db.add(target_kb)

        for item_id in request.item_ids:
            if item_id not in item_map:
                results.append(MoveResultItem(
                    item_id=item_id,
                    success=False,
                    message="条目不存在或不属于源知识库"
                ))
                failed_count += 1
                continue

            item = item_map[item_id]

            # 检查目标知识库中是否已存在相同来源的条目（根据 news_id 或 source_url 判断重复）
            existing = None
            if item.news_id:
                existing = db.query(KnowledgeItemModel).filter(
                    KnowledgeItemModel.knowledge_base_id == request.target_knowledge_base_id,
                    KnowledgeItemModel.news_id == item.news_id
                ).first()
            elif item.source_url:
                existing = db.query(KnowledgeItemModel).filter(
                    KnowledgeItemModel.knowledge_base_id == request.target_knowledge_base_id,
                    KnowledgeItemModel.source_url == item.source_url
                ).first()

            if existing:
                results.append(MoveResultItem(
                    item_id=item_id,
                    success=False,
                    message=f"目标知识库中已存在相同文章（{existing.title}），移动失败"
                ))
                failed_count += 1
                continue

            # 移动条目到目标知识库
            item.knowledge_base_id = request.target_knowledge_base_id

            # 创建索引任务（删除旧索引，添加新索引）
            from models.models import IndexTask
            import uuid

            # 删除旧索引任务
            delete_task_id = str(uuid.uuid4())
            delete_task = IndexTask(
                task_id=delete_task_id,
                knowledge_base_id=request.source_knowledge_base_id,
                document_id=item.item_id,
                task_type="delete",
                status="pending"
            )
            db.add(delete_task)

            # 添加新索引任务
            add_task_id = str(uuid.uuid4())
            add_task = IndexTask(
                task_id=add_task_id,
                knowledge_base_id=request.target_knowledge_base_id,
                document_id=item.item_id,
                task_type="add",
                status="pending"
            )
            db.add(add_task)

            results.append(MoveResultItem(
                item_id=item_id,
                success=True,
                message=f"成功移动到知识库 {request.target_knowledge_base_id}"
            ))
            success_count += 1

        db.commit()

        # 异步处理索引任务
        async def process_tasks():
            from services.rag_service import process_index_task
            await asyncio.sleep(0.1)

        asyncio.create_task(process_tasks())

        return BatchMoveKnowledgeItemsResponse(
            code=200,
            message=f"批量移动完成：成功 {success_count} 个，失败 {failed_count} 个",
            success_count=success_count,
            failed_count=failed_count,
            results=results
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"批量移动知识库条目失败: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"批量移动知识库条目失败: {str(e)}")


@app.post("/api/collect-news", response_model=CollectNewsResponse, tags=["知识库"])
async def collect_news_to_knowledge_base(
    request: CollectNewsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """收藏新闻到知识库"""
    try:
        user_id = current_user.id

        # 检查新闻是否存在
        news = db.query(News).filter(News.id == request.news_id).first()
        if not news:
            raise HTTPException(status_code=404, detail="新闻不存在")

        # 检查知识库是否存在且属于用户
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == request.knowledge_base_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not kb:
            raise HTTPException(status_code=404, detail="知识库不存在")

        # 递增知识库版本号
        kb.version += 1
        db.add(kb)

        # 检查是否已经收藏过
        existing = db.query(KnowledgeItemModel).filter(
            KnowledgeItemModel.knowledge_base_id == request.knowledge_base_id,
            KnowledgeItemModel.news_id == request.news_id
        ).first()

        if existing:
            raise HTTPException(status_code=400, detail="该新闻已收藏到此知识库")

        # 获取新闻内容（优先使用清洗后的内容）
        content = news.content_text_clean or news.content_text or ""
        if not content and news.content_html:
            # 如果没有文本内容但有HTML，尝试提取
            from trafilatura import extract
            content = extract(news.content_html) or ""

        # 使用原生SQL插入知识库条目，让数据库生成整型 item_id
        from sqlalchemy import text

        insert_sql = text("""
            INSERT INTO knowledge_items
            (knowledge_base_id, title, content, clean_content, source_type, source_url,
             source_title, source_publisher, source_date, file_type, news_id, status, created_at, updated_at)
            VALUES (:kb_id, :title, :content, :clean_content, :source_type, :source_url,
                   :source_title, :source_publisher, :source_date, :file_type, :news_id, :status, NOW(), NOW())
        """)

        db.execute(insert_sql, {
            'kb_id': request.knowledge_base_id,
            'title': news.title,
            'content': content,
            'clean_content': news.content_text_clean,
            'source_type': 'news',
            'source_url': news.detail_url,
            'source_title': news.title,
            'source_publisher': news.name,
            'source_date': news.publish_time,
            'file_type': 'news',
            'news_id': news.id,
            'status': 'pending'
        })

        # 获取插入的item_id
        item_id = db.execute(text("SELECT LAST_INSERT_ID()")).scalar()

        # 创建索引任务
        from models.models import IndexTask
        import uuid
        task_id = str(uuid.uuid4())
        index_task = IndexTask(
            task_id=task_id,
            knowledge_base_id=request.knowledge_base_id,
            document_id=item_id,
            task_type="add",
            status="pending"
        )
        db.add(index_task)

        # 在 news_collections 表中创建收藏记录（如果不存在）
        collection_sql = text("""
            INSERT IGNORE INTO news_collections (user_id, news_id, created_at)
            VALUES (:user_id, :news_id, NOW())
        """)

        db.execute(collection_sql, {
            'user_id': user_id,
            'news_id': news.id
        })

        db.commit()

        # 异步处理索引任务
        async def process_task():
            from services.rag_service import process_index_task
            await process_index_task(task_id, db)

        import asyncio
        asyncio.create_task(process_task())

        # 立即返回，避免任何后续操作
        return {"code": 200, "message": "新闻收藏成功，正在进行索引处理"}

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        logger.error(f"收藏新闻失败: {e}\n{error_details}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"收藏新闻失败: {str(e)}")


@app.post("/api/add-upload-to-knowledge", response_model=KnowledgeItemResponse, tags=["知识库"])
async def add_upload_to_knowledge_base(
    content_id: int,
    knowledge_base_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """将上传的文件添加到知识库"""
    try:
        user_id = current_user.id

        # 检查外部内容是否存在且属于当前用户（使用 content_id）
        ext_content = db.query(ExternalContent).filter(
            ExternalContent.content_id == content_id,
            ExternalContent.user_id == user_id
        ).first()
        if not ext_content:
            raise HTTPException(status_code=404, detail="文件内容不存在或无权限访问")

        # 检查知识库是否存在且属于当前用户
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == knowledge_base_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not kb:
            raise HTTPException(status_code=404, detail="知识库不存在或无权限访问")

        # 检查是否已经添加过
        existing = db.query(KnowledgeItemModel).filter(
            KnowledgeItemModel.knowledge_base_id == knowledge_base_id,
            KnowledgeItemModel.external_content_id == ext_content.content_id
        ).first()

        if existing:
            raise HTTPException(status_code=400, detail="该文件已添加到此知识库")

        # 递增知识库版本号
        kb.version += 1
        db.add(kb)

        # 创建知识库条目（依赖数据库生成整型 item_id）
        item = KnowledgeItemModel(
            knowledge_base_id=knowledge_base_id,
            title=ext_content.title or ext_content.file_name or "未命名文档",
            content=ext_content.content,
            clean_content=ext_content.clean_content,
            source_type="upload",
            source_title=ext_content.title,
            source_publisher=ext_content.source_publisher,
            source_date=ext_content.source_date,
            file_name=ext_content.file_name,
            file_size=ext_content.file_size,
            file_type=ext_content.file_type,
            external_content_id=ext_content.content_id,
            tags=ext_content.tags,
            status="pending"
        )

        db.add(item)
        db.commit()
        db.refresh(item)

        # 创建索引任务
        from models.models import IndexTask
        import uuid
        task_id = str(uuid.uuid4())
        index_task = IndexTask(
            task_id=task_id,
            knowledge_base_id=knowledge_base_id,
            document_id=item.item_id,
            task_type="add",
            status="pending"
        )
        db.add(index_task)
        db.commit()

        # 异步处理索引任务
        async def process_task():
            from services.rag_service import process_index_task
            await process_index_task(task_id, db)

        import asyncio
        asyncio.create_task(process_task())

        return KnowledgeItemResponse(
            code=200,
            message="文件添加成功，正在进行索引处理",
            data=KnowledgeItem.from_orm(item)
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"添加文件到知识库失败: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"添加文件到知识库失败: {str(e)}")


# ==================== 聚类分析相关接口 ====================

def calculate_optimal_k(article_count: int) -> int:
    """
    根据文章数量计算合理的K值

    规则：
    - 文章数 < 10: K=2
    - 文章数 10-30: K=3
    - 文章数 31-50: K=4
    - 文章数 51-100: K=5
    - 文章数 101-200: K=6-8
    - 文章数 > 200: K=8-10

    同时确保 K 不超过文章数的平方根，且在 2-20 之间
    """
    import math

    if article_count < 10:
        k = 2
    elif article_count <= 30:
        k = 3
    elif article_count <= 50:
        k = 4
    elif article_count <= 100:
        k = 5
    elif article_count <= 200:
        k = min(8, max(6, article_count // 30))
    else:
        k = min(10, max(8, article_count // 40))

    # 确保 K 不超过文章数的平方根
    max_k = max(2, int(math.sqrt(article_count)))
    k = min(k, max_k)

    # 确保在 2-20 范围内
    k = max(2, min(20, k))

    return k


@app.post(
    "/api/cluster-analysis/create",
    tags=["聚类分析"],
    # response_model=ClusterAnalysisResponse,
    dependencies=[Depends(security)]
)
async def create_cluster_analysis(
    request: ClusterAnalysisRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    创建聚类分析（支持K-means和DBSCAN）

    对指定知识库进行聚类分析，生成可视化图表。

    **通用参数：**
    - **knowledge_base_id**: 知识库ID
    - **algorithm**: 聚类算法（kmeans或dbscan），默认kmeans

    **K-means参数：**
    - **k_value**: K值（聚类数量），可选，不指定则自动计算
      - 用户可设置范围：2-20
      - 自动计算规则：
        - 文章数 < 10: K=2
        - 文章数 10-30: K=3
        - 文章数 31-50: K=4
        - 文章数 51-100: K=5
        - 文章数 > 100: K=6-10（根据文章数量动态调整）

    **DBSCAN参数：**
    - **eps**: 邻域半径（余弦距离），控制聚类的紧密程度
      - 用户可设置范围：0.3-1.0（推荐0.6-0.9）
      - 默认值：根据数据集大小自动设置（小数据集0.8，大数据集0.7）
      - 说明：eps越大，聚类越宽松，包含的文章越多；eps越小，聚类越严格，噪音点越多
      - 自动调整：当噪音点超过40%时，系统会自动放宽eps（最大0.95）

    - **min_samples**: 形成核心点所需的最小样本数
      - 用户可设置范围：2-10（推荐2-5）
      - 默认值：根据数据集大小自动设置（小数据集2，大数据集3）
      - 说明：min_samples越大，聚类越严格，需要更多邻居才能形成聚类
      - 自动调整：当参数不合理时（如超出范围），系统会自动调整到合理范围

    **DBSCAN算法说明：**
    DBSCAN是一种基于密度的聚类算法，能够自动发现任意形状的聚类，并识别噪音点（离群点）。
    - 优点：不需要预设聚类数量，能发现独特的离群文章
    - 适用场景：话题分布不均匀、需要发现独特视角的场景
    - 返回数据：包含宏观视图（散点图）、内容视图（热点排行）、独特视角（离群点分析）
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 如果是kmeans算法，使用流式响应
        if request.algorithm == "kmeans":
            # 1. 创建任务和子任务记录（在流式响应外创建，确保任务ID可用）
            import uuid
            from datetime import datetime
            from models.models import AnalysisTask, AnalysisSubtask, KnowledgeBase

            task_id = str(uuid.uuid4())
            subtask_id = str(uuid.uuid4())

            # 获取知识库版本
            kb = db.query(KnowledgeBase).filter(
                KnowledgeBase.knowledge_base_id == request.knowledge_base_id,
                KnowledgeBase.user_id == user_id
            ).first()
            if not kb:
                raise HTTPException(status_code=404, detail="知识库不存在或无权限访问")
            kb_version = kb.version

            # 创建主任务
            task = AnalysisTask(
                task_id=task_id,
                user_id=user_id,
                knowledge_base_id=request.knowledge_base_id,
                algorithms=json.dumps(["kmeans"]),
                algorithm_params=json.dumps({"k_value": request.k_value}),
                kb_version=kb_version,
                status="running",
                progress=0,
                current_step="开始K-means聚类分析",
                created_at=datetime.now(),
                started_at=datetime.now()
            )
            db.add(task)

            # 创建子任务
            subtask = AnalysisSubtask(
                subtask_id=subtask_id,
                task_id=task_id,
                algorithm="kmeans",
                status="running",
                progress=0,
                started_at=datetime.now()
            )
            db.add(subtask)
            db.commit()

            logger.info(f"开始K-means聚类分析: user_id={user_id}, knowledge_base_id={request.knowledge_base_id}, task_id={task_id}")

            async def stream_kmeans_response():
                try:
                    # 1. 发送开始信息（使用SSE格式），包含task_id
                    yield b"data: " + json.dumps({
                        "type": "status",
                        "message": "开始K-means聚类分析",
                        "task_id": task_id,
                        "timestamp": datetime.now().isoformat()
                    }).encode("utf-8") + b"\n\n"

                    # 2. 导入服务函数并执行分析
                    from services.cluster_analysis_service import perform_cluster_analysis
                    
                    # 执行聚类分析
                    analysis = await perform_cluster_analysis(
                        user_id=user_id,
                        knowledge_base_id=request.knowledge_base_id,
                        algorithm=request.algorithm,
                        k_value=request.k_value,
                        eps=request.eps,
                        min_samples=request.min_samples,
                        kb_version=kb_version,
                        db=db
                    )

                    # 更新子任务状态为完成
                    subtask.status = "completed"
                    subtask.progress = 100
                    subtask.completed_at = datetime.now()
                    subtask.result_id = analysis.analysis_id

                    # 更新主任务状态
                    task.status = "completed"
                    task.progress = 50
                    task.current_step = "K-means聚类分析完成，开始生成分析概览"
                    db.commit()

                    # 添加延迟，确保APIFox有时间显示每条消息
                    await asyncio.sleep(1)

                    # 3. 发送散点图数据
                    scatter_plot_data = json.loads(analysis.scatter_plot_data) if analysis.scatter_plot_data else []
                    yield b"data: " + json.dumps({
                        "type": "scatter_plot",
                        "data": scatter_plot_data,
                        "message": "散点图数据生成完成",
                        "timestamp": datetime.now().isoformat()
                    }).encode("utf-8") + b"\n\n"

                    # 添加延迟
                    await asyncio.sleep(1)

                    # 4. 发送词云数据
                    wordcloud_data = json.loads(analysis.wordcloud_data) if analysis.wordcloud_data else []
                    yield b"data: " + json.dumps({
                        "type": "wordcloud",
                        "data": wordcloud_data,
                        "message": "词云数据生成完成",
                        "timestamp": datetime.now().isoformat()
                    }).encode("utf-8") + b"\n\n"

                    # 添加延迟
                    await asyncio.sleep(1)

                    # 5. 发送柱状图数据
                    bar_chart_data = json.loads(analysis.bar_chart_data) if analysis.bar_chart_data else {}
                    yield b"data: " + json.dumps({
                        "type": "bar_chart",
                        "data": bar_chart_data,
                        "message": "柱状图数据生成完成",
                        "timestamp": datetime.now().isoformat()
                    }).encode("utf-8") + b"\n\n"

                    # 添加延迟
                    await asyncio.sleep(1)

                    # 6. 发送聚类详情数据
                    clusters_data = json.loads(analysis.clusters_data) if analysis.clusters_data else []
                    clusters_list = []
                    for c in clusters_data:
                        try:
                            cluster_info = ClusterInfo.model_validate(c)
                            clusters_list.append(cluster_info.model_dump())
                        except Exception as e:
                            logger.error(f"[CREATE] 转换cluster失败: {e}, 数据: {c}")

                    yield b"data: " + json.dumps({
                        "type": "clusters",
                        "data": clusters_list,
                        "message": "聚类详情生成完成",
                        "timestamp": datetime.now().isoformat()
                    }).encode("utf-8") + b"\n\n"

                    # 添加延迟
                    await asyncio.sleep(1)

                    # 7. 生成分析概览（在流式响应中异步生成）
                    from services.single_analysis_overview_service import generate_single_analysis_overview

                    analysis_data = {
                        'analysis_id': analysis.analysis_id,
                        'algorithm': 'kmeans',
                        'article_count': analysis.article_count,
                        'k_value': analysis.k_value,
                        'clusters': clusters_data,
                        'scatter_plot_data': scatter_plot_data,
                        'wordcloud_data': wordcloud_data
                    }

                    overview_result = await generate_single_analysis_overview(
                        knowledge_base_id=request.knowledge_base_id,
                        user_id=user_id,
                        algorithm="kmeans",
                        analysis_data=analysis_data,
                        db=db
                    )

                    # 更新任务状态为完全完成
                    task.progress = 100
                    task.current_step = "分析概览生成完成"
                    task.completed_at = datetime.now()
                    db.commit()

                    # 8. 发送完成信息，包含分析概览
                    # generate_single_analysis_overview 返回 {"success": True, "overview_id": ..., "algorithm": ..., "message": ..., "key_findings": [...], "algorithm_insights": [...], ...}
                    overview_id = overview_result.get('overview_id') if overview_result.get('success') else None
                    overview_content = overview_result.get('message', '')

                    response_data = {
                        "analysis_id": analysis.analysis_id,
                        "knowledge_base_id": analysis.knowledge_base_id,
                        "algorithm": analysis.algorithm,
                        "k_value": analysis.k_value,
                        "article_count": analysis.article_count,
                        "status": analysis.status,
                        "created_at": analysis.created_at.isoformat(),
                        "completed_at": analysis.completed_at.isoformat() if analysis.completed_at else None,
                        "task_id": task_id,
                        "analysis_result_preview_id": overview_id,
                        "overview_content": overview_content,
                        "overview": overview_content,
                        "key_findings": overview_result.get('key_findings', []),
                        "algorithm_insights": overview_result.get('algorithm_insights', []),
                        "academic_value": overview_result.get('academic_value', ''),
                        "summary": overview_result.get('summary', overview_content)
                    }

                    yield b"data: " + json.dumps({
                        "type": "complete",
                        "data": response_data,
                        "message": "K-means聚类分析完成",
                        "timestamp": datetime.now().isoformat()
                    }).encode("utf-8") + b"\n\n"

                    # 发送结束标记
                    yield b"event: end\n"
                    yield b"data: \n\n"

                except Exception as e:
                    logger.error(f"[STREAM-KMEANS] 流式响应异常: {e}", exc_info=True)
                    try:
                        # 尝试更新任务状态为失败
                        task.status = "failed"
                        task.current_step = f"分析失败: {str(e)[:200]}"
                        task.completed_at = datetime.now()
                        subtask.status = "failed"
                        subtask.completed_at = datetime.now()
                        db.commit()
                    except Exception:
                        logger.error("[STREAM-KMEANS] 更新任务失败状态时出错", exc_info=True)
                    # 发送错误事件给前端，确保前端能收到错误信息
                    try:
                        yield b"data: " + json.dumps({
                            "type": "error",
                            "message": f"K-means聚类分析失败: {str(e)[:500]}",
                            "timestamp": datetime.now().isoformat()
                        }).encode("utf-8") + b"\n\n"
                        yield b"event: end\n"
                        yield b"data: \n\n"
                    except Exception:
                        pass

            # 创建StreamingResponse时添加正确的响应头
            return StreamingResponse(
                stream_kmeans_response(),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                    "X-Accel-Buffering": "no"
                }
            )
        else:  # dbscan算法，使用原有实现
            # 1. 创建任务和子任务记录
            import uuid
            from datetime import datetime
            from models.models import AnalysisTask, AnalysisSubtask, KnowledgeBase

            task_id = str(uuid.uuid4())
            subtask_id = str(uuid.uuid4())

            # 获取知识库版本
            kb = db.query(KnowledgeBase).filter(
                KnowledgeBase.knowledge_base_id == request.knowledge_base_id,
                KnowledgeBase.user_id == user_id
            ).first()
            if not kb:
                raise HTTPException(status_code=404, detail="知识库不存在或无权限访问")
            kb_version = kb.version

            # 创建主任务
            task = AnalysisTask(
                task_id=task_id,
                user_id=user_id,
                knowledge_base_id=request.knowledge_base_id,
                algorithms=json.dumps(["dbscan"]),
                algorithm_params=json.dumps({"eps": request.eps, "min_samples": request.min_samples}),
                kb_version=kb_version,
                status="running",
                progress=0,
                current_step="开始DBSCAN聚类分析",
                created_at=datetime.now(),
                started_at=datetime.now()
            )
            db.add(task)

            # 创建子任务
            subtask = AnalysisSubtask(
                subtask_id=subtask_id,
                task_id=task_id,
                algorithm="dbscan",
                status="running",
                progress=0,
                started_at=datetime.now()
            )
            db.add(subtask)
            db.commit()

            # 2. 导入服务函数并执行分析
            from services.cluster_analysis_service import perform_cluster_analysis

            analysis = await perform_cluster_analysis(
                user_id=user_id,
                knowledge_base_id=request.knowledge_base_id,
                algorithm=request.algorithm,
                k_value=request.k_value,
                eps=request.eps,
                min_samples=request.min_samples,
                kb_version=kb_version,
                db=db
            )

            # 更新子任务状态为完成
            subtask.status = "completed"
            subtask.progress = 100
            subtask.completed_at = datetime.now()
            subtask.result_id = analysis.analysis_id

            # 更新主任务状态
            task.status = "completed"
            task.progress = 50
            task.current_step = "DBSCAN聚类分析完成，开始生成分析概览"
            db.commit()

            # 3. 构造响应数据
            clusters_data = json.loads(analysis.clusters_data) if analysis.clusters_data else []

            # 转换clusters数据
            clusters_list = []
            for c in clusters_data:
                try:
                    cluster_info = ClusterInfo.model_validate(c)
                    clusters_list.append(cluster_info)
                except Exception as e:
                    logger.error(f"[CREATE] 转换cluster失败: {e}, 数据: {c}")
                    raise

            # 解析DBSCAN的三个视图数据
            macro_view = json.loads(analysis.macro_view_data) if analysis.macro_view_data else []
            content_view = json.loads(analysis.content_view_data) if analysis.content_view_data else []
            outlier_view = json.loads(analysis.outlier_view_data) if analysis.outlier_view_data else []

            # 4. 生成分析概览
            from services.single_analysis_overview_service import generate_single_analysis_overview

            analysis_data = {
                'analysis_id': analysis.analysis_id,
                'algorithm': 'dbscan',
                'article_count': analysis.article_count,
                'eps': analysis.eps,
                'min_samples': analysis.min_samples,
                'total_clusters': analysis.total_clusters,
                'noise_count': analysis.noise_count,
                'clusters': clusters_data,
                'macro_view_data': macro_view
            }

            overview_result = await generate_single_analysis_overview(
                knowledge_base_id=request.knowledge_base_id,
                user_id=user_id,
                algorithm="dbscan",
                analysis_data=analysis_data,
                db=db
            )

            # 更新任务状态为完全完成
            task.progress = 100
            task.current_step = "分析概览生成完成"
            task.completed_at = datetime.now()
            db.commit()

            # 5. 构建响应数据
            # generate_single_analysis_overview 返回 {"success": True, "overview_id": ..., "algorithm": ..., "message": ..., "key_findings": [...], ...}
            overview_id = overview_result.get('overview_id') if overview_result.get('success') else None
            overview_content = overview_result.get('message', '')

            response_data = ClusterAnalysisData(
                analysis_id=analysis.analysis_id,
                knowledge_base_id=analysis.knowledge_base_id,
                algorithm=analysis.algorithm,
                eps=analysis.eps,
                min_samples=analysis.min_samples,
                total_clusters=analysis.total_clusters,
                noise_count=analysis.noise_count,
                article_count=analysis.article_count,
                macro_view_data=macro_view,
                content_view_data=content_view,
                outlier_view_data=outlier_view,
                clusters=clusters_list,
                status=analysis.status,
                created_at=analysis.created_at,
                completed_at=analysis.completed_at,
                task_id=task_id,
                analysis_result_preview_id=overview_id,
                overview_content=overview_content,
                overview=overview_content,
                key_findings=overview_result.get('key_findings', []),
                algorithm_insights=overview_result.get('algorithm_insights', []),
                academic_value=overview_result.get('academic_value', ''),
                summary=overview_result.get('summary', overview_content)
            )

            return ClusterAnalysisResponse(
                code=200,
                message="聚类分析完成",
                data=response_data
            )

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"创建聚类分析失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"创建聚类分析失败: {str(e)}")


@app.get(
    "/api/cluster-analysis/list",
    tags=["聚类分析"],
    response_model=ClusterAnalysisListResponse,
    dependencies=[Depends(security)]
)
async def list_cluster_analysis(
    knowledge_base_id: Optional[int] = None,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    获取聚类分析列表

    获取用户的所有聚类分析记录，可按知识库ID筛选。

    - **knowledge_base_id**: 可选，筛选指定知识库的分析记录
    """
    try:
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 构建查询
        query = db.query(ClusterAnalysis).filter(ClusterAnalysis.user_id == user_id)

        if knowledge_base_id:
            query = query.filter(ClusterAnalysis.knowledge_base_id == knowledge_base_id)

        # 按创建时间倒序排列
        analyses = query.order_by(ClusterAnalysis.created_at.desc()).all()

        # 获取知识库名称映射
        kb_ids = list(set([a.knowledge_base_id for a in analyses]))
        kbs = db.query(KnowledgeBase).filter(KnowledgeBase.knowledge_base_id.in_(kb_ids)).all()
        kb_name_map = {kb.knowledge_base_id: kb.name for kb in kbs}

        # 构造响应数据
        result = []
        for analysis in analyses:
            result.append(ClusterAnalysisListItem(
                analysis_id=analysis.analysis_id,
                knowledge_base_id=analysis.knowledge_base_id,
                knowledge_base_name=kb_name_map.get(analysis.knowledge_base_id),
                algorithm=analysis.algorithm,
                k_value=analysis.k_value,
                eps=analysis.eps,
                min_samples=analysis.min_samples,
                article_count=analysis.article_count,
                status=analysis.status,
                created_at=analysis.created_at,
                completed_at=analysis.completed_at
            ))

        return ClusterAnalysisListResponse(
            code=200,
            message="获取成功",
            data=result,
            total=len(result)
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取聚类分析列表失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取聚类分析列表失败: {str(e)}")


@app.get(
    "/api/cluster-analysis/{analysis_id}",
    tags=["聚类分析"],
    response_model=ClusterAnalysisResponse,
    dependencies=[Depends(security)]
)
async def get_cluster_analysis(
    analysis_id: int,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    获取聚类分析结果

    根据分析ID获取聚类分析的详细结果，包括所有图表和聚类信息。
    """
    try:
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 查询分析记录
        analysis = db.query(ClusterAnalysis).filter(
            ClusterAnalysis.analysis_id == analysis_id,
            ClusterAnalysis.user_id == user_id
        ).first()

        if not analysis:
            raise HTTPException(status_code=404, detail="分析记录不存在或无权访问")

        # 构造响应数据
        clusters_data = json.loads(analysis.clusters_data) if analysis.clusters_data else []

        # 调试日志
        logger.info(f"clusters_data类型: {type(clusters_data)}, 长度: {len(clusters_data)}")
        if clusters_data:
            logger.info(f"第一个cluster数据: {clusters_data[0]}")

        # 转换clusters数据
        clusters_list = []
        for c in clusters_data:
            try:
                cluster_info = ClusterInfo.model_validate(c)
                clusters_list.append(cluster_info)
            except Exception as e:
                logger.error(f"转换cluster失败: {e}, 数据: {c}")
                raise

        # 根据算法类型构造不同的响应数据
        if analysis.algorithm == "kmeans":
            # 解析 JSON 数据
            scatter_plot_data = json.loads(analysis.scatter_plot_data) if analysis.scatter_plot_data else []
            wordcloud_data = json.loads(analysis.wordcloud_data) if analysis.wordcloud_data else []
            bar_chart_data = json.loads(analysis.bar_chart_data) if analysis.bar_chart_data else {}

            response_data = ClusterAnalysisData(
                analysis_id=analysis.analysis_id,
                knowledge_base_id=analysis.knowledge_base_id,
                algorithm=analysis.algorithm,
                k_value=analysis.k_value,
                article_count=analysis.article_count,
                scatter_plot_data=scatter_plot_data,
                wordcloud_data=wordcloud_data,
                bar_chart_data=bar_chart_data,
                clusters=clusters_list,
                status=analysis.status,
                created_at=analysis.created_at,
                completed_at=analysis.completed_at
            )
        else:  # dbscan
            # 解析DBSCAN的三个视图数据
            macro_view = json.loads(analysis.macro_view_data) if analysis.macro_view_data else []
            content_view = json.loads(analysis.content_view_data) if analysis.content_view_data else []
            outlier_view = json.loads(analysis.outlier_view_data) if analysis.outlier_view_data else []

            response_data = ClusterAnalysisData(
                analysis_id=analysis.analysis_id,
                knowledge_base_id=analysis.knowledge_base_id,
                algorithm=analysis.algorithm,
                eps=analysis.eps,
                min_samples=analysis.min_samples,
                total_clusters=analysis.total_clusters,
                noise_count=analysis.noise_count,
                article_count=analysis.article_count,
                macro_view_data=macro_view,
                content_view_data=content_view,
                outlier_view_data=outlier_view,
                clusters=clusters_list,
                status=analysis.status,
                created_at=analysis.created_at,
                completed_at=analysis.completed_at
            )

        return ClusterAnalysisResponse(
            code=200,
            message="获取成功",
            data=response_data
        )

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"获取聚类分析失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"获取聚类分析失败: {str(e)}")


@app.delete(
    "/api/cluster-analysis/{analysis_id}",
    tags=["聚类分析"]
)
async def delete_cluster_analysis(
    analysis_id: int,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    删除聚类分析记录

    删除指定的聚类分析记录。只有记录的所有者才能删除。

    - **analysis_id**: 分析ID
    """
    try:
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 查询分析记录
        analysis = db.query(ClusterAnalysis).filter(
            ClusterAnalysis.analysis_id == analysis_id,
            ClusterAnalysis.user_id == user_id
        ).first()

        if not analysis:
            raise HTTPException(status_code=404, detail="分析记录不存在或无权访问")

        # 删除数据库记录（JSON数据存储在数据库中，会自动删除）
        db.delete(analysis)
        db.commit()

        logger.info(f"用户 {user_id} 删除了聚类分析记录 {analysis_id}")

        return {
            "code": 200,
            "message": "删除成功"
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"删除聚类分析失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"删除聚类分析失败: {str(e)}")


# ==================== 情感分析相关接口 ====================

@app.post(
    "/api/v1/sentiment-analysis",
    response_model=SentimentAnalysisResponse,
    tags=["情感分析"]
)
async def create_sentiment_analysis(
    request: SentimentAnalysisRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    创建情感分析

    对指定知识库进行情感分析，生成 ECharts 可视化数据（情感趋势图和语义着色词云图）。
    同时生成分析概览并创建任务记录。

    - **knowledge_base_id**: 知识库ID
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 1. 创建任务和子任务记录
        import uuid
        from datetime import datetime
        from models.models import AnalysisTask, AnalysisSubtask, KnowledgeBase

        task_id = str(uuid.uuid4())
        subtask_id = str(uuid.uuid4())

        # 获取知识库版本
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == request.knowledge_base_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not kb:
            raise HTTPException(status_code=404, detail="知识库不存在或无权限访问")
        kb_version = kb.version

        # 创建主任务
        task = AnalysisTask(
            task_id=task_id,
            user_id=user_id,
            knowledge_base_id=request.knowledge_base_id,
            algorithms=json.dumps(["sentiment"]),
            algorithm_params=json.dumps({}),
            kb_version=kb_version,
            status="running",
            progress=0,
            current_step="开始情感分析",
            created_at=datetime.now(),
            started_at=datetime.now()
        )
        db.add(task)

        # 创建子任务
        subtask = AnalysisSubtask(
            subtask_id=subtask_id,
            task_id=task_id,
            algorithm="sentiment",
            status="running",
            progress=0,
            started_at=datetime.now()
        )
        db.add(subtask)
        db.commit()

        logger.info(f"开始情感分析: user_id={user_id}, knowledge_base_id={request.knowledge_base_id}, task_id={task_id}")

        # 2. 调用情感分析服务
        from services.sentiment_analysis_service import perform_sentiment_analysis_with_progress

        analysis = await perform_sentiment_analysis_with_progress(
            user_id=user_id,
            knowledge_base_id=request.knowledge_base_id,
            kb_version=kb_version,
            db=db
        )

        logger.info(f"情感分析完成: analysis_id={analysis.analysis_id}")

        # 更新子任务状态为完成
        subtask.status = "completed"
        subtask.progress = 100
        subtask.completed_at = datetime.now()
        subtask.result_id = analysis.analysis_id

        # 更新主任务状态
        task.status = "completed"
        task.progress = 50
        task.current_step = "情感分析完成，开始生成分析概览"
        db.commit()

        # 3. 解析 JSON 数据
        sentiment_trend_data = json.loads(analysis.sentiment_trend_data) if analysis.sentiment_trend_data else {}
        wordcloud_data = json.loads(analysis.wordcloud_data) if analysis.wordcloud_data else []
        articles_sentiment_data = json.loads(analysis.articles_sentiment_data) if analysis.articles_sentiment_data else []

        # 4. 生成分析概览
        from services.single_analysis_overview_service import generate_single_analysis_overview

        analysis_data = {
            'analysis_id': analysis.analysis_id,
            'article_count': analysis.article_count,
            'sentiment_trend_data': sentiment_trend_data,
            'wordcloud_data': wordcloud_data,
            'articles_sentiment_data': articles_sentiment_data
        }

        overview_result = await generate_single_analysis_overview(
            knowledge_base_id=request.knowledge_base_id,
            user_id=user_id,
            algorithm="sentiment",
            analysis_data=analysis_data,
            db=db
        )

        # 更新任务状态为完全完成
        task.progress = 100
        task.current_step = "分析概览生成完成"
        task.completed_at = datetime.now()
        db.commit()

        logger.info(f"情感分析概览生成完成: task_id={task_id}")

        # 5. 构建响应数据
        overview_id = overview_result.get('overview_id') if overview_result.get('success') else None
        overview_content = overview_result.get('message', '')

        response_data = SentimentAnalysisData(
            analysis_id=analysis.analysis_id,
            knowledge_base_id=analysis.knowledge_base_id,
            article_count=analysis.article_count,
            sentiment_trend_data=sentiment_trend_data,
            wordcloud_data=wordcloud_data,
            articles_sentiment_data=articles_sentiment_data,
            status=analysis.status,
            created_at=analysis.created_at,
            completed_at=analysis.completed_at,
            task_id=task_id,
            analysis_result_preview_id=overview_id,
            overview_content=overview_content,
            overview=overview_content,
            key_findings=overview_result.get('key_findings', []),
            algorithm_insights=overview_result.get('algorithm_insights', []),
            academic_value=overview_result.get('academic_value', ''),
            summary=overview_result.get('summary', overview_content)
        )

        return SentimentAnalysisResponse(
            code=200,
            message="情感分析完成",
            data=response_data
        )

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"创建情感分析失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"创建情感分析失败: {str(e)}")


@app.websocket("/ws/sentiment-analysis/{knowledge_base_id}")
async def websocket_sentiment_analysis(
    websocket: WebSocket,
    knowledge_base_id: int,
    token: str = Query(...)
):
    """
    WebSocket端点：执行情感分析并实时推送进度
    
    连接参数：
    - knowledge_base_id: 知识库ID（路径参数）
    - token: 认证token（查询参数 ?token=xxx）
    
    消息格式：
    {
        "type": "progress",
        "percent": 30,
        "message": "正在分析第5/20篇文章",
        "partial_data": {...}  // 可选，部分图表数据
    }
    
    {
        "type": "complete",
        "data": {...}  // 完整分析结果
    }
    
    {
        "type": "error",
        "message": "错误信息"
    }
    """
    await websocket.accept()

    # 手动创建数据库会话（WebSocket不能使用Depends）
    from config.database import SessionLocal
    db = SessionLocal()

    try:
        # 验证token
        payload = verify_token(token)
        if not payload:
            await websocket.send_json({
                "type": "error",
                "message": "无效的token"
            })
            return
        user_id = int(payload.get("sub"))

        # 1. 创建任务和子任务记录
        import uuid
        from datetime import datetime
        from models.models import AnalysisTask, AnalysisSubtask, KnowledgeBase

        task_id = str(uuid.uuid4())
        subtask_id = str(uuid.uuid4())

        # 获取知识库版本
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == knowledge_base_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not kb:
            await websocket.send_json({
                "type": "error",
                "message": "知识库不存在或无权限访问"
            })
            return
        kb_version = kb.version

        # 创建主任务
        task = AnalysisTask(
            task_id=task_id,
            user_id=user_id,
            knowledge_base_id=knowledge_base_id,
            algorithms=json.dumps(["sentiment"]),
            algorithm_params=json.dumps({}),
            kb_version=kb_version,
            status="running",
            progress=0,
            current_step="开始情感分析",
            created_at=datetime.now(),
            started_at=datetime.now()
        )
        db.add(task)

        # 创建子任务
        subtask = AnalysisSubtask(
            subtask_id=subtask_id,
            task_id=task_id,
            algorithm="sentiment",
            status="running",
            progress=0,
            started_at=datetime.now()
        )
        db.add(subtask)
        db.commit()

        # 导入进度版的情感分析函数
        from services.sentiment_analysis_service import perform_sentiment_analysis_with_progress

        logger.info(f"WebSocket情感分析开始: user_id={user_id}, knowledge_base_id={knowledge_base_id}, task_id={task_id}")

        # 创建进度队列用于线程安全通信
        progress_queue = asyncio.Queue()

        # 进度回调函数
        # 获取事件循环引用，用于线程安全通信
        loop = asyncio.get_event_loop()
        def progress_callback(percent: int, message: str, partial_data: Optional[Dict] = None):
            """线程安全的进度回调"""
            try:
                msg = {
                    "type": "progress",
                    "percent": percent,
                    "message": message
                }
                if partial_data:
                    msg["partial_data"] = partial_data
                # 使用asyncio.create_task确保线程安全
                loop.call_soon_threadsafe(progress_queue.put_nowait, msg)
            except Exception as e:
                logger.warning(f"进度回调失败: {e}")

        # 启动分析任务
        analysis_task = asyncio.create_task(
            perform_sentiment_analysis_with_progress(
                user_id=user_id,
                knowledge_base_id=knowledge_base_id,
                kb_version=kb_version,
                db=db,
                progress_callback=progress_callback
            )
        )

        # 持续推送进度消息
        try:
            while not analysis_task.done():
                try:
                    # 等待队列消息，超时0.1秒检查任务状态
                    msg = await asyncio.wait_for(progress_queue.get(), timeout=0.1)
                    await websocket.send_json(msg)
                except asyncio.TimeoutError:
                    continue

            # 任务完成
            analysis = await analysis_task

            # 更新子任务状态为完成
            subtask.status = "completed"
            subtask.progress = 100
            subtask.completed_at = datetime.now()
            subtask.result_id = analysis.analysis_id

            # 更新主任务状态
            task.status = "completed"
            task.progress = 50
            task.current_step = "情感分析完成，开始生成分析概览"
            db.commit()

            # 解析完整数据
            sentiment_trend_data = json.loads(analysis.sentiment_trend_data) if analysis.sentiment_trend_data else {}
            wordcloud_data = json.loads(analysis.wordcloud_data) if analysis.wordcloud_data else []
            articles_sentiment_data = json.loads(analysis.articles_sentiment_data) if analysis.articles_sentiment_data else []

            # 2. 生成分析概览
            from services.single_analysis_overview_service import generate_single_analysis_overview

            analysis_data = {
                'analysis_id': analysis.analysis_id,
                'article_count': analysis.article_count,
                'sentiment_trend_data': sentiment_trend_data,
                'wordcloud_data': wordcloud_data,
                'articles_sentiment_data': articles_sentiment_data
            }

            overview_result = await generate_single_analysis_overview(
                knowledge_base_id=knowledge_base_id,
                user_id=user_id,
                algorithm="sentiment",
                analysis_data=analysis_data,
                db=db
            )

            # 更新任务状态为完全完成
            task.progress = 100
            task.current_step = "分析概览生成完成"
            task.completed_at = datetime.now()
            db.commit()

            logger.info(f"WebSocket情感分析概览生成完成: task_id={task_id}")

            # 3. 构建响应数据
            overview_id = overview_result.get('overview_id') if overview_result.get('success') else None
            overview_content = overview_result.get('message', '')

            # 发送完整结果，包含task_id和分析概览
            await websocket.send_json({
                "type": "complete",
                "percent": 100,
                "data": {
                    "analysis_id": analysis.analysis_id,
                    "knowledge_base_id": analysis.knowledge_base_id,
                    "article_count": analysis.article_count,
                    "sentiment_trend_data": sentiment_trend_data,
                    "wordcloud_data": wordcloud_data,
                    "articles_sentiment_data": articles_sentiment_data,
                    "status": analysis.status,
                    "created_at": analysis.created_at.isoformat() if analysis.created_at else None,
                    "completed_at": analysis.completed_at.isoformat() if analysis.completed_at else None,
                    "task_id": task_id,
                    "analysis_result_preview_id": overview_id,
                    "overview_content": overview_content,
                    "overview": overview_content,
                    "key_findings": overview_result.get('key_findings', []),
                    "algorithm_insights": overview_result.get('algorithm_insights', []),
                    "academic_value": overview_result.get('academic_value', ''),
                    "summary": overview_result.get('summary', overview_content)
                }
            })

            logger.info(f"WebSocket情感分析完成: analysis_id={analysis.analysis_id}, task_id={task_id}")

        except WebSocketDisconnect:
            logger.info("WebSocket客户端断开连接")
        except Exception as e:
            logger.error(f"WebSocket推送失败: {e}")
            await websocket.send_json({
                "type": "error",
                "message": str(e)
            })

    except Exception as e:
        import traceback
        logger.error(f"WebSocket情感分析失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        try:
            await websocket.send_json({
                "type": "error",
                "message": str(e)
            })
        except:
            pass
    finally:
        try:
            db.close()
        except:
            pass
        try:
            await websocket.close()
        except:
            pass


@app.get(
    "/api/v1/sentiment-analysis",
    response_model=SentimentAnalysisListResponse,
    tags=["情感分析"]
)
async def list_sentiment_analysis(
    knowledge_base_id: Optional[int] = None,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    获取情感分析列表

    获取用户的所有情感分析记录，可按知识库ID筛选。

    - **knowledge_base_id**: 可选，筛选指定知识库的分析记录
    """
    try:
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 构建查询
        query = db.query(SentimentAnalysis).filter(SentimentAnalysis.user_id == user_id)

        if knowledge_base_id:
            query = query.filter(SentimentAnalysis.knowledge_base_id == knowledge_base_id)

        # 按创建时间倒序排列
        analyses = query.order_by(SentimentAnalysis.created_at.desc()).all()

        # 获取知识库名称映射
        kb_ids = list(set([a.knowledge_base_id for a in analyses]))
        kbs = db.query(KnowledgeBase).filter(KnowledgeBase.knowledge_base_id.in_(kb_ids)).all()
        kb_name_map = {kb.knowledge_base_id: kb.name for kb in kbs}

        # 构造响应数据
        result = []
        for analysis in analyses:
            result.append(SentimentAnalysisListItem(
                analysis_id=analysis.analysis_id,
                knowledge_base_id=analysis.knowledge_base_id,
                knowledge_base_name=kb_name_map.get(analysis.knowledge_base_id),
                article_count=analysis.article_count,
                status=analysis.status,
                created_at=analysis.created_at,
                completed_at=analysis.completed_at
            ))

        return SentimentAnalysisListResponse(
            code=200,
            message="获取成功",
            data=result,
            total=len(result)
        )

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"获取情感分析列表失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"获取情感分析列表失败: {str(e)}")


@app.delete(
    "/api/v1/sentiment-analysis/{analysis_id}",
    tags=["情感分析"]
)
async def delete_sentiment_analysis(
    analysis_id: int,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    删除情感分析记录

    删除指定的情感分析记录及其关联的图片文件。

    - **analysis_id**: 分析ID
    """
    try:
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 查询分析记录
        analysis = db.query(SentimentAnalysis).filter(
            SentimentAnalysis.analysis_id == analysis_id,
            SentimentAnalysis.user_id == user_id
        ).first()

        if not analysis:
            raise HTTPException(status_code=404, detail="分析记录不存在或无权访问")

        # 删除关联的图片文件
        static_dir = os.path.join(BASE_DIR, "static", "sentiment_analysis")

        for url in [analysis.sentiment_count_url, analysis.hot_topics_url,
                    analysis.hot_keywords_url, analysis.sentiment_trend_url]:
            if url:
                # 从URL中提取文件名
                filename = url.split("/")[-1]
                file_path = os.path.join(static_dir, filename)
                if os.path.exists(file_path):
                    try:
                        os.remove(file_path)
                        logger.info(f"已删除图片文件: {file_path}")
                    except Exception as e:
                        logger.warning(f"删除图片文件失败: {file_path}, 错误: {e}")

        # 删除数据库记录
        db.delete(analysis)
        db.commit()

        return {
            "code": 200,
            "message": "删除成功"
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"删除情感分析失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"删除情感分析失败: {str(e)}")


# ==================== 回归分析相关接口 ====================

@app.post(
    "/api/v1/regression-analysis",
    response_model=RegressionAnalysisResponse,
    tags=["回归分析"]
)
async def create_regression_analysis(
    request: RegressionAnalysisRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    创建回归分析

    对指定知识库进行回归分析，生成 ECharts 可视化数据（回归系数图、稳健性对比图等）。

    - **knowledge_base_id**: 知识库ID
    - **y_var**: 因变量
    - **x_vars**: 自变量列表
    - **algorithm**: 回归算法：auto/ols/logit/probit/poisson/nb
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 1. 创建任务和子任务记录
        import uuid
        from datetime import datetime
        from models.models import AnalysisTask, AnalysisSubtask

        task_id = str(uuid.uuid4())
        subtask_id = str(uuid.uuid4())

        # 创建主任务
        task = AnalysisTask(
            task_id=task_id,
            user_id=user_id,
            knowledge_base_id=request.knowledge_base_id,
            algorithms=json.dumps(["regression"]),
            algorithm_params=json.dumps({"y_var": request.y_var, "x_vars": request.x_vars, "algorithm": request.algorithm}),
            status="running",
            progress=0,
            current_step="开始回归分析",
            created_at=datetime.now(),
            started_at=datetime.now()
        )
        db.add(task)

        # 创建子任务
        subtask = AnalysisSubtask(
            subtask_id=subtask_id,
            task_id=task_id,
            algorithm="regression",
            status="running",
            progress=0,
            started_at=datetime.now()
        )
        db.add(subtask)
        db.commit()

        logger.info(f"开始回归分析: user_id={user_id}, knowledge_base_id={request.knowledge_base_id}, y_var={request.y_var}, x_vars={request.x_vars}, task_id={task_id}")

        # 2. 调用回归分析服务
        from services.regression_analysis_service import perform_regression_analysis

        analysis = await perform_regression_analysis(
            user_id=user_id,
            knowledge_base_id=request.knowledge_base_id,
            y_var=request.y_var,
            x_vars=request.x_vars,
            algorithm=request.algorithm,
            db=db
        )

        logger.info(f"回归分析完成: analysis_id={analysis.analysis_id}")

        # 更新子任务状态为完成
        subtask.status = "completed"
        subtask.progress = 100
        subtask.completed_at = datetime.now()
        subtask.result_id = analysis.analysis_id

        # 更新主任务状态
        task.status = "completed"
        task.progress = 50
        task.current_step = "回归分析完成，开始生成分析概览"
        db.commit()

        # 3. 解析 JSON 数据
        coefficient_chart_data = json.loads(analysis.coefficient_chart_data) if analysis.coefficient_chart_data else {}
        robustness_chart_data = json.loads(analysis.robustness_chart_data) if analysis.robustness_chart_data else {}
        marginal_chart_data = json.loads(analysis.marginal_chart_data) if analysis.marginal_chart_data else {}
        cooks_chart_data = json.loads(analysis.cooks_chart_data) if analysis.cooks_chart_data else {}
        residual_chart_data = json.loads(analysis.residual_chart_data) if analysis.residual_chart_data else {}
        interpretations = json.loads(analysis.interpretations) if analysis.interpretations else []
        x_vars = json.loads(analysis.x_vars) if analysis.x_vars else []

        # 4. 生成分析概览
        from services.single_analysis_overview_service import generate_single_analysis_overview

        analysis_data = {
            'analysis_id': analysis.analysis_id,
            'y_var': analysis.y_var,
            'x_vars': x_vars,
            'algorithm': analysis.algorithm,
            'model_type': analysis.model_type,
            'r2': analysis.r2,
            'n_obs': analysis.n_obs,
            'interpretations': interpretations,
            'coefficient_chart_data': coefficient_chart_data
        }

        overview_result = await generate_single_analysis_overview(
            knowledge_base_id=request.knowledge_base_id,
            user_id=user_id,
            algorithm="regression",
            analysis_data=analysis_data,
            db=db
        )

        # 更新任务状态为完全完成
        task.progress = 100
        task.current_step = "分析概览生成完成"
        task.completed_at = datetime.now()
        db.commit()

        logger.info(f"回归分析概览生成完成: task_id={task_id}")

        # 5. 构建响应数据
        overview_id = overview_result.get('overview_id') if overview_result.get('success') else None
        overview_content = overview_result.get('message', '')

        response_data = RegressionAnalysisData(
            analysis_id=analysis.analysis_id,
            knowledge_base_id=analysis.knowledge_base_id,
            y_var=analysis.y_var,
            x_vars=x_vars,
            algorithm=analysis.algorithm,
            model_type=analysis.model_type,
            r2=analysis.r2,
            n_obs=analysis.n_obs,
            coefficient_chart_data=coefficient_chart_data,
            robustness_chart_data=robustness_chart_data,
            marginal_chart_data=marginal_chart_data,
            cooks_chart_data=cooks_chart_data,
            residual_chart_data=residual_chart_data,
            interpretations=interpretations,
            status=analysis.status,
            created_at=analysis.created_at,
            completed_at=analysis.completed_at,
            task_id=task_id,
            analysis_result_preview_id=overview_id,
            overview_content=overview_content,
            overview=overview_content,
            key_findings=overview_result.get('key_findings', []),
            algorithm_insights=overview_result.get('algorithm_insights', []),
            academic_value=overview_result.get('academic_value', ''),
            summary=overview_result.get('summary', overview_content)
        )

        return RegressionAnalysisResponse(
            code=200,
            message="回归分析完成",
            data=response_data
        )

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"创建回归分析失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"创建回归分析失败: {str(e)}")


@app.get(
    "/api/v1/regression-analysis",
    response_model=RegressionAnalysisListResponse,
    tags=["回归分析"]
)
async def list_regression_analysis(
    knowledge_base_id: Optional[int] = None,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    获取回归分析列表

    获取用户的所有回归分析记录，可按知识库ID筛选。

    - **knowledge_base_id**: 可选，筛选指定知识库的分析记录
    """
    try:
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 构建查询
        query = db.query(RegressionAnalysis).filter(RegressionAnalysis.user_id == user_id)

        if knowledge_base_id:
            query = query.filter(RegressionAnalysis.knowledge_base_id == knowledge_base_id)

        # 按创建时间倒序排列
        analyses = query.order_by(RegressionAnalysis.created_at.desc()).all()

        # 获取知识库名称映射
        kb_ids = list(set([a.knowledge_base_id for a in analyses]))
        kbs = db.query(KnowledgeBase).filter(KnowledgeBase.knowledge_base_id.in_(kb_ids)).all()
        kb_name_map = {kb.knowledge_base_id: kb.name for kb in kbs}

        # 构造响应数据
        result = []
        for analysis in analyses:
            x_vars = json.loads(analysis.x_vars) if analysis.x_vars else []
            result.append(RegressionAnalysisListItem(
                analysis_id=analysis.analysis_id,
                knowledge_base_id=analysis.knowledge_base_id,
                knowledge_base_name=kb_name_map.get(analysis.knowledge_base_id),
                y_var=analysis.y_var,
                x_vars=x_vars,
                algorithm=analysis.algorithm,
                model_type=analysis.model_type,
                r2=analysis.r2,
                n_obs=analysis.n_obs,
                status=analysis.status,
                created_at=analysis.created_at,
                completed_at=analysis.completed_at
            ))

        return RegressionAnalysisListResponse(
            code=200,
            message="获取成功",
            data=result,
            total=len(result)
        )

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"获取回归分析列表失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"获取回归分析列表失败: {str(e)}")


@app.delete(
    "/api/v1/regression-analysis/{analysis_id}",
    tags=["回归分析"]
)
async def delete_regression_analysis(
    analysis_id: int,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    删除回归分析记录

    删除指定的回归分析记录。

    - **analysis_id**: 回归分析记录ID
    """
    try:
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 查找分析记录
        analysis = db.query(RegressionAnalysis).filter(
            RegressionAnalysis.analysis_id == analysis_id,
            RegressionAnalysis.user_id == user_id
        ).first()

        if not analysis:
            raise HTTPException(status_code=404, detail="回归分析记录不存在或无权访问")

        # 删除记录
        db.delete(analysis)
        db.commit()

        return {
            "code": 200,
            "message": "删除成功"
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"删除回归分析记录失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"删除回归分析记录失败: {str(e)}")


# ======================== 社会网络分析相关 ========================
from services.semantic_engine import SemanticNetworkEngine

@app.post("/api/network-analysis", response_model=NetworkAnalysisResponse, tags=["社会网络分析"])
async def analyze_network(
    knowledge_base_id: int = Query(..., description="知识库ID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    社会网络分析接口
    传入知识库ID，对知识库中的文章进行语义共现网络分析
    同时生成分析概览并创建任务记录
    """
    try:
        # 验证知识库权限
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == knowledge_base_id,
            KnowledgeBase.user_id == current_user.id
        ).first()
        if not kb:
            raise HTTPException(status_code=404, detail="知识库不存在或无权限访问")

        # 1. 创建任务和子任务记录
        import uuid
        from datetime import datetime
        from models.models import AnalysisTask, AnalysisSubtask

        task_id = str(uuid.uuid4())
        subtask_id = str(uuid.uuid4())
        kb_version = kb.version

        # 创建主任务
        task = AnalysisTask(
            task_id=task_id,
            user_id=current_user.id,
            knowledge_base_id=knowledge_base_id,
            algorithms=json.dumps(["network"]),
            algorithm_params=json.dumps({}),
            kb_version=kb_version,
            status="running",
            progress=0,
            current_step="开始社会网络分析",
            created_at=datetime.now(),
            started_at=datetime.now()
        )
        db.add(task)

        # 创建子任务
        subtask = AnalysisSubtask(
            subtask_id=subtask_id,
            task_id=task_id,
            algorithm="network",
            status="running",
            progress=0,
            started_at=datetime.now()
        )
        db.add(subtask)
        db.commit()

        logger.info(f"开始社会网络分析: user_id={current_user.id}, knowledge_base_id={knowledge_base_id}, task_id={task_id}")

        # 从数据库获取知识库中的所有文章
        articles = db.query(KnowledgeItemModel).filter(
            KnowledgeItemModel.knowledge_base_id == knowledge_base_id
        ).all()

        if not articles:
            # 更新任务状态为失败
            task.status = "failed"
            task.current_step = "未找到文章"
            task.completed_at = datetime.now()
            subtask.status = "failed"
            subtask.completed_at = datetime.now()
            db.commit()

            return NetworkAnalysisResponse(
                status="empty",
                message="未找到文章",
                task_id=task_id
            )

        # 大文章数量时随机采样，优化性能（网络分析O(n²)复杂度，>500篇会非常慢）
        MAX_ARTICLES_FOR_NETWORK = 500
        original_count = len(articles)
        if original_count > MAX_ARTICLES_FOR_NETWORK:
            import random
            random.seed(42)  # 固定种子保证可复现
            sampled_articles = random.sample(articles, MAX_ARTICLES_FOR_NETWORK)
            logger.info(f"文章数量{original_count}篇过多，已随机采样{MAX_ARTICLES_FOR_NETWORK}篇进行网络分析")
            articles = sampled_articles

        # 转换为引擎所需格式
        article_list = []
        article_ids = []
        for article in articles:
            article_list.append({
                "id": str(article.item_id),
                "title": article.title,
                "content": article.clean_content or article.content
            })
            article_ids.append(article.item_id)

        # 初始化语义网络引擎
        semantic_engine = SemanticNetworkEngine(articles=article_list)

        # 提取关键词
        keywords = semantic_engine.extract_keywords()
        if not keywords:
            # 更新任务状态为失败
            task.status = "failed"
            task.current_step = "无法提取关键词"
            task.completed_at = datetime.now()
            subtask.status = "failed"
            subtask.completed_at = datetime.now()
            db.commit()

            return NetworkAnalysisResponse(
                status="empty",
                message="无法提取关键词",
                task_id=task_id
            )

        # 构建网络
        semantic_engine.build_network()

        # 计算指标
        semantic_engine.calculate_metrics()

        # 生成完整的网络数据（包含meta、categories等所有字段）
        payload = semantic_engine.build_graph_payload(mode="balanced", use_core_graph=True)

        if not payload:
            # 更新任务状态为失败
            task.status = "failed"
            task.current_step = "网络数据生成失败"
            task.completed_at = datetime.now()
            subtask.status = "failed"
            subtask.completed_at = datetime.now()
            db.commit()

            return NetworkAnalysisResponse(
                status="empty",
                message="网络数据生成失败",
                task_id=task_id
            )

        # 保存分析结果到数据库
        analysis_id = None
        try:
            with engine.connect() as conn:
                sql = text("""
                    INSERT INTO network_analysis (knowledge_base_id, user_id, kb_version, task_name, detected_domain, nodes, links, categories, summary, created_at)
                    VALUES (:kb_id, :user_id, :kb_version, :task_name, :detected_domain, :nodes, :links, :categories, :summary, NOW())
                """)
                result = conn.execute(sql, {
                    "kb_id": knowledge_base_id,
                    "user_id": current_user.id,
                    "kb_version": kb_version,
                    "task_name": "社会网络分析",
                    "detected_domain": payload.get("detected_domain", "unknown"),
                    "nodes": json.dumps(payload.get("nodes", [])),
                    "links": json.dumps(payload.get("links", [])),
                    "categories": json.dumps(payload.get("categories", [])),
                    "summary": json.dumps(payload.get("summary", {}))
                })
                conn.commit()

                # 获取插入的ID
                result_sql = text("SELECT LAST_INSERT_ID()")
                result_id = conn.execute(result_sql).fetchone()
                analysis_id = result_id[0] if result_id else None

                logger.info(f"社会网络分析结果已保存到数据库: analysis_id={analysis_id}")
        except Exception as save_error:
            logger.error(f"保存分析结果失败: {save_error}")

        # 更新子任务状态为完成
        subtask.status = "completed"
        subtask.progress = 100
        subtask.completed_at = datetime.now()
        subtask.result_id = analysis_id

        # 更新主任务状态
        task.status = "completed"
        task.progress = 50
        task.current_step = "社会网络分析完成，开始生成分析概览"
        db.commit()

        # 2. 生成分析概览
        from services.single_analysis_overview_service import generate_single_analysis_overview

        analysis_data = {
            'analysis_id': analysis_id,
            'task_name': '社会网络分析',
            'detected_domain': payload.get('detected_domain', 'unknown'),
            'nodes': payload.get('nodes', []),
            'links': payload.get('links', []),
            'categories': payload.get('categories', []),
            'summary': payload.get('summary', {})
        }

        overview_result = await generate_single_analysis_overview(
            knowledge_base_id=knowledge_base_id,
            user_id=current_user.id,
            algorithm="network",
            analysis_data=analysis_data,
            db=db
        )

        # 更新任务状态为完全完成
        task.progress = 100
        task.current_step = "分析概览生成完成"
        task.completed_at = datetime.now()
        db.commit()

        logger.info(f"社会网络分析概览生成完成: task_id={task_id}")

        # 3. 构建响应数据
        overview_id = overview_result.get('overview_id') if overview_result.get('success') else None
        overview_content = overview_result.get('message', '')

        # 采样提示信息
        sampling_msg = ""
        if original_count > MAX_ARTICLES_FOR_NETWORK:
            sampling_msg = f"（注：知识库共{original_count}篇文章，已随机采样{len(articles)}篇进行分析以保证性能）"

        return NetworkAnalysisResponse(
            status="success",
            analysis_id=analysis_id,
            data=payload,
            article_ids=article_ids,
            task_id=task_id,
            analysis_result_preview_id=str(overview_id) if overview_id else None,
            overview_content=overview_content,
            overview=overview_content,
            key_findings=overview_result.get('key_findings', []),
            algorithm_insights=overview_result.get('algorithm_insights', []),
            academic_value=overview_result.get('academic_value', ''),
            summary=overview_result.get('summary', overview_content) + sampling_msg
        )

    except Exception as e:
        logger.error(f"社会网络分析失败: {e}")
        return NetworkAnalysisResponse(
            status="error",
            message=str(e)
        )


@app.post("/api/articles/batch", response_model=ArticlesBatchResponse, tags=["社会网络分析"])
async def get_articles_batch(
    request: BatchIds,
    db: Session = Depends(get_db)
):
    """
    批量获取文章信息
    """
    try:
        articles = db.query(KnowledgeItemModel).filter(
            KnowledgeItemModel.item_id.in_(request.ids)
        ).all()

        article_list = []
        for article in articles:
            article_list.append(ArticleInfo(
                article_id=article.item_id,
                title=article.title
            ))

        return ArticlesBatchResponse(
            status="success",
            articles=article_list
        )

    except Exception as e:
        logger.error(f"批量获取文章失败: {e}")
        return ArticlesBatchResponse(
            status="error",
            articles=[]
        )


@app.get("/api/articles/{article_id}", response_model=ArticleDetailResponse, tags=["社会网络分析"])
async def get_article_detail(
    article_id: int,
    db: Session = Depends(get_db)
):
    """
    获取文章详情
    """
    try:
        article = db.query(KnowledgeItemModel).filter(
            KnowledgeItemModel.item_id == article_id
        ).first()

        if not article:
            raise HTTPException(status_code=404, detail="文章不存在")

        return ArticleDetailResponse(
            id=article.item_id,
            content=article.clean_content or article.content
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取文章详情失败: {e}")
        raise HTTPException(status_code=500, detail="获取文章详情失败")


@app.get("/api/network/latest", tags=["社会网络分析"])
async def get_latest_network_analysis(
    kb_id: int = Query(..., description="知识库ID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取最新的社会网络分析结果
    """
    try:
        # 验证知识库权限
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == kb_id,
            KnowledgeBase.user_id == current_user.id
        ).first()
        if not kb:
            raise HTTPException(status_code=404, detail="知识库不存在或无权限访问")
        
        # 查询最新分析结果
        from sqlalchemy import text
        with engine.connect() as conn:
            sql = text("""
                SELECT id, task_name, nodes, links, categories, summary, detected_domain 
                FROM network_analysis 
                WHERE user_id = :user_id AND knowledge_base_id = :kb_id 
                ORDER BY created_at DESC 
                LIMIT 1
            """)
            result = conn.execute(sql, {"user_id": current_user.id, "kb_id": kb_id}).fetchone()
        
        if not result:
            return {"status": "empty", "message": "暂无历史分析记录"}
        
        # 构建响应
        payload = {
            "title": result.task_name or "历史分析结果",
            "nodes": json.loads(result.nodes),
            "links": json.loads(result.links),
            "categories": json.loads(result.categories),
            "summary": json.loads(result.summary) if result.summary else {},
            "detected_domain": result.detected_domain or "unknown"
        }
        
        return {
            "status": "success",
            "analysis_id": result.id,
            "data": payload
        }
        
    except Exception as e:
        logger.error(f"获取网络分析结果失败: {e}")
        raise HTTPException(status_code=500, detail=f"读取失败: {str(e)}")


# ==================== 分析结果概览相关接口 ====================

@app.get(
    "/api/analysis-overview/list",
    tags=["分析结果概览"],
    response_model=AnalysisOverviewListResponse,
    dependencies=[Depends(security)]
)
async def list_analysis_overview_api(
    knowledge_base_id: Optional[int] = None,
    analysis_result_preview_id: Optional[str] = None,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    获取分析概览列表

    获取用户的分析概览记录，可按知识库ID或分析结果预览ID筛选。

    - **knowledge_base_id**: 可选，筛选指定知识库的分析概览
    - **analysis_result_preview_id**: 可选，筛选指定分析结果预览ID的分析概览
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 构建查询
        query = db.query(AnalysisOverview).filter(AnalysisOverview.user_id == user_id)

        if knowledge_base_id:
            query = query.filter(AnalysisOverview.knowledge_base_id == knowledge_base_id)

        if analysis_result_preview_id:
            query = query.filter(AnalysisOverview.analysis_result_preview_id == analysis_result_preview_id)

        # 按创建时间倒序排列
        analyses = query.order_by(AnalysisOverview.analysis_date.desc()).all()

        # 转换为响应格式
        analysis_list = []
        for analysis in analyses:
            analysis_data = {
                "id": analysis.id,
                "user_id": analysis.user_id,
                "knowledge_base_id": analysis.knowledge_base_id,
                "analysis_result_preview_id": analysis.analysis_result_preview_id,
                "overview_content": analysis.overview_content,
                "overview": analysis.overview,
                "key_findings": analysis.key_findings,
                "algorithm_insights": analysis.algorithm_insights,
                "academic_value": analysis.academic_value,
                "summary": analysis.summary,
                "title": analysis.title,
                "analysis_date": analysis.analysis_date,
                "algorithms": analysis.algorithms
            }
            analysis_list.append(analysis_data)

        return AnalysisOverviewListResponse(
            code=200,
            message="获取分析概览列表成功",
            data=analysis_list
        )

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"获取分析概览列表失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"获取分析概览列表失败: {str(e)}")


@app.post(
    "/api/analysis-overview/save",
    tags=["分析结果概览"],
    response_model=SaveAnalysisOverviewResponse,
    dependencies=[Depends(security)]
)
async def save_analysis_overview_api(
    request: SaveAnalysisOverviewRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    保存分析概览标题
    
    保存或更新分析概览的标题。如果未提供标题，则自动生成默认标题（未命名1、未命名2等）。
    
    - **id**: 分析概览ID
    - **title**: 概览标题（可选，不提供则自动生成）
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))
        
        # 查询分析概览
        analysis = db.query(AnalysisOverview).filter(
            AnalysisOverview.id == request.id,
            AnalysisOverview.user_id == user_id
        ).first()
        
        if not analysis:
            raise HTTPException(status_code=404, detail="分析概览不存在")
        
        # 处理标题
        if request.title is not None and request.title.strip():
            # 用户提供了标题
            analysis.title = request.title.strip()
        else:
            # 未提供标题，自动生成默认标题
            # 查询该用户所有未命名的分析概览（标题为空或以"未命名"开头）
            unnamed_overviews = db.query(AnalysisOverview).filter(
                AnalysisOverview.user_id == user_id,
                (AnalysisOverview.title.is_(None) | (AnalysisOverview.title == "") | 
                 AnalysisOverview.title.like("未命名%"))
            ).order_by(AnalysisOverview.id.asc()).all()
            
            # 计算新的编号
            if unnamed_overviews:
                # 找到最大的编号
                max_num = 0
                for overview in unnamed_overviews:
                    if overview.title and overview.title.startswith("未命名"):
                        try:
                            num = int(overview.title.replace("未命名", ""))
                            max_num = max(max_num, num)
                        except:
                            pass
                new_num = max_num + 1
            else:
                new_num = 1
            
            analysis.title = f"未命名{new_num}"
        
        # 保存到数据库
        db.commit()
        db.refresh(analysis)
        
        return SaveAnalysisOverviewResponse(
            code=200,
            message="保存成功",
            data={
                "id": analysis.id,
                "title": analysis.title
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"保存分析概览失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"保存分析概览失败: {str(e)}")


@app.post(
    "/api/analysis-overview/generate",
    tags=["分析结果概览"],
    response_model=AnalysisOverviewResponse,
    dependencies=[Depends(security)]
)
async def generate_analysis_overview_api(
    request: AnalysisOverviewRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    生成分析结果概览

    对指定知识库进行综合分析，根据选择的算法（kmeans、dbscan、sentiment）
    生成完整的分析结果概览，包括可视化图表分析和LLM生成的分析文本。

    - **knowledge_base_id**: 知识库ID
    - **algorithms**: 选择的算法列表，支持kmeans、dbscan、sentiment
    - **algorithm_params**: 算法参数，包括k_value、eps、min_samples等
    - **llm_api_key**: LLM API Key（可选）
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 验证知识库是否存在且属于用户
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == request.knowledge_base_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not kb:
            raise HTTPException(status_code=404, detail="知识库不存在或无权限访问")

        # 验证算法参数
        valid_algorithms = ['kmeans', 'dbscan', 'sentiment', 'regression']
        for algo in request.algorithms:
            if algo not in valid_algorithms:
                raise HTTPException(status_code=400, detail=f"无效的算法: {algo}")

        # 验证kmeans和dbscan不能同时选择
        if 'kmeans' in request.algorithms and 'dbscan' in request.algorithms:
            raise HTTPException(status_code=400, detail="kmeans和dbscan算法不能同时选择，请选择其一")

        # 导入分析结果概览服务
        from services.analysis_overview_service import generate_analysis_overview

        # 生成分析结果概览
        result = await generate_analysis_overview(
            knowledge_base_id=request.knowledge_base_id,
            algorithms=request.algorithms,
            algorithm_params=request.algorithm_params,
            db=db,
            user_id=user_id,
            llm_api_key=request.llm_api_key
        )

        if result.get("success"):
            return AnalysisOverviewResponse(
                code=200,
                message="分析结果概览生成成功",
                data=result.get("data")
            )
        else:
            return AnalysisOverviewResponse(
                code=400,
                message=result.get("error", "生成失败"),
                data=None
            )

    except HTTPException:
        raise
    except Exception as e:
            import traceback
            logger.error(f"生成分析结果概览失败: {e}")
            logger.error(f"错误堆栈: {traceback.format_exc()}")
            raise HTTPException(status_code=500, detail=f"生成分析结果概览失败: {str(e)}")


@app.post(
    "/api/analysis-overview/generate-by-task",
    tags=["分析结果概览"],
    response_model=AnalysisOverviewResponse,
    dependencies=[Depends(security)]
)
async def generate_analysis_overview_by_task_api(
    request: AnalysisOverviewByTaskRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    根据任务ID生成分析结果概览

    基于综合分析任务的结果，生成分析概览。返回的数据包含每个算法的完整JSON数据，包括图表数据。

    - **task_id**: 综合分析任务ID
    - **llm_api_key**: LLM API Key（可选）
    
    返回数据结构：
    {
        "task_id": "任务ID",
        "knowledge_base_id": "知识库ID",
        "algorithms": ["kmeans", "sentiment"],
        "algorithm_results": {
            "kmeans": {
                "analysis_id": 1,
                "algorithm": "kmeans",
                "k_value": 3,
                "article_count": 20,
                "clusters_data": [...],  // 聚类数据
                "scatter_plot_data": {...},  // 散点图数据
                "wordcloud_data": [...],  // 词云数据
                "status": "completed"
            },
            "sentiment": {
                "analysis_id": 2,
                "article_count": 20,
                "sentiment_trend_data": {...},  // 情感趋势图数据
                "wordcloud_data": [...],  // 词云数据
                "articles_sentiment_data": [...],  // 每篇文章的情感数据
                "status": "completed"
            }
        },
        "llm_analysis": {
            "overview": "概览文本",
            "key_findings": "核心发现",
            "algorithm_insights": "算法洞察",
            "academic_value": "学术价值",
            "summary": "总结"
        }
    }
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 验证任务是否存在且属于用户
        from models.models import AnalysisTask
        task = db.query(AnalysisTask).filter(
            AnalysisTask.task_id == request.task_id
        ).first()
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")

        # 验证任务状态是否为已完成
        if task.status != "completed":
            raise HTTPException(status_code=400, detail="任务尚未完成，无法生成分析概览")

        # 解析任务数据
        algorithms = json.loads(task.algorithms) if task.algorithms else []
        algorithm_params = json.loads(task.algorithm_params) if task.algorithm_params else {}

        # 导入分析结果概览服务
        from services.analysis_overview_service import generate_analysis_overview

        # 生成分析结果概览
        result = await generate_analysis_overview(
            knowledge_base_id=task.knowledge_base_id,
            algorithms=algorithms,
            algorithm_params=algorithm_params,
            db=db,
            user_id=user_id,
            llm_api_key=request.llm_api_key
        )

        if result.get("success"):
            analysis_data = result.get("data", {})
            
            # 构建响应数据，包含每个算法的完整JSON数据
            response_data = {
                "task_id": request.task_id,
                "knowledge_base_id": task.knowledge_base_id,
                "algorithms": algorithms,
                "algorithm_results": {},
                "llm_analysis": analysis_data.get("llm_analysis", {}),
                "overview_content": analysis_data.get("overview_content", ""),
                "analysis_result_preview_id": analysis_data.get("analysis_result_preview_id"),
                "user_id": analysis_data.get("user_id")
            }
            
            # 添加各算法的完整数据
            if "kmeans_analysis" in analysis_data:
                response_data["algorithm_results"]["kmeans"] = analysis_data["kmeans_analysis"]
            if "dbscan_analysis" in analysis_data:
                response_data["algorithm_results"]["dbscan"] = analysis_data["dbscan_analysis"]
            if "sentiment_analysis" in analysis_data:
                response_data["algorithm_results"]["sentiment"] = analysis_data["sentiment_analysis"]
            if "regression_analysis" in analysis_data:
                response_data["algorithm_results"]["regression"] = analysis_data["regression_analysis"]
            if "network_analysis" in analysis_data:
                response_data["algorithm_results"]["network"] = analysis_data["network_analysis"]
            
            return AnalysisOverviewResponse(
                code=200,
                message="分析结果概览生成成功",
                data=response_data
            )
        else:
            return AnalysisOverviewResponse(
                code=400,
                message=result.get("error", "生成失败"),
                data=None
            )

    except HTTPException:
        raise
    except Exception as e:
            import traceback
            logger.error(f"生成分析结果概览失败: {e}")
            logger.error(f"错误堆栈: {traceback.format_exc()}")
            raise HTTPException(status_code=500, detail=f"生成分析结果概览失败: {str(e)}")


@app.get(
    "/api/analysis-task/results/{task_id}",
    tags=["综合分析任务"],
    response_model=AnalysisOverviewResponse,
    dependencies=[Depends(security)]
)
async def get_analysis_task_results_api(
    task_id: str,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    获取分析任务的所有算法结果

    返回指定任务ID的所有算法分析结果，与数据库中保存的结果一致。

    - **task_id**: 综合分析任务ID
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 验证任务是否存在
        from models.models import AnalysisTask, AnalysisSubtask, NetworkAnalysis
        task = db.query(AnalysisTask).filter(
            AnalysisTask.task_id == task_id
        ).first()
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")

        # 验证任务状态是否为已完成
        if task.status != "completed":
            raise HTTPException(status_code=400, detail="任务尚未完成，无法获取结果")

        # 解析任务结果
        results = json.loads(task.result) if task.result else {}

        # 获取子任务详情
        subtasks = db.query(AnalysisSubtask).filter(
            AnalysisSubtask.task_id == task_id
        ).all()

        subtask_details = []
        for subtask in subtasks:
            from services.analysis_task_manager import task_manager
            subtask_details.append({
                "subtask_id": subtask.subtask_id,
                "algorithm": subtask.algorithm,
                "name": task_manager._get_algo_name(subtask.algorithm),
                "status": subtask.status,
                "progress": subtask.progress,
                "result_id": subtask.result_id,
                "error_message": subtask.error_message,
                "started_at": subtask.started_at.isoformat() if subtask.started_at else None,
                "completed_at": subtask.completed_at.isoformat() if subtask.completed_at else None
            })

        # 构建响应数据，包含每个算法的完整JSON数据
        response_data = {
            "task_id": task.task_id,
            "status": task.status,
            "progress": task.progress,
            "current_step": task.current_step,
            "created_at": task.created_at.isoformat() if task.created_at else None,
            "started_at": task.started_at.isoformat() if task.started_at else None,
            "completed_at": task.completed_at.isoformat() if task.completed_at else None,
            "error_message": task.error_message,
            "algorithms": json.loads(task.algorithms) if task.algorithms else [],
            "subtasks": subtask_details,
            "algorithm_results": {}
        }
        
        # 从子任务中获取每个算法的完整数据
        for subtask in subtasks:
            if subtask.status == "completed" and subtask.result_id:
                try:
                    if subtask.algorithm == "kmeans":
                        from models.models import ClusterAnalysis
                        cluster = db.query(ClusterAnalysis).filter(
                            ClusterAnalysis.analysis_id == subtask.result_id
                        ).first()
                        if cluster:
                            response_data["algorithm_results"]["kmeans"] = {
                                "analysis_id": cluster.analysis_id,
                                "algorithm": cluster.algorithm,
                                "k_value": cluster.k_value,
                                "article_count": cluster.article_count,
                                "clusters_data": json.loads(cluster.clusters_data) if cluster.clusters_data else [],
                                "scatter_plot_data": json.loads(cluster.scatter_plot_data) if cluster.scatter_plot_data else {},
                                "wordcloud_data": json.loads(cluster.wordcloud_data) if cluster.wordcloud_data else [],
                                "status": cluster.status,
                                "created_at": cluster.created_at.isoformat() if cluster.created_at else None,
                                "completed_at": cluster.completed_at.isoformat() if cluster.completed_at else None
                            }
                    
                    elif subtask.algorithm == "dbscan":
                        from models.models import ClusterAnalysis
                        cluster = db.query(ClusterAnalysis).filter(
                            ClusterAnalysis.analysis_id == subtask.result_id
                        ).first()
                        if cluster:
                            response_data["algorithm_results"]["dbscan"] = {
                                "analysis_id": cluster.analysis_id,
                                "algorithm": cluster.algorithm,
                                "eps": cluster.eps,
                                "min_samples": cluster.min_samples,
                                "total_clusters": cluster.total_clusters,
                                "noise_count": cluster.noise_count,
                                "article_count": cluster.article_count,
                                "clusters_data": json.loads(cluster.clusters_data) if cluster.clusters_data else [],
                                "macro_view_data": json.loads(cluster.macro_view_data) if cluster.macro_view_data else {},
                                "wordcloud_data": json.loads(cluster.wordcloud_data) if cluster.wordcloud_data else [],
                                "status": cluster.status,
                                "created_at": cluster.created_at.isoformat() if cluster.created_at else None,
                                "completed_at": cluster.completed_at.isoformat() if cluster.completed_at else None
                            }
                    
                    elif subtask.algorithm == "sentiment":
                        from models.models import SentimentAnalysis
                        sentiment = db.query(SentimentAnalysis).filter(
                            SentimentAnalysis.analysis_id == subtask.result_id
                        ).first()
                        if sentiment:
                            response_data["algorithm_results"]["sentiment"] = {
                                "analysis_id": sentiment.analysis_id,
                                "article_count": sentiment.article_count,
                                "sentiment_trend_data": json.loads(sentiment.sentiment_trend_data) if sentiment.sentiment_trend_data else {},
                                "wordcloud_data": json.loads(sentiment.wordcloud_data) if sentiment.wordcloud_data else [],
                                "articles_sentiment_data": json.loads(sentiment.articles_sentiment_data) if sentiment.articles_sentiment_data else [],
                                "status": sentiment.status,
                                "created_at": sentiment.created_at.isoformat() if sentiment.created_at else None,
                                "completed_at": sentiment.completed_at.isoformat() if sentiment.completed_at else None
                            }
                    
                    elif subtask.algorithm == "regression":
                        from models.models import RegressionAnalysis
                        regression = db.query(RegressionAnalysis).filter(
                            RegressionAnalysis.analysis_id == subtask.result_id
                        ).first()
                        if regression:
                            response_data["algorithm_results"]["regression"] = {
                                "analysis_id": regression.analysis_id,
                                "article_count": regression.article_count,
                                "regression_data": json.loads(regression.regression_data) if regression.regression_data else {},
                                "status": regression.status,
                                "created_at": regression.created_at.isoformat() if regression.created_at else None,
                                "completed_at": regression.completed_at.isoformat() if regression.completed_at else None
                            }
                    
                    elif subtask.algorithm == "network":
                        # 社会网络分析
                        network = db.query(NetworkAnalysis).filter(
                            NetworkAnalysis.id == int(subtask.result_id)
                        ).first()
                        if network:
                            response_data["algorithm_results"]["network"] = {
                                "analysis_id": network.id,
                                "knowledge_base_id": network.knowledge_base_id,
                                "user_id": network.user_id,
                                "task_name": network.task_name,
                                "detected_domain": network.detected_domain,
                                "nodes": json.loads(network.nodes) if network.nodes else [],
                                "links": json.loads(network.links) if network.links else [],
                                "categories": json.loads(network.categories) if network.categories else [],
                                "summary": json.loads(network.summary) if network.summary else {},
                                "status": "completed",
                                "created_at": network.created_at.isoformat() if network.created_at else None
                            }
                except Exception as e:
                    logger.error(f"获取算法数据失败: {subtask.algorithm}, error={e}")
                    response_data["algorithm_results"][subtask.algorithm] = {"error": str(e)}

        return AnalysisOverviewResponse(
            code=200,
            message="获取任务结果成功",
            data=response_data
        )

    except HTTPException:
        raise
    except Exception as e:
            import traceback
            logger.error(f"获取任务结果失败: {e}")
            logger.error(f"错误堆栈: {traceback.format_exc()}")
            raise HTTPException(status_code=500, detail=f"获取任务结果失败: {str(e)}")


# ==================== 报告生成相关接口 ====================
@app.post(
    "/api/report/generate",
    tags=["报告生成"],
    response_model=ReportGenerateResponse,
    dependencies=[Depends(security)]
)
async def generate_report_api(
    request: ReportGenerateRequestWithModel,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    生成分析报告

    根据用户选择的知识库、分析目标和分析概览，生成一篇完整的分析报告。

    - **knowledge_base_id**: 知识库ID
    - **analysis_goal**: 分析目标文本
    - **analysis_result_preview_ids**: 分析结果预览ID列表（可选）
    - **model_config_id**: 模型配置ID（可选，不提供则使用默认模型）
    - **stream**: 是否使用流式输出（可选，默认false）
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 验证知识库是否存在且属于用户
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == request.knowledge_base_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not kb:
            raise HTTPException(status_code=404, detail="知识库不存在或无权限访问")

        # 导入RAG服务和报告生成服务
        from services.rag_service import retrieve_documents
        from services.report_service import generate_report

        # 1. 进行知识检索
        retrieved_documents = await retrieve_documents(
            knowledge_base_id=request.knowledge_base_id,
            query=request.analysis_goal,
            db=db,
            user_id=user_id,
            top_k=10
        )

        # 2. 处理模型配置
        llm_api_key = None
        llm_model = "qwen3-max"
        llm_base_url = None
        
        if request.model_config_id:
            # 获取用户选择的模型配置
            model_config = db.query(UserModelConfig).filter(
                UserModelConfig.id == request.model_config_id,
                UserModelConfig.user_id == user_id
            ).first()
            
            if model_config:
                # 解密API Key
                llm_api_key = decrypt_api_key(model_config.api_key)
                # 对于兼容 OpenAI 格式的 API，使用 openai/ 前缀
                if model_config.provider.lower() in ['minimax', 'deepseek', 'openai', 'dashscope']:
                    llm_model = f"openai/{model_config.model_name}"
                else:
                    llm_model = f"{model_config.provider}/{model_config.model_name}"
                llm_base_url = model_config.base_url
        
        # 3. 生成分析报告
        report_result = await generate_report(
            user_id=user_id,
            knowledge_base_id=request.knowledge_base_id,
            analysis_goal=request.analysis_goal,
            retrieved_documents=retrieved_documents,
            analysis_result_preview_ids=request.analysis_result_preview_ids,
            db=db,
            llm_api_key=llm_api_key,
            llm_model=llm_model,
            llm_base_url=llm_base_url,
            stream=request.stream if hasattr(request, 'stream') else False
        )

        # 检查是否为流式输出
        if report_result.get("success") and report_result.get("stream"):
            # 流式输出 - 使用SSE格式，并收集完整内容保存到数据库
            report_metadata = report_result.get("data", {})
            
            async def stream_generator():
                full_content = ""
                report_id = None
                try:
                    # 先创建空报告记录获取 report_id
                    insert_data = {
                        "user_id": user_id,
                        "knowledge_base_id": request.knowledge_base_id,
                        "analysis_goal": request.analysis_goal,
                        "analysis_result_preview_ids": json.dumps(request.analysis_result_preview_ids),
                        "report_content": "",  # 空内容，后续更新
                        "document_count": report_metadata.get("document_count", 0),
                        "overview_count": report_metadata.get("overview_count", 0),
                        "generated_at": datetime.now()
                    }
                    
                    with engine.connect() as conn:
                        result = conn.execute(text("""
                            INSERT INTO reports (user_id, knowledge_base_id, analysis_goal, 
                                                analysis_result_preview_ids, report_content, 
                                                document_count, overview_count, generated_at)
                            VALUES (:user_id, :knowledge_base_id, :analysis_goal, 
                                    :analysis_result_preview_ids, :report_content, 
                                    :document_count, :overview_count, :generated_at)
                        """), insert_data)
                        conn.commit()
                        report_id = result.lastrowid
                        logger.info(f"流式报告开始生成，报告ID: {report_id}, 用户ID: {user_id}, 知识库ID: {request.knowledge_base_id}")
                    
                    # 发送初始元数据（包含 report_id）
                    metadata_with_id = {
                        **report_metadata,
                        "report_id": report_id,
                        "user_id": user_id,
                        "knowledge_base_id": request.knowledge_base_id
                    }
                    yield f"data: {json.dumps({'type': 'metadata', 'data': metadata_with_id}, ensure_ascii=False)}\n\n"
                    
                    # 发送内容块
                    async for chunk in report_result["stream"]:
                        full_content += chunk
                        yield f"data: {json.dumps({'type': 'content', 'content': chunk}, ensure_ascii=False)}\n\n"
                    
                    # 发送完成标记
                    yield f"data: {json.dumps({'type': 'done'}, ensure_ascii=False)}\n\n"
                    
                    # 流式输出完成后，更新报告内容到数据库
                    if full_content and report_id:
                        try:
                            update_data = {
                                "report_id": report_id,
                                "report_content": full_content
                            }
                            
                            with engine.connect() as conn:
                                conn.execute(text("""
                                    UPDATE reports 
                                    SET report_content = :report_content, updated_at = NOW()
                                    WHERE report_id = :report_id AND user_id = :user_id
                                """), {**update_data, "user_id": user_id})
                                conn.commit()
                                logger.info(f"流式报告已更新到数据库，报告ID: {report_id}")
                        except Exception as e:
                            logger.error(f"更新流式报告失败: {e}")
                    
                except Exception as e:
                    logger.error(f"流式输出失败: {e}")
                    yield f"data: {json.dumps({'type': 'error', 'error': str(e)}, ensure_ascii=False)}\n\n"
            
            return StreamingResponse(
                stream_generator(),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "X-Accel-Buffering": "no",
                    "Content-Type": "text/event-stream"
                }
            )

        if report_result.get("success"):
            # 保存报告数据到数据库
            report_data = report_result.get("data")
            if report_data:
                try:
                    # 准备插入数据
                    insert_data = {
                        "user_id": user_id,
                        "knowledge_base_id": request.knowledge_base_id,
                        "analysis_goal": request.analysis_goal,
                        "analysis_result_preview_ids": json.dumps(request.analysis_result_preview_ids),
                        "report_content": report_data.get("report_content"),
                        "document_count": report_data.get("document_count", 0),
                        "overview_count": report_data.get("overview_count", 0),
                        "generated_at": datetime.fromisoformat(report_data.get("generated_at"))
                    }
                    
                    # 执行插入操作
                    result = db.execute(text("""
                        INSERT INTO reports (user_id, knowledge_base_id, analysis_goal, 
                                            analysis_result_preview_ids, report_content, 
                                            document_count, overview_count, generated_at)
                        VALUES (:user_id, :knowledge_base_id, :analysis_goal, 
                                :analysis_result_preview_ids, :report_content, 
                                :document_count, :overview_count, :generated_at)
                    """) , insert_data)
                    db.commit()
                    
                    # 获取生成的report_id
                    report_id = result.lastrowid
                    logger.info(f"报告数据已保存到数据库，报告ID: {report_id}, 用户ID: {user_id}, 知识库ID: {request.knowledge_base_id}")
                    
                    # 更新返回数据，添加report_id、user_id和knowledge_base_id
                    report_data["report_id"] = report_id
                    report_data["user_id"] = user_id
                    report_data["knowledge_base_id"] = request.knowledge_base_id
                except Exception as e:
                    logger.error(f"保存报告数据失败: {e}")
                    # 即使保存失败，也继续返回报告结果

            return ReportGenerateResponse(
                code=200,
                message="分析报告生成成功",
                data=report_data
            )
        else:
            return ReportGenerateResponse(
                code=400,
                message=report_result.get("error", "生成失败"),
                data=None
            )

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"生成分析报告失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"生成分析报告失败: {str(e)}")


@app.post(
    "/api/report/save",
    response_model=ReportSaveResponse,
    tags=["报告生成"],
    dependencies=[Depends(security)]
)
async def save_report_title(
    report_id: int = Query(..., description="报告ID"),
    title: str = Query(..., description="报告标题"),
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    保存报告标题

    为已生成的报告保存标题，用于报告历史记录页面展示。

    - **report_id**: 报告ID
    - **title**: 报告标题
    """
    try:
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        report = db.execute(text("""
            SELECT report_id, user_id, knowledge_base_id 
            FROM reports 
            WHERE report_id = :report_id AND user_id = :user_id
        """), {"report_id": report_id, "user_id": user_id}).fetchone()

        if not report:
            raise HTTPException(status_code=404, detail="报告记录不存在或无权访问")

        db.execute(text("""
            UPDATE reports 
            SET title = :title, updated_at = NOW()
            WHERE report_id = :report_id AND user_id = :user_id
        """), {"report_id": report_id, "user_id": user_id, "title": title})
        db.commit()

        logger.info(f"用户 {user_id} 保存了报告标题: report_id={report_id}, title={title}")

        return {
            "code": 200,
            "message": "保存成功",
            "data": {
                "report_id": report_id,
                "title": title,
                "knowledge_base_id": report[2]
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"保存报告标题失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"保存报告标题失败: {str(e)}")


@app.delete(
    "/api/report/{report_id}",
    tags=["报告生成"]
)
async def delete_report(
    report_id: int,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    删除分析报告

    删除指定的分析报告记录。只有报告的所有者才能删除。

    - **report_id**: 报告ID
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 查询报告记录
        report = db.execute(text("""
            SELECT report_id, user_id, knowledge_base_id 
            FROM reports 
            WHERE report_id = :report_id AND user_id = :user_id
        """), {"report_id": report_id, "user_id": user_id}).fetchone()

        if not report:
            raise HTTPException(status_code=404, detail="报告记录不存在或无权访问")

        # 获取报告信息
        report_info = {
            "report_id": report[0],
            "user_id": report[1],
            "knowledge_id": report[2]
        }

        # 删除报告记录
        db.execute(text("""
            DELETE FROM reports 
            WHERE report_id = :report_id AND user_id = :user_id
        """), {"report_id": report_id, "user_id": user_id})
        db.commit()

        logger.info(f"用户 {user_id} 删除了报告记录 {report_id}")

        return {
            "code": 200,
            "message": "删除成功",
            "data": report_info
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"删除报告失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"删除报告失败: {str(e)}")


@app.get(
    "/api/report/history",
    response_model=ReportHistoryResponse,
    tags=["报告生成"],
    dependencies=[Depends(security)]
)
async def get_report_history(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    获取用户历史报告记录

    根据用户的登录token，返回该用户的所有历史报告信息。
    不需要输入参数，自动从token中获取用户ID。

    返回信息包括：
    - **reports**: 报告列表，每个报告包含报告ID、内容、知识库ID等
    - **total**: 报告总数量
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 查询用户的所有报告记录
        reports = db.execute(text("""
            SELECT report_id, title, knowledge_base_id, analysis_goal, report_content,
                   document_count, overview_count, generated_at
            FROM reports
            WHERE user_id = :user_id
            ORDER BY generated_at DESC
        """), {"user_id": user_id}).fetchall()

        # 构建报告列表
        report_list = []
        for report in reports:
            report_list.append({
                "report_id": report[0],
                "title": report[1],
                "knowledge_base_id": report[2],
                "analysis_goal": report[3],
                "report_content": report[4],
                "document_count": report[5],
                "overview_count": report[6] if report[6] is not None else 0,
                "generated_at": report[7].isoformat() if report[7] else None
            })

        logger.info(f"用户 {user_id} 查询历史报告，共 {len(report_list)} 条记录")

        return {
            "code": 200,
            "message": "获取历史报告成功",
            "data": {
                "reports": report_list,
                "total": len(report_list)
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"获取历史报告失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"获取历史报告失败: {str(e)}")


# ==================== Chroma向量化相关接口 ====================
@app.post(
    "/api/knowledge-base/vectorize",
    tags=["知识库"],
    dependencies=[Depends(security)]
)
async def vectorize_knowledge_base(
    knowledge_base_id: int,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    将知识库条目向量化并存储到Chroma向量数据库

    - **knowledge_base_id**: 知识库ID
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 验证知识库是否存在且属于用户
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == knowledge_base_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not kb:
            raise HTTPException(status_code=404, detail="知识库不存在或无权限访问")

        # 导入RAG服务
        from services.rag_service import rag_service

        # 执行批量向量化和存储
        result = await rag_service.batch_embed_and_store(knowledge_base_id, db)

        if result:
            return {
                "code": 200,
                "message": "向量化成功",
                "data": {"knowledge_base_id": knowledge_base_id}
            }
        else:
            return {
                "code": 500,
                "message": "向量化失败",
                "data": {"knowledge_base_id": knowledge_base_id}
            }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"向量化知识库失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"向量化知识库失败: {str(e)}")


# ==================== 管理端统计接口 ====================
@app.get(
    "/api/admin/stats",
    tags=["管理端"],
    dependencies=[Depends(security)]
)
async def get_admin_stats(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    获取管理端统计数据

    返回系统的各项统计指标，包括：
    - 文章总数
    - 当前在线用户数
    - 总用户数
    - 公开可视化仪表盘总数
    - 所有用户生成的可视化图表总数
    - 所有用户生成的报告总数
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 1. 文章总数（news表）
        total_articles_result = db.execute(text("SELECT COUNT(*) FROM news")).fetchone()
        total_articles = total_articles_result[0] if total_articles_result else 0

        # 2. 总用户数（users表）
        total_users_result = db.execute(text("SELECT COUNT(*) FROM users")).fetchone()
        total_users = total_users_result[0] if total_users_result else 0

        # 3. 公开可视化仪表盘总数（public_visualization表，按dashboard_type种类数统计）
        public_visualizations_result = db.execute(text("SELECT COUNT(DISTINCT dashboard_type) FROM public_visualization")).fetchone()
        public_visualizations = public_visualizations_result[0] if public_visualizations_result else 0

        # 4. 所有用户生成的可视化图表总数（analysis_task表）
        total_visualizations_result = db.execute(text("SELECT COUNT(*) FROM analysis_task")).fetchone()
        total_visualizations = total_visualizations_result[0] if total_visualizations_result else 0

        # 5. 所有用户生成的报告总数（reports表）
        total_reports_result = db.execute(text("SELECT COUNT(*) FROM reports")).fetchone()
        total_reports = total_reports_result[0] if total_reports_result else 0

        # 6. 当前在线用户数（简单实现，实际项目中应使用Redis等缓存）
        active_users = 0

        # 构建响应数据
        stats_data = {
            "total_articles": total_articles,
            "active_users": active_users,
            "total_users": total_users,
            "public_visualizations": public_visualizations,
            "total_visualizations": total_visualizations,
            "total_reports": total_reports
        }

        logger.info(f"管理端统计数据: {stats_data}")

        return {
            "code": 200,
            "message": "获取统计数据成功",
            "data": stats_data
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"获取管理端统计数据失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"获取统计数据失败: {str(e)}")


# ==================== Chroma向量数据库管理接口 ====================
@app.get(
    "/api/vector-db/status",
    tags=["向量数据库管理"],
    dependencies=[Depends(security)]
)
async def get_vector_db_status(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    获取向量数据库状态

    查看向量数据库的总体状态，包括集合数量、文档数量等。
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 导入RAG服务
        from services.rag_service import rag_service

        # 获取集合信息
        collection = rag_service.collection
        count = collection.count()

        # 获取所有数据
        all_data = collection.get()

        # 统计每个知识库的文档数量
        kb_stats = {}
        for meta in all_data['metadatas']:
            kb_id = meta.get('knowledge_base_id')
            if kb_id:
                if kb_id not in kb_stats:
                    kb_stats[kb_id] = 0
                kb_stats[kb_id] += 1

        # 获取知识库名称
        kb_ids = list(kb_stats.keys())
        kb_names = {}
        if kb_ids:
            kbs = db.query(KnowledgeBase).filter(
                KnowledgeBase.knowledge_base_id.in_(kb_ids)
            ).all()
            kb_names = {kb.knowledge_base_id: kb.name for kb in kbs}

        # 构建响应
        kb_list = []
        for kb_id, doc_count in kb_stats.items():
            kb_list.append({
                "knowledge_base_id": kb_id,
                "knowledge_base_name": kb_names.get(kb_id, "未知"),
                "document_count": doc_count
            })

        return {
            "code": 200,
            "message": "获取成功",
            "data": {
                "total_documents": count,
                "knowledge_bases": kb_list
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"获取向量数据库状态失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"获取向量数据库状态失败: {str(e)}")


@app.get(
    "/api/vector-db/knowledge-base/{knowledge_base_id}",
    tags=["向量数据库管理"],
    dependencies=[Depends(security)]
)
async def get_kb_vector_data(
    knowledge_base_id: int,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    获取指定知识库的向量数据

    查看指定知识库在向量数据库中的所有文档。
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 验证知识库是否存在且属于用户
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == knowledge_base_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not kb:
            raise HTTPException(status_code=404, detail="知识库不存在或无权限访问")

        # 导入RAG服务
        from services.rag_service import rag_service

        # 获取集合信息
        collection = rag_service.collection

        # 查询指定知识库的数据
        results = collection.get(
            where={"knowledge_base_id": knowledge_base_id}
        )

        # 构建响应
        documents = []
        for i, (doc, meta) in enumerate(zip(results['documents'], results['metadatas'])):
            documents.append({
                "item_id": meta.get('item_id'),
                "title": meta.get('title'),
                "content_preview": doc[:200] + "..." if len(doc) > 200 else doc,
                "content_length": len(doc)
            })

        return {
            "code": 200,
            "message": "获取成功",
            "data": {
                "knowledge_base_id": knowledge_base_id,
                "knowledge_base_name": kb.name,
                "document_count": len(documents),
                "documents": documents
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"获取知识库向量数据失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"获取知识库向量数据失败: {str(e)}")


@app.post(
    "/api/vector-db/test-search",
    tags=["向量数据库管理"],
    dependencies=[Depends(security)]
)
async def test_vector_search(
    knowledge_base_id: int,
    query: str,
    top_k: int = 5,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    测试向量检索

    测试指定知识库的向量检索功能。
    """
    try:
        # 验证token并获取用户ID
        payload = verify_token(credentials.credentials)
        if not payload:
            raise HTTPException(status_code=401, detail="无效的token")
        user_id = int(payload.get("sub"))

        # 验证知识库是否存在且属于用户
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == knowledge_base_id,
            KnowledgeBase.user_id == user_id
        ).first()
        if not kb:
            raise HTTPException(status_code=404, detail="知识库不存在或无权限访问")

        # 导入RAG服务
        from services.rag_service import rag_service

        # 执行检索
        results = await rag_service.retrieve_documents(
            knowledge_base_id=knowledge_base_id,
            query=query,
            db=db,
            top_k=top_k
        )

        return {
            "code": 200,
            "message": "检索成功",
            "data": {
                "query": query,
                "knowledge_base_id": knowledge_base_id,
                "knowledge_base_name": kb.name,
                "result_count": len(results),
                "results": results
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"测试向量检索失败: {e}")
        logger.error(f"错误堆栈: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"测试向量检索失败: {str(e)}")











# ==================== 个人中心相关接口 ====================

@app.get("/api/user/profile", response_model=UserProfileResponse, tags=["个人中心"])
async def get_user_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取用户个人资料

    获取当前登录用户的个人资料信息，包括昵称、邮箱、研究领域和头像。
    """
    try:
        # 查询用户详情
        user_detail = db.query(UserDetail).filter(
            UserDetail.user_id == current_user.id
        ).first()

        # 构建响应数据
        profile_data = UserProfileData(
            user_id=current_user.id,
            phone=current_user.phone,
            nickname=user_detail.nickname if user_detail else None,
            email=user_detail.email if user_detail else None,
            research_field=user_detail.research_field if user_detail else None,
            avatar_url=user_detail.avatar_url if user_detail else None,
            bio=user_detail.bio if user_detail else None,
            institution=user_detail.institution if user_detail else None,
            created_at=current_user.created_at,
            updated_at=user_detail.updated_at if user_detail else None
        )

        return UserProfileResponse(
            code=200,
            message="获取成功",
            data=profile_data
        )

    except Exception as e:
        logger.error(f"获取用户资料失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取用户资料失败: {str(e)}")


@app.put("/api/user/profile", response_model=UserProfileResponse, tags=["个人中心"])
async def update_user_profile(
    request: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    更新用户个人资料

    更新当前登录用户的个人资料信息。

    - **nickname**: 昵称（可选，10字以内）
    - **email**: 邮箱地址（可选，需要符合邮箱格式）
    - **research_field**: 研究领域（可选，可选择预设领域或自定义）
    - **bio**: 个人简介（可选，200字以内）
    - **institution**: 所属机构（可选，100字以内）
    """
    try:
        # 查询或创建用户详情记录
        user_detail = db.query(UserDetail).filter(
            UserDetail.user_id == current_user.id
        ).first()

        if not user_detail:
            # 创建新记录
            user_detail = UserDetail(
                user_id=current_user.id,
                nickname=request.nickname,
                email=request.email,
                research_field=request.research_field,
                bio=request.bio,
                institution=request.institution
            )
            db.add(user_detail)
        else:
            # 更新现有记录
            if request.nickname is not None:
                user_detail.nickname = request.nickname
            if request.email is not None:
                user_detail.email = request.email
            if request.research_field is not None:
                user_detail.research_field = request.research_field
            if request.bio is not None:
                user_detail.bio = request.bio
            if request.institution is not None:
                user_detail.institution = request.institution

        db.commit()
        db.refresh(user_detail)

        # 构建响应数据
        profile_data = UserProfileData(
            user_id=current_user.id,
            phone=current_user.phone,
            nickname=user_detail.nickname,
            email=user_detail.email,
            research_field=user_detail.research_field,
            avatar_url=user_detail.avatar_url,
            bio=user_detail.bio,
            institution=user_detail.institution,
            created_at=current_user.created_at,
            updated_at=user_detail.updated_at
        )

        return UserProfileResponse(
            code=200,
            message="更新成功",
            data=profile_data
        )

    except Exception as e:
        db.rollback()
        logger.error(f"更新用户资料失败: {e}")
        raise HTTPException(status_code=500, detail=f"更新用户资料失败: {str(e)}")


@app.post("/api/user/avatar", response_model=UserAvatarUploadResponse, tags=["个人中心"])
async def upload_user_avatar(
    file: UploadFile = File(..., description="头像图片文件（支持jpg、jpeg、png、gif、webp格式，最大5MB）"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    上传用户头像

    上传当前登录用户的头像图片。

    - **file**: 头像图片文件（支持jpg、jpeg、png、gif、webp格式，最大5MB）
    """
    try:
        # 验证文件类型
        file_ext = file.filename.split(".")[-1].lower() if "." in file.filename else ""
        if file_ext not in AVATAR_ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的文件格式。支持的格式: {', '.join(AVATAR_ALLOWED_EXTENSIONS)}"
            )

        # 读取文件内容并验证大小
        contents = await file.read()
        if len(contents) > AVATAR_MAX_FILE_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"文件大小超过限制。最大允许: {AVATAR_MAX_FILE_SIZE / 1024 / 1024}MB"
            )

        # 生成唯一文件名
        import uuid
        from datetime import datetime

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        new_filename = f"avatar_{current_user.id}_{timestamp}_{unique_id}.{file_ext}"

        # 保存文件
        file_path = os.path.join(AVATAR_DIR, new_filename)
        with open(file_path, "wb") as f:
            f.write(contents)

        # 生成完整的访问URL（带端口号）
        avatar_url = f"http://{SERVER_HOST}:{SERVER_PORT}/images/{new_filename}"

        # 更新用户详情中的头像URL
        user_detail = db.query(UserDetail).filter(
            UserDetail.user_id == current_user.id
        ).first()

        if not user_detail:
            # 创建新记录
            user_detail = UserDetail(
                user_id=current_user.id,
                avatar_url=avatar_url
            )
            db.add(user_detail)
        else:
            # 删除旧头像文件（如果存在）
            if user_detail.avatar_url:
                old_filename = user_detail.avatar_url.split("/")[-1]
                old_file_path = os.path.join(AVATAR_DIR, old_filename)
                if os.path.exists(old_file_path):
                    try:
                        os.remove(old_file_path)
                        logger.info(f"已删除旧头像: {old_file_path}")
                    except Exception as e:
                        logger.warning(f"删除旧头像失败: {e}")

            user_detail.avatar_url = avatar_url

        db.commit()
        db.refresh(user_detail)

        return UserAvatarUploadResponse(
            code=200,
            message="上传成功",
            data={"avatar_url": avatar_url}
        )

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"上传头像失败: {e}")
        raise HTTPException(status_code=500, detail=f"上传头像失败: {str(e)}")


@app.get("/api/user/research-fields", response_model=ResearchFieldListResponse, tags=["个人中心"])
async def get_research_fields():
    """
    获取研究领域列表

    获取预设的研究领域列表，用户可以选择其中一个或自定义其他领域。
    """
    return ResearchFieldListResponse(
        code=200,
        message="获取成功",
        data=RESEARCH_FIELDS
    )


# ==================== 模型配置相关接口 ====================

@app.get("/api/models", response_model=ModelConfigListResponse, tags=["模型配置"])
async def get_user_models(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取用户已配置的模型列表

    获取当前登录用户的模型配置列表，如果没有配置则只显示默认模型。
    """
    try:
        # 获取用户的模型配置
        model_configs = db.query(UserModelConfig).filter(
            UserModelConfig.user_id == current_user.id
        ).all()
        
        # 构建响应数据（隐藏API Key）
        config_items = []
        for config in model_configs:
            # 解密API Key并隐藏显示
            decrypted_key = decrypt_api_key(config.api_key)
            config_items.append(ModelConfigItem(
                id=config.id,
                provider=config.provider,
                model_name=config.model_name,
                api_key=mask_api_key(decrypted_key),
                base_url=config.base_url,
                is_default=config.is_default,
                created_at=config.created_at,
                updated_at=config.updated_at
            ))
        
        # 添加默认模型
        default_model = ModelConfigItem(
            id=0,
            provider="qwen",
            model_name="qwen3-max",
            api_key="",
            base_url="",
            is_default=True,
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        config_items.insert(0, default_model)
        
        return ModelConfigListResponse(
            code=200,
            message="获取成功",
            data=config_items,
            total=len(config_items)
        )
    except Exception as e:
        logger.error(f"获取模型配置失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取模型配置失败: {str(e)}")


@app.post("/api/models", response_model=ModelConfigItem, tags=["模型配置"])
async def create_model_config(
    request: ModelConfigCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    配置模型供应商

    为当前登录用户配置新的模型供应商。

    - **provider**: 模型供应商（如minimax、deepseek等）
    - **model_name**: 模型具体名称
    - **api_key**: API Key
    - **base_url**: Base URL（可选）
    - **is_default**: 是否设为默认模型（可选）
    """
    try:
        # 使用litellm验证模型配置
        import litellm
        from litellm import validate_environment
        
        # 构建完整的模型名称
        # 对于兼容 OpenAI 格式的 API，使用 openai/ 前缀
        if request.provider.lower() in ['minimax', 'deepseek', 'openai']:
            full_model_name = f"openai/{request.model_name}"
        else:
            full_model_name = f"{request.provider}/{request.model_name}"
        
        # 准备验证参数
        validation_params = {
            "model": full_model_name,
            "api_key": request.api_key,
        }
        
        if request.base_url:
            validation_params["base_url"] = request.base_url
        
        # 尝试进行简单的验证调用
        try:
            # 使用litellm进行简单的验证调用
            response = await litellm.acompletion(
                model=full_model_name,
                messages=[{"role": "user", "content": "test"}],
                max_tokens=1,
                api_key=request.api_key,
                base_url=request.base_url if request.base_url else None,
                timeout=10
            )
            logger.info(f"模型配置验证成功: {full_model_name}")
        except Exception as validation_error:
            error_msg = str(validation_error)
            logger.error(f"模型配置验证失败: {error_msg}")
            
            # 解析常见的错误类型并提供友好的提示
            if "authentication" in error_msg.lower() or "api key" in error_msg.lower():
                raise HTTPException(
                    status_code=400, 
                    detail="API Key 无效或已过期，请检查您的 API Key 是否正确"
                )
            elif "model" in error_msg.lower() and ("not found" in error_msg.lower() or "does not exist" in error_msg.lower()):
                raise HTTPException(
                    status_code=400, 
                    detail=f"模型名称 '{request.model_name}' 不存在或无法访问，请检查模型名称是否正确"
                )
            elif "base_url" in error_msg.lower() or "url" in error_msg.lower():
                raise HTTPException(
                    status_code=400, 
                    detail="Base URL 格式错误或无法访问，请检查 URL 是否正确"
                )
            elif "rate limit" in error_msg.lower() or "quota" in error_msg.lower():
                raise HTTPException(
                    status_code=400, 
                    detail="API 调用频率限制或配额不足，请检查您的账户配额"
                )
            elif "connection" in error_msg.lower() or "timeout" in error_msg.lower():
                raise HTTPException(
                    status_code=400, 
                    detail="无法连接到模型服务，请检查网络连接或 Base URL 是否正确"
                )
            else:
                raise HTTPException(
                    status_code=400, 
                    detail=f"模型配置验证失败: {error_msg}"
                )
        
        # 如果设置为默认模型，先取消其他默认设置
        if request.is_default:
            db.query(UserModelConfig).filter(
                UserModelConfig.user_id == current_user.id
            ).update({"is_default": False})
        
        # 加密API Key
        encrypted_api_key = encrypt_api_key(request.api_key)
        
        # 创建新的模型配置
        model_config = UserModelConfig(
            user_id=current_user.id,
            provider=request.provider,
            model_name=request.model_name,
            api_key=encrypted_api_key,
            base_url=request.base_url,
            is_default=request.is_default
        )
        
        db.add(model_config)
        db.commit()
        db.refresh(model_config)
        
        # 构建响应数据（返回隐藏的API Key）
        return ModelConfigItem(
            id=model_config.id,
            provider=model_config.provider,
            model_name=model_config.model_name,
            api_key=mask_api_key(request.api_key),
            base_url=model_config.base_url,
            is_default=model_config.is_default,
            created_at=model_config.created_at,
            updated_at=model_config.updated_at
        )
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"创建模型配置失败: {e}")
        raise HTTPException(status_code=500, detail=f"创建模型配置失败: {str(e)}")


@app.delete("/api/models/{model_id}", tags=["模型配置"])
async def delete_model_config(
    model_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    删除模型配置

    删除当前登录用户的指定模型配置。

    - **model_id**: 模型配置ID
    """
    try:
        # 查找模型配置
        model_config = db.query(UserModelConfig).filter(
            UserModelConfig.id == model_id,
            UserModelConfig.user_id == current_user.id
        ).first()
        
        if not model_config:
            raise HTTPException(status_code=404, detail="模型配置不存在或无权限访问")
        
        # 删除模型配置
        db.delete(model_config)
        db.commit()
        
        return {
            "code": 200,
            "message": "删除成功"
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"删除模型配置失败: {e}")
        raise HTTPException(status_code=500, detail=f"删除模型配置失败: {str(e)}")


# ======================== 公开可视化接口 ========================
from services.international_relations_service import InternationalRelationsService
from services.macro_economy_service import MacroEconomyService

# 初始化国际关系服务
ir_service = InternationalRelationsService()
# 初始化宏观经济服务
eco_service = MacroEconomyService()

@app.get("/api/public/network-graph", response_model=PublicVisualizationResponse, tags=["公开可视化"])
async def get_network_graph(days: int = Query(0, description="统计天数，默认为0表示从最早新闻到现在"), domain: Optional[str] = Query(None, description="领域选择：politics(政治), economy(经济), tech(科技)，默认为全部")):
    """
    获取大国互动关系网络图数据

    展示主要国家间的互动关系网络，包括：
    - 节点：国家，大小表示影响力
    - 边：国家间关系，粗细表示互动频率
    - 颜色：合作型(蓝)、对抗型(红)、中立型(绿)

    时间范围：默认从数据库中最早的新闻日期到现在，可通过days参数自定义
    领域选择：可选择特定领域的数据，默认返回全部领域
    """
    try:
        data = await ir_service.get_network_graph_data(days, domain)
        return {"code": 200, "data": data}
    except Exception as e:
        logger.error(f"获取网络图数据失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/public/world-sentiment", response_model=PublicVisualizationResponse, tags=["公开可视化"])
async def get_world_sentiment(days: int = Query(0, description="统计天数，默认为0表示从最早新闻到现在")):
    """
    获取全球地缘情感热力图数据

    展示各国近期的情感倾向和地缘风险：
    - 正值(绿色)：合作态势
    - 负值(红色)：冲突风险
    - 包含关键词和样本文本

    时间范围：默认从数据库中最早的新闻日期到现在，可通过days参数自定义
    """
    try:
        data = await ir_service.get_world_sentiment_data(days)
        return {"code": 200, "data": data}
    except Exception as e:
        logger.error(f"获取情感热力图数据失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/public/theme-river", response_model=PublicVisualizationResponse, tags=["公开可视化"])
async def get_theme_river(months: int = Query(0, description="统计月数，默认为0表示从最早新闻到现在")):
    """
    获取外交核心议题演变图数据

    展示各外交议题随时间的热度变化：
    - 时间轴：按月统计
    - 议题：贸易、军事、外交、科技等
    - 趋势分析：上升、下降、平稳

    时间范围：默认从数据库中最早的新闻日期到现在，可通过months参数自定义
    """
    try:
        data = await ir_service.get_theme_river_data(months)
        return {"code": 200, "data": data}
    except Exception as e:
        logger.error(f"获取议题演变图数据失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/public/refresh-dashboards", tags=["公开可视化"])
async def refresh_dashboards():
    """
    手动刷新所有公开可视化仪表盘数据

    立即触发数据更新，不需要等待定时任务。
    需要管理员权限。
    """
    try:
        ir_success = await ir_service.update_all_dashboards()
        eco_success = await eco_service.update_all_dashboards()
        if ir_success and eco_success:
            return {"code": 200, "message": "所有仪表盘数据刷新成功"}
        else:
            raise HTTPException(status_code=500, detail="刷新失败")
    except Exception as e:
        logger.error(f"刷新仪表盘数据失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ======================== 宏观经济仪表盘接口 ====================

@app.get("/api/public/cn-en-comparison", response_model=PublicVisualizationResponse, tags=["宏观经济仪表盘"])
async def get_cn_en_comparison(months: int = Query(6, description="统计月数，默认为6个月"), industry: Optional[str] = Query(None, description="行业筛选，可选值：全行业、制造业、科技金融、绿色能源、半导体、新能源、房地产、消费零售、医药健康、数字经济")):
    """
    获取中英文献经济预期对比图数据

    展示中英文献对同一经济概念的认知温差：
    - 左侧：中文文献观点
    - 右侧：英文文献观点
    - 情感对比：显示认知差异

    帮助学者分析"信息茧房"或"话语权博弈"
    """
    try:
        data = await eco_service.get_cn_en_comparison_data(months, industry)
        return {"code": 200, "data": data}
    except Exception as e:
        logger.error(f"获取中英对比数据失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/public/confidence-index", response_model=PublicVisualizationResponse, tags=["宏观经济仪表盘"])
async def get_confidence_index(months: int = Query(12, description="统计月数，默认为12个月")):
    """
    获取经济信心指数与舆情复合分析图数据

    展示经济信心指数随时间的变化：
    - 左Y轴：文章发布量（柱状图）
    - 右Y轴：经济乐观指数（折线图）
    - 事件标注：重大突发事件标注

    支持叠加行业平均水平作为基准线
    """
    try:
        data = await eco_service.get_confidence_index_data(months)
        return {"code": 200, "data": data}
    except Exception as e:
        logger.error(f"获取信心指数数据失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# 挂载头像静态文件目录
app.mount("/images", StaticFiles(directory=AVATAR_DIR), name="images")


# ======================== 综合分析任务接口 ========================
from services.analysis_task_manager import task_manager
from pydantic import Field


class AnalysisTaskCreateRequest(BaseModel):
    """创建综合分析任务请求"""
    knowledge_base_id: int = Field(..., description="知识库ID")
    algorithms: List[str] = Field(..., description="算法列表，如 ['kmeans', 'sentiment', 'regression']")
    algorithm_params: Optional[Dict] = Field(default={}, description="各算法参数配置")

    class Config:
        json_schema_extra = {
            "example": {
                "knowledge_base_id": 123,
                "algorithms": ["kmeans", "sentiment", "regression"],
                "algorithm_params": {
                    "kmeans": {"k_value": 5},
                    "regression": {
                        "y_var": "sentiment_score",
                        "x_vars": ["word_count", "title_length"]
                    }
                }
            }
        }


class AnalysisTaskResponse(BaseModel):
    """综合分析任务响应"""
    code: int
    message: str
    data: Optional[Dict] = None


@app.post("/api/analysis-task/create", response_model=AnalysisTaskResponse, tags=["综合分析任务"])
async def create_analysis_task(
    request: AnalysisTaskCreateRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    创建综合分析任务

    支持同时执行多个算法分析，按优先级自动排序：
    1. 情感分析（sentiment）- 最优先，因为最耗时
    2. 聚类分析（kmeans/dbscan）- 其次
    3. 社会网络分析（network）- 第三，关键词共现网络构建
    4. 回归分析（regression）- 最后，可能依赖情感分析结果

    任务通过WebSocket实时推送进度。

    **算法参数说明：**
    - kmeans: {"k_value": 5}  # K值，可选，不指定则自动计算
    - dbscan: {"eps": 0.5, "min_samples": 5}  # DBSCAN参数
    - sentiment: {}  # 情感分析无需额外参数
    - network: {}  # 社会网络分析无需额外参数
    - regression: {"y_var": "sentiment_score", "x_vars": ["word_count"], "algorithm": "auto"}
    """
    try:
        payload = verify_token(credentials.credentials)
        user_id = int(payload.get("sub"))

        # 验证算法参数
        valid_algorithms = ['kmeans', 'dbscan', 'sentiment', 'network', 'regression']
        for algo in request.algorithms:
            if algo not in valid_algorithms:
                raise HTTPException(status_code=400, detail=f"无效的算法: {algo}，支持的算法: {valid_algorithms}")

        # 验证知识库存在且属于该用户
        kb = db.query(KnowledgeBase).filter(
            KnowledgeBase.knowledge_base_id == request.knowledge_base_id,
            KnowledgeBase.user_id == user_id
        ).first()

        if not kb:
            raise HTTPException(status_code=404, detail="知识库不存在或无权访问")

        # 验证知识库文章数量
        article_count = db.query(KnowledgeItemModel).filter(
            KnowledgeItemModel.knowledge_base_id == request.knowledge_base_id
        ).count()

        if article_count < 2:
            raise HTTPException(status_code=400, detail=f"知识库文章数量不足（至少需要2篇，当前{article_count}篇）")

        # 创建任务
        task_id = await task_manager.create_task(
            user_id=user_id,
            knowledge_base_id=request.knowledge_base_id,
            algorithms=request.algorithms,
            algorithm_params=request.algorithm_params,
            db=db
        )

        return AnalysisTaskResponse(
            code=200,
            message="综合分析任务创建成功",
            data={
                "task_id": task_id,
                "algorithms": request.algorithms,
                "status": "pending"
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"创建综合分析任务失败: {e}")
        raise HTTPException(status_code=500, detail=f"创建任务失败: {str(e)}")


@app.get("/api/analysis-task/list", response_model=AnalysisTaskResponse, tags=["综合分析任务"])
async def list_analysis_tasks(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(10, ge=1, le=100, description="每页数量"),
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    获取用户的综合分析任务列表

    按创建时间倒序排列，支持分页。
    """
    try:
        payload = verify_token(credentials.credentials)
        user_id = int(payload.get("sub"))

        # 查询任务列表
        total = db.query(AnalysisTask).filter(AnalysisTask.user_id == user_id).count()

        tasks = db.query(AnalysisTask).filter(
            AnalysisTask.user_id == user_id
        ).order_by(
            AnalysisTask.created_at.desc()
        ).offset((page - 1) * page_size).limit(page_size).all()

        task_list = []
        for task in tasks:
            task_list.append({
                "task_id": task.task_id,
                "knowledge_base_id": task.knowledge_base_id,
                "algorithms": json.loads(task.algorithms) if task.algorithms else [],
                "status": task.status,
                "progress": task.progress,
                "current_step": task.current_step,
                "created_at": task.created_at.isoformat() if task.created_at else None,
                "started_at": task.started_at.isoformat() if task.started_at else None,
                "completed_at": task.completed_at.isoformat() if task.completed_at else None,
            })

        return AnalysisTaskResponse(
            code=200,
            message="success",
            data={
                "total": total,
                "page": page,
                "page_size": page_size,
                "tasks": task_list
            }
        )

    except Exception as e:
        logger.error(f"获取任务列表失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取任务列表失败: {str(e)}")


@app.get("/api/analysis-task/{task_id}", response_model=AnalysisTaskResponse, tags=["综合分析任务"])
async def get_analysis_task_status(
    task_id: str,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    获取综合分析任务状态

    返回任务的整体进度、各子任务状态、执行结果等。
    """
    try:
        payload = verify_token(credentials.credentials)
        user_id = int(payload.get("sub"))

        # 验证任务属于该用户
        task = db.query(AnalysisTask).filter(AnalysisTask.task_id == task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")

        if task.user_id != user_id:
            raise HTTPException(status_code=403, detail="无权访问该任务")

        # 获取详细状态
        status = await task_manager.get_task_status(task_id, db)

        return AnalysisTaskResponse(
            code=200,
            message="success",
            data=status
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取任务状态失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取任务状态失败: {str(e)}")


@app.delete("/api/analysis-task/{task_id}", response_model=AnalysisTaskResponse, tags=["综合分析任务"])
async def delete_analysis_task(
    task_id: str,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    删除综合分析任务

    同时删除关联的子任务记录。
    """
    try:
        payload = verify_token(credentials.credentials)
        user_id = int(payload.get("sub"))

        # 验证任务属于该用户
        task = db.query(AnalysisTask).filter(AnalysisTask.task_id == task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")

        if task.user_id != user_id:
            raise HTTPException(status_code=403, detail="无权删除该任务")

        # 删除子任务
        db.query(AnalysisSubtask).filter(AnalysisSubtask.task_id == task_id).delete()

        # 删除主任务
        db.delete(task)
        db.commit()

        return AnalysisTaskResponse(
            code=200,
            message="任务删除成功",
            data={"task_id": task_id}
        )

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"删除任务失败: {e}")
        raise HTTPException(status_code=500, detail=f"删除任务失败: {str(e)}")


@app.websocket("/ws/analysis-task/{task_id}")
async def websocket_analysis_task(
    websocket: WebSocket,
    task_id: str,
    token: str = Query(..., description="JWT认证令牌")
):
    """
    WebSocket 实时进度推送

    连接后实时接收任务进度更新，包括：
    - 子任务开始/完成/失败通知
    - 整体进度更新
    - 最终结果推送

    **消息格式：**
    ```json
    {
        "type": "subtask_start",
        "algorithm": "kmeans",
        "name": "K-means聚类分析",
        "step": 1,
        "total_steps": 3,
        "overall_progress": 0,
        "current_step": "正在执行K-means聚类分析 (1/3)..."
    }
    ```

    **连接URL：** `ws://your-server/ws/analysis-task/{task_id}?token={jwt_token}`
    """
    try:
        # 验证token
        try:
            payload = verify_token(token)
            user_id = int(payload.get("sub"))
        except Exception as e:
            await websocket.close(code=4001, reason="Invalid token")
            return

        # 验证任务存在且属于该用户
        from config.database import SessionLocal
        db = SessionLocal()
        try:
            task = db.query(AnalysisTask).filter(AnalysisTask.task_id == task_id).first()
            if not task:
                await websocket.close(code=4004, reason="Task not found")
                return

            if task.user_id != user_id:
                await websocket.close(code=4003, reason="Access denied")
                return
        finally:
            db.close()

        # 接受WebSocket连接
        await websocket.accept()
        logger.info(f"WebSocket连接已建立: task_id={task_id}, user_id={user_id}")

        # 注册WebSocket连接
        task_manager.register_websocket(task_id, websocket)

        # 发送当前状态
        db = SessionLocal()
        try:
            status = await task_manager.get_task_status(task_id, db)
            await websocket.send_json({
                "type": "connected",
                "task_id": task_id,
                "message": "WebSocket连接成功",
                "data": status
            })
            
            # 如果任务已完成（缓存命中），发送完成消息
            if status.get("status") in ["completed", "failed"]:
                await websocket.send_json({
                    "type": "complete",
                    "task_id": task_id,
                    "message": "任务已完成（缓存结果）" if status.get("status") == "completed" else "任务失败",
                    "overall_progress": 100,
                    "current_step": status.get("current_step", ""),
                    "result": status.get("result")
                })
        finally:
            db.close()

        # 保持连接，等待任务完成或客户端断开
        try:
            while True:
                # 检查任务是否已完成或失败
                db = SessionLocal()
                try:
                    task = db.query(AnalysisTask).filter(AnalysisTask.task_id == task_id).first()
                    if task and task.status in ["completed", "failed"]:
                        # 任务已完成，保持连接一段时间后再关闭
                        await asyncio.sleep(5)
                        break
                finally:
                    db.close()

                # 等待客户端消息（心跳检测）
                try:
                    data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
                    # 处理心跳消息
                    if data == "ping":
                        await websocket.send_text("pong")
                except asyncio.TimeoutError:
                    # 超时，继续循环
                    pass

        except WebSocketDisconnect:
            logger.info(f"WebSocket客户端断开连接: task_id={task_id}")
        except Exception as e:
            logger.error(f"WebSocket错误: {e}")

    except Exception as e:
        logger.error(f"WebSocket处理失败: {e}")
    finally:
        # 注销WebSocket连接
        task_manager.unregister_websocket(task_id, websocket)
        try:
            await websocket.close()
        except:
            pass


# ======================== 个人可视化接口 ========================

@app.post("/api/personal-visualization/save", response_model=PersonalVisualizationSaveResponse, tags=["个人可视化"])
async def save_personal_visualization_api(
    request: PersonalVisualizationSaveRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    保存个人可视化
    
    根据综合分析任务ID保存可视化结果。
    当综合分析任务执行websocket成功以后，status会显示complete，此时可以调用此接口保存。
    
    - **task_id**: 综合分析任务ID
    - **title**: 可视化标题
    - **area**: 分类标签（可选，默认为政治、经济、社会治理三个分类标签之一）
    """
    try:
        user_id = current_user.id
        
        from services.personal_visualization_service import save_personal_visualization
        result = save_personal_visualization(
            db=db,
            user_id=user_id,
            task_id=request.task_id,
            title=request.title,
            area=request.area
        )
        
        if not result["success"]:
            return PersonalVisualizationSaveResponse(
                code=400,
                message=result["message"],
                data=None
            )
        
        return PersonalVisualizationSaveResponse(
            code=200,
            message="保存成功",
            data=PersonalVisualizationSaveData(
                visualization_ids=result["data"]["visualization_ids"],
                title=result["data"]["title"],
                area=result["data"]["area"],
                algorithm_results=result["data"]["algorithm_results"],
                llm_analysis=result["data"]["llm_analysis"]
            )
        )
        
    except Exception as e:
        logger.error(f"保存个人可视化失败: {e}")
        return PersonalVisualizationSaveResponse(
            code=500,
            message=f"保存失败: {str(e)}",
            data=None
        )


@app.get("/api/personal-visualization/list", response_model=PersonalVisualizationListResponse, tags=["个人可视化"])
async def get_personal_visualizations_api(
    knowledge_base_id: Optional[int] = Query(None, description="知识库ID（可选，默认不选是所有知识库）"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    查看可视化列表
    
    返回用户保存的所有可视化结果。
    
    - **knowledge_base_id**: 知识库ID（可选，默认不选是所有知识库）
    
    返回值包括：
    - visualization_id: 可视化ID
    - algorithm: 算法类型
    - chart_data: 该算法对应分析生成的图表数据
    - area: 该可视化ID对应的分类标签
    """
    try:
        user_id = current_user.id
        
        from services.personal_visualization_service import get_personal_visualizations
        result = get_personal_visualizations(
            db=db,
            user_id=user_id,
            knowledge_base_id=knowledge_base_id
        )
        
        visualizations = [
            PersonalVisualizationItem(
                visualization_id=viz["visualization_id"],
                algorithm=viz["algorithm"],
                title=viz["title"],
                area=viz["area"],
                chart_data=viz["chart_data"],
                knowledge_base_id=viz["knowledge_base_id"],
                knowledge_base_name=viz["knowledge_base_name"],
                created_at=viz["created_at"],
                llm_analysis=viz["llm_analysis"]
            )
            for viz in result["visualizations"]
        ]
        
        return PersonalVisualizationListResponse(
            code=200,
            message="获取成功",
            data=PersonalVisualizationListData(
                visualizations=visualizations,
                total=result["total"]
            )
        )
        
    except Exception as e:
        logger.error(f"获取可视化列表失败: {e}")
        return PersonalVisualizationListResponse(
            code=500,
            message=f"获取失败: {str(e)}",
            data=None
        )


@app.delete("/api/personal-visualization/{visualization_id}", response_model=PersonalVisualizationDeleteResponse, tags=["个人可视化"])
async def delete_personal_visualization_api(
    visualization_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    删除可视化
    
    根据可视化ID删除对应的可视化记录。
    
    - **visualization_id**: 可视化ID
    """
    try:
        user_id = current_user.id
        
        from services.personal_visualization_service import delete_personal_visualization
        result = delete_personal_visualization(
            db=db,
            user_id=user_id,
            visualization_id=visualization_id
        )
        
        if not result["success"]:
            return PersonalVisualizationDeleteResponse(
                code=400,
                message=result["message"],
                data=None
            )
        
        return PersonalVisualizationDeleteResponse(
            code=200,
            message="删除成功",
            data={"visualization_id": visualization_id}
        )
        
    except Exception as e:
        logger.error(f"删除可视化失败: {e}")
        return PersonalVisualizationDeleteResponse(
            code=500,
            message=f"删除失败: {str(e)}",
            data=None
        )


@app.get("/api/personal-visualization/tags", tags=["个人可视化"])
async def get_personal_visualization_tags(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取个人可视化的所有分类标签
    
    默认返回：国际关系、宏观经济、公共管理
    当用户保存个人可视化时创建的新标签也会被返回
    """
    try:
        user_id = current_user.id
        
        # 默认标签
        default_tags = ["国际关系", "宏观经济", "公共管理"]
        
        # 从数据库中获取用户创建的标签
        from models.models import PersonalVisualization
        
        # 查询用户的所有个人可视化记录中的唯一标签
        user_tags = db.query(PersonalVisualization.area).filter(
            PersonalVisualization.user_id == user_id,
            PersonalVisualization.area.isnot(None),
            PersonalVisualization.area != ""
        ).distinct().all()
        
        # 提取标签列表
        user_tags_list = [tag[0] for tag in user_tags]
        
        # 合并默认标签和用户标签，去重
        all_tags = list(set(default_tags + user_tags_list))
        
        # 确保默认标签排在前面
        sorted_tags = []
        for tag in default_tags:
            if tag in all_tags:
                sorted_tags.append(tag)
                all_tags.remove(tag)
        # 添加剩余的标签
        sorted_tags.extend(sorted(all_tags))
        
        return {
            "code": 200,
            "message": "查询成功",
            "data": sorted_tags
        }
        
    except Exception as e:
        logger.error(f"获取分类标签失败: {e}")
        return {
            "code": 500,
            "message": f"获取分类标签失败: {str(e)}",
            "data": []
        }


# ======================== 爬虫智能体接口 ========================

class CrawlerSearchRequest(BaseModel):
    query: str = Field(..., description="搜索查询（自然语言）")
    conversation_id: Optional[str] = Field(None, description="会话ID")
    search_type: str = Field("auto", description="搜索类型：auto/news/academic")

class AddToKbRequest(BaseModel):
    articles: List[dict] = Field(..., description="要添加的文章列表")
    kb_id: int = Field(..., description="目标知识库ID")


@app.get("/api/crawler/sources", tags=["爬虫智能体"])
async def crawler_get_sources():
    """
    获取爬虫智能体的搜索来源信息
    前端在用户搜索前展示，让用户了解搜索覆盖范围
    """
    sources = get_search_sources()
    return {"code": 200, "message": "获取成功", "data": sources}


@app.post("/api/crawler/search", tags=["爬虫智能体"])
async def crawler_search(
    request: CrawlerSearchRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    爬虫智能体搜索接口
    流程：验证身份 -> 意图安全检查 -> 调用 Hermes -> 返回文章列表
    """
    # 验证用户
    payload = verify_token(credentials.credentials)
    if not payload:
        raise HTTPException(status_code=401, detail="无效的访问令牌")
    user_id = int(payload.get("sub"))

    # 意图安全检查
    intent_check = check_user_intent(request.query)
    if not intent_check["allowed"]:
        return {
            "code": 403,
            "message": intent_check["reason"],
            "data": None
        }

    # 调用 Hermes 爬虫智能体
    result = call_hermes_crawler(
        user_input=request.query,
        user_id=user_id,
        conversation_id=request.conversation_id,
        search_type=request.search_type
    )

    if result["success"]:
        return {
            "code": 200,
            "message": result["message"],
            "data": {
                "articles": result["articles"],
                "sources_used": result["sources_used"],
                "search_mode": result.get("search_mode", request.search_type),  # v6.2
                "duration_ms": result["duration_ms"]
            }
        }
    elif "未找到相关文章" in result.get("message", ""):
        return {
            "code": 200,
            "message": result["message"],
            "data": {
                "articles": [],
                "sources_used": result.get("sources_used", []),
                "search_mode": result.get("search_mode", request.search_type),  # v6.2
                "duration_ms": result.get("duration_ms", 0)
            }
        }
    else:
        return {
            "code": 500,
            "message": result["message"],
            "data": None
        }


@app.post("/api/crawler/add-to-kb", tags=["爬虫智能体"])
async def crawler_add_to_kb(
    request: AddToKbRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    将爬虫搜索结果保存到知识库
    用户必须主动确认才会保存
    """
    payload = verify_token(credentials.credentials)
    if not payload:
        raise HTTPException(status_code=401, detail="无效的访问令牌")
    user_id = int(payload.get("sub"))

    result = save_articles_to_kb(
        articles=request.articles,
        kb_id=request.kb_id,
        user_id=user_id,
        db=db
    )

    if result["success"]:
        return {
            "code": 200,
            "message": result["message"],
            "data": {
                "added_count": result["added_count"],
                "skipped_count": result.get("skipped_count", 0)
            }
        }
    else:
        raise HTTPException(status_code=400, detail=result["message"])


@app.get("/api/crawler/article-detail", tags=["爬虫智能体"])
async def crawler_article_detail(
    url: str = Query(..., description="文章原文URL"),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    获取爬虫文章的详细内容
    前端点击"查看详情"时调用，直接抓取原文内容（不经过 LLM）

    返回格式与 /api/news/detail 对齐：
    {title, content, publish, country, date, image_url, url, is_collected}
    """
    payload = verify_token(credentials.credentials)
    if not payload:
        raise HTTPException(status_code=401, detail="无效的访问令牌")

    try:
        from services.direct_search import fetch_article_content

        detail = fetch_article_content(url, max_length=10000)

        if not detail['success']:
            return {
                "code": 200,
                "message": "正文抓取失败，已返回降级信息",
                "data": {
                    "title": "原文暂不可直接抓取",
                    "content": f"当前链接暂时无法直接抓取正文，请访问原始链接查看：\n\n{url}",
                    "publish": "",
                    "country": None,
                    "date": "",
                    "image_url": None,
                    "image_data": None,
                    "url": url,
                    "is_collected": False,
                    "degraded": True  # v6.2: 前端据此显示原文链接按钮
                }
            }

        # 对齐 NewsDetailItem 格式
        return {
            "code": 200,
            "message": "获取成功",
            "data": {
                "title": detail['title'],
                "content": detail['content'],
                "publish": detail.get('publish', ''),
                "country": None,
                "date": detail.get('date', ''),
                "image_url": detail['images'][0] if detail['images'] else None,
                "image_data": None,
                "url": url,
                "is_collected": False,
                "degraded": detail.get('degraded', False)  # v6.2
            }
        }
    except Exception as e:
        return {
            "code": 500,
            "message": f"获取文章详情失败：{str(e)[:100]}",
            "data": None
        }


# ======================== 爬虫智能体监控接口（管理员） ========================

@app.get("/api/admin/hermes/stats", tags=["管理端-爬虫监控"])
async def get_hermes_stats(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
    days: int = Query(7, description="统计天数"),
):
    """获取爬虫智能体使用统计"""
    payload = verify_token(credentials.credentials)
    if not payload or payload.get("type") != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")

    since = datetime.utcnow() - timedelta(days=days)

    try:
        total_calls = db.execute(
            text("SELECT COUNT(*) FROM hermes_logs WHERE created_at >= :since"),
            {"since": since}
        ).fetchone()[0]

        success_calls = db.execute(
            text("SELECT COUNT(*) FROM hermes_logs WHERE created_at >= :since AND success = 1"),
            {"since": since}
        ).fetchone()[0]
        success_rate = round(success_calls / total_calls * 100, 1) if total_calls > 0 else 0

        active_users = db.execute(
            text("SELECT COUNT(DISTINCT user_id) FROM hermes_logs WHERE created_at >= :since"),
            {"since": since}
        ).fetchone()[0]

        avg_daily = round(total_calls / days, 1) if days > 0 else 0

        daily_trend = db.execute(
            text("""
                SELECT DATE(created_at) as date, COUNT(*) as count,
                       SUM(success) as success_count
                FROM hermes_logs
                WHERE created_at >= :since
                GROUP BY DATE(created_at)
                ORDER BY date
            """),
            {"since": since}
        ).fetchall()

        recent_queries = db.execute(
            text("SELECT query FROM hermes_logs WHERE created_at >= :since ORDER BY created_at DESC LIMIT 200"),
            {"since": since}
        ).fetchall()

        return {
            "code": 200,
            "message": "获取成功",
            "data": {
                "total_calls": total_calls,
                "success_rate": success_rate,
                "active_users": active_users,
                "avg_daily_calls": avg_daily,
                "daily_trend": [
                    {"date": str(r[0]), "count": r[1], "success": r[2]}
                    for r in daily_trend
                ],
                "recent_queries": [r[0] for r in recent_queries[:20]]
            }
        }
    except Exception:
        return {
            "code": 200,
            "message": "监控数据暂未就绪",
            "data": {
                "total_calls": 0, "success_rate": 0,
                "active_users": 0, "avg_daily_calls": 0,
                "daily_trend": [], "recent_queries": []
            }
        }


@app.get("/api/admin/hermes/logs", tags=["管理端-爬虫监控"])
async def get_hermes_logs(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
    limit: int = Query(50, description="返回条数"),
):
    """获取爬虫智能体调用日志"""
    payload = verify_token(credentials.credentials)
    if not payload or payload.get("type") != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")

    try:
        logs = db.execute(
            text("""
                SELECT id, user_id, query, success, article_count,
                       duration_ms, created_at
                FROM hermes_logs
                ORDER BY created_at DESC
                LIMIT :limit
            """),
            {"limit": limit}
        ).fetchall()

        return {
            "code": 200,
            "message": "获取成功",
            "data": [
                {
                    "id": r[0], "user_id": r[1], "query": r[2],
                    "success": bool(r[3]), "article_count": r[4],
                    "duration_ms": r[5], "created_at": str(r[6])
                }
                for r in logs
            ]
        }
    except Exception:
        return {"code": 200, "message": "日志暂未就绪", "data": []}


if __name__ == "__main__":
    import uvicorn  # type: ignore
    import threading
    import sys




# ======================== 启动服务器 ========================
import sys
import threading
import uvicorn

# 检查命令行参数
start_scheduler = "--scheduler" in sys.argv or len(sys.argv) == 1  # 默认启动scheduler

if start_scheduler:
    # 在后台线程启动定时任务
    def run_scheduler():
        try:
            from scheduler import start_scheduler
            logger.info("启动定时任务...")
            start_scheduler()
        except ImportError:
            logger.warning("scheduler 模块未安装，跳过定时任务")
        except Exception as e:
            logger.error(f"启动定时任务失败: {e}")

    scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
    scheduler_thread.start()
    logger.info("✅ 定时任务已在后台启动")

# 启动FastAPI服务器
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=5001)
