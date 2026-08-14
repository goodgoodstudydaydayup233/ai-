"""长期记忆 ORM 模型。

设计说明（对标豆包 / ChatGPT Memory 的"抽取式记忆"范式）：
    - ai_memory              记忆条目表：一条记忆 = 一条可管理的信息（如用户偏好、个人信息、关键事实）
    - ai_memory_extract_state  抽取频率状态表：记录每个 (user_id, chat_config_id) 的累计对话轮数与
      上次抽取位置，用于限制异步抽取频率（每 N 轮最多抽取一次）

存储与召回：
    - 记忆正文存 MySQL（结构化，便于管理页增删改查）
    - 记忆向量存 Milvus 记忆集合（ai_memory_vectors），对话前语义召回相关记忆注入上下文
    - 多租户：user_id 记录归属用户；是否按用户隔离由 ai_chat_config.memory_isolated 控制
"""
from datetime import datetime

from sqlalchemy import BigInteger, Column, DateTime, Integer, String, Text

from app.db.base import Base


class Memory(Base):
    """长期记忆条目表 ai_memory。"""

    __tablename__ = "ai_memory"
    __table_args__ = {"comment": "长期记忆表"}

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="ID")
    # 数据归属：Node 网关透传的用户ID，所有查询按此过滤（或按配置决定是否共享）
    user_id = Column(String(50), nullable=False, index=True, comment="归属用户ID（Node网关透传）")
    chat_config_id = Column(BigInteger, nullable=False, index=True, comment="归属 AI 配置 ID")
    content = Column(Text, nullable=False, comment="记忆内容（一条可管理的完整信息）")
    # 记忆类型：user_profile-个人信息 / fact-事实 / preference-偏好 / general-通用
    category = Column(String(50), nullable=False, default="general", comment="记忆类型")
    importance = Column(Integer, nullable=False, default=50, comment="重要性（0-100）")
    # 来源：auto-对话自动抽取 / manual-用户手动新增
    source = Column(String(20), nullable=False, default="manual", comment="来源: auto-对话抽取 manual-手动")
    status = Column(String(1), nullable=False, default="0", comment="状态: 0-启用 1-停用")
    delete_status = Column(String(1), nullable=False, default="0", comment="删除状态: 0-未删除 1-已删除")
    created_by = Column(String(50), nullable=True, comment="创建者")
    updated_by = Column(String(50), nullable=True, comment="更新者")
    created_at = Column(DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment="更新时间")


class MemoryExtractState(Base):
    """记忆抽取频率状态表 ai_memory_extract_state。

    用于限制异步抽取频率：对话每累计 N 轮（memory_extract_interval）才触发一次 LLM 抽取，
    避免每轮对话都调用模型导致成本/延迟不可控。
    """

    __tablename__ = "ai_memory_extract_state"
    __table_args__ = {"comment": "记忆抽取频率状态表"}

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="ID")
    user_id = Column(String(50), nullable=False, index=True, comment="归属用户ID")
    chat_config_id = Column(BigInteger, nullable=False, index=True, comment="归属 AI 配置 ID")
    round_count = Column(Integer, nullable=False, default=0, comment="累计对话轮数")
    last_extract_round = Column(Integer, nullable=False, default=0, comment="上次抽取时的轮数")
    last_extract_at = Column(DateTime, nullable=True, comment="上次抽取时间")
    created_at = Column(DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment="更新时间")
