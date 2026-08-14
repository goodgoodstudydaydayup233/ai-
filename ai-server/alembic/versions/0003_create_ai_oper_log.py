"""create ai_oper_log (操作审计日志表)

Revision ID: 0003
Revises: 0002
Create Date: 2026-08-10

说明：新增 ai_oper_log 表，由 OperLogMiddleware 自动采集写操作审计信息，
    - 记录操作人/模块/操作类型/方法/路径/耗时/成功失败与失败原因
    - user_id 按网关透传身份记录，查询按用户隔离
    - 与 Node 侧 sys_oper_log 独立（各自库内自管）
"""
from alembic import op
import sqlalchemy as sa

# revision 标识
revision: str = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """创建 ai_oper_log 表。"""
    op.create_table(
        "ai_oper_log",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False, comment="ID"),
        sa.Column("user_id", sa.String(length=50), nullable=False, comment="操作人ID"),
        sa.Column("username", sa.String(length=50), nullable=True, comment="操作人"),
        sa.Column("module", sa.String(length=50), nullable=False, comment="模块（知识库/文档/AI配置等）"),
        sa.Column("action", sa.String(length=50), nullable=False, comment="操作类型: 新增/更新/删除"),
        sa.Column("method", sa.String(length=10), nullable=False, comment="HTTP 方法"),
        sa.Column("path", sa.String(length=200), nullable=False, comment="请求路径"),
        sa.Column("params", sa.String(length=500), nullable=True, comment="请求参数（脱敏）"),
        sa.Column("status", sa.String(length=1), nullable=False, comment="状态: 0-成功 1-失败"),
        sa.Column("error_message", sa.String(length=1000), nullable=True, comment="失败原因"),
        sa.Column("ip", sa.String(length=50), nullable=True, comment="请求IP"),
        sa.Column("duration_ms", sa.Integer(), nullable=False, comment="耗时（毫秒）"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="操作时间"),
        sa.PrimaryKeyConstraint("id"),
        mysql_comment="AI 服务操作审计日志",
    )
    op.create_index(op.f("ix_ai_oper_log_user_id"), "ai_oper_log", ["user_id"], unique=False)


def downgrade() -> None:
    """回滚：删除 ai_oper_log 表。"""
    op.drop_index(op.f("ix_ai_oper_log_user_id"), table_name="ai_oper_log")
    op.drop_table("ai_oper_log")
