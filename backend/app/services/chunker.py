"""
文本分块模块
使用 LangChain 的 RecursiveCharacterTextSplitter，支持中文友好分块。

分块策略：
- 按段落优先切分（\n\n）
- 段落太大则按句子（。！？\n）
- 句子还大就按字符切
- 块之间有 overlap，避免语义截断
"""

from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.config import settings


# ============================================================
# 中文友好的分隔符层级
# ============================================================
CHINESE_SEPARATORS = [
    "\n\n",      # 第一优先级：段落
    "\n",        # 第二优先级：换行
    "。",        # 第三优先级：句号
    "！",        # 感叹号
    "？",        # 问号
    "；",        # 分号
    "，",        # 逗号
    ".",         # 英文句号
    "!",         # 英文感叹号
    "?",         # 英文问号
    ";",         # 英文分号
    " ",         # 空格
    "",          # 最后手段：按字符切
]


def get_splitter() -> RecursiveCharacterTextSplitter:
    """获取分块器实例"""
    return RecursiveCharacterTextSplitter(
        separators=CHINESE_SEPARATORS,
        chunk_size=settings.CHUNK_SIZE,         # 默认 800 字/块
        chunk_overlap=settings.CHUNK_OVERLAP,   # 默认 100 字重叠
        length_function=len,                     # 用字符数计算长度
        is_separator_regex=False,
    )


def chunk_text(text: str) -> list[str]:
    """
    将长文本切分成多个小块。

    Args:
        text: 原始完整文本

    Returns:
        文本块列表，每块约 700-800 字（含重叠）
    """
    if not text or not text.strip():
        return []

    splitter = get_splitter()
    chunks = splitter.split_text(text)
    return chunks
