"""add memory_vector_backend column on ai_chat_config

Revision ID: 0006
Revises: 0005
Create Date: 2026-08-11

说明：ai_chat_config 增加 memory_vector_backend 列，支持 AI 配置的长期记忆
独立选择向量库后端（milvus / chroma）。存量配置统一回填 'auto'（按全局配置
探测解析），创建配置时由前端选择并落库；该配置全部记忆向量操作固定使用该后端。
"""
from alembic import op
import sqlalchemy as sa

# revision 标识
revision: str = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """新增 memory_vector_backend 列（存量行回填 auto）。"""
    op.add_column(
        "ai_chat_config",
        sa.Column(
            "memory_vector_backend",
            sa.String(length=20),
            nullable=False,
            server_default="auto",
            comment="记忆向量库后端: auto/milvus/chroma",
        ),
    )


def downgrade() -> None:
    """回滚：删除 memory_vector_backend 列。"""
    op.drop_column("ai_chat_config", "memory_vector_backend")
