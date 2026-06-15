"""
知识库管理路由
- 创建知识库
- 列出所有知识库
- 删除知识库（同时清理 Qdrant 和文件）
"""

from fastapi import APIRouter, HTTPException
from app.models.schemas import KnowledgeBaseCreate, KnowledgeBaseResponse
from app.db import sqlite
from app.services import qdrant_svc

router = APIRouter(prefix="/api/knowledge-bases", tags=["知识库管理"])


@router.post("", response_model=KnowledgeBaseResponse, status_code=201)
async def create_knowledge_base(body: KnowledgeBaseCreate):
    """创建新知识库"""
    try:
        kb = sqlite.create_kb(name=body.name, description=body.description)
        return KnowledgeBaseResponse(
            id=kb["id"],
            name=kb["name"],
            description=kb["description"],
            document_count=0,
            created_at=kb["created_at"],
        )
    except Exception as e:
        if "UNIQUE" in str(e):
            raise HTTPException(status_code=409, detail="知识库名称已存在")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("", response_model=list[KnowledgeBaseResponse])
async def list_knowledge_bases():
    """获取所有知识库"""
    kbs = sqlite.list_kbs()
    return [
        KnowledgeBaseResponse(
            id=kb["id"],
            name=kb["name"],
            description=kb.get("description", ""),
            document_count=kb.get("document_count", 0),
            created_at=kb["created_at"],
        )
        for kb in kbs
    ]


@router.delete("/{kb_id}", status_code=204)
async def delete_knowledge_base(kb_id: int):
    """删除知识库及其所有文档"""
    # 1. 删 Qdrant 向量数据
    qdrant_svc.delete_kb_collection(kb_id)
    # 2. 删 SQLite 元数据（级联删除文档、对话、消息）
    sqlite.delete_kb(kb_id)
