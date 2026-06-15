"""
FastAPI 应用入口
启动命令: uvicorn app.main:app --reload --port 8000
PyCharm: 右键 main.py → Run（自动处理路径）
"""

# ---- 兼容 PyCharm 直接运行：把 backend/ 加入 Python 路径 ----
if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.db.sqlite import init_db
from app.routes import kb, upload, chat


# ============================================================
# 应用生命周期
# ============================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用启动/关闭时的操作"""
    # 启动时：初始化数据库
    init_db()
    print(f"[OK] SQLite initialized: {settings.SQLITE_PATH}")
    print(f"[OK] {settings.PROJECT_NAME} v{settings.VERSION} started on http://127.0.0.1:8000")
    yield
    print("[OK] App shutdown")


# ============================================================
# 创建 FastAPI 实例
# ============================================================
app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="RAG 知识库问答系统 —— 上传文档，用自然语言提问，流式获取答案",
    lifespan=lifespan,
)

# CORS：允许前端跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",   # React dev server
        "http://localhost:5173",   # Vite dev server
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================
# 注册路由
# ============================================================
app.include_router(kb.router)
app.include_router(upload.router)
app.include_router(chat.router)


# ============================================================
# 根路径
# ============================================================
@app.get("/")
async def root():
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "docs": "/docs",          # FastAPI 自动生成的 Swagger UI
    }


@app.get("/health")
async def health_check():
    return {"status": "ok"}


# ============================================================
# PyCharm 直接运行入口：右键 main.py → Run
# ============================================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
