/**
 * AI 领域统计 API
 * @description 经 Node 网关（/ai/stats）代理转发至 Python AI 服务。
 * 统计 AI 领域数据：知识库/文档/模型配置/AI配置/记忆/联网搜索配置/操作日志数量（快照），
 * 以及 对话/联网搜索/知识库检索 次数（事件型，按日累计）。
 * 维度：普通用户本人（scope=user）；超级管理员全局（scope=global）+ 按用户统计。
 *
 * @example
 * ```typescript
 * import { statsApi } from '@/api/ai/stats'
 *
 * // 统计总览（普通用户本人维度 / 超管全局维度）
 * const summary = await statsApi.getSummary()
 * console.log(summary.event.chat_total)
 *
 * // 按用户统计（仅超管可见表格）
 * const byUser = await statsApi.getByUser()
 *
 * // 对话次数近 7 日趋势
 * const trend = await statsApi.getTrend('chat', 7)
 * ```
 */
import http from '@/utils/request'

/** 快照型统计指标（知识库/文档/配置/记忆/日志数量，均为未删除数据） */
export interface SnapshotStats {
  kb_total: number
  /** 用户级知识库数量 */
  kb_user: number
  /** 共享级知识库数量 */
  kb_shared: number
  document_total: number
  /** 解析成功文档数 */
  document_success: number
  /** 解析失败文档数 */
  document_failed: number
  /** 解析中文档数 */
  document_parsing: number
  /** 待解析文档数 */
  document_pending: number
  /** 文件总大小（字节） */
  document_size_total: number
  model_config_total: number
  model_config_user: number
  model_config_shared: number
  chat_config_total: number
  memory_total: number
  web_search_config_total: number
  web_search_config_user: number
  web_search_config_shared: number
  oper_log_total: number
}

/** 事件型统计指标（对话/联网搜索/知识库检索次数） */
export interface EventStats {
  /** AI 对话总次数 */
  chat_total: number
  /** 联网搜索总次数 */
  web_search_total: number
  /** 知识库检索总次数 */
  kb_search_total: number
}

/** 统计总览（scope: user-本人 / global-全局） */
export interface StatsSummaryData {
  scope: 'user' | 'global'
  snapshot: SnapshotStats
  event: EventStats
}

/** 趋势点（某日某指标累计计数） */
export interface TrendPoint {
  date: string
  count: number
}

/** 事件型指标趋势（近 N 日，升序，缺数据日补 0） */
export interface StatsTrendData {
  metric: string
  days: number
  scope: string
  list: TrendPoint[]
}

/** 按用户统计项（仅超管可见） */
export interface UserStatsItem {
  user_id: string
  username: string | null
  kb_total: number
  kb_shared: number
  document_total: number
  model_config_total: number
  model_config_shared: number
  chat_config_total: number
  memory_total: number
  web_search_config_total: number
  web_search_config_shared: number
  oper_log_total: number
  chat_total: number
  web_search_total: number
  kb_search_total: number
}

/** 按用户统计列表（仅超管） */
export interface StatsByUserData {
  list: UserStatsItem[]
  total: number
}

/** 事件型指标标识（与 Python 契约一致） */
export type EventMetric = 'chat' | 'web_search' | 'kb_search'

/** AI 领域统计 API */
export const statsApi = {
  /** 统计总览（普通用户本人维度 / 超管全局维度） */
  getSummary: () => http.get<StatsSummaryData>({ url: '/ai/stats/summary' }),
  /** 按用户统计列表（仅超管，普通用户会被网关/服务端拒绝） */
  getByUser: () => http.get<StatsByUserData>({ url: '/ai/stats/by-user' }),
  /** 事件型指标近 N 日趋势 */
  getTrend: (metric: EventMetric, days: number) =>
    http.get<StatsTrendData>({ url: '/ai/stats/trend', params: { metric, days } }),
}
