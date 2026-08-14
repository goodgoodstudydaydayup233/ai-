"""长期记忆服务测试（不发起真实 LLM / Milvus 调用，覆盖 CRUD、归属校验与频率控制）。"""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.common.exceptions import BusinessException, NotFoundException, UnauthorizedException
from app.models.chat_config import ChatConfig
from app.models.memory import Memory
from app.schemas.memory import MemoryCreate, MemoryUpdate
from app.services.ai.memory_service import MemoryService


@pytest.fixture()
def db(monkeypatch):
    """sqlite 内存库会话：手工建 ai_memory / ai_memory_extract_state / ai_chat_config 表。"""
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE TABLE ai_memory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id VARCHAR(50) NOT NULL,
                chat_config_id INTEGER NOT NULL,
                content TEXT NOT NULL,
                category VARCHAR(50) NOT NULL DEFAULT 'general',
                importance INTEGER NOT NULL DEFAULT 50,
                source VARCHAR(20) NOT NULL DEFAULT 'manual',
                status VARCHAR(1) NOT NULL DEFAULT '0',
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
            CREATE TABLE ai_memory_extract_state (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id VARCHAR(50) NOT NULL,
                chat_config_id INTEGER NOT NULL,
                round_count INTEGER NOT NULL DEFAULT 0,
                last_extract_round INTEGER NOT NULL DEFAULT 0,
                last_extract_at DATETIME,
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL
            )
            """
        )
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
            "INSERT INTO ai_chat_config (user_id, name, system_prompt, memory_rounds, has_long_memory, memory_extract_interval, memory_isolated, status, created_at, updated_at) "
            "VALUES ('user1', '客服助手', '你是客服', 10, '1', 2, '1', '0', '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        )
    session = sessionmaker(bind=engine)()

    # 屏蔽向量化与 Milvus 真实调用，保证测试只验证业务逻辑
    monkeypatch.setattr(MemoryService, "_sync_vector", lambda self, uid, mem: None)
    monkeypatch.setattr(MemoryService, "_remove_vector", lambda self, mid: None)
    yield session
    session.close()
    engine.dispose()


def _create(db, user="user1", content="用户喜欢喝美式咖啡", config_id=1):
    return MemoryService(db).create_memory(
        user,
        MemoryCreate(
            chat_config_id=config_id,
            content=content,
            category="preference",
            importance=80,
        ),
    )


def test_create_memory(db):
    mem = _create(db)
    assert mem.id > 0
    assert mem.content == "用户喜欢喝美式咖啡"
    assert mem.category == "preference"
    assert mem.importance == 80
    assert mem.source == "manual"
    assert mem.status == "0"


def test_create_memory_config_not_exists(db):
    with pytest.raises(BusinessException):
        MemoryService(db).create_memory("user1", MemoryCreate(chat_config_id=999, content="x"))


def test_create_memory_missing_user(db):
    with pytest.raises(UnauthorizedException):
        MemoryService(db).create_memory("", MemoryCreate(chat_config_id=1, content="x"))


def test_list_memories_isolated_by_user(db):
    _create(db, "user1", "用户1的偏好")
    _create(db, "user2", "用户2的偏好")
    result = MemoryService(db).list_memories("user1", None, "")
    assert result["total"] == 1
    assert result["list"][0].content == "用户1的偏好"


def test_list_memories_admin_all_users(db):
    """管理员（is_admin=True）：不传 target_user_id 返回全部用户记忆，
    且每条附带归属 user_id 与 AI 配置名称（服务端关联返回）。"""
    _create(db, "user1", "用户1的偏好")
    _create(db, "user2", "用户2的偏好")
    result = MemoryService(db).list_memories("admin", None, "", is_admin=True)
    assert result["total"] == 2
    user_ids = {m.user_id for m in result["list"]}
    assert user_ids == {"user1", "user2"}
    # 配置名称由服务端关联返回，前端无需二次查询
    assert all(m.chat_config_name == "客服助手" for m in result["list"])


def test_list_memories_admin_filter_by_user(db):
    """管理员按 target_user_id 过滤：仅返回指定用户的记忆。"""
    _create(db, "user1", "用户1的偏好")
    _create(db, "user2", "用户2的偏好")
    result = MemoryService(db).list_memories(
        "admin", None, "", is_admin=True, target_user_id="user2"
    )
    assert result["total"] == 1
    assert result["list"][0].user_id == "user2"


def test_list_memories_normal_user_ignores_target(db):
    """普通用户即使传入 target_user_id 也仅返回本人数据（防越权）。"""
    _create(db, "user1", "用户1的偏好")
    _create(db, "user2", "用户2的偏好")
    result = MemoryService(db).list_memories("user1", None, "", target_user_id="user2")
    assert result["total"] == 1
    assert result["list"][0].user_id == "user1"


def test_list_memories_returns_vector_backend(db):
    """记忆列表/详情附带归属 AI 配置的向量库后端，管理页可见该条记忆来自 Chroma / Milvus。"""
    _create(db)
    detail = MemoryService(db).get_memory("user1", _create(db).id)
    assert detail.memory_vector_backend == "auto"  # DDL 默认值
    result = MemoryService(db).list_memories("user1", None, "")
    assert result["list"][0].memory_vector_backend == "auto"


def test_memory_backend_routes_by_config(db, monkeypatch):
    """记忆向量操作按归属 AI 配置选定的后端路由：同一用户下不同配置可分别使用 Milvus / Chroma。"""
    from app.services.ai import vector_store

    routed: list = []
    # 模拟真实 get_backend：None/空 视为 auto（按全局配置探测解析）
    monkeypatch.setattr(
        vector_store,
        "get_backend",
        lambda backend: (routed.append(backend) or ("auto" if backend in (None, "") else backend)),
    )

    from sqlalchemy import text

    db.execute(
        text(
            "INSERT INTO ai_chat_config (user_id, name, system_prompt, memory_rounds, has_long_memory,"
            " memory_isolated, memory_vector_backend, status, created_at, updated_at)"
            " VALUES ('user1', '配置A', '你是客服', 10, '1', '1', 'milvus', '0',"
            " '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        )
    )
    db.execute(
        text(
            "INSERT INTO ai_chat_config (user_id, name, system_prompt, memory_rounds, has_long_memory,"
            " memory_isolated, memory_vector_backend, status, created_at, updated_at)"
            " VALUES ('user1', '配置B', '你是客服', 10, '1', '1', 'chroma', '0',"
            " '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        )
    )
    db.commit()

    svc = MemoryService(db)
    assert svc._memory_backend(1) == "auto"  # 配置1（DDL 默认 auto）
    assert svc._memory_backend(2) == "milvus"  # 配置2 显式 Milvus
    assert svc._memory_backend(3) == "chroma"  # 配置3 显式 Chroma
    assert svc._memory_backend(999) == "auto"  # 配置不存在回退全局（None 由 get_backend 解析为 auto）
    # 三个已存在的配置均被精确路由，不互相污染；末位 None 表示配置不存在时交给全局解析
    assert routed == ["auto", "milvus", "chroma", None]


def test_admin_can_access_others_memory(db):
    """管理员可查看/维护他人记忆；普通用户访问他人记忆 404。"""
    mem = _create(db, "user2", "他人记忆")
    with pytest.raises(NotFoundException):
        MemoryService(db).get_memory("user1", mem.id)
    detail = MemoryService(db).get_memory("admin", mem.id, is_admin=True)
    assert detail.user_id == "user2"
    assert detail.content == "他人记忆"


def test_get_memory_not_owned(db):
    mem = _create(db, "user2", "他人记忆")
    with pytest.raises(NotFoundException):
        MemoryService(db).get_memory("user1", mem.id)


def test_update_memory(db):
    mem = _create(db)
    updated = MemoryService(db).update_memory(
        "user1", mem.id, MemoryUpdate(content="用户改喝拿铁", importance=90)
    )
    assert updated.content == "用户改喝拿铁"
    assert updated.importance == 90


def test_delete_memory(db):
    mem = _create(db)
    MemoryService(db).delete_memory("user1", mem.id)
    with pytest.raises(NotFoundException):
        MemoryService(db).get_memory("user1", mem.id)
    # 列表不再出现（软删过滤）
    assert MemoryService(db).list_memories("user1", None, "")["total"] == 0


def test_cleanup_expired(db):
    """过期记忆清理：超过保留天数软删，未过期记忆不受影响。"""
    # 配置 1 的保留天数改为 2 天
    config = db.query(ChatConfig).filter(ChatConfig.id == 1).first()
    config.memory_retention_days = 2
    db.commit()

    # 预置一条 3 天前的旧记忆（应被清理）
    old = Memory(
        user_id="user1",
        chat_config_id=1,
        content="三天前的旧记忆",
        source="manual",
        created_at=datetime.now() - timedelta(days=3),
    )
    db.add(old)
    db.commit()
    db.refresh(old)
    # 预置一条当天的新记忆（不应清理）
    fresh = _create(db, content="今天的新记忆")

    assert MemoryService(db).cleanup_expired() == 1

    db.expire_all()
    assert db.query(Memory).filter(Memory.id == old.id).first().delete_status == "1"
    assert db.query(Memory).filter(Memory.id == fresh.id).first().delete_status == "0"


def test_cleanup_expired_zero_retention(db):
    """memory_retention_days=0 表示永久保留，即使很旧也不清理。"""
    config = db.query(ChatConfig).filter(ChatConfig.id == 1).first()
    config.memory_retention_days = 0
    db.commit()

    old = Memory(
        user_id="user1",
        chat_config_id=1,
        content="永久保留的记忆",
        source="manual",
        created_at=datetime.now() - timedelta(days=365),
    )
    db.add(old)
    db.commit()
    db.refresh(old)

    assert MemoryService(db).cleanup_expired() == 0
    db.expire_all()
    assert db.query(Memory).filter(Memory.id == old.id).first().delete_status == "0"


def test_record_round_frequency(db):
    svc = MemoryService(db)
    # memory_extract_interval=2：第 1 轮不触发，第 2 轮触发，第 3 轮不触发
    assert svc.record_round("user1", 1) is False
    assert svc.record_round("user1", 1) is True
    assert svc.record_round("user1", 1) is False


def test_record_round_requires_long_memory(db):
    session = db
    other = ChatConfig(
        user_id="user1",
        name="无记忆配置",
        system_prompt="x",
        memory_rounds=10,
        has_long_memory="0",
        status="0",
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )
    session.add(other)
    session.commit()
    svc = MemoryService(db)
    # 未启用长期记忆：永不触发抽取
    assert svc.record_round("user1", other.id) is False


def test_parse_json_array():
    svc = MemoryService
    # 纯 JSON
    assert svc._parse_json_array('[{"content":"a","category":"preference","importance":80}]') == [
        {"content": "a", "category": "preference", "importance": 80}
    ]
    # markdown 代码块包裹
    raw = '```json\n[{"content":"b"}]\n```'
    assert svc._parse_json_array(raw) == [{"content": "b"}]
    # 前后噪声
    assert svc._parse_json_array('说明：[{"content":"c"}]') == [{"content": "c"}]
    # 空数组 / 非法
    assert svc._parse_json_array("[]") == []
    assert svc._parse_json_array("not json") == []


def test_duplicate_text_rejected(db, monkeypatch):
    """文本级去重：同一用户同一配置下相同内容不重复写入。"""
    svc = MemoryService(db)
    item = {"content": "用户喜欢猫", "category": "preference", "importance": 70}
    assert svc._add_if_new("user1", 1, item) is True
    assert svc._add_if_new("user1", 1, item) is False
    # 不同用户可各自拥有
    assert svc._add_if_new("user2", 1, item) is True
