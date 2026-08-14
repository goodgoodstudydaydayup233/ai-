"""公共依赖（FastAPI Depends）。

集中管理数据库会话、服务间认证与网关透传的用户身份，
业务路由通过 Depends 注入使用。
"""
import hmac
from typing import Optional

from fastapi import Header

from app.common.exceptions import UnauthorizedException
from app.core.config import settings
from app.db.session import SessionLocal


def get_db():
    """数据库会话依赖：请求结束后自动关闭连接。

    使用示例：
        @router.get("/list")
        def list_kbs(db: Session = Depends(get_db)):
            return db.query(Kb).all()
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def verify_service_auth(
    x_api_key: Optional[str] = Header(default=None, alias=settings.service_auth_header),
) -> None:
    """服务间认证校验（企业级：防止任意调用方伪造用户身份头越权访问）。

    机制（多语言后端接入统一约束）：
        - settings.service_api_key 为空 → 信任模式（仅限内网/开发，依赖网络隔离）
        - 配置 SERVICE_API_KEY 后 → 强制校验请求头 X-Api-Key，失败返回 401
    该依赖挂载在总路由（/v1 前缀）上，对全部业务接口生效；
    /health 健康检查不经过此依赖，供探活/负载均衡直接访问。

    使用示例（app.api.router 中全局挂载）：
        api_router = APIRouter(prefix=settings.api_prefix, dependencies=[Depends(verify_service_auth)])
    """
    if not settings.service_api_key:
        return
    if not x_api_key or not hmac.compare_digest(x_api_key, settings.service_api_key):
        raise UnauthorizedException("服务认证失败：缺少或错误的 API Key（请联系后端服务接入方配置）")


def get_current_user(
    x_user_id: Optional[str] = Header(default=None, alias=settings.auth_user_id_header),
    x_username: Optional[str] = Header(default=None, alias=settings.auth_username_header),
    x_admin: Optional[str] = Header(default=None, alias=settings.auth_admin_header),
) -> dict:
    """从网关透传的请求头获取当前用户身份。

    说明：
        - Python 服务不感知登录体系，身份由 Node/Java 等后端网关校验后注入
        - 返回 {"user_id": str, "username": str, "is_admin": bool}
          is_admin 是网关的授权声明（仅当网关确认当前用户为超级管理员后才注入 X-Admin: 1），
          本服务只消费该声明做数据范围/资源归属过滤（如管理面全量视角、共享级资源维护），
          不做任何"谁是超管/角色/菜单"判断——权限判断统一由 server 网关负责
        - 依赖 verify_service_auth 已保证请求来自受信任的接入方（生产环境）
    """
    return {
        "user_id": x_user_id,
        "username": x_username,
        "is_admin": x_admin == "1",
    }
