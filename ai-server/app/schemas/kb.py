"""知识库与文档请求/响应模型。

字段采用 snake_case（Python 惯例），作为 Python 服务对外稳定契约；
Node 网关原样透传，前端 TS 类型与之对应。
"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class KbCreate(BaseModel):
    """创建知识库请求体。"""

    name: str = Field(..., min_length=1, max_length=100, description="知识库名称")
    description: Optional[str] = Field(default=None, max_length=500, description="知识库描述")
    # 向量库后端：milvus / chroma；不传或 auto 表示由服务按全局配置解析（历史行为）
    vector_backend: Optional[str] = Field(
        default=None, pattern="^(auto|milvus|chroma)$", description="向量库后端: milvus/chroma"
    )
    # 作用域：user-用户级 / shared-共享级（仅超级管理员可创建共享级，网关透传 X-Admin 校验）
    scope: Optional[str] = Field(
        default="user", pattern="^(user|shared)$", description="作用域: user-用户级 / shared-共享级"
    )


class KbUpdate(BaseModel):
    """更新知识库请求体（vector_backend 创建后不可修改，避免存量向量切换导致数据不一致）。"""

    name: Optional[str] = Field(default=None, min_length=1, max_length=100, description="知识库名称")
    description: Optional[str] = Field(default=None, max_length=500, description="知识库描述")


class RenameDocumentRequest(BaseModel):
    """文档重命名请求体。"""

    file_name: str = Field(..., min_length=1, max_length=255, description="新文件名（含扩展名，需与原文件类型一致）")


class KbResponse(BaseModel):
    """知识库响应体。"""

    id: int
    name: str
    description: Optional[str] = None
    # 作用域：user-用户级 / shared-共享级（共享级全员可见，仅超级管理员维护）
    scope: str = Field(default="user", description="作用域: user-用户级 / shared-共享级")
    # 向量库后端（milvus / chroma），创建时选定，列表/详情随响应返回供前端展示
    vector_backend: str = Field(default="auto", description="向量库后端: auto/milvus/chroma")
    file_count: int = Field(default=0, description="文档数量")
    disabled: str = Field(default="0", description="禁用状态: 0-启用 1-禁用")
    created_at: datetime
    updated_at: datetime


class DocumentResponse(BaseModel):
    """文档响应体。"""

    id: int
    kb_id: int
    file_name: str
    file_size: int
    file_type: Optional[str] = None
    parse_status: str
    # 解析阶段明细：parsing 时为子步骤（解析文本中/分片中/向量化中/写入向量库中），
    # failed 时为具体异常原因，正常时为 None（前端可据此展示失败原因/解析进度）
    parse_detail: Optional[str] = Field(default=None, description="解析阶段明细/失败原因")
    chunk_count: int = Field(default=0, description="分片数量（向量化成功后填充）")
    created_at: datetime
