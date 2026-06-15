"""
Qdrant 向量数据库服务
负责向量数据的存储、检索和删除。

Qdrant 数据结构：
- Collection（集合）= 一个知识库的向量空间
- Point（点）= 一条向量记录，带 payload（元数据）
"""

import uuid
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue,
)
from app.config import settings

# 全局客户端（单例，复用以防重连）
_client: QdrantClient | None = None


def get_client() -> QdrantClient:
    """获取 Qdrant 客户端"""
    global _client
    if _client is None:
        _client = QdrantClient(url=settings.QDRANT_URL)
    return _client


def ensure_collection(kb_id: int):
    """
    确保知识库对应的 Collection 存在。
    不存在则创建，存在则跳过（幂等）。
    """
    client = get_client()
    collection_name = _collection_name(kb_id)

    if not client.collection_exists(collection_name):
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(
                size=settings.EMBEDDING_DIM,
                distance=Distance.COSINE,  # 余弦相似度，最常用
            ),
        )


def upsert_chunks(
    kb_id: int,
    doc_id: int,
    filename: str,
    chunks: list[str],
    vectors: list[list[float]],
):
    """
    将文档块和对应的向量存入 Qdrant。

    Args:
        kb_id: 知识库ID
        doc_id: 文档ID
        filename: 文件名
        chunks: 文本块列表
        vectors: 向量列表（与 chunks 一一对应）
    """
    if not chunks:
        return

    client = get_client()
    collection_name = _collection_name(kb_id)
    ensure_collection(kb_id)

    points = []
    for i, (chunk, vector) in enumerate(zip(chunks, vectors)):
        points.append(PointStruct(
            id=str(uuid.uuid4()),                # 每个块一个唯一ID
            vector=vector,
            payload={
                "doc_id": doc_id,
                "kb_id": kb_id,
                "filename": filename,
                "text": chunk,
                "chunk_index": i,
            },
        ))

    # 分批插入，每批 100 个
    batch_size = 100
    for i in range(0, len(points), batch_size):
        batch = points[i:i + batch_size]
        client.upsert(collection_name=collection_name, points=batch)


async def search_chunks(
    kb_id: int,
    query_vector: list[float],
    top_k: int = 5,
) -> list[dict]:
    """
    在知识库中搜索与 query_vector 最相似的 top_k 个文档块。

    Returns:
        [
            {
                "chunk_id": "...",
                "text": "...",
                "filename": "...",
                "doc_id": 1,
                "score": 0.95,
            },
            ...
        ]
    """
    client = get_client()
    collection_name = _collection_name(kb_id)

    if not client.collection_exists(collection_name):
        return []

    results = client.query_points(
        collection_name=collection_name,
        query=query_vector,
        limit=top_k,
        with_payload=True,
    )

    return [
        {
            "chunk_id": r.id,
            "text": r.payload.get("text", ""),
            "filename": r.payload.get("filename", ""),
            "doc_id": r.payload.get("doc_id"),
            "score": round(r.score, 4),
            "chunk_index": r.payload.get("chunk_index"),
        }
        for r in results.points
    ]


def delete_document_chunks(kb_id: int, doc_id: int):
    """删除指定文档的所有向量块"""
    client = get_client()
    collection_name = _collection_name(kb_id)

    if not client.collection_exists(collection_name):
        return

    client.delete(
        collection_name=collection_name,
        points_selector=Filter(
            must=[FieldCondition(key="doc_id", match=MatchValue(value=doc_id))]
        ),
    )


def delete_kb_collection(kb_id: int):
    """删除整个知识库的 Collection"""
    client = get_client()
    collection_name = _collection_name(kb_id)

    if client.collection_exists(collection_name):
        client.delete_collection(collection_name)


# ============================================================
# 工具函数
# ============================================================
def _collection_name(kb_id: int) -> str:
    """每个知识库一个独立的 Collection"""
    return f"{settings.QDRANT_COLLECTION}_kb_{kb_id}"
