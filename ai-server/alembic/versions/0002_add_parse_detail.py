"""add parse_detail to ai_kb_document

Revision ID: 0002
Revises: 0001
Create Date: 2026-08-10

说明：文档表新增 parse_detail（解析阶段明细/失败原因）。
    - parsing 阶段记录当前子步骤（解析文本中/分片中/向量化中/写入向量库中）
    - failed 阶段记录具体异常信息（供前端展示失败原因）
    - success / pending 阶段为 NULL
"""
from alembic import op
import sqlalchemy as sa

# revision 标识
revision: str = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """新增 parse_detail 列。"""
    op.add_column(
        "ai_kb_document",
        sa.Column("parse_detail", sa.String(length=1000), nullable=True, comment="解析阶段明细/失败原因"),
    )


def downgrade() -> None:
    """回滚：删除 parse_detail 列。"""
    op.drop_column("ai_kb_document", "parse_detail")
