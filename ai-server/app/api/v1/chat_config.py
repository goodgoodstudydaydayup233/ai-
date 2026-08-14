"""AI 助手配置管理路由。

@路由前缀 /v1/chat-configs（由 api_router 统一挂载）
@接口（AI 配置按用户隔离，身份由 Node 网关透传 X-User-Id / X-Username）
    - GET    /v1/chat-configs                分页列表（支持名称/人设关键字与状态过滤）
    - GET    /v1/chat-configs/{config_id}    配置详情
    - POST   /v1/chat-configs                创建配置（人设/记忆轮数/关联知识库等）
    - PUT    /v1/chat-configs/{config_id}    更新配置
    - DELETE /v1/chat-configs/{config_id}    软删配置（默认配置删除后自动回退）
@说明
    - 关联知识库仅限本人未删除的知识库
    - has_long_memory（长期记忆）本期仅占位，尚未实现
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.schemas.chat_config import ChatConfigCreate, ChatConfigResponse, ChatConfigUpdate
from app.schemas.common import PageResult
from app.services.chat_config_service import ChatConfigService

router = APIRouter(tags=["AI 配置"], prefix="/chat-configs")


@router.get("", response_model=PageResult[ChatConfigResponse], summary="AI 配置列表（分页）")
def list_configs(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    keyword: Optional[str] = Query(default="", max_length=100, description="名称/人设关键字"),
    status: Optional[str] = Query(default="", max_length=1, description="状态: 0-启用 1-停用"),
    user_id: Optional[str] = Query(default=None, description="按归属用户过滤（仅管理员生效）"),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """AI 配置分页列表：普通用户仅本人；管理员可查全部或指定用户（供管理页筛选区分）。"""
    return ChatConfigService(db).list_configs(
        user["user_id"], page, page_size, keyword, status,
        is_admin=user["is_admin"], target_user_id=user_id,
    )


@router.get("/vector-backends", summary="向量库后端可用性（长期记忆用）")
def list_vector_backends(
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """探测 Milvus / Chroma 两个向量库后端的可用状态，供创建 AI 配置选择长期记忆向量库时禁用不可用项。

    返回结构：
        {
            "milvus": {"available": bool, "reason": Optional[str]},
            "chroma": {"available": bool, "reason": Optional[str]},
        }
    不可用时 reason 为具体原因文案（依赖未安装 / 服务不可达 / 初始化失败等），可直接展示。
    """
    from app.services.ai.vector_store import backend_status

    return backend_status()


@router.get("/{config_id}", response_model=ChatConfigResponse, summary="AI 配置详情")
def get_config_detail(
    config_id: int,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """AI 配置详情（含关联知识库名称）。超级管理员可查看任意用户的 AI 配置。"""
    return ChatConfigService(db).get_config(user["user_id"], config_id, user["is_admin"])


@router.post("", response_model=ChatConfigResponse, summary="创建 AI 配置")
def create_config(
    data: ChatConfigCreate,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """创建 AI 配置：人设/记忆轮数/关联知识库/长期记忆占位等。"""
    return ChatConfigService(db).create_config(user["user_id"], data, user["is_admin"])


@router.put("/{config_id}", response_model=ChatConfigResponse, summary="更新 AI 配置")
def update_config(
    config_id: int,
    data: ChatConfigUpdate,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """更新 AI 配置（字段可选）。超级管理员可更新任意用户的 AI 配置。"""
    return ChatConfigService(db).update_config(user["user_id"], config_id, data, user["is_admin"])


@router.delete("/{config_id}", summary="删除 AI 配置")
def delete_config(
    config_id: int,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """软删 AI 配置；若删除默认配置，自动回退为最新启用配置。超级管理员可删除任意用户的 AI 配置。"""
    ChatConfigService(db).delete_config(user["user_id"], config_id, user["is_admin"])
    return {"message": "删除成功"}
