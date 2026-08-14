"""业务异常体系（企业级统一错误结构）。

约定响应体：{code, message, data}
    - code：业务错误码（语义对齐 HTTP 状态码）
    - message：人类可读错误信息
    - data：错误详情（默认 null）

使用示例：
    raise NotFoundException("知识库不存在")
    raise FileUploadException("不支持的文件类型")
    raise UnauthorizedException("缺少用户身份")
"""
from typing import Any, Optional


class AppError(Exception):
    """业务异常基类（所有业务异常的父类）。"""

    def __init__(
        self,
        code: int = 400,
        message: str = "请求失败",
        status_code: int = 400,
        data: Optional[Any] = None,
    ):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.data = data
        super().__init__(message)


class BusinessException(AppError):
    """通用业务异常（400）。"""

    def __init__(self, message: str = "业务处理失败"):
        super().__init__(code=400, message=message, status_code=400)


class UnauthorizedException(AppError):
    """未认证（401）。"""

    def __init__(self, message: str = "未认证或身份已过期"):
        super().__init__(code=401, message=message, status_code=401)


class ForbiddenException(AppError):
    """无权限（403）。"""

    def __init__(self, message: str = "无权访问该资源"):
        super().__init__(code=403, message=message, status_code=403)


class NotFoundException(AppError):
    """资源不存在（404）。"""

    def __init__(self, message: str = "资源不存在"):
        super().__init__(code=404, message=message, status_code=404)


class ValidationFailedException(AppError):
    """参数校验失败（422）。"""

    def __init__(self, message: str = "参数校验失败"):
        super().__init__(code=422, message=message, status_code=422)


class FileUploadException(AppError):
    """文件上传异常（400 参数错误 / 413 超过大小上限）。"""

    def __init__(self, message: str = "文件上传失败", status_code: int = 400):
        super().__init__(code=status_code, message=message, status_code=status_code)
