"""
文档解析模块
支持 PDF、Word(.docx)、Markdown、TXT 四种格式。
每种格式用对应的库解析，统一返回纯文本。
"""

import io
from pathlib import Path
from app.config import settings


async def parse_document(file_bytes: bytes, filename: str) -> str:
    """
    根据文件扩展名选择解析器，返回纯文本。

    Args:
        file_bytes: 文件的原始字节
        filename: 原始文件名（用于判断扩展名）

    Returns:
        纯文本字符串

    Raises:
        ValueError: 不支持的文件格式
    """
    suffix = Path(filename).suffix.lower()

    if suffix == ".pdf":
        return _parse_pdf(file_bytes)
    elif suffix == ".docx":
        return _parse_docx(file_bytes)
    elif suffix in (".md", ".markdown"):
        return _parse_markdown(file_bytes)
    elif suffix == ".txt":
        return _parse_txt(file_bytes)
    else:
        raise ValueError(f"不支持的文件格式: {suffix}，支持 PDF/Word/Markdown/TXT")


# ============================================================
# 各格式解析器
# ============================================================

def _parse_pdf(file_bytes: bytes) -> str:
    """PDF 解析：使用 PyMuPDF (fitz)"""
    import fitz  # pip install pymupdf
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    texts = []
    for page in doc:
        text = page.get_text()
        if text.strip():
            texts.append(text.strip())
    doc.close()
    return "\n\n".join(texts)


def _parse_docx(file_bytes: bytes) -> str:
    """Word 解析：使用 python-docx"""
    from docx import Document
    doc = Document(io.BytesIO(file_bytes))
    paragraphs = []
    for para in doc.paragraphs:
        if para.text.strip():
            paragraphs.append(para.text.strip())
    # 也提取表格中的文本
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                paragraphs.append(row_text)
    return "\n\n".join(paragraphs)


def _parse_markdown(file_bytes: bytes) -> str:
    """Markdown 解析：去掉 Markdown 语法标记，保留纯文本"""
    text = file_bytes.decode("utf-8")
    # 简单清洗：去掉 Markdown 符号但保留文字
    return _clean_markdown(text)


def _parse_txt(file_bytes: bytes) -> str:
    """TXT 解析：尝试 UTF-8，失败则回退到 GBK"""
    try:
        return file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return file_bytes.decode("gbk", errors="replace")


# ============================================================
# Markdown 清洗（保留文本结构，去掉格式化符号）
# ============================================================
import re

def _clean_markdown(text: str) -> str:
    """去掉 Markdown 标记符号，保留可读的纯文本"""
    # 去掉代码块
    text = re.sub(r'```[\s\S]*?```', '', text)
    # 去掉行内代码
    text = re.sub(r'`([^`]+)`', r'\1', text)
    # 去掉图片 ![](...)
    text = re.sub(r'!\[.*?\]\(.*?\)', '', text)
    # 链接 [text](url) → text
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    # 去掉标题标记 #
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    # 去掉粗体/斜体
    text = re.sub(r'\*{1,3}([^*]+)\*{1,3}', r'\1', text)
    # 去掉水平线
    text = re.sub(r'^[-*_]{3,}\s*$', '', text, flags=re.MULTILINE)
    # 去掉多余空行
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()
