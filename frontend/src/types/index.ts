/** 知识库 */
export interface KnowledgeBase {
  id: number;
  name: string;
  description: string;
  document_count: number;
  created_at: string;
}

/** 文档 */
export interface Document {
  id: number;
  kb_id: number;
  filename: string;
  file_type: string;
  file_size: number;
  chunk_count: number;
  status: string;
  created_at: string;
}

/** 对话 */
export interface Conversation {
  id: number;
  kb_id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

/** 消息 */
export interface Message {
  id: number;
  conversation_id: number;
  role: "user" | "assistant";
  content: string;
  sources: SourceRef[] | null;
  created_at: string;
}

/** 来源引用 */
export interface SourceRef {
  filename: string;
  text: string;
  score: number;
}

/** 检索到的文档块（来自 SSE）*/
export interface SourceChunk {
  chunk_id: string;
  filename: string;
  text: string;
  score: number;
}
