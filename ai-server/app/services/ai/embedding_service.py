"""本地 Embedding 服务。

基于 sentence-transformers 加载本地中文向量模型，提供文档与查询向量化能力。
模型在首次使用时懒加载（全局单例），避免进程启动时阻塞，也避免重复加载。

设计要点：
    - 全局单例 + 线程安全：多请求并发调用时只加载一次模型
    - normalize_embeddings=True：向量归一化后配合 Milvus COSINE 检索等价于内积
    - 模型下载：首次调用会自动从 HuggingFace 下载（可用 HF_ENDPOINT 指定镜像），
      下载后可配置 embedding_model 指向本地路径直接加载

使用示例：
    embeddings = embedding_service.encode_documents(["文本A", "文本B"])
    query_vec = embedding_service.encode_query("查询问题")
"""
from __future__ import annotations  # 兼容 Python 3.8：注解延迟求值

import logging
import threading

import numpy as np

from app.core.config import settings

logger = logging.getLogger("app.embedding")


class EmbeddingService:
    """本地 Embedding 服务（懒加载单例）。"""

    _instance: "EmbeddingService | None" = None
    _lock = threading.Lock()

    def __new__(cls) -> "EmbeddingService":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._model = None
                    cls._instance._model_lock = threading.Lock()
        return cls._instance

    # ==================== 对外能力 ====================

    def encode_documents(self, texts: list[str]) -> list[list[float]]:
        """批量向量化文档分片。

        Args:
            texts: 分片文本列表（非空）

        Returns:
            shape (len(texts), embedding_dim) 的向量列表
        """
        if not texts:
            return []
        model = self._get_model()
        vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return self._to_float_list(vectors)

    def encode_query(self, text: str) -> list[float]:
        """向量化单个查询文本。

        bge 系列中文模型检索侧建议加指令前缀以提升召回效果。
        """
        if not text or not text.strip():
            raise ValueError("查询文本不能为空")
        model = self._get_model()
        query = f"为这个句子生成表示以用于检索相关文章：{text}"
        vector = model.encode(query, normalize_embeddings=True, show_progress_bar=False)
        return self._to_float_list([vector])[0]

    # ==================== 内部工具 ====================

    def _get_model(self):
        """懒加载模型（线程安全）。"""
        if self._model is None:
            with self._model_lock:
                if self._model is None:
                    logger.info("加载本地 Embedding 模型: %s (device=%s)", settings.embedding_model, settings.embedding_device)
                    from sentence_transformers import SentenceTransformer

                    self._model = SentenceTransformer(settings.embedding_model, device=settings.embedding_device)
                    logger.info("Embedding 模型加载完成")
        return self._model

    @staticmethod
    def _to_float_list(vectors: np.ndarray) -> list[list[float]]:
        """numpy 向量转为 float 列表（供 Milvus 插入/检索）。"""
        return [vec.astype(float).tolist() for vec in vectors]


# 全局单例
embedding_service = EmbeddingService()
