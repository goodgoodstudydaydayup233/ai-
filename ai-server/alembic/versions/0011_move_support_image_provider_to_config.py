"""move support_image from model provider to model config (multimodal)

Revision ID: 0011
Revises: 0010
Create Date: 2026-08-12

说明：
    多模态"是否支持图片输入"开关从"服务商配置"移至"模型配置"维度——
    由用户新建/编辑模型配置时手动设置，服务商字典不再承载该能力标记。
    - ai_model_provider 移除 support_image（若存在，幂等）
    - ai_model_config 新增 support_image（默认 '0' 不支持）
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision 标识
revision: str = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def _has_column(bind, table: str, column: str) -> bool:
    """检查目标表是否已存在指定列（幂等操作前置判断）。"""
    return column in {c["name"] for c in inspect(bind).get_columns(table)}


def upgrade() -> None:
    """移除服务商 support_image；模型配置新增 support_image。"""
    bind = op.get_bind()
    # 1. 服务商字典不再维护多模态能力（0010 曾加入，此处幂等移除）
    if _has_column(bind, "ai_model_provider", "support_image"):
        op.drop_column("ai_model_provider", "support_image")
    # 2. 模型配置承载多模态能力标记（默认不支持，由用户在新增/编辑模型配置时设置）
    if not _has_column(bind, "ai_model_config", "support_image"):
        op.add_column(
            "ai_model_config",
            sa.Column(
                "support_image",
                sa.String(length=1),
                nullable=False,
                server_default="0",
                comment="是否支持图片输入（多模态）: 0-否 1-是",
            ),
        )


def downgrade() -> None:
    """回滚：模型配置移除 support_image；服务商字典恢复 support_image。"""
    bind = op.get_bind()
    if _has_column(bind, "ai_model_config", "support_image"):
        op.drop_column("ai_model_config", "support_image")
    if not _has_column(bind, "ai_model_provider", "support_image"):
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
