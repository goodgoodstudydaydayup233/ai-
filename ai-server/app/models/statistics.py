"""AI 统计计数 ORM 模型。

表 ai_stat_daily 用于记录"事件型"指标（对话次数、联网搜索次数、知识库检索次数等）
的按日计数，供统计看板展示总量与时间趋势。快照型指标（知识库数量、文档数量、
记忆数量、模型配置数量等）直接对业务表实时聚合，无需落库。

设计说明：
    - 一行 = (user_id, metric, stat_date)，三列联合唯一；计数值累加更新
    - user_id 来自 Node 网关透传（X-User-Id）；无身份的内部调用不计数
    - 归属边界：ai-server 仅统计自身领域事件，不涉及网关侧系统数据
"""
from datetime import datetime

from sqlalchemy import BigInteger, Column, Date, DateTime, Integer, String, UniqueConstraint

from app.db.base import Base


class StatDaily(Base):
    """AI 统计计数表 ai_stat_daily。

    metric      指标标识：chat-对话次数 / web_search-联网搜索次数 / kb_search-知识库检索次数
    stat_date   统计日期（本地时区）
    count       当日累计次数
    """

    __tablename__ = "ai_stat_daily"
    __table_args__ = (
        # 按 用户×指标×日期 唯一，支持 upsert 累加与按日/按用户聚合
        UniqueConstraint("user_id", "metric", "stat_date", name="uq_stat_daily_user_metric_date"),
        {"comment": "AI 统计计数表（用户×指标×日期）"},
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="ID")
    # 归属用户（Node 网关透传 X-User-Id）；无身份的内部调用不计数
    user_id = Column(String(50), nullable=False, index=True, comment="归属用户ID（Node网关透传）")
    username = Column(String(50), nullable=True, comment="用户名（网关透传，冗余便于展示）")
    metric = Column(String(50), nullable=False, comment="指标: chat/web_search/kb_search")
    stat_date = Column(Date, nullable=False, index=True, comment="统计日期")
    count = Column(Integer, nullable=False, default=0, comment="当日累计次数")
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment="更新时间")
