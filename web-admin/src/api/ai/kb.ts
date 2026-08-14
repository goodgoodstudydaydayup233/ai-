/**
 * AI 知识库模块 API
 * @description 所有请求经 Node 网关（/ai/kb）代理转发至 Python AI 服务。
 * 返回字段与 Python 服务契约一致（snake_case）。
 *
 * @example
 * ```typescript
 * import { kbApi } from '@/api/ai/kb'
 *
 * // 创建知识库
 * await kbApi.createKb({ name: '产品手册', description: '产品使用说明' })
 * // 知识库分页列表
 * const { list, total } = await kbApi.getKbList({ page: 1, pageSize: 10 })
 * // 上传文档
 * const doc = await kbApi.uploadDocument(1, file)
 * ```
 */
import http from '@/utils/request'

/** 知识库数据（与 Python 服务契约一致，snake_case） */
export interface KbData {
  id: number
  name: string
  description: string | null
  /** 作用域：user-用户级（仅本人可见/维护）/ shared-共享级（全员可见，仅超级管理员维护） */
  scope: string
  /** 向量库后端：milvus / chroma（创建时选定） */
  vector_backend: string
  file_count: number
  disabled: string
  created_at: string
  updated_at: string
}

/** 向量库后端可用性状态（创建知识库时用于禁用不可用项） */
export interface VectorBackendStatus {
  available: boolean
  /** 不可用原因文案（依赖未安装 / 服务不可达 / 初始化失败等），可直接展示给用户 */
  reason: string | null
}

/** 向量库后端可用性探测结果 */
export interface VectorBackendsData {
  milvus: VectorBackendStatus
  chroma: VectorBackendStatus
}

/** 文档数据 */
export interface KbDocumentData {
  id: number
  kb_id: number
  file_name: string
  file_size: number
  file_type: string | null
  parse_status: string
  /** 解析阶段明细：parsing 时为子步骤（如向量化中），failed 时为异常原因，正常时为 null */
  parse_detail: string | null
  created_at: string
}

/** 检索命中结果项（与 Python 服务契约一致，snake_case） */
export interface SearchHitData {
  doc_id: number
  file_name: string
  chunk_index: number
  content: string
  distance: number
  kb_id: number
}

/** 检索响应体 */
export interface SearchResultData {
  list: SearchHitData[]
}

/** 检索参数 */
export interface SearchParams {
  query: string
  top_k?: number
}

/** 分页结果 */
export interface AiPageResult<T> {
  list: T[]
  total: number
  page: number
  page_size: number
}

/** 创建知识库参数 */
export interface CreateKbParams {
  name: string
  description?: string
  /** 向量库后端：milvus / chroma（不传由服务按全局配置解析） */
  vector_backend?: string
  /** 作用域：user-用户级（默认）/ shared-共享级（平台公共，仅超级管理员可创建） */
  scope?: string
}

/** 更新知识库参数 */
export interface UpdateKbParams {
  name?: string
  description?: string
}

/** 知识库管理 API */
export const kbApi = {
  /** 创建知识库 */
  createKb: (data: CreateKbParams) => http.post<KbData>({ url: '/ai/kb', data }),
  /** 知识库分页列表（管理员可传 userId 查看指定用户数据） */
  getKbList: (params: { page: number; pageSize: number; userId?: string }) =>
    http.get<AiPageResult<KbData>>({ url: '/ai/kb', params }),
  /** 向量库后端可用性探测（创建知识库时禁用不可用项） */
  getVectorBackends: () => http.get<VectorBackendsData>({ url: '/ai/kb/vector-backends' }),
  /** 知识库详情 */
  getKbDetail: (id: number) => http.get<KbData>({ url: `/ai/kb/${id}` }),
  /** 更新知识库 */
  updateKb: (id: number, data: UpdateKbParams) =>
    http.put<KbData>({ url: `/ai/kb/${id}`, data }),
  /** 删除知识库（级联清理向量库/物理文件/文档记录/存储目录/AI配置关联） */
  deleteKb: (id: number) => http.delete<{ message: string; deleted_docs: number; updated_configs: number }>({ url: `/ai/kb/${id}` }),
  /** 上传文档（multipart，文件按知识库分目录存储） */
  uploadDocument: (kbId: number, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return http.upload<KbDocumentData>({ url: `/ai/kb/${kbId}/documents`, data: form })
  },
  /** 文档分页列表 */
  getDocumentList: (kbId: number, params: { page: number; pageSize: number }) =>
    http.get<AiPageResult<KbDocumentData>>({ url: `/ai/kb/${kbId}/documents`, params }),
  /** 删除文档（连带清理向量库分片与物理文件） */
  deleteDocument: (docId: number) => http.delete<{ message: string }>({ url: `/ai/kb/documents/${docId}` }),
  /** 重命名文档（仅改展示名，扩展名需与原文件类型一致） */
  renameDocument: (docId: number, file_name: string) =>
    http.put<KbDocumentData>({ url: `/ai/kb/documents/${docId}/rename`, data: { file_name } }),
  /** 文档向量相似度检索（在指定知识库内语义检索） */
  searchDocuments: (kbId: number, data: SearchParams) =>
    http.post<SearchResultData>({ url: `/ai/kb/${kbId}/documents/search`, data }),
  /** 下载原始文档（blob 流，调用方负责触发下载/预览） */
  downloadDocument: (docId: number) =>
    http.download<Blob>({ url: `/ai/kb/documents/${docId}/download` }),
}
