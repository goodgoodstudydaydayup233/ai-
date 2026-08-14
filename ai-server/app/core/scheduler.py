"""后台定时任务（企业级）。

任务清单：
    - 长期记忆过期清理：每小时第 5 分钟触发，清理超过 memory_retention_days 的长期记忆
    - 操作审计日志清理：每日 03:10 触发，清理超过 oper_log_retention_days 的审计日志，
      防止 ai_oper_log 数据无限增长（保留策略 0=永久保留则跳过）

设计说明：
    - 使用 APScheduler BackgroundScheduler，独立数据库会话执行，避免复用请求会话导致连接泄漏
    - 任务异常静默记录，不影响调度器后续执行
    - 时区固定为 Asia/Shanghai，与业务侧一致
"""
import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.db.session import SessionLocal
from app.services.ai.memory_service import MemoryService
from app.services.oper_log_service import OperLogService

logger = logging.getLogger(__name__)

# 全局后台调度器（随应用生命周期启动/关闭）
scheduler = BackgroundScheduler(timezone="Asia/Shanghai")


def _cleanup_expired_memories() -> None:
    """每小时清理一次过期记忆（独立 DB 会话，异常不影响调度）。"""
    db = SessionLocal()
    try:
        cleaned = MemoryService(db).cleanup_expired()
        if cleaned:
            logger.info("定时任务：清理过期长期记忆 %s 条", cleaned)
    except Exception as exc:  # noqa: BLE001 - 定时任务异常仅记录
        logger.warning("定时任务：清理长期记忆失败: %s", exc)
    finally:
        db.close()


def _cleanup_expired_oper_logs() -> None:
    """每日清理超期操作审计日志（防 ai_oper_log 无限增长，独立 DB 会话）。"""
    db = SessionLocal()
    try:
        cleaned = OperLogService(db).cleanup_expired()
        if cleaned:
            logger.info("定时任务：清理过期操作审计日志 %s 条", cleaned)
    except Exception as exc:  # noqa: BLE001 - 定时任务异常仅记录
        logger.warning("定时任务：清理操作审计日志失败: %s", exc)
    finally:
        db.close()


def start_scheduler() -> None:
    """启动定时任务（幂等：同一任务仅注册一次）。"""
    if not scheduler.get_job("memory_cleanup_hourly"):
        scheduler.add_job(
            _cleanup_expired_memories,
            CronTrigger(hour="*", minute=5),  # 每小时第 5 分钟执行，避开整点高峰
            id="memory_cleanup_hourly",
            replace_existing=True,
            misfire_grace_time=600,  # 服务短暂不可用后仍可补偿执行
        )
    if not scheduler.get_job("oper_log_cleanup_daily"):
        scheduler.add_job(
            _cleanup_expired_oper_logs,
            CronTrigger(hour=3, minute=10),  # 每日凌晨 3:10，避开业务高峰
            id="oper_log_cleanup_daily",
            replace_existing=True,
            misfire_grace_time=3600,  # 服务夜间停机可在重启后补偿执行
        )
    if not scheduler.running:
        scheduler.start()
    logger.info("后台定时任务已启动（记忆清理每小时 / 审计日志清理每日）")


def shutdown_scheduler() -> None:
    """停止调度器（应用关闭时调用）。"""
    if scheduler.running:
        scheduler.shutdown(wait=False)
