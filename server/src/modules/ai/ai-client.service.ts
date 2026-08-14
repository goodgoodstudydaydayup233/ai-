import { HttpException, Injectable } from '@nestjs/common';
import { AppConfigService } from '../../core/config/config.service';

/** AI 服务分页返回结构（与 Python 侧契约一致） */
export interface AiPageResult<T> {
  list: T[];
  total: number;
  page: number;
  page_size: number;
}

/** 知识库响应体（与 Python 侧契约一致，snake_case） */
export interface AiKbResult {
  id: number;
  name: string;
  description: string | null;
  /** 作用域：user-用户级（仅本人可见/维护）/ shared-共享级（全员可见，仅超级管理员维护） */
  scope: string;
  /** 向量库后端：milvus / chroma（创建时选定，列表随响应返回供前端展示） */
  vector_backend: string;
  file_count: number;
  disabled: string;
  created_at: string;
  updated_at: string;
}

/** 向量库后端可用性探测结果 */
export interface AiVectorBackendStatus {
  milvus: { available: boolean; reason: string | null };
  chroma: { available: boolean; reason: string | null };
}

/** 文档响应体（与 Python 侧契约一致，snake_case） */
export interface AiDocumentResult {
  id: number;
  kb_id: number;
  file_name: string;
  file_size: number;
  file_type: string | null;
  parse_status: string;
  /** 解析阶段明细：parsing 时为子步骤，failed 时为异常原因，正常时为 null */
  parse_detail: string | null;
  created_at: string;
}

/** 检索命中结果项（与 Python 侧契约一致） */
export interface AiSearchHit {
  doc_id: number;
  file_name: string;
  chunk_index: number;
  content: string;
  distance: number;
  kb_id: number;
}

/** 检索响应体（与 Python 侧契约一致） */
export interface AiSearchResult {
  list: AiSearchHit[];
}

/** 模型配置响应体（与 Python 侧契约一致；api_key 已脱敏为掩码） */
export interface AiModelConfigResult {
  id: number;
  /** 归属用户 ID（网关透传；共享级存创建者），网关列表接口据此补全 username */
  user_id: string;
  /** 所属用户名（网关列表接口按 user_id 注入，普通列表为 undefined） */
  username?: string | null;
  name: string;
  provider: string;
  model_name: string;
  /** 作用域：user-用户级（仅本人可见/维护）/ shared-共享级（全员可见可用，仅超级管理员维护，不可设默认） */
  scope: string;
  api_key: string;
  base_url: string | null;
  is_default: boolean;
  status: string;
  remark: string | null;
  created_at: string;
  updated_at: string;
}

/** AI 助手配置响应体（与 Python 侧契约一致） */
export interface AiChatConfigResult {
  id: number;
  /** 归属用户 ID（网关透传），网关列表接口据此补全 username */
  user_id: string;
  /** 所属用户名（网关列表接口按 user_id 注入，普通列表为 undefined） */
  username?: string | null;
  name: string;
  system_prompt: string;
  memory_rounds: number;
  kb_ids: number[];
  kb_names: string[];
  has_long_memory: boolean;
  memory_extract_interval: number;
  memory_isolated: boolean;
  memory_retention_days: number;
  /** 记忆向量库后端：auto/milvus/chroma（创建时选定；auto 为按全局配置解析，列表返回实际后端） */
  memory_vector_backend: string;
  kb_top_k: number;
  kb_expansion: boolean;
  kb_expansion_times: number;
  kb_citations: boolean;
  memory_top_k: number;
  memory_expansion: boolean;
  memory_expansion_times: number;
  web_search: boolean;
  show_thinking: boolean;
  web_citations: boolean;
  web_error_feedback: boolean;
  greeting: string | null;
  temperature: number;
  max_tokens: number;
  is_default: boolean;
  status: string;
  remark: string | null;
  created_at: string;
  updated_at: string;
}

/** 会话消息响应体（与 Python 侧契约一致） */
export interface AiChatMessageResult {
  id: number;
  session_id: number;
  role: string;
  content: string;
  /** 消息元数据：thinking / references / sources / web_errors，无则为 null */
  meta: Record<string, unknown> | null;
  created_at: string;
}

/** 对话会话响应体（与 Python 侧契约一致；user_id 区分归属用户） */
export interface AiChatSessionResult {
  id: number;
  /** 归属用户 ID（网关透传），网关列表接口据此补全 username */
  user_id: string;
  /** 所属用户名（网关列表接口按 user_id 注入，普通列表为 undefined） */
  username?: string | null;
  chat_config_id: number | null;
  model_config_id: number | null;
  title: string;
  message_count: number;
  last_message_at: string | null;
  created_at: string;
  updated_at: string;
}

/** 对话会话详情响应体（含消息历史，与 Python 侧契约一致） */
export interface AiChatSessionDetailResult extends AiChatSessionResult {
  messages: AiChatMessageResult[];
}

/** 长期记忆响应体（与 Python 侧契约一致；user_id 区分归属用户，chat_config_name 由服务端关联返回） */
export interface AiMemoryResult {
  id: number;
  /** 归属用户 ID（网关透传），管理员视角据此区分不同用户的记忆 */
  user_id: string;
  chat_config_id: number;
  /** 归属 AI 配置名称（服务端关联返回） */
  chat_config_name?: string;
  /** 记忆向量库后端：milvus / chroma（归属 AI 配置创建时选定，服务端关联返回） */
  memory_vector_backend?: string;
  content: string;
  category: string;
  importance: number;
  source: string;
  status: string;
  created_at: string;
  updated_at: string;
}

/** 联网搜索配置响应体（与 Python 侧契约一致；api_key 已脱敏为掩码） */
export interface AiWebSearchConfigResult {
  id: number;
  provider: string;
  scope: string;
  api_key: string;
  base_url: string | null;
  count: number;
  freshness: string;
  status: string;
  remark: string | null;
  created_at: string;
  updated_at: string;
}

/** 联网搜索用户偏好（共享回退开关） */
export interface AiWebSearchPrefResult {
  use_shared: boolean;
}

/** 操作审计日志响应体（与 Python 侧契约一致） */
export interface AiOperLogResult {
  id: number;
  user_id: string;
  username: string | null;
  module: string;
  action: string;
  method: string;
  path: string;
  params: string | null;
  status: string;
  error_message: string | null;
  ip: string | null;
  duration_ms: number;
  created_at: string;
}

/** 文件日志读取响应体（与 Python 侧契约一致） */
export interface AiFileLogResult {
  /** 日志文件名 */
  file: string;
  /** 文件字节数 */
  size: number;
  /** 过滤后的行数 */
  total: number;
  /** 日志行列表（tail 读取） */
  lines: string[];
}

/** 快照型统计指标（与 Python 侧契约一致，均为未删除数据） */
export interface AiSnapshotStats {
  kb_total: number;
  kb_user: number;
  kb_shared: number;
  document_total: number;
  document_success: number;
  document_failed: number;
  document_parsing: number;
  document_pending: number;
  /** 文件总大小（字节） */
  document_size_total: number;
  model_config_total: number;
  model_config_user: number;
  model_config_shared: number;
  chat_config_total: number;
  memory_total: number;
  web_search_config_total: number;
  web_search_config_user: number;
  web_search_config_shared: number;
  oper_log_total: number;
}

/** 事件型统计指标（与 Python 侧契约一致） */
export interface AiEventStats {
  chat_total: number;
  web_search_total: number;
  kb_search_total: number;
}

/** 统计总览响应体（与 Python 侧契约一致；scope: user-本人 / global-全局） */
export interface AiStatsSummaryResult {
  scope: string;
  snapshot: AiSnapshotStats;
  event: AiEventStats;
}

/** 趋势点（某日某指标累计计数） */
export interface AiStatsTrendPoint {
  date: string;
  count: number;
}

/** 事件型指标趋势响应体（与 Python 侧契约一致） */
export interface AiStatsTrendResult {
  metric: string;
  days: number;
  scope: string;
  list: AiStatsTrendPoint[];
}

/** 按用户统计项（仅超管可见，与 Python 侧契约一致） */
export interface AiUserStatsItem {
  user_id: string;
  username: string | null;
  kb_total: number;
  kb_shared: number;
  document_total: number;
  model_config_total: number;
  model_config_shared: number;
  chat_config_total: number;
  memory_total: number;
  web_search_config_total: number;
  web_search_config_shared: number;
  oper_log_total: number;
  chat_total: number;
  web_search_total: number;
  kb_search_total: number;
}

/** 按用户统计列表响应体（仅超管） */
export interface AiStatsByUserResult {
  list: AiUserStatsItem[];
  total: number;
}

/** 服务商选项（与 Python 侧契约一致） */
export interface AiProviderOption {
  value: string;
  label: string;
  default_base_url: string;
  default_models: string[];
}

/** 服务商管理数据（与 Python 侧契约一致） */
export interface AiProviderManaged {
  id: number;
  provider: string;
  label: string;
  default_base_url: string | null;
  default_models: string[];
  sort: number;
  status: string;
  remark: string | null;
  created_at: string;
  updated_at: string;
}

/** 待上传文件（由 Controller 从 multer 结果转出） */
export interface AiUploadFile {
  originalname: string;
  mimetype: string;
  buffer: Buffer;
}

/**
 * AI 服务（Python）HTTP 客户端
 * @description 负责 Node 网关 → Python AI 服务的全部 REST 转发调用。
 *
 * 设计要点：
 *  - 鉴权在 Node 网关完成（JwtAuthGuard + Permission），Python 侧不感知登录体系；
 *    转发时透传用户身份头 X-User-Id / X-Username，供 Python 做数据归属过滤
 *  - Python 侧错误统一返回 { code, message, data }，此处透传其状态码与信息
 *  - 使用 Node 原生 fetch，无需额外 HTTP 依赖
 *
 * @example
 * ```typescript
 * // 创建知识库
 * await aiClient.createKb('1', 'admin', { name: '产品手册', description: '...' })
 * // 上传文档
 * await aiClient.uploadDocument('1', 'admin', 10, {
 *   originalname: 'a.pdf', mimetype: 'application/pdf', buffer,
 * })
 * ```
 */
@Injectable()
export class AiClientService {
  private readonly baseUrl: string;
  private readonly timeout: number;

  constructor(private readonly config: AppConfigService) {
    this.baseUrl = this.config.aiService.baseUrl;
    this.timeout = this.config.aiService.timeout;
  }

  /** 组装网关透传身份请求头（配置服务认证密钥时附加 X-Api-Key；管理员附加 X-Admin 供管理面开放全量数据） */
  private authHeaders(userId: string, username: string, isAdmin = false): Record<string, string> {
    const headers: Record<string, string> = {
      'X-User-Id': String(userId),
      'X-Username': username,
    };
    if (this.config.aiService.apiKey) {
      headers['X-Api-Key'] = this.config.aiService.apiKey;
    }
    if (isAdmin) {
      headers['X-Admin'] = '1';
    }
    return headers;
  }

  /** 统一请求封装：超时中断 + 状态码/错误信息透传 */
  private async request<T>(path: string, init: RequestInit, timeoutMs: number = this.timeout): Promise<T> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const res = await fetch(`${this.baseUrl}${path}`, { ...init, signal: controller.signal });
      const text = await res.text();
      // Python 侧正常返回 JSON；但当服务未启动/上游返回错误页（纯文本或 HTML）时需防御性解析，避免 SyntaxError 逃逸
      let parsed: unknown = null;
      try {
        parsed = text ? JSON.parse(text) : null;
      } catch {
        parsed = null;
      }
      if (!res.ok) {
        // Python 侧统一错误结构为 {code, message, data}，兼容旧 {detail}，透传状态码与信息
        const errBody = parsed as { message?: unknown; detail?: unknown } | null;
        const errMessage =
          (typeof errBody?.message === 'string' && errBody.message) ||
          (typeof errBody?.detail === 'string' && errBody.detail) ||
          '';
        const detail = errMessage || (text ? `AI 服务调用失败(${res.status}): ${text.slice(0, 200)}` : `AI 服务调用失败(${res.status})`);
        throw new HttpException(detail, res.status);
      }
      return parsed as T;
    } finally {
      clearTimeout(timer);
    }
  }

  /** 创建知识库（vector_backend: milvus / chroma，可选；不传由 Python 按全局配置解析；scope: shared 仅超级管理员，透传 X-Admin） */
  createKb(
    userId: string,
    username: string,
    body: { name: string; description?: string; vector_backend?: string; scope?: string },
    isAdmin = false,
  ): Promise<AiKbResult> {
    return this.request('/v1/kb', {
      method: 'POST',
      headers: { ...this.authHeaders(userId, username, isAdmin), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 向量库后端可用性探测（Milvus / Chroma），供创建知识库时前端禁用不可用项 */
  listVectorBackends(userId: string, username: string): Promise<AiVectorBackendStatus> {
    return this.request('/v1/kb/vector-backends', { headers: this.authHeaders(userId, username) });
  }

  /** 向量库后端可用性探测（长期记忆用），供创建 AI 配置选择记忆向量库时前端禁用不可用项 */
  listMemoryVectorBackends(userId: string, username: string): Promise<AiVectorBackendStatus> {
    return this.request('/v1/chat-configs/vector-backends', { headers: this.authHeaders(userId, username) });
  }

  /** 知识库分页列表（管理员可传 targetUserId 查看指定用户数据） */
  listKbs(
    userId: string,
    username: string,
    page: number,
    pageSize: number,
    isAdmin = false,
    targetUserId = '',
  ): Promise<AiPageResult<AiKbResult>> {
    const qs = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (isAdmin && targetUserId) qs.set('user_id', targetUserId);
    return this.request(`/v1/kb?${qs}`, { headers: this.authHeaders(userId, username, isAdmin) });
  }

  /** 知识库详情（超级管理员可查看任意用户知识库，透传 X-Admin） */
  getKb(userId: string, username: string, kbId: number, isAdmin = false): Promise<AiKbResult> {
    return this.request(`/v1/kb/${kbId}`, { headers: this.authHeaders(userId, username, isAdmin) });
  }

  /** 更新知识库（共享级仅超级管理员，透传 X-Admin） */
  updateKb(
    userId: string,
    username: string,
    kbId: number,
    body: { name?: string; description?: string },
    isAdmin = false,
  ): Promise<AiKbResult> {
    return this.request(`/v1/kb/${kbId}`, {
      method: 'PUT',
      headers: { ...this.authHeaders(userId, username, isAdmin), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 上传文档（multipart，按知识库分目录存储；共享级知识库仅超级管理员，透传 X-Admin） */
  uploadDocument(
    userId: string,
    username: string,
    kbId: number,
    file: AiUploadFile,
    isAdmin = false,
  ): Promise<AiDocumentResult> {
    const form = new FormData();
    // Buffer 与 BlobPart 类型不兼容，先复制为标准 Uint8Array 再构造 Blob
    const blob = new Blob([Uint8Array.from(file.buffer)], { type: file.mimetype || 'application/octet-stream' });
    form.append('file', blob, file.originalname);
    return this.request(`/v1/kb/${kbId}/documents`, {
      method: 'POST',
      headers: this.authHeaders(userId, username, isAdmin),
      body: form,
    });
  }

  /** 知识库文档分页列表（超级管理员可查看任意用户知识库文档，透传 X-Admin） */
  listDocuments(
    userId: string,
    username: string,
    kbId: number,
    page: number,
    pageSize: number,
    isAdmin = false,
  ): Promise<AiPageResult<AiDocumentResult>> {
    const qs = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    return this.request(`/v1/kb/${kbId}/documents?${qs}`, {
      headers: this.authHeaders(userId, username, isAdmin),
    });
  }

  /** 文档向量相似度检索（超级管理员可检索任意用户知识库，透传 X-Admin） */
  searchDocuments(
    userId: string,
    username: string,
    kbId: number,
    body: { query: string; top_k?: number },
    isAdmin = false,
  ): Promise<AiSearchResult> {
    return this.request(`/v1/kb/${kbId}/documents/search`, {
      method: 'POST',
      headers: { ...this.authHeaders(userId, username, isAdmin), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 下载原始文档（返回 Python 侧文件流，原样透传；超级管理员不受归属限制，透传 X-Admin） */
  async downloadDocument(userId: string, username: string, docId: number, isAdmin = false): Promise<Response> {
    const res = await fetch(`${this.baseUrl}/v1/documents/${docId}/download`, {
      headers: this.authHeaders(userId, username, isAdmin),
    });
    if (!res.ok) {
      const text = await res.text();
      const data = text ? JSON.parse(text) : null;
      const detail = data?.message ?? data?.detail ?? `AI 服务调用失败(${res.status})`;
      throw new HttpException(detail, res.status);
    }
    return res;
  }

  /** 删除知识库（级联清理向量库/物理文件/文档记录/存储目录/AI配置关联引用；共享级仅超级管理员，透传 X-Admin） */
  deleteKb(
    userId: string,
    username: string,
    kbId: number,
    isAdmin = false,
  ): Promise<{ message: string; deleted_docs: number; updated_configs: number }> {
    return this.request(`/v1/kb/${kbId}`, {
      method: 'DELETE',
      headers: this.authHeaders(userId, username, isAdmin),
    });
  }

  /** 删除文档（连带清理向量库分片与物理文件；共享级知识库文档仅超级管理员，透传 X-Admin） */
  deleteDocument(userId: string, username: string, docId: number, isAdmin = false): Promise<{ message: string }> {
    return this.request(`/v1/documents/${docId}`, {
      method: 'DELETE',
      headers: this.authHeaders(userId, username, isAdmin),
    });
  }

  /** 重命名文档（仅更新展示名，扩展名需与原文件类型一致；共享级知识库文档仅超级管理员，透传 X-Admin） */
  renameDocument(
    userId: string,
    username: string,
    docId: number,
    body: { file_name: string },
    isAdmin = false,
  ): Promise<AiDocumentResult> {
    return this.request(`/v1/documents/${docId}/rename`, {
      method: 'PUT',
      headers: { ...this.authHeaders(userId, username, isAdmin), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  // ==================== 模型配置（用户自管 API Key） ====================

  /** 服务商选项列表（默认 Base URL / 推荐模型） */
  listProviders(): Promise<AiProviderOption[]> {
    return this.request('/v1/model-configs/providers', {});
  }

  /** 服务商管理列表（含停用） */
  listManagedProviders(): Promise<AiProviderManaged[]> {
    return this.request('/v1/model-configs/providers/managed', {});
  }

  /** 新增服务商 */
  createProvider(body: {
    provider: string;
    label: string;
    default_base_url?: string;
    default_models?: string[];
    sort?: number;
    status?: string;
    remark?: string;
  }): Promise<AiProviderManaged> {
    return this.request('/v1/model-configs/providers', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 更新服务商（服务商标识不可修改） */
  updateProvider(
    providerId: number,
    body: {
      label?: string;
      default_base_url?: string;
      default_models?: string[];
      sort?: number;
      status?: string;
      remark?: string;
    },
  ): Promise<AiProviderManaged> {
    return this.request(`/v1/model-configs/providers/${providerId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 软删服务商 */
  deleteProvider(providerId: number): Promise<{ message: string }> {
    return this.request(`/v1/model-configs/providers/${providerId}`, {
      method: 'DELETE',
    });
  }

  /** 模型配置分页列表（支持关键字/服务商过滤；管理员可传 targetUserId 查看指定用户数据） */
  listModelConfigs(
    userId: string,
    username: string,
    page: number,
    pageSize: number,
    keyword = '',
    provider = '',
    isAdmin = false,
    targetUserId = '',
    usableOnly = false,
  ): Promise<AiPageResult<AiModelConfigResult>> {
    const qs = new URLSearchParams({
      page: String(page),
      page_size: String(pageSize),
      keyword,
      provider,
    });
    if (isAdmin && targetUserId) qs.set('user_id', targetUserId);
    // 对话预览等"选模型即用"场景：只返回当前用户可对话的模型（本人用户级 + 共享级），避免管理员选中他人模型
    if (usableOnly) qs.set('usable_only', 'true');
    return this.request(`/v1/model-configs?${qs}`, { headers: this.authHeaders(userId, username, isAdmin) });
  }

  /** 模型配置详情（超级管理员可查看任意用户模型配置，透传 X-Admin） */
  getModelConfig(userId: string, username: string, configId: number, isAdmin = false): Promise<AiModelConfigResult> {
    return this.request(`/v1/model-configs/${configId}`, { headers: this.authHeaders(userId, username, isAdmin) });
  }

  /** 创建模型配置（scope: shared 平台公共模型，仅超级管理员，透传 X-Admin；共享级不可设默认） */
  createModelConfig(
    userId: string,
    username: string,
    body: {
      name: string;
      provider: string;
      model_name: string;
      api_key: string;
      base_url?: string;
      is_default?: boolean;
      /** 是否支持图片输入（多模态）: 0-否 1-是 */
      support_image?: string;
      status?: string;
      remark?: string;
      scope?: string;
    },
    isAdmin = false,
  ): Promise<AiModelConfigResult> {
    return this.request('/v1/model-configs', {
      method: 'POST',
      headers: { ...this.authHeaders(userId, username, isAdmin), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 更新模型配置（api_key 留空表示不修改；共享级仅超级管理员，透传 X-Admin，且不可设默认） */
  updateModelConfig(
    userId: string,
    username: string,
    configId: number,
    body: {
      name?: string;
      provider?: string;
      model_name?: string;
      api_key?: string;
      base_url?: string;
      is_default?: boolean;
      /** 是否支持图片输入（多模态）: 0-否 1-是 */
      support_image?: string;
      status?: string;
      remark?: string;
    },
    isAdmin = false,
  ): Promise<AiModelConfigResult> {
    return this.request(`/v1/model-configs/${configId}`, {
      method: 'PUT',
      headers: { ...this.authHeaders(userId, username, isAdmin), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 软删模型配置（共享级仅超级管理员，透传 X-Admin） */
  deleteModelConfig(
    userId: string,
    username: string,
    configId: number,
    isAdmin = false,
  ): Promise<{ message: string }> {
    return this.request(`/v1/model-configs/${configId}`, {
      method: 'DELETE',
      headers: this.authHeaders(userId, username, isAdmin),
    });
  }

  // ==================== 联网搜索配置（用户自管 API Key） ====================

  /** 联网搜索配置分页列表（支持服务商/备注关键字过滤） */
  listWebSearchConfigs(
    userId: string,
    username: string,
    page: number,
    pageSize: number,
    keyword = '',
  ): Promise<AiPageResult<AiWebSearchConfigResult>> {
    const qs = new URLSearchParams({ page: String(page), page_size: String(pageSize), keyword });
    return this.request(`/v1/web-search-configs?${qs}`, { headers: this.authHeaders(userId, username) });
  }

  /** 当前用户全部联网搜索配置（每服务商至多一条，用于多表单回显） */
  getCurrentWebSearchConfig(userId: string, username: string): Promise<AiWebSearchConfigResult[]> {
    return this.request('/v1/web-search-configs/current', { headers: this.authHeaders(userId, username) });
  }

  /** 保存指定服务商联网搜索配置（upsert：已有则更新，无则创建；api_key 留空表示不修改） */
  saveWebSearchConfig(
    userId: string,
    username: string,
    body: {
      provider?: string;
      api_key?: string;
      base_url?: string;
      count?: number;
      freshness?: string;
      status?: string;
      remark?: string;
    },
  ): Promise<AiWebSearchConfigResult> {
    return this.request('/v1/web-search-configs/current', {
      method: 'PUT',
      headers: { ...this.authHeaders(userId, username), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 清除指定服务商联网搜索配置（软删） */
  deleteCurrentWebSearchConfig(userId: string, username: string, provider: string): Promise<{ message: string }> {
    return this.request(`/v1/web-search-configs/current/${provider}`, {
      method: 'DELETE',
      headers: this.authHeaders(userId, username),
    });
  }

  /** 读取用户"共享回退"偏好（默认启用） */
  getWebSearchPref(userId: string, username: string): Promise<AiWebSearchPrefResult> {
    return this.request('/v1/web-search-configs/pref', { headers: this.authHeaders(userId, username) });
  }

  /** 设置用户"共享回退"偏好（true-启用回退 / false-仅用用户级配置） */
  setWebSearchPref(
    userId: string,
    username: string,
    useShared: boolean,
  ): Promise<AiWebSearchPrefResult> {
    return this.request('/v1/web-search-configs/pref', {
      method: 'PUT',
      headers: { ...this.authHeaders(userId, username), 'Content-Type': 'application/json' },
      body: JSON.stringify({ use_shared: useShared }),
    });
  }

  /** 保存共享级服务商配置（平台公共联网搜索能力，仅超级管理员可维护；api_key 留空表示不修改） */
  saveSharedWebSearchConfig(
    userId: string,
    username: string,
    provider: string,
    body: {
      api_key?: string;
      base_url?: string;
      count?: number;
      freshness?: string;
      status?: string;
      remark?: string;
    },
    isAdmin = false,
  ): Promise<AiWebSearchConfigResult> {
    return this.request(`/v1/web-search-configs/shared/${provider}`, {
      method: 'PUT',
      headers: { ...this.authHeaders(userId, username, isAdmin), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 清除共享级服务商配置（仅超级管理员） */
  deleteSharedWebSearchConfig(
    userId: string,
    username: string,
    provider: string,
    isAdmin = false,
  ): Promise<{ message: string }> {
    return this.request(`/v1/web-search-configs/shared/${provider}`, {
      method: 'DELETE',
      headers: this.authHeaders(userId, username, isAdmin),
    });
  }

  /** 联网搜索配置详情 */
  getWebSearchConfig(userId: string, username: string, configId: number): Promise<AiWebSearchConfigResult> {
    return this.request(`/v1/web-search-configs/${configId}`, { headers: this.authHeaders(userId, username) });
  }

  /** 创建联网搜索配置 */
  createWebSearchConfig(
    userId: string,
    username: string,
    body: {
      provider?: string;
      api_key: string;
      base_url?: string;
      count?: number;
      freshness?: string;
      status?: string;
      remark?: string;
    },
  ): Promise<AiWebSearchConfigResult> {
    return this.request('/v1/web-search-configs', {
      method: 'POST',
      headers: { ...this.authHeaders(userId, username), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 更新联网搜索配置（api_key 留空表示不修改） */
  updateWebSearchConfig(
    userId: string,
    username: string,
    configId: number,
    body: {
      provider?: string;
      api_key?: string;
      base_url?: string;
      count?: number;
      freshness?: string;
      status?: string;
      remark?: string;
    },
  ): Promise<AiWebSearchConfigResult> {
    return this.request(`/v1/web-search-configs/${configId}`, {
      method: 'PUT',
      headers: { ...this.authHeaders(userId, username), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 软删联网搜索配置 */
  deleteWebSearchConfig(userId: string, username: string, configId: number): Promise<{ message: string }> {
    return this.request(`/v1/web-search-configs/${configId}`, {
      method: 'DELETE',
      headers: this.authHeaders(userId, username),
    });
  }

  // ==================== 操作审计日志（只读查询） ====================

  /** 操作审计日志分页列表（默认仅本人；管理员可查全部或指定用户） */
  listOperLogs(
    userId: string,
    username: string,
    page: number,
    pageSize: number,
    keyword = '',
    status = '',
    action = '',
    isAdmin = false,
    targetUserId = '',
  ): Promise<AiPageResult<AiOperLogResult>> {
    const qs = new URLSearchParams({ page: String(page), page_size: String(pageSize), keyword, status, action });
    if (isAdmin && targetUserId) qs.set('user_id', targetUserId);
    return this.request(`/v1/oper-logs?${qs}`, { headers: this.authHeaders(userId, username, isAdmin) });
  }

  /** 文件日志读取（tail 最近 N 行，支持关键词/级别过滤） */
  getFileLogs(
    userId: string,
    username: string,
    lines = 200,
    keyword = '',
    level = '',
  ): Promise<AiFileLogResult> {
    const qs = new URLSearchParams({ lines: String(lines), keyword, level });
    return this.request(`/v1/file-logs?${qs}`, { headers: this.authHeaders(userId, username) });
  }

  /** AI 助手配置分页列表（支持名称/人设关键字与状态过滤；管理员可传 targetUserId 查看指定用户数据） */
  listChatConfigs(
    userId: string,
    username: string,
    page: number,
    pageSize: number,
    keyword = '',
    status = '',
    isAdmin = false,
    targetUserId = '',
  ): Promise<AiPageResult<AiChatConfigResult>> {
    const qs = new URLSearchParams({ page: String(page), page_size: String(pageSize), keyword, status });
    if (isAdmin && targetUserId) qs.set('user_id', targetUserId);
    return this.request(`/v1/chat-configs?${qs}`, { headers: this.authHeaders(userId, username, isAdmin) });
  }

  /** AI 助手配置详情（超级管理员可查看任意用户配置，透传 X-Admin） */
  getChatConfig(userId: string, username: string, configId: number, isAdmin = false): Promise<AiChatConfigResult> {
    return this.request(`/v1/chat-configs/${configId}`, { headers: this.authHeaders(userId, username, isAdmin) });
  }

  /** 创建 AI 助手配置 */
  createChatConfig(
    userId: string,
    username: string,
    body: {
      name: string;
      system_prompt: string;
      memory_rounds?: number;
      kb_ids?: number[];
      has_long_memory?: boolean;
      memory_extract_interval?: number;
      memory_isolated?: boolean;
      memory_retention_days?: number;
      /** 记忆向量库后端：milvus / chroma，可选；不传由 Python 按全局配置解析（auto）。创建后不可修改 */
      memory_vector_backend?: string;
      kb_top_k?: number;
      kb_expansion?: boolean;
      kb_expansion_times?: number;
      kb_citations?: boolean;
      memory_top_k?: number;
      memory_expansion?: boolean;
      memory_expansion_times?: number;
      web_search?: boolean;
      show_thinking?: boolean;
      web_citations?: boolean;
      web_error_feedback?: boolean;
      greeting?: string;
      temperature?: number;
      max_tokens?: number;
      is_default?: boolean;
      status?: string;
      remark?: string;
    },
  ): Promise<AiChatConfigResult> {
    return this.request('/v1/chat-configs', {
      method: 'POST',
      headers: { ...this.authHeaders(userId, username), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 更新 AI 助手配置（字段可选） */
  updateChatConfig(
    userId: string,
    username: string,
    configId: number,
    body: {
      name?: string;
      system_prompt?: string;
      memory_rounds?: number;
      kb_ids?: number[];
      has_long_memory?: boolean;
      memory_extract_interval?: number;
      memory_isolated?: boolean;
      memory_retention_days?: number;
      kb_top_k?: number;
      kb_expansion?: boolean;
      kb_expansion_times?: number;
      kb_citations?: boolean;
      memory_top_k?: number;
      memory_expansion?: boolean;
      memory_expansion_times?: number;
      web_search?: boolean;
      show_thinking?: boolean;
      web_citations?: boolean;
      web_error_feedback?: boolean;
      greeting?: string;
      temperature?: number;
      max_tokens?: number;
      is_default?: boolean;
      status?: string;
      remark?: string;
    },
  ): Promise<AiChatConfigResult> {
    return this.request(`/v1/chat-configs/${configId}`, {
      method: 'PUT',
      headers: { ...this.authHeaders(userId, username), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 软删 AI 助手配置 */
  deleteChatConfig(userId: string, username: string, configId: number): Promise<{ message: string }> {
    return this.request(`/v1/chat-configs/${configId}`, {
      method: 'DELETE',
      headers: this.authHeaders(userId, username),
    });
  }

  // ==================== 对话会话（会话记录） ====================

  /** 会话分页列表（默认仅本人；管理员可查全部或按 user_id 筛选，按最近活跃倒序） */
  listChatSessions(
    userId: string,
    username: string,
    page: number,
    pageSize: number,
    keyword = '',
    isAdmin = false,
    targetUserId = '',
  ): Promise<AiPageResult<AiChatSessionResult>> {
    const qs = new URLSearchParams({ page: String(page), page_size: String(pageSize), keyword });
    if (isAdmin && targetUserId) qs.set('user_id', targetUserId);
    return this.request(`/v1/chat-sessions?${qs}`, { headers: this.authHeaders(userId, username, isAdmin) });
  }

  /** 会话详情（含消息历史；管理员透传 X-Admin 可查看任意用户会话） */
  getChatSession(
    userId: string,
    username: string,
    sessionId: number,
    isAdmin = false,
  ): Promise<AiChatSessionDetailResult> {
    return this.request(`/v1/chat-sessions/${sessionId}`, { headers: this.authHeaders(userId, username, isAdmin) });
  }

  /** 新建会话（title 省略则由 Python 默认"新对话"） */
  createChatSession(
    userId: string,
    username: string,
    body: { chat_config_id?: number; model_config_id?: number; title?: string },
  ): Promise<AiChatSessionResult> {
    return this.request('/v1/chat-sessions', {
      method: 'POST',
      headers: { ...this.authHeaders(userId, username), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 重命名会话（仅本人可操作） */
  renameChatSession(userId: string, username: string, sessionId: number, title: string): Promise<AiChatSessionResult> {
    return this.request(`/v1/chat-sessions/${sessionId}`, {
      method: 'PUT',
      headers: { ...this.authHeaders(userId, username), 'Content-Type': 'application/json' },
      body: JSON.stringify({ title }),
    });
  }

  /** 软删会话（仅本人可操作） */
  deleteChatSession(userId: string, username: string, sessionId: number): Promise<{ message: string }> {
    return this.request(`/v1/chat-sessions/${sessionId}`, {
      method: 'DELETE',
      headers: this.authHeaders(userId, username),
    });
  }

  // ==================== 长期记忆（对话抽取 + 手动管理） ====================

  /** 记忆分页列表（管理员可查看全部用户 / 按归属用户过滤，用于管理页区分"哪个用户"） */
  listMemories(
    userId: string,
    username: string,
    page: number,
    pageSize: number,
    chatConfigId = 0,
    keyword = '',
    isAdmin = false,
    targetUserId = '',
  ): Promise<AiPageResult<AiMemoryResult>> {
    const qs = new URLSearchParams({
      page: String(page),
      page_size: String(pageSize),
      keyword,
    });
    if (chatConfigId > 0) qs.set('chat_config_id', String(chatConfigId));
    if (isAdmin && targetUserId) qs.set('user_id', targetUserId);
    return this.request(`/v1/memories?${qs}`, { headers: this.authHeaders(userId, username, isAdmin) });
  }

  /** 记忆详情（管理员可查看他人记忆） */
  getMemory(userId: string, username: string, memoryId: number, isAdmin = false): Promise<AiMemoryResult> {
    return this.request(`/v1/memories/${memoryId}`, { headers: this.authHeaders(userId, username, isAdmin) });
  }

  /** 新增记忆（手动记录，同步写入向量） */
  createMemory(
    userId: string,
    username: string,
    body: {
      chat_config_id: number;
      content: string;
      category?: string;
      importance?: number;
      source?: 'auto' | 'manual';
    },
  ): Promise<AiMemoryResult> {
    return this.request('/v1/memories', {
      method: 'POST',
      headers: { ...this.authHeaders(userId, username), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 更新记忆（内容变更时重建向量；管理员可维护他人记忆） */
  updateMemory(
    userId: string,
    username: string,
    memoryId: number,
    body: { content?: string; category?: string; importance?: number; status?: string },
    isAdmin = false,
  ): Promise<AiMemoryResult> {
    return this.request(`/v1/memories/${memoryId}`, {
      method: 'PUT',
      headers: { ...this.authHeaders(userId, username, isAdmin), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  /** 删除记忆（软删并移除向量；管理员可删除他人记忆） */
  deleteMemory(userId: string, username: string, memoryId: number, isAdmin = false): Promise<{ message: string }> {
    return this.request(`/v1/memories/${memoryId}`, {
      method: 'DELETE',
      headers: this.authHeaders(userId, username, isAdmin),
    });
  }

  /** 清理过期记忆（手动触发，与每小时定时任务共用同一逻辑） */
  cleanupMemories(userId: string, username: string): Promise<{ message: string; cleaned: number }> {
    return this.request('/v1/memories/cleanup', {
      method: 'POST',
      headers: this.authHeaders(userId, username),
    });
  }

  /** 流式对话（SSE）：返回 Python 原始流响应，由控制器透传，不在此解析 body */
  async streamChat(userId: string, username: string, body: unknown): Promise<Response> {
    return fetch(`${this.baseUrl}/v1/chat/stream`, {
      method: 'POST',
      headers: { ...this.authHeaders(userId, username), 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  // ==================== 统计（AI 领域数据） ====================

  /** 统计总览：快照 + 事件指标（普通用户本人维度，超管透传 X-Admin 返回全局维度） */
  getStatsSummary(userId: string, username: string, isAdmin = false): Promise<AiStatsSummaryResult> {
    return this.request('/v1/stats/summary', { headers: this.authHeaders(userId, username, isAdmin) });
  }

  /** 按用户统计列表（仅超管，透传 X-Admin） */
  getStatsByUser(userId: string, username: string, isAdmin = false): Promise<AiStatsByUserResult> {
    return this.request('/v1/stats/by-user', { headers: this.authHeaders(userId, username, isAdmin) });
  }

  /** 事件型指标趋势（近 N 日，普通用户本人维度，超管全局维度） */
  getStatsTrend(
    userId: string,
    username: string,
    metric: string,
    days: number,
    isAdmin = false,
  ): Promise<AiStatsTrendResult> {
    const qs = new URLSearchParams({ metric, days: String(days) });
    return this.request(`/v1/stats/trend?${qs}`, { headers: this.authHeaders(userId, username, isAdmin) });
  }
}
