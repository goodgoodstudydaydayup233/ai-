"""统一向量存储入口（Milvus / Chroma 双后端，可插拔切换）。

背景：
    知识库 RAG 与长期记忆均依赖向量检索。Milvus 为生产级分布式方案，
    但需独立部署；为降低上手门槛，内置 Chroma 本地文件夹持久化兜底
    （无外部服务依赖，官方与 LangChain 深度适配）。

设计：
    - ChromaStore      : Chroma 实现，接口与 MilvusService 完全对齐
    - create_backend() : 按 settings.vector_store_backend 选择后端
        auto   -> 优先 Milvus（短超时探测），不可达自动回退 Chroma
        milvus -> 强制 Milvus
        chroma -> 强制 Chroma
    - VectorStoreService : 懒加载 + 透明代理，使用方无需关心底层后端

使用示例：
    from app.services.ai.vector_store import vector_store

    vector_store.insert_chunks(user_id, kb_id, doc_id, chunks, vectors)
    hits = vector_store.search(user_id, kb_id, query_vector, top_k=5)
    mems = vector_store.search_memories(user_id, chat_config_id, qvec, top_k=3)
"""
import logging
import threading
import uuid
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.services.ai.milvus_service import milvus_service

logger = logging.getLogger("app.vector_store")


def _milvus_reachable() -> bool:
    """短超时探测 Milvus 服务是否可达（auto 模式回退依据）。

    MilvusClient 连接为惰性建立，需通过一次真实调用（list_collections）触发，
    配合 timeout 快速失败，避免不可达时长时间阻塞。
    """
    try:
        from pymilvus import MilvusClient

        uri = f"http://{settings.milvus_host}:{settings.milvus_port}"
        client = MilvusClient(uri=uri, timeout=3)
        client.list_collections()
        logger.info("Milvus 探测可达: %s", uri)
        return True
    except Exception as exc:  # noqa: BLE001 - 探测失败统一视为不可达
        logger.warning("Milvus 探测不可达 (%s:%s): %s", settings.milvus_host, settings.milvus_port, exc)
        return False


class ChromaStore:
    """Chroma 本地持久化向量库（内置轻量方案）。

    知识库分片与长期记忆使用两个独立集合；返回结构与 MilvusService 对齐：
    search 结果含 {id, kb_id, doc_id, chunk_index, content, distance}，
    distance 统一为 cosine 相似度（越大越近，与 Milvus COSINE 语义一致）。

    数据保存在本地文件夹（默认 data/chroma），无需任何外部服务。
    """

    def __init__(self, persist_dir: Optional[str] = None):
        try:
            import chromadb  # 延迟导入，仅在启用 Chroma 后端时依赖
        except ImportError as exc:  # pragma: no cover - 依赖未安装时给出安装提示
            raise RuntimeError(
                "Chroma 后端启用但未安装 chromadb，请执行 pip install -e \".[ai]\""
            ) from exc
        self._persist_dir = persist_dir or settings.chroma_persist_dir
        self._client = chromadb.PersistentClient(path=self._persist_dir)
        self._kb_collection: Any = None
        self._memory_collection: Any = None

    @staticmethod
    def _similarity(raw_distance: float) -> float:
        """Chroma cosine distance 转为 cosine 相似度（与 Milvus COSINE 语义对齐）。"""
        return round(1.0 - float(raw_distance), 6)

    # ==================== 知识库分片集合 ====================

    def ensure_collection(self) -> None:
        """确保知识库集合存在（不存在则创建，cosine 度量与 Milvus 一致）。"""
        if self._kb_collection is None:
            self._kb_collection = self._client.get_or_create_collection(
                name=settings.chroma_collection,
                metadata={"hnsw:space": "cosine"},
            )

    def insert_chunks(
        self,
        user_id: str,
        kb_id: int,
        doc_id: int,
        chunks: List[str],
        vectors: List[List[float]],
    ) -> int:
        """批量写入分片向量，返回插入条数（接口与 MilvusService 对齐）。"""
        if not chunks:
            return 0
        if len(chunks) != len(vectors):
            raise ValueError("chunks 与 vectors 数量不一致")
        self.ensure_collection()
        self._kb_collection.add(
            ids=[str(uuid.uuid4()) for _ in chunks],
            embeddings=vectors,
            metadatas=[
                {
                    "user_id": user_id,
                    "kb_id": int(kb_id),
                    "doc_id": int(doc_id),
                    "chunk_index": idx,
                }
                for idx in range(len(chunks))
            ],
            documents=chunks,
        )
        logger.info("Chroma 写入 %s 条向量 (doc_id=%s)", len(chunks), doc_id)
        return len(chunks)

    def search(
        self,
        user_id: str,
        kb_id: int,
        query_vector: List[float],
        top_k: Optional[int] = None,
    ) -> List[dict]:
        """向量相似度检索（按用户与知识库过滤，保证数据隔离）。"""
        if not isinstance(top_k, int) or top_k < 1:
            top_k = settings.milvus_search_top_k
        top_k = max(1, min(top_k, 100))

        self.ensure_collection()
        res = self._kb_collection.query(
            query_embeddings=[query_vector],
            n_results=top_k,
            # 多字段过滤需显式 $and（Chroma 1.5+ 不再支持隐式 dict AND）
            where={"$and": [{"user_id": user_id}, {"kb_id": int(kb_id)}]},
            include=["metadatas", "documents", "distances"],
        )
        hits: List[dict] = []
        ids = res.get("ids", [[]])[0] if res.get("ids") else []
        metas = res.get("metadatas", [[]])[0] if res.get("metadatas") else []
        docs = res.get("documents", [[]])[0] if res.get("documents") else []
        dists = res.get("distances", [[]])[0] if res.get("distances") else []
        for i in range(len(ids)):
            meta = metas[i] if i < len(metas) else {}
            hits.append(
                {
                    "id": ids[i],
                    "kb_id": meta.get("kb_id"),
                    "doc_id": meta.get("doc_id"),
                    "chunk_index": meta.get("chunk_index"),
                    "content": docs[i] if i < len(docs) else "",
                    "distance": self._similarity(dists[i]) if i < len(dists) else 0.0,
                }
            )
        return hits

    def delete_by_doc(self, doc_id: int) -> None:
        """删除某文档的全部向量分片（文档删除/重新解析时调用）。"""
        self.ensure_collection()
        self._kb_collection.delete(where={"doc_id": int(doc_id)})
        logger.info("Chroma 已删除 doc_id=%s 的向量", doc_id)

    def delete_by_kb(self, user_id: str, kb_id: int) -> None:
        """删除某知识库的全部向量分片（知识库删除时调用）。

        按 用户 + 知识库 双条件过滤，防止跨用户误删。
        """
        self.ensure_collection()
        self._kb_collection.delete(
            where={"$and": [{"user_id": user_id}, {"kb_id": int(kb_id)}]}
        )
        logger.info("Chroma 已删除 kb_id=%s 的向量", kb_id)

    # ==================== 长期记忆集合 ====================

    def ensure_memory_collection(self) -> None:
        """确保记忆集合存在（与知识库集合相同的 cosine 度量）。"""
        if self._memory_collection is None:
            self._memory_collection = self._client.get_or_create_collection(
                name=settings.chroma_memory_collection,
                metadata={"hnsw:space": "cosine"},
            )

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
        self._memory_collection.add(
            ids=[str(uuid.uuid4())],
            embeddings=[vector],
            metadatas=[
                {
                    "user_id": user_id,
                    "chat_config_id": int(chat_config_id),
                    "memory_id": int(memory_id),
                }
            ],
            documents=[content],
        )

    def search_memories(
        self,
        user_id: str,
        chat_config_id: int,
        query_vector: List[float],
        top_k: Optional[int] = None,
        isolated: bool = True,
    ) -> List[dict]:
        """记忆语义召回（是否叠加用户隔离由 isolated 决定，与 MilvusService 对齐）。"""
        if not isinstance(top_k, int) or top_k < 1:
            top_k = settings.milvus_search_top_k
        top_k = max(1, min(top_k, 100))

        self.ensure_memory_collection()
        where: Dict[str, Any]
        if isolated:
            # 多字段过滤需显式 $and（Chroma 1.5+）
            where = {"$and": [{"chat_config_id": int(chat_config_id)}, {"user_id": user_id}]}
        else:
            where = {"chat_config_id": int(chat_config_id)}
        res = self._memory_collection.query(
            query_embeddings=[query_vector],
            n_results=top_k,
            where=where,
            include=["metadatas", "documents", "distances"],
        )
        hits: List[dict] = []
        ids = res.get("ids", [[]])[0] if res.get("ids") else []
        metas = res.get("metadatas", [[]])[0] if res.get("metadatas") else []
        docs = res.get("documents", [[]])[0] if res.get("documents") else []
        dists = res.get("distances", [[]])[0] if res.get("distances") else []
        for i in range(len(ids)):
            meta = metas[i] if i < len(metas) else {}
            hits.append(
                {
                    "id": ids[i],
                    "memory_id": meta.get("memory_id"),
                    "chat_config_id": meta.get("chat_config_id"),
                    "content": docs[i] if i < len(docs) else "",
                    "distance": self._similarity(dists[i]) if i < len(dists) else 0.0,
                }
            )
        return hits

    def delete_memory_vector(self, memory_id: int) -> None:
        """删除某记忆条目的向量（删除/停用/内容变更时调用）。"""
        self.ensure_memory_collection()
        self._memory_collection.delete(where={"memory_id": int(memory_id)})
        logger.info("Chroma 已删除 memory_id=%s 的向量", memory_id)


# Chroma 全局单例缓存：同一持久目录仅实例化一次（避免多个 PersistentClient 打开同一 sqlite）
_chroma_singleton: Optional[ChromaStore] = None


def _get_chroma() -> ChromaStore:
    """获取 Chroma 全局单例（延迟初始化）。"""
    global _chroma_singleton
    if _chroma_singleton is None:
        _chroma_singleton = ChromaStore()
    return _chroma_singleton


def get_backend(backend: Optional[str] = None) -> Any:
    """按显式后端或全局配置解析后端实例（支持知识库级后端路由）。

    auto   -> 探测 Milvus 可达则 Milvus，否则回退内置 Chroma
    milvus -> Milvus（全局单例 milvus_service）
    chroma -> Chroma（按持久目录单例缓存，同一目录仅一个实例）

    使用示例（知识库创建后按 kb.vector_backend 路由全部向量操作）：
        from app.services.ai.vector_store import get_backend
        backend = get_backend(kb.vector_backend)
        backend.insert_chunks(user_id, kb_id, doc_id, chunks, vectors)
        hits = backend.search(user_id, kb_id, qv, top_k=5)
        backend.delete_by_kb(user_id, kb_id)
    """
    mode = (backend or settings.vector_store_backend or "auto").strip().lower()
    if mode == "chroma":
        logger.info("向量库后端：Chroma（本地持久化 %s）", settings.chroma_persist_dir)
        return _get_chroma()
    if mode == "milvus":
        return milvus_service
    # auto：探测 Milvus 可用性
    if _milvus_reachable():
        return milvus_service
    logger.warning(
        "Milvus 不可达，自动回退内置 Chroma 本地持久化 (%s)", settings.chroma_persist_dir
    )
    return _get_chroma()


def create_backend(backend: Optional[str] = None) -> Any:
    """按配置创建向量后端实例（等价于 get_backend，保留旧调用兼容）。"""
    return get_backend(backend)


def resolve_backend(mode: Optional[str] = None) -> str:
    """解析后端配置为具体后端名（auto 解析为 milvus/chroma），供落库前确定知识库实际后端。

    使用示例：
        backend_name = resolve_backend(kb_create.vector_backend)   # -> "milvus" / "chroma"
    """
    mode = (mode or settings.vector_store_backend or "auto").strip().lower()
    if mode == "milvus":
        return "milvus"
    if mode == "chroma":
        return "chroma"
    return "milvus" if _milvus_reachable() else "chroma"


def validate_backend(backend: Optional[str]) -> str:
    """解析并校验后端配置，返回实际后端名（milvus / chroma），供创建知识库/AI 配置时落库前调用。

    - auto / 空：按全局配置探测解析为实际后端（不校验可用性，因为 auto 会自动回退）
    - 显式 milvus / chroma：创建前校验该后端当前可用，不可用抛出带原因的 ValidationFailedException，
      避免创建出无法向量化的知识库 / 无法写入记忆向量的 AI 配置
    - 非法值：抛出 ValidationFailedException

    使用示例：
        from app.services.ai.vector_store import validate_backend
        backend_name = validate_backend(data.memory_vector_backend)  # -> "milvus" / "chroma"
    """
    from app.common.exceptions import ValidationFailedException  # 延迟导入，避免循环依赖

    mode = (backend or settings.vector_store_backend or "auto").strip().lower()
    if mode == "auto":
        return resolve_backend("auto")
    if mode not in ("milvus", "chroma"):
        raise ValidationFailedException(f"不支持的向量库后端：{mode}")
    item = backend_status()[mode]
    if not item["available"]:
        raise ValidationFailedException(item["reason"] or f"{mode} 向量库当前不可用")
    return mode


def backend_status() -> dict:
    """探测 Milvus / Chroma 两个后端的可用性，供创建知识库时前端禁用不可用项。

    返回结构（reason 为 None 表示可用，否则为不可用原因文案，可直接展示给用户）：
        {
            "milvus": {"available": bool, "reason": Optional[str]},
            "chroma": {"available": bool, "reason": Optional[str]},
        }

    使用示例：
        status = backend_status()
        if not status["milvus"]["available"]:
            print(status["milvus"]["reason"])
    """
    # ---- Milvus 探测：依赖是否安装 + 服务是否可达 ----
    milvus_reason: Optional[str] = None
    try:
        import pymilvus  # noqa: F401 - 仅探测依赖是否安装
    except ImportError:
        milvus_reason = "Milvus 依赖（pymilvus）未安装，请先执行 pip install -e \".[ai]\""
        milvus_ok = False
    else:
        try:
            milvus_ok = _milvus_reachable()
            if not milvus_ok:
                milvus_reason = (
                    f"Milvus 服务不可达（{settings.milvus_host}:{settings.milvus_port}），"
                    "请确认 Milvus 已部署并启动"
                )
        except Exception as exc:  # noqa: BLE001 - 探测异常统一视为不可用
            milvus_ok = False
            milvus_reason = f"Milvus 探测异常：{exc}"

    # ---- Chroma 探测：依赖是否安装 + 持久化目录是否可初始化 ----
    chroma_reason: Optional[str] = None
    try:
        _get_chroma()
        chroma_ok = True
    except ImportError:
        chroma_ok = False
        chroma_reason = "Chroma 依赖（chromadb）未安装，请先执行 pip install -e \".[ai]\""
    except Exception as exc:  # noqa: BLE001 - 持久化目录不可写等
        chroma_ok = False
        chroma_reason = f"Chroma 初始化失败：{exc}"

    return {
        "milvus": {"available": milvus_ok, "reason": milvus_reason},
        "chroma": {"available": chroma_ok, "reason": chroma_reason},
    }


class VectorStoreService:
    """统一向量存储入口：懒加载后端并透明代理全部方法。"""

    def __init__(self) -> None:
        self._backend: Any = None
        self._lock = threading.Lock()

    def _resolve(self) -> Any:
        if self._backend is None:
            with self._lock:
                if self._backend is None:
                    self._backend = create_backend()
                    logger.info("向量库后端已就绪: %s", type(self._backend).__name__)
        return self._backend

    def __getattr__(self, name: str) -> Any:
        # 仅在实例属性未命中时触发，透明代理到底层后端（ensure_collection/search/...）
        backend = self._resolve()
        return getattr(backend, name)


# 全局单例（使用方统一从此导入，不再直接依赖 MilvusService）
vector_store = VectorStoreService()
