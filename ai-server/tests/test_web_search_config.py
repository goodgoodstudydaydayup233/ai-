"""联网搜索配置服务层测试（sqlite 内存库，不触碰开发 MySQL）。

覆盖：
    - 创建：API Key 加密落库、响应脱敏、默认值生效
    - 关键字过滤 / 越权隔离（他人配置不可见）
    - 更新：api_key 留空不修改、明文不入库
    - 软删：删除后列表不可见
    - 共享级配置：仅超级管理员可维护、全员可见、未配置时回退
    - 用户偏好：共享回退开关默认启用
"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.common.crypto import decrypt_ciphertext
from app.common.exceptions import ForbiddenException, NotFoundException, UnauthorizedException, ValidationFailedException
from app.core.config import settings
from app.db.base import Base
from app.models.web_search_config import WebSearchConfig, WebSearchUserPref
from app.schemas.web_search_config import WebSearchConfigCreate, WebSearchConfigUpdate
from app.services.ai.web_search_service import WebSearchService
from app.services.web_search_config_service import WebSearchConfigService

SECRET = settings.model_config_secret_key


@pytest.fixture()
def db():
    """sqlite 内存库会话：先手工建 ai_web_search_config 表（INTEGER 主键、含 scope 列、user_id 可空），
    再由 create_all 补齐其余表（已存在的表会被跳过）。"""
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE TABLE ai_web_search_config (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id VARCHAR(50),
                scope VARCHAR(10) NOT NULL DEFAULT 'user',
                provider VARCHAR(50) NOT NULL DEFAULT 'bocha',
                api_key VARCHAR(500) NOT NULL,
                base_url VARCHAR(500),
                count INTEGER NOT NULL DEFAULT 5,
                freshness VARCHAR(20) NOT NULL DEFAULT 'noLimit',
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
        # 用户偏好表同样手工建表：sqlite 下 BigInteger 主键不自增，须用 INTEGER PRIMARY KEY
        conn.exec_driver_sql(
            """
            CREATE TABLE ai_web_search_user_pref (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id VARCHAR(50) NOT NULL,
                use_shared VARCHAR(1) NOT NULL DEFAULT '1',
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL,
                UNIQUE (user_id)
            )
            """
        )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    engine.dispose()


def _create(session, user_id="user1", api_key="bocha-secret-key-123", **overrides):
    data = {
        "provider": "bocha",
        "api_key": api_key,
        "count": 5,
        "freshness": "noLimit",
        "status": "0",
    }
    data.update(overrides)
    return WebSearchConfigService(session).create_config(user_id, WebSearchConfigCreate(**data))


def test_create_config_encrypts_and_masks(db):
    """创建：API Key 加密落库且响应脱敏，默认值生效。"""
    resp = _create(db)
    assert resp.id > 0
    assert resp.provider == "bocha"
    assert resp.count == 5
    assert resp.freshness == "noLimit"
    # 响应不返回明文
    assert resp.api_key != "bocha-secret-key-123"
    assert "*" in resp.api_key
    # 落库为密文，可解密还原
    row = db.query(WebSearchConfig).filter(WebSearchConfig.id == resp.id).first()
    assert row.api_key != "bocha-secret-key-123"
    assert decrypt_ciphertext(row.api_key, SECRET) == "bocha-secret-key-123"


def test_create_without_user_id(db):
    with pytest.raises(UnauthorizedException):
        WebSearchConfigService(db).create_config(None, WebSearchConfigCreate(api_key="k"))


def test_list_keyword_and_isolation(db):
    """关键字过滤 + 用户隔离：只返回本人数据。"""
    _create(db, user_id="user1", api_key="key-1", remark="博查搜索")
    _create(db, user_id="user1", api_key="key-2", remark="备用配置")
    _create(db, user_id="user2", api_key="key-3", remark="他人配置")

    result = WebSearchConfigService(db).list_configs("user1", 1, 10)
    assert result["total"] == 2

    result = WebSearchConfigService(db).list_configs("user1", 1, 10, keyword="备用")
    assert result["total"] == 1
    assert result["list"][0].remark == "备用配置"

    result = WebSearchConfigService(db).list_configs("user2", 1, 10)
    assert result["total"] == 1


def test_update_without_api_key_keeps_original(db):
    """更新：api_key 留空不修改；传入则重新加密。"""
    resp = _create(db)
    original_cipher = db.query(WebSearchConfig).filter(WebSearchConfig.id == resp.id).first().api_key

    svc = WebSearchConfigService(db)
    svc.update_config("user1", resp.id, WebSearchConfigUpdate(count=8, freshness="oneWeek"))
    row = db.query(WebSearchConfig).filter(WebSearchConfig.id == resp.id).first()
    assert row.api_key == original_cipher
    assert row.count == 8
    assert row.freshness == "oneWeek"

    svc.update_config("user1", resp.id, WebSearchConfigUpdate(api_key="new-key"))
    row = db.query(WebSearchConfig).filter(WebSearchConfig.id == resp.id).first()
    assert row.api_key != original_cipher
    assert decrypt_ciphertext(row.api_key, SECRET) == "new-key"


def test_cross_user_access_forbidden(db):
    """越权：他人配置不可查、不可改、不可删。"""
    resp = _create(db, user_id="user1")
    svc = WebSearchConfigService(db)
    with pytest.raises(NotFoundException):
        svc.get_config("user2", resp.id)
    with pytest.raises(NotFoundException):
        svc.update_config("user2", resp.id, WebSearchConfigUpdate(count=3))
    with pytest.raises(NotFoundException):
        svc.delete_config("user2", resp.id)


def test_soft_delete(db):
    """软删：删除后列表不可见，再次删除报 404。"""
    resp = _create(db)
    WebSearchConfigService(db).delete_config("user1", resp.id)
    result = WebSearchConfigService(db).list_configs("user1", 1, 10)
    assert result["total"] == 0
    with pytest.raises(NotFoundException):
        WebSearchConfigService(db).delete_config("user1", resp.id)


def test_list_current_none_and_provider_isolation(db):
    """当前配置列表：未配置返回 []; 多服务商各自保留最新一条；用户隔离。"""
    svc = WebSearchConfigService(db)
    assert svc.list_current("user1") == []

    # 同一服务商多记录：停用一条 + 启用一条（启用者较新），仅保留最新一条
    _create(db, user_id="user1", api_key="key-stop", status="1")
    _create(db, user_id="user1", api_key="key-active", status="0")
    _create(db, user_id="user1", api_key="tavily-key", provider="tavily", freshness="week")

    currents = svc.list_current("user1")
    assert [c.provider for c in currents] == ["bocha", "tavily"]  # provider 升序
    bocha = next(c for c in currents if c.provider == "bocha")
    assert "*" in bocha.api_key  # 仍脱敏
    assert bocha.status == "0"  # 保留最新（启用）那条
    assert decrypt_ciphertext(
        db.query(WebSearchConfig).filter(WebSearchConfig.id == bocha.id).first().api_key, SECRET
    ) == "key-active"

    # 用户隔离：他人配置不影响本人
    assert svc.list_current("user2") == []


def test_save_creates_when_missing(db):
    """保存：无配置时创建新配置，API Key 加密落库；再次保存按服务商更新不新增。"""
    svc = WebSearchConfigService(db)
    resp = svc.save("user1", WebSearchConfigUpdate(provider="bocha", api_key="first-key", count=3, freshness="oneDay"))
    assert resp.id > 0
    assert resp.count == 3
    assert decrypt_ciphertext(
        db.query(WebSearchConfig).filter(WebSearchConfig.id == resp.id).first().api_key, SECRET
    ) == "first-key"
    # 再次保存同服务商走更新，不新增记录
    svc.save("user1", WebSearchConfigUpdate(provider="bocha", count=6))
    currents = svc.list_current("user1")
    assert len(currents) == 1
    assert currents[0].count == 6
    assert currents[0].id == resp.id


def test_save_multi_provider_isolation(db):
    """保存：博查与 Tavily 各自独立 upsert，互不覆盖。"""
    svc = WebSearchConfigService(db)
    bocha = svc.save("user1", WebSearchConfigUpdate(provider="bocha", api_key="bocha-key"))
    tavily = svc.save("user1", WebSearchConfigUpdate(provider="tavily", api_key="tvly-key", freshness="week"))
    assert bocha.id != tavily.id

    # 更新 tavily 不影响 bocha
    svc.save("user1", WebSearchConfigUpdate(provider="tavily", count=8))
    currents = {c.provider: c for c in svc.list_current("user1")}
    assert set(currents.keys()) == {"bocha", "tavily"}
    assert currents["tavily"].count == 8
    assert currents["bocha"].count == 5


def test_save_requires_api_key_when_missing(db):
    """保存：无配置且 api_key 为空时拒绝。"""
    with pytest.raises(ValidationFailedException):
        WebSearchConfigService(db).save("user1", WebSearchConfigUpdate(provider="bocha", count=5))


def test_save_keeps_api_key_when_blank(db):
    """保存：已有配置且 api_key 留空时，不修改原 Key。"""
    resp = _create(db)
    original_cipher = db.query(WebSearchConfig).filter(WebSearchConfig.id == resp.id).first().api_key
    WebSearchConfigService(db).save("user1", WebSearchConfigUpdate(provider="bocha", status="1", count=9))
    row = db.query(WebSearchConfig).filter(WebSearchConfig.id == resp.id).first()
    assert row.api_key == original_cipher
    assert row.status == "1"
    assert row.count == 9


def test_delete_current(db):
    """清除当前配置：按服务商软删；未配置时 404；不影响其他服务商。"""
    svc = WebSearchConfigService(db)
    svc.save("user1", WebSearchConfigUpdate(provider="bocha", api_key="k1"))
    svc.save("user1", WebSearchConfigUpdate(provider="tavily", api_key="k2"))
    svc.delete_current("user1", "bocha")
    assert [c.provider for c in svc.list_current("user1")] == ["tavily"]
    with pytest.raises(NotFoundException):
        svc.delete_current("user1", "bocha")


# ==================== 共享级配置 ====================

def _add_shared(session, provider="bocha", api_key="shared-key-123", **overrides):
    data = {"provider": provider, "api_key": api_key, "count": 5, "freshness": "noLimit", "status": "0"}
    data.update(overrides)
    # provider 以显式参数为准（与路由路径参数语义一致）
    return WebSearchConfigService(session).save_shared(True, provider, WebSearchConfigUpdate(**data))


def test_shared_save_requires_admin(db):
    """共享配置仅超级管理员可维护：非管理员保存/删除抛 403。"""
    svc = WebSearchConfigService(db)
    with pytest.raises(ForbiddenException):
        svc.save_shared(False, "bocha", WebSearchConfigUpdate(api_key="k"))
    with pytest.raises(ForbiddenException):
        svc.delete_shared(False, "bocha")


def test_shared_save_and_visible_to_all(db):
    """管理员保存共享配置后：user_id 为空、Key 加密脱敏；任意用户 list_current 可见。"""
    resp = _add_shared(db)
    assert resp.scope == "shared"
    assert resp.id > 0
    assert "*" in resp.api_key  # 脱敏
    row = db.query(WebSearchConfig).filter(WebSearchConfig.id == resp.id).first()
    assert row.user_id is None
    assert decrypt_ciphertext(row.api_key, SECRET) == "shared-key-123"

    # 共享配置出现在任意用户 current 中（scope=shared）
    _add_shared(db, provider="tavily", api_key="tvly-shared")
    currents = WebSearchConfigService(db).list_current("other-user")
    assert [(c.scope, c.provider) for c in currents] == [("shared", "bocha"), ("shared", "tavily")]


def test_shared_save_update_and_delete(db):
    """共享配置 upsert：重复保存不新增；api_key 留空不修改；软删后不可见。"""
    svc = WebSearchConfigService(db)
    _add_shared(db, api_key="k1")
    svc.save_shared(True, "bocha", WebSearchConfigUpdate(count=8))
    rows = db.query(WebSearchConfig).filter(WebSearchConfig.scope == "shared").all()
    assert len(rows) == 1  # upsert 不新增
    assert rows[0].count == 8
    assert decrypt_ciphertext(rows[0].api_key, SECRET) == "k1"  # api_key 留空不修改

    svc.delete_shared(True, "bocha")
    remaining = db.query(WebSearchConfig).filter(WebSearchConfig.scope == "shared", WebSearchConfig.delete_status == "0").count()
    assert remaining == 0
    with pytest.raises(NotFoundException):
        svc.delete_shared(True, "bocha")


def test_shared_first_save_requires_key(db):
    """共享配置首次保存 api_key 必填。"""
    with pytest.raises(ValidationFailedException):
        WebSearchConfigService(db).save_shared(True, "bocha", WebSearchConfigUpdate(count=5))


# ==================== 用户偏好（共享回退开关） ====================

def test_pref_default_and_toggle(db):
    """偏好默认启用；可关闭/再开启；关闭落库 use_shared=0，重新启用删除偏好行回默认。"""
    svc = WebSearchConfigService(db)
    assert svc.get_pref("user1").use_shared is True
    assert svc.set_pref("user1", False).use_shared is False
    assert svc.get_pref("user1").use_shared is False
    row = db.query(WebSearchUserPref).filter(WebSearchUserPref.user_id == "user1").first()
    assert row is not None and row.use_shared == "0"

    assert svc.set_pref("user1", True).use_shared is True
    assert db.query(WebSearchUserPref).filter(WebSearchUserPref.user_id == "user1").first() is None


# ==================== 两级回退（联网搜索服务） ====================

def _active_providers(db, user_id):
    return sorted(c.provider for c in WebSearchService(db)._list_active_configs(user_id))


def test_fallback_to_shared_when_no_user_config(db):
    """用户级无配置 + 共享级已启用 → 回退使用共享配置。"""
    _add_shared(db, provider="bocha", api_key="shared-bocha")
    assert _active_providers(db, "user1") == ["bocha"]


def test_fallback_disabled_by_pref(db):
    """用户关闭共享回退 → 未配置时不再使用共享配置。"""
    _add_shared(db, provider="bocha", api_key="shared-bocha")
    WebSearchConfigService(db).set_pref("user1", False)
    assert _active_providers(db, "user1") == []


def test_user_config_overrides_shared(db):
    """用户级有该服务商配置（含停用）→ 不回退共享；未覆盖服务商仍回退。"""
    _add_shared(db, provider="bocha", api_key="shared-bocha")
    _add_shared(db, provider="tavily", api_key="shared-tavily")
    # 用户级 bocha 启用：bocha 用本人的，tavily 回退共享
    _create(db, user_id="user1", api_key="my-bocha")
    assert _active_providers(db, "user1") == ["bocha", "tavily"]
    # 用户级 bocha 停用（显式覆盖）：不再回退共享 bocha
    WebSearchConfigService(db).save("user1", WebSearchConfigUpdate(provider="bocha", status="1"))
    assert _active_providers(db, "user1") == ["tavily"]


def test_user_only_config_ignores_shared(db):
    """用户级已启用 bocha；共享 tavily 停用不参与回退。"""
    _create(db, user_id="user1", api_key="my-bocha")
    _add_shared(db, provider="tavily", api_key="shared-tavily", status="1")
    assert _active_providers(db, "user1") == ["bocha"]
