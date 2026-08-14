# AI 知识库 App（app_ai_knowledge_base）

基于 Flutter 构建的 AI 知识库移动端应用，是 `web-admin`（AI 知识库目录）的移动端复刻。App 直接复用后端 Node 网关 + Python AI 服务的全部现有接口，**无需新增任何后端接口**，并沿用同一套 RBAC 权限模型进行页面 / 按钮级权限管控。

## 本端职能（在四端中的角色）

| 端 | 角色 |
| --- | --- |
| `server`（NestJS 网关） | 登录鉴权、RBAC 权限码、AI 数据接口代理与转发、超管身份注入 |
| `ai-server`（Python AI 服务） | 全部 AI 业务落地：知识库 / 文档解析 / 向量检索 / 对话与会话记录 / 记忆 / 联网搜索 / 统计的数据与计算 |
| `web-admin`（Vue3 管理后台） | 桌面端管理界面（系统管理 + AI 知识库目录） |
| `app_ai_knowledge_base`（Flutter，**本端**） | web-admin「AI 知识库」目录的移动端复刻，纯前端展示与交互，零新增后端接口 |

## App 说明

### 核心能力

App 覆盖 web-admin「AI 知识库」目录下的全部能力：

| 模块 | 说明 |
| --- | --- |
| AI 对话 | 会话记录管理：会话列表 / 新建 / 切换回看 / 重命名 / 删除，无会话自动创建空白会话（置顶），超管可见全部会话并按用户筛选；选择 AI 助手配置进入会话；支持 SSE 流式输出、思考过程折叠、知识库引用、联网搜索来源、多模态模型；可切换模型 / 中断生成 |
| 知识库 | 分页列表、新建 / 编辑（向量库后端探测、用户级 / 共享级作用域）、文档上传 / 重命名 / 删除 / 下载预览、知识库内向量检索 |
| AI 助手配置 | 系统提示词、短对话记忆轮数、关联知识库（多选）、长期记忆（抽取间隔 / 隔离 / 保留天数 / TopK）、检索扩展、联网搜索与展示开关、温度 / 最大 Token |
| 模型配置 | 服务商列表探测、默认模型、多模态开关、用户级 / 共享级作用域 |
| 长期记忆 | 分页列表、搜索、新增 / 编辑（类型 / 重要度）、清理过期 |
| 联网搜索配置 | 博查 / Tavily 双服务商独立配置（API Key、返回条数、时间过滤、启用状态）、共享回退偏好 |
| 统计看板 | 资源总览（知识库 / 文档 / 配置 / 记忆…）+ 对话 / 联网搜索 / 知识库检索近 7 / 30 天趋势图 |
| 操作日志 | 本人操作审计日志（分页、关键字、状态筛选、详情查看） |

### 能力边界（本端不做的事）

- **不持有任何后端逻辑**：本端为纯前端，全部数据与业务由 `server`（网关）与 `ai-server`（AI 服务）提供，App 只做展示与交互；
- **不内置账号体系**：登录用户来自 web-admin 后台维护的 `sys_user` 用户体系，App 不提供注册 / 找回密码等能力；
- **权限仅为体验层管控**：页面 / 按钮显隐按权限标识动态过滤，但真正的权限校验在后端网关 `PermissionGuard`，绕过 App 直连后端接口仍会被拦截；
- **不做桌面端专属能力适配**：`web-admin` 独占的系统管理、大屏统计等场景不进入移动端，App 只覆盖「AI 知识库」目录；
- **不实现流式协议的额外扩展**：SSE 由自研 [sse_client.dart](lib/core/network/sse_client.dart) 消费，严格按后端 `data: {...}\n\n` + `[DONE]` 事件契约解析，不兼容其它流式格式。

### 底部 Tab（4 个）

- **首页**：问候卡 + 统计概览 + 功能宫格（入口按权限过滤）
- **对话**：会话记录列表（新建 / 重命名 / 删除，超管可按用户筛选全部会话，默认仅见自己）→ 进入流式会话；无会话时自动创建空白会话并置顶展示
- **知识库**：知识库列表 → 文档管理 / 向量检索
- **我的**：用户信息 + 功能管理入口（模型配置 / AI 配置 / 长期记忆 / 联网搜索 / 统计 / 操作日志）+ 退出登录

「对话」「知识库」Tab 及「我的」内功能入口均按权限标识动态显隐，无权限用户看不到入口，直接访问路由也会被重定向到 403 页。

### 认证与权限管控

- **登录**：账号密码来自 web-admin 后台设置的用户体系（同一套 `sys_user` / 角色 / 菜单权限），支持图形验证码（可配置开关，返回 SVG）。
- **Token 管理**：Access / Refresh Token 双令牌。Token 存入 flutter_secure_storage，内存经 `TokenHolder` 持有；Dio 拦截器自动注入 `Authorization: Bearer`；401 时单飞式刷新（并发请求只刷新一次）并自动重放；刷新失败触发全局登出。
- **会话恢复**：启动页自动恢复本地 Token → 拉取用户信息（含 `permissions`）与菜单路由 → 进入主框架。
- **权限判定**：
  - 路由层：`go_router` redirect 守卫，按路径前缀映射所需权限标识（如 `/chat` → `ai:chat:chat`），无权限重定向 `/403`；
  - 页面层：`MainShell` 按权限隐显 Tab；首页宫格、列表 PopupMenu 内按权限控制新增 / 编辑 / 删除按钮；
  - 服务端：接口仍由后端 `PermissionGuard` 校验，App 侧仅做体验层管控，超级管理员（admin）默认放行。

### 技术栈与关键依赖

| 类别 | 选择 |
| --- | --- |
| 框架 | Flutter（Dart SDK ^3.10.8） |
| 路由 | `go_router` ^17.5.0（登录 / 权限守卫、ShellRoute 嵌套 4 Tab） |
| 全局状态 | `flutter_riverpod` ^3.3.2（AuthNotifier 常驻 Provider + FutureProvider） |
| 网络 | `dio` ^5.11.0（统一拦截器 / 401 刷新重放 / 上传下载）+ 自研 SSE 流式客户端 |
| 存储 | `flutter_secure_storage`（Token）+ `shared_preferences` |
| 其他 | `flutter_markdown`（AI 回复渲染）、`flutter_svg`（验证码）、`file_picker` + `open_filex` + `path_provider`（文档上传 / 下载预览）、`pull_to_refresh`、`url_launcher`、`intl` |

## 目录结构说明

```
app_ai_knowledge_base/
├── lib/
│   ├── main.dart                     # 入口：初始化网络层 + ProviderScope 挂载
│   ├── app.dart                      # App 根组件（MaterialApp.router + 中文 locale）
│   │
│   ├── core/                         # 基础能力层（与业务无关）
│   │   ├── config/app_config.dart    # API 基础地址 / 超时配置（--dart-define 注入）
│   │   ├── constants/app_constants.dart  # 存储 Key + 全部权限标识常量（Permissions）
│   │   ├── network/
│   │   │   ├── dio_client.dart       # Dio 统一客户端（Token 注入 / 401 刷新 / 解包 {code,msg,data}）
│   │   │   ├── sse_client.dart       # SSE 流式客户端（data: {...}\n\n 逐条解析，可取消）
│   │   │   ├── api_exception.dart    # 业务异常封装
│   │   │   └── token_holder.dart     # 全局 Token 持有器 + 上传文件载体
│   │   ├── storage/secure_storage.dart   # 安全存储封装
│   │   ├── theme/app_theme.dart      # 主题
│   │   └── utils/format.dart         # 字节 / 时间格式化
│   │
│   ├── data/                         # 数据层（模型 + 接口 + 状态）
│   │   ├── models/                   # 数据模型（认证 / AI / 分页，字段与后端契约一致）
│   │   ├── repositories/             # API 仓库（auth + ai 各模块，全部复用后端现有接口）
│   │   └── providers/auth_providers.dart # AuthState / AuthNotifier（会话恢复、登录、登出、hasPerm 权限判断）
│   │
│   ├── router/                       # 路由层
│   │   ├── route_paths.dart          # 全部路由路径常量
│   │   └── app_router.dart           # GoRouter（登录 / 权限守卫 + ShellRoute 4 Tab + 子页面）
│   │
│   ├── shared/widgets/               # 通用组件
│   │   ├── loading_view.dart / empty_view.dart / error_view.dart
│   │   └── app_dialogs.dart          # 确认弹窗 / 成功 / 失败 SnackBar
│   │
│   └── features/                     # 业务页面（按模块分包）
│       ├── splash/                   # 启动页（会话恢复）
│       ├── login/                    # 登录页（账号密码 + 验证码）
│       ├── error/                    # 403 无权限页
│       ├── main/                     # 底部 4 Tab 主框架（按权限隐显 Tab）
│       ├── home/                     # 首页（问候卡 / 统计概览 / 功能宫格）
│       ├── chat/                     # AI 对话（会话记录 + 流式会话）
│       │   ├── chat_page.dart         # 会话记录列表（新建 / 重命名 / 删除、超管按用户筛选、无会话自动创建）
│       │   ├── chat_session_page.dart # 对话页（模型 / AI 配置选择 + 流式对话 + 历史回看，切换配置不清会话）
│       │   └── chat_session_provider.dart # 会话状态 Notifier（messages / 流式 / 配置切换）
│       ├── kb/                       # 知识库（列表 / 新建编辑 / 文档管理 / 向量检索）
│       └── mine/                     # 我的（模型配置 / AI 配置 / 长期记忆 / 联网搜索 / 统计 / 操作日志）
│
├── test/widget_test.dart             # 纯 Dart 工具函数冒烟测试
└── pubspec.yaml                      # 依赖清单
```

### 分层职责

- **core**：网络、存储、配置、常量等基础设施，不依赖任何业务模块；
- **data**：`models` 定义与后端契约一致的数据结构；`repositories` 封装全部 API 调用；`providers` 暴露 Riverpod 全局状态；
- **router**：统一管理路由与页面级权限守卫；
- **features**：按业务模块组织页面，页面内通过 `ref` 读写 Provider、调用 Repository；
- **shared**：跨模块复用的通用 Widget 与工具。

## 接口接入说明

- 后端响应统一为 `{ code, msg, data }`：`code == 200` 时取 `data`，否则抛出业务异常；
- 认证模块返回 camelCase（如 `accessToken` / `refreshToken`），AI 模块（Python 服务契约）返回 snake_case（如 `kb_ids` / `api_key`），模型层已分别映射；
- AI 模块分页参数为 `page` / `pageSize`，返回 `list` / `total` / `page` / `page_size`；
- 对话使用 SSE 流式接口 `/ai/chat/stream`，事件格式 `data: {...}\n\n`，`[DONE]` 结束，支持 `CancelToken` 中断。

## 快速开始（git 下拉后起步）

> 面向刚 `git clone` 拉下来的全新环境，按顺序执行即可。

```bash
# 1. 拉取代码
git clone <仓库地址>/app_ai_knowledge_base.git
cd app_ai_knowledge_base

# 2. 拉取依赖
flutter pub get

# 3. 确认后端已就绪（App 无内置后端，需先启动以下两端，参考各端 README）
#    server（NestJS 网关，默认 3000 端口，含 dev-api 前缀）
#    ai-server（Python AI 服务，默认 8000 端口，由网关转发调用）

# 4. 运行（默认后端地址 http://localhost:3000/dev-api，可用 --dart-define 覆盖）
flutter run -d chrome --no-web-resources-cdn --dart-define=API_BASE_URL=http://localhost:3000/dev-api
```

- 首次运行后浏览器打开登录页，账号密码来自 `server` 后台维护的用户体系（默认超管账号见 `server` 端 README）；
- Web 调试必须加 `--no-web-resources-cdn`（避免从 Google CDN 拉取渲染引擎导致白屏），详细原因见下文；
- 详细的环境配置与多端运行方式见「环境配置与运行」。

## 环境配置与运行

后端地址通过编译期变量注入（默认 `http://localhost:3000/dev-api`）：

```bash
# 开发（Windows 直接指定地址）
flutter run --dart-define=API_BASE_URL=http://localhost:3000/dev-api

# Android 模拟器访问宿主机
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:3000/dev-api

# 真机调试（指向局域网后端地址）
flutter run --dart-define=API_BASE_URL=http://192.168.x.x:3000/dev-api

# Web 调试（浏览器访问 http://localhost:<port>）
# 必须加 --no-web-resources-cdn：Flutter Web 默认从 www.gstatic.com 拉取 canvaskit
# 渲染引擎、从 fonts.gstatic.com 拉取 Roboto 字体（大陆网络访问 Google 会白屏 / Failed to fetch）
flutter run -d web-server --web-port 55936 --no-web-resources-cdn --dart-define=API_BASE_URL=http://localhost:3000/dev-api

# 等价形式（自动打开 Chrome）
flutter run -d chrome --no-web-resources-cdn --dart-define=API_BASE_URL=http://localhost:3000/dev-api

# 生产构建同样建议加 --no-web-resources-cdn（资源全部本地化，可离线部署）
flutter build web --no-web-resources-cdn --dart-define=API_BASE_URL=http://localhost:3000/dev-api
```

> Web 调试说明：
> - 后端需已开启 CORS（`server/src/main.ts` 已配置 `enableCors`），否则浏览器跨域请求会失败；
> - Token 存储使用 flutter_secure_storage（WebCrypto 加密写入 localStorage），若安全上下文不可用会自动回退 shared_preferences，保证会话可正常恢复；
> - 启动页（splash）在会话恢复完成后自动跳转：已登录 → 首页，未登录 → 登录页。

> 注意：Windows 上构建含插件应用需开启系统「开发者模式」（设置 → 隐私和安全性 → 开发者选项），否则 `flutter pub get` / `flutter run` 会提示 symlink 支持问题。

### 质量校验

```bash
flutter pub get
flutter analyze    # 无 error / warning
flutter test       # 单元测试
```

## 权限标识速查（与 web-admin 同一套）

| 页面 | 权限标识 |
| --- | --- |
| AI 对话 | `ai:chat:chat` |
| 知识库 | `ai:kb:list` / `ai:kb:add` / `ai:kb:edit` / `ai:kb:remove` / `ai:kb:upload` / `ai:kb:search` |
| AI 助手配置 | `ai:chat:list` / `ai:chat:add` / `ai:chat:edit` / `ai:chat:remove` |
| 模型配置 | `ai:model:list` / `ai:model:add` / `ai:model:edit` / `ai:model:remove` |
| 长期记忆 | `ai:memory:list` / `add` / `edit` / `remove` / `cleanup` |
| 联网搜索配置 | `ai:web-search:list` / `ai:web-search:edit` |
| 统计看板 | `ai:stats:list` |
| 操作日志 | `ai:oper-log:list` |
