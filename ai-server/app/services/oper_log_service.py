"""操作审计日志业务服务。

职责：
    - 操作审计日志分页查询（按网关透传 user_id 隔离，仅能看本人操作记录）
    - 支持 模块/路径/操作人 关键字、成功失败状态、操作类型 过滤
    - 超期审计日志清理（保留策略：oper_log_retention_days，0=永久保留）

设计说明：
    - 日志由 OperLogMiddleware 自动采集落库，本服务仅负责查询/清理，不对外提供写接口
    - 数据只增不改：审计记录不提供更新能力，保证可追溯性
    - 防数据无限增长：超期记录由每日定时任务调用 cleanup_expired() 批量删除
"""
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.common.exceptions import UnauthorizedException
from app.core.config import settings
from app.models.oper_log import OperLog
from app.schemas.oper_log import OperLogResponse

# 允许过滤的操作类型（与中间件采集的动作对齐）
VALID_ACTIONS = ("新增", "更新", "删除")


class OperLogService:
    """操作审计日志服务，依赖 SQLAlchemy 会话。"""

    def __init__(self, db: Session):
        self.db = db

    def list_logs(
        self,
        user_id: str,
        page: int,
        page_size: int,
        keyword: str = "",
        status: str = "",
        action: str = "",
        is_admin: bool = False,
        target_user_id: Optional[str] = None,
    ) -> dict:
        """操作审计日志分页列表（默认仅本人数据）。

        Args:
            user_id:    归属用户（网关透传 X-User-Id）
            page:       页码（从 1 开始）
            page_size:  每页条数
            keyword:    模块/路径/操作人 关键字过滤
            status:     状态过滤（""=全部, 0=成功, 1=失败）
            action:     操作类型过滤（""=全部, 新增/更新/删除）
            is_admin:   是否超级管理员（网关注入 X-Admin: 1）
            target_user_id: 管理员视角的筛选用户；有值则查指定用户，否则查全部用户数据
        """
        self._ensure_user(user_id)
        query = self.db.query(OperLog)
        if is_admin:
            if target_user_id:
                query = query.filter(OperLog.user_id == target_user_id)
        else:
            query = query.filter(OperLog.user_id == user_id)

        if keyword:
            like = f"%{keyword.strip()}%"
            query = query.filter(
                or_(
                    OperLog.module.like(like),
                    OperLog.path.like(like),
                    OperLog.username.like(like),
                )
            )
        if status in ("0", "1"):
            query = query.filter(OperLog.status == status)
        if action in VALID_ACTIONS:
            query = query.filter(OperLog.action == action)

        total = query.count()
        items = (
            query.order_by(OperLog.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        result = [self._to_response(item) for item in items]
        return {"list": result, "total": total, "page": page, "page_size": page_size}

    def cleanup_expired(self) -> int:
        """清理超过保留天数的审计日志（防数据无限增长）。

        保留策略取 settings.oper_log_retention_days（默认 90 天，0 = 永久保留不清理），
        按 created_at 批量删除超期记录，供每日定时任务调用。

        Returns:
            删除的记录条数。
        """
        retention_days = settings.oper_log_retention_days
        if retention_days <= 0:
            return 0
        cutoff = datetime.now() - timedelta(days=retention_days)
        deleted = (
            self.db.query(OperLog)
            .filter(OperLog.created_at < cutoff)
            .delete(synchronize_session=False)
        )
        self.db.commit()
        return deleted

    # ==================== 内部工具 ====================

    @staticmethod
    def _ensure_user(user_id: Optional[str]) -> None:
        """网关身份校验：未透传 X-User-Id 时拒绝访问。"""
        if not user_id:
            raise UnauthorizedException("缺少用户身份（网关未透传 X-User-Id）")

    def _to_response(self, log: OperLog) -> OperLogResponse:
        """ORM 对象转响应体。"""
        return OperLogResponse(
            id=log.id,
            user_id=log.user_id,
            username=log.username,
            module=log.module,
            action=log.action,
            method=log.method,
            path=log.path,
            params=log.params,
            status=log.status,
            error_message=log.error_message,
            ip=log.ip,
            duration_ms=log.duration_ms,
            created_at=log.created_at,
        )
