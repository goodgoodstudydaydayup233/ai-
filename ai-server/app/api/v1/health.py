"""系统健康检查（公开端点，不经过服务间认证，供负载均衡 / 运维探活）。

端点：
    - GET /health         存活检查（liveness）：进程存活即 ok，不依赖外部组件
    - GET /health/ready   就绪检查（readiness）：探测 MySQL 连通性，供流量接入判断
"""
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app import __version__
from app.core.config import settings

router = APIRouter(tags=["系统"])


@router.get("/health", summary="存活检查（liveness）")
def health() -> dict:
    """进程存活探活：不依赖数据库等外部组件，任何时刻均可访问。"""
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": __version__,
        "env": settings.app_env,
    }


@router.get("/health/ready", summary="就绪检查（readiness）")
def ready() -> dict:
    """就绪探活：校验核心依赖（MySQL）连通性。

    依赖不可用时返回 503，负载均衡 / 网关据此摘除本实例流量。
    """
    try:
        from app.db.session import engine

        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:  # 依赖异常：返回 503 并给出可排查信息
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "service": settings.app_name,
                "version": __version__,
                "dependencies": {"mysql": "down"},
                "detail": str(exc),
            },
        )
    return {
        "status": "ready",
        "service": settings.app_name,
        "version": __version__,
        "dependencies": {"mysql": "up"},
    }
