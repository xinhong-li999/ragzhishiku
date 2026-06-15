"""
配置管理模块
读取 .env 文件中的环境变量，提供全局配置。
用 pydantic-settings 做类型校验，避免 KeyError。

如何使用：
    from app.config import settings
    api_key = settings.ANTHROPIC_API_KEY
"""

import os
from pathlib import Path

# 自动加载 .env 文件
try:
    from dotenv import load_dotenv
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)
        print(f"[config] Loaded: {env_path}")
except ImportError:
    pass  # python-dotenv 未安装则跳过，用系统环境变量

# ============================================================
# 项目根目录（backend/）
# ============================================================
BASE_DIR = Path(__file__).resolve().parent.parent


# ============================================================
# 配置类（不使用 pydantic-settings 以保持依赖轻量）
# ============================================================
class Settings:
    """全局配置，从环境变量读取，有默认值则用默认值"""

    # --- 项目 ---
    PROJECT_NAME: str = "RAG Knowledge Base"
    VERSION: str = "1.0.0"
    DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"

    # --- LLM（OpenAI 兼容接口：DeepSeek / OpenAI / 硅基流动 等）---
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
    LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "deepseek-chat")
    LLM_MAX_TOKENS: int = int(os.getenv("LLM_MAX_TOKENS", "2048"))
    LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.3"))

    # --- Embedding (OpenAI 兼容接口) ---
    EMBEDDING_API_KEY: str = os.getenv("EMBEDDING_API_KEY", "")
    EMBEDDING_BASE_URL: str = os.getenv("EMBEDDING_BASE_URL", "https://api.openai.com/v1")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    EMBEDDING_DIM: int = int(os.getenv("EMBEDDING_DIM", "1536"))

    # --- Qdrant ---
    QDRANT_URL: str = os.getenv("QDRANT_URL", "http://localhost:6333")
    QDRANT_COLLECTION: str = os.getenv("QDRANT_COLLECTION", "rag_documents")

    # --- SQLite ---
    SQLITE_PATH: str = os.getenv("SQLITE_PATH", str(BASE_DIR / "data" / "rag.db"))

    # --- 分块 ---
    CHUNK_SIZE: int = int(os.getenv("CHUNK_SIZE", "800"))
    CHUNK_OVERLAP: int = int(os.getenv("CHUNK_OVERLAP", "100"))

    # --- 上传 ---
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", str(BASE_DIR / "data" / "uploads"))
    MAX_UPLOAD_SIZE_MB: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "20"))


# 单例
settings = Settings()

# 确保数据目录存在
os.makedirs(Path(settings.SQLITE_PATH).parent, exist_ok=True)
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
