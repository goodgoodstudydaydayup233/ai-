"""操作审计日志 ORM 模型。

表 ai_oper_log 位于 Python 侧独立库（ai_kb_server），由 ai-server 自管：
记录写操作（新增/更新/删除）审计信息，供追溯"谁在何时做了什么、成功或失败"。
与 Node 网关自身的操作日志（sys_oper_log）相互独立，避免跨库耦合。

由 OperLogMiddleware 自动采集，业务路由零侵入。
"""
from datetime import datetime

from sqlalchemy import BigInteger, Column, DateTime, Integer, String

from app.db.base import Base


class OperLog(Base):
    """操作审计日志表 ai_oper_log。"""

    __tablename__ = "ai_oper_log"
    __table_args__ = {"comment": "AI 服务操作审计日志"}

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="ID")
    # 归属用户（Node 网关透传 X-User-Id），查询按此隔离，实现"我的操作日志"
    user_id = Column(String(50), nullable=False, index=True, comment="操作人ID")
    username = Column(String(50), nullable=True, comment="操作人")
    module = Column(String(50), nullable=False, comment="模块（知识库/文档/AI配置等）")
    action = Column(String(50), nullable=False, comment="操作类型: 新增/更新/删除")
    method = Column(String(10), nullable=False, comment="HTTP 方法")
    path = Column(String(200), nullable=False, comment="请求路径")
    # 请求参数（仅查询串，已脱敏；不落请求体，避免敏感内容泄漏与性能开销）
    params = Column(String(500), nullable=True, comment="请求参数（脱敏）")
    status = Column(String(1), nullable=False, default="0", comment="状态: 0-成功 1-失败")
    error_message = Column(String(1000), nullable=True, comment="失败原因")
    ip = Column(String(50), nullable=True, comment="请求IP")
    duration_ms = Column(Integer, nullable=False, default=0, comment="耗时（毫秒）")
    # 索引：支撑按时间范围批量删除超期审计日志（每日定时清理任务）
    created_at = Column(DateTime, nullable=False, default=datetime.now, index=True, comment="操作时间")
