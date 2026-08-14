"""操作审计日志服务层测试（sqlite 内存库，不触碰开发 MySQL）。

覆盖：
    - 分页查询（倒序）
    - 用户隔离（仅本人数据）
    - 关键字（模块/路径/操作人）过滤
    - 状态（成功/失败）与操作类型（新增/更新/删除）过滤
    - 缺少用户身份拒绝访问
    - 超期审计日志清理（保留策略 oper_log_retention_days，0=永久保留）
"""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.common.exceptions import UnauthorizedException
from app.core.config import settings
from app.db.base import Base
from app.middlewares.oper_log import _extract_error_message, _resolve_module, _safe_query
from app.models.oper_log import OperLog
from app.services.oper_log_service import OperLogService


@pytest.fixture()
def db():
    """sqlite 内存库会话：先手工建 ai_oper_log 表（INTEGER 主键，兼容 BigInteger 自增），
    再由 create_all 补齐其余表（已存在的表会被跳过）。"""
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE TABLE ai_oper_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id VARCHAR(50) NOT NULL,
                username VARCHAR(50),
                module VARCHAR(50) NOT NULL,
                action VARCHAR(50) NOT NULL,
                method VARCHAR(10) NOT NULL,
                path VARCHAR(200) NOT NULL,
                params VARCHAR(500),
                status VARCHAR(1) NOT NULL DEFAULT '0',
                error_message VARCHAR(1000),
                ip VARCHAR(50),
                duration_ms INTEGER NOT NULL DEFAULT 0,
                created_at DATETIME NOT NULL
            )
            """
        )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    engine.dispose()


def _add(db, user_id="user1", module="知识库", action="新增", status="0", username="admin", path="/v1/kb", **overrides):
    """直接插入一条审计记录（模拟 OperLogMiddleware 采集结果）。"""
    log = OperLog(
        user_id=user_id,
        username=username,
        module=module,
        action=action,
        method="POST" if action == "新增" else ("PUT" if action == "更新" else "DELETE"),
        path=path,
        params=None,
        status=status,
        error_message="创建失败" if status == "1" else None,
        ip="127.0.0.1",
        duration_ms=12,
    )
    for key, value in overrides.items():
        setattr(log, key, value)
    db.add(log)
    db.commit()
    return log.id


def test_list_pagination_desc(db):
    """分页 + 倒序（最新操作在前）。"""
    for _ in range(5):
        _add(db)
    result = OperLogService(db).list_logs("user1", 1, 2)
    assert result["total"] == 5
    assert len(result["list"]) == 2
    assert result["page"] == 1
    assert result["page_size"] == 2
    # 倒序：第一条 id 最大
    ids = [log.id for log in result["list"]]
    assert ids == sorted(ids, reverse=True)


def test_user_isolation(db):
    """用户隔离：只返回本人数据。"""
    _add(db, user_id="user1")
    _add(db, user_id="user1")
    _add(db, user_id="user2")
    assert OperLogService(db).list_logs("user1", 1, 10)["total"] == 2
    assert OperLogService(db).list_logs("user2", 1, 10)["total"] == 1


def test_keyword_filter(db):
    """关键字过滤：命中 模块/路径/操作人 任一即可。"""
    _add(db, module="知识库", path="/v1/kb")
    _add(db, module="AI配置", path="/v1/chat-configs", username="boss")
    result = OperLogService(db).list_logs("user1", 1, 10, keyword="知识库")
    assert result["total"] == 1
    result = OperLogService(db).list_logs("user1", 1, 10, keyword="/v1/chat")
    assert result["total"] == 1
    result = OperLogService(db).list_logs("user1", 1, 10, keyword="boss")
    assert result["total"] == 1
    result = OperLogService(db).list_logs("user1", 1, 10, keyword="不存在")
    assert result["total"] == 0


def test_status_and_action_filter(db):
    """状态与操作类型过滤。"""
    _add(db, action="新增", status="0")
    _add(db, action="删除", status="0")
    _add(db, action="更新", status="1")
    svc = OperLogService(db)
    assert svc.list_logs("user1", 1, 10, status="1")["total"] == 1
    assert svc.list_logs("user1", 1, 10, status="0")["total"] == 2
    assert svc.list_logs("user1", 1, 10, action="删除")["total"] == 1
    assert svc.list_logs("user1", 1, 10, action="新增", status="0")["total"] == 1


def test_list_without_user_id(db):
    """缺少用户身份：拒绝访问。"""
    with pytest.raises(UnauthorizedException):
        OperLogService(db).list_logs(None, 1, 10)
    with pytest.raises(UnauthorizedException):
        OperLogService(db).list_logs("", 1, 10)


def test_cleanup_expired(db):
    """超期审计日志清理：仅删除超过保留天数的记录，近期记录保留。"""
    _add(db, created_at=datetime.now() - timedelta(days=settings.oper_log_retention_days + 1))
    _add(db, created_at=datetime.now() - timedelta(days=1))  # 近期记录
    deleted = OperLogService(db).cleanup_expired()
    assert deleted == 1
    assert OperLogService(db).list_logs("user1", 1, 10)["total"] == 1


def test_cleanup_expired_keep_forever(db, monkeypatch):
    """保留策略 0（永久保留）时不做任何清理。"""
    _add(db, created_at=datetime.now() - timedelta(days=999))
    monkeypatch.setattr(settings, "oper_log_retention_days", 0)
    assert OperLogService(db).cleanup_expired() == 0
    assert OperLogService(db).list_logs("user1", 1, 10)["total"] == 1


# ==================== 中间件工具函数 ====================


def test_resolve_module():
    """路径前缀 -> 模块映射；未匹配归为 AI服务。"""
    assert _resolve_module("/v1/kb") == "知识库"
    assert _resolve_module("/v1/kb/10/documents") == "知识库"
    assert _resolve_module("/v1/documents/5/download") == "文档"
    assert _resolve_module("/v1/model-configs") == "模型配置"
    assert _resolve_module("/v1/chat-configs") == "AI配置"
    assert _resolve_module("/v1/memories") == "长期记忆"
    assert _resolve_module("/v1/web-search-configs") == "联网搜索配置"
    assert _resolve_module("/v1/others") == "AI服务"


def test_safe_query_masks_sensitive_keys():
    """查询串脱敏：敏感关键字（api_key/key/token 等）值掩码为 ***，其余原样。"""
    assert _safe_query("") is None
    assert _safe_query("page=1&page_size=10") == "page=1&page_size=10"
    masked = _safe_query("page=1&api_key=sk-123456&token=abc")
    assert "sk-123456" not in masked
    assert "abc" not in masked
    assert "api_key=***" in masked
    assert "token=***" in masked
    assert "page=1" in masked
    # 超长截断 500 字符
    long_query = _safe_query("a=" + "x" * 600)
    assert len(long_query) == 500


def test_extract_error_message():
    """统一错误结构 {code, message, data} 提取 message；非 JSON 截取原文。"""
    assert _extract_error_message('{"code": 403, "message": "余额不足", "data": null}'.encode("utf-8")) == "余额不足"
    assert _extract_error_message(b'{"detail": "other error"}') is None  # 无 message 字段
    assert _extract_error_message(b"plain text error") == "plain text error"
    assert _extract_error_message(b"") is None
