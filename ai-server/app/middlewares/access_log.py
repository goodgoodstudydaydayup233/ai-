"""请求访问日志中间件（企业级可观测性）。

记录每个请求的方法、路径、状态码与耗时，便于联调与排查。

设计说明：
    - 继承 starlette BaseHTTPMiddleware，兼容 app.add_middleware() 的
      实例化方式（Starlette 会以 app 作为首个参数构造中间件实例）
    - dispatch() 返回原始 Response，不修改响应内容，仅追加日志

使用示例（main.py 中注册）：
    from app.middlewares.access_log import AccessLogMiddleware
    app.add_middleware(AccessLogMiddleware)
"""
import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("app.access")


class AccessLogMiddleware(BaseHTTPMiddleware):
    """HTTP 请求访问日志中间件。"""

    async def dispatch(self, request, call_next):
        """记录请求方法、路径、状态码与耗时。"""
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            # 异常场景也记录耗时后交由全局异常处理器兜底
            duration_ms = (time.perf_counter() - start) * 1000
            logger.error("%s %s -> 500 (%.1fms)", request.method, request.url.path, duration_ms)
            raise
        duration_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "%s %s -> %s (%.1fms)",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response
