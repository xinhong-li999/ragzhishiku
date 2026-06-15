"""
LLM 服务模块
支持 OpenAI 兼容接口（DeepSeek / OpenAI / 硅基流动 等），流式输出。

原理：用 httpx 发 HTTP POST，读 SSE 流，逐个 token yield 出去。
所有 OpenAI 兼容 API 都支持 /v1/chat/completions，所以一套代码通用。
"""

from typing import AsyncGenerator
import httpx
from app.config import settings


async def stream_answer(
    question: str,
    context: str,
    history: list[dict] | None = None,
) -> AsyncGenerator[str, None]:
    """
    流式生成答案（OpenAI 兼容接口）。

    Yields:
        每次一小段文本，前端收到立刻显示。
    """
    # 构建消息
    messages = [
        {
            "role": "system",
            "content": (
                "你是一个基于知识库的智能问答助手。"
                "请仅根据下面提供的【参考资料】回答问题。"
                "如果参考资料中没有相关信息，请明确告诉用户'该资料中未找到相关信息'，不要编造。"
                "回答时尽量引用参考资料中的具体内容，并在末尾标注来源文件名。"
                "回答要简洁清晰，用中文。"
            ),
        }
    ]

    if history:
        for msg in history[-10:]:
            messages.append({"role": msg["role"], "content": msg["content"]})

    messages.append({
        "role": "user",
        "content": f"【参考资料】\n{context}\n\n【用户问题】\n{question}\n\n请回答：",
    })

    # 流式请求
    headers = {
        "Authorization": f"Bearer {settings.LLM_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": settings.LLM_MODEL,
        "messages": messages,
        "max_tokens": settings.LLM_MAX_TOKENS,
        "temperature": settings.LLM_TEMPERATURE,
        "stream": True,
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST",
                f"{settings.LLM_BASE_URL}/chat/completions",
                headers=headers,
                json=payload,
            ) as response:
                if response.status_code != 200:
                    body = await response.aread()
                    yield f"\n\n[错误: API返回{response.status_code} - {body.decode()[:200]}]"
                    return

                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data = line[6:]
                        if data == "[DONE]":
                            break
                        try:
                            import json
                            chunk = json.loads(data)
                            delta = chunk.get("choices", [{}])[0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                yield content
                        except Exception:
                            continue

    except httpx.ConnectError:
        yield f"\n\n[错误: 无法连接到 {settings.LLM_BASE_URL}]"
    except Exception as e:
        yield f"\n\n[错误: {str(e)}]"


async def generate_answer_sync(
    question: str,
    context: str,
    history: list[dict] | None = None,
) -> str:
    """非流式备用"""
    result = []
    async for chunk in stream_answer(question, context, history):
        result.append(chunk)
    return "".join(result)


async def generate_conversation_title(first_question: str) -> str:
    """生成对话标题"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{settings.LLM_BASE_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.LLM_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.LLM_MODEL,
                    "messages": [
                        {
                            "role": "system",
                            "content": "你是一个标题生成器。根据用户的第一个问题，生成一个简短的对话标题（不超过15个字）。只返回标题本身，不要其他内容。",
                        },
                        {"role": "user", "content": first_question},
                    ],
                    "max_tokens": 20,
                    "temperature": 0.5,
                },
            )
            if response.status_code == 200:
                data = response.json()
                title = data["choices"][0]["message"]["content"].strip()
                return title[:30]
    except Exception:
        pass
    return first_question[:20] + ("..." if len(first_question) > 20 else "")
