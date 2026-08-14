"""文件日志读取路由。

@路由前缀 /v1/file-logs（由 api_router 统一挂载）
@接口
    - GET /v1/file-logs   应用运行日志内容（tail 读取，支持关键词/级别过滤）

@说明
    - 仅提供运行日志（logs/app.log）只读查看，便于前端排查问题
    - 只读固定日志文件，不暴露任意路径读取；单次最大 2000 行
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user
from app.common.exceptions import UnauthorizedException
from app.core.config import settings
from app.services.file_log_service import FileLogService

router = APIRouter(tags=["文件日志"], prefix="/file-logs")


@router.get("", summary="应用日志文件内容（tail 读取）")
def read_file_logs(
    lines: int = Query(200, ge=1, le=2000, description="读取行数（从文件尾部，默认 200）"),
    keyword: Optional[str] = Query(default="", max_length=100, description="关键词过滤（大小写不敏感）"),
    level: Optional[str] = Query(
        default="",
        pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)?$",
        description="级别过滤（保留该级别及更高级别，如 ERROR 同时匹配 CRITICAL；空为全部）",
    ),
    user: dict = Depends(get_current_user),
):
    """当前用户查看应用运行日志（tail 最近 N 行，可过滤）。"""
    if not user["user_id"]:
        raise UnauthorizedException("缺少用户身份（网关未透传 X-User-Id）")
    return FileLogService(settings.app_log_dir).read_lines(lines, keyword or "", level or "")
