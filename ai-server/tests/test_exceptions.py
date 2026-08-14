"""业务异常体系单元测试。"""
from app.common.exceptions import FileUploadException, NotFoundException


class TestAppError:
    """异常结构约定：{code, message, status_code, data}。"""

    def test_not_found_structure(self):
        e = NotFoundException("知识库不存在")
        assert e.code == 404
        assert e.status_code == 404
        assert e.message == "知识库不存在"
        assert e.data is None

    def test_file_upload_413(self):
        e = FileUploadException("文件超过大小上限", status_code=413)
        assert e.code == 413
        assert e.status_code == 413
        assert "文件超过大小上限" in str(e.message)
