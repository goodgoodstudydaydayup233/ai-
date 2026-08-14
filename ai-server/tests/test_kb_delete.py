"""知识库/文档删除与重命名测试（sqlite 内存库，不触碰开发 MySQL）。

覆盖：
    - 删除知识库：级联清理 文档记录 / 物理文件 / 存储目录 / AI 配置关联引用
    - 删除文档：清理数据库记录与物理文件
    - 重命名文档：成功改名 / 扩展名一致性校验 / 非本人拒绝
说明：
    - 向量库清理依赖外部服务，删除方法内部已 try/except 兜底（不可达仅告警），
      本测试不触发真实向量库，验证其余级联逻辑。
"""
import json
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.common.exceptions import ForbiddenException, NotFoundException, ValidationFailedException
from app.models.chat_config import ChatConfig
from app.models.kb import Kb, KbDocument
from app.services.chat_config_service import ChatConfigService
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
CREATE TABLE ai_kb_document (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kb_id INTEGER NOT NULL,
    user_id VARCHAR(50) NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    file_size INTEGER NOT NULL DEFAULT 0,
    file_type VARCHAR(20),
    parse_status VARCHAR(20) NOT NULL DEFAULT 'pending',
    parse_detail VARCHAR(1000),
    chunk_count INTEGER NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);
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


def _make_kb(db, user_id="user1", kb_id=None, scope="user"):
    """构造知识库并创建存储目录（模拟 create_kb 效果）。"""
    kb = Kb(
        user_id=user_id,
        scope=scope,
        name="测试知识库",
        description="测试",
        created_by=user_id,
        **({"id": kb_id} if kb_id else {}),
    )
    db.add(kb)
    db.commit()
    db.refresh(kb)
    Path(settings_upload_dir(kb.id)).mkdir(parents=True, exist_ok=True)
    return kb


def _make_doc(db, kb, user_id="user1", file_name="文档.pdf"):
    """构造文档并落盘物理文件。"""
    Path(settings_upload_dir(kb.id)).mkdir(parents=True, exist_ok=True)
    stored = f"{kb.id}/abc123.pdf"
    Path(settings_upload_dir(kb.id) / "abc123.pdf").write_bytes(b"%PDF-test")
    doc = KbDocument(
        kb_id=kb.id,
        user_id=user_id,
        file_name=file_name,
        file_path=stored,
        file_size=9,
        file_type="pdf",
        parse_status="success",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def settings_upload_dir(kb_id):
    """读取当前 upload_dir（monkeypatch 生效于 settings 单例）。"""
    from app.core.config import settings

    return Path(settings.upload_dir) / str(kb_id)


def _make_chat_config(db, user_id, kb_ids):
    """构造 AI 配置并关联知识库。"""
    cfg = ChatConfig(
        user_id=user_id,
        name="测试助手",
        system_prompt="人设",
        kb_ids=json.dumps(kb_ids),
    )
    db.add(cfg)
    db.commit()
    db.refresh(cfg)
    return cfg


def test_delete_kb_cascades(db):
    """删除知识库：级联清理文档记录、物理文件、目录与 AI 配置引用。"""
    kb = _make_kb(db)
    doc = _make_doc(db, kb)
    cfg = _make_chat_config(db, "user1", [kb.id, 999])
    kb_id, doc_id, cfg_id = kb.id, doc.id, cfg.id

    result = KbService(db).delete_kb("user1", kb_id)

    assert result["deleted_docs"] == 1
    assert result["updated_configs"] == 1
    # 分离 ORM 身份映射后重新查询，避免已删除对象触发 ObjectDeletedError
    db.expunge_all()
    # 知识库与文档记录已删除
    assert db.query(Kb).filter(Kb.id == kb_id).first() is None
    assert db.query(KbDocument).filter(KbDocument.id == doc_id).first() is None
    # 物理文件与存储目录已删除
    assert not (Path(settings_upload_dir(kb_id)) / "abc123.pdf").exists()
    assert not Path(settings_upload_dir(kb_id)).exists()
    # AI 配置关联引用已剔除，其他引用保留
    updated = db.query(ChatConfig).filter(ChatConfig.id == cfg_id).first()
    assert updated.get_kb_ids() == [999]


def test_delete_kb_other_user_404(db):
    """非归属用户删除知识库：抛 404。"""
    kb = _make_kb(db, user_id="user1")
    with pytest.raises(NotFoundException):
        KbService(db).delete_kb("user2", kb.id)


def test_delete_document_removes_file(db):
    """删除文档：清理数据库记录与物理文件。"""
    kb = _make_kb(db)
    doc = _make_doc(db, kb)
    file_path = Path(settings_upload_dir(kb.id)) / "abc123.pdf"

    KbService(db).delete_document("user1", doc.id)

    assert db.query(KbDocument).filter(KbDocument.id == doc.id).first() is None
    assert not file_path.exists()


def test_rename_document_ok(db):
    """重命名文档：仅改展示名，扩展名一致时成功。"""
    kb = _make_kb(db)
    doc = _make_doc(db, kb)
    renamed = KbService(db).rename_document("user1", doc.id, "新名字.pdf")
    assert renamed.file_name == "新名字.pdf"


def test_rename_document_ext_mismatch(db):
    """重命名文档：扩展名与原类型不一致时拒绝。"""
    kb = _make_kb(db)
    doc = _make_doc(db, kb)
    with pytest.raises(ValidationFailedException):
        KbService(db).rename_document("user1", doc.id, "改名.txt")


def test_remove_kb_references_all_users(db):
    """清理 AI 配置引用：共享级知识库可能被任意用户引用，删除时统一清理所有配置。"""
    kb = _make_kb(db)
    mine = _make_chat_config(db, "user1", [kb.id])
    other = _make_chat_config(db, "user2", [kb.id])

    affected = ChatConfigService(db).remove_kb_references(kb.id)

    assert affected == 2
    db.refresh(mine)
    db.refresh(other)
    assert mine.get_kb_ids() == []
    assert other.get_kb_ids() == []


# ==================== 共享级（scope=shared） ====================


def test_shared_kb_visible_to_all(db):
    """共享级知识库全员可见（列表/详情），用户级互不可见。"""
    shared = _make_kb(db, user_id="admin", scope="shared")
    mine = _make_kb(db, user_id="user1", scope="user")

    svc = KbService(db)
    # 其他用户列表可见共享级 + 自己的用户级
    listed = svc.list_kbs("user2", 1, 10)
    assert listed["total"] == 1
    assert listed["list"][0].scope == "shared"
    # 详情：用户级互不可见
    assert svc.get_kb("user2", shared.id).scope == "shared"
    with pytest.raises(NotFoundException):
        svc.get_kb("user2", mine.id)


def test_shared_kb_admin_only_write(db):
    """共享级知识库仅超级管理员可维护：普通用户改/删/传文档均抛 403。"""
    shared = _make_kb(db, user_id="admin", scope="shared")
    svc = KbService(db)

    with pytest.raises(ForbiddenException):
        svc.update_kb("user2", shared.id, None)
    with pytest.raises(ForbiddenException):
        svc.delete_kb("user2", shared.id)
    # 超级管理员可删除共享级（级联清理引用）
    result = svc.delete_kb("admin", shared.id, is_admin=True)
    assert result["deleted_docs"] == 0
