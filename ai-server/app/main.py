"""AI 知识库 Python 服务入口。

独立进程运行（默认端口 8000，建议按环境配置），作为独立 AI 能力服务，
可被任意语言后端（Node/Java 等）通过稳定 REST 契约（/v1/*）接入，不直接暴露给浏览器。
启动命令：
    uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload

企业级能力：服务间认证（X-Api-Key）、启动配置校验、统一异常结构、
CORS 白名单、请求访问日志、操作审计日志、健康/就绪检查。
"""
import logging
import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from app import __version__
from app.api.router import api_router
from app.api.v1.health import router as health_router
from app.core.config import settings, validate_settings
from app.core.exception_handlers import register_exception_handlers
from app.core.logging import setup_logging
from app.core.scheduler import shutdown_scheduler, start_scheduler
from app.db.init_db import init_db
from app.middlewares.access_log import AccessLogMiddleware
from app.middlewares.oper_log import OperLogMiddleware


# ANSI 颜色（仅用于控制台启动 banner，文件日志保持无色，避免污染日志格式）
_RESET = "\033[0m"
_GREEN = "\033[32m"
_CYAN = "\033[36m"
_YELLOW = "\033[33m"
_GRAY = "\033[90m"


def _enable_ansi() -> None:
    """Windows 下启用 ANSI 转义支持（新版 conhost / Windows Terminal 生效）。

    说明：Python 在 Windows 上默认不解析 ANSI 转义序列，调用 os.system("")
    可触发控制台开启 VT 处理，使启动 banner 颜色正常显示；非 Windows 无需处理。
    """
    if os.name == "nt":
        os.system("")


def _print_startup_banner(app: FastAPI) -> None:
    """打印应用启动完成信息（对齐 Node 网关 Nest 启动风格，便于联调定位服务地址）。

    输出内容：
        - 服务运行地址 / API 前缀
        - Swagger 文档地址（docs / redoc / openapi.json）
        - 全部已注册路由映射清单（等价 Nest 的 RouterExplorer Mapped 日志）

    说明：使用 print 直接输出到控制台（不落日志文件），避免 ANSI 颜色码污染
    logs/app.log；业务日志仍走统一 logging 双通道。
    """
    _enable_ansi()
    host = "localhost" if settings.server_host in ("0.0.0.0", "::") else settings.server_host
    port = settings.server_port

    print(f"\n{_GREEN}Application is running on:{_RESET} http://{host}:{port}")
    print(f"{_GREEN}API prefix:{_RESET} {settings.api_prefix}")
    print(f"{_GREEN}Swagger API docs:{_RESET} http://{host}:{port}/docs")
    print(f"{_GREEN}ReDoc docs:{_RESET} http://{host}:{port}/redoc")
    print(f"{_GREEN}Swagger JSON (for Apifox import):{_RESET} http://{host}:{port}/openapi.json")

    # 路由映射清单（等价 Nest RouterExplorer Mapped 日志）
    print(f"\n{_CYAN}路由映射：{_RESET}")
    for route in app.routes:
        methods = getattr(route, "methods", None)
        if methods:
            methods_str = ",".join(sorted(methods))
            print(f"  {_GRAY}Mapped {{{_RESET}{_YELLOW}{methods_str}{_RESET}{_GRAY} {route.path}{_RESET}}} route")
    print()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期钩子：配置校验 → 日志初始化 → 建表 → 启动定时任务 → 打印启动信息。"""
    # 企业级：启动前校验关键配置（生产环境禁止默认密码/缺 LLM Key/缺服务认证密钥）
    validate_settings()
    setup_logging()
    init_db()
    # 长期记忆过期清理定时任务（每小时）
    start_scheduler()
    # 打印启动完成信息（服务地址 / Swagger / 路由映射），对齐 Node 网关启动风格
    _print_startup_banner(app)
    yield
    shutdown_scheduler()


app = FastAPI(
    title=settings.app_name,
    version=__version__,
    description=(
        "AI 知识库 Python 服务（ai-server），独立 AI 能力服务。\n\n"
        "由各语言后端网关（Node/Java 等）代理访问：网关校验登录后，"
        "通过请求头透传用户身份（X-User-Id / X-Username）与服务认证密钥（X-Api-Key）。\n\n"
        "本服务负责知识库 / 文档 / 分片 / 对话与 AI 能力（解析、向量化、RAG）。"
    ),
    lifespan=lifespan,
    debug=settings.debug,
    docs_url="/docs",
    openapi_url="/openapi.json",
)


def custom_openapi() -> dict:
    """自定义 OpenAPI：注入服务间认证（X-Api-Key）安全方案，便于接入方联调。

    配置 SERVICE_API_KEY 后，/docs 页面可通过 Authorize 输入密钥直接测试全部 /v1 接口。
    """
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(
        title=settings.app_name,
        version=__version__,
        description=app.description,
        routes=app.routes,
    )
    # 声明服务部署地址（网关代理 / 直连均可）
    schema.setdefault("servers", [{"url": "/", "description": "当前实例（一般经网关代理访问）"}])
    if settings.service_api_key:
        schema.setdefault("components", {})
        schema["components"]["securitySchemes"] = {
            "ServiceApiKey": {
                "type": "apiKey",
                "in": "header",
                "name": settings.service_auth_header,
                "description": "服务间认证密钥（SERVICE_API_KEY），由后端接入方统一注入",
            }
        }
        # 为每个 /v1 业务接口声明需要该安全方案（/health 除外，公开端点）
        for path, operations in schema.get("paths", {}).items():
            if path.startswith("/v1"):
                for operation in operations.values():
                    if isinstance(operation, dict):
                        operation["security"] = [{"ServiceApiKey": []}]
    app.openapi_schema = schema
    return schema


app.openapi = custom_openapi

# CORS：白名单化（企业级），仅允许配置的前端/网关源访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 请求访问日志
app.add_middleware(AccessLogMiddleware)
# 操作审计日志（写操作自动采集落库，业务零侵入）
app.add_middleware(OperLogMiddleware)

# 全局统一异常处理器（输出 {code, message, data} 结构）
register_exception_handlers(app)

# 健康检查（公开端点，无需服务认证）：/health、/health/ready
app.include_router(health_router)
# 业务路由（/v1 前缀 + 全局服务认证，见 app.api.router）
app.include_router(api_router)
