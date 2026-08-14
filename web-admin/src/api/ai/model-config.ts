/**
 * AI 模型配置模块 API
 * @description 所有请求经 Node 网关（/ai/model-configs）代理转发至 Python AI 服务。
 * 返回字段与 Python 服务契约一致（snake_case）；api_key 服务端已脱敏（掩码）。
 *
 * @example
 * ```typescript
 * import { modelConfigApi } from '@/api/ai/model-config'
 *
 * // 服务商选项（默认 Base URL / 推荐模型）
 * const providers = await modelConfigApi.listProviders()
 * // 分页列表
 * const { list, total } = await modelConfigApi.list({ page: 1, pageSize: 10 })
 * // 创建模型配置
 * await modelConfigApi.create({ name: '生产GPT', provider: 'openai', model_name: 'gpt-4o', api_key: 'sk-xxx' })
 * ```
 */
import http from '@/utils/request'

/** 模型配置数据（与 Python 服务契约一致，snake_case） */
export interface ModelConfigData {
  id: number
  /** 归属用户 ID（网关透传；共享级为创建者） */
  user_id: string
  /** 所属用户名（网关列表接口按 user_id 注入） */
  username?: string | null
  name: string
  provider: string
  model_name: string
  /** 作用域：user-用户级（仅本人可见/维护）/ shared-共享级（全员可见可用，仅超级管理员维护，不可设默认） */
  scope: string
  /** API Key 掩码（如 sk-***7890），不可还原为明文 */
  api_key: string
  base_url: string | null
  is_default: boolean
  /** 状态: 0-启用 1-停用 */
  status: string
  /** 是否支持图片输入（多模态），在新增/编辑模型配置时手动设置 */
  support_image: boolean
  remark: string | null
  created_at: string
  updated_at: string
}

/** 服务商选项 */
export interface ProviderOption {
  value: string
  label: string
  default_base_url: string
  default_models: string[]
}

/** 服务商管理数据 */
export interface ProviderManagedData {
  id: number
  provider: string
  label: string
  default_base_url: string | null
  default_models: string[]
  sort: number
  status: string
  remark: string | null
  created_at: string
  updated_at: string
}

/** 新增服务商参数 */
export interface CreateProviderParams {
  provider: string
  label: string
  default_base_url?: string
  default_models?: string[]
  sort?: number
  status?: string
  remark?: string
}

/** 更新服务商参数（服务商标识不可修改） */
export interface UpdateProviderParams {
  label?: string
  default_base_url?: string
  default_models?: string[]
  sort?: number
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

/** 创建模型配置参数 */
export interface CreateModelConfigParams {
  name: string
  provider: string
  model_name: string
  api_key: string
  base_url?: string
  is_default?: boolean
  /** 是否支持图片输入（多模态）: 0-否 1-是（多模态模型如 gpt-4o、qwen-vl 建议开启） */
  support_image?: string
  status?: string
  remark?: string
  /** 作用域：user-用户级（默认）/ shared-共享级（平台公共模型，仅超级管理员可创建，且不可设为默认） */
  scope?: string
}

/** 更新模型配置参数（api_key 留空表示不修改） */
export interface UpdateModelConfigParams {
  name?: string
  provider?: string
  model_name?: string
  api_key?: string
  base_url?: string
  is_default?: boolean
  /** 是否支持图片输入（多模态）: 0-否 1-是 */
  support_image?: string
  status?: string
  remark?: string
}

/** 模型配置管理 API */
export const modelConfigApi = {
  /** 服务商选项列表（默认 Base URL / 推荐模型） */
  listProviders: () => http.get<ProviderOption[]>({ url: '/ai/model-configs/providers' }),
  /** 服务商管理列表（含停用，后台配置入口用） */
  listManagedProviders: () => http.get<ProviderManagedData[]>({ url: '/ai/model-configs/providers/managed' }),
  /** 新增服务商 */
  createProvider: (data: CreateProviderParams) =>
    http.post<ProviderManagedData>({ url: '/ai/model-configs/providers', data }),
  /** 更新服务商 */
  updateProvider: (id: number, data: UpdateProviderParams) =>
    http.put<ProviderManagedData>({ url: `/ai/model-configs/providers/${id}`, data }),
  /** 软删服务商 */
  removeProvider: (id: number) => http.delete<{ message: string }>({ url: `/ai/model-configs/providers/${id}` }),
  /** 模型配置分页列表（支持关键字/服务商过滤；管理员可传 userId 查看指定用户数据） */
  list: (params: {
    page: number
    pageSize: number
    keyword?: string
    provider?: string
    userId?: string
    /** 仅返回当前用户可对话的模型（本人用户级 + 共享级），供对话预览等"选模型即用"场景使用 */
    usableOnly?: boolean
  }) => http.get<AiPageResult<ModelConfigData>>({ url: '/ai/model-configs', params }),
  /** 模型配置详情 */
  detail: (id: number) => http.get<ModelConfigData>({ url: `/ai/model-configs/${id}` }),
  /** 创建模型配置 */
  create: (data: CreateModelConfigParams) => http.post<ModelConfigData>({ url: '/ai/model-configs', data }),
  /** 更新模型配置 */
  update: (id: number, data: UpdateModelConfigParams) =>
    http.put<ModelConfigData>({ url: `/ai/model-configs/${id}`, data }),
  /** 软删模型配置 */
  remove: (id: number) => http.delete<{ message: string }>({ url: `/ai/model-configs/${id}` }),
}
