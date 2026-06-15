"""
对话问答路由（核心！）
实现完整的 RAG 问答 + 流式 SSE 输出。

数据流：
  用户问题 → Embedding → Qdrant 检索 → Claude 生成 → SSE 流式返回

SSE 事件类型：
  - sources: 检索到的来源文档块
  - token: 逐字生成的文本
  - conversation_id: 新建对话的 ID
  - done: 回答完成
  - error: 出错
"""

import json
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from app.models.schemas import QuestionRequest
from app.db import sqlite
from app.services import embedder, qdrant_svc, llm

router = APIRouter(prefix="/api/chat", tags=["对话问答"])


@router.post("/ask")
async def ask_question(body: QuestionRequest):
    """
    RAG 问答（流式 SSE）。

    前端用法：
        const eventSource = new EventSource('/api/chat/ask', { method: 'POST', body: ... })
        但 SSE 不支持 POST，所以用 fetch + ReadableStream 读 SSE

    实际前端用 fetch：
        const response = await fetch('/api/chat/ask', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question, kb_id, conversation_id })
        })
        // 逐行读取 response.body
    """
    # --- 1. 获取或创建对话 ---
    conversation_id = body.conversation_id
    if not conversation_id:
        conversation_id = sqlite.create_conversation(body.kb_id)
    else:
        conv = sqlite.get_conversation(conversation_id)
        if not conv:
            raise HTTPException(status_code=404, detail="对话不存在")

    # --- 2. 向量化用户问题 ---
    question_vector = await embedder.embed_text(body.question)

    # --- 3. 在 Qdrant 中检索相关文档块 ---
    sources = await qdrant_svc.search_chunks(
        kb_id=body.kb_id,
        query_vector=question_vector,
        top_k=body.top_k,
    )

    # --- 4. 构建上下文 ---
    if sources:
        context_parts = []
        for i, s in enumerate(sources, 1):
            context_parts.append(f"[来源{i}] 文件: {s['filename']}\n{s['text']}")
        context = "\n\n---\n\n".join(context_parts)
    else:
        context = "（知识库中暂无相关内容）"

    # --- 5. 获取历史对话 ---
    history = sqlite.list_messages(conversation_id)
    history_for_llm = [
        {"role": msg["role"], "content": msg["content"]}
        for msg in history[-10:]  # 最近10轮
    ]

    # --- 6. 保存用户消息 ---
    sqlite.save_message(conversation_id, "user", body.question)

    # --- 7. 自动生成对话标题（仅首次消息时）---
    conv = sqlite.get_conversation(conversation_id)
    if conv and conv.get("title") in ("新对话", ""):
        title = await llm.generate_conversation_title(body.question)
        sqlite.update_conversation_title(conversation_id, title)

    # --- 8. 流式返回 ---
    async def event_stream():
        full_answer = ""

        try:
            # 先发来源引用
            sources_data = [
                {
                    "chunk_id": s["chunk_id"],
                    "filename": s["filename"],
                    "text": s["text"][:200],  # 前端只展示摘要，完整内容按需加载
                    "score": s["score"],
                }
                for s in sources
            ]
            yield f"event: sources\ndata: {json.dumps(sources_data, ensure_ascii=False)}\n\n"

            # 发对话 ID
            yield f"event: conversation_id\ndata: {json.dumps({'conversation_id': conversation_id})}\n\n"

            # 流式发送答案 token
            async for token in llm.stream_answer(
                question=body.question,
                context=context,
                history=history_for_llm,
            ):
                full_answer += token
                yield f"event: token\ndata: {json.dumps({'text': token}, ensure_ascii=False)}\n\n"

            # 保存完整回答
            sources_for_db = [
                {"filename": s["filename"], "text": s["text"][:300], "score": s["score"]}
                for s in sources
            ]
            sqlite.save_message(conversation_id, "assistant", full_answer, sources_for_db)

            # 完成信号
            yield f"event: done\ndata: {json.dumps({'status': 'complete'})}\n\n"

        except Exception as e:
            yield f"event: error\ndata: {json.dumps({'detail': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 禁止 nginx 缓冲
        },
    )


# ============================================================
# 对话管理接口
# ============================================================

@router.get("/conversations/{kb_id}")
async def list_conversations(kb_id: int):
    """获取知识库下的所有对话"""
    convs = sqlite.list_conversations(kb_id)
    return [
        {
            "id": c["id"],
            "kb_id": c["kb_id"],
            "title": c["title"],
            "created_at": c["created_at"],
            "updated_at": c["updated_at"],
        }
        for c in convs
    ]


@router.get("/messages/{conversation_id}")
async def get_messages(conversation_id: int):
    """获取对话的消息历史"""
    msgs = sqlite.list_messages(conversation_id)
    return [
        {
            "id": m["id"],
            "role": m["role"],
            "content": m["content"],
            "sources": json.loads(m["sources"]) if m["sources"] else None,
            "created_at": m["created_at"],
        }
        for m in msgs
    ]


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: int):
    """删除对话"""
    sqlite.delete_conversation(conversation_id)
