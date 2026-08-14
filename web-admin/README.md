# web-admin — AI 知识库管理后台（Vue 3）

基于 **Vue 3 + TypeScript + Vite + Element Plus** 的管理后台前端，是「AI 知识库」四端（`server` / `ai-server` / `web-admin` / `app_ai_knowledge_base`）中的 **PC 端管理界面**。包含完整的系统管理（用户 / 角色 / 菜单 / 字典 / 配置 / 通知 / 定时任务 / 日志 / 监控）与 AI 知识库能力（对话、知识库、模型配置、AI 助手配置、长期记忆、联网搜索、统计、文件日志）。

纯前端工程：**不落库、不持有业务状态**，全部数据通过 `server`（NestJS 网关）提供的接口读写；AI 能力由网关代理至 `ai-server`（Python）完成。

## 架构定位

```
web-admin (Vue3 + Element Plus)
      │  http(s) 代理 /dev-api（Vite dev proxy 或生产反向代理）
      ▼
server (NestJS 网关) ──► ai-server (Python FastAPI)
```

- 开发环境：Vite 内置代理 `/dev-api` → `http://localhost:3000`，自动解决跨域。
- 生产环境：前端构建产物为纯静态文件，由 Nginx 等反向代理 `/dev-api`（或 `/prod-api`）到网关。

## 技术栈

| 类别 | 选择 |
| --- | --- |
| 框架 | Vue 3.5、TypeScript、Vite 8 |
| UI | Element Plus 2.x（含图标、自动导入）、vue-cropper |
| 状态 | Pinia 3（user / permission / app） |
| 路由 | Vue Router 5（动态路由 + 权限守卫） |
| 请求 | Axios（统一拦截器：Token 注入 / 401 刷新 / 错误提示） |
| 图表 | ECharts 6（统计看板） |
| 质量 | vue-tsc（type-check）、oxlint + ESLint、Prettier、Vitest |

## 目录结构

```
web-admin/
├── src/
│   ├── main.ts                    # 入口：创建应用、挂载 Pinia / Router / Element Plus
│   ├── App.vue                    # 根组件
│   ├── api/                       # 接口封装（按模块，统一 axios 实例）
│   │   ├── system/                #   认证 / 用户 / 角色 / 菜单 / 字典 / 配置 / 通知 / 定时任务 / 日志
│   │   ├── monitor/               #   缓存 / 在线用户 / 服务器监控
│   │   └── ai/                    #   chat（对话）/ chat-session（会话记录）/ kb / model-config / chat-config / memory / web-search-config / stats / file-log / oper-log
│   ├── assets/                    # 静态资源与全局样式（亮/暗主题变量）
│   ├── components/                # 通用组件（DictTag、ThemeSwitch、UserFilter 等）
│   ├── config/index.ts            # 全局配置（superAdmin 用户名等）
│   ├── constants/                 # 常量
│   ├── directives/permission.ts   # v-permission 权限指令
│   ├── hooks/                     # 组合式函数（useDict / useTheme / useMenu）
│   ├── layouts/                   # 布局（DefaultLayout：侧边栏 / 导航 / 标签页 / 面包屑）
│   ├── locale/                    # 国际化
│   ├── router/                    # 路由（modules 按模块拆分 + 守卫 guards）
│   │   ├── guards.ts              #   登录校验 / 动态路由 / 权限
│   │   └── modules/               #   dashboard / system / monitor / ai 等
│   ├── stores/                    # Pinia 状态
│   │   ├── modules/user.ts        #   登录态 / 用户信息 / Token 管理
│   │   └── modules/permission.ts  #   权限 / 动态菜单
│   ├── types/                     # 全局 TS 类型（ApiResponse / PaginationResult / UserInfo 等）
│   ├── utils/                     # 工具（auth、request 封装、filter、theme、iconMap 等）
│   └── views/                     # 页面（按模块目录组织）
│       ├── login/                 #   登录页（账号密码 + 验证码）
│       ├── dashboard/             #   首页仪表盘
│       ├── system/                #   用户 / 角色 / 菜单 / 字典 / 配置 / 通知 / 定时任务 / 个人中心
│       ├── monitor/               #   缓存 / 在线用户 / 服务器监控 / 操作日志 / 登录日志
│       ├── error/                 #   403 / 404 / 500 / 维护页 / 网络错误
│       └── ai/                    #   chat（对话页）/ kb（知识库）/ model-config / chat-config / memory / web-search-config / stats / file-log / operlog / search
├── public/                        # 静态资源（favicon）
├── .env.development               # 开发环境：/dev-api 代理到 http://localhost:3000
├── .env.production / .env.staging # 生产 / 预发环境配置
├── vite.config.ts                 # Vite 配置（代理 / 别名 / 自动导入）
├── package.json / pnpm-lock.yaml
├── tsconfig*.json / vitest.config.ts / eslint.config.ts / .prettierrc.json
└── index.html
```

## 能力（职能）

**系统管理（RBAC 与基础设施）**

- 登录认证：账号密码 + 图形验证码、Access/Refresh Token 无感刷新、登录状态持久化与恢复。
- 用户 / 角色 / 菜单：三级权限模型的可视化维护，动态路由按权限生成，`v-permission` 指令做按钮级控制。
- 字典 / 系统配置 / 通知公告 / 定时任务：基础数据与运维能力的管理页面。
- 日志与监控：操作日志、登录日志、在线用户、服务器状态、缓存监控页面。

**AI 知识库（PC 端对话与配置）**

- **AI 对话**（`/ai/chat`）：会话记录管理（新建 / 切换 / 重命名 / 删除，空白新会话置顶）、SSE 流式对话、思考过程展示、知识库引用与联网来源展示、切换 AI 配置 / 模型（超管可见归属用户）、多模态图片、中断生成；超管可查看并筛选所有用户会话（默认仅见自己）。
- **知识库**（`/ai/kb`）：知识库与文档管理（上传 / 重命名 / 删除 / 预览）、向量检索。
- **模型配置**（`/ai/model-config`）：服务商列表、默认模型、多模态开关、用户级 / 共享级作用域，单条展示归属用户。
- **AI 助手配置**（`/ai/chat-config`）：系统提示词、短对话记忆轮数、关联知识库、长期记忆、检索扩展、联网搜索开关、温度 / 最大 Token。
- **长期记忆**（`/ai/memory`）：分页列表、搜索、新增 / 编辑、清理过期。
- **联网搜索配置**（`/ai/web-search-config`）：博查 / Tavily 双服务商配置。
- **统计看板**（`/ai/stats`）：资源总览 + 对话 / 联网搜索 / 检索趋势图。
- **文件日志 / 操作日志**：AI 侧审计与文件记录查看。

## 能力边界（本端不做的事）

- **不落库**：前端不持有任何业务数据，读写全部走后端接口。
- **不做鉴权决策**：页面权限只是体验层过滤，接口仍由网关 `PermissionGuard` 强校验；本端隐藏入口不代表绕过安全。
- **不实现 AI 业务**：对话生成、知识库解析 / 向量检索、模型调用等由 `ai-server` 完成，本端仅展示与交互。

## 快速开始（git 下拉后）

### 第 0 步：检查前置环境

| 依赖 | 版本要求 | 说明 |
| --- | --- | --- |
| Node.js | `^20.19.0 \|\| >=22.12.0` | 见 `package.json` engines |
| pnpm | 任意较新版本 | `npm i -g pnpm` |

### 第 1 步：拉取代码并安装依赖

```bash
git clone <仓库地址>/web-admin.git
cd web-admin
pnpm install
```

### 第 2 步：配置环境变量

开发环境默认配置在 [.env.development](.env.development)：

```ini
VITE_API_BASE_URL = /dev-api
VITE_API_PROXY_TARGET = http://localhost:3000
```

- `VITE_API_PROXY_TARGET`：后端网关地址，若你的 `server` 不在本机 `3000` 端口，修改此项。
- 生产环境：`pnpm build:prod` 前，确认 `.env.production` 的 `VITE_API_BASE_URL`（通常为 `/prod-api`），由部署侧反向代理转发。

### 第 3 步：启动

```bash
# 开发模式（默认读取 .env.development，热更新）
pnpm dev
# 浏览器打开 Vite 输出的地址（默认 http://localhost:5173）
```

首次访问进入登录页，使用 `server` 的 `sql/init.sql` 种子账号登录（默认管理员 `admin`）。

### 第 4 步：构建与校验

```bash
# 生产构建（type-check + vite build，产物在 dist/）
pnpm build:prod

# 类型检查 / 单测 / lint
pnpm type-check
pnpm test:unit
pnpm lint
```

### 常用命令

| 命令 | 说明 |
| --- | --- |
| `pnpm dev` | 开发服务器（development 模式） |
| `pnpm dev:staging` | 预发模式开发 |
| `pnpm build` | 类型检查 + 构建（当前 mode） |
| `pnpm build:prod` / `build:staging` / `build:dev` | 指定环境构建 |
| `pnpm preview` | 本地预览构建产物 |
| `pnpm lint` | oxlint + ESLint 检查并修复 |
| `pnpm format` | Prettier 格式化 |

## 与其它端对接速查

- **server**：开发代理 `VITE_API_PROXY_TARGET` → 网关 `http://localhost:3000`。
- **app_ai_knowledge_base**：同一套后端接口与权限体系，移动端为 `web-admin` 的复刻。
- **ai-server**：无需直接访问，AI 能力统一经网关代理。

## 常见问题（FAQ）

| 现象 | 原因与处理 |
| --- | --- |
| 登录后 404 / 空白 | 后端未启动或代理目标不对；确认 `server` 已启动且 `VITE_API_PROXY_TARGET` 正确 |
| 接口 401 循环 | Token 过期且刷新失败；重新登录 |
| 页面报 403 | 账号无对应权限码；用超管账号或到「角色 → 权限」授权 |
| 生产部署后接口 404 | 需配置反向代理将 `/prod-api` 转发到网关，且与 `server/config` 的 `app.apiPrefix` 一致 |
| 依赖安装慢 / 失败 | 使用国内镜像源（项目含 `.npmrc`），或 `pnpm install --registry=https://registry.npmmirror.com` |
