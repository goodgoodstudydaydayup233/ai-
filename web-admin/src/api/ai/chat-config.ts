/**
 * AI 助手配置模块 API
 * @description 所有请求经 Node 网关（/ai/chat-configs）代理转发至 Python AI 服务。
 * 返回字段与 Python 服务契约一致（snake_case）。
 *
 * @example
 * ```typescript
 * import { chatConfigApi } from '@/api/ai/chat-config'
 *
 * // 创建 AI 配置
 * await chatConfigApi.create({
 *   name: '客服小助手',
 *   system_prompt: '你是专业的客服...',
 *   memory_rounds: 10,
 *   kb_ids: [1, 2],
 *   has_long_memory: false,
 * })
 * // AI 配置分页列表
 * const { list, total } = await chatConfigApi.list({ page: 1, pageSize: 10 })
 * ```
 */
import http from '@/utils/request'
import { kbApi, type KbData, type VectorBackendsData } from '@/api/ai/kb'

/** 联网搜索服务商选择项（来源作用域：user=自己的配置，shared=共享配置） */
export interface WebProviderPickData {
  provider: 'bocha' | 'tavily'
  scope: 'user' | 'shared'
}

/** AI 配置数据（与 Python 服务契约一致，snake_case） */
export interface ChatConfigData {
  id: number
  /** 归属用户 ID（网关透传；管理员视角区分不同用户配置） */
  user_id: string
  /** 所属用户名（网关列表接口按 user_id 注入） */
  username?: string | null
  name: string
  system_prompt: string
  memory_rounds: number
  kb_ids: number[]
  kb_names: string[]
  has_long_memory: boolean
  memory_extract_interval: number
  memory_isolated: boolean
  memory_retention_days: number
  /** 记忆向量库后端：auto/milvus/chroma（创建时选定，列表返回实际后端） */
  memory_vector_backend: string
  kb_top_k: number
  kb_expansion: boolean
  kb_expansion_times: number
  kb_citations: boolean
  memory_top_k: number
  memory_expansion: boolean
  memory_expansion_times: number
  web_search: boolean
  /** 联网搜索返回条数（null=未设置，取搜索配置中的条数） */
  web_top_k: number | null
  /** 联网搜索服务商选择（空=全部启用服务商默认逻辑） */
  web_providers: WebProviderPickData[]
  show_thinking: boolean
  web_citations: boolean
  web_error_feedback: boolean
  greeting: string | null
  temperature: number
  max_tokens: number
  is_default: boolean
  status: string
  remark: string | null
  created_at: string
  updated_at: string
}

/** 创建 AI 配置参数 */
export interface CreateChatConfigParams {
  name: string
  system_prompt: string
  memory_rounds?: number
  kb_ids?: number[]
  has_long_memory?: boolean
  memory_extract_interval?: number
  memory_isolated?: boolean
  memory_retention_days?: number
  /** 记忆向量库后端：milvus / chroma，可选；不传由服务按全局配置解析（auto）。创建后不可修改 */
  memory_vector_backend?: string
  kb_top_k?: number
  kb_expansion?: boolean
  kb_expansion_times?: number
  kb_citations?: boolean
  memory_top_k?: number
  memory_expansion?: boolean
  memory_expansion_times?: number
  web_search?: boolean
  web_top_k?: number | null
  web_providers?: WebProviderPickData[]
  show_thinking?: boolean
  web_citations?: boolean
  web_error_feedback?: boolean
  greeting?: string
  temperature?: number
  max_tokens?: number
  is_default?: boolean
  status?: string
  remark?: string
}

/** 更新 AI 配置参数（字段可选） */
export interface UpdateChatConfigParams {
  name?: string
  system_prompt?: string
  memory_rounds?: number
  kb_ids?: number[]
  has_long_memory?: boolean
  memory_extract_interval?: number
  memory_isolated?: boolean
  memory_retention_days?: number
  kb_top_k?: number
  kb_expansion?: boolean
  kb_expansion_times?: number
  kb_citations?: boolean
  memory_top_k?: number
  memory_expansion?: boolean
  memory_expansion_times?: number
  web_search?: boolean
  web_top_k?: number | null
  web_providers?: WebProviderPickData[]
  show_thinking?: boolean
  web_citations?: boolean
  web_error_feedback?: boolean
  greeting?: string
  temperature?: number
  max_tokens?: number
  is_default?: boolean
  status?: string
  remark?: string
}

/** 分页结果 */
export interface AiPageResult<T> {
  list: T[]
  total: number
  page: number
  page_size: number
}

/** AI 助手配置管理 API */
export const chatConfigApi = {
  /** AI 配置分页列表（支持名称/人设关键字与状态过滤；管理员可传 userId 查看指定用户数据） */
  list: (params: { page: number; pageSize: number; keyword?: string; status?: string; userId?: string }) =>
    http.get<AiPageResult<ChatConfigData>>({ url: '/ai/chat-configs', params }),
  /** 向量库后端可用性探测（长期记忆用，创建配置时禁用不可用项） */
  getMemoryVectorBackends: () => http.get<VectorBackendsData>({ url: '/ai/chat-configs/vector-backends' }),
  /** AI 配置详情 */
  detail: (id: number) => http.get<ChatConfigData>({ url: `/ai/chat-configs/${id}` }),
  /** 创建 AI 配置 */
  create: (data: CreateChatConfigParams) => http.post<ChatConfigData>({ url: '/ai/chat-configs', data }),
  /** 更新 AI 配置 */
  update: (id: number, data: UpdateChatConfigParams) =>
    http.put<ChatConfigData>({ url: `/ai/chat-configs/${id}`, data }),
  /** 软删 AI 配置 */
  remove: (id: number) => http.delete<{ message: string }>({ url: `/ai/chat-configs/${id}` }),
}

/** 获取用户全部知识库（AI 配置关联知识库下拉用，一次性拉取足够量） */
export function fetchAllKbs(): Promise<KbData[]> {
  return kbApi.getKbList({ page: 1, pageSize: 100 }).then((res) => res.list)
}
