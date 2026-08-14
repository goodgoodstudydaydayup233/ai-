"""add scope for kb and model config shared level

Revision ID: 0008
Revises: 0007
Create Date: 2026-08-11

说明：知识库（ai_kb）与模型配置（ai_model_config）支持"共享级"（平台公共资产，
超级管理员维护，全员可见可用），与联网搜索共享级模式一致：
    - 两表新增 scope 列（user-用户级 / shared-共享级），存量数据统一回填 'user'。
    - 共享级记录 user_id 存创建者（超级管理员），两表 user_id 约束保持不变。
"""
from alembic import op
import sqlalchemy as sa

# revision 标识
revision: str = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def _add_scope_column(table: str) -> None:
    """给指定表新增 scope 列（存量回填 user，与 ORM 默认一致）。"""
    op.add_column(
        table,
        sa.Column(
            "scope",
            sa.String(length=10),
            nullable=False,
            server_default="user",
            comment="作用域: user-用户级 / shared-共享级",
        ),
    )


def _drop_scope_column(table: str) -> None:
    """回滚：删除 scope 列。"""
    op.drop_column(table, "scope")


def upgrade() -> None:
    """知识库与模型配置支持共享级。"""
    _add_scope_column("ai_kb")
    _add_scope_column("ai_model_config")


def downgrade() -> None:
    """回滚：删除 scope 列。"""
    _drop_scope_column("ai_kb")
    _drop_scope_column("ai_model_config")
