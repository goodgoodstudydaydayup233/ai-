"""AI 助手配置服务层测试（sqlite 内存库，不触碰开发 MySQL）。"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.common.exceptions import BusinessException, NotFoundException, UnauthorizedException
from app.db.base import Base
from app.models.chat_config import ChatConfig
from app.models.kb import Kb
from app.schemas.chat_config import ChatConfigCreate, ChatConfigUpdate
from app.services.chat_config_service import ChatConfigService


@pytest.fixture()
def db():
    """sqlite 内存库会话。

    sqlite 对 BIGINT 主键不会自动递增，故以原生 SQL 手工建 ai_chat_config / ai_kb 表
    （INTEGER 主键），再由 create_all 补齐其余表（已存在的表会被跳过）。
    """
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE TABLE ai_chat_config (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id VARCHAR(50) NOT NULL,
                name VARCHAR(100) NOT NULL,
                system_prompt TEXT NOT NULL,
                memory_rounds INTEGER NOT NULL DEFAULT 10,
                kb_ids TEXT,
                has_long_memory VARCHAR(1) NOT NULL DEFAULT '0',
                memory_extract_interval INTEGER NOT NULL DEFAULT 5,
                memory_isolated VARCHAR(1) NOT NULL DEFAULT '1',
                memory_retention_days INTEGER NOT NULL DEFAULT 30,
                memory_vector_backend VARCHAR(20) NOT NULL DEFAULT 'auto',
                kb_top_k INTEGER NOT NULL DEFAULT 3,
                kb_expansion VARCHAR(1) NOT NULL DEFAULT '0',
                kb_expansion_times INTEGER NOT NULL DEFAULT 2,
                kb_citations VARCHAR(1) NOT NULL DEFAULT '0',
                memory_top_k INTEGER NOT NULL DEFAULT 5,
                memory_expansion VARCHAR(1) NOT NULL DEFAULT '0',
                memory_expansion_times INTEGER NOT NULL DEFAULT 2,
                web_search VARCHAR(1) NOT NULL DEFAULT '0',
                web_top_k INTEGER,
                web_providers TEXT,
                show_thinking VARCHAR(1) NOT NULL DEFAULT '0',
                web_citations VARCHAR(1) NOT NULL DEFAULT '0',
                web_error_feedback VARCHAR(1) NOT NULL DEFAULT '0',
                greeting VARCHAR(500),
                temperature FLOAT NOT NULL DEFAULT 0.7,
                max_tokens INTEGER NOT NULL DEFAULT 2048,
                is_default VARCHAR(1) NOT NULL DEFAULT '0',
                status VARCHAR(1) NOT NULL DEFAULT '0',
                remark VARCHAR(500),
                delete_status VARCHAR(1) NOT NULL DEFAULT '0',
                created_by VARCHAR(50),
                updated_by VARCHAR(50),
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL
            )
            """
        )
        conn.exec_driver_sql(
            """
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
            )
            """
        )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    # 预置两个知识库（user1 两个、user2 一个），用于关联校验
    session.add_all(
        [
            Kb(user_id="user1", name="产品手册"),
            Kb(user_id="user1", name="售后FAQ"),
            Kb(user_id="user2", name="他人知识库"),
        ]
    )
    session.commit()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture(autouse=True)
def _stub_memory_vector_backend(monkeypatch):
    """屏蔽真实向量库可用性探测：auto 统一解析为 chroma。

    测试环境不安装 pymilvus / chromadb，直接探测会触发网络连接或 import 失败，
    这里统一将 validate_backend 收敛为确定性返回值，避免依赖环境。
    """
    monkeypatch.setattr("app.services.ai.vector_store.validate_backend", lambda backend: "chroma")


def _create(session, user_id="user1", **overrides):
    """便捷创建（默认关联 user1 的产品手册）。"""
    data = {
        "name": "客服小助手",
        "system_prompt": "你是专业的客服，请用简体中文回答用户问题。",
        "memory_rounds": 10,
        "kb_ids": [1],
        "has_long_memory": False,
        "temperature": 0.7,
        "max_tokens": 2048,
        "is_default": True,
        "status": "0",
    }
    data.update(overrides)
    return ChatConfigService(session).create_config(user_id, ChatConfigCreate(**data))


def test_create_config(db):
    config = _create(db)
    assert config.id > 0
    assert config.name == "客服小助手"
    assert config.kb_ids == [1]
    assert config.kb_names == ["产品手册"]
    assert config.is_default is True
    assert config.has_long_memory is False
    row = db.query(ChatConfig).filter(ChatConfig.id == config.id).first()
    assert row.system_prompt == "你是专业的客服，请用简体中文回答用户问题。"


def test_create_with_retrieval_config(db):
    """检索配置：创建时写入并回显，默认值生效。"""
    config = _create(
        db,
        kb_top_k=5,
        kb_expansion=True,
        kb_expansion_times=3,
        kb_citations=True,
        memory_top_k=8,
        web_search=True,
        show_thinking=True,
        web_citations=True,
        web_error_feedback=True,
    )
    assert config.kb_top_k == 5
    assert config.kb_expansion is True
    assert config.kb_expansion_times == 3
    assert config.kb_citations is True
    assert config.memory_top_k == 8
    assert config.web_search is True
    assert config.show_thinking is True
    assert config.web_citations is True
    assert config.web_error_feedback is True
    row = db.query(ChatConfig).filter(ChatConfig.id == config.id).first()
    assert row.kb_expansion == "1"
    assert row.kb_citations == "1"
    assert row.web_search == "1"
    assert row.show_thinking == "1"
    assert row.web_citations == "1"
    assert row.web_error_feedback == "1"


def test_create_without_user_id(db):
    with pytest.raises(UnauthorizedException):
        ChatConfigService(db).create_config(None, ChatConfigCreate(name="x", system_prompt="y"))


def test_create_invalid_kb(db):
    # 他人知识库（id=3 属于 user2）
    with pytest.raises(BusinessException):
        _create(db, kb_ids=[3])
    # 不存在/已删除的知识库
    with pytest.raises(BusinessException):
        _create(db, kb_ids=[1, 999])


def test_create_clears_default_exclusivity(db):
    """默认互斥：新默认配置会清除旧默认。"""
    first = _create(db, name="A", is_default=True)
    second = _create(db, name="B", is_default=True)
    db.expire_all()
    assert db.query(ChatConfig).filter(ChatConfig.id == first.id).first().is_default == "0"
    assert db.query(ChatConfig).filter(ChatConfig.id == second.id).first().is_default == "1"


def test_update_config(db):
    config = _create(db)
    updated = ChatConfigService(db).update_config(
        "user1", config.id, ChatConfigUpdate(name="智能客服", memory_rounds=20, kb_ids=[2])
    )
    assert updated.name == "智能客服"
    assert updated.memory_rounds == 20
    assert updated.kb_ids == [2]
    assert updated.kb_names == ["售后FAQ"]


def test_update_cancel_default(db):
    config = _create(db, is_default=True)
    updated = ChatConfigService(db).update_config("user1", config.id, ChatConfigUpdate(is_default=False))
    assert updated.is_default is False


def test_update_switch_default_exclusive(db):
    a = _create(db, name="A", is_default=True)
    b = _create(db, name="B", is_default=False)
    ChatConfigService(db).update_config("user1", b.id, ChatConfigUpdate(is_default=True))
    db.expire_all()
    assert db.query(ChatConfig).filter(ChatConfig.id == a.id).first().is_default == "0"
    assert db.query(ChatConfig).filter(ChatConfig.id == b.id).first().is_default == "1"


def test_list_configs(db):
    _create(db, name="客服A")
    _create(db, name="导购B", is_default=False)
    result = ChatConfigService(db).list_configs("user1", 1, 10)
    assert result["total"] == 2
    assert len(result["list"]) == 2
    # 默认配置置顶
    assert result["list"][0].is_default is True

    # 关键字过滤
    result = ChatConfigService(db).list_configs("user1", 1, 10, keyword="导购")
    assert result["total"] == 1
    assert result["list"][0].name == "导购B"

    # 状态过滤
    result = ChatConfigService(db).list_configs("user1", 1, 10, status="1")
    assert result["total"] == 0


def test_get_config_not_owned(db):
    config = _create(db)
    with pytest.raises(NotFoundException):
        ChatConfigService(db).get_config("user2", config.id)


def test_delete_config_fallback_default(db):
    """删除默认配置后自动回退为最新启用配置。"""
    a = _create(db, name="A", is_default=True)
    b = _create(db, name="B", is_default=False)
    ChatConfigService(db).delete_config("user1", a.id)
    db.expire_all()
    assert db.query(ChatConfig).filter(ChatConfig.id == a.id).first().delete_status == "1"
    assert db.query(ChatConfig).filter(ChatConfig.id == b.id).first().is_default == "1"


# ==================== 记忆向量库后端 ====================


def test_create_memory_vector_backend_auto(db):
    """未选择记忆向量库（auto）：按全局配置解析为实际后端并落库。"""
    config = _create(db, has_long_memory=True)
    assert config.memory_vector_backend == "chroma"
    row = db.query(ChatConfig).filter(ChatConfig.id == config.id).first()
    assert row.memory_vector_backend == "chroma"


def test_create_memory_vector_backend_explicit_chroma(db):
    """显式选择 Chroma 记忆向量库：创建成功并落库所选后端。"""
    config = _create(db, has_long_memory=True, memory_vector_backend="chroma")
    assert config.memory_vector_backend == "chroma"


def test_create_memory_vector_backend_explicit_milvus(db, monkeypatch):
    """显式选择 Milvus 记忆向量库且后端可用：创建成功并落库所选后端。"""
    monkeypatch.setattr(
        "app.services.ai.vector_store.validate_backend",
        lambda backend: "milvus" if backend == "milvus" else "chroma",
    )
    config = _create(db, has_long_memory=True, memory_vector_backend="milvus")
    assert config.memory_vector_backend == "milvus"


def test_create_memory_vector_backend_unavailable_rejected(db, monkeypatch):
    """显式选择不可用的记忆向量库后端：创建被拒绝并携带原因。"""
    from app.common.exceptions import ValidationFailedException

    reason = "Milvus 服务不可达（localhost:19530），请确认 Milvus 已部署并启动"

    def _unavailable(backend: str) -> str:
        if backend == "milvus":
            raise ValidationFailedException(reason)
        return "chroma"

    monkeypatch.setattr("app.services.ai.vector_store.validate_backend", _unavailable)
    with pytest.raises(ValidationFailedException) as exc:
        _create(db, has_long_memory=True, memory_vector_backend="milvus")
    assert reason in str(exc.value.message)
