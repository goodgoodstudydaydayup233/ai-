"""操作审计日志请求/响应模型。

字段采用 snake_case（Python 惯例），作为 Python 服务对外稳定契约；
Node 网关原样透传，前端 TS 类型与之对应。
"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class OperLogResponse(BaseModel):
    """操作审计日志响应体（记录一次写操作的审计信息）。"""

    id: int
    user_id: str
    username: Optional[str] = None
    module: str
    action: str
    method: str
    path: str
    # 请求参数（仅查询串，已脱敏；不含请求体）
    params: Optional[str] = None
    # 状态: 0-成功 1-失败
    status: str
    error_message: Optional[str] = None
    ip: Optional[str] = None
    duration_ms: int
    created_at: datetime
