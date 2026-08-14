"""配置启动校验单元测试。"""
import pytest

from app.core.config import settings, validate_settings


class TestValidateSettings:
    """生产环境配置校验（企业级安全要求）。"""

    def test_development_passes(self, monkeypatch):
        """开发环境不做强制校验。"""
        monkeypatch.setattr(settings, "app_env", "development")
        validate_settings()  # 不应抛异常

    def test_production_rejects_default_password(self, monkeypatch):
        """生产环境禁止使用默认数据库密码。"""
        monkeypatch.setattr(settings, "app_env", "production")
        monkeypatch.setattr(settings, "mysql_password", "123456")
        with pytest.raises(RuntimeError, match="MYSQL_PASSWORD"):
            validate_settings()

    def test_production_requires_secret_key(self, monkeypatch):
        """生产环境要求显式配置模型配置加密密钥。"""
        monkeypatch.setattr(settings, "app_env", "production")
        monkeypatch.setattr(settings, "mysql_password", "real-password")
        monkeypatch.setattr(settings, "model_config_secret_key", "short")
        with pytest.raises(RuntimeError, match="MODEL_CONFIG_SECRET_KEY"):
            validate_settings()
