#!/usr/bin/env python3
"""知砚后端启动脚本 - 处理导入路径"""
import sys
import os

# 设置工作目录
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BACKEND_DIR)

# 优先加载项目 venv 依赖，确保 ChromaDB 等完整依赖可用
venv_site_packages = os.path.join(
    BACKEND_DIR,
    "venv",
    "lib",
    "python3.11",
    "site-packages",
)
if os.path.isdir(venv_site_packages) and venv_site_packages not in sys.path:
    sys.path.insert(0, venv_site_packages)

# 禁用 LiteLLM 在线模型价格表加载，避免首次请求等待 15-25 秒
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"

# 添加路径到 sys.path（只保留根目录，子目录通过包导入）
sys.path.insert(0, BACKEND_DIR)

print(f"工作目录: {BACKEND_DIR}")
print(f"Python 路径: {sys.path[:5]}...")

# 导入并运行主应用
try:
    # 先测试基础导入
    print("测试导入配置...")
    from config.config import DB_HOST, DB_PORT
    print(f"数据库: {DB_HOST}:{DB_PORT}")

    print("测试导入数据库模块...")
    from config.database import get_db, engine
    print("数据库模块导入成功")

    print("\n启动后端服务...")
    print("注意: main.py 中的导入路径可能需要手动调整")
    print("如果导入失败，需要修改 main.py 中的 import 语句")

    # 尝试导入 main
    import main
    print("main.py 导入成功！")

    # 启动 uvicorn 服务器
    import uvicorn
    print("启动 uvicorn 服务器 (端口 5001)...")
    uvicorn.run(main.app, host="0.0.0.0", port=5001, log_level="info")

except ImportError as e:
    print(f"\n❌ 导入错误: {e}")
    print("\n需要调整 main.py 中的导入路径。当前文件结构:")
    print("  config/config.py - 数据库和 API 配置")
    print("  config/database.py - SQLAlchemy 引擎")
    print("  models/models.py - ORM 模型")
    print("  models/schemas.py - Pydantic 模型")
    print("  services/xxx_service.py - 业务服务")
    print("  utils/xxx.py - 工具函数")
    print("\n请将 main.py 中的:")
    print("  'from database import ...' 改为 'from config.database import ...'")
    print("  'from models import ...' 改为 'from models.models import ...'")
    print("  'from schemas import ...' 改为 'from models.schemas import ...'")
except Exception as e:
    print(f"\n❌ 启动失败: {e}")
    import traceback
    traceback.print_exc()
