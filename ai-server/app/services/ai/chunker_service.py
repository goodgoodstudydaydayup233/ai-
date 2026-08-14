"""文档文本分片服务。

将解析出的长文本按语义边界切分为固定大小的分片（chunk），
每个分片后续独立向量化并写入 Milvus，作为检索的最小单位。

设计要点：
    - 基于 LangChain RecursiveCharacterTextSplitter，按段落/句号/逗号等
      自然边界递归切分，避免语义被硬切
    - 分片大小与重叠量取自配置（chunk_size / chunk_overlap），可按业务调整

使用示例：
    chunks = ChunkerService.split(long_text)   # -> list[str]
"""
from __future__ import annotations  # 兼容 Python 3.8：注解延迟求值

import logging
from typing import List

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import settings

logger = logging.getLogger("app.chunker")


class ChunkerService:
    """文档文本分片服务。"""

    # 中文分片优先按段落、句号、逗号等自然边界切分
    SEPARATORS = ["\n\n", "\n", "。", "！", "？", "；", ". ", "，", ",", " ", ""]

    @classmethod
    def split(cls, text: str) -> List[str]:
        """将文本切分为分片列表（自动过滤空白分片）。

        使用示例：
            chunks = ChunkerService.split(text)
            assert isinstance(chunks, list) and len(chunks) >= 1
        """
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            separators=cls.SEPARATORS,
            length_function=len,
        )
        chunks = splitter.split_text(text)
        # 过滤纯空白分片
        return [c.strip() for c in chunks if c and c.strip()]
