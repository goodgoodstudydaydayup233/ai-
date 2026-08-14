"""长期记忆请求/响应模型。

字段采用 snake_case（Python 惯例），作为 Python 服务对外稳定契约。
一条记忆 = content + 类型/重要性 + 归属（user_id + chat_config_id）。
"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class MemoryCreate(BaseModel):
    """新增记忆条目请求体。"""

    chat_config_id: int = Field(..., description="归属 AI 配置 ID")
    content: str = Field(..., min_length=1, max_length=2000, description="记忆内容")
    category: str = Field(default="general", max_length=50, description="记忆类型: user_profile/fact/preference/general")
    importance: int = Field(default=50, ge=0, le=100, description="重要性（0-100）")
    # 手动新增默认 source=manual（对话自动抽取的条目固定 source=auto）
    source: str = Field(default="manual", pattern="^(auto|manual)$", description="来源: auto-对话抽取 manual-手动")


class MemoryUpdate(BaseModel):
    """更新记忆条目请求体（字段可选）。"""

    content: Optional[str] = Field(default=None, min_length=1, max_length=2000, description="记忆内容")
    category: Optional[str] = Field(default=None, max_length=50, description="记忆类型")
    importance: Optional[int] = Field(default=None, ge=0, le=100, description="重要性（0-100）")
    status: Optional[str] = Field(default=None, pattern="^[01]$", description="状态: 0-启用 1-停用")


class MemoryResponse(BaseModel):
    """记忆条目响应体。

    归属信息：
        - user_id：记忆归属用户（网关透传），管理员视角可据此区分不同用户的记忆
        - chat_config_name：归属 AI 配置名称（服务端 join 返回，避免调用方二次查询）
    """

    id: int
    user_id: str = Field(..., description="归属用户 ID（网关透传）")
    chat_config_id: int
    chat_config_name: Optional[str] = Field(default=None, description="归属 AI 配置名称（服务端关联返回）")
    memory_vector_backend: Optional[str] = Field(
        default=None, description="记忆向量库后端: milvus/chroma（归属 AI 配置创建时选定，服务端关联返回）"
    )
    content: str
    category: str
    importance: int
    source: str
    status: str
    created_at: datetime
    updated_at: datetime
