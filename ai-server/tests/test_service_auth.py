"""服务间认证（Service API Key）测试。

覆盖：
    - 信任模式（SERVICE_API_KEY 为空）：不校验密钥，请求不被认证层拦截
    - 认证模式（配置密钥后）：缺少 / 错误密钥抛 401；正确密钥通过认证
    - 集成级（依赖完整环境）：健康检查公开、OpenAPI 注入 X-Api-Key 安全方案

说明：
    - 认证核心逻辑为纯函数级测试，不依赖完整 app 启动（轻量、可独立运行）
    - 集成测试依赖 pymilvus 等 AI 重型依赖，缺依赖时自动跳过（目标环境 3.14 可运行）
"""
import pytest

from app.api.deps import verify_service_auth
from app.common.exceptions import UnauthorizedException
from app.core.config import settings

VALID_KEY = "test-service-key-0123456789"
INVALID_KEY = "wrong-key"


@pytest.fixture
def enable_auth(monkeypatch):
    """开启认证模式：注入 SERVICE_API_KEY。"""
    monkeypatch.setattr(settings, "service_api_key", VALID_KEY)
    yield
    monkeypatch.undo()


def test_trust_mode_without_key_passes_auth():
    """信任模式（未配置密钥）：不携带 X-Api-Key 也不抛认证异常。"""
    assert verify_service_auth(None) is None


def test_auth_missing_key(enable_auth):
    """认证模式：缺少密钥抛 401 认证异常。"""
    with pytest.raises(UnauthorizedException) as exc_info:
        verify_service_auth(None)
    assert "服务认证失败" in str(exc_info.value)


def test_auth_wrong_key(enable_auth):
    """认证模式：错误密钥抛 401 认证异常。"""
    with pytest.raises(UnauthorizedException):
        verify_service_auth(INVALID_KEY)


def test_auth_valid_key_passes(enable_auth):
    """认证模式：正确密钥通过认证。"""
    assert verify_service_auth(VALID_KEY) is None


# ==================== 集成级（依赖完整运行环境） ====================

try:  # 目标环境（Python 3.14 + AI 依赖）下运行；缺依赖时跳过
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    HAS_FULL_ENV = True
except ImportError:  # pragma: no cover - 本机缺少 AI 重型依赖（pymilvus 等）
    HAS_FULL_ENV = False


@pytest.mark.skipif(not HAS_FULL_ENV, reason="缺少 AI 重型依赖，跳过集成测试")
def test_health_public_no_auth():
    """健康检查是公开端点，无需认证密钥。"""
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.skipif(not HAS_FULL_ENV, reason="缺少 AI 重型依赖，跳过集成测试")
def test_openapi_injects_security_scheme(enable_auth):
    """OpenAPI：配置 SERVICE_API_KEY 后 /v1 接口声明 X-Api-Key 安全方案；/health 公开端点不声明。"""
    from app.main import app as app_main

    app_main.openapi_schema = None
    schema = client.get("/openapi.json").json()
    assert "ServiceApiKey" in schema["components"]["securitySchemes"]
    assert schema["paths"]["/v1/kb"]["get"]["security"] == [{"ServiceApiKey": []}]
    assert "security" not in schema["paths"]["/health"]["get"]
