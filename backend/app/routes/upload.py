"""
文件上传路由
完整的文档入库流水线：
  上传 → 保存 → 解析 → 分块 → 向量化 → 存入 Qdrant → 更新 SQLite
"""

import json
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, BackgroundTasks
from app.models.schemas import DocumentResponse
from app.db import sqlite
from app.services import parser, chunker, embedder, qdrant_svc
from app.config import settings

router = APIRouter(prefix="/api/documents", tags=["文档管理"])


@router.post("/upload", response_model=DocumentResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    kb_id: int = Form(...),
    background_tasks: BackgroundTasks = None,  # 暂未使用，为异步处理预留
):
    """
    上传文档到指定知识库。

    流程：
    1. 校验文件类型和大小
    2. 保存到本地
    3. 解析文档内容
    4. 文本分块
    5. 向量化
    6. 存入 Qdrant
    7. 更新文档状态为 ready
    """
    # --- 校验 ---
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名不能为空")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in (".pdf", ".docx", ".md", ".markdown", ".txt"):
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式: {suffix}，支持 PDF/Word/Markdown/TXT",
        )

    file_bytes = await file.read()
    file_size = len(file_bytes)

    if file_size > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail=f"文件大小超过限制 ({settings.MAX_UPLOAD_SIZE_MB}MB)",
        )

    # --- 保存文件到本地 ---
    file_path = Path(settings.UPLOAD_DIR) / f"kb_{kb_id}_{file.filename}"
    file_path.write_bytes(file_bytes)

    # --- 在 SQLite 中创建文档记录（状态=processing）---
    doc_id = sqlite.create_document(
        kb_id=kb_id,
        filename=file.filename,
        file_type=suffix.lstrip("."),
        file_size=file_size,
    )

    # --- 解析 → 分块 → 向量化 → 入库 ---
    try:
        # 1. 解析文档为纯文本
        text = await parser.parse_document(file_bytes, file.filename)

        if not text or len(text.strip()) < 10:
            raise ValueError("文档内容过短或无法解析，请检查文件")

        # 2. 文本分块
        chunks = chunker.chunk_text(text)

        if not chunks:
            raise ValueError("文档分块失败，文本内容不足一块")

        # 3. 向量化
        vectors = await embedder.embed_texts(chunks)

        # 4. 向量 + 文本块 → Qdrant
        qdrant_svc.upsert_chunks(
            kb_id=kb_id,
            doc_id=doc_id,
            filename=file.filename,
            chunks=chunks,
            vectors=vectors,
        )

        # 5. 更新文档状态为 ready
        sqlite.update_document_status(doc_id, "ready", len(chunks))

    except Exception as e:
        # 处理失败时标记为 error
        sqlite.update_document_status(doc_id, "error", 0)
        raise HTTPException(status_code=500, detail=f"文档处理失败: {str(e)}")

    return DocumentResponse(
        id=doc_id,
        kb_id=kb_id,
        filename=file.filename,
        file_type=suffix.lstrip("."),
        file_size=file_size,
        chunk_count=len(chunks) if 'chunks' in dir() else 0,
        status="ready",
        created_at="刚刚",
    )


@router.get("/list/{kb_id}", response_model=list[DocumentResponse])
async def list_documents(kb_id: int):
    """获取知识库下的所有文档"""
    docs = sqlite.list_documents(kb_id)
    return [
        DocumentResponse(
            id=d["id"],
            kb_id=d["kb_id"],
            filename=d["filename"],
            file_type=d["file_type"],
            file_size=d["file_size"],
            chunk_count=d["chunk_count"],
            status=d["status"],
            created_at=d["created_at"],
        )
        for d in docs
    ]


@router.delete("/{doc_id}", status_code=204)
async def delete_document(doc_id: int, kb_id: int):
    """删除文档及其向量数据"""
    sqlite.delete_document(doc_id)
    qdrant_svc.delete_document_chunks(kb_id, doc_id)
