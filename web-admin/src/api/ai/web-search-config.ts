/**
 * 联网搜索配置模块 API
 * @description 所有请求经 Node 网关（/ai/web-search-configs）代理转发至 Python AI 服务。
 * 支持多服务商（博查 Bocha / Tavily），每个服务商独立配置、独立启用：
 * AI 配置开启"联网搜索"后，对话前对所有启用服务商分别实时检索网页补充时效性信息（同时启用则各搜一次）。
 *
 * 两级作用域（scope）：
 * - user   用户级："我的配置"，本页主表单（未配置时按偏好回退共享级）
 * - shared 共享级：平台公共配置，仅超级管理员可维护，全员回退可用（本页只读展示）
 *
 * @example
 * ```typescript
 * import { webSearchConfigApi } from '@/api/ai/web-search-config'
 *
 * // 读取全部配置（用户级 + 共享级；scope 字段区分）
 * const configs = await webSearchConfigApi.getCurrent() // WebSearchConfigData[]
 * // 保存 tavily 配置（已存在则更新；api_key 留空表示不修改原 Key）
 * await webSearchConfigApi.save({ provider: 'tavily', api_key: 'tvly-xxx', count: 5, freshness: 'week' })
 * // 清除 tavily 配置
 * await webSearchConfigApi.removeCurrent('tavily')
 * // 读取"共享回退"偏好（默认启用）
 * const { use_shared } = await webSearchConfigApi.getPref()
 * // 关闭共享回退
 * await webSearchConfigApi.setPref(false)
 * // 超级管理员维护共享级配置
 * await webSearchConfigApi.saveShared('bocha', { api_key: 'shared-key' })
 * await webSearchConfigApi.removeShared('bocha')
 * ```
 */
import http from '@/utils/request'

/** 服务商选项（当前支持博查 / Tavily，各带默认端点提示） */
export const WEB_SEARCH_PROVIDERS = [
  { value: 'bocha', label: '博查 Bocha', keyPrefix: 'bocha-', baseUrl: 'https://api.bochaai.com/v1/web-search' },
  { value: 'tavily', label: 'Tavily', keyPrefix: 'tvly-', baseUrl: 'https://api.tavily.com/search' },
] as const

/** 博查时间过滤选项 */
export const BOCHA_FRESHNESS_OPTIONS = [
  { value: 'noLimit', label: '不限时间' },
  { value: 'oneDay', label: '一天内' },
  { value: 'oneWeek', label: '一周内' },
  { value: 'oneMonth', label: '一月内' },
  { value: 'oneYear', label: '一年内' },
] as const

/** Tavily 时间过滤选项（time_range 参数） */
export const TAVILY_FRESHNESS_OPTIONS = [
  { value: 'noLimit', label: '不限时间' },
  { value: 'day', label: '一天内' },
  { value: 'week', label: '一周内' },
  { value: 'month', label: '一月内' },
  { value: 'year', label: '一年内' },
] as const

/** 按服务商返回时间过滤选项 */
export function freshnessOptions(provider: string) {
  return provider === 'tavily' ? TAVILY_FRESHNESS_OPTIONS : BOCHA_FRESHNESS_OPTIONS
}

/** 服务商默认 Base URL（页面占位提示） */
export function providerDefaultBaseUrl(provider: string) {
  return WEB_SEARCH_PROVIDERS.find((p) => p.value === provider)?.baseUrl ?? ''
}

/** 服务商 Key 前缀提示 */
export function providerKeyPrefix(provider: string) {
  return WEB_SEARCH_PROVIDERS.find((p) => p.value === provider)?.keyPrefix ?? ''
}

/** 联网搜索配置数据（与 Python 服务契约一致，snake_case） */
export interface WebSearchConfigData {
  id: number
  provider: string
  /** 作用域：user-用户级 / shared-共享级 */
  scope: string
  /** API Key 掩码（仅展示，不可还原为明文） */
  api_key: string
  base_url: string | null
  count: number
  freshness: string
  status: string
  remark: string | null
  created_at: string
  updated_at: string
}

/** 联网搜索用户偏好（共享回退开关） */
export interface WebSearchPrefData {
  /** 用户级未配置时是否回退使用共享级配置（默认启用） */
  use_shared: boolean
}

/** 保存联网搜索配置参数（字段可选；api_key 留空不修改） */
export interface SaveWebSearchConfigParams {
  provider?: string
  api_key?: string
  base_url?: string
  count?: number
  freshness?: string
  status?: string
  remark?: string
}

/** 联网搜索配置管理 API */
export const webSearchConfigApi = {
  /** 当前用户全部联网搜索配置（用户级 + 共享级，每服务商至多各一条；scope 字段区分） */
  getCurrent: () => http.get<WebSearchConfigData[]>({ url: '/ai/web-search-configs/current' }),
  /** 保存指定服务商联网搜索配置（upsert：已有则更新，无则创建；api_key 留空表示不修改原 Key） */
  save: (data: SaveWebSearchConfigParams) =>
    http.put<WebSearchConfigData>({ url: '/ai/web-search-configs/current', data }),
  /** 清除指定服务商联网搜索配置（软删） */
  removeCurrent: (provider: string) =>
    http.delete<{ message: string }>({ url: `/ai/web-search-configs/current/${provider}` }),
  /** 读取"共享回退"偏好（默认启用） */
  getPref: () => http.get<WebSearchPrefData>({ url: '/ai/web-search-configs/pref' }),
  /** 设置"共享回退"偏好（true-启用回退 / false-仅用用户级配置） */
  setPref: (useShared: boolean) =>
    http.put<WebSearchPrefData>({ url: '/ai/web-search-configs/pref', data: { use_shared: useShared } }),
  /** 保存共享级服务商配置（仅超级管理员；api_key 留空表示不修改原 Key，首次配置必填） */
  saveShared: (provider: string, data: SaveWebSearchConfigParams) =>
    http.put<WebSearchConfigData>({ url: `/ai/web-search-configs/shared/${provider}`, data }),
  /** 清除共享级服务商配置（仅超级管理员） */
  removeShared: (provider: string) =>
    http.delete<{ message: string }>({ url: `/ai/web-search-configs/shared/${provider}` }),
}
