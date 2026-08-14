"""向量存储统一入口与 Chroma 后端测试（使用临时目录，不触碰开发数据）。

覆盖：
    - ChromaStore 知识库集合：写入/检索/按用户与知识库隔离/按文档删除
    - ChromaStore 记忆集合：写入/召回/隔离开关/删除
    - create_backend 后端选择：显式 milvus/chroma 与 auto 回退逻辑
"""
import pytest

from app.core.config import settings
from app.services.ai.milvus_service import milvus_service
from app.services.ai.vector_store import ChromaStore, create_backend


@pytest.fixture()
def store(tmp_path):
    """临时目录内的 Chroma 实例（每个用例独立目录，互不影响）。"""
    return ChromaStore(persist_dir=str(tmp_path / "chroma"))


def test_chroma_kb_insert_search_delete(store):
    """知识库集合：写入、检索（相似度降序）、用户/知识库隔离、按文档删除。"""
    # 文档 1（水果主题，3 分片）
    chunks1 = ["苹果是一种常见水果", "苹果富含维生素", "苹果汁很好喝"]
    vectors1 = [[1.0, 0.0, 0.0], [0.9, 0.1, 0.0], [0.8, 0.2, 0.0]]
    assert store.insert_chunks("u1", kb_id=10, doc_id=100, chunks=chunks1, vectors=vectors1) == 3

    # 文档 2（汽车主题，2 分片）
    chunks2 = ["汽车需要汽油驱动", "汽车安全气囊很重要"]
    vectors2 = [[0.0, 1.0, 0.0], [0.1, 0.9, 0.0]]
    assert store.insert_chunks("u1", kb_id=10, doc_id=200, chunks=chunks2, vectors=vectors2) == 2

    # 检索：query 与"苹果"最相似，只返回 doc_id=100 的分片，且按相似度降序
    hits = store.search("u1", 10, [1.0, 0.0, 0.0], top_k=2)
    assert len(hits) == 2
    assert {h["doc_id"] for h in hits} == {100}
    assert hits[0]["distance"] == pytest.approx(1.0, abs=1e-4)  # 相同向量相似度约 1.0
    assert hits[1]["distance"] < hits[0]["distance"]
    assert all("苹果" in h["content"] for h in hits)
    assert all(h["chunk_index"] is not None for h in hits)

    # 多用户/多知识库隔离：他人与异库均检索不到
    assert store.search("u2", 10, [1.0, 0.0, 0.0], top_k=5) == []
    assert store.search("u1", 99, [1.0, 0.0, 0.0], top_k=5) == []

    # 按文档删除后检索不到该文档的分片（其余文档不受影响）
    store.delete_by_doc(100)
    hits_after = store.search("u1", 10, [1.0, 0.0, 0.0], top_k=5)
    assert {h["doc_id"] for h in hits_after} == {200}


def test_chroma_memory_vector(store):
    """记忆集合：写入、召回、隔离开关、按条目删除。"""
    store.insert_memory_vector("u1", chat_config_id=1, memory_id=1, content="喜欢喝茶", vector=[1.0, 0.0, 0.0])
    store.insert_memory_vector("u1", chat_config_id=1, memory_id=2, content="爱好跑步", vector=[0.0, 1.0, 0.0])
    store.insert_memory_vector("u2", chat_config_id=1, memory_id=3, content="他人记忆", vector=[1.0, 0.0, 0.0])

    # 默认用户隔离：只能召回本人记忆
    hits = store.search_memories("u1", 1, [1.0, 0.0, 0.0], top_k=5, isolated=True)
    assert {h["memory_id"] for h in hits} == {1, 2}

    # 关闭隔离：可召回同配置下所有用户记忆
    hits_all = store.search_memories("u1", 1, [1.0, 0.0, 0.0], top_k=5, isolated=False)
    assert {h["memory_id"] for h in hits_all} == {1, 2, 3}

    # 按 chat_config 隔离：其他配置查不到
    assert store.search_memories("u1", 999, [1.0, 0.0, 0.0], top_k=5) == []

    # 删除单条记忆向量
    store.delete_memory_vector(1)
    hits = store.search_memories("u1", 1, [1.0, 0.0, 0.0], top_k=5, isolated=False)
    assert {h["memory_id"] for h in hits} == {2, 3}


def test_chroma_input_guard(store):
    """输入保护：chunks 与 vectors 数量不一致时拒绝。"""
    with pytest.raises(ValueError):
        store.insert_chunks("u1", 1, 1, ["a", "b"], [[1.0, 0.0]])


def test_create_backend_selection(monkeypatch, tmp_path):
    """后端选择：显式 milvus/chroma 直接命中；auto 且 Milvus 不可达时回退 Chroma。"""
    # 指向临时目录，避免在工作区创建 data/chroma
    monkeypatch.setattr(settings, "chroma_persist_dir", str(tmp_path / "chroma"))

    # 强制 milvus
    assert create_backend("milvus") is milvus_service

    # 强制 chroma
    assert isinstance(create_backend("chroma"), ChromaStore)

    # auto + Milvus 不可达 -> Chroma
    monkeypatch.setattr("app.services.ai.vector_store._milvus_reachable", lambda: False)
    assert isinstance(create_backend("auto"), ChromaStore)
