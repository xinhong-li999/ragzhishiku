"""
SQLite 数据库模块
管理知识库、文档、对话、消息的元数据（不存向量，向量存 Qdrant）。

使用原生 sqlite3，零依赖。
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path
from app.config import settings

DB_PATH = Path(settings.SQLITE_PATH)


def get_connection() -> sqlite3.Connection:
    """获取数据库连接。每次调用返回新连接，用完后要关闭。"""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row  # 让查询结果可以按列名访问
    conn.execute("PRAGMA journal_mode=WAL")       # 写不阻塞读
    conn.execute("PRAGMA foreign_keys=ON")         # 开启外键约束
    return conn


# ============================================================
# 初始化建表（首次运行时自动调用）
# ============================================================
def init_db():
    """创建所有表。幂等操作（IF NOT EXISTS），重复执行安全。"""
    conn = get_connection()
    cursor = conn.cursor()

    # 知识库表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS knowledge_bases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            description TEXT DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        )
    """)

    # 文档表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kb_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            file_type TEXT NOT NULL,
            file_size INTEGER NOT NULL DEFAULT 0,
            chunk_count INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'processing',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (kb_id) REFERENCES knowledge_bases(id) ON DELETE CASCADE
        )
    """)

    # 对话表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kb_id INTEGER NOT NULL,
            title TEXT DEFAULT '新对话',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (kb_id) REFERENCES knowledge_bases(id) ON DELETE CASCADE
        )
    """)

    # 消息表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
            content TEXT NOT NULL,
            sources TEXT DEFAULT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
        )
    """)

    conn.commit()
    conn.close()


# ============================================================
# 知识库 CRUD
# ============================================================
def create_kb(name: str, description: str = "") -> dict:
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO knowledge_bases (name, description) VALUES (?, ?)",
        (name, description)
    )
    conn.commit()
    kb_id = cur.lastrowid
    row = conn.execute("SELECT * FROM knowledge_bases WHERE id=?", (kb_id,)).fetchone()
    conn.close()
    return dict(row)


def list_kbs() -> list[dict]:
    conn = get_connection()
    rows = conn.execute("""
        SELECT k.*, COUNT(d.id) as document_count
        FROM knowledge_bases k
        LEFT JOIN documents d ON k.id = d.kb_id
        GROUP BY k.id
        ORDER BY k.created_at DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def delete_kb(kb_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM knowledge_bases WHERE id=?", (kb_id,))
    conn.commit()
    conn.close()


# ============================================================
# 文档 CRUD
# ============================================================
def create_document(kb_id: int, filename: str, file_type: str, file_size: int) -> int:
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO documents (kb_id, filename, file_type, file_size) VALUES (?, ?, ?, ?)",
        (kb_id, filename, file_type, file_size)
    )
    conn.commit()
    doc_id = cur.lastrowid
    conn.close()
    return doc_id


def update_document_status(doc_id: int, status: str, chunk_count: int = 0):
    conn = get_connection()
    conn.execute(
        "UPDATE documents SET status=?, chunk_count=? WHERE id=?",
        (status, chunk_count, doc_id)
    )
    conn.commit()
    conn.close()


def list_documents(kb_id: int) -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM documents WHERE kb_id=? ORDER BY created_at DESC", (kb_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def delete_document(doc_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))
    conn.commit()
    conn.close()


# ============================================================
# 对话 CRUD
# ============================================================
def create_conversation(kb_id: int, title: str = "新对话") -> int:
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO conversations (kb_id, title) VALUES (?, ?)",
        (kb_id, title)
    )
    conn.commit()
    conv_id = cur.lastrowid
    conn.close()
    return conv_id


def list_conversations(kb_id: int) -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM conversations WHERE kb_id=? ORDER BY updated_at DESC", (kb_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_conversation(conv_id: int) -> dict | None:
    conn = get_connection()
    row = conn.execute("SELECT * FROM conversations WHERE id=?", (conv_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def update_conversation_title(conv_id: int, title: str):
    conn = get_connection()
    conn.execute(
        "UPDATE conversations SET title=?, updated_at=datetime('now','localtime') WHERE id=?",
        (title, conv_id)
    )
    conn.commit()
    conn.close()


# ============================================================
# 消息 CRUD
# ============================================================
def save_message(conversation_id: int, role: str, content: str, sources: list | None = None):
    conn = get_connection()
    sources_json = json.dumps(sources, ensure_ascii=False) if sources else None
    conn.execute(
        "INSERT INTO messages (conversation_id, role, content, sources) VALUES (?, ?, ?, ?)",
        (conversation_id, role, content, sources_json)
    )
    # 更新对话的更新时间
    conn.execute(
        "UPDATE conversations SET updated_at=datetime('now','localtime') WHERE id=?",
        (conversation_id,)
    )
    conn.commit()
    conn.close()


def list_messages(conversation_id: int) -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM messages WHERE conversation_id=? ORDER BY id ASC", (conversation_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def delete_conversation(conv_id: int):
    """删除对话及其所有消息"""
    conn = get_connection()
    conn.execute("DELETE FROM conversations WHERE id=?", (conv_id,))
    conn.commit()
    conn.close()
