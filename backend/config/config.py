import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

# 数据库配置（本地 Docker MySQL）
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = os.getenv("DB_PORT", "3307")
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "root123")
DB_NAME = os.getenv("DB_NAME", "clustering_api")

# BERT 模型配置
BERT_MODEL_NAME = "./models/bert-base-chinese"

# K-means 配置
N_CLUSTERS = 5

# TF-IDF 配置
TFIDF_MAX_FEATURES = 1000

# LLM API 配置
QWEN3_MAX_API_KEY = os.getenv("QWEN3_MAX_API_KEY", "sk-dc207c458a1e47dea16f65eb2cf4c152")
TEXT_EMBEDDING_V4_API_KEY = os.getenv("TEXT_EMBEDDING_V4_API_KEY", "sk-dc207c458a1e47dea16f65eb2cf4c152")
QWEN3_RERANK_API_KEY = os.getenv("QWEN3_RERANK_API_KEY", "sk-dc207c458a1e47dea16f65eb2cf4c152")

# DashScope API 配置（阿里云）
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "sk-dc207c458a1e47dea16f65eb2cf4c152")

# MiniMax API 配置
MINIMAX_API_KEY = os.getenv("MINIMAX_API_KEY", "")
MINIMAX_GROUP_ID = os.getenv("MINIMAX_GROUP_ID", "")
MINIMAX_MODEL = os.getenv("MINIMAX_MODEL", "MiniMax-M2.7")

# Tavily Search API 配置
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
