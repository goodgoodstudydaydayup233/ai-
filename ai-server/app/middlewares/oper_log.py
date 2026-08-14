"""操作审计日志中间件（企业级可观测性）。

自动采集所有"写操作"（POST/PUT/DELETE）的审计信息并落库 ai_oper_log，
业务路由零侵入——只需在 main.py 注册一次即可。

记录内容：
    - 操作人（网关透传 X-User-Id / X-Username）
    - 模块（按路径前缀映射：知识库/文档/模型配置/AI配置/长期记忆/联网搜索配置）
    - 操作类型（新增/更新/删除，按 HTTP 方法映射）
    - 请求路径、耗时、来源 IP、成功失败与失败原因

设计说明：
    - 只记录写操作，避免读操作日志量过大淹没审计价值
    - 参数仅落"查询串"且敏感关键字脱敏，不落请求体（避免 Key/正文泄漏与性能开销）
    - 失败响应（>=400）读取错误消息落库；流式响应（SSE）不消费，保证流透传
    - 审计写库独立 try/except，任何异常不影响业务请求本身

使用示例（main.py 中注册）：
    from app.middlewares.oper_log import OperLogMiddleware
    app.add_middleware(OperLogMiddleware)
"""
import json
import logging
import time
from typing import Optional

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.oper_log import OperLog

logger = logging.getLogger("app.audit")

# HTTP 写方法 -> 操作类型（与 sys_oper_log 语义对齐：新增/更新/删除）
_ACTION_BY_METHOD = {"POST": "新增", "PUT": "更新", "DELETE": "删除"}

# 路径前缀 -> 业务模块（顺序匹配，先命中先得）
_MODULE_RULES = (
    ("/v1/kb", "知识库"),
    ("/v1/documents", "文档"),
    ("/v1/model-configs", "模型配置"),
    ("/v1/chat-configs", "AI配置"),
    ("/v1/memories", "长期记忆"),
    ("/v1/web-search-configs", "联网搜索配置"),
)

# 不需要审计的"写"接口（非数据变更，如对话流式请求）
_SKIP_PATHS = ("/v1/chat/stream",)

# 查询串敏感关键字（命中则整体掩码为 ***）
_SENSITIVE_KEYWORDS = ("api_key", "apikey", "key", "password", "token", "secret")


class OperLogMiddleware(BaseHTTPMiddleware):
    """自动采集写操作审计信息并落库，业务零侵入。"""

    async def dispatch(self, request, call_next):
        """监听写操作，成功/失败均记录，异常不影响业务。"""
        method = request.method
        path = request.url.path
        if method not in _ACTION_BY_METHOD or path in _SKIP_PATHS:
            # 非写操作或无需审计的接口：直接放行
            return await call_next(request)

        start = time.perf_counter()
        response: Optional[Response] = None
        error_message: Optional[str] = None
        try:
            response = await call_next(request)
            # 失败响应读取错误信息（统一结构 {code, message, data}）；
            # 流式响应不消费 body，避免破坏 SSE 透传
            if response.status_code >= 400 and "event-stream" not in response.headers.get("content-type", ""):
                body = b"".join([chunk async for chunk in response.body_iterator])
                error_message = _extract_error_message(body)
                response = Response(
                    content=body,
                    status_code=response.status_code,
                    headers=dict(response.headers),
                    media_type=response.media_type,
                )
        except Exception as exc:
            # 兜底：异常场景也记录失败审计后交由全局异常处理器
            error_message = str(exc)
            raise
        finally:
            duration_ms = (time.perf_counter() - start) * 1000
            self._write_log(
                request,
                method=method,
                path=path,
                status_code=response.status_code if response else 500,
                error_message=error_message,
                duration_ms=duration_ms,
            )
        return response

    # ==================== 审计落库 ====================

    def _write_log(
        self,
        request,
        method: str,
        path: str,
        status_code: int,
        error_message: Optional[str],
        duration_ms: float,
    ) -> None:
        """写入审计日志；落库失败仅记录日志，绝不影响业务响应。"""
        user_id = request.headers.get(settings.auth_user_id_header)
        if not user_id:
            # 内部调用/健康检查等无身份请求不审计
            return
        try:
            log = OperLog(
                user_id=user_id,
                username=request.headers.get(settings.auth_username_header),
                module=_resolve_module(path),
                action=_ACTION_BY_METHOD[method],
                method=method,
                path=path,
                params=_safe_query(request.url.query),
                status="1" if status_code >= 400 else "0",
                error_message=(error_message or "")[:1000] or None,
                ip=_client_ip(request),
                duration_ms=int(duration_ms),
            )
            db = SessionLocal()
            try:
                db.add(log)
                db.commit()
            finally:
                db.close()
        except Exception:
            logger.exception("审计日志写入失败 path=%s", path)


# ==================== 内部工具 ====================


def _resolve_module(path: str) -> str:
    """按路径前缀解析业务模块（未匹配则归为 AI服务）。"""
    for prefix, module in _MODULE_RULES:
        if path.startswith(prefix):
            return module
    return "AI服务"


def _safe_query(query: str) -> Optional[str]:
    """查询串脱敏：敏感关键字对应值替换为 ***，超长截断 500 字符。"""
    if not query:
        return None
    parts = []
    for item in query.split("&"):
        key, _, value = item.partition("=")
        if any(kw in key.lower() for kw in _SENSITIVE_KEYWORDS):
            parts.append(f"{key}=***")
        else:
            parts.append(item)
    return "&".join(parts)[:500] or None


def _extract_error_message(body: bytes) -> Optional[str]:
    """从统一错误结构 {code, message, data} 提取 message，非 JSON 时截取原文。"""
    try:
        data = json.loads(body)
        msg = data.get("message") if isinstance(data, dict) else None
        return str(msg)[:1000] if msg else None
    except (ValueError, AttributeError):
        text = body.decode("utf-8", errors="replace")
        return text[:1000] or None


def _client_ip(request) -> Optional[str]:
    """取客户端 IP：优先 X-Forwarded-For（网关转发场景），否则直连地址。"""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:50]
    return request.client.host[:50] if request.client else None
