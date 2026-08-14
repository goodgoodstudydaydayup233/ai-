"""对话会话请求/响应模型（会话记录能力）。

会话是对话的最小容器（类似豆包/聊天工具的会话）：
    - 用户可对会话执行增删改（仅重命名）查
    - 消息历史随会话详情返回，供切换会话后回看
"""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class ChatSessionCreateRequest(BaseModel):
    """新建会话请求体（字段均可选，未指定则进入会话后再选配置/模型）。"""

    chat_config_id: Optional[int] = Field(default=None, description="关联 AI 配置 ID")
    model_config_id: Optional[int] = Field(default=None, description="对话使用的模型配置 ID")
    title: Optional[str] = Field(default=None, max_length=200, description="会话标题（省略则默认新对话）")

    @field_validator("title")
    @classmethod
    def _strip_title(cls, v):
        if v is not None:
            v = v.strip()
        return v


class ChatSessionRenameRequest(BaseModel):
    """重命名会话请求体。"""

    title: str = Field(..., min_length=1, max_length=200, description="新的会话标题")

    @field_validator("title")
    @classmethod
    def _strip_title(cls, v):
        return v.strip()


class ChatMessageOut(BaseModel):
    """单条消息（响应体）。"""

    id: int
    session_id: int
    role: str
    content: str
    # 元数据：thinking / references / sources / web_errors（无则为 None）
    meta: Optional[dict] = None
    created_at: datetime


class ChatSessionOut(BaseModel):
    """会话（列表项/详情通用，详情额外带 messages）。"""

    id: int
    # 归属用户 ID（网关透传），网关列表接口据此补全 username
    user_id: str
    chat_config_id: Optional[int]
    model_config_id: Optional[int]
    title: str
    message_count: int
    last_message_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class ChatSessionDetailOut(ChatSessionOut):
    """会话详情（含消息历史）。"""

    messages: List[ChatMessageOut] = Field(default_factory=list)
