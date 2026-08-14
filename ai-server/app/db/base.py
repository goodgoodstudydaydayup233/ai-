"""SQLAlchemy ORM 基类。

所有业务模型继承 Base 并显式声明 id 主键。
公共字段约定（与 Node 侧 BaseEntity 对齐）：
    id        主键自增
    created_at 创建时间
    updated_at 更新时间
"""
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """ORM 模型基类。"""

    pass
