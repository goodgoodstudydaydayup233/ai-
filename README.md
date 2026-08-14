# AI 知识库（AI Knowledge Base）

一套**开箱即用、四端协同**的企业级 AI 知识库系统：涵盖 **系统管理（RBAC）+ 知识库文档解析 / 向量检索 / RAG 对话 / 会话记录 / 长期记忆 / 联网搜索 / 统计看板** 的完整闭环。

四端分别独立建仓，可通过稳定契约自由组合（例如只接 `ai-server` 给任意语言后端，或只跑 `server` + `web-admin` 做系统管理）。

## 项目截图

> 以下为各端部分界面示例（更多页面见各端 README）。

### Web 管理后台（web-admin，Vue 3）

| 对话 | 知识库 |
| --- | --- |
| ![对话](docs/img/web-admin/对话.png) | ![知识库](docs/img/web-admin/知识库.png) |

| AI 配置 | 模型配置 |
| --- | --- |
| ![ai配置](docs/img/web-admin/ai配置.png) | ![模型配置](docs/img/web-admin/模型配置.png) |

| 记忆 | 联网搜索配置 |
| --- | --- |
| ![记忆](docs/img/web-admin/记忆.png) | ![联网搜索配置](docs/img/web-admin/联网搜索配置.png) |

| 看板统计 |
| --- |
| ![看板统计](docs/img/web-admin/看板统计.png) |

### 移动端 App（app_ai_knowledge_base，Flutter）

| 首页 | 对话 | 对话外部 |
| --- | --- | --- |
| ![首页](docs/img/flutter/首页.png) | ![对话](docs/img/flutter/对话%20.png) | ![对话外部](docs/img/flutter/对话外部.png) |

| 知识库文件 | 记忆 |
| --- | --- |
| ![知识库文件](docs/img/flutter/知识库文件.png) | ![记忆](docs/img/flutter/记忆.png) |

## 架构总览（四端分工）

```
┌──────────────────────────────┐      ┌───────────────────────────────────┐
│  web-admin（Vue 3 管理后台）   │      │  app_ai_knowledge_base（Flutter） │
│  系统管理 + AI 知识库（PC）    │      │  AI 知识库移动端复刻               │
└──────────────┬───────────────┘      └───────────────┬───────────────────┘
               │ HTTP（统一经网关校验登录 + RBAC）        │
               ▼                                      ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    server（NestJS 网关，端口 3000）                        │
│  登录鉴权 / RBAC 权限码 / Token / 系统管理数据（sys_*）                     │
│  /ai/* 代理转发 + 注入用户身份头（X-User-Id / X-Username / X-Admin）        │
└──────────────────────────────┬──────────────────────────────────────────┘
                               │ HTTP(REST/SSE) /v1/*
                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│        ai-server（Python FastAPI 独立 AI 服务，端口 8000/8001）             │
│  知识库 / 文档解析 / 向量检索 / RAG 对话 / 会话记录 / 记忆 / 联网搜索 / 统计   │
│  AI 业务数据独立库 ai_kb_server + Milvus/Chroma 向量库                     │
└─────────────────────────────────────────────────────────────────────────┘
```

| 端 | 技术栈 | 定位 / 职能 | 详细文档 |
| --- | --- | --- | --- |
| `server` | NestJS + TypeScript + MySQL + Redis | 后端网关：登录鉴权、RBAC、系统管理数据、AI 接口代理转发 | [server/README.md](server/README.md) |
| `ai-server` | Python + FastAPI + MySQL + Milvus/Chroma | 独立 AI 能力服务：知识库/RAG/对话/记忆/联网搜索等全部 AI 业务落地，可被任意语言后端接入 | [ai-server/README.md](ai-server/README.md) |
| `web-admin` | Vue 3 + Vite + TypeScript + Element Plus | PC 管理后台：系统管理 + AI 知识库目录 | [web-admin/README.md](web-admin/README.md) |
| `app_ai_knowledge_base` | Flutter（Dart） | AI 知识库移动端复刻，复用全部后端接口，零新增后端 | [app_ai_knowledge_base/README.md](app_ai_knowledge_base/README.md) |

## 核心能力

- **系统管理（server + web-admin）**：用户 / 角色 / 菜单三级 RBAC、字典、系统配置、通知公告、定时任务、操作 / 登录日志、在线用户、服务器与缓存监控。
- **知识库与 RAG（ai-server）**：多格式文档上传解析 → 智能分片 → 本地 Embedding 向量化 → Milvus / Chroma 双后端检索 → 引用注入对话，SSE 流式输出。
- **AI 对话与会话记录（四端）**：会话列表 / 新建 / 切换 / 重命名 / 删除，空白新会话置顶，无会话自动创建；超管可见全部用户会话并按用户筛选（默认仅见自己）；切换 AI 配置不影响当前会话。
- **AI 助手配置与模型配置（ai-server）**：系统提示词、记忆轮数、关联知识库、长期记忆、检索扩展、联网搜索开关；服务商字典、API Key 加密、多模态、用户级 / 共享级作用域。
- **长期记忆（ai-server）**：对话时 / 定时抽取、分页搜索编辑、类型与重要度、保留天数与过期清理。
- **联网搜索（ai-server）**：博查 / Tavily 双服务商独立配置 + 共享回退偏好。
- **统计看板（ai-server）**：资源总览 + 对话 / 联网搜索 / 检索按日趋势。
- **统一契约与可观测性**：`/v1` 版本化 API、统一 `{code, message, data}` 错误结构与分页结构、服务间认证（`X-Api-Key`）、操作审计日志、健康 / 就绪探针。

## 快速起步（git 下拉后）

> 每个端都是独立仓库，拉下后按各端 README 完整执行。**建议启动顺序**：`ai-server` → `server` → `web-admin` / `app_ai_knowledge_base`（系统管理功能可先跑 `server` + `web-admin`，AI 能力依赖 `ai-server`）。

### ① ai-server（Python AI 服务，端口默认 8000）

```bash
git clone <仓库地址>/ai-server.git
cd ai-server
py -3.14 -m venv .venv            # Windows；Linux/macOS 用 python3.14
source .venv/bin/activate         # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e ".[ai,dev]"        # 全量（含 AI/ML 依赖，体积大属正常）
cp .env.example .env              # Windows: copy .env.example .env，改 MYSQL_PASSWORD 等
mysql -uroot -p < sql/init.sql    # 一键建库建表（库 ai_kb_server）
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

> 端口需与 `server` 网关配置 `aiService.baseUrl` 一致（默认指向 `http://localhost:8001`，若用 8000 启动请在 `server/config/development.yml` 中改）。

### ② server（NestJS 网关，端口 3000）

```bash
git clone <仓库地址>/server.git
cd server
pnpm install
mysql -uroot -p -e "CREATE DATABASE IF NOT EXISTS ai_sys_nest_server DEFAULT CHARACTER SET utf8mb4;"
mysql -uroot -p ai_sys_nest_server < sql/init.sql
# 复制并修改 config/development.yml：database.password、aiService.baseUrl/apiKey 等
pnpm dev
```

> 依赖 MySQL 与 Redis（默认 `localhost:6379`）。

### ③ web-admin（Vue 3 管理后台，端口 5173）

```bash
git clone <仓库地址>/web-admin.git
cd web-admin
pnpm install
# 确认 .env.development：VITE_API_BASE_URL=/dev-api、VITE_API_PROXY_TARGET=http://localhost:3000
pnpm dev
```

> 浏览器打开 `http://localhost:5173`，使用 `server` 的 `sql/init.sql` 种子账号登录（默认管理员 `admin`）。

### ④ app_ai_knowledge_base（Flutter App）

```bash
git clone <仓库地址>/app_ai_knowledge_base.git
cd app_ai_knowledge_base
flutter pub get
flutter run -d chrome --no-web-resources-cdn --dart-define=API_BASE_URL=http://localhost:3000/dev-api
```

> Web 调试必须加 `--no-web-resources-cdn`（避免从 Google CDN 拉资源白屏）；真机 / 模拟器地址参考各端 README（Android 模拟器用 `http://10.0.2.2:3000/dev-api`）。

## 四端联动关系

- `web-admin` / `app_ai_knowledge_base` → 统一经 `server` 网关（登录 + RBAC + Token）→ 网关转发 `/ai/*` 到 `ai-server` 并注入身份头。
- `server` 负责**系统管理数据**（`sys_*`）与**鉴权决策**；`ai-server` 负责**全部 AI 业务数据**（独立库 `ai_kb_server`）。
- `ai-server` 是语言无关的独立服务：任意后端（Java / C# / Go / Node 等）可按 [ai-server/docs/INTEGRATION.md](ai-server/docs/INTEGRATION.md) 直接接入，网关只是本仓库提供的现成参考实现。

## 各端文档导航

| 端 | 快速开始 | 能力 / 边界 | 接口说明 |
| --- | --- | --- | --- |
| server | [快速开始](server/README.md#快速开始git-下拉后) | [能力（职能）](server/README.md#能力职能) / [能力边界](server/README.md#能力边界本端不做的事) | [与其它端对接速查](server/README.md#与其它端对接速查) |
| ai-server | [快速开始](ai-server/README.md#快速开始保姆级) | [能力（职能）](ai-server/README.md#能力职能) / [能力边界](ai-server/README.md#能力边界本服务不做的事) | [多语言接入](ai-server/README.md#多语言接入java--c--go-等) / [docs/INTEGRATION.md](ai-server/docs/INTEGRATION.md) |
| web-admin | [快速开始](web-admin/README.md#快速开始git-下拉后) | [能力（职能）](web-admin/README.md#能力职能) / [能力边界](web-admin/README.md#能力边界本端不做的事) | [与其它端对接速查](web-admin/README.md#与其它端对接速查) |
| app_ai_knowledge_base | [快速开始](app_ai_knowledge_base/README.md#快速开始git-下拉后起步) | [核心能力](app_ai_knowledge_base/README.md#核心能力) / [能力边界](app_ai_knowledge_base/README.md#能力边界本端不做的事) | [接口接入说明](app_ai_knowledge_base/README.md#接口接入说明) |
