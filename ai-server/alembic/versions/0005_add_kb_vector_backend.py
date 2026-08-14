"""add vector_backend column on ai_kb

Revision ID: 0005
Revises: 0004
Create Date: 2026-08-11

说明：ai_kb 增加 vector_backend 列，支持每个知识库独立选择向量库后端
（milvus / chroma）。存量知识库统一回填 'auto'（按全局配置解析），
创建知识库时由前端选择并落库；同一知识库全部向量操作固定使用该后端。
"""
from alembic import op
import sqlalchemy as sa

# revision 标识
revision: str = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """新增 vector_backend 列（存量行回填 auto）。"""
    op.add_column(
        "ai_kb",
        sa.Column(
            "vector_backend",
            sa.String(length=20),
            nullable=False,
            server_default="auto",
            comment="向量库后端: auto/milvus/chroma",
        ),
    )


def downgrade() -> None:
    """回滚：删除 vector_backend 列。"""
    op.drop_column("ai_kb", "vector_backend")
