"""联网搜索配置请求/响应模型。

字段采用 snake_case（Python 惯例），作为 Python 服务对外稳定契约；
Node 网关原样透传，前端 TS 类型与之对应。
"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

# 支持的服务商
WEB_SEARCH_PROVIDERS = ("bocha", "tavily")

# 支持的时间过滤可选值：
#   博查 Bocha：noLimit/oneDay/oneWeek/oneMonth/oneYear
#   Tavily：    day/week/month/year（与博查语义对齐，noLimit 表示不限）
WEB_SEARCH_FRESHNESS_VALUES = ("noLimit", "oneDay", "oneWeek", "oneMonth", "oneYear", "day", "week", "month", "year")


class WebSearchConfigCreate(BaseModel):
    """创建联网搜索配置请求体。"""

    provider: str = Field(default="bocha", pattern="^(bocha|tavily)$", description="服务商标识: bocha-博查 / tavily-Tavily")
    api_key: str = Field(..., min_length=1, max_length=500, description="API Key（明文传输，服务端加密存储）")
    base_url: Optional[str] = Field(default=None, max_length=500, description="搜索 API 端点（空则用默认）")
    count: int = Field(default=5, ge=1, le=10, description="每次搜索返回条数（1-10）")
    freshness: str = Field(
        default="noLimit",
        pattern="^(noLimit|oneDay|oneWeek|oneMonth|oneYear|day|week|month|year)$",
        description="时间过滤: 博查 noLimit/oneDay/...；Tavily day/week/month/year",
    )
    status: str = Field(default="0", pattern="^[01]$", description="状态: 0-启用 1-停用")
    remark: Optional[str] = Field(default=None, max_length=500, description="备注")


class WebSearchConfigUpdate(BaseModel):
    """更新联网搜索配置请求体（api_key 留空表示不修改）。"""

    provider: Optional[str] = Field(default=None, pattern="^(bocha|tavily)$", description="服务商标识")
    api_key: Optional[str] = Field(default=None, max_length=500, description="API Key，留空不修改")
    base_url: Optional[str] = Field(default=None, max_length=500, description="搜索 API 端点")
    count: Optional[int] = Field(default=None, ge=1, le=10, description="每次搜索返回条数（1-10）")
    freshness: Optional[str] = Field(
        default=None,
        pattern="^(noLimit|oneDay|oneWeek|oneMonth|oneYear|day|week|month|year)$",
        description="时间过滤",
    )
    status: Optional[str] = Field(default=None, pattern="^[01]$", description="状态: 0-启用 1-停用")
    remark: Optional[str] = Field(default=None, max_length=500, description="备注")


class WebSearchConfigResponse(BaseModel):
    """联网搜索配置响应体（api_key 已脱敏展示）。"""

    id: int
    provider: str
    scope: str = Field(default="user", description="作用域: user-用户级 / shared-共享级")
    api_key: str = Field(..., description="API Key 掩码（如 bocha-***1234），不可还原为明文")
    base_url: Optional[str] = None
    count: int = 5
    freshness: str = "noLimit"
    status: str = Field(default="0", description="状态: 0-启用 1-停用")
    remark: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class WebSearchPrefResponse(BaseModel):
    """用户"共享回退"偏好响应体。"""

    use_shared: bool = Field(default=True, description="用户级未配置时是否回退使用共享级配置（默认启用）")


class WebSearchPrefUpdate(BaseModel):
    """用户"共享回退"偏好更新请求体。"""

    use_shared: bool = Field(..., description="true-启用共享回退 / false-仅使用用户级配置")
