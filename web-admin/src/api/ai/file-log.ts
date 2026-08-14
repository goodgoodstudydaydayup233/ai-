/**
 * AI 文件日志 API
 * @description 经 Node 网关（/ai/file-logs）代理转发至 Python AI 服务，
 * 读取运行日志 logs/app.log（tail 最近 N 行），支持关键词/级别过滤，只读。
 *
 * @example
 * ```typescript
 * import { fileLogApi } from '@/api/ai/file-log'
 *
 * // 查看最近 500 行 ERROR 及以上日志
 * const { lines } = await fileLogApi.getFileLogs({ lines: 500, level: 'ERROR' })
 * ```
 */
import http from '@/utils/request'

/** 文件日志读取结果（与 Python 服务契约一致） */
export interface FileLogData {
  /** 日志文件名 */
  file: string
  /** 文件字节数 */
  size: number
  /** 过滤后的行数 */
  total: number
  /** 日志行列表（tail 读取） */
  lines: string[]
}

/** 查询参数 */
export interface FileLogQueryParams {
  /** 读取行数（从文件尾部，默认 200，最大 2000） */
  lines?: number
  /** 关键词过滤（大小写不敏感） */
  keyword?: string
  /** 级别过滤：DEBUG/INFO/WARNING/ERROR/CRITICAL（保留该级别及更高级别） */
  level?: string
}

/** 文件日志 API（只读） */
export const fileLogApi = {
  /** 应用运行日志内容（tail 读取，可过滤） */
  getFileLogs: (params: FileLogQueryParams) => http.get<FileLogData>({ url: '/ai/file-logs', params }),
}
