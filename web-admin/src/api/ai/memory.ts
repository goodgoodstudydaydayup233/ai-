/**
 * 长期记忆模块 API
 * @description 所有请求经 Node 网关（/ai/memories）代理转发至 Python AI 服务。
 * 记忆条目由对话自动抽取（source=auto）与手动维护（source=manual）共同产生，
 * 对话时按 AI 配置语义召回注入上下文。
 *
 * @example
 * ```typescript
 * import { memoryApi } from '@/api/ai/memory'
 *
 * // 分页列表（可按 AI 配置 / 关键字过滤）
 * const { list, total } = await memoryApi.list({ page: 1, pageSize: 10, chatConfigId: 3 })
 * // 手动新增一条记忆
 * await memoryApi.create({ chat_config_id: 3, content: '用户偏好喝美式', category: 'preference' })
 * ```
 */
import http from '@/utils/request'

/** 记忆类型枚举（与 Python 侧契约一致） */
export const MEMORY_CATEGORIES = ['user_profile', 'fact', 'preference', 'general'] as const

/** 记忆类型中文名映射 */
export const MEMORY_CATEGORY_LABELS: Record<(typeof MEMORY_CATEGORIES)[number], string> = {
  user_profile: '用户画像',
  fact: '事实',
  preference: '偏好',
  general: '通用',
}

/** 记忆条目数据（与 Python 服务契约一致，snake_case） */
export interface MemoryData {
  id: number
  /** 归属用户 ID（网关透传），管理员视角可据此区分不同用户的记忆 */
  user_id: string
  chat_config_id: number
  /** 归属 AI 配置名称（服务端关联返回，避免本地二次查询） */
  chat_config_name?: string
  /** 记忆向量库后端：milvus / chroma（归属 AI 配置创建时选定，服务端关联返回） */
  memory_vector_backend?: string
  content: string
  category: string
  importance: number
  source: string
  status: string
  created_at: string
  updated_at: string
}

/** 新增记忆参数 */
export interface CreateMemoryParams {
  chat_config_id: number
  content: string
  category?: string
  importance?: number
}

/** 更新记忆参数（字段可选） */
export interface UpdateMemoryParams {
  content?: string
  category?: string
  importance?: number
  status?: string
}

/** 分页结果 */
export interface AiPageResult<T> {
  list: T[]
  total: number
  page: number
  page_size: number
}

/** 长期记忆管理 API */
export const memoryApi = {
  /**
   * 记忆分页列表（支持按 AI 配置 / 关键字过滤；管理员可传 userId 查看指定用户，不传则全部用户）
   */
  list: (params: {
    page: number
    pageSize: number
    chatConfigId?: number
    keyword?: string
    userId?: string
  }) => http.get<AiPageResult<MemoryData>>({ url: '/ai/memories', params }),
  /** 记忆详情 */
  detail: (id: number) => http.get<MemoryData>({ url: `/ai/memories/${id}` }),
  /** 新增记忆（手动记录） */
  create: (data: CreateMemoryParams) => http.post<MemoryData>({ url: '/ai/memories', data }),
  /** 更新记忆 */
  update: (id: number, data: UpdateMemoryParams) => http.put<MemoryData>({ url: `/ai/memories/${id}`, data }),
  /** 删除记忆 */
  remove: (id: number) => http.delete<{ message: string }>({ url: `/ai/memories/${id}` }),
  /** 清理过期记忆（手动触发，与每小时定时任务共用逻辑；保留天数 0=永久不受影响） */
  cleanup: () => http.post<{ message: string; cleaned: number }>({ url: '/ai/memories/cleanup' }),
}
