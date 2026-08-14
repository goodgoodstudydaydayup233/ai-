"""add support_image for model provider (multimodal)

Revision ID: 0010
Revises: 0009
Create Date: 2026-08-11

说明：服务商字典（ai_model_provider）新增 support_image 列，标记该服务商的模型是否
支持图片输入（多模态）。存量数据统一回填 '0'（不支持），由管理员在"服务商配置"
中按需开启。
"""
from alembic import op
import sqlalchemy as sa

# revision 标识
revision: str = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """服务商支持图片输入（多模态）标记。"""
    op.add_column(
        "ai_model_provider",
        sa.Column(
            "support_image",
            sa.String(length=1),
            nullable=False,
            server_default="0",
            comment="是否支持图片输入（多模态）: 0-否 1-是",
        ),
    )


def downgrade() -> None:
    """回滚：删除 support_image 列。"""
    op.drop_column("ai_model_provider", "support_image")
