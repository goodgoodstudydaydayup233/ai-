# ai-server — AI 知识库 Python 服务（独立 AI 能力服务）

面向**知识库管理 / 文档解析 / 向量化检索 / RAG 问答 / 对话会话记录 / 长期记忆 / 联网搜索**的独立 AI 能力服务，以稳定的 REST 契约（`/v1/*`）对外提供能力，可被任意语言后端（Node / Java / Go / .NET 等）接入，不直接暴露给浏览器。

在「AI 知识库」四端（`server` / `ai-server` / `web-admin` / `app_ai_knowledge_base`）中承担**全部 AI 业务落地**：所有 AI 数据的存储与计算（知识库、文档分片、对话消息、模型配置、记忆、联网搜索、统计）都在本服务完成。

## 架构定位

```
web-admin (Vue3)
      │ 统一经后端网关（校验登录 + RBAC）
      ▼
后端网关（Node / Java / 其它语言） ── HTTP(REST/SSE) ──► 本服务 (Python, FastAPI)
                                                          │
                                                          ├─ 知识库/文档/对话/会话数据（独立 MySQL 库 ai_kb_server）
                                                          ├─ 文档解析 + 文本分片
                                                          ├─ 本地 Embedding 向量化
                                                          ├─ Milvus / Chroma 向量检索（双后端）
                                                          └─ 在线 LLM（OpenAI 兼容协议）流式生成
```

**关键设计（独立服务规范）**：

- **自包含、可换语言**：AI 领域数据由本服务自管（独立 MySQL 库），对外仅暴露稳定 REST 契约；后端网关可随时从 Node 替换为 Java 等，本服务零改动。
- **服务间认证**：所有 `/v1` 业务接口强制校验 `X-Api-Key`（配置 `SERVICE_API_KEY` 后），防止任意调用方伪造用户身份头越权访问。
- **身份透传**：登录与 RBAC 由后端网关负责，网关校验后通过 `X-User-Id / X-Username / X-Admin` 请求头注入用户身份，本服务据此做数据归属过滤与超管放行。
- **统一契约**：错误结构统一为 `{code, message, data}`；分页统一为 `{list, total, page, page_size}`；版本化 API（`/v1`）。
- **可观测性**：请求访问日志 + 操作审计日志（写操作自动落库）+ 健康/就绪检查（`/health`、`/health/ready`）。

## 技术栈

- Python 3.14 / FastAPI / uvicorn
- SQLAlchemy 2.x + PyMySQL（MySQL 数据持久化）
- pydantic / pydantic-settings（配置与启动校验）
- sentence-transformers（本地 Embedding）
- pymilvus / chromadb（向量库双后端，`auto` 模式自动回退）
- openai SDK（在线 LLM，兼容 DeepSeek / 通义 / OpenAI 等）
- alembic（数据库迁移）、APScheduler（定时清理）

## 能力（职能）

**知识库 / RAG 核心**

- 知识库与文档管理：分页列表、新建 / 编辑 / 删除（级联清理向量）、文档上传 / 重命名 / 删除 / 下载、解析状态跟踪。
- 文档解析流水线：多种文件格式解析 → 文本清洗 → 智能分片 → 本地 Embedding 向量化 → 写入向量库（Milvus / Chroma 双后端，`auto` 自动降级）。
- 向量检索：知识库内 TopK 检索、检索扩展（query 扩展）、检索结果作为上下文注入对话。
- RAG 问答：SSE 流式对话，知识库引用 / 联网来源 / 思考过程随流下发给前端。

**对话与模型**

- 对话会话记录：会话 CRUD（列表 / 详情 / 新建 / 重命名 / 删除）、消息落库（用户 / 助手消息 + meta）、单用户空白会话幂等约束、空白新会话置顶排序、超管按用户筛选。
- 模型配置：服务商字典（内置 6 家）、用户 API Key AES-256-GCM 加密存储、默认模型、多模态开关、用户级 / 共享级作用域。
- AI 助手配置：系统提示词、短对话记忆轮数、关联知识库多选、长期记忆参数、检索扩展、联网搜索与展示开关、温度 / 最大 Token。
- 在线 LLM：OpenAI 兼容协议（DeepSeek / 通义 / OpenAI 等），支持推理模型思考内容流式输出。

**记忆 / 搜索 / 统计**

- 长期记忆：抽取（定时 / 对话时）、分页 / 搜索 / 编辑、类型 / 重要度、保留天数与过期清理。
- 联网搜索：博查 / Tavily 双服务商独立配置、共享回退偏好。
- 统计看板：资源总览 + 对话 / 联网搜索 / 检索按日聚合趋势。

**治理与安全**

- 服务间认证（`X-Api-Key`）、用户身份透传（`X-User-Id / X-Username / X-Admin`）与数据归属隔离。
- 操作审计日志、文件操作日志、访问日志、统一错误结构与分页契约、健康 / 就绪探针。

## 能力边界（本服务不做的事）

- **不做登录与 RBAC 决策**：登录、Token、权限码由后端网关（`server`）负责，本服务只信任网关透传的身份头；未配置 `SERVICE_API_KEY` 时默认信任模式，生产必须配置。
- **不持有系统管理数据**：用户 / 角色 / 菜单等 `sys_*` 数据在网关侧 MySQL，本服务只存 `ai_` 前缀的 AI 业务数据。
- **不提供面向浏览器的页面**：本服务只暴露 REST/SSE 接口，界面由 web-admin / App 承担。

## 目录结构

```
ai-server/
├── app/
│   ├── main.py                 # FastAPI 入口（启动 banner、OpenAPI 安全方案、健康检查、中间件注册）
│   ├── core/                   # 核心基础设施
│   │   ├── config.py           # 全局配置（.env 加载，生产启动校验）
│   │   ├── logging.py          # 日志（控制台/文件双通道，按大小轮转 + gzip 压缩）
│   │   ├── scheduler.py        # 定时任务（记忆过期清理、审计日志保留清理）
│   │   └── exception_handlers.py # 统一异常 → {code, message, data}
│   ├── db/                     # 数据库（engine/session/init_db）
│   ├── api/
│   │   ├── deps.py             # 公共依赖：服务认证 verify_service_auth、DB 会话、用户身份
│   │   ├── router.py           # 总路由聚合（/v1 前缀 + 全局服务认证）
│   │   └── v1/                 # 业务路由：health/kb/document/chat/chat_session/model_config/chat_config/memory/web_search_config/statistics/oper_log/file_log
│   ├── models/                 # SQLAlchemy ORM 模型（13 张表，均 ai_ 前缀，独立库 ai_kb_server）
│   ├── schemas/                # Pydantic 请求/响应模型
│   ├── services/               # 业务服务层
│   │   ├── chat_session_service.py  # 对话会话：CRUD / 消息落库 / 幂等空白会话 / 置顶排序
│   │   └── ai/                 # AI 能力：embedding / milvus / vector_store / llm / parser / chunker / memory / web_search
│   └── middlewares/            # 访问日志、操作审计（零侵入）
├── alembic/                    # 数据库迁移脚本（0001~0012，覆盖全量表与字段演进）
├── sql/init.sql                # 独立起步 SQL（建库 ai_kb_server + 全量表 + 服务商种子数据）
├── tests/                      # pytest 测试（含服务认证、级联删除、向量库后端等）
├── docs/INTEGRATION.md         # 多语言后端接入指南（Node/Java 等）
├── scripts/                    # 运维/验证脚本（smoke_http / smoke_milvus / verify_web_search）
├── pyproject.toml              # 权威依赖清单（对标 package.json，含基础/AI/开发可选分组）
├── requirements.txt            # 部署锁定版本（pyproject 扁平化输出，运行时全依赖）
└── .env.example                # 环境变量示例
```

### 代码分层职责约定

| 层级 | 职责 | 禁止事项 |
| ---- | ---- | -------- |
| `api/` | 参数校验、路由转发、依赖注入 | 不写 SQL / 不写 AI 逻辑 |
| `services/` | 业务编排、AI 流水线 | 不直接处理 HTTP 细节 |
| `services/ai/` | AI 能力组件（Embedding/向量库/LLM/解析） | 不感知 HTTP |
| `models/` | ORM 表映射 | 不写业务方法 |
| `schemas/` | 请求/响应模型 | 不写逻辑 |
| `core/` `db/` | 基础设施 | 不依赖业务 |
| `middlewares/` | 横切关注点（访问日志、审计） | 不写业务逻辑 |

## 快速开始（保姆级）

> 面向刚 `git clone` 拉下来的全新环境，按顺序执行即可。Windows 与 Linux/macOS 命令都已给出。

### 第 0 步：检查前置环境（缺哪个装哪个）

| 依赖 | 版本要求 | 检查命令 | 说明 |
| --- | --- | --- | --- |
| Python | **3.14** | `python --version`（Windows 可用 `py -3.14 --version`） | 项目锁定的运行时版本 |
| MySQL | 5.7+ / 8.0 | `mysql --version` | 本机或远程均可，需有账号密码 |
| Git | 任意 | `git --version` | 拉取代码 |
| Milvus | 可选（2.4+） | `docker ps`（若已部署） | **不装也能跑**：`auto` 模式自动回退内置 Chroma |

### 第 1 步：拉取代码并进入目录

```bash
git clone <仓库地址>/ai-server.git
cd ai-server
```

### 第 2 步：创建虚拟环境（隔离依赖，避免污染系统 Python）

```bash
# Windows（用 py 启动器指定 3.14）
py -3.14 -m venv .venv

# Linux / macOS
python3.14 -m venv .venv
```

激活虚拟环境（**每次新开终端都要重新激活**）：

```bash
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# Windows CMD
.venv\Scripts\activate.bat

# Linux / macOS
source .venv/bin/activate
```

激活成功后，终端提示符前会出现 `(.venv)` 前缀。

### 第 3 步：安装依赖

**推荐（一步到位，开发全量：基础 + AI/ML + 测试）：**

```bash
pip install -e ".[ai,dev]"
```

按需场景的等价命令：

| 场景 | 命令 |
| --- | --- |
| 全量开发（含测试） | `pip install -e ".[ai,dev]"` |
| 仅运行 + AI 能力（无测试） | `pip install -e ".[ai]"` |
| 仅基础运行（无 AI/测试） | `pip install -e "."` |
| 部署 / 容器（免构建） | `pip install -r requirements.txt` |

> 说明：
> - `pip install -e .` 会读取 [pyproject.toml](pyproject.toml)（权威清单，对标 package.json），自动解析分组依赖。
> - AI 分组包含 **torch（体积数 GB）**，下载耗时较长属正常；Embedding 模型 `BAAI/bge-large-zh-v1.5` 首次调用时自动下载，国内网络可先设置 `HF_ENDPOINT=https://hf-mirror.com`。
> - 若已安装 uv（`uv` 对标 pnpm，速度更快），可改用 `uv pip install -e ".[ai,dev]"`，等价。

### 第 4 步：配置环境变量 `.env`

```bash
# Windows
copy .env.example .env

# Linux / macOS
cp .env.example .env
```

用编辑器打开 `.env`，**至少改/确认以下几项**：

| 配置项 | 必改？ | 说明 |
| --- | --- | --- |
| `MYSQL_PASSWORD` | ✅ | 你本机 MySQL 的密码（默认占位 `123456` 不改连不上） |
| `MYSQL_HOST` / `MYSQL_PORT` / `MYSQL_USER` | 按需 | 若 MySQL 非本机/非 root，需同步修改 |
| `SERVICE_API_KEY` | ✅ 生产必配 | 服务间认证密钥，见下方「生成方法」；开发可先留空（信任模式） |
| `MODEL_CONFIG_SECRET_KEY` | 建议改 | 用户 API Key 加密密钥（长度 ≥16，仅对生产强制） |
| `VECTOR_STORE_BACKEND` | 按需 | `auto`（默认，Milvus 可达则用 Milvus，否则回退 Chroma）/ `milvus` / `chroma` |
| `SERVER_PORT` | 按需 | 启动信息展示用端口，保持与启动命令的 `--port` 一致（默认 8000） |

**`SERVICE_API_KEY` 生成方法**（任选其一）：

```bash
openssl rand -hex 32          # Windows / Linux / macOS 均可
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"   # 或 Python
```

把输出粘贴到 `.env` 的 `SERVICE_API_KEY=` 后。**密钥不要提交到 Git**（`.gitignore` 已排除 `.env`）。

### 第 5 步：初始化数据库（两种方式任选其一）

**方式一（推荐）：直接执行起步 SQL，一键建库建表**

```bash
mysql -uroot -p < sql/init.sql
```

[sql/init.sql](sql/init.sql) 会自动创建 `ai_kb_server` 库、11 张业务表（含索引与种子数据；`ai_chat_session` / `ai_chat_message` 两张表由服务启动时自动创建），脚本幂等可重复执行，且与 Node 网关的 `server/sql/init.sql` 互不依赖。

**方式二：只建库，表结构由服务启动时自动创建**

```bash
mysql -uroot -p -e "CREATE DATABASE IF NOT EXISTS ai_kb_server DEFAULT CHARACTER SET utf8mb4;"
```

服务启动时 `init_db()` 会自动补齐缺失表。

> 已执行过 `init.sql` 的全新环境，后续若用 Alembic 管理演进，先执行 `alembic stamp head` 标记基线，避免重复建表报错。

### 第 6 步：启动服务

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

启动成功后终端会打印（对齐 Node 网关风格）：

```text
Application is running on: http://localhost:8000
API prefix: /v1
Swagger API docs: http://localhost:8000/docs
ReDoc docs: http://localhost:8000/redoc
Swagger JSON (for Apifox import): http://localhost:8000/openapi.json
路由映射：
  Mapped {GET /v1/health/ready} route
  ...
```

> `--reload` 仅开发用（改代码自动重启）；生产部署去掉 `--reload`。

### 第 7 步：验证服务可用

```bash
# 健康检查（无需认证）
curl http://localhost:8000/health
curl http://localhost:8000/health/ready

# Swagger 接口文档（浏览器打开）
start http://localhost:8000/docs
```

看到 `{"status":"ok"}` 及文档页可正常打开即起步完成。

### 第 8 步：接入后端网关（可选）

本服务不直接暴露给浏览器，需由 Node/Java 网关转发并注入认证头（`X-Api-Key` + `X-User-Id`）。接入示例见 **[docs/INTEGRATION.md](docs/INTEGRATION.md)**（含 Node/Java/curl 完整代码）。

### 常见问题（FAQ）

| 现象 | 原因与处理 |
| --- | --- |
| 启动报 `'uvicorn' is not recognized`（找不到命令） | 虚拟环境未激活：先执行 `.\.venv\Scripts\Activate.ps1`（详见第 2 步），或改用 `.\.venv\Scripts\python.exe -m uvicorn ...` 直接调用 |
| 启动报 `Can't connect to MySQL server` | `.env` 里 `MYSQL_*` 不对，或 MySQL 未启动；先 `mysql -uroot -p` 手工验证能连 |
| 启动报 `pydantic 校验失败 / 字段缺失` | `.env` 与 [.env.example](.env.example) 不一致，重新 `copy .env.example .env` 后按需修改 |
| 日志提示 `Milvus 探测不可达，自动回退 Chroma` | **正常**：未部署 Milvus 或不可达，服务自动降级为内置 Chroma，不影响使用 |
| 接口报 `401 服务认证失败` | 已配置 `SERVICE_API_KEY` 但请求没带 `X-Api-Key` 头，或值不一致 |
| 端口被占用 | 换端口：`uvicorn app.main:app --port 8001`，并同步改 `.env` 的 `SERVER_PORT=8001` |
| 下载 Embedding 模型超时 | 设置 `HF_ENDPOINT=https://hf-mirror.com` 后用国内镜像 |

## 数据库

使用独立 MySQL 库 `ai_kb_server`（与业务系统共用 MySQL 实例，独立库名）。**初始化操作见上文「第 5 步」**，此处说明库与迁移策略：

- **起步脚本**：[sql/init.sql](sql/init.sql) —— 一键建库 + 11 张业务表 + 内置 6 家模型服务商种子数据（`ai_chat_session` / `ai_chat_message` 由启动时自动补齐），幂等可重复执行，且与 Node 网关的 `server/sql/init.sql` 互不依赖（保证 ai-server 可独立起步）。
- **自动建表**：服务启动时 `app/db/init_db.py` 会补齐缺失表（幂等，失败仅告警不阻塞）。
- **schema 演进**：结构变更用 Alembic 迁移（`alembic/versions/`，0001~0012）。已用 `init.sql` 初始化的全新环境，执行 `alembic stamp head` 标记基线后，后续用 `alembic upgrade head` 演进即可。

## 配置说明（`.env`）

| 配置项 | 说明 | 生产要求 |
| --- | --- | --- |
| `APP_ENV` | 运行环境（development/production） | `production` |
| `SERVER_HOST` / `SERVER_PORT` | 启动信息展示用的监听地址/端口（实际监听以启动命令 `--host/--port` 为准） | 与启动命令一致 |
| `MYSQL_PASSWORD` | MySQL 密码 | 禁止默认值 |
| `MODEL_CONFIG_SECRET_KEY` | 用户 API Key 加密密钥（AES-256-GCM，长度 ≥16） | 必配 |
| `SERVICE_API_KEY` | 服务间认证密钥（长度 ≥16） | 必配 |
| `VECTOR_STORE_BACKEND` | 向量库后端：auto / milvus / chroma | 建议显式指定 |
| `UPLOAD_ALLOWED_EXTS` | 上传扩展名白名单 | 按需收紧 |
| `UPLOAD_MAX_SIZE_MB` | 单文件大小上限（MB） | 按需调整 |

完整配置项见 [.env.example](.env.example)。

## 服务间认证（重要）

`ai-server` 是独立服务，身份来自网关透传头（`X-User-Id / X-Username`）。为防止任意调用方伪造身份越权访问，生产环境**必须**配置 `SERVICE_API_KEY`：

- 配置后，所有 `/v1/*` 接口要求请求头携带 `X-Api-Key: <SERVICE_API_KEY>`，缺失或错误返回 `401`。
- 网关（Node/Java 等）只需在转发前统一注入该头即可，业务代码无感知。
- 开发/内网可留空（信任模式，依赖网络隔离，不推荐生产使用）。

### 密钥生成方法

`SERVICE_API_KEY` 为随机字符串，长度 ≥16 即可，推荐 **64 位十六进制（32 字节随机数）**。任选其一生成：

```bash
# Windows PowerShell
openssl rand -hex 32

# Linux / macOS
openssl rand -hex 32

# 或使用 Python（与 .venv 共用解释器）
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

生成后写入 `.env`：

```ini
SERVICE_API_KEY=<上一步生成的密钥>
```

> 接入方（Node 网关的 `ai-client.service` / `ai-client.ts` 配置）需持有**同一密钥**并在转发 `/v1/*` 请求时注入 `X-Api-Key` 头；密钥应纳入环境配置管理（如 `.env` / 配置中心），**不要硬编码进代码或提交到 Git**。

详见 [docs/INTEGRATION.md](docs/INTEGRATION.md)「认证机制」章节。

## 多语言接入（Java / C# / Go 等）

本服务只暴露 HTTP(REST/SSE) 契约，任意语言后端接入只需三步：

1. **统一请求头**：每个 `/v1/*` 请求携带服务认证密钥 + 用户身份头；
2. **统一异常解析**：`4xx/5xx` 响应体固定为 `{code, message, data}`，按此解析即可拿到人类可读错误；
3. **流式对话**：`POST /v1/chat/stream` 按 SSE 事件格式（`data: {...}\n\n`，`[DONE]` 结束）逐条解析增量。

### 统一请求头（所有语言一致）

| 请求头 | 必填 | 说明 |
| --- | --- | --- |
| `X-Api-Key` | 生产必填 | 与 `SERVICE_API_KEY` 一致，缺失/错误返回 `401` |
| `X-User-Id` | 是 | 当前登录用户 ID（**由网关在登录/RBAC 校验后注入**，绝不透传前端可控值） |
| `X-Username` | 否 | 当前登录用户名，用于审计日志展示 |
| `X-Admin` | 否 | 网关判定当前用户为**超级管理员**后注入 `X-Admin: 1`，开放管理面全量视角（如长期记忆按用户过滤） |

### Java（Spring Boot + RestTemplate）

```java
/** ai-server 客户端（Java/Spring 接入示例） */
public class AiClient {
    private final RestTemplate rest;
    private final String baseUrl;
    private final String apiKey;

    public AiClient(String baseUrl, String apiKey) {
        this.baseUrl = baseUrl;
        this.apiKey = apiKey;
        this.rest = new RestTemplate();
    }

    /** 组装统一请求头：服务认证 + 用户身份透传 */
    private HttpHeaders headers(String userId, String username) {
        HttpHeaders h = new HttpHeaders();
        h.setContentType(MediaType.APPLICATION_JSON);
        h.set("X-Api-Key", apiKey);
        h.set("X-User-Id", userId);
        h.set("X-Username", username);
        // 网关判定超管后：h.set("X-Admin", "1");
        return h;
    }

    /** 创建知识库 */
    public JsonNode createKb(String userId, String username, String name, String description) {
        Map<String, Object> body = new HashMap<>();
        body.put("name", name);
        body.put("description", description);
        return rest.postForObject(baseUrl + "/kb", new HttpEntity<>(body, headers(userId, username)), JsonNode.class);
    }

    /** 知识库分页列表（分页结构固定为 {list, total, page, page_size}） */
    public JsonNode listKbs(String userId, String username, int page, int pageSize) {
        return rest.exchange(baseUrl + "/kb?page={page}&page_size={pageSize}",
                HttpMethod.GET, new HttpEntity<>(headers(userId, username)), JsonNode.class, page, pageSize).getBody();
    }
}
```

### C#（.NET 6+ / HttpClient）

```csharp
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;

/// <summary>ai-server 客户端（C# / .NET 接入示例）</summary>
public class AiServerClient
{
    private readonly HttpClient _http;
    private readonly string _baseUrl;

    public AiServerClient(string baseUrl, string apiKey)
    {
        _baseUrl = baseUrl;
        _http = new HttpClient();
        // 服务认证密钥：全局默认头即可
        _http.DefaultRequestHeaders.Add("X-Api-Key", apiKey);
    }

    /// <summary>注入用户身份头（网关在登录/RBAC 校验后调用；超管额外加 X-Admin: 1）</summary>
    public void SetIdentity(string userId, string username, bool isSuperAdmin = false)
    {
        _http.DefaultRequestHeaders.Remove("X-User-Id");
        _http.DefaultRequestHeaders.Remove("X-Username");
        _http.DefaultRequestHeaders.Remove("X-Admin");
        _http.DefaultRequestHeaders.Add("X-User-Id", userId);
        _http.DefaultRequestHeaders.Add("X-Username", username);
        if (isSuperAdmin) _http.DefaultRequestHeaders.Add("X-Admin", "1");
    }

    /// <summary>创建知识库</summary>
    public async Task<JsonElement> CreateKbAsync(string name, string description, CancellationToken ct = default)
    {
        var body = JsonSerializer.Serialize(new { name, description });
        var resp = await _http.PostAsync($"{_baseUrl}/kb",
            new StringContent(body, Encoding.UTF8, "application/json"), ct);
        return await ReadAsync(resp, ct);
    }

    /// <summary>知识库分页列表</summary>
    public async Task<JsonElement> ListKbsAsync(int page = 1, int pageSize = 10, CancellationToken ct = default)
        => await ReadAsync(await _http.GetAsync($"{_baseUrl}/kb?page={page}&page_size={pageSize}", ct), ct);

    /// <summary>统一响应解析：非 2xx 抛 message，2xx 直接返回业务数据</summary>
    private static async Task<JsonElement> ReadAsync(HttpResponseMessage resp, CancellationToken ct)
    {
        var text = await resp.Content.ReadAsStringAsync(ct);
        var json = JsonDocument.Parse(text).RootElement.Clone();
        if (!resp.IsSuccessStatusCode)
            throw new Exception(json.TryGetProperty("message", out var m) ? m.GetString() : $"HTTP {(int)resp.StatusCode}");
        return json;
    }
}

// 使用示例
var ai = new AiServerClient("http://localhost:8000/v1", "your-service-api-key");
ai.SetIdentity("10001", "admin", isSuperAdmin: true);
await ai.CreateKbAsync("产品手册", "产品使用说明");
var list = await ai.ListKbsAsync(1, 10);
```

### Go / Python / curl 等其它语言

接入原理完全一致：拼接 `{baseUrl}/v1/xxx` → 带统一请求头 → 解析 `{code, message, data}`。完整示例（Node / Java / curl / SSE 流式消费）见 **[docs/INTEGRATION.md](docs/INTEGRATION.md)**，接口字段以 `GET /openapi.json` 为准。

## 测试

```bash
python -m pytest -q
```

覆盖：服务间认证、统一错误结构、级联删除一致性、配置校验、日志接口校验等。

## 接口文档

完整接口列表与多语言接入示例见 **[docs/INTEGRATION.md](docs/INTEGRATION.md)**。

## 依赖说明

依赖管理对标 npm 生态：**`pyproject.toml` 为权威清单**（对标 `package.json`），`requirements.txt` 为部署锁定版本（对标 lock 文件输出）：

| 位置 | 内容 | 何时使用 |
| --- | --- | --- |
| `pyproject.toml` → `[project.dependencies]` | 基础运行时依赖（Web/配置/数据库/LLM） | 所有场景 |
| `pyproject.toml` → `[project.optional-dependencies].ai` | AI/ML 重型依赖（sentence-transformers 含 torch / Milvus / Chroma / 文档解析） | 需要知识库/AI 能力时 |
| `pyproject.toml` → `[project.optional-dependencies].dev` | 测试依赖（pytest / httpx） | 本地开发、CI |
| `requirements.txt` | 上述运行时依赖的扁平化锁定版本 | 部署 / Docker 镜像（免构建直接安装） |

> 版本为已验证兼容组合，保证可复现构建；升级请先修改 `pyproject.toml` 并逐个验证，新环境建议 `uv lock` 生成锁文件后再安装。
