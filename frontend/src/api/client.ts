/**
 * 后端 API 调用封装
 */

const BASE = "/api";

// ============================================================
// 知识库
// ============================================================
export async function createKB(name: string, description: string) {
  const res = await fetch(`${BASE}/knowledge-bases`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, description }),
  });
  if (!res.ok) throw new Error((await res.json()).detail);
  return res.json();
}

export async function listKBs() {
  const res = await fetch(`${BASE}/knowledge-bases`);
  return res.json();
}

export async function deleteKB(id: number) {
  await fetch(`${BASE}/knowledge-bases/${id}`, { method: "DELETE" });
}

// ============================================================
// 文档
// ============================================================
export async function uploadDocument(kbId: number, file: File) {
  const form = new FormData();
  form.append("file", file);
  form.append("kb_id", String(kbId));
  const res = await fetch(`${BASE}/documents/upload`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) throw new Error((await res.json()).detail);
  return res.json();
}

export async function listDocuments(kbId: number) {
  const res = await fetch(`${BASE}/documents/list/${kbId}`);
  return res.json();
}

export async function deleteDocument(docId: number, kbId: number) {
  await fetch(`${BASE}/documents/${docId}?kb_id=${kbId}`, { method: "DELETE" });
}

// ============================================================
// 对话
// ============================================================
export async function listConversations(kbId: number) {
  const res = await fetch(`${BASE}/chat/conversations/${kbId}`);
  return res.json();
}

export async function getMessages(convId: number) {
  const res = await fetch(`${BASE}/chat/messages/${convId}`);
  return res.json();
}

export async function deleteConversation(convId: number) {
  await fetch(`${BASE}/chat/conversations/${convId}`, { method: "DELETE" });
}

// ============================================================
// 问答（流式 SSE）
// ============================================================
export type SSECallback = {
  onSources?: (sources: any[]) => void;
  onToken?: (text: string) => void;
  onConversationId?: (id: number) => void;
  onDone?: () => void;
  onError?: (err: string) => void;
};

export async function askQuestion(
  question: string,
  kbId: number,
  conversationId: number | null,
  topK: number = 5,
  callbacks: SSECallback,
) {
  const response = await fetch(`${BASE}/chat/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      kb_id: kbId,
      conversation_id: conversationId,
      top_k: topK,
    }),
  });

  if (!response.ok) {
    const err = await response.json();
    callbacks.onError?.(err.detail || "请求失败");
    return;
  }

  // 解析 SSE 流
  const reader = response.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || ""; // 保留不完整的最后一行

    let eventType = "";
    for (const line of lines) {
      if (line.startsWith("event: ")) {
        eventType = line.slice(7).trim();
      } else if (line.startsWith("data: ")) {
        const data = JSON.parse(line.slice(6));
        switch (eventType) {
          case "sources":
            callbacks.onSources?.(data);
            break;
          case "token":
            callbacks.onToken?.(data.text);
            break;
          case "conversation_id":
            callbacks.onConversationId?.(data.conversation_id);
            break;
          case "done":
            callbacks.onDone?.();
            break;
          case "error":
            callbacks.onError?.(data.detail);
            break;
        }
      }
    }
  }
}
