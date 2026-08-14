"""对话请求/响应模型（面向 AI 配置预览对话场景）。

说明：
    - 预览对话不落库会话，每次按当前表单参数实时调用
    - 消息角色仅允许 user / assistant（system 由人设字段提供）
    - content 支持纯文本（str）或 OpenAI 多模态数组（适配支持图片输入的多模态模型）：
        [{"type": "text", "text": "..."}, {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}}]
"""
from typing import List, Literal, Optional, Union

from pydantic import BaseModel, Field, field_validator


class ChatContentText(BaseModel):
    """文本内容块（OpenAI 多模态 content 数组格式）。"""

    type: Literal["text"] = "text"
    text: str = Field(..., min_length=1, max_length=20000, description="文本内容")


class ChatImageUrl(BaseModel):
    """图片地址：支持 data:image/...;base64,xxx 内联或公网 http(s) 地址。

    内联 base64 体积约等于原始图片的 1.33 倍：前端单图 ≤5MB 时编码后约 690 万字符，
    故 url 上限放宽到 2000 万字符（约 15MB 原始图片），与网关 50MB 请求体限制匹配。
    """

    url: str = Field(
        ...,
        min_length=1,
        max_length=20_000_000,
        description="图片地址（data: 内联或 http 地址）",
    )


class ChatContentImage(BaseModel):
    """图片内容块（OpenAI 多模态 content 数组格式）。"""

    type: Literal["image_url"] = "image_url"
    image_url: ChatImageUrl = Field(..., description="图片地址对象")


# 多模态 content 数组允许的类型
ChatContentPart = Union[ChatContentText, ChatContentImage]


class ChatMessage(BaseModel):
    """单条对话消息。"""

    role: Literal["user", "assistant"] = "user"
    content: Union[str, List[ChatContentPart]] = Field(
        ...,
        max_length=20000,
        description="消息内容：纯文本，或 OpenAI 多模态数组（text / image_url 块）",
    )

    @field_validator("content", mode="before")
    @classmethod
    def _normalize_empty_content(cls, v):
        # 兼容前端边界场景可能产生的空数组（如撤回后残留），归一化为空字符串由下游过滤，
        # 避免空数组在 min_length 校验处 422 阻塞整个对话
        if isinstance(v, list) and not v:
            return ""
        return v


class ChatStreamRequest(BaseModel):
    """流式对话请求体。"""

    model_config_id: int = Field(..., description="用户启用的模型配置 ID")
    # 关联 AI 配置 ID：启用长期记忆时用于记忆召回与异步抽取
    chat_config_id: Optional[int] = Field(default=None, description="关联 AI 配置 ID（启用长期记忆时生效）")
    # 关联会话 ID：会话模式（对话页）落库消息并更新会话；预览对话不传则不落库
    session_id: Optional[int] = Field(default=None, description="关联会话 ID（会话模式落库消息）")
    system_prompt: str = Field(default="", max_length=20000, description="人设/系统提示词")
    kb_ids: List[int] = Field(default_factory=list, description="关联知识库 ID 列表（RAG 检索）")
    temperature: float = Field(default=0.7, ge=0, le=2, description="生成温度")
    max_tokens: int = Field(default=2048, ge=1, le=8192, description="最大输出 token 数")
    messages: List[ChatMessage] = Field(..., min_length=1, description="对话历史（仅最近记忆轮数内）")
