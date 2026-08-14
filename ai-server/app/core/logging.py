"""日志配置模块。

双通道输出：
    - 控制台：开发环境 DEBUG / 生产环境 INFO（stdout）
    - 文件  ：logs/app.log，按大小轮转 + gzip 压缩归档（默认 20MB × 10 份），
              日志持久化便于离线排查，且磁盘占用可控、防止日志过大撑满磁盘

使用示例（业务模块）：
    import logging
    logger = logging.getLogger("app.document")
    logger.info("文档处理完成 doc_id=%s", doc_id)

企业级防过大策略：
    - 单份文件大小上限与归档份数均可配置（settings.app_log_max_size_mb / app_log_backup_count）
    - 轮转出的旧文件立即 gzip 压缩（通常缩小至原文 10%~20%），
      磁盘占用上限 ≈ 单份上限 × 归档份数，超量最旧归档自动删除
    - 任何业务异常均会由全局异常处理器/中间件记录到 ERROR 级别并写入文件
    - 日志目录由 settings.app_log_dir 控制（默认 logs/）
"""
import gzip
import logging
import os
import shutil
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.core.config import settings


class CompressedRotatingFileHandler(RotatingFileHandler):
    """按大小轮转 + gzip 压缩归档的文件 handler（企业级防日志过大）。

    与标准 RotatingFileHandler 的差异：
        - 轮转后旧文件立即压缩为 app.log.<N>.gz，磁盘占用降低约 80%~90%
        - 归档份数仍由 backupCount 控制（含压缩文件），超量最旧归档自动删除，
          磁盘占用上限 ≈ maxBytes × backupCount

    使用示例（一般通过 setup_logging 统一创建，无需手工实例化）：
        handler = CompressedRotatingFileHandler("logs/app.log", maxBytes=20*1024*1024, backupCount=10)
    """

    def doRollover(self) -> None:  # noqa: N802 - 覆盖标准库同名方法
        """关闭当前文件 -> 归档压缩 -> 清理超量归档 -> 重建当前文件。"""
        if self.stream:
            self.stream.close()
            self.stream = None

        # 1. 删除最旧归档，其余归档编号依次顺延（.1.gz -> .2.gz -> ...）
        oldest = f"{self.baseFilename}.{self.backupCount}.gz"
        if os.path.exists(oldest):
            os.remove(oldest)
        for index in range(self.backupCount - 1, 0, -1):
            src = f"{self.baseFilename}.{index}.gz"
            dst = f"{self.baseFilename}.{index + 1}.gz"
            if os.path.exists(src):
                os.rename(src, dst)

        # 2. 当前文件压缩为 .1.gz 归档（原始文件随后删除）
        if os.path.exists(self.baseFilename):
            with open(self.baseFilename, "rb") as f_in, gzip.open(
                f"{self.baseFilename}.1.gz", "wb"
            ) as f_out:
                shutil.copyfileobj(f_in, f_out)
            os.remove(self.baseFilename)

        # 3. 重建当前日志文件（沿用父类 _open，自动处理编码）
        self.stream = self._open()


def _build_formatter() -> logging.Formatter:
    """统一日志格式：时间 | 级别 | 模块 | 消息。"""
    return logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def setup_logging() -> None:
    """初始化全局日志（控制台 + 文件轮转，避免重复注册 handler）。"""
    level = logging.DEBUG if settings.debug else logging.INFO
    formatter = _build_formatter()

    root = logging.getLogger()
    root.setLevel(level)
    # 幂等：清空已有 handler，防止热重载/重复调用导致日志翻倍
    for handler in list(root.handlers):
        root.removeHandler(handler)

    # 1. 控制台输出（容器内 stdout，便于 docker logs 采集）
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)
    root.addHandler(console)

    # 2. 文件压缩轮转输出（持久化 + 防过大：大小上限与份数可配置，旧归档 gzip）
    log_dir = Path(settings.app_log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    file_handler = CompressedRotatingFileHandler(
        log_dir / "app.log",
        maxBytes=settings.app_log_max_size_mb * 1024 * 1024,
        backupCount=settings.app_log_backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)
