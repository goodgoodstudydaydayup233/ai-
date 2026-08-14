# server — AI 知识库后端网关（NestJS）

基于 **NestJS 11 + TypeORM + MySQL + Redis** 的后端网关服务，承担系统核心职责：**登录认证、RBAC 权限管控、系统管理（用户/角色/菜单/字典/配置/通知/定时任务/操作审计/监控）**，并作为唯一对外入口，将 AI 知识库相关能力（知识库、对话、模型配置、长期记忆、联网搜索、统计）**代理转发**给独立的 Python AI 服务（`ai-server`）。

本服务是「AI 知识库」四端（`server` / `ai-server` / `web-admin` / `app_ai_knowledge_base`）中的**后端中枢**，所有流量必须经过本网关鉴权后才会抵达 Python AI 服务。

## 架构定位

```
web-admin (Vue3)  ──┐
                    ├──► server (NestJS 网关) ── HTTP(REST/SSE) ──► ai-server (Python FastAPI)
App (Flutter)    ──┘        │                                          │
                            ├─ 认证 / RBAC 权限 / 系统管理              ├─ 知识库/文档/向量/RAG/对话
                            ├─ 用户/角色/菜单/字典/配置/通知/任务/日志     ├─ 模型配置/记忆/联网搜索/统计
                            └─ AI 代理（/ai/* 透传 + 身份注入 X-User-Id / X-Admin）└─ 独立 MySQL 库 ai_kb_server
```

**关键设计**：

- **单点鉴权**：全局 `JwtAuthGuard` + `PermissionGuard`，登录 / 刷新 / 验证码走白名单，其余接口全部校验 JWT 并做权限码（`Permission` 装饰器）校验；超级管理员（`app.admin`）放行。
- **AI 能力代理**：`ai-client.service` 将 `/ai/*` 请求转发至 Python 服务，自动注入 `X-User-Id / X-Username / X-Admin` 身份头与可选 `X-Api-Key` 服务认证头；SSE 流式对话透传并支持客户端中断。
- **统一契约**：全局 `TransformInterceptor` 将响应统一为 `{code, msg, data}`；全局异常过滤器统一错误结构；`ValidationPipe` 白名单校验入参。
- **企业级横切**：三层限流（全局 / 接口+IP / 单 IP）、操作日志留痕（`@Log` 装饰器）、登录日志、在线用户管理、Token 黑名单。

## 技术栈

| 类别 | 选择 |
| --- | --- |
| 框架 | NestJS 11、@nestjs/config、@nestjs/swagger |
| 数据库 | TypeORM 0.3 + MySQL 8（`mysql2`） |
| 缓存 | ioredis（用户信息 / 验证码 / Token 黑名单 / 字典 / 在线用户） |
| 认证 | JWT（Access 2h / Refresh 7d）、passport-jwt、svg-captcha、bcrypt |
| 任务 | @nestjs/schedule（Cron）、cron |
| 工具 | class-validator / class-transformer、systeminformation（服务器监控） |

## 目录结构

```
server/
├── config/                        # 环境配置（yaml，按 NODE_ENV 加载）
│   ├── development.yml            # 开发环境（端口 3000、dev-api 前缀、本地 MySQL/Redis、AI 服务地址）
│   └── production.yml             # 生产环境
├── sql/
│   └── init.sql                   # 起步 SQL（完整库 dump：sys_* 系统表 + 菜单/字典种子数据）
├── src/
│   ├── main.ts                    # 入口：CORS、50mb body 解析、全局过滤器/拦截器/守卫/管道、Swagger
│   ├── app.module.ts              # 根模块
│   ├── common/                    # 公共基础设施
│   │   ├── decorators/            #   @Permission / @Roles / @Log / @RateLimiter / @CurrentUser
│   │   ├── dto/ enums/ vo/        #   公共 DTO / 枚举 / 视图对象
│   │   ├── exceptions/ filters/   #   业务异常 + 全局异常过滤器
│   │   ├── guards/                #   JwtAuthGuard / PermissionGuard / RolesGuard
│   │   ├── interceptors/          #   限流 / 日志 / 响应转换拦截器
│   │   └── services/ utils/       #   文件服务、限流服务、菜单构建工具
│   ├── core/                      # 核心配置
│   │   ├── config/                #   AppConfigService（yaml 映射）
│   │   ├── database/              #   TypeORM 配置
│   │   └── redis/                 #   Redis 封装
│   ├── modules/                   # 业务模块（每个模块：controller + service + repository + entity）
│   │   ├── auth/                  # 登录 / 刷新 / 登出 / 验证码
│   │   ├── user/ role/ menu/      # 系统管理：用户 / 角色 / 菜单
│   │   ├── dict/ config/ notice/  # 字典 / 系统配置 / 通知公告
│   │   ├── job/                   # 定时任务管理（Cron）
│   │   ├── log/                   # 操作日志 / 登录日志
│   │   ├── online/                # 在线用户
│   │   ├── server/ cache/         # 服务器监控 / 缓存监控
│   │   ├── captcha/               # 图形验证码
│   │   └── ai/                    # AI 能力代理（网关层，业务在 Python 侧）
│   │       ├── ai-client.service.ts        # 转发核心：身份注入 + SSE 透传 + 会话接口
│   │       ├── ai-chat.controller.ts       # POST /ai/chat/stream（SSE 对话）
│   │       ├── ai-chat-session.controller.ts # 对话会话 CRUD（列表/详情/新建/重命名/删除）
│   │       ├── ai-kb / ai-model-config / ai-chat-config / ai-memory / ai-web-search-config / ai-stats / ai-file-log / ai-oper-log 控制器
│   │       └── dto/                # 各接口入参 DTO（含校验规则）
│   └── types/                     # 全局类型扩展（express.d.ts 扩展 req.userInfo）
├── test/                          # Jest 测试（e2e）
├── package.json / pnpm-lock.yaml  # 依赖与锁文件
├── nest-cli.json / tsconfig.json
└── README_STRUCTURE.md            # src 结构速览（旧版，以本 README 为准）
```

### 分层职责

| 层级 | 职责 | 禁止事项 |
| --- | --- | --- |
| `common/` | 守卫 / 装饰器 / 拦截器 / 过滤器等横切能力 | 不写业务 |
| `core/` | 配置、数据库、Redis 基础设施 | 不依赖业务模块 |
| `modules/*/controller` | 路由、参数校验、权限声明 | 不写 SQL / 不透传 AI 业务逻辑 |
| `modules/*/service` | 业务编排（系统管理侧） | 不直接处理 HTTP 细节 |
| `modules/ai/*` | 仅做**代理转发**与身份注入 | 不实现 AI 业务（由 Python 服务负责） |

## 能力（职能）

**系统基础能力**

- 登录认证：账号密码 + 图形验证码（可配置开关）、Access/Refresh 双令牌、Token 黑名单、登录失败锁定（次数 / 锁定时间可配置）。
- RBAC 权限：用户 ↔ 角色 ↔ 菜单（权限码）三级模型；`@Permission('ai:kb:list')` 等注解级权限校验；超管（admin）默认放行。
- 系统管理：用户 / 角色 / 菜单 / 字典 / 系统配置 / 通知公告 / 定时任务全套 CRUD。
- 审计与监控：操作日志（`@Log` 自动留痕）、登录日志、在线用户强退、服务器状态（CPU/内存/磁盘/负载）、缓存监控、访问限流。

**AI 代理能力（业务在 Python，本端只透传）**

- 知识库 / 文档 / 分片检索、模型配置、AI 助手配置、长期记忆、联网搜索配置、统计看板、文件日志、操作审计：全部 `/ai/*` 接口由网关校验权限后转发 Python，并注入用户身份。
- 对话会话记录：`/ai/chat-sessions` 五个接口（列表 / 详情 / 新建 / 重命名 / 删除），超管可筛选任意用户会话，列表注入 `username`。
- SSE 流式对话：`POST /ai/chat/stream`，透传 Python 的 `text/event-stream`，客户端断开时中止上游流。

## 能力边界（本端不做的事）

- **不落 AI 业务数据**：知识库、文档分片、对话消息、模型配置、记忆等 AI 数据的读写全部在 `ai-server`（独立库 `ai_kb_server`），网关只转发，本地仅存系统管理数据（`sys_*` 表）。
- **不做 AI 推理**：不调用大模型、不做向量检索、不做文档解析，这些由 Python AI 服务完成。
- **不做前端渲染**：页面由 `web-admin`（Vue3）与 `app_ai_knowledge_base`（Flutter）承担。

## 快速开始（git 下拉后）

> 面向刚 `git clone` 拉下来的全新环境。需要先启动依赖（MySQL / Redis），并建议先启动 Python AI 服务（仅对话/知识库等 AI 能力依赖它；纯系统管理可后置）。

### 第 0 步：检查前置环境

| 依赖 | 版本要求 | 说明 |
| --- | --- | --- |
| Node.js | `^20.19.0 \|\| >=22.12.0` | 见 `package.json` engines |
| pnpm | 任意较新版本 | `npm i -g pnpm` |
| MySQL | 5.7+ / 8.0 | 本机或远程均可 |
| Redis | 6+ | 缓存 / Token 黑名单 / 在线用户必需 |
| Git | 任意 | 拉取代码 |

### 第 1 步：拉取代码并安装依赖

```bash
git clone <仓库地址>/server.git
cd server
pnpm install
```

### 第 2 步：初始化数据库

用 `sql/init.sql` 一键建库建表（该文件为完整库 dump，内含 `sys_user` / `sys_role` / `sys_menu` 等系统表与种子数据）：

```bash
# 1. 建库（库名需与 config 中的 database.database 一致）
mysql -uroot -p -e "CREATE DATABASE IF NOT EXISTS ai_sys_nest_server DEFAULT CHARACTER SET utf8mb4;"

# 2. 导入起步 SQL
mysql -uroot -p ai_sys_nest_server < sql/init.sql
```

> 开发环境已开启 `database.synchronize: true`，TypeORM 会自动补齐缺失表结构，`init.sql` 主要提供种子数据（用户 / 菜单 / 字典）。

### 第 3 步：配置 `config/development.yml`

复制后按需修改（本项目 yaml 为配置来源，非 `.env`）：

| 配置项 | 必改？ | 说明 |
| --- | --- | --- |
| `database.password` | ✅ | 本机 MySQL 密码（默认占位 `123456`） |
| `database.host/port/username/database` | 按需 | 非本机 / 非 root / 库名自定义时修改 |
| `redis.host/port/password/db` | 按需 | 默认 `localhost:6379 db=1` |
| `aiService.baseUrl` | 按需 | Python AI 服务地址，默认 `http://localhost:8001`（若你的 AI 服务跑在 8000，改为 8000） |
| `aiService.apiKey` | 生产必配 | 与 Python 侧 `SERVICE_API_KEY` 保持一致；留空 = Python 信任模式（仅开发） |
| `app.admin` | 按需 | 超级管理员用户名（默认 `admin`） |
| `server.port` | 按需 | 网关监听端口（默认 `3000`） |
| `jwt.secret` / `refreshSecret` | 生产必改 | JWT 签名密钥，生产不要用默认值 |

### 第 4 步：启动网关

```bash
# 开发模式（热重载）
pnpm dev

# 生产模式（先构建再启动）
pnpm build && pnpm start:prod
```

启动成功会打印：

```text
Application is running on: http://localhost:3000
API prefix: /dev-api
Swagger API docs: http://localhost:3000/api
```

浏览器打开 `http://localhost:3000/api` 查看接口文档。

### 第 5 步：验证

```bash
# 健康检查 / 验证码（白名单接口，无需登录）
curl http://localhost:3000/dev-api/captcha
```

默认超级管理员账号由 `sql/init.sql` 种子数据提供（通常为 `admin`，密码见种子数据）。

### 常用命令

| 命令 | 说明 |
| --- | --- |
| `pnpm dev` | 开发模式（watch） |
| `pnpm build` | 构建到 `dist/` |
| `pnpm start:prod` | 运行构建产物 |
| `pnpm lint` | ESLint 检查并修复 |
| `pnpm test` / `pnpm test:e2e` | 单元测试 / e2e 测试 |

## 与其它端对接速查

- **web-admin**：Vite 代理 `/dev-api` → 本网关 `http://localhost:3000`。
- **app_ai_knowledge_base**：`--dart-define=API_BASE_URL=http://localhost:3000/dev-api`。
- **ai-server**：本网关转发 `/ai/*` → `aiService.baseUrl`，并携带 `X-Api-Key`（若配置）。

## 常见问题（FAQ）

| 现象 | 原因与处理 |
| --- | --- |
| 启动报数据库连接失败 | `config/development.yml` 的 `database.password` 不对，或 MySQL 未启动 |
| 启动报 Redis 连接失败 | Redis 未启动，或 `redis.host/port/db` 不对 |
| 登录 401 | 账号密码错误；或登录锁定（`sys.login.maxRetryCount` 配置） |
| 接口 403 | 当前账号无对应 `Permission` 权限码；超管（`app.admin`）不受限 |
| 对话/知识库报错 | 检查 `aiService.baseUrl` 是否指向已启动的 Python AI 服务，以及 `apiKey` 是否一致 |
| 修改端口后文档打不开 | 同步修改 `development.yml` 的 `server.port` 与 `swagger.serverUrl` |
