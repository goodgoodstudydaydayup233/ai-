"""Milvus 向量库服务。

负责分片向量的写入、删除与相似度检索。
集合 schema 设计（对标 MySQL 侧文档元数据，携带归属与定位信息）：
    - id            主键（自增，由 Milvus 生成）
    - kb_id         知识库 ID
    - doc_id        文档 ID
    - user_id       归属用户 ID（多租户隔离，检索按此过滤）
    - chunk_index   分片序号（文档内）
    - content       分片文本（检索后直接返回，无需回表）
    - embedding     向量（FLOAT_VECTOR，维度与模型对齐）

设计要点：
    - 懒加载单例：连接建立成本高，全局复用
    - 集合不存在时自动创建（含向量索引，HNSW + COSINE）
    - 检索时强制携带 user_id / kb_id 过滤，保证多租户数据隔离

使用示例：
    milvus_service.upsert_chunks(user_id, kb_id, doc_id, chunks, vectors)
    hits = milvus_service.search(user_id, kb_id, query_vector, top_k=5)
    milvus_service.delete_by_doc(doc_id)
"""
import logging
import threading
from typing import Any, List, Optional

# pymilvus 为可选依赖：未安装时模块仍可加载（Chroma 兜底场景），
# 实际调用 Milvus 方法时由 _get_client 抛出明确安装提示
try:
    from pymilvus import MilvusClient, DataType
except ImportError:  # pragma: no cover - 依赖未安装时给出安装提示
    MilvusClient = None  # type: ignore
    DataType = None  # type: ignore

from app.core.config import settings

logger = logging.getLogger("app.milvus")


class MilvusService:
    """Milvus 向量库服务（懒加载单例）。"""

    _instance: "MilvusService | None" = None
    _lock = threading.Lock()

    # 检索返回的标量字段（content 直接用于 RAG 上下文）
    OUTPUT_FIELDS = ["id", "kb_id", "doc_id", "chunk_index", "content"]

    def __new__(cls) -> "MilvusService":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._client = None
                    cls._instance._client_lock = threading.Lock()
        return cls._instance

    # ==================== 对外能力 ====================

    def ensure_collection(self) -> None:
        """确保集合存在：不存在则创建（含向量索引，HNSW + COSINE）。"""
        client = self._get_client()
        if client.has_collection(settings.milvus_collection):
            return
        schema = self._build_schema()
        index_params = self._build_index_params()
        client.create_collection(
            collection_name=settings.milvus_collection,
            schema=schema,
            index_params=index_params,
        )
        logger.info("Milvus 集合已创建: %s (dim=%s)", settings.milvus_collection, settings.milvus_vector_dim)

    def insert_chunks(
        self,
        user_id: str,
        kb_id: int,
        doc_id: int,
        chunks: List[str],
        vectors: List[List[float]],
    ) -> int:
        """批量写入分片向量，返回插入条数。

        Args:
            user_id: 归属用户
            kb_id:   知识库 ID
            doc_id:  文档 ID
            chunks:  分片文本列表
            vectors: 与 chunks 一一对应的向量
        """
        if not chunks:
            return 0
        if len(chunks) != len(vectors):
            raise ValueError("chunks 与 vectors 数量不一致")
        self.ensure_collection()
        rows = [
            {
                "kb_id": kb_id,
                "doc_id": doc_id,
                "user_id": user_id,
                "chunk_index": idx,
                "content": chunk,
                "embedding": vectors[idx],
            }
            for idx, chunk in enumerate(chunks)
        ]
        client = self._get_client()
        result = client.insert(collection_name=settings.milvus_collection, data=rows)
        count = int(result.get("insert_count", 0))
        # Milvus 数据需 flush 后才对 search 可见（否则强一致检索可能查不到）
        client.flush(settings.milvus_collection)
        logger.info("Milvus 写入 %s 条向量 (doc_id=%s)", count, doc_id)
        return count

    def search(
        self,
        user_id: str,
        kb_id: int,
        query_vector: List[float],
        top_k: Optional[int] = None,
    ) -> List[dict]:
        """向量相似度检索（按用户与知识库过滤，保证数据隔离）。

        Args:
            user_id:      归属用户
            kb_id:        知识库 ID
            query_vector: 查询向量
            top_k:        返回条数（默认取配置 milvus_search_top_k）

        Returns:
            命中结果列表，每项含 {id, kb_id, doc_id, chunk_index, content, distance}
        """
        # 边界保护：非法 top_k 回退默认值并限制在 [1, 100] 内，避免 Milvus 报错
        if not isinstance(top_k, int) or top_k < 1:
            top_k = settings.milvus_search_top_k
        top_k = max(1, min(top_k, 100))

        client = self._get_client()
        result = client.search(
            collection_name=settings.milvus_collection,
            data=[query_vector],
            filter=f'user_id == "{user_id}" and kb_id == {kb_id}',
            limit=top_k,
            output_fields=self.OUTPUT_FIELDS,
            search_params={"metric_type": "COSINE"},
        )
        hits = []
        for hit in (result[0] if result else []):
            entity = hit.get("entity", {})
            hits.append({**entity, "distance": hit.get("distance")})
        return hits

    def delete_by_doc(self, doc_id: int) -> None:
        """删除某文档的全部向量分片（文档删除/重新解析时调用）。"""
        client = self._get_client()
        client.delete(collection_name=settings.milvus_collection, filter=f"doc_id == {doc_id}")
        client.flush(settings.milvus_collection)
        logger.info("Milvus 已删除 doc_id=%s 的向量", doc_id)

    def delete_by_kb(self, user_id: str, kb_id: int) -> None:
        """删除某知识库的全部向量分片（知识库删除时调用）。

        按 用户 + 知识库 双条件过滤，防止跨用户误删。
        """
        client = self._get_client()
        client.delete(
            collection_name=settings.milvus_collection,
            filter=f'user_id == "{user_id}" and kb_id == {kb_id}',
        )
        client.flush(settings.milvus_collection)
        logger.info("Milvus 已删除 kb_id=%s 的向量", kb_id)

    # ==================== 长期记忆集合 ====================

    MEMORY_OUTPUT_FIELDS = ["id", "memory_id", "user_id", "chat_config_id", "content"]

    def ensure_memory_collection(self) -> None:
        """确保记忆集合存在：不存在则创建（与知识库分片集合相同的向量维度/索引）。"""
        client = self._get_client()
        name = settings.milvus_memory_collection
        if client.has_collection(name):
            return
        schema = MilvusClient.create_schema(auto_id=True, enable_dynamic_field=False)
        schema.add_field(field_name="id", datatype=DataType.INT64, is_primary=True, auto_id=True)
        schema.add_field(field_name="memory_id", datatype=DataType.INT64)
        schema.add_field(field_name="user_id", datatype=DataType.VARCHAR, max_length=50)
        schema.add_field(field_name="chat_config_id", datatype=DataType.INT64)
        schema.add_field(field_name="content", datatype=DataType.VARCHAR, max_length=65535)
        schema.add_field(field_name="embedding", datatype=DataType.FLOAT_VECTOR, dim=settings.milvus_vector_dim)
        client.create_collection(
            collection_name=name,
            schema=schema,
            index_params=self._build_index_params(),
        )
        logger.info("Milvus 记忆集合已创建: %s (dim=%s)", name, settings.milvus_vector_dim)

    def insert_memory_vector(
        self,
        user_id: str,
        chat_config_id: int,
        memory_id: int,
        content: str,
        vector: List[float],
    ) -> None:
        """写入单条记忆向量（新建/更新后调用）。"""
        self.ensure_memory_collection()
        client = self._get_client()
        client.insert(
            collection_name=settings.milvus_memory_collection,
            data=[
                {
                    "memory_id": memory_id,
                    "user_id": user_id,
                    "chat_config_id": chat_config_id,
                    "content": content,
                    "embedding": vector,
                }
            ],
        )
        client.flush(settings.milvus_memory_collection)

    def search_memories(
        self,
        user_id: str,
        chat_config_id: int,
        query_vector: List[float],
        top_k: Optional[int] = None,
        isolated: bool = True,
    ) -> List[dict]:
        """记忆语义召回（按配置隔离；是否叠加用户隔离由 memory_isolated 决定）。

        Returns:
            命中结果列表，每项含 {id, memory_id, chat_config_id, content, distance}
        """
        if not isinstance(top_k, int) or top_k < 1:
            top_k = settings.milvus_search_top_k
        top_k = max(1, min(top_k, 100))

        name = settings.milvus_memory_collection
        client = self._get_client()
        filter_expr = f"chat_config_id == {chat_config_id}"
        if isolated:
            filter_expr = f'user_id == "{user_id}" and {filter_expr}'
        result = client.search(
            collection_name=name,
            data=[query_vector],
            filter=filter_expr,
            limit=top_k,
            output_fields=self.MEMORY_OUTPUT_FIELDS,
            search_params={"metric_type": "COSINE"},
        )
        hits = []
        for hit in (result[0] if result else []):
            entity = hit.get("entity", {})
            hits.append({**entity, "distance": hit.get("distance")})
        return hits

    def delete_memory_vector(self, memory_id: int) -> None:
        """删除某记忆条目的向量（删除/停用/内容变更时调用）。"""
        client = self._get_client()
        client.delete(
            collection_name=settings.milvus_memory_collection,
            filter=f"memory_id == {memory_id}",
        )
        client.flush(settings.milvus_memory_collection)
        logger.info("Milvus 已删除 memory_id=%s 的向量", memory_id)

    # ==================== 内部工具 ====================

    def _build_schema(self) -> Any:
        """构建集合 schema。"""
        schema = MilvusClient.create_schema(auto_id=True, enable_dynamic_field=False)
        schema.add_field(field_name="id", datatype=DataType.INT64, is_primary=True, auto_id=True)
        schema.add_field(field_name="kb_id", datatype=DataType.INT64)
        schema.add_field(field_name="doc_id", datatype=DataType.INT64)
        schema.add_field(field_name="user_id", datatype=DataType.VARCHAR, max_length=50)
        schema.add_field(field_name="chunk_index", datatype=DataType.INT64)
        schema.add_field(field_name="content", datatype=DataType.VARCHAR, max_length=65535)
        schema.add_field(field_name="embedding", datatype=DataType.FLOAT_VECTOR, dim=settings.milvus_vector_dim)
        return schema

    def _build_index_params(self) -> Any:
        """构建向量索引（HNSW 精度高，适用于内存可容纳的中小型知识库）。"""
        index_params = MilvusClient.prepare_index_params()
        index_params.add_index(
            field_name="embedding",
            index_type="HNSW",
            metric_type="COSINE",
            params={"M": 16, "efConstruction": 200},
        )
        return index_params

    def _get_client(self) -> MilvusClient:
        """懒加载 Milvus 连接（线程安全）。"""
        if MilvusClient is None:
            raise RuntimeError(
                "Milvus 后端启用但未安装 pymilvus，请执行 pip install -e \".[ai]\""
            )
        if self._client is None:
            with self._client_lock:
                if self._client is None:
                    uri = f"http://{settings.milvus_host}:{settings.milvus_port}"
                    logger.info("连接 Milvus: %s", uri)
                    self._client = MilvusClient(uri=uri)
        return self._client


# 全局单例
milvus_service = MilvusService()
