/**
 * AI 操作审计日志 API
 * @description 经 Node 网关（/ai/oper-logs）代理转发至 Python AI 服务，
 * 展示 ai_oper_log 表（写操作自动采集落库），仅本人数据、只读。
 *
 * @example
 * ```typescript
 * import { operLogApi } from '@/api/ai/oper-log'
 *
 * // 操作日志分页列表（支持关键字/状态/操作类型过滤）
 * const { list, total } = await operLogApi.getOperLogList({ page: 1, pageSize: 10 })
 * ```
 */
import http from '@/utils/request'

/** 操作审计日志数据（与 Python 服务契约一致，snake_case） */
export interface OperLogData {
  id: number
  user_id: string
  username: string | null
  /** 模块（知识库/文档/AI配置等） */
  module: string
  /** 操作类型：新增/更新/删除 */
  action: string
  method: string
  path: string
  /** 请求参数（已脱敏） */
  params: string | null
  /** 状态：0-成功 1-失败 */
  status: string
  error_message: string | null
  ip: string | null
  duration_ms: number
  created_at: string
}

/** 分页结果（与 Python 服务契约一致） */
export interface AiPageResult<T> {
  list: T[]
  total: number
  page: number
  page_size: number
}

/** 查询参数 */
export interface OperLogQueryParams {
  page: number
  pageSize: number
  /** 模块/路径/操作人关键字 */
  keyword?: string
  /** 状态过滤：0-成功 1-失败（空为全部） */
  status?: string
  /** 操作类型过滤：新增/更新/删除（空为全部） */
  action?: string
  /** 按归属用户过滤（仅超级管理员传值生效） */
  userId?: string
}

/** 操作审计日志 API（只读） */
export const operLogApi = {
  /** 操作审计日志分页列表（仅本人数据） */
  getOperLogList: (params: OperLogQueryParams) =>
    http.get<AiPageResult<OperLogData>>({ url: '/ai/oper-logs', params }),
}
