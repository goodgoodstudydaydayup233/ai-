"""add scope column and user pref table for web search shared config

Revision ID: 0007
Revises: 0006
Create Date: 2026-08-11

说明：联网搜索配置支持"共享级"（平台公共配置，超级管理员维护）：
    - ai_web_search_config 增加 scope 列（user-用户级 / shared-共享级），存量数据统一回填 'user'；
      共享级配置 user_id 为空，user_id 列相应放开 NOT NULL 约束。
    - 新增 ai_web_search_user_pref 用户偏好表：控制"用户级未配置时是否回退使用共享配置"
      （use_shared=1 默认启用；未插入记录视为启用）。
"""
from alembic import op
import sqlalchemy as sa

# revision 标识
revision: str = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """新增 scope 列、放开 user_id 约束、创建用户偏好表。"""
    op.add_column(
        "ai_web_search_config",
        sa.Column(
            "scope",
            sa.String(length=10),
            nullable=False,
            server_default="user",
            comment="作用域: user-用户级 / shared-共享级",
        ),
    )
    # 共享级配置 user_id 为空，放开 NOT NULL
    op.alter_column("ai_web_search_config", "user_id", existing_type=sa.String(length=50), nullable=True)
    op.create_table(
        "ai_web_search_user_pref",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.String(length=50), nullable=False),
        sa.Column("use_shared", sa.String(length=1), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("ix_ai_web_search_user_pref_user_id", "ai_web_search_user_pref", ["user_id"])


def downgrade() -> None:
    """回滚：删除偏好表、恢复 user_id NOT NULL、删除 scope 列。"""
    op.drop_index("ix_ai_web_search_user_pref_user_id", table_name="ai_web_search_user_pref")
    op.drop_table("ai_web_search_user_pref")
    op.alter_column("ai_web_search_config", "user_id", existing_type=sa.String(length=50), nullable=False)
    op.drop_column("ai_web_search_config", "scope")
