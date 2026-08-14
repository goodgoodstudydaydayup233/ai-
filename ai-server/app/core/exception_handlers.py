"""全局异常处理器（企业级统一错误响应结构）。

将各类异常统一转换为 {code, message, data} 结构，与 Node 网关契约对齐：
    - 业务异常（AppError）：按自身 code/status_code 返回
    - HTTP 异常（404/405 等）：透传状态码与 detail
    - 参数校验失败（422）：汇总字段级错误信息
    - 未捕获异常：记录日志，返回通用 500，避免泄露内部细节

使用示例：
    # main.py 中注册
    register_exception_handlers(app)
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.common.exceptions import AppError

logger = logging.getLogger("app.exception")


def _error_response(status_code: int, code: int, message: str, data=None) -> JSONResponse:
    """构造统一错误响应体。"""
    return JSONResponse(
        status_code=status_code,
        content={"code": code, "message": message, "data": data},
    )


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    """业务异常处理器。"""
    return _error_response(exc.status_code, exc.code, exc.message, exc.data)


async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """HTTP 异常处理器（如 404 路由不存在）。"""
    return _error_response(exc.status_code, exc.status_code, str(exc.detail))


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """请求参数校验失败处理器：汇总字段级错误。"""
    errors = []
    for e in exc.errors():
        loc = ".".join(str(x) for x in e.get("loc", []))
        msg = e.get("msg", "")
        errors.append(f"{loc}: {msg}" if loc else msg)
    message = "; ".join(errors) if errors else "请求参数校验失败"
    return _error_response(422, 422, message)


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """兜底异常处理器：记录日志并返回通用错误。"""
    logger.exception("未处理异常: %s %s", request.method, request.url.path)
    return _error_response(500, 500, "服务内部错误")


def register_exception_handlers(app: FastAPI) -> None:
    """注册全部全局异常处理器（应用启动时调用一次）。"""
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)
