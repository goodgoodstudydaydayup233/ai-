"""add ai_stat_daily (AI 统计计数表)

Revision ID: 0009
Revises: 0008
Create Date: 2026-08-11

说明：新增 ai_stat_daily 表，用于记录"事件型"统计指标（对话次数/联网搜索次数/知识库检索次数）
的按日计数，供统计看板展示总量与趋势：
    - 一行 = (user_id, metric, stat_date)，三列联合唯一 uq_stat_daily_user_metric_date
    - metric 取值：chat-对话次数 / web_search-联网搜索次数 / kb_search-知识库检索次数
    - user_id 来自网关透传 X-User-Id；快照型指标（知识库/文档/记忆/配置数量等）不落库，直接聚合
"""
from alembic import op
import sqlalchemy as sa

# revision 标识
revision: str = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """创建 ai_stat_daily 表。"""
    op.create_table(
        "ai_stat_daily",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False, comment="ID"),
        sa.Column("user_id", sa.String(length=50), nullable=False, comment="归属用户ID（Node网关透传）"),
        sa.Column("username", sa.String(length=50), nullable=True, comment="用户名（网关透传，冗余便于展示）"),
        sa.Column("metric", sa.String(length=50), nullable=False, comment="指标: chat/web_search/kb_search"),
        sa.Column("stat_date", sa.Date(), nullable=False, comment="统计日期"),
        sa.Column("count", sa.Integer(), nullable=False, comment="当日累计次数"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "metric", "stat_date", name="uq_stat_daily_user_metric_date"),
        mysql_comment="AI 统计计数表（用户×指标×日期）",
    )
    op.create_index(op.f("ix_ai_stat_daily_user_id"), "ai_stat_daily", ["user_id"], unique=False)
    op.create_index(op.f("ix_ai_stat_daily_stat_date"), "ai_stat_daily", ["stat_date"], unique=False)


def downgrade() -> None:
    """回滚：删除 ai_stat_daily 表。"""
    op.drop_index(op.f("ix_ai_stat_daily_stat_date"), table_name="ai_stat_daily")
    op.drop_index(op.f("ix_ai_stat_daily_user_id"), table_name="ai_stat_daily")
    op.drop_table("ai_stat_daily")
