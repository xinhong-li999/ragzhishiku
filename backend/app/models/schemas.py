"""
Pydantic 数据模型
定义所有 API 的请求体和响应体结构。
前端看这个文件就知道怎么和后端交互。
"""

from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


# ============================================================
# 知识库
# ============================================================
class KnowledgeBaseCreate(BaseModel):
    """创建知识库的请求"""
    name: str = Field(..., min_length=1, max_length=100, description="知识库名称")
    description: str = Field(default="", max_length=500, description="描述")


class KnowledgeBaseResponse(BaseModel):
    """知识库信息（返回给前端）"""
    id: int
    name: str
    description: str
    document_count: int = 0
    created_at: str


# ============================================================
# 文档
# ============================================================
class DocumentResponse(BaseModel):
    """文档信息"""
    id: int
    kb_id: int
    filename: str
    file_type: str           # pdf / docx / md / txt
    file_size: int            # 字节
    chunk_count: int          # 分了多少块
    status: str               # processing / ready / error
    created_at: str


# ============================================================
# 对话
# ============================================================
class ConversationCreate(BaseModel):
    """创建对话"""
    kb_id: int = Field(..., description="所属知识库ID")
    title: str = Field(default="新对话", max_length=200)


class ConversationResponse(BaseModel):
    """对话信息"""
    id: int
    kb_id: int
    title: str
    created_at: str
    updated_at: str


# ============================================================
# 消息
# ============================================================
class MessageResponse(BaseModel):
    """历史消息"""
    id: int
    conversation_id: int
    role: str                # user / assistant
    content: str
    sources: Optional[str] = None   # JSON 格式的来源引用列表
    created_at: str


# ============================================================
# 问答
# ============================================================
class QuestionRequest(BaseModel):
    """发送问题的请求体"""
    question: str = Field(..., min_length=1, max_length=5000, description="用户问题")
    kb_id: int = Field(..., description="要查询的知识库ID")
    conversation_id: Optional[int] = Field(default=None, description="对话ID（可选，不传则新建）")
    top_k: int = Field(default=5, ge=1, le=20, description="检索多少相关文档块")


class SourceChunk(BaseModel):
    """答案引用的来源块"""
    chunk_id: str          # Qdrant 中的 point id
    text: str              # 文档片段内容
    filename: str          # 来源文件名
    score: float           # 相似度得分


class QuestionResponse(BaseModel):
    """非流式回答（备用）"""
    answer: str
    sources: list[SourceChunk]
    conversation_id: int


# ============================================================
# 通用
# ============================================================
class ErrorResponse(BaseModel):
    """错误响应"""
    detail: str
