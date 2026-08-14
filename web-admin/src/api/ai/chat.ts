/**
 * AI 对话模块 API
 * @description 流式对话（SSE）：经 Node 网关 /ai/chat/stream 透传 Python 服务。
 * 用于 AI 配置页"边配边聊"预览对话；支持中断（AbortController）。
 *
 * @example
 * ```typescript
 * import { chatApi } from '@/api/ai/chat'
 *
 * // 流式对话
 * const controller = new AbortController()
 * await chatApi.streamChat(params, (evt) => {
 *   if (evt.content) append(evt.content)
 *   if (evt.error) showError(evt.error)
 * }, controller.signal)
 * // 中断：controller.abort()
 * ```
 */
import { getAccessToken } from '@/utils/auth'

/** 多模态消息文本块（OpenAI 兼容格式） */
export interface ChatTextPart {
  type: 'text'
  text: string
}

/** 多模态消息图片块（OpenAI 兼容格式，url 支持 base64 data URI 或 http(s) 地址） */
export interface ChatImagePart {
  type: 'image_url'
  image_url: { url: string }
}

/** 多模态消息内容块 */
export type ChatContentPart = ChatTextPart | ChatImagePart

/** 对话消息（仅 user / assistant；content 为字符串或多模态内容数组） */
export interface StreamChatMessage {
  role: 'user' | 'assistant'
  content: string | ChatContentPart[]
}

/** 流式对话请求参数 */
export interface StreamChatParams {
  model_config_id: number
  system_prompt: string
  kb_ids: number[]
  temperature: number
  max_tokens: number
  /** 关联 AI 配置 ID（启用长期记忆时生效，用于对话结束后的记忆抽取与召回） */
  chat_config_id?: number
  /** 关联会话 ID（会话模式落库消息；预览对话可不传） */
  session_id?: number
  messages: StreamChatMessage[]
}

/** 知识库参考文件（AI 配置开启"返回参考文件"时随 SSE 返回） */
export interface ChatReference {
  doc_id: number
  file_name: string
}

/** 联网搜索来源（AI 配置开启"联网搜索"时随 SSE 返回） */
export interface ChatSource {
  title: string
  url: string
}

/** 联网搜索失败信息（AI 配置开启"返回联网搜索失败"且服务商搜索失败时返回） */
export interface ChatWebError {
  /** 失败服务商（bocha / tavily） */
  provider: string
  /** 服务商错误码（如 403） */
  code: string
  /** 服务商原始错误消息 */
  message: string
  /** AI 解释说明与处理建议 */
  explanation: string
}

/** SSE 事件（Python 侧契约：status / thinking / content / references / web_errors / sources / error / [DONE]） */
export interface StreamChatEvent {
  /** 处理阶段状态（如"正在检索知识库…""正在整合资料生成回答…"，正文开始前按顺序返回多条） */
  status?: string
  /** 模型思考内容增量（AI 配置开启"返回思考内容"且模型为 reasoning 类型时返回） */
  thinking?: string
  content?: string
  /** 知识库参考文件列表（对话结束时返回，用于展示引用下载入口） */
  references?: ChatReference[]
  /** 联网搜索失败列表（AI 配置开启"返回联网搜索失败"且部分/全部服务商失败时返回） */
  web_errors?: ChatWebError[]
  /** 联网搜索来源列表（对话结束时返回，用于展示可点击链接） */
  sources?: ChatSource[]
  error?: string
}

/** 对话请求失败（HTTP 层错误） */
export class ChatRequestError extends Error {}

/**
 * 流式对话（SSE）
 * @param params   对话参数（最后一条消息须为 user）
 * @param onEvent  增量内容 / 错误事件回调
 * @param signal   AbortSignal（中断对话时调用 controller.abort()）
 * @throws ChatRequestError  HTTP 层错误（如模型配置缺失、无权限）
 */
export async function streamChat(
  params: StreamChatParams,
  onEvent: (event: StreamChatEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const base = import.meta.env.VITE_API_BASE_URL || '/dev-api'
  const res = await fetch(`${base}/ai/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${getAccessToken()}`,
    },
    body: JSON.stringify(params),
    signal,
  })

  if (!res.ok) {
    let msg = `对话请求失败(${res.status})`
    try {
      const data = (await res.json()) as { msg?: string; message?: string; detail?: string }
      msg = data?.msg ?? data?.message ?? data?.detail ?? msg
    } catch {
      /* 保留默认信息 */
    }
    throw new ChatRequestError(msg)
  }

  const reader = res.body?.getReader()
  if (!reader) {
    throw new ChatRequestError('无法读取响应流')
  }

  const decoder = new TextDecoder('utf-8')
  let buffer = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    // 按 SSE 事件分隔符 \n\n 逐条解析
    let sepIndex = buffer.indexOf('\n\n')
    while (sepIndex !== -1) {
      const rawEvent = buffer.slice(0, sepIndex)
      buffer = buffer.slice(sepIndex + 2)
      const dataLine = rawEvent.split('\n').find((line) => line.startsWith('data:'))
      if (dataLine) {
        const payload = dataLine.slice(5).trim()
        if (payload === '[DONE]') return
        try {
          onEvent(JSON.parse(payload) as StreamChatEvent)
        } catch {
          /* 忽略非法事件行 */
        }
      }
      sepIndex = buffer.indexOf('\n\n')
    }
  }
}
