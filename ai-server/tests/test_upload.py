"""文件上传安全单元测试（扩展名白名单 / 大小上限 / 流式落盘）。"""
import io

import pytest

from app.common.exceptions import FileUploadException
from app.core.config import settings
from app.services.kb_service import KbService, validate_upload_filename


class TestValidateUploadFilename:
    """扩展名白名单校验。"""

    def test_allowed_markdown(self):
        assert validate_upload_filename("产品手册.md") == ".md"

    def test_uppercase_ext_normalized(self):
        assert validate_upload_filename("SPEC.PDF") == ".pdf"

    def test_reject_executable(self):
        with pytest.raises(FileUploadException) as exc:
            validate_upload_filename("virus.exe")
        assert "不支持的文件类型" in str(exc.value.message)

    def test_reject_no_extension(self):
        with pytest.raises(FileUploadException):
            validate_upload_filename("README")


class TestSaveStream:
    """流式落盘与大小上限。"""

    def test_save_ok(self, tmp_path):
        target = tmp_path / "a.md"
        size = KbService._save_stream(io.BytesIO(b"hello world"), target)
        assert size == 11
        assert target.read_bytes() == b"hello world"

    def test_exceed_limit_removes_partial(self, tmp_path, monkeypatch):
        monkeypatch.setattr(settings, "upload_max_size_mb", 1)  # 上限 1MB
        target = tmp_path / "big.md"
        with pytest.raises(FileUploadException) as exc:
            KbService._save_stream(io.BytesIO(b"x" * (2 * 1024 * 1024)), target)
        assert exc.value.status_code == 413
        assert not target.exists(), "超限后应删除半成品文件"
