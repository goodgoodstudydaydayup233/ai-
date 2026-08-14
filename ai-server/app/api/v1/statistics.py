"""统计路由（AI 领域数据统计）。

@路由前缀 /v1/stats（由 api_router 统一挂载）
@接口
    - GET /v1/stats/summary    统计总览（快照型 + 事件型指标）
                               普通用户返回本人维度（scope=user），超管返回全局维度（scope=global）
    - GET /v1/stats/by-user    按用户统计列表（仅超管，普通用户 403）
    - GET /v1/stats/trend      事件型指标按日趋势（近 N 日，缺数据日补 0）
@说明
    - 数据来源均为 ai-server 自身领域（ai_* 库），不涉及网关侧系统数据
    - 身份与权限来自网关透传（get_current_user 的 user_id / is_admin）
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.schemas.statistics import StatsByUserResponse, StatsSummaryResponse, StatsTrendResponse
from app.services.statistics_service import StatisticsService

router = APIRouter(tags=["统计"], prefix="/stats")


@router.get("/summary", response_model=StatsSummaryResponse, summary="统计总览")
def stats_summary(
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """统计总览：知识库/文档/模型配置/AI配置/记忆/联网搜索配置/操作日志 数量，及对话/搜索次数。

    普通用户返回本人维度（scope=user）；超管返回全局维度（scope=global）。
    """
    return StatisticsService(db).get_summary(user["user_id"], user["is_admin"])


@router.get("/by-user", response_model=StatsByUserResponse, summary="按用户统计（超管）")
def stats_by_user(
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """按用户统计列表：每个用户在 AI 领域的资源数量与操作次数（仅超管，普通用户 403）。"""
    return StatisticsService(db).get_by_user(user["is_admin"])


@router.get("/trend", response_model=StatsTrendResponse, summary="事件型指标趋势")
def stats_trend(
    metric: str = Query(..., pattern="^(chat|web_search|kb_search)$", description="指标: chat/web_search/kb_search"),
    days: int = Query(7, ge=1, le=365, description="趋势天数（默认 7，最大 365）"),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """事件型指标近 N 日趋势（按日期升序，缺数据日补 0）。

    普通用户返回本人趋势（scope=user）；超管返回全局趋势（scope=global）。
    """
    return StatisticsService(db).get_trend(user["user_id"], user["is_admin"], metric, days)
