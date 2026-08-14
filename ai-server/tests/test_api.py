"""接口集成测试（TestClient 内存调用，不启动端口）。

覆盖：健康检查、统一异常结构（401/422）。
说明：上传安全相关已由单元测试覆盖；本文件测试不写库。
"""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"


def test_unauthorized_without_user_id():
    """缺少网关透传身份头时返回统一 401 结构。"""
    resp = client.post("/v1/kb", json={"name": "测试库"})
    assert resp.status_code == 401
    body = resp.json()
    assert body["code"] == 401
    assert body["message"]
    assert body["data"] is None


def test_validation_error_unified_structure():
    """请求参数校验失败返回统一 422 结构。"""
    resp = client.post("/v1/kb", json={"description": "缺少必填的 name"})
    assert resp.status_code == 422
    body = resp.json()
    assert body["code"] == 422
    assert body["message"]
    assert body["data"] is None
