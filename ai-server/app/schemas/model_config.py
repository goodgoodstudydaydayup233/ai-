"""AI 模型配置请求/响应模型。

字段采用 snake_case（Python 惯例），作为 Python 服务对外稳定契约；
Node 网关原样透传，前端 TS 类型与之对应。
"""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class ModelConfigCreate(BaseModel):
    """创建模型配置请求体。"""

    name: str = Field(..., min_length=1, max_length=100, description="配置别名")
    provider: str = Field(..., min_length=1, max_length=50, description="服务商标识")
    model_name: str = Field(..., min_length=1, max_length=100, description="模型名")
    api_key: str = Field(..., min_length=1, max_length=500, description="API Key（明文传输，服务端加密存储）")
    base_url: Optional[str] = Field(default=None, max_length=500, description="OpenAI 兼容 Base URL")
    is_default: bool = Field(default=False, description="是否设为默认模型（共享级恒为 false，默认仅限用户级）")
    # 是否支持图片输入（多模态）：由用户手动设置，对话页据此提示可上传图片
    support_image: str = Field(default="0", pattern="^[01]$", description="是否支持图片输入（多模态）: 0-否 1-是")
    status: str = Field(default="0", pattern="^[01]$", description="状态: 0-启用 1-停用")
    remark: Optional[str] = Field(default=None, max_length=500, description="备注")
    # 作用域：user-用户级 / shared-共享级（仅超级管理员可创建共享级，网关透传 X-Admin 校验）
    scope: Optional[str] = Field(
        default="user", pattern="^(user|shared)$", description="作用域: user-用户级 / shared-共享级"
    )


class ModelConfigUpdate(BaseModel):
    """更新模型配置请求体（api_key 为空表示不修改）。"""

    name: Optional[str] = Field(default=None, min_length=1, max_length=100, description="配置别名")
    provider: Optional[str] = Field(default=None, min_length=1, max_length=50, description="服务商标识")
    model_name: Optional[str] = Field(default=None, min_length=1, max_length=100, description="模型名")
    api_key: Optional[str] = Field(default=None, max_length=500, description="API Key，留空不修改")
    base_url: Optional[str] = Field(default=None, max_length=500, description="OpenAI 兼容 Base URL")
    is_default: Optional[bool] = Field(default=None, description="是否设为默认模型")
    support_image: Optional[str] = Field(default=None, pattern="^[01]$", description="是否支持图片输入（多模态）: 0-否 1-是")
    status: Optional[str] = Field(default=None, pattern="^[01]$", description="状态: 0-启用 1-停用")
    remark: Optional[str] = Field(default=None, max_length=500, description="备注")


class ModelConfigResponse(BaseModel):
    """模型配置响应体（api_key 已脱敏展示）。"""

    id: int
    user_id: str = Field(default="", description="归属用户 ID（Node 网关透传的 X-User-Id；共享级存创建者）")
    name: str
    provider: str
    model_name: str
    # 作用域：user-用户级 / shared-共享级（共享级全员可见可用，仅超级管理员维护）
    scope: str = Field(default="user", description="作用域: user-用户级 / shared-共享级")
    # 是否支持图片输入（多模态）：来自模型配置本身（用户新建/编辑时设置），对话页据此提示可上传图片
    support_image: bool = Field(default=False, description="是否支持图片输入（多模态）")
    api_key: str = Field(..., description="API Key 掩码（如 sk-***1234），不可还原为明文")
    base_url: Optional[str] = None
    is_default: bool = Field(default=False, description="是否默认（共享级恒为 false）")
    status: str = Field(default="0", description="状态: 0-启用 1-停用")
    remark: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ProviderOption(BaseModel):
    """服务商选项（供前端下拉与默认 Base URL / 推荐模型展示）。"""

    value: str
    label: str
    default_base_url: str
    default_models: List[str] = Field(default_factory=list)


class ModelProviderCreate(BaseModel):
    """创建服务商请求体。"""

    provider: str = Field(..., min_length=1, max_length=50, description="服务商标识（唯一）")
    label: str = Field(..., min_length=1, max_length=100, description="显示名称")
    default_base_url: Optional[str] = Field(default=None, max_length=500, description="默认 Base URL")
    default_models: List[str] = Field(default_factory=list, description="推荐模型列表")
    sort: int = Field(default=0, ge=0, description="排序")
    status: str = Field(default="0", pattern="^[01]$", description="状态: 0-启用 1-停用")
    remark: Optional[str] = Field(default=None, max_length=500, description="备注")


class ModelProviderUpdate(BaseModel):
    """更新服务商请求体（字段可选）。"""

    label: Optional[str] = Field(default=None, min_length=1, max_length=100, description="显示名称")
    default_base_url: Optional[str] = Field(default=None, max_length=500, description="默认 Base URL")
    default_models: Optional[List[str]] = Field(default=None, description="推荐模型列表")
    sort: Optional[int] = Field(default=None, ge=0, description="排序")
    status: Optional[str] = Field(default=None, pattern="^[01]$", description="状态: 0-启用 1-停用")
    remark: Optional[str] = Field(default=None, max_length=500, description="备注")


class ModelProviderResponse(BaseModel):
    """服务商管理响应体。"""

    id: int
    provider: str
    label: str
    default_base_url: Optional[str] = None
    default_models: List[str] = Field(default_factory=list)
    sort: int = 0
    status: str = "0"
    remark: Optional[str] = None
    created_at: datetime
    updated_at: datetime
