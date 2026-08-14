"""统计服务（AI 领域数据统计）。

职责边界（用户明确要求注意 ai-server 职能边界）：
    - 仅统计 ai-server 自身领域数据：知识库/文档/模型配置/AI 助手配置/长期记忆/
      联网搜索配置/操作审计日志（快照型，实时聚合），以及 对话/联网搜索/知识库检索
      次数（事件型，ai_stat_daily 按日累计）
    - 不涉及网关侧系统数据（用户数/角色数/登录量等），那属于 Node 网关自管库

指标分类：
    - 快照型：直接 COUNT/SUM 业务表（各表按 delete_status='0' 过滤；文档无该列，
      随知识库硬删除，直接统计全部）
    - 事件型：对话正常完成、实际执行联网搜索、实际执行知识库向量检索时，
      apply_event() 按 (user_id, metric, stat_date) upsert 累加

维度：
    - 普通用户：本人维度（scope=user），统计归属本人的数据与本人操作的事件
    - 超级管理员：全局维度（scope=global），统计全部未删除数据与全部事件；
      按用户统计（get_by_user）仅超管可调

共享级归属说明：
    - 共享级知识库/模型配置/联网搜索配置的 user_id 存创建者（超级管理员），
      因此按用户统计时，共享级条目计入创建者名下
"""
from collections import defaultdict
from datetime import date, timedelta
from typing import Dict, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.common.exceptions import ForbiddenException
from app.models.chat_config import ChatConfig
from app.models.kb import Kb, KbDocument
from app.models.memory import Memory
from app.models.model_config import ModelConfig
from app.models.oper_log import OperLog
from app.models.statistics import StatDaily
from app.models.web_search_config import WebSearchConfig
from app.schemas.statistics import (
    EventStats,
    SnapshotStats,
    StatsByUserResponse,
    StatsSummaryResponse,
    StatsTrendResponse,
    TrendPoint,
    UserStatsItem,
)

# 事件型指标标识（与 ai_stat_daily.metric 对齐）
METRIC_CHAT = "chat"
METRIC_WEB_SEARCH = "web_search"
METRIC_KB_SEARCH = "kb_search"
EVENT_METRICS = (METRIC_CHAT, METRIC_WEB_SEARCH, METRIC_KB_SEARCH)

# 作用域
SCOPE_USER = "user"
SCOPE_SHARED = "shared"


def apply_event(db: Session, user_id: Optional[str], username: Optional[str], metric: str) -> None:
    """事件计数埋点：按 (user_id, metric, 当天) upsert 累加。

    使用示例（对话正常完成/实际执行联网搜索/知识库检索后调用）：
        apply_event(db, user_id, username, "chat")

    Args:
        user_id:    操作者（网关透传 X-User-Id）；为空（无身份的内部调用）不计数
        username:   操作者名（冗余存储便于展示）
        metric:     指标标识：chat / web_search / kb_search
    """
    if not user_id or metric not in EVENT_METRICS:
        return
    today = date.today()
    row = (
        db.query(StatDaily)
        .filter(
            StatDaily.user_id == user_id,
            StatDaily.metric == metric,
            StatDaily.stat_date == today,
        )
        .one_or_none()
    )
    if row is None:
        db.add(
            StatDaily(
                user_id=user_id,
                username=username,
                metric=metric,
                stat_date=today,
                count=1,
            )
        )
    else:
        row.count = (row.count or 0) + 1
        if username:
            row.username = username
    db.commit()


class StatisticsService:
    """AI 领域统计服务，依赖 SQLAlchemy 会话。"""

    def __init__(self, db: Session):
        self.db = db

    # ==================== 统计总览 ====================

    def get_summary(self, user_id: str, is_admin: bool) -> StatsSummaryResponse:
        """统计总览：快照型指标 + 事件型指标总量。

        Args:
            user_id:  当前用户（网关透传）
            is_admin: 是否超级管理员（True 返回全局维度，False 返回本人维度）
        """
        scope = "global" if is_admin else "user"
        cond_user: Optional[str] = None if is_admin else user_id
        snapshot = self._snapshot(cond_user)
        event = self._event_totals(cond_user)
        return StatsSummaryResponse(scope=scope, snapshot=snapshot, event=event)

    # ==================== 按用户统计（超管） ====================

    def get_by_user(self, is_admin: bool) -> StatsByUserResponse:
        """按用户统计列表（仅超级管理员，普通用户 403）。

        聚合所有在 AI 领域有数据/操作记录的用户，每个用户一行：
            - 快照：该用户归属的资源数量（共享级条目归创建者/超管）
            - 事件：该用户实际触发的操作次数
        """
        if not is_admin:
            raise ForbiddenException("仅超级管理员可查看按用户统计")
        # 各业务表按 (user_id, scope) 分组计数，合并为 {user_id: 计数字典}
        merged: Dict[str, Dict[str, int]] = defaultdict(dict)

        def add(uid: str, key: str, val: int) -> None:
            if val:
                merged[uid][key] = merged[uid].get(key, 0) + val

        # 知识库（含共享级拆分）
        for uid, total, shared in self._group_user_counts(
            Kb, Kb.delete_status == "0", user_col=Kb.user_id, scope_col=Kb.scope
        ):
            add(uid, "kb_total", total)
            add(uid, "kb_shared", shared)
        # 文档（文档无 delete_status 列，随知识库硬删除，直接统计全部）
        for uid, total, _ in self._group_user_counts(
            KbDocument, user_col=KbDocument.user_id
        ):
            add(uid, "document_total", total)
        # 模型配置（含共享级拆分）
        for uid, total, shared in self._group_user_counts(
            ModelConfig, ModelConfig.delete_status == "0", user_col=ModelConfig.user_id, scope_col=ModelConfig.scope
        ):
            add(uid, "model_config_total", total)
            add(uid, "model_config_shared", shared)
        # AI 助手配置
        for uid, total, _ in self._group_user_counts(
            ChatConfig, ChatConfig.delete_status == "0", user_col=ChatConfig.user_id
        ):
            add(uid, "chat_config_total", total)
        # 长期记忆
        for uid, total, _ in self._group_user_counts(
            Memory, Memory.delete_status == "0", user_col=Memory.user_id
        ):
            add(uid, "memory_total", total)
        # 联网搜索配置（共享级 user_id 为空，无归属用户，仅统计用户级）
        for uid, total, shared in self._group_user_counts(
            WebSearchConfig, WebSearchConfig.delete_status == "0", user_col=WebSearchConfig.user_id, scope_col=WebSearchConfig.scope
        ):
            add(uid, "web_search_config_total", total)
            add(uid, "web_search_config_shared", shared)
        # 操作审计日志
        for uid, total, _ in self._group_user_counts(OperLog, user_col=OperLog.user_id):
            add(uid, "oper_log_total", total)
        # 事件型指标（对话/联网搜索/知识库检索次数）
        for uid, metric, total in self._group_event_by_user():
            add(uid, f"{metric}_total", total)

        items = [
            UserStatsItem(
                user_id=uid,
                username=self._username_of(uid),
                kb_total=vals.get("kb_total", 0),
                kb_shared=vals.get("kb_shared", 0),
                document_total=vals.get("document_total", 0),
                model_config_total=vals.get("model_config_total", 0),
                model_config_shared=vals.get("model_config_shared", 0),
                chat_config_total=vals.get("chat_config_total", 0),
                memory_total=vals.get("memory_total", 0),
                web_search_config_total=vals.get("web_search_config_total", 0),
                web_search_config_shared=vals.get("web_search_config_shared", 0),
                oper_log_total=vals.get("oper_log_total", 0),
                chat_total=vals.get("chat_total", 0),
                web_search_total=vals.get("web_search_total", 0),
                kb_search_total=vals.get("kb_search_total", 0),
            )
            for uid, vals in merged.items()
        ]
        # 事件活跃用户优先排序，其次按资源总量
        items.sort(
            key=lambda it: (
                it.chat_total + it.web_search_total + it.kb_search_total,
                it.kb_total + it.document_total,
            ),
            reverse=True,
        )
        return StatsByUserResponse(list=items, total=len(items))

    # ==================== 趋势（事件型指标近 N 日） ====================

    def get_trend(self, user_id: str, is_admin: bool, metric: str, days: int) -> StatsTrendResponse:
        """事件型指标按日趋势（近 days 日，升序，缺数据日补 0）。

        Args:
            user_id:  当前用户（网关透传）
            is_admin: 是否超级管理员（True 全局维度，False 本人维度）
            metric:   chat / web_search / kb_search
            days:     趋势天数（1-365）
        """
        scope = "global" if is_admin else "user"
        today = date.today()
        start = today - timedelta(days=days - 1)

        query = (
            self.db.query(StatDaily.stat_date, func.sum(StatDaily.count).label("total"))
            .filter(StatDaily.metric == metric, StatDaily.stat_date >= start, StatDaily.stat_date <= today)
        )
        if not is_admin:
            query = query.filter(StatDaily.user_id == user_id)
        rows = query.group_by(StatDaily.stat_date).all()

        counter = {r.stat_date: int(r.total or 0) for r in rows}
        points = [
            TrendPoint(date=start + timedelta(days=offset), count=counter.get(start + timedelta(days=offset), 0))
            for offset in range(days)
        ]
        return StatsTrendResponse(metric=metric, days=days, scope=scope, list=points)

    # ==================== 内部工具 ====================

    def _snapshot(self, cond_user: Optional[str]) -> SnapshotStats:
        """聚合快照型指标。cond_user 为空时统计全局，否则统计该用户归属数据。"""
        # 知识库（scope 拆分）
        kb_total, kb_user, kb_shared = self._count_scope(
            Kb, Kb.delete_status == "0", user_col=Kb.user_id, cond_user=cond_user
        )
        # 文档（无 delete_status 列，随知识库硬删除；直接统计全部）
        doc_query = self.db.query(KbDocument)
        if cond_user:
            doc_query = doc_query.filter(KbDocument.user_id == cond_user)
        document_total = doc_query.count()
        document_success = doc_query.filter(KbDocument.parse_status == "success").count()
        document_failed = doc_query.filter(KbDocument.parse_status == "failed").count()
        document_parsing = doc_query.filter(KbDocument.parse_status == "parsing").count()
        document_pending = doc_query.filter(KbDocument.parse_status == "pending").count()
        document_size_total = int(doc_query.with_entities(func.sum(KbDocument.file_size)).scalar() or 0)
        # 模型配置（scope 拆分）
        model_total, model_user, model_shared = self._count_scope(
            ModelConfig, ModelConfig.delete_status == "0", user_col=ModelConfig.user_id, cond_user=cond_user
        )
        # AI 助手配置
        chat_config_total = self._count_plain(ChatConfig, cond_user)
        # 长期记忆
        memory_total = self._count_plain(Memory, cond_user)
        # 联网搜索配置（scope 拆分）
        web_total, web_user, web_shared = self._count_scope(
            WebSearchConfig, WebSearchConfig.delete_status == "0", user_col=WebSearchConfig.user_id, cond_user=cond_user
        )
        # 操作审计日志
        oper_log_total = self._count_plain(OperLog, cond_user)

        return SnapshotStats(
            kb_total=kb_total,
            kb_user=kb_user,
            kb_shared=kb_shared,
            document_total=document_total,
            document_success=document_success,
            document_failed=document_failed,
            document_parsing=document_parsing,
            document_pending=document_pending,
            document_size_total=document_size_total,
            model_config_total=model_total,
            model_config_user=model_user,
            model_config_shared=model_shared,
            chat_config_total=chat_config_total,
            memory_total=memory_total,
            web_search_config_total=web_total,
            web_search_config_user=web_user,
            web_search_config_shared=web_shared,
            oper_log_total=oper_log_total,
        )

    def _event_totals(self, cond_user: Optional[str]) -> EventStats:
        """事件型指标总量（ai_stat_daily 按 metric 求和）。cond_user 为空统计全局。"""
        query = self.db.query(StatDaily.metric, func.sum(StatDaily.count).label("total"))
        if cond_user:
            query = query.filter(StatDaily.user_id == cond_user)
        rows = query.group_by(StatDaily.metric).all()
        totals = {m: int(t or 0) for m, t in rows}
        return EventStats(
            chat_total=totals.get(METRIC_CHAT, 0),
            web_search_total=totals.get(METRIC_WEB_SEARCH, 0),
            kb_search_total=totals.get(METRIC_KB_SEARCH, 0),
        )

    def _count_plain(self, model, cond_user: Optional[str]) -> int:
        """简单计数：delete_status='0'（模型含该列）+ 可选用户过滤。"""
        query = self.db.query(model)
        if hasattr(model, "delete_status"):
            query = query.filter(model.delete_status == "0")
        if cond_user and hasattr(model, "user_id"):
            query = query.filter(model.user_id == cond_user)
        return query.count()

    def _count_scope(self, model, *filters, user_col, cond_user: Optional[str]):
        """按 scope 拆分的计数：(total, user 级数, shared 级数)。"""
        query = self.db.query(model.scope, func.count(model.id)).filter(*filters)
        if cond_user:
            query = query.filter(user_col == cond_user)
        rows = dict(query.group_by(model.scope).all())
        total = sum(rows.values())
        return total, rows.get(SCOPE_USER, 0), rows.get(SCOPE_SHARED, 0)

    def _group_user_counts(self, model, *filters, user_col, scope_col=None):
        """按 user_id 分组计数，返回迭代器 (user_id, total, shared)。

        scope_col 提供时按 (user_id, scope) 一次分组，避免 N+1 查询；
        user_id 为空的记录（共享级联网搜索配置）不计入用户维度。
        """
        if scope_col is not None:
            rows = (
                self.db.query(user_col, scope_col, func.count(model.id))
                .filter(*filters)
                .group_by(user_col, scope_col)
                .all()
            )
            grouped: Dict[str, Dict[str, int]] = defaultdict(dict)
            for uid, scope, cnt in rows:
                if uid:
                    grouped[uid][scope] = int(cnt)
            for uid, scopes in grouped.items():
                total = sum(scopes.values())
                yield uid, total, scopes.get(SCOPE_SHARED, 0)
        else:
            rows = (
                self.db.query(user_col, func.count(model.id))
                .filter(*filters)
                .group_by(user_col)
                .all()
            )
            for uid, cnt in rows:
                if uid:
                    yield uid, int(cnt), 0

    def _group_event_by_user(self):
        """事件型指标按 (user_id, metric) 求和，返回 (user_id, metric, total)。"""
        rows = (
            self.db.query(StatDaily.user_id, StatDaily.metric, func.sum(StatDaily.count))
            .group_by(StatDaily.user_id, StatDaily.metric)
            .all()
        )
        for uid, metric, total in rows:
            yield uid, metric, int(total or 0)

    def _username_of(self, user_id: str) -> Optional[str]:
        """取某用户最近一次的用户名（优先事件表，其次操作日志）。"""
        row = (
            self.db.query(StatDaily.username)
            .filter(StatDaily.user_id == user_id, StatDaily.username.isnot(None))
            .order_by(StatDaily.updated_at.desc())
            .first()
        )
        if row and row[0]:
            return row[0]
        row = (
            self.db.query(OperLog.username)
            .filter(OperLog.user_id == user_id, OperLog.username.isnot(None))
            .order_by(OperLog.created_at.desc())
            .first()
        )
        return row[0] if row else None
