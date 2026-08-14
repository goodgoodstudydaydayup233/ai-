"""日志接口参数校验回归测试（sqlite 内存库，不触碰开发 MySQL）。

背景：Node 网关 URLSearchParams 会把 undefined 过滤参数序列化为空字符串转发
（如 status=&action=&level=），此前 pattern 不允许空串导致 422。
本测试直接验证 FastAPI 参数校验层：空字符串过滤参数必须放行，非法值仍拒绝。
"""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_current_user, get_db
from app.api.v1 import file_log, oper_log
from app.db.base import Base


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """最小 FastAPI 应用（仅挂载日志路由）+ 临时日志文件 + 内存 sqlite。"""
    # 文件日志目录指向临时目录，并生成一条测试日志
    monkeypatch.setattr("app.core.config.settings.app_log_dir", str(tmp_path))
    (tmp_path / "app.log").write_text(
        "2026-08-10 14:00:00 | INFO | app.access | GET /v1/kb -> 200\n", encoding="utf-8"
    )

    # 共享单连接的 sqlite 内存库（StaticPool），保证跨会话可见建表结果
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    def override_get_current_user():
        # is_admin 键与网关透传的 X-Admin 解码结果保持一致（默认非超管）
        return {"user_id": "1", "username": "admin", "is_admin": False}

    app = FastAPI()
    app.include_router(oper_log.router)
    app.include_router(file_log.router)
    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_oper_logs_empty_filters_ok(client):
    """空字符串过滤参数（网关 URLSearchParams 序列化场景）不应 422。"""
    resp = client.get("/oper-logs?page=1&page_size=10&keyword=&status=&action=")
    assert resp.status_code == 200


def test_oper_logs_invalid_status_422(client):
    """非法 status 值（如 2）仍被拒绝。"""
    resp = client.get("/oper-logs?status=2")
    assert resp.status_code == 422


def test_file_logs_empty_filters_ok(client):
    """空 level/keyword 不应 422，且能正常返回日志行。"""
    resp = client.get("/file-logs?lines=200&keyword=&level=")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1


def test_file_logs_invalid_level_422(client):
    """非法 level 值（如 FOO）仍被拒绝。"""
    resp = client.get("/file-logs?level=FOO")
    assert resp.status_code == 422
