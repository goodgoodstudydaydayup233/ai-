"""模型配置模块测试。

覆盖：
    - AES-256-GCM 加解密往返、随机 nonce、错误密钥/非法密文兜底
    - 敏感信息脱敏掩码
    - 服务层 CRUD（sqlite 内存库）：API Key 不落明文、默认模型互斥、
      关键字/服务商过滤、空 api_key 不修改、软删默认回退、越权隔离
"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.common.crypto import decrypt_ciphertext, encrypt_plaintext, mask_secret
from app.common.exceptions import BusinessException, ForbiddenException, NotFoundException
from app.core.config import settings
from app.db.base import Base
from app.models.model_config import ModelConfig
from app.models.model_provider import ModelProvider
from app.schemas.model_config import (
    ModelConfigCreate,
    ModelConfigUpdate,
    ModelProviderCreate,
    ModelProviderUpdate,
)
from app.services.model_config_service import ModelConfigService
from app.services.model_provider_service import ModelProviderService

SECRET = settings.model_config_secret_key


@pytest.fixture()
def db():
    """sqlite 内存库会话（仅用于本模块服务层测试，不触碰开发 MySQL）。

    注意：sqlite 对 BIGINT 主键不会自动递增（仅 INTEGER PRIMARY KEY 支持），
    故先以原生 SQL 手工建 ai_model_config / ai_model_provider 表（INTEGER 主键），
    再交由 create_all 补齐其余表（已存在的表会被跳过）。
    """
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE TABLE ai_model_config (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id VARCHAR(50) NOT NULL,
                scope VARCHAR(10) NOT NULL DEFAULT 'user',
                provider VARCHAR(50) NOT NULL,
                name VARCHAR(100) NOT NULL,
                model_name VARCHAR(100) NOT NULL,
                api_key VARCHAR(500) NOT NULL,
                base_url VARCHAR(500),
                is_default VARCHAR(1) NOT NULL DEFAULT '0',
                support_image VARCHAR(1) NOT NULL DEFAULT '0',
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
            CREATE TABLE ai_model_provider (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                provider VARCHAR(50) NOT NULL UNIQUE,
                label VARCHAR(100) NOT NULL,
                default_base_url VARCHAR(500),
                default_models TEXT,
                sort INTEGER NOT NULL DEFAULT 0,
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
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    # 初始化服务商种子数据（模型配置白名单依赖）
    ModelProviderService(session).ensure_seed()
    yield session
    session.close()
    engine.dispose()


def _create(db, user="u1", name="默认模型", provider="deepseek", model_name="deepseek-chat", api_key="sk-xxx", is_admin=False, **kw):
    svc = ModelConfigService(db)
    return svc.create_config(
        user,
        ModelConfigCreate(name=name, provider=provider, model_name=model_name, api_key=api_key, **kw),
        is_admin=is_admin,
    )


# ==================== 加密工具 ====================


def test_encrypt_decrypt_roundtrip():
    plain = "sk-abcdef1234567890"
    cipher = encrypt_plaintext(plain, SECRET)
    assert cipher != plain
    assert "sk-" not in cipher
    assert decrypt_ciphertext(cipher, SECRET) == plain


def test_encrypt_same_plaintext_differs():
    """相同明文两次加密结果不同（随机 nonce），防重放/模式分析。"""
    assert encrypt_plaintext("sk-same", SECRET) != encrypt_plaintext("sk-same", SECRET)


def test_decrypt_wrong_secret_returns_empty():
    cipher = encrypt_plaintext("sk-secret", SECRET)
    assert decrypt_ciphertext(cipher, "wrong-secret-000000000000") == ""


def test_decrypt_invalid_cipher_returns_empty():
    assert decrypt_ciphertext("not-a-base64!!", SECRET) == ""


def test_mask_secret():
    # 保留首 6 尾 4，中间以 * 填充，长度不变
    masked = mask_secret("sk-abcdef1234567890")
    assert masked.startswith("sk-abc")
    assert masked.endswith("7890")
    assert len(masked) == len("sk-abcdef1234567890")
    assert "abcdef" not in masked
    assert mask_secret("") == ""
    assert mask_secret("short") == "sh***"


# ==================== 服务层 ====================


def test_create_and_mask(db):
    resp = _create(db)
    assert resp.name == "默认模型"
    assert resp.is_default is False
    assert resp.api_key != "sk-xxx"
    assert "sk-xxx" not in resp.api_key
    # 库中存储的是密文，解密后可还原
    row = db.query(ModelConfig).first()
    assert row.api_key != "sk-xxx"
    assert decrypt_ciphertext(row.api_key, SECRET) == "sk-xxx"


def test_default_exclusive(db):
    _create(db, name="A", is_default=True)
    _create(db, name="B", is_default=True)
    # 先清除会话缓存，确保读到数据库最新值（B 抢占后 A 应被置 0）
    db.expire_all()
    rows = db.query(ModelConfig).all()
    assert sum(1 for r in rows if r.is_default == "1") == 1
    assert db.query(ModelConfig).filter(ModelConfig.name == "B").first().is_default == "1"
    assert db.query(ModelConfig).filter(ModelConfig.name == "A").first().is_default == "0"


def test_invalid_provider(db):
    with pytest.raises(BusinessException):
        _create(db, provider="not-exist")


def test_list_filter(db):
    _create(db, name="生产模型", model_name="gpt-4o", provider="openai")
    _create(db, name="测试模型", model_name="deepseek-chat", provider="deepseek")
    svc = ModelConfigService(db)
    assert svc.list_configs("u1", 1, 10)["total"] == 2
    assert svc.list_configs("u1", 1, 10, keyword="gpt")["total"] == 1
    assert svc.list_configs("u1", 1, 10, provider="deepseek")["total"] == 1


def test_update_keep_api_key_when_blank(db):
    cfg = _create(db)
    svc = ModelConfigService(db)
    updated = svc.update_config("u1", cfg.id, ModelConfigUpdate(name="改名"))
    assert updated.name == "改名"
    row = db.query(ModelConfig).filter(ModelConfig.id == cfg.id).first()
    assert decrypt_ciphertext(row.api_key, SECRET) == "sk-xxx"


def test_update_api_key(db):
    cfg = _create(db)
    svc = ModelConfigService(db)
    svc.update_config("u1", cfg.id, ModelConfigUpdate(api_key="sk-new"))
    row = db.query(ModelConfig).filter(ModelConfig.id == cfg.id).first()
    assert decrypt_ciphertext(row.api_key, SECRET) == "sk-new"


def test_delete_soft_and_default_fallback(db):
    first = _create(db, name="A", is_default=True)
    second = _create(db, name="B")
    svc = ModelConfigService(db)
    svc.delete_config("u1", first.id)
    assert db.query(ModelConfig).filter(ModelConfig.id == first.id).first().delete_status == "1"
    # 默认自动回退给剩余启用配置
    assert db.query(ModelConfig).filter(ModelConfig.id == second.id).first().is_default == "1"


def test_not_found_other_user(db):
    cfg = _create(db, user="u1")
    svc = ModelConfigService(db)
    with pytest.raises(NotFoundException):
        svc.get_config("u2", cfg.id)


# ==================== 共享级（scope=shared） ====================


def test_shared_config_requires_admin(db):
    """非超级管理员创建共享级模型配置：抛 403。"""
    with pytest.raises(ForbiddenException):
        _create(db, user="u1", scope="shared", is_admin=False)
    # 超级管理员可创建多条共享级配置
    shared_a = _create(db, user="admin", name="共享A", scope="shared", is_admin=True)
    shared_b = _create(db, user="admin", name="共享B", scope="shared", is_admin=True)
    assert shared_a.scope == "shared"
    assert shared_b.scope == "shared"


def test_shared_config_visible_to_all(db):
    """共享级配置对任意用户可见可用（列表与详情），且归属创建者。"""
    shared = _create(db, user="admin", name="平台模型", scope="shared", is_admin=True)
    svc = ModelConfigService(db)
    # 其他用户列表可见
    assert svc.list_configs("u2", 1, 10)["total"] == 1
    assert svc.list_configs("u2", 1, 10)["list"][0].scope == "shared"
    # 其他用户可读取详情
    assert svc.get_config("u2", shared.id).name == "平台模型"
    # 用户级互不可见（u1 的配置 u2 看不到）
    _create(db, user="u1", name="我的模型")
    assert svc.list_configs("u2", 1, 10)["total"] == 1


def test_shared_config_cannot_be_default(db):
    """共享级模型配置不可设为默认（默认模型仅限用户级）。"""
    with pytest.raises(BusinessException):
        _create(db, user="admin", name="共享默认", scope="shared", is_default=True, is_admin=True)


def test_shared_config_admin_only_write(db):
    """共享级配置仅超级管理员可改/删：普通用户改/删抛 403。"""
    shared = _create(db, user="admin", name="平台模型", scope="shared", is_admin=True)
    svc = ModelConfigService(db)
    with pytest.raises(ForbiddenException):
        svc.update_config("u2", shared.id, ModelConfigUpdate(name="越权改名"))
    with pytest.raises(ForbiddenException):
        svc.delete_config("u2", shared.id)
    # 超级管理员可改
    updated = svc.update_config("admin", shared.id, ModelConfigUpdate(name="新名字"), is_admin=True)
    assert updated.name == "新名字"
    # 超级管理员设默认同样被拒（共享级恒 0）
    with pytest.raises(BusinessException):
        svc.update_config("admin", shared.id, ModelConfigUpdate(is_default=True), is_admin=True)


def test_providers_meta(db):
    """种子数据 + 启用列表下拉（读库而非代码常量）。"""
    options = ModelProviderService(db).list_active()
    values = [o.value for o in options]
    assert "openai" in values
    assert "deepseek" in values
    deepseek = next(o for o in options if o.value == "deepseek")
    assert deepseek.label == "DeepSeek"
    assert "deepseek-chat" in deepseek.default_models


# ==================== 服务商字典管理 ====================


def test_provider_seed_idempotent(db):
    """种子数据幂等：重复 ensure_seed 不重复写入。"""
    svc = ModelProviderService(db)
    svc.ensure_seed()
    assert len(svc.list_managed()) == 6


def test_provider_create_and_update(db):
    svc = ModelProviderService(db)
    created = svc.create(
        ModelProviderCreate(
            provider="moonshot",
            label="月之暗面（Kimi）",
            default_base_url="https://api.moonshot.cn/v1",
            default_models=["moonshot-v1-8k", "moonshot-v1-32k"],
            sort=7,
        )
    )
    assert created.provider == "moonshot"
    assert created.default_models == ["moonshot-v1-8k", "moonshot-v1-32k"]
    # JSON 存储校验
    row = db.query(ModelProvider).filter(ModelProvider.provider == "moonshot").first()
    assert '"moonshot-v1-8k"' in row.default_models

    updated = svc.update(created.id, ModelProviderUpdate(label="Kimi", default_models=["kimi-latest"]))
    assert updated.label == "Kimi"
    assert updated.default_models == ["kimi-latest"]


def test_model_config_support_image(db):
    """多模态能力由模型配置自身决定：新建时设置，编辑时可改，默认不支持。"""
    # 未指定 support_image 默认不支持
    resp = _create(db, name="文本模型", provider="deepseek", model_name="deepseek-chat")
    assert resp.support_image is False
    # 新建时指定支持图片输入（多模态模型）
    resp2 = _create(db, name="视觉模型", provider="deepseek", model_name="qwen-vl-plus", support_image="1")
    assert resp2.support_image is True
    # 编辑时切换开关
    updated = ModelConfigService(db).update_config(
        "u1", resp.id, ModelConfigUpdate(support_image="1")
    )
    assert updated.support_image is True
    resp3 = ModelConfigService(db).get_config("u1", resp.id)
    assert resp3.support_image is True


def test_provider_create_duplicate(db):
    svc = ModelProviderService(db)
    with pytest.raises(BusinessException):
        svc.create(ModelProviderCreate(provider="deepseek", label="重复"))


def test_provider_disable_blocks_whitelist(db):
    """停用服务商后，新建模型配置白名单校验不通过。"""
    svc = ModelProviderService(db)
    row = db.query(ModelProvider).filter(ModelProvider.provider == "deepseek").first()
    svc.update(row.id, ModelProviderUpdate(status="1"))
    assert svc.exists_active("deepseek") is False
    with pytest.raises(BusinessException):
        _create(db)


def test_provider_delete_soft(db):
    """软删服务商后，从启用列表移除，但历史模型配置不受影响。"""
    svc = ModelProviderService(db)
    row = db.query(ModelProvider).filter(ModelProvider.provider == "custom").first()
    svc.delete(row.id)
    assert svc.exists_active("custom") is False
    assert db.query(ModelProvider).filter(ModelProvider.provider == "custom").first().delete_status == "1"


def test_provider_not_found(db):
    svc = ModelProviderService(db)
    with pytest.raises(NotFoundException):
        svc.update(99999, ModelProviderUpdate(label="不存在"))
