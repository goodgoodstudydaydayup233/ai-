"""统计模块请求/响应模型。

字段采用 snake_case（Python 惯例），作为 Python 服务对外稳定契约；
Node 网关原样透传，前端 TS 类型与之对应。

说明：
    - 快照型指标（SnapshotStats）：知识库/文档/模型配置/AI配置/记忆/联网搜索配置/操作日志
      数量等，直接对业务表实时聚合，不落库
    - 事件型指标（EventStats）：对话次数/联网搜索次数/知识库检索次数，来自 ai_stat_daily
      按日累计表
    - 维度：scope=user 本人维度（普通用户）/ scope=global 全局维度（超级管理员）
"""
from datetime import date
from typing import List, Optional

from pydantic import BaseModel


class SnapshotStats(BaseModel):
    """快照型指标集合（实时聚合业务表，均为未删除数据）。"""

    # 知识库
    kb_total: int = 0
    kb_user: int = 0  # 用户级知识库
    kb_shared: int = 0  # 共享级知识库
    # 文档
    document_total: int = 0
    document_success: int = 0  # 解析成功
    document_failed: int = 0  # 解析失败
    document_parsing: int = 0  # 解析中
    document_pending: int = 0  # 待解析
    document_size_total: int = 0  # 文件总大小（字节）
    # 模型配置
    model_config_total: int = 0
    model_config_user: int = 0  # 用户级
    model_config_shared: int = 0  # 共享级
    # AI 助手配置
    chat_config_total: int = 0
    # 长期记忆
    memory_total: int = 0
    # 联网搜索配置
    web_search_config_total: int = 0
    web_search_config_user: int = 0  # 用户级
    web_search_config_shared: int = 0  # 共享级
    # 操作审计日志
    oper_log_total: int = 0


class EventStats(BaseModel):
    """事件型指标集合（ai_stat_daily 按日累计求和）。"""

    chat_total: int = 0  # AI 对话总次数
    web_search_total: int = 0  # 联网搜索总次数
    kb_search_total: int = 0  # 知识库检索总次数


class StatsSummaryResponse(BaseModel):
    """统计总览响应体。"""

    scope: str  # user-本人维度 / global-全局维度（管理员）
    snapshot: SnapshotStats
    event: EventStats


class TrendPoint(BaseModel):
    """趋势点：某日某指标累计计数。"""

    date: date
    count: int


class StatsTrendResponse(BaseModel):
    """事件型指标趋势响应体。"""

    metric: str  # chat / web_search / kb_search
    days: int  # 趋势天数
    scope: str  # user-本人维度 / global-全局维度（管理员）
    list: List[TrendPoint]  # 近 days 日按日期升序，缺数据日补 0


class UserStatsItem(BaseModel):
    """按用户统计项（仅超级管理员可见）。"""

    user_id: str
    username: Optional[str] = None
    # 快照：资源归属（共享级条目归创建者/超管）
    kb_total: int = 0
    kb_shared: int = 0
    document_total: int = 0
    model_config_total: int = 0
    model_config_shared: int = 0
    chat_config_total: int = 0
    memory_total: int = 0
    web_search_config_total: int = 0
    web_search_config_shared: int = 0
    oper_log_total: int = 0
    # 事件：实际操作次数
    chat_total: int = 0
    web_search_total: int = 0
    kb_search_total: int = 0


class StatsByUserResponse(BaseModel):
    """按用户统计列表（仅超级管理员可见）。"""

    list: List[UserStatsItem]
    total: int
