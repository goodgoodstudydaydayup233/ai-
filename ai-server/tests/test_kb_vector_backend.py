"""知识库向量库后端选择测试（sqlite 内存库，不触碰开发 MySQL）。

覆盖：
    - resolve_backend：auto 解析 / 显式 milvus / chroma
    - backend_status：依赖缺失或服务不可达时返回不可用与原因
    - create_kb：显式后端可用则创建成功并落库；不可用则拒绝并携带原因
说明：
    - 测试环境不安装 pymilvus / chromadb，通过 monkeypatch 控制 backend_status 探测结果
    - 仅验证业务校验逻辑，不触发真实向量库
"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.common.exceptions import ForbiddenException, ValidationFailedException
from app.models.kb import Kb
from app.schemas.kb import KbCreate
from app.services.kb_service import KbService

# sqlite 仅对 INTEGER PRIMARY KEY 提供自增（BigInteger 不行），故用显式 DDL 建表
_CREATE_TABLES = """
CREATE TABLE ai_kb (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id VARCHAR(50) NOT NULL,
    scope VARCHAR(10) NOT NULL DEFAULT 'user',
    name VARCHAR(100) NOT NULL,
    description VARCHAR(500),
    vector_backend VARCHAR(20) NOT NULL DEFAULT 'auto',
    delete_status VARCHAR(1) NOT NULL DEFAULT '0',
    disabled VARCHAR(1) NOT NULL DEFAULT '0',
    created_by VARCHAR(50),
    updated_by VARCHAR(50),
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);
"""


@pytest.fixture()
def db(tmp_path, monkeypatch):
    """共享单连接的 sqlite 内存库 + upload_dir 指向临时目录。"""
    monkeypatch.setattr("app.core.config.settings.upload_dir", str(tmp_path))
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as conn:
        for statement in _CREATE_TABLES.split(";"):
            if statement.strip():
                conn.exec_driver_sql(statement)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = Session()
    yield session
    session.close()
    engine.dispose()


# ==================== resolve_backend ====================


def test_resolve_backend_explicit():
    """显式后端直接返回，不触发探测。"""
    # 函数内导入：避免模块顶层触发 milvus_service（依赖 pymilvus，测试环境不安装）
    from app.services.ai.vector_store import resolve_backend

    assert resolve_backend("milvus") == "milvus"
    assert resolve_backend("chroma") == "chroma"


def test_resolve_backend_auto_fallback(monkeypatch):
    """auto 模式：Milvus 不可达时回退 Chroma。"""
    from app.services.ai.vector_store import resolve_backend

    monkeypatch.setattr("app.services.ai.vector_store._milvus_reachable", lambda: False)
    assert resolve_backend("auto") == "chroma"


def test_resolve_backend_auto_milvus(monkeypatch):
    """auto 模式：Milvus 可达时选择 Milvus。"""
    from app.services.ai.vector_store import resolve_backend

    monkeypatch.setattr("app.services.ai.vector_store._milvus_reachable", lambda: True)
    assert resolve_backend("auto") == "milvus"


# ==================== create_kb 后端校验 ====================


def test_create_kb_success_with_chroma(db, monkeypatch):
    """显式选择可用后端（Chroma）：创建成功并落库所选后端。"""
    monkeypatch.setattr(
        "app.services.ai.vector_store.backend_status",
        lambda: {
            "milvus": {"available": False, "reason": "不可用"},
            "chroma": {"available": True, "reason": None},
        },
    )
    kb = KbService(db).create_kb("user1", KbCreate(name="本地知识库", vector_backend="chroma"))
    assert kb.vector_backend == "chroma"
    assert db.query(Kb).filter(Kb.id == kb.id).first() is not None


def test_create_kb_rejects_unavailable_backend(db, monkeypatch):
    """显式选择不可用后端（Milvus 未配置）：创建被拒绝并携带原因。"""
    reason = "Milvus 服务不可达（localhost:19530），请确认 Milvus 已部署并启动"
    monkeypatch.setattr(
        "app.services.ai.vector_store.backend_status",
        lambda: {
            "milvus": {"available": False, "reason": reason},
            "chroma": {"available": True, "reason": None},
        },
    )
    with pytest.raises(ValidationFailedException) as exc:
        KbService(db).create_kb("user1", KbCreate(name="测试", vector_backend="milvus"))
    assert reason in str(exc.value.message)


def test_create_kb_auto_resolves(db, monkeypatch):
    """未传后端（auto）：按全局配置解析落库，不因某个后端不可用而失败。"""
    monkeypatch.setattr("app.services.ai.vector_store._milvus_reachable", lambda: False)
    kb = KbService(db).create_kb("user1", KbCreate(name="自动知识库"))
    assert kb.vector_backend == "chroma"


def test_create_shared_kb_requires_admin(db, monkeypatch):
    """非超级管理员创建共享级知识库抛 403；超级管理员可创建多条共享级。"""
    monkeypatch.setattr("app.services.ai.vector_store._milvus_reachable", lambda: False)
    svc = KbService(db)
    with pytest.raises(ForbiddenException):
        svc.create_kb("user1", KbCreate(name="越权共享库", scope="shared"))
    shared_a = svc.create_kb("admin", KbCreate(name="共享A", scope="shared"), is_admin=True)
    shared_b = svc.create_kb("admin", KbCreate(name="共享B", scope="shared"), is_admin=True)
    assert shared_a.scope == "shared"
    assert shared_b.scope == "shared"
    assert db.query(Kb).filter(Kb.scope == "shared").count() == 2


def test_resolve_backend_invalid():
    """非法后端值：抛 400（服务层防御，正常请求由 schema pattern 拦截）。"""
    with pytest.raises(ValidationFailedException):
        KbService._resolve_backend("elasticsearch")
