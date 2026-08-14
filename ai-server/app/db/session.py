"""数据库引擎与会话管理。

使用 SQLAlchemy 2.x + pymysql 连接 MySQL。
连接串由 app.core.config.settings.mysql_url 提供。

使用示例：
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        rows = db.query(SomeModel).all()
    finally:
        db.close()
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

# 全局引擎：pool_pre_ping 避免连接失效；echo 按配置输出 SQL
engine = create_engine(
    settings.mysql_url,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=settings.mysql_echo,
)

# 会话工厂：autoflush=False + expire_on_commit=False 便于 commit 后继续读取属性
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)
