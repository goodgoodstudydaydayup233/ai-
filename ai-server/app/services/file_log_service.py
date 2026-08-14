"""文件日志读取服务（企业级：tail 读取 + 过滤，避免大文件 OOM）。

职责：
    - 读取运行日志文件 app.log 尾部最近 N 行（从文件末尾向前按块 seek，
      不整文件读入内存，支撑大文件场景）
    - 支持 关键词 / 日志级别 过滤（级别匹配"指定级别及更高级别"）

设计说明：
    - 只读 settings.app_log_dir 下固定文件名 app.log，不暴露任意路径读取
    - 单次最大读取行数 _MAX_LINES（2000），防止一次性返回过多数据
    - 行格式与 logging.py 保持一致：时间 | 级别 | 模块 | 消息

使用示例（路由层）：
    svc = FileLogService(settings.app_log_dir)
    return svc.read_lines(lines=200, keyword="", level="ERROR")
"""
import os
from pathlib import Path
from typing import List

from app.common.exceptions import NotFoundException

# 单次读取行数上限与块大小
_MAX_LINES = 2000
# 从文件尾部向前读取的块大小（字节）
_BLOCK_SIZE = 8192
# 防御性上限：防止 while 循环读取过多数据（约 _MAX_LINES 行 × 每行 4KB 的估算上限）
_MAX_BYTES_READ = _MAX_LINES * 4096

# 日志级别优先级（"级别及更高"过滤使用）
_LEVEL_ORDER = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40, "CRITICAL": 50}


class FileLogService:
    """读取应用日志文件内容，只读不写。"""

    def __init__(self, log_dir: str):
        self.log_file = Path(log_dir) / "app.log"

    def read_lines(self, lines: int, keyword: str = "", level: str = "") -> dict:
        """读取日志尾部 lines 行并按条件过滤。

        Args:
            lines:   读取行数（从文件尾部，1 ~ _MAX_LINES）
            keyword: 关键词过滤（大小写不敏感，命中即保留）
            level:   级别过滤（DEBUG/INFO/WARNING/ERROR/CRITICAL，保留该级别及更高）

        Returns:
            {"file": 文件名, "size": 文件字节数, "total": 过滤后行数, "lines": 日志行列表}
        """
        if not self.log_file.exists():
            raise NotFoundException("日志文件不存在，请确认服务已产生运行日志")
        raw_lines = self._tail(self.log_file, lines)
        result = self._filter(raw_lines, keyword, level)
        return {
            "file": self.log_file.name,
            "size": self.log_file.stat().st_size,
            "total": len(result),
            "lines": result,
        }

    # ==================== 内部工具 ====================

    @staticmethod
    def _tail(path: Path, lines: int) -> List[str]:
        """从文件尾部向前读取最近 lines 行（按块 seek，不整文件读入内存）。

        读取策略：从文件末尾向前每次读 _BLOCK_SIZE 字节，累计到包含
        lines 行的数据量即停止，最后只取最后 lines 行。
        """
        lines = min(max(int(lines), 1), _MAX_LINES)
        data = b""
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            pos = size
            while pos > 0:
                read_size = min(_BLOCK_SIZE, pos)
                pos -= read_size
                f.seek(pos)
                chunk = f.read(read_size)
                data = chunk + data
                # 已读到足够行数或触及防御上限则停止
                if data.count(b"\n") >= lines + 1 or len(data) >= _MAX_BYTES_READ:
                    break
        text = data.decode("utf-8", errors="replace")
        all_lines = text.splitlines()
        return all_lines[-lines:] if len(all_lines) > lines else all_lines

    @staticmethod
    def _filter(lines: List[str], keyword: str, level: str) -> List[str]:
        """按关键词与日志级别过滤行（keyword 大小写不敏感，level 匹配级别及更高）。"""
        result: List[str] = []
        kw = (keyword or "").strip().lower()
        target = _LEVEL_ORDER.get((level or "").upper(), 0)
        for line in lines:
            if kw and kw not in line.lower():
                continue
            if target and not _level_enough(line, target):
                continue
            result.append(line)
        return result


def _level_enough(line: str, target: int) -> bool:
    """判断日志行级别是否达到 target 级别（行格式：时间 | 级别 | 模块 | 消息）。

    无法解析级别的行默认放行，避免漏掉异常堆栈等纯文本内容。
    """
    parts = line.split("|")
    if len(parts) < 2:
        return True
    line_level = _LEVEL_ORDER.get(parts[1].strip().upper())
    if line_level is None:
        return True
    return line_level >= target
