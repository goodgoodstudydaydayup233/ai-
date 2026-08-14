"""对话会话业务服务。

职责：
    - 会话增删改（仅重命名）查，按网关透传 user_id 做数据隔离
    - 超级管理员可查看全部会话（网关传 X-Admin + 按 user_id 筛选），默认仅见本人
    - 消息历史随详情返回；stream 对话接口通过 add_message 落库并维护会话标题/计数

说明：
    - 重命名/删除仅限本人（管理员仅"可见"，不开放改删他人会话，避免误操作）
    - 删除采用软删（delete_status=1）
"""
import json
from datetime import datetime
from typing import List, Optional

from sqlalchemy import case, or_
from sqlalchemy.orm import Session

from app.common.exceptions import BusinessException, NotFoundException, UnauthorizedException
from app.models.chat import ChatMessage, ChatSession
from app.schemas.chat_session import (
    ChatMessageOut,
    ChatSessionCreateRequest,
    ChatSessionDetailOut,
    ChatSessionOut,
)

# 会话标题自动生成：取首条用户消息前 N 字符
_TITLE_MAX_LEN = 30


class ChatSessionService:
    """对话会话服务，依赖 SQLAlchemy 会话。"""

    def __init__(self, db: Session):
        self.db = db

    # ==================== 查询 ====================

    def list_sessions(
        self,
        user_id: str,
        page: int,
        page_size: int,
        keyword: str = "",
        is_admin: bool = False,
        target_user_id: Optional[str] = None,
    ) -> dict:
        """会话分页列表（默认仅本人），空白新会话置顶，其余按最后消息时间倒序。

        数据范围（管理员视角区分"哪个用户"的会话）：
            - 普通用户：仅本人数据（忽略 target_user_id，防越权）
            - 管理员：target_user_id 有值则查指定用户，否则查全部用户数据

        排序规则：无消息的新会话（message_count=0）永远排在顶部（新会话在上方更易点击），
        有消息的会话按最后消息时间倒序。
        """
        self._ensure_user(user_id)
        query = self.db.query(ChatSession).filter(ChatSession.delete_status == "0")
        if is_admin:
            if target_user_id:
                query = query.filter(ChatSession.user_id == target_user_id)
        else:
            query = query.filter(ChatSession.user_id == user_id)
        if keyword:
            like = f"%{keyword.strip()}%"
            query = query.filter(ChatSession.title.like(like))

        total = query.count()
        # 空白会话（无消息）优先置顶，其余按最后消息时间倒序，时间相同时新建的在前
        sort_blank_first = case((ChatSession.message_count == 0, 0), else_=1)
        items = (
            query.order_by(sort_blank_first, ChatSession.last_message_at.desc(), ChatSession.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        result = [self._to_out(item) for item in items]
        return {"list": result, "total": total, "page": page, "page_size": page_size}

    def get_session(self, user_id: str, session_id: int, is_admin: bool = False) -> ChatSessionDetailOut:
        """会话详情（含消息历史）。超级管理员可查看任意用户会话。"""
        session = self._get_session(user_id, session_id, is_admin)
        messages = (
            self.db.query(ChatMessage)
            .filter(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.id.asc())
            .all()
        )
        detail = self._to_detail_out(session)
        detail.messages = [self._to_message_out(m) for m in messages]
        return detail

    # ==================== 写操作 ====================

    def create_session(self, user_id: str, data: ChatSessionCreateRequest) -> ChatSessionOut:
        """新建会话（默认标题"新对话"）。

        幂等约束：单个用户最多保留一个"空白会话"（未删除且无消息）。
        - 已存在空白会话时直接复用并同步其绑定配置/模型，避免用户重复点击"新建会话"产生多个空会话
        - 不存在时新建
        """
        self._ensure_user(user_id)
        blank = (
            self.db.query(ChatSession)
            .filter(
                ChatSession.user_id == user_id,
                ChatSession.delete_status == "0",
                ChatSession.message_count == 0,
            )
            .order_by(ChatSession.updated_at.desc())
            .first()
        )
        if blank is not None:
            # 复用空白会话：同步请求中携带的配置/模型（保持进入会话后上下文一致）
            if data.chat_config_id is not None:
                blank.chat_config_id = data.chat_config_id
            if data.model_config_id is not None:
                blank.model_config_id = data.model_config_id
            self.db.commit()
            self.db.refresh(blank)
            return self._to_out(blank)
        session = ChatSession(
            user_id=user_id,
            chat_config_id=data.chat_config_id,
            model_config_id=data.model_config_id,
            title=(data.title or "新对话").strip() or "新对话",
        )
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)
        return self._to_out(session)

    def rename_session(self, user_id: str, session_id: int, title: str) -> ChatSessionOut:
        """重命名会话（仅限本人）。"""
        session = self._get_session(user_id, session_id)
        session.title = title.strip() or "新对话"
        self.db.commit()
        self.db.refresh(session)
        return self._to_out(session)

    def delete_session(self, user_id: str, session_id: int) -> None:
        """软删会话（仅限本人）。"""
        session = self._get_session(user_id, session_id)
        session.delete_status = "1"
        self.db.commit()

    def add_message(
        self,
        user_id: str,
        session_id: int,
        role: str,
        content: str,
        meta: Optional[dict] = None,
    ) -> None:
        """向会话追加一条消息，并维护消息计数 / 最后消息时间 / 标题自动生成。

        仅允许向本人会话写入（超管对话使用的也是其本人会话）。
        """
        session = self._get_session(user_id, session_id)
        message = ChatMessage(
            session_id=session.id,
            role=role,
            content=content or "",
            meta=json.dumps(meta, ensure_ascii=False) if meta else None,
        )
        self.db.add(message)
        session.message_count = (session.message_count or 0) + 1
        session.last_message_at = datetime.now()
        # 标题自动生成：会话仍为默认标题且收到首条用户消息时，按消息内容截取
        if role == "user" and session.title == "新对话":
            session.title = self._generate_title(content)
        self.db.commit()

    # ==================== 内部工具 ====================

    def _get_session(self, user_id: str, session_id: int, is_admin: bool = False) -> ChatSession:
        """按 ID 查未删除会话；校验归属（管理员查看放行，写操作不传 is_admin 则仅限本人）。"""
        self._ensure_user(user_id)
        session = (
            self.db.query(ChatSession)
            .filter(ChatSession.id == session_id, ChatSession.delete_status == "0")
            .first()
        )
        if not session:
            raise NotFoundException("会话不存在或已删除")
        if not is_admin and session.user_id != user_id:
            raise UnauthorizedException("无权访问该会话")
        return session

    @staticmethod
    def _ensure_user(user_id: Optional[str]) -> None:
        """网关身份校验：未透传 X-User-Id 时拒绝访问。"""
        if not user_id:
            raise UnauthorizedException("缺少用户身份（网关未透传 X-User-Id）")

    @staticmethod
    def _generate_title(content: str) -> str:
        """由消息内容截取会话标题（单行化 + 截断）。"""
        text = (content or "").replace("\n", " ").replace("\r", " ").strip()
        return text[:_TITLE_MAX_LEN] if text else "新对话"

    def _to_out(self, session: ChatSession) -> ChatSessionOut:
        return ChatSessionOut(
            id=session.id,
            user_id=session.user_id,
            chat_config_id=session.chat_config_id,
            model_config_id=session.model_config_id,
            title=session.title,
            message_count=session.message_count or 0,
            last_message_at=session.last_message_at,
            created_at=session.created_at,
            updated_at=session.updated_at,
        )

    def _to_detail_out(self, session: ChatSession) -> ChatSessionDetailOut:
        base = self._to_out(session).model_dump()
        return ChatSessionDetailOut(**base, messages=[])

    def _to_message_out(self, message: ChatMessage) -> ChatMessageOut:
        meta = None
        if message.meta:
            try:
                parsed = json.loads(message.meta)
                meta = parsed if isinstance(parsed, dict) else None
            except (ValueError, TypeError):  # noqa: BLE001 - 脏数据容错
                meta = None
        return ChatMessageOut(
            id=message.id,
            session_id=message.session_id,
            role=message.role,
            content=message.content,
            meta=meta,
            created_at=message.created_at,
        )
