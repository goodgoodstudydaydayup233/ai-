"""数据库初始化：应用启动时创建缺失的表。

说明：
    - 需在模型文件创建后，在此处 import 对应模型，确保注册到 Base.metadata
    - 数据库不存在时不会自动创建库，需先在 MySQL 中建好 MYSQL_DATABASE
    - 启动失败仅告警不中断（保证 /health 健康检查可用），方便初始化环境排查
"""
import logging

import app.models  # noqa: F401  # 导入模型包，将全部 ORM 模型注册到 Base.metadata

from app.core.config import settings
from app.db.base import Base
from app.db.session import engine

logger = logging.getLogger(__name__)


def init_db() -> None:
    """根据已注册的 ORM 模型创建所有表（幂等，已存在的表跳过）。"""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("数据库表结构初始化完成")
    except Exception as exc:  # 数据库未就绪时仅告警，不阻塞服务启动
        logger.warning("数据库初始化失败（请检查 MySQL 配置与库 %s 是否存在）: %s", settings.mysql_database, exc)
