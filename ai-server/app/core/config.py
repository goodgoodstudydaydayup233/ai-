"""应用配置模块。

基于 pydantic-settings，从环境变量 / .env 文件加载配置。
所有组件（数据库、Milvus、Embedding、LLM、网关身份头）统一在此声明，
后续新增配置项时在此扩展即可。

使用示例：
    from app.core.config import settings

    # 数据库连接串
    engine = create_engine(settings.mysql_url)
"""
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用全局配置。

    字段名大小写不敏感，读取环境变量时自动匹配（如 MYSQL_HOST -> mysql_host）。
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ===================== 应用 =====================
    app_name: str = "AI Knowledge Base Service"
    app_env: str = "development"
    debug: bool = True
    api_prefix: str = "/v1"
    # 服务监听地址（仅用于启动信息打印展示，实际监听端口以启动命令 --host/--port 为准，
    # 需与启动命令保持一致，避免展示地址与实际端口不符）
    server_host: str = "0.0.0.0"
    server_port: int = 8000
    # 日志文件目录（按大小轮转持久化，重启不丢；生产建议挂独立磁盘）
    app_log_dir: str = "logs"
    # 单份日志文件大小上限（MB）与归档份数：按大小轮转 + gzip 压缩归档，
    # 磁盘占用上限 ≈ app_log_max_size_mb × app_log_backup_count（压缩后实际远小于此）
    app_log_max_size_mb: int = 20
    app_log_backup_count: int = 10
    # 操作审计日志（ai_oper_log）保留天数：超期记录由每日定时任务清理，0 = 永久保留
    oper_log_retention_days: int = 90

    # ===================== 数据库 (MySQL) =====================
    # 与 Node 服务共用 MySQL 实例，但使用独立库，保证 Python 侧数据自管、可整体迁移
    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = "123456"
    mysql_database: str = "ai_kb_server"
    mysql_echo: bool = False

    # ===================== 向量库（Milvus / Chroma 双后端） =====================
    # auto: 优先连接 Milvus，连接失败自动回退内置 Chroma 本地文件夹持久化；
    # milvus / chroma: 强制指定后端（生产环境建议显式指定，避免启动时探测开销）
    vector_store_backend: str = "auto"

    # ---- Milvus（生产级分布式向量库，需独立部署） ----
    milvus_host: str = "localhost"

    milvus_port: int = 19530
    milvus_collection: str = "ai_kb_chunks"
    # 长期记忆向量集合（对话前语义召回相关记忆注入上下文）
    milvus_memory_collection: str = "ai_memory_vectors"
    milvus_vector_dim: int = 1024
    # 向量检索默认返回条数：对话配置未设置 kb_top_k / memory_top_k 时的全局兜底，
    # 同时作为底层 search 未显式传参时的默认（Milvus 与 Chroma 共用）
    milvus_search_top_k: int = 5

    # ---- Chroma（内置轻量方案：本地文件夹持久化，无外部服务依赖，与 LangChain 深度适配） ----
    chroma_persist_dir: str = "data/chroma"
    chroma_collection: str = "ai_kb_chunks"
    chroma_memory_collection: str = "ai_memory_vectors"

    # ===================== Embedding 本地模型 =====================
    embedding_model: str = "BAAI/bge-large-zh-v1.5"
    embedding_device: str = "cpu"

    # ===================== 文档分片 =====================
    # 企业级：分片大小与重叠量可按业务调整；分片越大单次检索上下文越全，重叠避免语义被截断
    chunk_size: int = 500
    chunk_overlap: int = 50

    # ===================== LLM 调用超时 =====================
    # 对话/记忆抽取均使用用户自管模型配置（ai_model_config，API Key 加密存储），
    # 此处仅配置在线调用超时（秒），不维护全局模型参数
    llm_timeout: int = 60

    # ===================== 网关身份透传 =====================
    # 上游后端（Node/Java 等网关）校验登录后，将用户身份放入请求头转发给本服务
    auth_user_id_header: str = "X-User-Id"
    auth_username_header: str = "X-Username"
    # 管理员标识头：网关确认当前用户为超级管理员后注入 X-Admin: 1，
    # 本服务据此开放管理面能力（如长期记忆页查看全部用户数据并区分归属）。
    # 安全前提：该头由网关在登录/RBAC 校验后注入，且 /v1 接口受 SERVICE_API_KEY 服务间认证保护。
    auth_admin_header: str = "X-Admin"

    # ===================== 服务间认证（企业级必配） =====================
    # 本服务为独立 AI 能力服务，可被任意语言后端（Node/Java 等）接入。
    # 为防调用方伪造 X-User-Id 越权访问他人数据，引入共享密钥做服务级认证：
    #   - SERVICE_API_KEY 为空  → 信任模式（仅限内网/开发，不校验密钥，依赖网络隔离）
    #   - 配置 SERVICE_API_KEY 后 → 所有 /v1 接口强制校验请求头（默认 X-Api-Key），
    #     校验失败返回 401。多个后端共用同一密钥或各自注册均可（按部署策略自行管理）
    service_api_key: str = ""
    # 服务认证请求头名称（接入方需携带该头：{service_auth_header}: {service_api_key}）
    service_auth_header: str = "X-Api-Key"

    # ===================== 文件存储 =====================
    # 知识库文件按 kb_id 分目录存放：{upload_dir}/{kb_id}/{uuid}{扩展名}
    # 创建知识库时同步创建对应文件夹，后续上传文件统一归入所属知识库目录
    upload_dir: str = "data/uploads"
    # 允许上传的文件扩展名白名单（企业级安全控制，超出即拒绝）
    upload_allowed_exts: str = ".pdf,.doc,.docx,.md,.markdown,.txt"
    # 单文件大小上限（MB）
    upload_max_size_mb: int = 100

    # ===================== 安全 =====================
    # 跨域白名单（逗号分隔），仅允许网关/前端所在源访问
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # ===================== 模型配置（用户自管 API Key） =====================
    # 用于 AES-256-GCM 加密用户提交的 API Key（ai_model_config.api_key）。
    # 生产环境必须显式配置（MODEL_CONFIG_SECRET_KEY），且长度 >= 16，否则启动校验失败。
    model_config_secret_key: str = "ai-kb-dev-secret-key-0123456789"

    # ===================== 联网搜索（博查 Bocha / Tavily） =====================
    # 用户自管 API Key 加密存储于 ai_web_search_config，此处仅提供默认端点/超时
    web_search_base_url: str = "https://api.bochaai.com/v1/web-search"
    web_search_timeout: int = 5
    # Tavily Search API（POST /search，Authorization: Bearer）
    tavily_base_url: str = "https://api.tavily.com/search"
    # 联网搜索触发门控：开启后仅对"需要实时/时效信息"的输入执行联网搜索，
    # 问候/闲聊/简单算术/纯创作等输入直接跳过（参考主流 AI 助手的意图判断，零成本规则实现，见 IntentGate）
    web_search_gate: bool = True
    # 知识库检索触发门控：开启后问候/闲聊/简单算术/纯创作等输入跳过知识库向量检索，
    # 避免无谓检索消耗（与联网搜索共用 IntentGate 意图规则）
    kb_retrieve_gate: bool = True
    # 长期记忆召回触发门控：开启后问候/闲聊/简单算术/纯创作等输入跳过记忆召回
    #（与联网搜索/知识库检索共用 IntentGate 意图规则）
    memory_retrieve_gate: bool = True

    # ===================== 计算属性 =====================
    @property
    def mysql_url(self) -> str:
        """MySQL 连接串（SQLAlchemy 格式）。"""
        return (
            f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}?charset=utf8mb4"
        )

    @property
    def upload_allowed_ext_list(self) -> List[str]:
        """允许上传的扩展名列表（小写，含点前缀）。"""
        return [e.strip().lower() for e in self.upload_allowed_exts.split(",") if e.strip()]

    @property
    def upload_max_size(self) -> int:
        """单文件大小上限（字节）。"""
        return self.upload_max_size_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> List[str]:
        """CORS 白名单列表。"""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """获取全局配置单例（缓存，避免重复读取 .env）。"""
    return Settings()


# 全局配置单例，业务代码直接 import settings 使用
settings = get_settings()


def validate_settings() -> None:
    """启动前配置校验（企业级安全要求）。

    校验规则：
        - 生产环境：数据库密码不得使用默认值；模型配置加密密钥必配（用户 API Key 加密封存）；
          服务间认证密钥必配（SERVICE_API_KEY，防止调用方伪造用户身份头越权访问）
    """
    if settings.app_env.lower() == "production":
        if not settings.mysql_password or settings.mysql_password == "123456":
            raise RuntimeError("生产环境必须通过 .env 显式配置 MYSQL_PASSWORD，禁止使用默认密码")
        if not settings.model_config_secret_key or len(settings.model_config_secret_key) < 16:
            raise RuntimeError("生产环境必须通过 .env 配置 MODEL_CONFIG_SECRET_KEY（长度 >= 16），用于加密用户 API Key")
        if not settings.service_api_key or len(settings.service_api_key) < 16:
            raise RuntimeError("生产环境必须通过 .env 配置 SERVICE_API_KEY（长度 >= 16），用于服务间认证，防止伪造用户身份")
