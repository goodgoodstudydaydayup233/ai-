"""总路由聚合：将 v1 各业务子路由挂载到 api_prefix 前缀下。

设计说明：
    - 全局挂载服务间认证依赖 verify_service_auth（企业级）：所有 /v1 业务接口
      强制校验 X-Api-Key（配置 SERVICE_API_KEY 后），防止调用方伪造用户身份头
    - 健康检查（health）不挂载在此处，由 main.py 直接在应用层挂载为公开端点，
      供负载均衡 / 运维探活访问，无需认证
"""
from fastapi import APIRouter, Depends

from app.api.deps import verify_service_auth
from app.api.v1 import (
    chat,
    chat_config,
    chat_session,
    document,
    file_log,
    kb,
    memory,
    model_config,
    oper_log,
    statistics,
    web_search_config,
)
from app.core.config import settings

# 聚合路由，统一挂载 /v1 前缀，并对全部业务接口启用服务间认证
api_router = APIRouter(
    prefix=settings.api_prefix,
    dependencies=[Depends(verify_service_auth)],
)

api_router.include_router(kb.router)
api_router.include_router(document.router)
api_router.include_router(chat.router)
api_router.include_router(chat_session.router)
api_router.include_router(model_config.router)
api_router.include_router(chat_config.router)
api_router.include_router(memory.router)
api_router.include_router(web_search_config.router)
api_router.include_router(oper_log.router)
api_router.include_router(file_log.router)
api_router.include_router(statistics.router)
