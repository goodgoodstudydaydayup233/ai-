"""对话会话 ORM 模型。

表 ai_chat_session 记录用户创建的对话会话（类似通用聊天工具的会话），
ai_chat_message 保存会话内的消息历史（含思考/引用/来源等元数据）。

设计要点：
    - 会话归属 user_id（Node 网关透传），普通用户仅见本人；超级管理员可查看全部（网关传 X-Admin + 按 user_id 筛选）
    - 会话标题默认"新对话"，首次问答后自动按用户首条消息截取生成，用户可手动重命名
    - 消息仅存 role / content 及 meta JSON（thinking/references/sources/web_errors），保持轻量
"""
from datetime import datetime

from sqlalchemy import BigInteger, Column, DateTime, Integer, String, Text

from app.db.base import Base


class ChatSession(Base):
    """对话会话表 ai_chat_session。"""

    __tablename__ = "ai_chat_session"
    __table_args__ = {"comment": "对话会话表"}

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="ID")
    # 数据归属：Node 网关透传的用户ID，所有查询按此过滤
    user_id = Column(String(50), nullable=False, index=True, comment="归属用户ID（Node网关透传）")
    # 会话绑定的 AI 配置 / 模型配置（进入会话时恢复上下文；允许为 NULL，创建时未指定）
    chat_config_id = Column(BigInteger, nullable=True, index=True, comment="关联 AI 配置 ID")
    model_config_id = Column(BigInteger, nullable=True, comment="对话使用的模型配置 ID")
    title = Column(String(200), nullable=False, default="新对话", comment="会话标题（可重命名）")
    message_count = Column(Integer, nullable=False, default=0, comment="消息条数")
    last_message_at = Column(DateTime, nullable=True, index=True, comment="最后消息时间（列表排序）")
    delete_status = Column(String(1), nullable=False, default="0", comment="删除状态: 0-未删除 1-已删除")
    created_at = Column(DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment="更新时间")


class ChatMessage(Base):
    """会话消息表 ai_chat_message。"""

    __tablename__ = "ai_chat_message"
    __table_args__ = {"comment": "会话消息表"}

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="ID")
    session_id = Column(BigInteger, nullable=False, index=True, comment="所属会话 ID")
    role = Column(String(20), nullable=False, comment="消息角色: user/assistant")
    content = Column(Text, nullable=False, comment="消息内容")
    # 元数据 JSON：thinking/references/sources/web_errors（assistant 消息回看展示用）
    meta = Column(Text, nullable=True, comment="元数据（JSON，含思考/引用/来源/联网失败）")
    created_at = Column(DateTime, nullable=False, default=datetime.now, comment="创建时间")
