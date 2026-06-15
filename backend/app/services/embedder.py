"""
Embedding 向量化模块
将文本转成向量，用于向量数据库语义搜索。

支持：
1. OpenAI / DeepSeek 兼容的 Embedding API（首选）
2. 本地关键词向量（API 不可用时的自动回退）
"""

import hashlib
import httpx
from app.config import settings


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    批量文本转向量。先尝试 API，失败则用本地回退。

    Returns:
        向量列表，每个向量的维度 = settings.EMBEDDING_DIM
    """
    if not texts:
        return []

    # 尝试 API
    api_key = settings.EMBEDDING_API_KEY or settings.LLM_API_KEY
    if api_key and "sk-" in api_key:
        try:
            return await _api_embed(texts, api_key)
        except Exception as e:
            print(f"[embedder] API failed ({e}), falling back to local keyword vectors")

    # 回退：本地关键词向量
    print(f"[embedder] Using local keyword vectors ({len(texts)} texts)")
    return [_keyword_vector(t, settings.EMBEDDING_DIM) for t in texts]


async def embed_text(text: str) -> list[float]:
    results = await embed_texts([text])
    return results[0]


# ============================================================
# API Embedding
# ============================================================
async def _api_embed(texts: list[str], api_key: str) -> list[list[float]]:
    """调用 OpenAI 兼容 Embedding API"""
    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            f"{settings.EMBEDDING_BASE_URL}/embeddings",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.EMBEDDING_MODEL,
                "input": texts,
            },
        )
        response.raise_for_status()
        data = response.json()
        embeddings = sorted(data["data"], key=lambda x: x["index"])
        return [e["embedding"] for e in embeddings]


# ============================================================
# 本地关键词向量（回退方案）
# ============================================================
def _keyword_vector(text: str, dim: int = 1536) -> list[float]:
    """
    用字符 n-gram 生成伪向量。
    把文本切成 3-gram，hash 到固定维度。
    搜索效果 = 关键词匹配，不如语义搜索，但能让系统跑起来。
    """
    n = 3
    vec = [0.0] * dim
    for i in range(len(text) - n + 1):
        gram = text[i:i + n]
        idx = int(hashlib.md5(gram.encode()).hexdigest(), 16) % dim
        vec[idx] += 1.0
    # 归一化
    total = sum(v * v for v in vec) ** 0.5
    if total > 0:
        vec = [v / total for v in vec]
    return vec
