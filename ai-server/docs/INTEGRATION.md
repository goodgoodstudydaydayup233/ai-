# ai-server 接入指南（多语言后端集成）

> 适用对象：需要接入 AI 知识库能力的**后端服务**（Node / Java / Go / .NET 等任意语言）。
> 本文描述如何以稳定的 REST 契约调用本服务，包括认证机制、通用约定、接口清单与代码示例。

---

## 1. 服务定位

`ai-server` 是独立运行的 AI 能力服务（FastAPI，默认端口 `8000`），对外只暴露 `/v1/*` REST 接口，**不直接暴露给浏览器**。它不负责用户登录与权限（RBAC），这些由接入方后端网关负责。

**职责边界（重要）**：

- **权限判断全部由接入方网关负责**：谁可以访问哪个接口、谁是超级管理员（`isSuperAdmin`）、前端传来的 `userId` 是否允许透传等，均由网关在转发前裁决并执行。
- **本服务只消费网关注入的身份声明**（`X-User-Id` / `X-Username` / `X-Admin`）做**数据归属与资源边界过滤**：普通用户只见本人数据，携带 `X-Admin: 1` 的请求可开放管理面全量视角与共享级资源维护。本服务**不做任何角色/菜单/“谁是超管”判断**。

```
浏览器/App
    │ 携带登录态
    ▼
你的后端网关（Node/Java/...）  ──  HTTP(S) /v1/*  ──►  ai-server
       │ 校验登录 + RBAC                         │
       │ 注入身份头 + 认证密钥                    │ 按用户身份做数据归属
```

## 2. 认证机制

服务采用**服务间认证（API Key）+ 身份透传（用户头）**两层模型：

| 请求头 | 必填 | 说明 |
| --- | --- | --- |
| `X-Api-Key` | 生产必填 | 服务间认证密钥，与 `SERVICE_API_KEY` 一致；缺失/错误返回 `401` |
| `X-User-Id` | 是 | 当前登录用户唯一标识（字符串），本服务据此隔离数据 |
| `X-Username` | 否 | 当前登录用户名，用于审计日志展示 |
| `X-Admin` | 否 | 管理员标识：网关确认当前用户为**超级管理员**后注入 `X-Admin: 1`。携带后本服务开放管理面能力（如长期记忆查看全部用户数据并区分归属）。普通请求一律不携带 |

**关键安全说明**：

- `SERVICE_API_KEY` 是服务级共享密钥，保证只有受信任的后端能访问；`X-User-Id` 由网关在**完成登录/RBAC 校验后**注入，**绝不能**直接透传浏览器可控的值。
- `X-Admin` 同理只能由网关判定（与网关自身超级管理员判定一致）后注入，并由 `SERVICE_API_KEY` 认证保护；接入方不得透传前端可控的管理员标志。
- 接入方只需在发往 `/v1/*` 的每个请求中带上上述头，业务代码无需关心认证细节（网关统一封装即可）。
- 开发/内网环境可配置 `SERVICE_API_KEY=`（空），此时服务不校验密钥（信任模式），但生产环境必须配置（`validate_settings` 会在 `APP_ENV=production` 时强制拦截启动）。

**OpenAPI 契约**：`GET /openapi.json` 中已声明 `ServiceApiKey` 安全方案；Swagger UI（`/docs`）可通过 **Authorize** 输入密钥直接调试全部 `/v1` 接口。

## 3. 通用约定

### 3.1 基础 URL 与 Content-Type

- 基础路径：`http://<host>:8000/v1`
- JSON 接口：`Content-Type: application/json`
- 上传文档：`Content-Type: multipart/form-data`，字段名 `file`
- 时间字段：ISO 8601 字符串（如 `2026-08-11T10:00:00`），时区为服务本地时区

### 3.2 统一响应结构

成功响应直接返回业务数据（JSON 对象/数组/分页结构）。**分页结构固定**：

```json
{
  "list": [],
  "total": 0,
  "page": 1,
  "page_size": 10
}
```

### 3.3 统一错误结构

所有错误（4xx/5xx）统一为：

```json
{ "code": 400, "message": "人类可读的错误信息", "data": null }
```

`code` 与 HTTP 状态码语义一致。

### 3.4 鉴权与数据隔离

- 所有接口按 `X-User-Id` 做数据归属过滤，跨用户不可见、不可操作。
- 管理面接口（长期记忆）支持**管理员全量视角**：网关判定当前用户为超级管理员后携带 `X-Admin: 1`，本服务返回全部用户数据并附带归属信息（`user_id` / `chat_config_name`），供管理页区分"哪个用户 / 哪个 AI 配置"；未携带 `X-Admin` 时该过滤参数被忽略，防越权。
- 写操作（POST/PUT/DELETE）会被服务自动采集为操作审计日志（落库 `ai_oper_log`），接入方无需额外埋点。

## 4. 接口清单

### 4.1 系统

| 方法 | 路径 | 说明 | 认证 |
| --- | --- | --- | --- |
| GET | `/health` | 存活检查（liveness） | 否 |
| GET | `/health/ready` | 就绪检查（readiness，探测 MySQL） | 否 |

### 4.2 知识库

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/v1/kb/vector-backends` | 向量库后端可用性探测（Milvus / Chroma） |
| POST | `/v1/kb` | 创建知识库（自动创建存储目录，可指定向量库后端） |
| GET | `/v1/kb?page=1&page_size=10` | 知识库分页列表（含文档数与向量库后端） |
| GET | `/v1/kb/{kb_id}` | 知识库详情 |
| PUT | `/v1/kb/{kb_id}` | 更新知识库 |
| DELETE | `/v1/kb/{kb_id}` | 删除知识库（级联清理向量/文件/记录/关联配置） |

**知识库向量库后端**：

- 每个知识库在**创建时选择**向量库后端（`vector_backend: milvus | chroma`），创建后不可修改（避免存量向量切换导致数据不一致）。
- 创建前先调 `GET /v1/kb/vector-backends` 探测两个后端可用性，**不可用后端前端应禁用并展示 `reason` 原因**（依赖未安装 / Milvus 服务不可达 / Chroma 初始化失败等），服务端创建接口也会二次校验兜底（不可用返回 `400`）。
- 响应条目携带 `vector_backend` 字段供列表展示。
- 不传 `vector_backend` 或传 `auto`：按服务全局配置解析（Milvus 可达则 Milvus，否则 Chroma），用于兼容旧调用方。

```json
// GET /v1/kb/vector-backends 响应示例
{
  "milvus": { "available": true,  "reason": null },
  "chroma": { "available": false, "reason": "Chroma 依赖（chromadb）未安装，请先执行 pip install -e \".[ai]\"" }
}
```

### 4.3 文档

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/v1/kb/{kb_id}/documents` | 上传文档（multipart，字段 `file`，触发异步解析向量化） |
| GET | `/v1/kb/{kb_id}/documents?page=1&page_size=10` | 文档分页列表 |
| POST | `/v1/kb/{kb_id}/documents/search` | 知识库内向量相似度检索 |
| GET | `/v1/documents/{doc_id}/download` | 下载原始文档（文件流） |
| PUT | `/v1/documents/{doc_id}/rename` | 重命名文档（保留原扩展名） |
| DELETE | `/v1/documents/{doc_id}` | 删除文档（连带清理向量与物理文件） |
| POST | `/v1/documents/{doc_id}/reparse` | 重新解析文档（重新向量化） |

### 4.4 对话

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/v1/chat/stream` | 流式对话（SSE），RAG + 长期记忆 |

### 4.5 模型配置 / AI 配置 / 长期记忆 / 联网搜索

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET/POST | `/v1/model-configs` | 模型配置分页列表 / 创建 |
| GET/PUT/DELETE | `/v1/model-configs/{id}` | 详情 / 更新 / 删除 |
| GET/POST/PUT/DELETE | `/v1/model-configs/providers...` | 服务商管理 |
| GET/POST | `/v1/chat-configs` | AI 配置分页列表 / 创建 |
| GET/PUT/DELETE | `/v1/chat-configs/{id}` | 详情 / 更新 / 删除 |
| GET | `/v1/chat-configs/vector-backends` | 向量库后端可用性探测（长期记忆用） |
| GET/POST/PUT/DELETE | `/v1/memories` | 长期记忆 CRUD + `/v1/memories/cleanup` |
| GET/POST/PUT/DELETE | `/v1/web-search-configs` | 联网搜索配置 CRUD + `/current` |

**长期记忆接口要点**：

- 列表支持 `?user_id=<用户ID>` 按归属用户过滤，**仅携带 `X-Admin: 1` 时生效**；不传则返回全部用户记忆。
- 响应条目附带归属信息：
  - `user_id`：归属用户 ID（与记忆创建时网关透传的 `X-User-Id` 一致）
  - `chat_config_name`：归属 AI 配置名称（服务端关联返回，无需二次查询）
- 普通用户：仅本人数据；详情/更新/删除对他人记忆返回 `404`。管理员：可查看/维护任意用户记忆。
- 记忆条目响应携带 `memory_vector_backend`（milvus / chroma，归属 AI 配置创建时选定），
  管理页可据此区分每条记忆来自 Chroma 还是 Milvus 向量库，与 `chat_config_name` 一同由服务端关联返回。

**记忆向量库后端**：

- 每个 AI 配置在**创建时**为长期记忆选择向量库后端（`memory_vector_backend: milvus | chroma`），创建后不可修改（避免存量记忆向量与召回目标不一致）。
- 创建前先调 `GET /v1/chat-configs/vector-backends` 探测两个后端可用性，**不可用后端前端应禁用并展示 `reason` 原因**，服务端创建接口二次校验兜底（不可用返回 `400`）。
- 响应条目携带 `memory_vector_backend` 字段供前端回显。
- 不传 `memory_vector_backend` 或传 `auto`：按服务全局配置解析（Milvus 可达则 Milvus，否则 Chroma）。
- 该配置的全部记忆向量操作（写入/删除/语义召回/抽取去重）固定路由到选定后端，与知识库后端（`kb.vector_backend`）相互独立、互不影响。

### 4.6 运维

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/v1/oper-logs` | 操作审计日志分页列表 |
| GET | `/v1/file-logs` | 应用日志文件内容（tail 读取） |

> 完整请求/响应字段由 OpenAPI 定义为准：`GET /openapi.json`（或 Swagger UI `/docs`）。

## 5. 代码示例

### 5.1 通用请求头（所有语言统一）

```
X-Api-Key: <SERVICE_API_KEY>
X-User-Id: 10001
X-Username: admin
```

### 5.2 Node.js（TypeScript + 原生 fetch）

```typescript
/** ai-server 客户端（Node 接入示例） */
const BASE_URL = 'http://localhost:8000/v1';

interface AiClientOptions {
  apiKey: string;  // 与 ai-server 的 SERVICE_API_KEY 一致
}

function createAiClient({ apiKey }: AiClientOptions) {
  // 组装统一请求头：服务认证 + 用户身份透传
  function headers(userId: string, username: string): Record<string, string> {
    return {
      'Content-Type': 'application/json',
      'X-Api-Key': apiKey,
      'X-User-Id': userId,
      'X-Username': username,
    };
  }

  async function request<T>(path: string, userId: string, username: string, init: RequestInit = {}): Promise<T> {
    const res = await fetch(`${BASE_URL}${path}`, {
      ...init,
      headers: { ...headers(userId, username), ...(init.headers ?? {}) },
    });
    const text = await res.text();
    const data = text ? JSON.parse(text) : null;
    if (!res.ok) throw new Error(data?.message ?? `HTTP ${res.status}`);
    return data as T;
  }

  return {
    /** 创建知识库 */
    createKb: (userId: string, username: string, body: { name: string; description?: string }) =>
      request('/kb', userId, username, { method: 'POST', body: JSON.stringify(body) }),

    /** 知识库分页列表 */
    listKbs: (userId: string, username: string, page = 1, pageSize = 10) =>
      request(`/kb?page=${page}&page_size=${pageSize}`, userId, username),

    /** 删除知识库（级联清理） */
    deleteKb: (userId: string, username: string, kbId: number) =>
      request(`/kb/${kbId}`, userId, username, { method: 'DELETE' }),

    /** 上传文档（multipart） */
    async uploadDocument(userId: string, username: string, kbId: number, file: File) {
      const form = new FormData();
      form.append('file', file);
      const res = await fetch(`${BASE_URL}/kb/${kbId}/documents`, {
        method: 'POST',
        headers: { 'X-Api-Key': apiKey, 'X-User-Id': userId, 'X-Username': username },
        body: form,
      });
      if (!res.ok) throw new Error((await res.json())?.message ?? `HTTP ${res.status}`);
      return res.json();
    },
  };
}

// 使用示例
const ai = createAiClient({ apiKey: 'your-service-api-key' });
await ai.createKb('10001', 'admin', { name: '产品手册', description: '产品使用说明' });
const { list, total } = await ai.listKbs('10001', 'admin', 1, 10);
```

### 5.3 Java（Spring Boot + RestTemplate）

```java
/**
 * ai-server 客户端（Java/Spring 接入示例）
 * 用法：注入 AiClient，或直接 new AiClient("http://localhost:8000/v1", "your-service-api-key")
 */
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
        return h;
    }

    /** 创建知识库 */
    public JsonNode createKb(String userId, String username, String name, String description) {
        Map<String, Object> body = new HashMap<>();
        body.put("name", name);
        body.put("description", description);
        HttpEntity<Map<String, Object>> req = new HttpEntity<>(body, headers(userId, username));
        return rest.postForObject(baseUrl + "/kb", req, JsonNode.class);
    }

    /** 知识库分页列表 */
    public JsonNode listKbs(String userId, String username, int page, int pageSize) {
        HttpEntity<Void> req = new HttpEntity<>(headers(userId, username));
        return rest.exchange(baseUrl + "/kb?page={page}&page_size={pageSize}",
                HttpMethod.GET, req, JsonNode.class, page, pageSize).getBody();
    }

    /** 删除知识库（级联清理向量/文件/记录/关联配置） */
    public void deleteKb(String userId, String username, int kbId) {
        HttpEntity<Void> req = new HttpEntity<>(headers(userId, username));
        rest.exchange(baseUrl + "/kb/" + kbId, HttpMethod.DELETE, req, JsonNode.class);
    }
}
```

### 5.4 curl（快速调试）

```bash
# 创建知识库（vector_backend 可选：milvus / chroma，不可用后端服务端会拒绝）
curl -X POST http://localhost:8000/v1/kb \
  -H "X-Api-Key: your-service-api-key" \
  -H "X-User-Id: 10001" \
  -H "X-Username: admin" \
  -H "Content-Type: application/json" \
  -d '{"name":"产品手册","description":"产品使用说明","vector_backend":"chroma"}'

# 探测向量库后端可用性（创建前调用，禁用不可用项）
curl "http://localhost:8000/v1/kb/vector-backends" \
  -H "X-Api-Key: your-service-api-key" \
  -H "X-User-Id: 10001" \
  -H "X-Username: admin"

# 知识库分页列表
curl "http://localhost:8000/v1/kb?page=1&page_size=10" \
  -H "X-Api-Key: your-service-api-key" \
  -H "X-User-Id: 10001" \
  -H "X-Username: admin"

# 创建 AI 配置（memory_vector_backend 可选：milvus / chroma，长期记忆向量库后端；不传为 auto）
curl -X POST http://localhost:8000/v1/chat-configs \
  -H "X-Api-Key: your-service-api-key" \
  -H "X-User-Id: 10001" \
  -H "X-Username: admin" \
  -H "Content-Type: application/json" \
  -d '{"name":"客服小助手","system_prompt":"你是专业客服","has_long_memory":true,"memory_vector_backend":"chroma"}'

# 探测向量库后端可用性（长期记忆用）
curl "http://localhost:8000/v1/chat-configs/vector-backends" \
  -H "X-Api-Key: your-service-api-key" \
  -H "X-User-Id: 10001" \
  -H "X-Username: admin"

# 上传文档
curl -X POST http://localhost:8000/v1/kb/1/documents \
  -H "X-Api-Key: your-service-api-key" \
  -H "X-User-Id: 10001" \
  -H "X-Username: admin" \
  -F "file=@./manual.pdf"

# 健康检查（无需认证）
curl http://localhost:8000/health
curl http://localhost:8000/health/ready
```

## 6. 流式对话（SSE）示例

`POST /v1/chat/stream` 返回 `text/event-stream`，按顺序推送以下事件：

```
data: {"status":"正在检索知识库…"}        # 处理阶段状态（可多条）
data: {"content":"部分回复"}              # 增量正文
data: {"thinking":"部分思考"}             # 思考增量（可选）
data: {"references":[...]}               # 知识库参考文件（可选）
data: {"web_errors":[...]}               # 联网搜索失败列表（可选）
data: {"sources":[...]}                  # 联网搜索来源（可选）
data: {"error":"错误信息"}               # 中途错误（可选）
data: [DONE]                             # 结束标记
```

**请求体结构（摘要，完整字段见 OpenAPI）**：

```json
{
  "chat_config_id": 1,
  "model_config_id": 3,
  "messages": [{ "role": "user", "content": "这款产品的保修期是多久？" }]
}
```

Node 消费示例：

```typescript
const res = await fetch(`${BASE_URL}/chat/stream`, {
  method: 'POST',
  headers: { ...headers(userId, username), 'Content-Type': 'application/json' },
  body: JSON.stringify({ chat_config_id: 1, model_config_id: 3, messages: [{ role: 'user', content: '问题' }] }),
});
const reader = res.body!.getReader();
const decoder = new TextDecoder();
while (true) {
  const { done, value } = await reader.read();
  if (done) break;
  // 按 \n\n 分割 SSE 事件，解析 data: 负载后增量渲染
  processSseChunk(decoder.decode(value, { stream: true }));
}
```

## 7. 错误码

| HTTP | code | 典型场景 |
| --- | --- | --- |
| 400 | 400 | 参数不合法（如文件名扩展名不匹配）、业务校验失败 |
| 401 | 401 | 缺少/错误 `X-Api-Key`，或缺少 `X-User-Id` |
| 403 | 403 | 无权访问该资源 |
| 404 | 404 | 知识库 / 文档 / 配置不存在 |
| 413 | 413 | 上传文件超过大小上限 |
| 422 | 422 | 请求体字段校验失败（`message` 汇总字段错误） |
| 500 | 500 | 服务内部错误（不泄露内部细节） |

## 8. 接入 Checklist

- [ ] 服务端已配置 `SERVICE_API_KEY`（生产必配），接入方持有同一密钥
- [ ] 所有 `/v1` 请求携带 `X-Api-Key`、`X-User-Id`（网关在登录/RBAC 校验后统一注入，不信任浏览器传值）
- [ ] 下载接口（`GET /v1/documents/{id}/download`）按文件流处理响应
- [ ] 上传接口按 `multipart/form-data`（字段名 `file`）提交
- [ ] 对 `4xx/5xx` 统一解析 `{code, message, data}` 结构
- [ ] 接入负载均衡/探活：使用 `/health`（存活）与 `/health/ready`（就绪）
