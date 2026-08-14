<template>
  <div class="chat-container">
    <div class="chat-body">
      <!-- 左侧会话列表（会话记录，类似豆包/聊天工具） -->
      <aside class="chat-sidebar">
        <div class="sidebar-header">
          <el-button type="primary" :icon="Plus" :disabled="streaming" @click="handleNewSession">
            新建会话
          </el-button>
        </div>
        <!-- 超级管理员：可见所有用户会话，支持按用户筛选（默认仅见自己的） -->
        <div v-if="isSuperAdmin" class="sidebar-user-filter">
          <el-select v-model="filterUserId" size="small" placeholder="筛选用户" @change="handleUserFilterChange">
            <el-option label="仅看自己" value="me" />
            <el-option label="全部用户" value="all" />
            <el-option v-for="u in adminUsers" :key="u.id" :label="u.username" :value="String(u.id)" />
          </el-select>
        </div>
        <div v-loading="sessionsLoading" class="sidebar-list">
          <div
            v-for="s in sessions"
            :key="s.id"
            class="session-item"
            :class="{ active: s.id === activeSessionId }"
            @click="handleSelectSession(s)"
          >
            <div class="session-main">
              <div class="session-title">{{ s.title }}</div>
              <div class="session-meta">
                <span v-if="isSuperAdmin && s.username" class="session-owner">@{{ s.username }}</span>
                <span>{{ s.message_count }} 条 · {{ formatSessionTime(s.last_message_at ?? s.created_at) }}</span>
              </div>
            </div>
            <div class="session-actions" @click.stop>
              <el-tooltip content="重命名" placement="top">
                <el-icon class="action-icon" @click="handleRename(s)"><EditPen /></el-icon>
              </el-tooltip>
              <el-tooltip content="删除" placement="top">
                <el-icon class="action-icon danger" @click="handleDelete(s)"><Delete /></el-icon>
              </el-tooltip>
            </div>
          </div>
          <el-empty
            v-if="!sessionsLoading && !sessions.length"
            description="暂无会话，点击「新建会话」开始"
            :image-size="60"
          />
        </div>
      </aside>

      <!-- 右侧对话区 -->
      <div class="chat-main">
        <!-- 顶部工具条：AI 配置切换 + 模型选择 -->
        <div class="chat-header">
          <div class="chat-title">AI 对话</div>
          <div class="chat-tools">
            <el-select
              v-model="selectedConfigId"
              placeholder="选择 AI 配置"
              style="width: 220px"
              :disabled="!configOptions.length"
            >
              <el-option v-for="c in configOptions" :key="c.id" :label="configOptionLabel(c)" :value="c.id">
                <span class="config-opt-name">{{ c.name }}</span>
                <!-- 超级管理员可见所有 AI 配置，下拉展示归属用户以便区分"用的谁的配置" -->
                <el-tag v-if="isSuperAdmin && c.username" size="small" type="info" effect="plain" class="config-opt-tag">
                  @{{ c.username }}
                </el-tag>
                <el-tag v-if="c.is_default" size="small" type="success" effect="plain" class="config-opt-tag">
                  默认
                </el-tag>
              </el-option>
            </el-select>
            <el-select
              v-model="selectedModelId"
              placeholder="选择模型"
              style="width: 200px"
              :disabled="!modelOptions.length"
            >
              <el-option v-for="m in modelOptions" :key="m.id" :label="modelOptionLabel(m)" :value="m.id">
                <!-- 超级管理员可见所有模型配置，下拉展示归属用户以便区分"用的谁的配置" -->
                <div class="model-opt-row">
                  <span class="model-opt-name">{{ m.name }}</span>
                  <el-tag v-if="isSuperAdmin && m.username" size="small" type="info" effect="plain" class="model-opt-owner">
                    @{{ m.username }}
                  </el-tag>
                </div>
              </el-option>
            </el-select>
          </div>
        </div>

        <!-- 消息区 -->
        <div ref="messageListRef" class="chat-messages">
          <el-empty
            v-if="!messages.length && configReady"
            :description="emptyDescription"
            :image-size="80"
          />
          <div v-for="(m, idx) in messages" :key="idx" class="msg-row" :class="m.role">
            <div class="msg-bubble">
              <!-- 处理阶段状态（正文开始后自动消失） -->
              <div v-if="m.streaming && m.status" class="msg-status">
                <el-icon class="is-loading"><Loading /></el-icon>
                <span>{{ m.status }}</span>
              </div>
              <!-- 思考内容（配置开启"返回思考内容"且模型返回时展示，默认折叠） -->
              <div v-if="m.thinking" class="msg-thinking">
                <div class="thinking-header" @click="toggleThinking(m)">
                  <el-icon class="thinking-arrow" :class="{ expanded: m.thinkingOpen }"><CaretRight /></el-icon>
                  <span>思考过程</span>
                  <span class="thinking-toggle">{{ m.thinkingOpen ? '收起' : '展开' }}</span>
                </div>
                <div v-show="m.thinkingOpen" class="thinking-body">{{ m.thinking }}</div>
              </div>
              <div v-if="m.content" class="msg-content">{{ m.content }}</div>
              <!-- 联网搜索失败提示 -->
              <div v-if="m.webErrors?.length" class="msg-web-error">
                <div class="web-error-title">⚠️ 联网搜索暂不可用</div>
                <div v-for="err in m.webErrors" :key="err.provider" class="web-error-item">
                  <div class="web-error-explanation">{{ err.explanation }}</div>
                  <div class="web-error-detail">
                    {{ providerLabel(err.provider) }} 错误码 {{ err.code }}：{{ err.message }}
                  </div>
                </div>
              </div>
              <!-- 知识库参考文件 -->
              <div v-if="m.references?.length" class="msg-references">
                <div class="ref-title">📎 参考文件</div>
                <div v-for="ref in m.references" :key="ref.doc_id" class="ref-item" @click="downloadReference(ref)">
                  <el-icon><Document /></el-icon>
                  <span class="ref-name">{{ ref.file_name }}</span>
                </div>
              </div>
              <!-- 联网搜索来源 -->
              <div v-if="m.sources?.length" class="msg-sources">
                <div class="ref-title">🔗 联网来源</div>
                <a
                  v-for="(src, i) in m.sources"
                  :key="src.url"
                  :href="src.url"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="ref-item"
                >
                  <span class="src-name">{{ i + 1 }}. {{ src.title }}</span>
                </a>
              </div>
              <el-tag v-if="m.streaming" size="small" type="warning" effect="light" class="msg-flag">生成中…</el-tag>
              <el-tag v-if="m.interrupted" size="small" type="info" effect="plain" class="msg-flag">已中断</el-tag>
            </div>
          </div>
        </div>

        <!-- 提示条 -->
        <div v-if="!configOptions.length" class="chat-tip error">
          暂无可用 AI 配置，请先到「AI 配置」新增并启用配置。
        </div>
        <div v-else-if="!modelOptions.length" class="chat-tip error">
          尚未配置可用模型，请先到「模型配置」新增并启用模型，再进行对话。
        </div>

        <!-- 输入区 -->
        <div class="chat-input">
          <el-input
            v-model="inputText"
            type="textarea"
            :rows="3"
            resize="none"
            :placeholder="inputPlaceholder"
            :disabled="!selectedConfigId || !selectedModelId"
            @keydown.enter.exact.prevent="handleSend"
          />
          <div class="chat-input-actions">
            <span v-if="streaming" class="streaming-tip">
              <el-icon class="is-loading"><Loading /></el-icon>正在生成…
            </span>
            <el-button v-if="streaming" type="warning" :icon="CircleClose" @click="handleStop">中断</el-button>
            <el-button v-else type="primary" :icon="Promotion" :disabled="!canSend" @click="handleSend">
              发送
            </el-button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * AI 对话页（会话记录能力）
 * @description 对话页左侧展示会话列表（会话记录），用户可对会话执行增删改（仅重命名）查；
 * 超级管理员可见所有用户会话并支持按用户筛选（默认仅见自己的）。
 * 会话模式（携带 session_id）对话时消息落库，切换会话可回看历史；未选中会话时发送消息会自动新建会话。
 *
 * @路由  /ai/chat
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { CaretRight, CircleClose, Delete, Document, EditPen, Loading, Plus, Promotion } from '@element-plus/icons-vue'
import { chatConfigApi, type ChatConfigData } from '@/api/ai/chat-config'
import { modelConfigApi, type ModelConfigData } from '@/api/ai/model-config'
import {
  streamChat,
  type ChatReference,
  type ChatSource,
  type ChatWebError,
  type StreamChatMessage,
} from '@/api/ai/chat'
import { chatSessionApi, type ChatMessageData, type ChatSessionData } from '@/api/ai/chat-session'
import { kbApi } from '@/api/ai/kb'
import { WEB_SEARCH_PROVIDERS } from '@/api/ai/web-search-config'
import { userApi } from '@/api/system/user'
import { useUserStore } from '@/stores/modules/user'
import config from '@/config'

const userStore = useUserStore()
/** 超级管理员：可见所有用户会话/配置，下拉与列表展示归属用户（与网关 isSuperAdmin 判定一致） */
const isSuperAdmin = computed(() => userStore.username === config.superAdmin)

/** 模型下拉选中后的 label：超管追加归属用户，便于区分"用的谁的配置" */
const modelOptionLabel = (m: ModelConfigData): string => {
  if (isSuperAdmin.value && m.username) return `${m.name}（@${m.username}）`
  return m.name
}

/** AI 配置下拉选中后的 label：超管追加归属用户，便于区分"用的谁的配置" */
const configOptionLabel = (c: ChatConfigData): string => {
  if (isSuperAdmin.value && c.username) return `${c.name}（@${c.username}）`
  return c.name
}

// ==================== 配置与模型加载 ====================
const configOptions = ref<ChatConfigData[]>([])
const selectedConfigId = ref<number | null>(null)
const modelOptions = ref<ModelConfigData[]>([])
const selectedModelId = ref<number | null>(null)
const configReady = ref(false)

const currentConfig = computed(() => configOptions.value.find((c) => c.id === selectedConfigId.value) ?? null)

/** 加载 AI 配置列表并自动选中默认配置（无默认则取第一个启用项） */
const loadConfigs = async () => {
  configReady.value = false
  try {
    const result = await chatConfigApi.list({ page: 1, pageSize: 100 })
    configOptions.value = result.list
    // 未选中时自动选中默认配置；已选中则保留（用户手动切换后刷新列表不清空选择）
    if (!selectedConfigId.value || !result.list.some((c) => c.id === selectedConfigId.value)) {
      const enabled = result.list.filter((c) => c.status === '0')
      const defaultConfig = enabled.find((c) => c.is_default)
      selectedConfigId.value = defaultConfig?.id ?? enabled[0]?.id ?? result.list[0]?.id ?? null
    }
  } catch {
    configOptions.value = []
  } finally {
    configReady.value = true
  }
}

/** 加载可用模型（本人用户级 + 共享级），自动选中默认模型 */
const loadModels = async () => {
  try {
    const result = await modelConfigApi.list({ page: 1, pageSize: 100, usableOnly: true })
    modelOptions.value = result.list.filter((m) => m.status === '0')
    const defaultModel = modelOptions.value.find((m) => m.is_default)
    selectedModelId.value = defaultModel?.id ?? modelOptions.value[0]?.id ?? null
  } catch {
    modelOptions.value = []
  }
}

// ==================== 会话列表（会话记录） ====================
const sessions = ref<ChatSessionData[]>([])
const activeSessionId = ref<number | null>(null)
const sessionsLoading = ref(false)
/** 超管用户筛选：me-仅看自己 / all-全部用户 / 具体用户 ID */
const filterUserId = ref('me')
const adminUsers = ref<{ id: number; username: string }[]>([])

/** 加载会话列表（普通用户仅本人；超管按筛选条件） */
const loadSessions = async () => {
  sessionsLoading.value = true
  try {
    const params: { page: number; pageSize: number; userId?: string } = { page: 1, pageSize: 100 }
    // 超管：仅看自己时显式传本人 ID（否则管理员身份默认返回全部会话）；指定用户时传其 ID；全部用户不传
    if (isSuperAdmin.value) {
      if (filterUserId.value === 'me') {
        params.userId = String(userStore.userInfo?.id ?? '')
      } else if (filterUserId.value !== 'all') {
        params.userId = filterUserId.value
      }
    }
    const result = await chatSessionApi.list(params)
    sessions.value = result.list
  } catch {
    sessions.value = []
  } finally {
    sessionsLoading.value = false
  }
}

/** 加载超管筛选用用户列表（用户管理接口） */
const loadAdminUsers = async () => {
  if (!isSuperAdmin.value) return
  try {
    const result = await userApi.getUserList({ page: 1, pageSize: 100 })
    adminUsers.value = result.list.map((u) => ({ id: u.id, username: u.username }))
  } catch {
    adminUsers.value = []
  }
}

/** 超管切换筛选用户：切换后重新加载会话列表（当前会话若不再可见则清空消息） */
const handleUserFilterChange = async () => {
  await loadSessions()
  if (!sessions.value.some((s) => s.id === activeSessionId.value)) {
    activeSessionId.value = null
    messages.value = []
  } else {
    const current = sessions.value.find((s) => s.id === activeSessionId.value)
    if (current) await handleSelectSession(current)
  }
  // 切回本人视角且无任何会话时，自动补一个空白会话（优化体验）
  await ensureBlankSession()
}

/** 会话时间展示（MM-DD HH:mm） */
const formatSessionTime = (t: string): string => {
  const d = new Date(t)
  if (Number.isNaN(d.getTime())) return ''
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

/** 新建会话（携带当前选中配置/模型，进入后可立即对话） */
const handleNewSession = async () => {
  if (streaming.value) {
    ElMessage.warning('请先结束当前对话')
    return
  }
  try {
    const session = await chatSessionApi.create({
      chat_config_id: selectedConfigId.value ?? undefined,
      model_config_id: selectedModelId.value ?? undefined,
    })
    activeSessionId.value = session.id
    messages.value = []
    await loadSessions()
    scrollToBottom()
  } catch {
    ElMessage.error('新建会话失败')
  }
}

/**
 * 无会话兜底：本人视角下没有任何会话时，自动创建一个空白会话并选中。
 * @description 后端 create 接口幂等（单个用户最多保留一个空白会话），
 * 重复点击「新建会话」只会复用已有空白会话，不会产生多个空会话。
 * 仅本人视角触发（超管查看他人/全部用户时不自动创建，避免误建他人数据）。
 */
const ensureBlankSession = async () => {
  if (streaming.value) return
  // 仅本人视角：普通用户，或超管筛选"仅看自己"
  if (isSuperAdmin.value && filterUserId.value !== 'me') return
  if (sessions.value.length > 0) return
  try {
    const session = await chatSessionApi.create({
      chat_config_id: selectedConfigId.value ?? undefined,
      model_config_id: selectedModelId.value ?? undefined,
    })
    activeSessionId.value = session.id
    messages.value = []
    await loadSessions()
    scrollToBottom()
  } catch {
    // 自动创建失败不阻塞页面，用户仍可手动点击「新建会话」
  }
}

/** 会话消息历史 → 对话区消息项（meta 还原思考/引用/来源/联网失败） */
const toMessageItems = (msgs: ChatMessageData[]): ChatMessageItem[] =>
  msgs.map((m) => ({
    role: m.role === 'user' ? 'user' : 'assistant',
    content: m.content,
    thinking: (m.meta?.thinking as string) ?? undefined,
    references: (m.meta?.references as ChatReference[]) ?? undefined,
    sources: (m.meta?.sources as ChatSource[]) ?? undefined,
    webErrors: (m.meta?.web_errors as ChatWebError[]) ?? undefined,
  }))

/** 切换会话：加载消息历史并回填配置/模型选择 */
const handleSelectSession = async (s: ChatSessionData) => {
  if (streaming.value) {
    ElMessage.warning('请先结束当前对话')
    return
  }
  try {
    const detail = await chatSessionApi.detail(s.id)
    messages.value = toMessageItems(detail.messages)
    activeSessionId.value = s.id
    // 会话关联的配置/模型回填到下拉（存在则选中，便于上下文一致）
    if (detail.chat_config_id) selectedConfigId.value = detail.chat_config_id
    if (detail.model_config_id) selectedModelId.value = detail.model_config_id
    scrollToBottom()
  } catch {
    ElMessage.error('加载会话失败')
  }
}

/** 重命名会话（仅本人可操作） */
const handleRename = async (s: ChatSessionData) => {
  try {
    const { value } = await ElMessageBox.prompt('请输入新的会话标题', '重命名会话', {
      inputValue: s.title,
      inputValidator: (v: string) => (v?.trim() ? true : '标题不能为空'),
      confirmButtonText: '保存',
      cancelButtonText: '取消',
    })
    const updated = await chatSessionApi.rename(s.id, value.trim())
    s.title = updated.title
  } catch {
    /* 取消重命名 */
  }
}

/** 删除会话（仅本人可操作；删除当前会话后清空消息区） */
const handleDelete = async (s: ChatSessionData) => {
  try {
    await ElMessageBox.confirm(`确认删除会话「${s.title}」？删除后其消息历史将不可恢复。`, '删除会话', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  try {
    await chatSessionApi.remove(s.id)
    ElMessage.success('会话已删除')
    if (activeSessionId.value === s.id) {
      activeSessionId.value = null
      messages.value = []
    }
    await loadSessions()
    // 本人会话删空后自动补一个空白会话（保持"始终有可对话的会话"体验）
    await ensureBlankSession()
  } catch {
    ElMessage.error('删除会话失败')
  }
}

onMounted(async () => {
  loadConfigs()
  loadModels()
  await loadSessions()
  loadAdminUsers()
  // 无会话时自动创建一个空白会话，进入页面即可直接对话
  await ensureBlankSession()
})

// ==================== 对话 ====================
interface ChatMessageItem {
  role: 'user' | 'assistant'
  content: string
  streaming?: boolean
  interrupted?: boolean
  status?: string
  thinking?: string
  thinkingOpen?: boolean
  references?: ChatReference[]
  sources?: ChatSource[]
  webErrors?: ChatWebError[]
}

const messages = ref<ChatMessageItem[]>([])
const inputText = ref('')
const streaming = ref(false)
const messageListRef = ref<HTMLElement>()
let controller: AbortController | null = null

const canSend = computed(
  () => !!inputText.value.trim() && !!selectedModelId.value && !!selectedConfigId.value && !streaming.value,
)

const emptyDescription = computed(() => {
  // 无活动会话时引导新建会话
  if (!activeSessionId.value) return '点击左侧「新建会话」开始对话'
  const greeting = currentConfig.value?.greeting?.trim()
  if (greeting) return greeting
  const prompt = currentConfig.value?.system_prompt?.trim()
  if (prompt) return prompt
  return '输入问题开始对话'
})

const inputPlaceholder = computed(() => {
  if (!selectedConfigId.value) return '请先选择 AI 配置'
  if (!selectedModelId.value) return '请先选择模型'
  return '输入问题，Enter 发送（Shift+Enter 换行）'
})

const scrollToBottom = () => {
  requestAnimationFrame(() => {
    const el = messageListRef.value
    if (el) el.scrollTop = el.scrollHeight
  })
}

/** 展开/折叠思考内容 */
const toggleThinking = (m: ChatMessageItem) => {
  m.thinkingOpen = !m.thinkingOpen
}

const providerLabel = (provider: string) =>
  WEB_SEARCH_PROVIDERS.find((p) => p.value === provider)?.label ?? provider

/** 按记忆轮数裁剪历史（0 表示仅当前问题） */
const buildSendMessages = (): StreamChatMessage[] => {
  const msgs = messages.value.map((m) => ({ role: m.role, content: m.content }))
  const rounds = currentConfig.value?.memory_rounds ?? 10
  if (rounds <= 0) return msgs.slice(-1)
  return msgs.slice(-rounds * 2)
}

const handleSend = async () => {
  const text = inputText.value.trim()
  if (!text || streaming.value) return
  if (!selectedModelId.value) {
    ElMessage.warning('请先选择模型')
    return
  }
  if (!selectedConfigId.value) {
    ElMessage.warning('请先选择 AI 配置')
    return
  }
  const config = currentConfig.value
  if (!config) return

  // 会话模式：无活动会话时先新建（携带当前配置/模型），之后消息落库到该会话
  if (!activeSessionId.value) {
    try {
      const session = await chatSessionApi.create({
        chat_config_id: selectedConfigId.value,
        model_config_id: selectedModelId.value,
      })
      activeSessionId.value = session.id
    } catch {
      ElMessage.error('新建会话失败，无法保存对话记录')
      return
    }
  }

  messages.value.push({ role: 'user', content: text })
  inputText.value = ''
  const sendMessages = buildSendMessages()
  const assistantMsg = reactive<ChatMessageItem>({ role: 'assistant', content: '', streaming: true })
  messages.value.push(assistantMsg)
  streaming.value = true
  scrollToBottom()

  controller = new AbortController()
  try {
    await streamChat(
      {
        model_config_id: selectedModelId.value,
        system_prompt: config.system_prompt,
        kb_ids: config.kb_ids,
        temperature: config.temperature,
        max_tokens: config.max_tokens,
        chat_config_id: config.id,
        session_id: activeSessionId.value ?? undefined,
        messages: sendMessages,
      },
      (evt) => {
        if (evt.status) assistantMsg.status = evt.status
        if (evt.content) {
          assistantMsg.content += evt.content
          assistantMsg.status = undefined
        }
        if (evt.thinking) assistantMsg.thinking = (assistantMsg.thinking ?? '') + evt.thinking
        if (evt.references) assistantMsg.references = evt.references
        if (evt.sources) assistantMsg.sources = evt.sources
        if (evt.web_errors) assistantMsg.webErrors = evt.web_errors
        if (evt.error) assistantMsg.content += `\n\n[${evt.error}]`
        scrollToBottom()
      },
      controller.signal,
    )
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      assistantMsg.interrupted = true
    } else {
      assistantMsg.content += `\n\n[${err instanceof Error ? err.message : '对话失败'}]`
    }
  } finally {
    assistantMsg.streaming = false
    streaming.value = false
    controller = null
    // 刷新会话列表：标题自动生成/消息计数/最后消息时间随落库变化
    loadSessions()
    scrollToBottom()
  }
}

/** 中断对话 */
const handleStop = () => {
  controller?.abort()
}

/** 下载知识库参考文件 */
const downloadReference = async (ref: ChatReference) => {
  try {
    const res = await kbApi.downloadDocument(ref.doc_id)
    const blob = new Blob([res])
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = ref.file_name || `文档_${ref.doc_id}`
    link.click()
    URL.revokeObjectURL(url)
  } catch {
    ElMessage.error('参考文件下载失败')
  }
}
</script>

<style lang="scss" scoped>
.chat-container {
  display: flex;
  /* 导航栏 50 + 标签栏 34 + 内容区上下留白 32，与 AI 配置编辑页保持一致 */
  height: calc(100vh - 84px - 32px);
  background: #fff;
  border-radius: var(--el-border-radius-base);
  box-shadow: var(--el-box-shadow-lighter);
  overflow: hidden;
}

.chat-body {
  display: flex;
  flex: 1;
  min-height: 0;
}

// ==================== 左侧会话列表 ====================
.chat-sidebar {
  display: flex;
  flex-direction: column;
  width: 260px;
  flex-shrink: 0;
  border-right: 1px solid var(--el-border-color-lighter);
  background: var(--el-fill-color-blank);
}

.sidebar-header {
  padding: 12px;
  border-bottom: 1px solid var(--el-border-color-lighter);

  .el-button {
    width: 100%;
  }
}

.sidebar-user-filter {
  padding: 8px 12px 0;

  .el-select {
    width: 100%;
  }
}

.sidebar-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 8px;
}

.session-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  margin-bottom: 4px;
  border-radius: 8px;
  cursor: pointer;
  transition: background-color 0.2s;

  &:hover {
    background: var(--el-fill-color-light);

    .session-actions {
      opacity: 1;
    }
  }

  &.active {
    background: var(--el-color-primary-light-9);
  }
}

.session-main {
  flex: 1;
  min-width: 0;
}

.session-title {
  font-size: 13px;
  color: var(--el-text-color-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.session-meta {
  margin-top: 2px;
  font-size: 11px;
  color: var(--el-text-color-secondary);
  display: flex;
  align-items: center;
  gap: 6px;

  .session-owner {
    color: var(--el-color-primary);
  }
}

.session-actions {
  display: flex;
  align-items: center;
  gap: 4px;
  opacity: 0;
  transition: opacity 0.2s;
  flex-shrink: 0;

  .action-icon {
    font-size: 14px;
    color: var(--el-text-color-secondary);
    cursor: pointer;

    &:hover {
      color: var(--el-color-primary);
    }

    &.danger:hover {
      color: var(--el-color-danger);
    }
  }
}

// ==================== 右侧对话区 ====================
.chat-main {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
}

.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border-bottom: 1px solid var(--el-border-color-lighter);

  .chat-title {
    font-size: 14px;
    font-weight: 600;
    color: var(--el-text-color-primary);
  }

  .chat-tools {
    display: flex;
    gap: 8px;
    align-items: center;
  }
}

.config-opt-name {
  margin-right: 6px;
}

.config-opt-tag {
  vertical-align: middle;
}

.model-opt-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.model-opt-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.model-opt-owner {
  flex-shrink: 0;
}

.chat-messages {
  flex: 1;
  min-height: 0;
  padding: 16px;
  overflow-y: auto;
  background: var(--el-bg-color);
}

.msg-row {
  display: flex;
  margin-bottom: 14px;

  &.user {
    justify-content: flex-end;

    .msg-bubble {
      background: var(--el-color-primary);
      color: #fff;
      border-radius: 10px 10px 2px 10px;
    }
  }

  &.assistant {
    justify-content: flex-start;

    .msg-bubble {
      background: var(--el-fill-color-light);
      color: var(--el-text-color-primary);
      border-radius: 10px 10px 10px 2px;
    }
  }
}

.msg-bubble {
  position: relative;
  max-width: 76%;
  padding: 10px 14px;
  font-size: 13px;
  line-height: 1.6;
  word-break: break-word;
  white-space: pre-wrap;
}

.msg-status {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 8px;
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.msg-thinking {
  margin-bottom: 8px;
  padding: 6px 10px;
  border-radius: 6px;
  background: var(--el-fill-color-light);

  .thinking-header {
    display: flex;
    align-items: center;
    gap: 4px;
    font-size: 12px;
    color: var(--el-text-color-secondary);
    cursor: pointer;
    user-select: none;

    .thinking-arrow {
      transition: transform 0.2s;

      &.expanded {
        transform: rotate(90deg);
      }
    }

    .thinking-toggle {
      margin-left: auto;
      color: var(--el-color-primary);
    }
  }

  .thinking-body {
    margin-top: 6px;
    max-height: 220px;
    overflow-y: auto;
    padding-top: 6px;
    border-top: 1px dashed var(--el-border-color);
    font-size: 12px;
    line-height: 1.6;
    color: var(--el-text-color-secondary);
    white-space: pre-wrap;
    word-break: break-word;
  }
}

.msg-web-error {
  margin-top: 8px;
  padding: 6px 10px;
  border: 1px solid var(--el-color-warning-light-5);
  border-radius: 6px;
  background: var(--el-color-warning-light-9);

  .web-error-title {
    font-size: 12px;
    font-weight: 600;
    color: var(--el-color-warning);
  }

  .web-error-item {
    margin-top: 6px;

    & + .web-error-item {
      border-top: 1px dashed var(--el-color-warning-light-5);
      padding-top: 6px;
    }
  }

  .web-error-explanation {
    font-size: 12px;
    line-height: 1.5;
    color: var(--el-text-color-primary);
  }

  .web-error-detail {
    margin-top: 2px;
    font-size: 11px;
    color: var(--el-text-color-secondary);
    word-break: break-all;
  }
}

.msg-references,
.msg-sources {
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px dashed var(--el-border-color);

  .ref-title {
    font-size: 12px;
    color: var(--el-text-color-secondary);
    margin-bottom: 4px;
  }

  .ref-item {
    display: flex;
    align-items: center;
    gap: 4px;
    font-size: 12px;
    color: var(--el-color-primary);
    cursor: pointer;
    padding: 2px 0;
    line-height: 1.4;

    &:hover {
      text-decoration: underline;
    }
  }
}

.msg-flag {
  position: absolute;
  top: -22px;
  right: 0;
}

.chat-tip {
  padding: 8px 16px;
  font-size: 12px;

  &.error {
    color: var(--el-color-danger);
    background: var(--el-color-danger-light-9);
  }
}

.chat-input {
  padding: 12px 16px 16px;
  border-top: 1px solid var(--el-border-color-lighter);
}

.chat-input-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 8px;

  .streaming-tip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 12px;
    color: var(--el-color-warning);
  }
}
</style>
