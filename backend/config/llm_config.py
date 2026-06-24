"""
大模型配置文件
存储所有使用的大模型API Key和配置
"""

import os

# ==================== 模型配置 ====================

# 通义千问 Qwen3-Max (阿里云 DashScope)
QWEN3_MAX_CONFIG = {
    "model_name": "qwen3-max",
    "api_key": os.environ.get("DASHSCOPE_API_KEY", "sk-dc207c458a1e47dea16f65eb2cf4c152"),
    "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "provider": "dashscope"
}

# 通义千问 Qwen3.5-Plus (阿里云 DashScope)
QWEN35_PLUS_CONFIG = {
    "model_name": "qwen3.5-plus",
    "api_key": os.environ.get("DASHSCOPE_API_KEY", "sk-dc207c458a1e47dea16f65eb2cf4c152"),
    "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "provider": "dashscope"
}

# 通义千问 Qwen3.6-Plus (阿里云 DashScope) - 用于报告生成和分析概览
QWEN36_PLUS_CONFIG = {
    "model_name": "qwen3.6-plus",
    "api_key": os.environ.get("DASHSCOPE_API_KEY", "sk-53b5c18dfb554a6eb4533badc2efd6d0"),
    "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "provider": "dashscope"
}



# MiniMax 2.7
MINIMAX_M27_CONFIG = {
    "model_name": "MiniMax-M2.7",
    "api_key": os.environ.get("MINIMAX_API_KEY", "sk-cp-hPHHlF6QUhugtee6N76JzNgfc7jJJeuCLi26lzkFlON2DZYMny0yVeKQ37Qe7_XZ8URtwiET-x9kASrRo_01X66vnP6sN80YHhpractfaW2ZC-QqtD5oHeY"),
    "base_url": "https://api.minimax.chat/v1",
    "provider": "minimax"
}

# DeepSeek (备用)
DEEPSEEK_CONFIG = {
    "model_name": "deepseek-chat",
    "api_key": os.environ.get("DEEPSEEK_API_KEY", ""),
    "base_url": "https://api.deepseek.com/v1",
    "provider": "deepseek"
}
# Kimi K2.5
KIMI_CONFIG={
    "model_name": "kimi-k2.5",
    "api_key": os.environ.get("DEEPSEEK_API_KEY", "sk-S4Mh70iKqW7n8ObLdOWTtoBWwxVlfGy5Ee1I8jq8AVxD1ojX"),
    "base_url": "https://api.moonshot.cn/v1",
    "provider": "kimi"
}


# ==================== 默认模型选择 ====================

# 公开可视化仪表盘使用的模型
PUBLIC_VISUALIZATION_MODEL = MINIMAX_M27_CONFIG

# 学术报告生成默认模型（已切换为 Qwen3.6-plus）
REPORT_GENERATION_MODEL = QWEN36_PLUS_CONFIG

# 分析概览生成模型（已切换为 Qwen3.6-plus）
ANALYSIS_OVERVIEW_MODEL = QWEN36_PLUS_CONFIG

# 情感分析专用模型
SENTIMENT_ANALYSIS_MODEL = MINIMAX_M27_CONFIG

# 实体提取专用模型
ENTITY_EXTRACTION_MODEL = MINIMAX_M27_CONFIG

# ==================== RAG 服务配置 ====================

# Embedding 模型 (使用 Qwen3.5-Plus 的 API Key)
EMBEDDING_CONFIG = {
    "model_name": "text-embedding-v4",
    "api_key": QWEN35_PLUS_CONFIG["api_key"],
    "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "provider": "dashscope"
}

# Rerank 模型 (使用 Qwen3.5-Plus 的 API Key)
RERANK_CONFIG = {
    "model_name": "qwen3-rerank",
    "api_key": QWEN35_PLUS_CONFIG["api_key"],
    "provider": "dashscope"
}


# ==================== 辅助函数 ====================

def get_model_config(config_name: str = "default"):
    """
    获取模型配置

    Args:
        config_name: 配置名称
            - "default": 默认配置 (MiniMax-M2.7)
            - "visualization": 可视化专用 (MiniMax-M2.7)
            - "report": 报告生成 (MiniMax-M2.7)
            - "analysis_overview": 分析概览生成 (Qwen3.5-Plus)
            - "sentiment": 情感分析 (MiniMax-M2.7)
            - "entity": 实体提取 (MiniMax-M2.7)
            - "embedding": Embedding 模型 (text-embedding-v4)
            - "rerank": Rerank 模型 (qwen3-rerank)

    Returns:
        dict: 模型配置字典
    """
    configs = {
        "default": MINIMAX_M27_CONFIG,
        "visualization": PUBLIC_VISUALIZATION_MODEL,
        "report": REPORT_GENERATION_MODEL,
        "analysis_overview": ANALYSIS_OVERVIEW_MODEL,
        "sentiment": SENTIMENT_ANALYSIS_MODEL,
        "entity": ENTITY_EXTRACTION_MODEL,
        "embedding": EMBEDDING_CONFIG,
        "rerank": RERANK_CONFIG,
        "qwen": QWEN3_MAX_CONFIG,
        "qwen35": QWEN35_PLUS_CONFIG,
        "qwen36": QWEN36_PLUS_CONFIG,
        "minimax": MINIMAX_M27_CONFIG,
        "minimax27": MINIMAX_M27_CONFIG,
        "deepseek": DEEPSEEK_CONFIG
    }

    return configs.get(config_name, MINIMAX_M27_CONFIG)


def get_litellm_model_name(config: dict) -> str:
    """
    获取LiteLLM格式的模型名称

    LiteLLM使用 provider/model_name 格式
    """
    provider = config.get("provider", "")
    model_name = config.get("model_name", "")

    # 对于OpenAI兼容的API，使用 openai/ 前缀
    if provider in ["minimax", "deepseek", "dashscope"]:
        return f"openai/{model_name}"

    return model_name


# ==================== 实验评测模型配置 ====================

EXPERIMENT_MODELS = {
    "kimi-k2.5": KIMI_CONFIG,
    "minimax-m2.7": MINIMAX_M27_CONFIG,
    "qwen3.5-plus": QWEN35_PLUS_CONFIG
}

def get_experiment_model_config(model_name: str) -> dict:
    """
    获取实验评测模型配置
    
    Args:
        model_name: 模型名称
            - "kimi-k2.5": Kimi K2.5
            - "minimax-m2.7": MiniMax M2.7
            - "qwen3.5-plus": Qwen3.5-Plus
    
    Returns:
        dict: 模型配置字典，包含 api_key, model_name, base_url, provider
    """
    if model_name not in EXPERIMENT_MODELS:
        raise ValueError(f"不支持的实验模型: {model_name}，支持的模型: {list(EXPERIMENT_MODELS.keys())}")
    
    return EXPERIMENT_MODELS[model_name]


def get_experiment_model_litellm_name(model_name: str) -> str:
    """
    获取实验模型的LiteLLM格式名称
    
    Args:
        model_name: 模型名称 (kimi-k2.5, minimax-m2.7, qwen3.5-plus)
    
    Returns:
        str: LiteLLM格式的模型名称
    """
    config = get_experiment_model_config(model_name)
    provider = config.get("provider", "")
    model = config.get("model_name", "")
    
    if provider in ["minimax", "kimi"]:
        return f"openai/{model}"
    
    return model


# ==================== 环境变量检查 ====================

def check_api_keys():
    """检查所有API Key是否配置"""
    keys_status = {
        "DASHSCOPE_API_KEY (Qwen3-Max)": bool(QWEN3_MAX_CONFIG["api_key"]),
        "MINIMAX_API_KEY (MiniMax-M2.7)": bool(MINIMAX_M27_CONFIG["api_key"]),
        "DEEPSEEK_API_KEY (DeepSeek)": bool(DEEPSEEK_CONFIG["api_key"])
    }

    return keys_status


if __name__ == "__main__":
    # 测试配置
    print("=" * 60)
    print("大模型配置检查")
    print("=" * 60)

    status = check_api_keys()
    for key_name, is_configured in status.items():
        status_text = "✅ 已配置" if is_configured else "❌ 未配置"
        print(f"{key_name}: {status_text}")

    print("\n" + "=" * 60)
    print("默认模型配置")
    print("=" * 60)

    viz_config = get_model_config("visualization")
    print(f"可视化模型: {viz_config['model_name']}")
    print(f"Base URL: {viz_config['base_url']}")
    print(f"LiteLLM格式: {get_litellm_model_name(viz_config)}")
    
    report_config = get_model_config("report")
    print(f"\n报告生成模型: {report_config['model_name']}")
    print(f"Base URL: {report_config['base_url']}")
    print(f"LiteLLM格式: {get_litellm_model_name(report_config)}")