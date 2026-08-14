"""add index on ai_oper_log.created_at

Revision ID: 0004
Revises: 0003
Create Date: 2026-08-10

说明：为 ai_oper_log.created_at 增加索引，支撑按时间范围批量删除超期审计日志
（每日定时清理任务 oper_log_cleanup_daily），避免全表扫描拖慢删除与查询。
"""
from alembic import op

# revision 标识
revision: str = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """创建 ai_oper_log.created_at 索引。"""
    op.create_index(op.f("ix_ai_oper_log_created_at"), "ai_oper_log", ["created_at"], unique=False)


def downgrade() -> None:
    """回滚：删除 created_at 索引。"""
    op.drop_index(op.f("ix_ai_oper_log_created_at"), table_name="ai_oper_log")
