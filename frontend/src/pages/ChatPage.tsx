import { useState, useEffect, useRef } from "react";
import * as api from "../api/client";
import type { KnowledgeBase, Document, Conversation, Message, SourceChunk } from "../types";

// ============================================================
// ChatPage — 主页面，包含所有功能
// ============================================================
export default function ChatPage() {
  // 知识库
  const [kbs, setKbs] = useState<KnowledgeBase[]>([]);
  const [selectedKb, setSelectedKb] = useState<KnowledgeBase | null>(null);

  // 对话
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConv, setActiveConv] = useState<Conversation | null>(null);

  // 消息
  const [messages, setMessages] = useState<Message[]>([]);
  const [streaming, setStreaming] = useState("");     // 正在流式输出的文字
  const [sources, setSources] = useState<SourceChunk[]>([]);
  const [loading, setLoading] = useState(false);

  // 文档
  const [documents, setDocuments] = useState<Document[]>([]);

  // 输入
  const [input, setInput] = useState("");
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // ============================================================
  // 初始化：加载知识库列表
  // ============================================================
  useEffect(() => {
    api.listKBs().then(setKbs).catch(console.error);
  }, []);

  // 选中知识库后加载对话和文档
  useEffect(() => {
    if (!selectedKb) return;
    api.listConversations(selectedKb.id).then(setConversations).catch(console.error);
    api.listDocuments(selectedKb.id).then(setDocuments).catch(console.error);
    setActiveConv(null);
    setMessages([]);
  }, [selectedKb]);

  // 选中对话后加载消息
  useEffect(() => {
    if (!activeConv) return;
    api.getMessages(activeConv.id).then(setMessages).catch(console.error);
    setStreaming("");
    setSources([]);
  }, [activeConv]);

  // 自动滚动到底部
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streaming]);

  // ============================================================
  // 发送问题
  // ============================================================
  async function handleSend() {
    if (!input.trim() || !selectedKb || loading) return;

    const question = input.trim();
    setInput("");
    setLoading(true);
    setStreaming("");
    setSources([]);

    // 乐观更新：立即显示用户消息
    const userMsg: Message = {
      id: Date.now(),
      conversation_id: activeConv?.id || 0,
      role: "user",
      content: question,
      sources: null,
      created_at: "刚刚",
    };
    setMessages((prev) => [...prev, userMsg]);

    let fullAnswer = "";

    await api.askQuestion(question, selectedKb.id, activeConv?.id || null, 5, {
      onSources(s) {
        setSources(s);
      },
      onToken(text) {
        fullAnswer += text;
        setStreaming(fullAnswer);
      },
      onConversationId(convId) {
        // 新对话创建后更新状态
        setActiveConv({ id: convId, kb_id: selectedKb!.id, title: question.slice(0, 20), created_at: "", updated_at: "" } as Conversation);
        // 刷新对话列表
        api.listConversations(selectedKb!.id).then(setConversations);
      },
      onDone() {
        // 完成：把流式内容转为正式消息
        const assistantMsg: Message = {
          id: Date.now() + 1,
          conversation_id: activeConv?.id || 0,
          role: "assistant",
          content: fullAnswer,
          sources: sources.map((s) => ({ filename: s.filename, text: s.text, score: s.score })),
          created_at: "刚刚",
        };
        setMessages((prev) => [...prev, assistantMsg]);
        setStreaming("");
        setLoading(false);
      },
      onError(err) {
        setStreaming(`[错误] ${err}`);
        setLoading(false);
      },
    });
  }

  // ============================================================
  // 处理回车发送
  // ============================================================
  function handleKeyDown(e: React.KeyboardEvent) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  // ============================================================
  // 文件上传
  // ============================================================
  async function handleUpload(file: File) {
    if (!selectedKb) return alert("请先选择一个知识库");
    try {
      await api.uploadDocument(selectedKb.id, file);
      // 刷新文档列表
      const docs = await api.listDocuments(selectedKb.id);
      setDocuments(docs);
    } catch (err: any) {
      alert("上传失败: " + err.message);
    }
  }

  // ============================================================
  // 渲染
  // ============================================================
  return (
    <div className="app-layout">
      {/* ---- 左侧边栏 ---- */}
      <aside className="sidebar">
        <div className="sidebar-header">
          <h2>📚 RAG 知识库</h2>
        </div>

        {/* 知识库选择 */}
        <section className="sidebar-section">
          <h3>知识库</h3>
          <KbCreator onCreated={(kb) => { setKbs((prev) => [kb, ...prev]); setSelectedKb(kb); }} />
          <div className="kb-list">
            {kbs.map((kb) => (
              <div
                key={kb.id}
                className={`kb-item ${selectedKb?.id === kb.id ? "active" : ""}`}
                onClick={() => setSelectedKb(kb)}
              >
                <span>{kb.name}</span>
                <span className="badge">{kb.document_count}</span>
              </div>
            ))}
          </div>
        </section>

        {/* 对话列表 */}
        {selectedKb && (
          <section className="sidebar-section">
            <h3>对话</h3>
            <button
              className="btn btn-new"
              onClick={() => { setActiveConv(null); setMessages([]); }}
            >
              + 新对话
            </button>
            <div className="conv-list">
              {conversations.map((c) => (
                <div
                  key={c.id}
                  className={`conv-item ${activeConv?.id === c.id ? "active" : ""}`}
                  onClick={() => setActiveConv(c)}
                >
                  {c.title}
                </div>
              ))}
            </div>
          </section>
        )}

        {/* 文档管理 */}
        {selectedKb && (
          <section className="sidebar-section">
            <h3>文档 ({documents.length})</h3>
            <UploadZone onUpload={handleUpload} />
            <div className="doc-list">
              {documents.map((doc) => (
                <div key={doc.id} className="doc-item">
                  <span className={`doc-status ${doc.status}`} />
                  <span className="doc-name" title={doc.filename}>{doc.filename}</span>
                  <span className="doc-info">
                    {doc.status === "ready" ? `${doc.chunk_count}块` : doc.status}
                  </span>
                </div>
              ))}
            </div>
          </section>
        )}
      </aside>

      {/* ---- 右侧主对话区 ---- */}
      <main className="chat-area">
        {!selectedKb ? (
          <div className="chat-placeholder">
            <h1>📚 RAG 知识库问答系统</h1>
            <p>请先在左侧选择一个知识库，或创建一个新的知识库开始</p>
            <div className="feature-list">
              <div>📄 上传 PDF / Word / Markdown / TXT</div>
              <div>🔍 语义搜索文档内容</div>
              <div>💬 自然语言问答 + 流式输出</div>
              <div>📎 答案来源引用</div>
            </div>
          </div>
        ) : (
          <>
            {/* 消息区 */}
            <div className="messages-container">
              {messages.map((msg) => (
                <ChatBubble key={msg.id} message={msg} />
              ))}
              {/* 流式输出中的消息 */}
              {streaming && (
                <ChatBubble
                  message={{
                    id: 0,
                    conversation_id: 0,
                    role: "assistant",
                    content: streaming,
                    sources: sources.map((s) => ({ filename: s.filename, text: s.text, score: s.score })),
                    created_at: "",
                  }}
                />
              )}
              <div ref={messagesEndRef} />
            </div>

            {/* 来源引用 */}
            {sources.length > 0 && (
              <div className="sources-bar">
                <h4>📎 参考来源</h4>
                <div className="sources-list">
                  {sources.map((s, i) => (
                    <SourceCard key={i} source={s} index={i} />
                  ))}
                </div>
              </div>
            )}

            {/* 输入区 */}
            <div className="input-area">
              <textarea
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="输入问题，按 Enter 发送（Shift+Enter 换行）..."
                rows={2}
                disabled={loading}
              />
              <button onClick={handleSend} disabled={loading || !input.trim()} className="btn-send">
                {loading ? "⏳" : "➤"}
              </button>
            </div>
          </>
        )}
      </main>
    </div>
  );
}

// ============================================================
// 子组件
// ============================================================

/** 知识库创建 */
function KbCreator({ onCreated }: { onCreated: (kb: KnowledgeBase) => void }) {
  const [name, setName] = useState("");
  async function create() {
    if (!name.trim()) return;
    const kb = await api.createKB(name.trim(), "");
    setName("");
    onCreated(kb);
  }
  return (
    <div className="kb-creator">
      <input
        value={name}
        onChange={(e) => setName(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && create()}
        placeholder="知识库名称..."
      />
      <button onClick={create}>+</button>
    </div>
  );
}

/** 文件上传区域 */
function UploadZone({ onUpload }: { onUpload: (file: File) => void }) {
  const [dragging, setDragging] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  function handleDrop(e: React.DragEvent) {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) onUpload(file);
  }

  return (
    <div
      className={`upload-zone ${dragging ? "dragging" : ""}`}
      onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      onClick={() => fileRef.current?.click()}
    >
      <span>📤 拖拽文件到此处上传</span>
      <input ref={fileRef} type="file" hidden
        accept=".pdf,.docx,.md,.markdown,.txt"
        onChange={(e) => { const f = e.target.files?.[0]; if (f) onUpload(f); }}
      />
    </div>
  );
}

/** 聊天气泡 */
function ChatBubble({ message }: { message: Message }) {
  const isUser = message.role === "user";
  return (
    <div className={`chat-bubble ${isUser ? "user" : "assistant"}`}>
      <div className="bubble-avatar">{isUser ? "👤" : "🤖"}</div>
      <div className="bubble-content">
        <div className="bubble-text">{message.content}</div>
        {message.sources && message.sources.length > 0 && (
          <div className="bubble-sources">
            {message.sources.map((s, i) => (
              <span key={i} className="source-tag" title={s.text}>
                📄 {s.filename}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

/** 来源卡片 */
function SourceCard({ source, index }: { source: SourceChunk; index: number }) {
  return (
    <div className="source-card">
      <div className="source-header">
        <span className="source-index">来源 {index + 1}</span>
        <span className="source-filename">📄 {source.filename}</span>
        <span className="source-score">相似度: {(source.score * 100).toFixed(0)}%</span>
      </div>
      <div className="source-text">{source.text}</div>
    </div>
  );
}
