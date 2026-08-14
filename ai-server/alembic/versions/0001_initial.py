"""initial schema: ai_kb / ai_kb_document

Revision ID: 0001
Revises:
Create Date: 2026-08-09

说明：基线迁移（对应当前 ORM 模型）。
    - 全新数据库：执行 `alembic upgrade head` 建表
    - 已由 create_all 建表的开发库：执行 `alembic stamp head` 标记基线即可
"""
from alembic import op
import sqlalchemy as sa

# revision 标识
revision: str = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """创建知识库与文档表。"""
    op.create_table(
        "ai_kb",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("delete_status", sa.String(length=1), nullable=False, server_default="0"),
        sa.Column("disabled", sa.String(length=1), nullable=False, server_default="0"),
        sa.Column("created_by", sa.String(length=50), nullable=True),
        sa.Column("updated_by", sa.String(length=50), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        mysql_comment="知识库表",
    )
    op.create_index(op.f("ix_ai_kb_user_id"), "ai_kb", ["user_id"], unique=False)

    op.create_table(
        "ai_kb_document",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("kb_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.String(length=50), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("file_type", sa.String(length=20), nullable=True),
        sa.Column("parse_status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        mysql_comment="知识库文档表",
    )
    op.create_index(op.f("ix_ai_kb_document_kb_id"), "ai_kb_document", ["kb_id"], unique=False)
    op.create_index(op.f("ix_ai_kb_document_user_id"), "ai_kb_document", ["user_id"], unique=False)


def downgrade() -> None:
    """回滚：删除文档表与知识库表。"""
    op.drop_index(op.f("ix_ai_kb_document_user_id"), table_name="ai_kb_document")
    op.drop_index(op.f("ix_ai_kb_document_kb_id"), table_name="ai_kb_document")
    op.drop_table("ai_kb_document")
    op.drop_index(op.f("ix_ai_kb_user_id"), table_name="ai_kb")
    op.drop_table("ai_kb")
