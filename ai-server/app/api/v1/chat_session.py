"""对话会话管理路由。

@路由前缀 /v1/chat-sessions（由 api_router 统一挂载）
@接口（会话按用户隔离，身份由 Node 网关透传 X-User-Id / X-Username）
    - GET    /v1/chat-sessions              分页列表（支持标题关键字；管理员可按 user_id 筛选）
    - POST   /v1/chat-sessions              新建会话
    - GET    /v1/chat-sessions/{session_id} 会话详情（含消息历史；管理员可查看任意用户会话）
    - PUT    /v1/chat-sessions/{session_id} 重命名会话（仅本人）
    - DELETE /v1/chat-sessions/{session_id} 软删会话（仅本人）
@说明
    - 消息落库由 /v1/chat/stream 对话接口在流式过程中完成（add_message）
    - 管理员"可见所有会话"仅含列表与详情，不开放改删他人会话
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.schemas.chat_session import (
    ChatSessionCreateRequest,
    ChatSessionDetailOut,
    ChatSessionOut,
    ChatSessionRenameRequest,
)
from app.schemas.common import PageResult
from app.services.chat_session_service import ChatSessionService

router = APIRouter(tags=["对话会话"], prefix="/chat-sessions")


@router.get("", response_model=PageResult[ChatSessionOut], summary="会话列表（分页）")
def list_sessions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: Optional[str] = Query(default="", max_length=100, description="标题关键字"),
    user_id: Optional[str] = Query(default=None, description="按归属用户过滤（仅管理员生效）"),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """会话分页列表：普通用户仅本人；管理员可查全部或指定用户（默认仅见本人由网关侧 userId 控制）。"""
    return ChatSessionService(db).list_sessions(
        user["user_id"], page, page_size, keyword,
        is_admin=user["is_admin"], target_user_id=user_id,
    )


@router.post("", response_model=ChatSessionOut, summary="新建会话")
def create_session(
    data: ChatSessionCreateRequest,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """新建会话（默认标题"新对话"，首条问答后自动生成标题）。"""
    return ChatSessionService(db).create_session(user["user_id"], data)


@router.get("/{session_id}", response_model=ChatSessionDetailOut, summary="会话详情（含消息）")
def get_session_detail(
    session_id: int,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """会话详情（含消息历史）。超级管理员可查看任意用户的会话。"""
    return ChatSessionService(db).get_session(user["user_id"], session_id, user["is_admin"])


@router.put("/{session_id}", response_model=ChatSessionOut, summary="重命名会话")
def rename_session(
    session_id: int,
    data: ChatSessionRenameRequest,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """重命名会话（仅限本人）。"""
    return ChatSessionService(db).rename_session(user["user_id"], session_id, data.title)


@router.delete("/{session_id}", summary="删除会话")
def delete_session(
    session_id: int,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """软删会话（仅限本人）。"""
    ChatSessionService(db).delete_session(user["user_id"], session_id)
    return {"message": "删除成功"}
