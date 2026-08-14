/**
 * 对话会话模块 API
 * @description 会话记录能力（类似豆包/聊天工具的会话列表）：会话是对话的最小容器，
 * 用户可对会话执行增删改（仅重命名）查；超级管理员可见所有用户会话并可按 userId 筛选。
 * 所有请求经 Node 网关（/ai/chat-sessions）代理转发至 Python AI 服务，字段为 snake_case。
 *
 * @example
 * ```typescript
 * import { chatSessionApi } from '@/api/ai/chat-session'
 *
 * // 会话列表（默认仅本人；管理员可传 userId 查看指定用户）
 * const { list, total } = await chatSessionApi.list({ page: 1, pageSize: 20 })
 * // 新建会话
 * const session = await chatSessionApi.create({ chat_config_id: 1, model_config_id: 2 })
 * // 切换会话：加载详情（含消息历史）
 * const detail = await chatSessionApi.detail(session.id)
 * // 重命名
 * await chatSessionApi.rename(session.id, '新的标题')
 * // 删除会话
 * await chatSessionApi.remove(session.id)
 * ```
 */
import http from '@/utils/request'

/** 会话消息数据（与 Python 服务契约一致） */
export interface ChatMessageData {
  id: number
  session_id: number
  role: string
  content: string
  /** 消息元数据：thinking / references / sources / web_errors，无则为 null */
  meta: Record<string, unknown> | null
  created_at: string
}

/** 对话会话数据（列表项/详情通用） */
export interface ChatSessionData {
  id: number
  /** 归属用户 ID（网关透传；管理员视角区分不同用户会话） */
  user_id: string
  /** 所属用户名（网关列表接口按 user_id 注入） */
  username?: string | null
  chat_config_id: number | null
  model_config_id: number | null
  title: string
  message_count: number
  last_message_at: string | null
  created_at: string
  updated_at: string
}

/** 对话会话详情（含消息历史） */
export interface ChatSessionDetailData extends ChatSessionData {
  messages: ChatMessageData[]
}

/** 分页结果 */
export interface AiPageResult<T> {
  list: T[]
  total: number
  page: number
  page_size: number
}

/** 新建会话参数（字段均可选，省略 title 时由服务端默认"新对话"） */
export interface CreateChatSessionParams {
  chat_config_id?: number
  model_config_id?: number
  title?: string
}

/** 对话会话管理 API */
export const chatSessionApi = {
  /** 会话分页列表（默认仅本人；管理员可传 userId 查看指定用户，按最近活跃倒序） */
  list: (params: { page: number; pageSize: number; keyword?: string; userId?: string }) =>
    http.get<AiPageResult<ChatSessionData>>({ url: '/ai/chat-sessions', params }),
  /** 会话详情（含消息历史） */
  detail: (id: number) => http.get<ChatSessionDetailData>({ url: `/ai/chat-sessions/${id}` }),
  /** 新建会话 */
  create: (data: CreateChatSessionParams) => http.post<ChatSessionData>({ url: '/ai/chat-sessions', data }),
  /** 重命名会话（仅本人可操作） */
  rename: (id: number, title: string) =>
    http.put<ChatSessionData>({ url: `/ai/chat-sessions/${id}`, data: { title } }),
  /** 软删会话（仅本人可操作） */
  remove: (id: number) => http.delete<{ message: string }>({ url: `/ai/chat-sessions/${id}` }),
}
