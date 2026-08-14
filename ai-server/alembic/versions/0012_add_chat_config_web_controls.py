"""add chat_config web_top_k / web_providers (AI 配置级联网搜索控制)

Revision ID: 0012
Revises: 0011
Create Date: 2026-08-12

说明：
    AI 配置新增两个联网搜索控制项（默认不配置，均走现有默认逻辑）：
    - web_top_k:    联网搜索返回条数（INTEGER NULL；NULL=取搜索配置中的 count）
    - web_providers: 联网搜索服务商选择（TEXT 存 JSON 数组 [{provider, scope}]；
                     NULL/空=全部启用服务商默认逻辑，非空=精确按勾选的(服务商, 来源)搜索）
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision 标识
revision: str = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def _has_column(bind, table: str, column: str) -> bool:
    """检查目标表是否已存在指定列（幂等操作前置判断）。"""
    return column in {c["name"] for c in inspect(bind).get_columns(table)}


def upgrade() -> None:
    """ai_chat_config 新增 web_top_k / web_providers。"""
    bind = op.get_bind()
    if not _has_column(bind, "ai_chat_config", "web_top_k"):
        op.add_column(
            "ai_chat_config",
            sa.Column("web_top_k", sa.Integer(), nullable=True, comment="联网搜索返回条数（NULL=取搜索配置 count）"),
        )
    if not _has_column(bind, "ai_chat_config", "web_providers"):
        op.add_column(
            "ai_chat_config",
            sa.Column(
                "web_providers",
                sa.Text(),
                nullable=True,
                comment="联网搜索服务商选择（JSON 数组，含 scope；空=默认逻辑）",
            ),
        )


def downgrade() -> None:
    """回滚：移除两列。"""
    bind = op.get_bind()
    if _has_column(bind, "ai_chat_config", "web_providers"):
        op.drop_column("ai_chat_config", "web_providers")
    if _has_column(bind, "ai_chat_config", "web_top_k"):
        op.drop_column("ai_chat_config", "web_top_k")
