"""AI 模型配置管理路由。

@路由前缀 /v1/model-configs（由 api_router 统一挂载）
@接口（模型配置，按用户隔离）
    - GET    /v1/model-configs                模型配置分页列表（支持关键字/服务商过滤）
    - GET    /v1/model-configs/{config_id}    模型配置详情
    - POST   /v1/model-configs                创建模型配置（API Key 加密存储）
    - PUT    /v1/model-configs/{config_id}    更新模型配置（api_key 留空不修改）
    - DELETE /v1/model-configs/{config_id}    软删模型配置
@接口（服务商字典，后台可配置，全局共享）
    - GET    /v1/model-configs/providers             启用的服务商选项（下拉）
    - GET    /v1/model-configs/providers/managed     服务商管理列表（含停用）
    - POST   /v1/model-configs/providers             新增服务商
    - PUT    /v1/model-configs/providers/{id}        更新服务商
    - DELETE /v1/model-configs/providers/{id}        软删服务商
@权限说明
    - 用户身份由 Node 网关透传（X-User-Id / X-Username），模型配置按 user_id 归属过滤
    - 服务商管理接口的访问控制由 Node 网关权限标识 ai:model:provider 控制
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.schemas.common import PageResult
from app.schemas.model_config import (
    ModelConfigCreate,
    ModelConfigResponse,
    ModelConfigUpdate,
    ModelProviderCreate,
    ModelProviderResponse,
    ModelProviderUpdate,
    ProviderOption,
)
from app.services.model_config_service import ModelConfigService
from app.services.model_provider_service import ModelProviderService

router = APIRouter(tags=["模型配置"], prefix="/model-configs")


# ==================== 服务商字典 ====================


@router.get("/providers", response_model=list[ProviderOption], summary="启用的服务商选项")
def list_providers(db: Session = Depends(get_db)):
    """启用的服务商选项（默认 Base URL / 推荐模型），模型配置下拉联动。"""
    return ModelProviderService(db).list_active()


@router.get("/providers/managed", response_model=list[ModelProviderResponse], summary="服务商管理列表")
def list_managed_providers(db: Session = Depends(get_db)):
    """服务商管理列表（含停用），供后台"服务商配置"入口使用。"""
    return ModelProviderService(db).list_managed()


@router.post("/providers", response_model=ModelProviderResponse, summary="新增服务商")
def create_provider(data: ModelProviderCreate, db: Session = Depends(get_db)):
    """新增服务商（provider 标识唯一）。"""
    return ModelProviderService(db).create(data)


@router.put("/providers/{provider_id}", response_model=ModelProviderResponse, summary="更新服务商")
def update_provider(
    provider_id: int,
    data: ModelProviderUpdate,
    db: Session = Depends(get_db),
):
    """更新服务商（字段可选；服务商标识不可修改）。"""
    return ModelProviderService(db).update(provider_id, data)


@router.delete("/providers/{provider_id}", summary="删除服务商")
def delete_provider(provider_id: int, db: Session = Depends(get_db)):
    """软删服务商；已被模型配置引用的服务商不影响历史数据。"""
    ModelProviderService(db).delete(provider_id)
    return {"message": "删除成功"}


# ==================== 模型配置 ====================


@router.get("", response_model=PageResult[ModelConfigResponse], summary="模型配置列表（分页）")
def list_configs(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    keyword: Optional[str] = Query(default="", max_length=100, description="名称/模型名关键字"),
    provider: Optional[str] = Query(default="", max_length=50, description="服务商标识"),
    user_id: Optional[str] = Query(default=None, description="按归属用户过滤（仅管理员生效）"),
    usable_only: bool = Query(default=False, description="仅返回当前用户可对话的模型（本人用户级+共享级），供对话预览等场景使用"),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """模型配置分页列表：普通用户仅本人（含共享级）；管理员可查全部或指定用户（供管理页筛选区分）。"""
    return ModelConfigService(db).list_configs(
        user["user_id"], page, page_size, keyword, provider,
        is_admin=user["is_admin"], target_user_id=user_id, usable_only=usable_only,
    )


@router.get("/{config_id}", response_model=ModelConfigResponse, summary="模型配置详情")
def get_config_detail(
    config_id: int,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """模型配置详情（api_key 已脱敏）。超级管理员可查看任意用户的模型配置。"""
    return ModelConfigService(db).get_config(user["user_id"], config_id, user["is_admin"])


@router.post("", response_model=ModelConfigResponse, summary="创建模型配置")
def create_config(
    data: ModelConfigCreate,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """创建模型配置：API Key 服务端 AES-GCM 加密后落库。

    scope=shared（共享级）为平台公共模型，仅超级管理员可创建（网关透传 X-Admin 校验）。
    """
    return ModelConfigService(db).create_config(user["user_id"], data, user["is_admin"])


@router.put("/{config_id}", response_model=ModelConfigResponse, summary="更新模型配置")
def update_config(
    config_id: int,
    data: ModelConfigUpdate,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """更新模型配置（api_key 留空表示不修改；共享级仅超级管理员可改且不可设默认）。"""
    return ModelConfigService(db).update_config(user["user_id"], config_id, data, user["is_admin"])


@router.delete("/{config_id}", summary="删除模型配置")
def delete_config(
    config_id: int,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """软删模型配置；若删除默认模型，自动回退为最新启用配置（共享级仅超级管理员可删）。"""
    ModelConfigService(db).delete_config(user["user_id"], config_id, user["is_admin"])
    return {"message": "删除成功"}
