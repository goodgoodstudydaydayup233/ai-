"""AI 助手配置请求/响应模型。

字段采用 snake_case（Python 惯例），作为 Python 服务对外稳定契约。
"""
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class WebProviderPick(BaseModel):
    """联网搜索服务商选择项（来源作用域：user=自己的配置，shared=共享配置）。"""

    provider: Literal["bocha", "tavily"] = Field(description="服务商标识")
    scope: Literal["user", "shared"] = Field(description="来源作用域: user-自己的配置 / shared-共享配置")


class ChatConfigCreate(BaseModel):
    """创建 AI 助手配置请求体。"""

    name: str = Field(..., min_length=1, max_length=100, description="AI 配置名称")
    system_prompt: str = Field(..., min_length=1, max_length=20000, description="人设/系统提示词")
    memory_rounds: int = Field(default=10, ge=0, le=50, description="记忆上下文轮数（0 表示不记忆）")
    kb_ids: List[int] = Field(default_factory=list, description="关联知识库 ID 列表")
    # 长期记忆：启用后对话中自动抽取关键信息，异步写入 ai_memory
    has_long_memory: bool = Field(default=False, description="是否启用长期记忆")
    memory_extract_interval: int = Field(default=5, ge=1, le=100, description="记忆抽取频率（每 N 轮对话抽取一次）")
    memory_isolated: bool = Field(default=True, description="记忆是否按用户隔离（False 表示所有用户共享该配置记忆）")
    memory_retention_days: int = Field(default=30, ge=0, le=3650, description="记忆保留天数（0=永久保留）")
    # 记忆向量库后端：auto/milvus/chroma。缺省 None 视为 auto（按全局配置探测解析）；
    # 创建时显式指定后，该配置全部记忆向量操作固定路由到对应后端（创建后不可修改）
    memory_vector_backend: Optional[str] = Field(
        default=None, pattern="^(auto|milvus|chroma)$", description="记忆向量库后端: auto/milvus/chroma（默认 auto）"
    )
    # ============ 检索配置（RAG 召回模式） ============
    kb_top_k: int = Field(default=3, ge=1, le=50, description="知识库检索条数")
    kb_expansion: bool = Field(default=False, description="知识库检索是否语义扩充（多查询召回）")
    kb_expansion_times: int = Field(default=2, ge=1, le=10, description="知识库检索语义扩充次数")
    kb_citations: bool = Field(default=False, description="知识库回答是否返回参考文件地址")
    memory_top_k: int = Field(default=5, ge=1, le=50, description="记忆召回条数")
    memory_expansion: bool = Field(default=False, description="记忆召回是否语义扩充")
    memory_expansion_times: int = Field(default=2, ge=1, le=10, description="记忆召回语义扩充次数")
    web_search: bool = Field(default=False, description="对话是否启用联网搜索（需配置联网搜索 API Key）")
    web_top_k: Optional[int] = Field(
        default=None, ge=1, le=10, description="联网搜索返回条数（NULL/不设置=取搜索配置中的条数）"
    )
    web_providers: Optional[List[WebProviderPick]] = Field(
        default=None, description="联网搜索服务商选择（自己的/共享的 Bocha、Tavily 任意组合；不设置=全部启用服务商默认逻辑）"
    )
    show_thinking: bool = Field(default=False, description="对话是否返回思考内容（reasoning 模型的思考过程）")
    web_citations: bool = Field(default=False, description="对话是否返回联网搜索来源链接")
    web_error_feedback: bool = Field(default=False, description="联网搜索失败时是否返回错误与解释（默认不返回）")
    greeting: Optional[str] = Field(default=None, max_length=500, description="开场白")
    temperature: float = Field(default=0.7, ge=0, le=2, description="生成温度（0-2）")
    max_tokens: int = Field(default=2048, ge=1, le=8192, description="最大输出 token 数")
    is_default: bool = Field(default=False, description="是否设为默认配置")
    status: str = Field(default="0", pattern="^[01]$", description="状态: 0-启用 1-停用")
    remark: Optional[str] = Field(default=None, max_length=500, description="备注")


class ChatConfigUpdate(BaseModel):
    """更新 AI 助手配置请求体（字段可选）。"""

    name: Optional[str] = Field(default=None, min_length=1, max_length=100, description="AI 配置名称")
    system_prompt: Optional[str] = Field(default=None, min_length=1, max_length=20000, description="人设/系统提示词")
    memory_rounds: Optional[int] = Field(default=None, ge=0, le=50, description="记忆上下文轮数")
    kb_ids: Optional[List[int]] = Field(default=None, description="关联知识库 ID 列表")
    has_long_memory: Optional[bool] = Field(default=None, description="是否启用长期记忆")
    memory_extract_interval: Optional[int] = Field(default=None, ge=1, le=100, description="记忆抽取频率（每 N 轮一次）")
    memory_isolated: Optional[bool] = Field(default=None, description="记忆是否按用户隔离")
    memory_retention_days: Optional[int] = Field(default=None, ge=0, le=3650, description="记忆保留天数（0=永久保留）")
    # 记忆向量库后端：创建后不可修改（防止存量记忆向量与召回目标不一致），更新接口不开放该字段
    # memory_vector_backend: Optional[str] = Field(default=None, pattern="^(auto|milvus|chroma)$")
    # ============ 检索配置（RAG 召回模式，可选） ============
    kb_top_k: Optional[int] = Field(default=None, ge=1, le=50, description="知识库检索条数")
    kb_expansion: Optional[bool] = Field(default=None, description="知识库检索是否语义扩充")
    kb_expansion_times: Optional[int] = Field(default=None, ge=1, le=10, description="知识库检索语义扩充次数")
    kb_citations: Optional[bool] = Field(default=None, description="知识库回答是否返回参考文件地址")
    memory_top_k: Optional[int] = Field(default=None, ge=1, le=50, description="记忆召回条数")
    memory_expansion: Optional[bool] = Field(default=None, description="记忆召回是否语义扩充")
    memory_expansion_times: Optional[int] = Field(default=None, ge=1, le=10, description="记忆召回语义扩充次数")
    web_search: Optional[bool] = Field(default=None, description="对话是否启用联网搜索")
    web_top_k: Optional[int] = Field(default=None, ge=1, le=10, description="联网搜索返回条数（传 null 清除，恢复取搜索配置条数）")
    web_providers: Optional[List[WebProviderPick]] = Field(default=None, description="联网搜索服务商选择（传 [] 清除，恢复默认逻辑）")
    show_thinking: Optional[bool] = Field(default=None, description="对话是否返回思考内容")
    web_citations: Optional[bool] = Field(default=None, description="对话是否返回联网搜索来源链接")
    web_error_feedback: Optional[bool] = Field(default=None, description="联网搜索失败时是否返回错误与解释")
    greeting: Optional[str] = Field(default=None, max_length=500, description="开场白")
    temperature: Optional[float] = Field(default=None, ge=0, le=2, description="生成温度（0-2）")
    max_tokens: Optional[int] = Field(default=None, ge=1, le=8192, description="最大输出 token 数")
    is_default: Optional[bool] = Field(default=None, description="是否设为默认配置")
    status: Optional[str] = Field(default=None, pattern="^[01]$", description="状态: 0-启用 1-停用")
    remark: Optional[str] = Field(default=None, max_length=500, description="备注")


class ChatConfigResponse(BaseModel):
    """AI 助手配置响应体。"""

    id: int
    user_id: str = Field(default="", description="归属用户 ID（Node 网关透传的 X-User-Id，管理员视角用于区分不同用户的配置）")
    name: str
    system_prompt: str
    memory_rounds: int
    kb_ids: List[int] = Field(default_factory=list)
    kb_names: List[str] = Field(default_factory=list, description="关联知识库名称（仅展示用）")
    has_long_memory: bool = False
    memory_extract_interval: int = 5
    memory_isolated: bool = True
    memory_retention_days: int = 30
    memory_vector_backend: str = "auto"
    # ============ 检索配置（RAG 召回模式） ============
    kb_top_k: int = 3
    kb_expansion: bool = False
    kb_expansion_times: int = 2
    kb_citations: bool = False
    memory_top_k: int = 5
    memory_expansion: bool = False
    memory_expansion_times: int = 2
    web_search: bool = False
    web_top_k: Optional[int] = None
    web_providers: List[WebProviderPick] = Field(default_factory=list)
    show_thinking: bool = False
    web_citations: bool = False
    web_error_feedback: bool = False
    greeting: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 2048
    is_default: bool = False
    status: str = "0"
    remark: Optional[str] = None
    created_at: datetime
    updated_at: datetime
