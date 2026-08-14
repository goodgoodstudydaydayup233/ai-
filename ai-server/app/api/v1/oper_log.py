"""操作审计日志查询路由。

@路由前缀 /v1/oper-logs（由 api_router 统一挂载）
@接口
    - GET /v1/oper-logs   操作审计日志分页列表（仅本人数据，支持关键字/状态/操作类型过滤）
@说明
    - 日志由 OperLogMiddleware 自动采集落库（ai_oper_log），本路由仅提供查询
    - 审计记录只读不写：不提供新增/更新/删除接口，保证可追溯性
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.schemas.common import PageResult
from app.schemas.oper_log import OperLogResponse
from app.services.oper_log_service import OperLogService

router = APIRouter(tags=["操作审计日志"], prefix="/oper-logs")


@router.get("", response_model=PageResult[OperLogResponse], summary="操作审计日志列表（分页）")
def list_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    keyword: Optional[str] = Query(default="", max_length=100, description="模块/路径/操作人关键字"),
    status: Optional[str] = Query(default="", pattern="^[01]?$", description="状态过滤: 0-成功 1-失败（空为全部）"),
    action: Optional[str] = Query(default="", pattern="^(新增|更新|删除)?$", description="操作类型过滤（空为全部）"),
    user_id: Optional[str] = Query(default=None, description="按归属用户过滤（仅管理员生效）"),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """操作审计日志分页列表（倒序：最新操作在前）。

    普通用户仅本人操作记录；管理员可查全部或指定用户（供管理页筛选区分）。
    """
    return OperLogService(db).list_logs(
        user["user_id"],
        page,
        page_size,
        keyword=keyword,
        status=status or "",
        action=action or "",
        is_admin=user["is_admin"],
        target_user_id=user_id,
    )
