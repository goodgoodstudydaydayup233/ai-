"""联网搜索配置管理路由。

@路由前缀 /v1/web-search-configs（由 api_router 统一挂载）
@接口（身份由 Node 网关透传 X-User-Id / X-Username；共享配置维护需管理员 X-Admin: 1）
    - GET    /v1/web-search-configs/current           全部联网搜索配置（用户级 + 共享级，多表单回显）
    - PUT    /v1/web-search-configs/current           保存本人指定服务商配置（upsert：有则更新，无则创建）
    - DELETE /v1/web-search-configs/current/{provider} 清除本人指定服务商配置（软删）
    - GET    /v1/web-search-configs/pref               读取"共享回退"偏好（默认启用）
    - PUT    /v1/web-search-configs/pref               设置"共享回退"偏好开关
    - PUT    /v1/web-search-configs/shared/{provider}  保存共享级配置（仅超级管理员，供全员回退）
    - DELETE /v1/web-search-configs/shared/{provider}  清除共享级配置（仅超级管理员）
    - GET    /v1/web-search-configs               分页列表（仅本人用户级数据）
    - GET    /v1/web-search-configs/{config_id}   用户级配置详情
    - POST   /v1/web-search-configs               创建用户级配置（API Key 加密存储）
    - PUT    /v1/web-search-configs/{config_id}   更新用户级配置（api_key 留空不修改）
    - DELETE /v1/web-search-configs/{config_id}   软删用户级配置
@说明
    - 两级作用域：scope=user 用户级（本人）/ scope=shared 共享级（平台公共，超级管理员维护）
    - 搜索配置供 AI 配置开启"联网搜索"后对话前实时检索网页；用户级未配置时按偏好回退共享级
    - API Key 加密方式与模型配置一致（AES-GCM，复用 model_config_secret_key）
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.schemas.common import PageResult
from app.schemas.web_search_config import (
    WebSearchConfigCreate,
    WebSearchConfigResponse,
    WebSearchConfigUpdate,
    WebSearchPrefResponse,
    WebSearchPrefUpdate,
)
from app.services.web_search_config_service import WebSearchConfigService

router = APIRouter(tags=["联网搜索配置"], prefix="/web-search-configs")


@router.get("", response_model=PageResult[WebSearchConfigResponse], summary="联网搜索配置列表（分页）")
def list_configs(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    keyword: Optional[str] = Query(default="", max_length=100, description="服务商/备注关键字"),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """当前用户的联网搜索配置分页列表。"""
    return WebSearchConfigService(db).list_configs(user["user_id"], page, page_size, keyword)


@router.get("/current", response_model=List[WebSearchConfigResponse], summary="全部联网搜索配置")
def list_current_configs(
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """当前用户全部联网搜索配置（每服务商至多一条，用于页面多表单回显）。

    说明：博查与 Tavily 各自独立配置；未配置的服务商不出现。
    """
    return WebSearchConfigService(db).list_current(user["user_id"])


@router.put("/current", response_model=WebSearchConfigResponse, summary="保存指定服务商联网搜索配置")
def save_current_config(
    data: WebSearchConfigUpdate,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """保存指定服务商（provider 必填）的联网搜索配置（按服务商 upsert）。

    已有该服务商配置则更新（api_key 留空表示不修改原 Key），无则创建（api_key 必填）。
    """
    return WebSearchConfigService(db).save(user["user_id"], data)


@router.get("/pref", response_model=WebSearchPrefResponse, summary="读取共享回退偏好")
def get_pref(
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """读取当前用户"共享回退"偏好（默认启用；未配置时返回 use_shared=true）。"""
    return WebSearchConfigService(db).get_pref(user["user_id"])


@router.put("/pref", response_model=WebSearchPrefResponse, summary="设置共享回退偏好")
def set_pref(
    data: WebSearchPrefUpdate,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """设置当前用户"共享回退"偏好：true-启用回退 / false-仅用用户级配置。"""
    return WebSearchConfigService(db).set_pref(user["user_id"], data.use_shared)


@router.put("/shared/{provider}", response_model=WebSearchConfigResponse, summary="保存共享级配置（仅超级管理员）")
def save_shared_config(
    provider: str = Path(..., description="服务商标识: bocha / tavily"),
    data: WebSearchConfigUpdate = None,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """保存共享级服务商配置（平台公共联网搜索能力，供全员按偏好回退；仅超级管理员可维护）。

    说明：provider 以路径参数为准（与前端 saveShared 的 URL 一致），data.api_key 留空表示不修改原 Key，首次配置必填。
    """
    if data is None:
        data = WebSearchConfigUpdate()
    return WebSearchConfigService(db).save_shared(user["is_admin"], provider, data)


@router.delete("/shared/{provider}", summary="清除共享级配置（仅超级管理员）")
def delete_shared_config(
    provider: str = Path(..., description="服务商标识: bocha / tavily"),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """软删共享级服务商配置（仅超级管理员，未配置时 404）。"""
    WebSearchConfigService(db).delete_shared(user["is_admin"], provider)
    return {"message": "删除成功"}


@router.delete("/current/{provider}", summary="清除指定服务商联网搜索配置")
def delete_current_config(
    provider: str = Path(..., description="服务商标识: bocha / tavily"),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """软删指定服务商的联网搜索配置（未配置时 404）。"""
    WebSearchConfigService(db).delete_current(user["user_id"], provider)
    return {"message": "删除成功"}


@router.get("/{config_id}", response_model=WebSearchConfigResponse, summary="联网搜索配置详情")
def get_config_detail(
    config_id: int,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """联网搜索配置详情（api_key 已脱敏）。"""
    return WebSearchConfigService(db).get_config(user["user_id"], config_id)


@router.post("", response_model=WebSearchConfigResponse, summary="创建联网搜索配置")
def create_config(
    data: WebSearchConfigCreate,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """创建联网搜索配置：API Key 服务端 AES-GCM 加密后落库。"""
    return WebSearchConfigService(db).create_config(user["user_id"], data)


@router.put("/{config_id}", response_model=WebSearchConfigResponse, summary="更新联网搜索配置")
def update_config(
    config_id: int,
    data: WebSearchConfigUpdate,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """更新联网搜索配置（api_key 留空表示不修改）。"""
    return WebSearchConfigService(db).update_config(user["user_id"], config_id, data)


@router.delete("/{config_id}", summary="删除联网搜索配置")
def delete_config(
    config_id: int,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """软删联网搜索配置。"""
    WebSearchConfigService(db).delete_config(user["user_id"], config_id)
    return {"message": "删除成功"}
