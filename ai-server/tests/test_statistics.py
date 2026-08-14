"""统计服务测试（sqlite 内存库，不触碰开发 MySQL）。

覆盖：
    - apply_event 事件计数：同人同日累加 / 跨用户隔离 / 无身份不计数
    - get_summary 统计总览：普通用户本人维度 / 超管全局维度（快照 + 事件）
    - get_by_user 按用户统计：普通用户 403 / 超管聚合（共享级归创建者）
    - get_trend 趋势：近 N 日升序、缺数据日补 0、用户隔离
"""
from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.common.exceptions import ForbiddenException
from app.db.base import Base
from app.models.chat_config import ChatConfig
from app.models.kb import Kb, KbDocument
from app.models.memory import Memory
from app.models.model_config import ModelConfig
from app.models.oper_log import OperLog
from app.models.statistics import StatDaily
from app.models.web_search_config import WebSearchConfig
from app.services.statistics_service import StatisticsService, apply_event


@pytest.fixture()
def db():
    """sqlite 内存库会话：先手工建 ai_stat_daily（INTEGER 自增主键，兼容 BigInteger 自增），
    再由 create_all 补齐其余表（已存在的表会被跳过）。"""
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE TABLE ai_stat_daily (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id VARCHAR(50) NOT NULL,
                username VARCHAR(50),
                metric VARCHAR(50) NOT NULL,
                stat_date DATE NOT NULL,
                count INTEGER NOT NULL DEFAULT 0,
                updated_at DATETIME NOT NULL
            )
            """
        )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    engine.dispose()


# ==================== 测试数据辅助 ====================


def _add_kb(db, id, user_id, scope="user", delete_status="0"):
    db.add(Kb(id=id, user_id=user_id, scope=scope, name=f"知识库{id}", delete_status=delete_status))
    db.commit()


def _add_doc(db, id, kb_id, user_id, parse_status="success", file_size=100):
    db.add(
        KbDocument(
            id=id,
            kb_id=kb_id,
            user_id=user_id,
            file_name=f"文档{id}.md",
            file_path=f"{kb_id}/d{id}.md",
            file_size=file_size,
            file_type="md",
            parse_status=parse_status,
        )
    )
    db.commit()


def _add_model(db, id, user_id, scope="user", delete_status="0"):
    db.add(
        ModelConfig(
            id=id, user_id=user_id, scope=scope, provider="openai",
            name=f"模型{id}", model_name="gpt-4o", api_key="enc", delete_status=delete_status,
        )
    )
    db.commit()


def _add_chat_config(db, id, user_id, delete_status="0"):
    db.add(ChatConfig(id=id, user_id=user_id, name=f"AI{id}", system_prompt="你好", delete_status=delete_status))
    db.commit()


def _add_memory(db, id, user_id, delete_status="0"):
    db.add(Memory(id=id, user_id=user_id, chat_config_id=1, content=f"记忆{id}", delete_status=delete_status))
    db.commit()


def _add_web_config(db, id, user_id, scope="user", delete_status="0"):
    db.add(
        WebSearchConfig(id=id, user_id=user_id, scope=scope, provider="bocha", api_key="enc", delete_status=delete_status)
    )
    db.commit()


def _add_oper_log(db, id, user_id):
    db.add(OperLog(id=id, user_id=user_id, module="知识库", action="新增", method="POST", path="/v1/kb", status="0", duration_ms=1))
    db.commit()


def _add_stat(db, id, user_id, metric, stat_date, count):
    db.add(
        StatDaily(
            id=id, user_id=user_id, username=user_id, metric=metric,
            stat_date=stat_date, count=count,
        )
    )
    db.commit()


# ==================== apply_event ====================


def test_apply_event_accumulates_same_day(db):
    """同人同日重复计数：累加到同一行。"""
    apply_event(db, "user1", "张三", "chat")
    apply_event(db, "user1", "张三", "chat")
    rows = db.query(StatDaily).all()
    assert len(rows) == 1
    assert rows[0].count == 2
    assert rows[0].metric == "chat"
    assert rows[0].stat_date == date.today()


def test_apply_event_user_isolation(db):
    """不同用户各自计数，互不影响。"""
    apply_event(db, "user1", "张三", "chat")
    apply_event(db, "user2", "李四", "chat")
    assert db.query(StatDaily).count() == 2
    u1 = db.query(StatDaily).filter(StatDaily.user_id == "user1").one()
    assert u1.count == 1


def test_apply_event_ignores_no_identity_and_bad_metric(db):
    """无身份（user_id 为空）或非法指标不计数。"""
    apply_event(db, None, None, "chat")
    apply_event(db, "", None, "chat")
    apply_event(db, "user1", "张三", "invalid_metric")
    assert db.query(StatDaily).count() == 0


# ==================== get_summary ====================


def _seed_summary_data(db):
    """构造统计总览测试数据。"""
    # 知识库：user1 两条用户级 + admin 一条共享级；user2 一条用户级
    _add_kb(db, 1, "user1", "user")
    _add_kb(db, 2, "user1", "user")
    _add_kb(db, 3, "user2", "user")
    _add_kb(db, 4, "admin", "shared")
    _add_kb(db, 5, "user1", "user", delete_status="1")  # 已删除不计
    # 文档：user1 三份（2 success + 1 pending），user2 一份 success
    _add_doc(db, 1, 1, "user1", "success", 100)
    _add_doc(db, 2, 1, "user1", "success", 200)
    _add_doc(db, 3, 1, "user1", "pending", 300)
    _add_doc(db, 4, 3, "user2", "success", 500)
    # 模型配置：user1 一条用户级 + admin 一条共享级
    _add_model(db, 1, "user1", "user")
    _add_model(db, 2, "admin", "shared")
    # AI 配置 / 记忆 / 联网搜索配置 / 操作日志
    _add_chat_config(db, 1, "user1")
    _add_memory(db, 1, "user1")
    _add_web_config(db, 1, "user1", "user")
    _add_web_config(db, 2, None, "shared")  # 共享级联网搜索配置 user_id 为空
    _add_oper_log(db, 1, "user1")
    _add_oper_log(db, 2, "user2")
    # 事件：user1 对话 3 次、联网搜索 1 次、检索 2 次；user2 对话 1 次
    _add_stat(db, 1, "user1", "chat", date.today(), 3)
    _add_stat(db, 2, "user1", "web_search", date.today(), 1)
    _add_stat(db, 3, "user1", "kb_search", date.today(), 2)
    _add_stat(db, 4, "user2", "chat", date.today(), 1)


def test_summary_user_dimension(db):
    """普通用户：本人维度（共享级资源归属创建者，不计入本人）。"""
    _seed_summary_data(db)
    result = StatisticsService(db).get_summary("user1", is_admin=False)
    assert result.scope == "user"
    snap = result.snapshot
    assert snap.kb_total == 2 and snap.kb_user == 2 and snap.kb_shared == 0
    assert snap.document_total == 3
    assert snap.document_success == 2 and snap.document_pending == 1
    assert snap.document_size_total == 600
    assert snap.model_config_total == 1 and snap.model_config_shared == 0
    assert snap.chat_config_total == 1
    assert snap.memory_total == 1
    assert snap.web_search_config_total == 1 and snap.web_search_config_shared == 0
    assert snap.oper_log_total == 1
    assert result.event.chat_total == 3
    assert result.event.web_search_total == 1
    assert result.event.kb_search_total == 2


def test_summary_global_dimension(db):
    """超级管理员：全局维度（全部未删除数据与全部事件）。"""
    _seed_summary_data(db)
    result = StatisticsService(db).get_summary("admin", is_admin=True)
    assert result.scope == "global"
    snap = result.snapshot
    assert snap.kb_total == 4 and snap.kb_shared == 1
    assert snap.document_total == 4
    assert snap.document_size_total == 1100
    assert snap.model_config_total == 2 and snap.model_config_shared == 1
    assert snap.chat_config_total == 1
    assert snap.memory_total == 1
    assert snap.web_search_config_total == 2 and snap.web_search_config_shared == 1
    assert snap.oper_log_total == 2
    assert result.event.chat_total == 4
    assert result.event.web_search_total == 1
    assert result.event.kb_search_total == 2


# ==================== get_by_user ====================


def test_by_user_forbidden_for_normal_user(db):
    """普通用户调用按用户统计：403。"""
    _seed_summary_data(db)
    with pytest.raises(ForbiddenException):
        StatisticsService(db).get_by_user(is_admin=False)


def test_by_user_admin_aggregation(db):
    """超管按用户统计：资源按归属（共享级归创建者），事件按操作人。"""
    _seed_summary_data(db)
    result = StatisticsService(db).get_by_user(is_admin=True)
    by_user = {item.user_id: item for item in result.list}
    assert result.total == 3  # user1 / user2 / admin
    # user1：2 知识库 + 3 文档 + 1 模型配置 + 1 AI配置 + 1 记忆 + 1 搜索配置 + 1 操作日志
    u1 = by_user["user1"]
    assert u1.username == "user1"
    assert u1.kb_total == 2 and u1.kb_shared == 0
    assert u1.document_total == 3
    assert u1.model_config_total == 1 and u1.model_config_shared == 0
    assert u1.chat_config_total == 1
    assert u1.memory_total == 1
    assert u1.web_search_config_total == 1
    assert u1.oper_log_total == 1
    assert u1.chat_total == 3 and u1.web_search_total == 1 and u1.kb_search_total == 2
    # admin：1 共享级知识库 + 1 共享级模型配置（共享级搜索配置 user_id 为空不计入）
    admin = by_user["admin"]
    assert admin.kb_total == 1 and admin.kb_shared == 1
    assert admin.model_config_total == 1 and admin.model_config_shared == 1
    assert admin.kb_search_total == 0


# ==================== get_trend ====================


def test_trend_fills_missing_days(db):
    """趋势：近 N 日升序，缺数据日补 0。"""
    _add_stat(db, 1, "user1", "chat", date.today(), 5)
    _add_stat(db, 2, "user1", "chat", date.today(), 2)  # 同人同日多条合并
    result = StatisticsService(db).get_trend("user1", is_admin=True, metric="chat", days=7)
    assert result.metric == "chat"
    assert result.days == 7
    assert len(result.list) == 7
    # 升序且末尾为今天
    dates = [p.date for p in result.list]
    assert dates == sorted(dates)
    assert dates[-1] == date.today()
    # 今天累计 7，其余补 0
    assert result.list[-1].count == 7
    assert sum(1 for p in result.list if p.count == 0) == 6


def test_trend_user_isolation(db):
    """趋势用户隔离：普通用户只看本人事件，超管看全局。"""
    _add_stat(db, 1, "user1", "chat", date.today(), 3)
    _add_stat(db, 2, "user2", "chat", date.today(), 2)
    user_trend = StatisticsService(db).get_trend("user1", is_admin=False, metric="chat", days=7)
    assert user_trend.scope == "user"
    assert user_trend.list[-1].count == 3
    global_trend = StatisticsService(db).get_trend("user1", is_admin=True, metric="chat", days=7)
    assert global_trend.scope == "global"
    assert global_trend.list[-1].count == 5
