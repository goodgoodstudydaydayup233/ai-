"""文件日志服务测试（临时目录生成日志文件，不触碰真实运行日志）。"""
import pytest

from app.common.exceptions import NotFoundException
from app.services.file_log_service import FileLogService


@pytest.fixture()
def log_file(tmp_path):
    """生成 100 行混合级别的测试日志文件（模拟 logging.py 行格式）。"""
    lines = []
    for i in range(100):
        if i % 3 == 0:
            lines.append(f"2026-08-10 14:00:{i:02d} | INFO | app.access | GET /v1/kb -> 200")
        elif i % 3 == 1:
            lines.append(f"2026-08-10 14:00:{i:02d} | ERROR | app.audit | 写入失败 kb_id={i}")
        else:
            lines.append(f"2026-08-10 14:00:{i:02d} | WARNING | app.biz | 重试第 {i} 次")
    (tmp_path / "app.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return tmp_path


def test_tail_reads_recent_lines(log_file):
    """tail 读取：只返回最近 N 行。"""
    result = FileLogService(str(log_file)).read_lines(lines=5)
    assert result["file"] == "app.log"
    assert result["size"] > 0
    assert result["total"] == 5
    # 最后一行应为第 99 行（i=99，99%3==0 为 INFO 行）
    assert "14:00:99" in result["lines"][-1]


def test_keyword_filter(log_file):
    """关键词过滤：大小写不敏感，仅保留命中行。"""
    result = FileLogService(str(log_file)).read_lines(lines=200, keyword="error")
    assert result["total"] > 0
    assert all("ERROR" in line for line in result["lines"])


def test_level_filter_enough_and_above(log_file):
    """级别过滤：ERROR 保留 ERROR 及更高级别（CRITICAL），丢弃 INFO/WARNING。"""
    # 追加一条 CRITICAL
    with open(log_file / "app.log", "a", encoding="utf-8") as f:
        f.write("2026-08-10 15:00:00 | CRITICAL | app.biz | 服务不可用\n")
    result = FileLogService(str(log_file)).read_lines(lines=200, level="ERROR")
    assert result["total"] > 0
    assert all(level in ("ERROR", "CRITICAL") for level in (line.split("|")[1].strip() for line in result["lines"]))


def test_file_not_found(tmp_path):
    """日志文件不存在：抛 404。"""
    with pytest.raises(NotFoundException):
        FileLogService(str(tmp_path)).read_lines(lines=10)


def test_lines_clamped(log_file):
    """行数保护：超出上限的 lines 被 clamp 到 _MAX_LINES（不抛错）。"""
    result = FileLogService(str(log_file)).read_lines(lines=99999)
    assert result["total"] == 100
