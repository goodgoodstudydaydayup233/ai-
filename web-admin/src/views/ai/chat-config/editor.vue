<template>
  <div class="editor-container">
    <!-- 顶部操作条 -->
    <div class="editor-header">
      <el-button :icon="ArrowLeft" text @click="handleBack">返回列表</el-button>
      <span class="editor-title">{{ isEdit ? '编辑 AI 配置' : '新增 AI 配置' }}</span>
      <span v-if="savedId" class="saved-tip">已保存（ID: {{ savedId }}）</span>
      <div class="header-actions">
        <el-button :loading="saving" type="primary" v-permissions="isEdit ? 'ai:chat:edit' : 'ai:chat:add'" @click="handleSave">
          <el-icon class="mr-1"><Check /></el-icon>保存配置
        </el-button>
      </div>
    </div>

    <div class="editor-body">
      <!-- 左栏：对话预览 -->
      <div class="chat-pane">
        <div class="chat-header">
          <span class="chat-title">对话预览</span>
          <div class="chat-tools">
            <el-select
              v-model="selectedModelId"
              placeholder="选择模型"
              style="width: 220px"
              :disabled="!modelOptions.length"
            >
              <el-option v-for="m in modelOptions" :key="m.id" :label="m.name" :value="m.id">
                <span class="model-opt-name">{{ m.name }}</span>
                <el-tag v-if="m.support_image" size="small" type="success" effect="plain" class="model-opt-tag">
                  图片
                </el-tag>
              </el-option>
            </el-select>
            <!-- 模型能力提示：当前模型支持图片输入时提示可上传图片（多模态适配） -->
            <el-tag v-if="currentModelSupportImage" size="small" type="success" effect="light" class="capability-tag">
              <el-icon class="capability-icon"><Picture /></el-icon>支持图片输入
            </el-tag>
            <el-tooltip content="撤回上一轮" placement="top">
              <el-button :icon="RefreshLeft" circle :disabled="streaming || !messages.length" @click="handleUndo" />
            </el-tooltip>
            <el-tooltip content="清空会话" placement="top">
              <el-button :icon="Delete" circle :disabled="!messages.length" @click="handleClear" />
            </el-tooltip>
          </div>
        </div>

        <div ref="messageListRef" class="chat-messages">
          <el-empty
            v-if="!messages.length"
            description="输入问题开始预览对话，人设与知识库配置实时生效"
            :image-size="80"
          />
          <div v-for="(m, idx) in messages" :key="idx" class="msg-row" :class="m.role">
            <div class="msg-bubble">
              <!-- 处理阶段状态（正文开始后自动消失） -->
              <div v-if="m.streaming && m.status" class="msg-status">
                <el-icon class="is-loading"><Loading /></el-icon>
                <span>{{ m.status }}</span>
              </div>
              <!-- 思考内容（AI 配置开启"返回思考内容"且模型返回时展示，默认折叠） -->
              <div v-if="m.thinking" class="msg-thinking">
                <div class="thinking-header" @click="toggleThinking(m)">
                  <el-icon class="thinking-arrow" :class="{ expanded: m.thinkingOpen }"><CaretRight /></el-icon>
                  <span>思考过程</span>
                  <span class="thinking-toggle">{{ m.thinkingOpen ? '收起' : '展开' }}</span>
                </div>
                <div v-show="m.thinkingOpen" class="thinking-body">{{ m.thinking }}</div>
              </div>
              <div v-if="msgText(m)" class="msg-content">{{ msgText(m) }}</div>
              <!-- 用户消息中的图片（多模态内容块渲染） -->
              <div v-if="msgImages(m).length" class="msg-images">
                <img v-for="(url, i) in msgImages(m)" :key="i" :src="url" class="msg-img" alt="图片" />
              </div>
              <!-- 联网搜索失败提示（AI 配置开启"返回联网搜索失败"且部分/全部服务商失败时展示） -->
              <div v-if="m.webErrors?.length" class="msg-web-error">
                <div class="web-error-title">⚠️ 联网搜索暂不可用</div>
                <div v-for="err in m.webErrors" :key="err.provider" class="web-error-item">
                  <div class="web-error-explanation">{{ err.explanation }}</div>
                  <div class="web-error-detail">
                    {{ providerLabel(err.provider) }} 错误码 {{ err.code }}：{{ err.message }}
                  </div>
                </div>
              </div>
              <!-- 知识库参考文件（AI 配置开启"返回参考文件"时展示） -->
              <div v-if="m.references?.length" class="msg-references">
                <div class="ref-title">📎 参考文件</div>
                <div v-for="ref in m.references" :key="ref.doc_id" class="ref-item" @click="downloadReference(ref)">
                  <el-icon><Document /></el-icon>
                  <span class="ref-name">{{ ref.file_name }}</span>
                </div>
              </div>
              <!-- 联网搜索来源（AI 配置开启"联网搜索"时展示，点击跳转） -->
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
              <!-- 状态角标：悬浮于气泡顶部外侧，不占消息高度 -->
              <el-tag v-if="m.streaming" size="small" type="warning" effect="light" class="msg-flag">生成中…</el-tag>
              <el-tag v-if="m.interrupted" size="small" type="info" effect="plain" class="msg-flag">已中断</el-tag>
              <!-- 复制按钮：悬浮于气泡外侧，hover 消息行时淡入 -->
              <el-button
                v-if="msgText(m) && !m.streaming"
                link
                type="primary"
                size="small"
                class="msg-copy"
                @click.stop="copyText(msgText(m))"
              >
                <el-icon><CopyDocument /></el-icon>复制
              </el-button>
            </div>
          </div>
        </div>

        <!-- 无模型提示 -->
        <div v-if="!modelOptions.length" class="chat-tip error">
          尚未配置可用模型，请先在「模型配置」中新增并启用模型，再进行对话预览。
        </div>

        <div class="chat-input">
          <!-- 已选图片预览（多模态模型支持图片输入，可多选，逐个删除） -->
          <div v-if="pendingImages.length" class="img-preview-list">
            <div v-for="img in pendingImages" :key="img.id" class="img-preview-item">
              <img :src="img.url" class="img-preview-thumb" alt="预览" />
              <el-icon class="img-preview-remove" @click="removeImage(img.id)"><CircleClose /></el-icon>
            </div>
          </div>
          <el-input
            v-model="inputText"
            type="textarea"
            :rows="3"
            resize="none"
            :placeholder="inputPlaceholder"
            :disabled="!modelOptions.length"
            @keydown.enter.exact.prevent="handleSend"
          />
          <div class="chat-input-actions">
            <span class="img-toolbar">
              <input
                ref="imageInputRef"
                type="file"
                accept="image/*"
                multiple
                hidden
                @change="onImageChange"
              />
              <el-tooltip
                :content="currentModelSupportImage ? '上传图片（最多 ' + MAX_IMAGE_COUNT + ' 张）' : '当前模型不支持图片输入，请选择支持图片的模型'"
                placement="top"
              >
                <el-button
                  :icon="Picture"
                  text
                  :disabled="!currentModelSupportImage || !pendingImagesCanAdd"
                  @click="triggerImagePick"
                >
                  图片
                </el-button>
              </el-tooltip>
            </span>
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

      <!-- 右栏：配置表单 -->
      <div class="config-pane">
        <el-scrollbar class="config-scroll">
          <el-form ref="formRef" :model="form" :rules="formRules" label-width="120px" class="config-form">
            <el-divider content-position="left">基础信息</el-divider>
            <el-form-item label="名称" prop="name">
              <el-input v-model="form.name" placeholder="如：客服小助手" maxlength="100" />
            </el-form-item>
            <el-form-item label="人设" prop="system_prompt">
              <el-input
                v-model="form.system_prompt"
                type="textarea"
                :rows="6"
                placeholder="定义 AI 的角色与行为，如：你是专业的客服，请用简体中文友好地回答用户问题。"
                maxlength="20000"
                show-word-limit
              />
            </el-form-item>
            <el-form-item label="记忆上下文轮数" prop="memory_rounds">
              <el-input-number v-model="form.memory_rounds" :min="0" :max="50" />
              <span class="form-tip-inline">对话保留最近 N 轮，0 表示不记忆</span>
            </el-form-item>
            <el-form-item label="关联知识库" prop="kb_ids">
              <el-select
                v-model="form.kb_ids"
                multiple
                filterable
                clearable
                placeholder="选择知识库（对话时自动检索）"
                style="width: 100%"
              >
                <el-option v-for="kb in kbOptions" :key="kb.id" :label="kb.name" :value="kb.id" />
              </el-select>
              <div class="form-tip">对话时会基于所选知识库检索，回答优先引用资料</div>
            </el-form-item>

            <el-divider content-position="left">对话能力</el-divider>
            <el-form-item label="长期记忆" prop="has_long_memory">
              <el-radio-group v-model="form.has_long_memory">
                <el-radio :value="true">启用</el-radio>
                <el-radio :value="false">停用</el-radio>
              </el-radio-group>
              <div class="form-tip">启用后：对话结束后异步抽取用户必要信息存入记忆库，下次对话自动召回；可在「长期记忆」页面查看与维护</div>
            </el-form-item>
            <el-form-item v-if="form.has_long_memory" label="抽取频率" prop="memory_extract_interval">
              <el-input-number v-model="form.memory_extract_interval" :min="1" :max="100" />
              <span class="form-tip-inline">每 N 轮对话抽取一次</span>
            </el-form-item>
            <el-form-item v-if="form.has_long_memory" label="按用户隔离" prop="memory_isolated">
              <el-radio-group v-model="form.memory_isolated">
                <el-radio :value="true">隔离</el-radio>
                <el-radio :value="false">共享</el-radio>
              </el-radio-group>
              <div class="form-tip">隔离：每位用户的记忆相互独立；共享：使用同一配置的所有用户共享记忆</div>
            </el-form-item>
            <el-form-item v-if="form.has_long_memory" label="保存时间" prop="memory_retention_days">
              <el-input-number v-model="form.memory_retention_days" :min="0" :max="3650" />
              <span class="form-tip-inline">记忆保留天数，超过自动清理；0=永久保留</span>
            </el-form-item>
            <el-form-item v-if="form.has_long_memory" label="记忆向量库" prop="memory_vector_backend">
              <div style="width: 100%">
                <el-radio-group v-model="form.memory_vector_backend" :disabled="isEdit || backendLoading">
                  <el-tooltip
                    v-for="opt in backendOptions"
                    :key="opt.value"
                    :content="opt.available ? `${opt.label} 向量库可用` : opt.reason || `${opt.label} 不可用`"
                    placement="top"
                    :show-after="200"
                  >
                    <el-radio :value="opt.value" :disabled="!opt.available">
                      {{ opt.label }}
                    </el-radio>
                  </el-tooltip>
                </el-radio-group>
                <div class="form-tip">
                  <template v-if="backendLoading">正在探测向量库可用性…</template>
                  <template v-else-if="isEdit">
                    当前长期记忆存储于 {{ backendLabel(form.memory_vector_backend) }}，创建后不可更改
                  </template>
                  <template v-else-if="!form.memory_vector_backend">未选择将使用自动模式（自动选择可达的向量库）</template>
                  <template v-else>该配置的长期记忆向量将存储于 {{ backendLabel(form.memory_vector_backend) }}，创建后不可更改</template>
                </div>
              </div>
            </el-form-item>

            <el-divider content-position="left">检索配置</el-divider>
            <el-form-item label="知识库检索条数" prop="kb_top_k">
              <el-input-number v-model="form.kb_top_k" :min="1" :max="50" />
              <span class="form-tip-inline">关联知识库时每次检索返回条数</span>
            </el-form-item>
            <el-form-item label="语义扩充" prop="kb_expansion">
              <el-radio-group v-model="form.kb_expansion">
                <el-radio :value="true">开启</el-radio>
                <el-radio :value="false">关闭</el-radio>
              </el-radio-group>
              <div class="form-tip">开启后由模型生成多个相关查询分别检索并合并，提升召回效果（每轮多一次模型调用）</div>
            </el-form-item>
            <el-form-item v-if="form.kb_expansion" label="扩充次数" prop="kb_expansion_times">
              <el-input-number v-model="form.kb_expansion_times" :min="1" :max="10" />
              <span class="form-tip-inline">生成几个相关查询</span>
            </el-form-item>
            <el-form-item label="返回参考文件" prop="kb_citations">
              <el-radio-group v-model="form.kb_citations">
                <el-radio :value="true">是</el-radio>
                <el-radio :value="false">否</el-radio>
              </el-radio-group>
              <div class="form-tip">开启后回答时返回命中的知识库文档，对话中展示可下载引用</div>
            </el-form-item>
            <template v-if="form.has_long_memory">
              <el-form-item label="记忆召回条数" prop="memory_top_k">
                <el-input-number v-model="form.memory_top_k" :min="1" :max="50" />
                <span class="form-tip-inline">对话时召回的长期记忆条数</span>
              </el-form-item>
              <el-form-item label="记忆语义扩充" prop="memory_expansion">
                <el-radio-group v-model="form.memory_expansion">
                  <el-radio :value="true">开启</el-radio>
                  <el-radio :value="false">关闭</el-radio>
                </el-radio-group>
              </el-form-item>
              <el-form-item v-if="form.memory_expansion" label="扩充次数" prop="memory_expansion_times">
                <el-input-number v-model="form.memory_expansion_times" :min="1" :max="10" />
              </el-form-item>
            </template>
            <el-form-item label="联网搜索" prop="web_search">
              <el-radio-group v-model="form.web_search">
                <el-radio :value="true">启用</el-radio>
                <el-radio :value="false">停用</el-radio>
              </el-radio-group>
              <div class="form-tip">启用后对话前实时检索网页补充时效性信息；需先在「联网搜索配置」中添加并启用搜索配置</div>
            </el-form-item>
            <template v-if="form.web_search">
              <!-- 联网搜索返回条数：不设置（null）时跟随"联网搜索配置"中各服务商配置的条数 -->
              <el-form-item label="搜索条数" prop="web_top_k">
                <el-select
                  v-model="form.web_top_k"
                  clearable
                  placeholder="不设置（跟随搜索配置）"
                  style="width: 220px"
                >
                  <el-option v-for="n in 10" :key="n" :label="`返回 ${n} 条`" :value="n" />
                </el-select>
                <span class="form-tip-inline">不设置时取「联网搜索配置」中各服务商设置的条数</span>
              </el-form-item>
              <!-- 联网搜索服务商选择：仅展示当前已配置且启用的项（自己的/共享的博查、Tavily），
                   不选择则走默认逻辑（全部启用服务商，用户级优先、无则按偏好回退共享级） -->
              <el-form-item label="搜索服务商" prop="web_providers">
                <el-select
                  v-model="form.web_providers"
                  multiple
                  collapse-tags
                  placeholder="不选择（全部启用服务商）"
                  style="width: 100%"
                >
                  <el-option v-for="opt in providerOptions" :key="opt.key" :label="opt.label" :value="opt.key" />
                </el-select>
                <div class="form-tip">
                  <template v-if="providerOptions.length">
                    仅显示已配置的服务商；可多选。不选择时按默认逻辑自动使用已启用服务商（用户级优先，未配置回退共享级）
                  </template>
                  <template v-else>
                    尚未配置任何联网搜索服务商，请先到「联网搜索配置」添加并启用（博查 / Tavily 均可）
                  </template>
                </div>
              </el-form-item>
              <el-form-item label="返回联网链接" prop="web_citations">
                <el-radio-group v-model="form.web_citations">
                  <el-radio :value="true">是</el-radio>
                  <el-radio :value="false">否</el-radio>
                </el-radio-group>
                <div class="form-tip">开启后在回答气泡下方展示联网搜索的来源链接；关闭则仅用于辅助回答、不展示来源</div>
              </el-form-item>
              <el-form-item label="返回联网失败" prop="web_error_feedback">
                <el-radio-group v-model="form.web_error_feedback">
                  <el-radio :value="true">是</el-radio>
                  <el-radio :value="false">否</el-radio>
                </el-radio-group>
                <div class="form-tip">联网搜索失败（如余额不足 403）时在气泡内提示错误原因与处理建议；默认不返回以免打扰</div>
              </el-form-item>
            </template>
            <el-form-item label="返回思考内容" prop="show_thinking">
              <el-radio-group v-model="form.show_thinking">
                <el-radio :value="true">是</el-radio>
                <el-radio :value="false">否</el-radio>
              </el-radio-group>
              <div class="form-tip">开启后展示模型思考过程（仅 reasoning 类模型如 DeepSeek-R1 支持）；思考内容默认折叠显示</div>
            </el-form-item>

            <el-form-item label="开场白" prop="greeting">
              <el-input
                v-model="form.greeting"
                type="textarea"
                :rows="2"
                placeholder="AI 开始对话时的问候语（可选）"
                maxlength="500"
              />
            </el-form-item>
            <el-form-item label="温度" prop="temperature">
              <el-slider v-model="form.temperature" :min="0" :max="2" :step="0.1" show-input style="width: 300px" />
              <span class="form-tip-inline">越高越随机</span>
            </el-form-item>
            <el-form-item label="最大输出 Tokens" prop="max_tokens">
              <el-input-number v-model="form.max_tokens" :min="1" :max="8192" :step="256" />
            </el-form-item>

            <el-divider content-position="left">其他</el-divider>
            <el-form-item label="设为默认" prop="is_default">
              <el-radio-group v-model="form.is_default">
                <el-radio :value="true">是</el-radio>
                <el-radio :value="false">否</el-radio>
              </el-radio-group>
            </el-form-item>
            <el-form-item label="状态" prop="status">
              <el-radio-group v-model="form.status">
                <el-radio value="0">启用</el-radio>
                <el-radio value="1">停用</el-radio>
              </el-radio-group>
            </el-form-item>
            <el-form-item label="备注" prop="remark">
              <el-input v-model="form.remark" type="textarea" :rows="2" maxlength="500" />
            </el-form-item>
          </el-form>
        </el-scrollbar>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * AI 配置编辑 + 对话预览页
 * @description 独立页面（非弹窗）：左侧对话预览，右侧配置表单，边配边聊。
 * 支持基础对话能力：流式输出、中断对话、撤回上一轮、复制消息、清空会话。
 * 对话参数（人设/关联知识库/温度/最大Tokens）取表单实时值，经 Node 网关透传 Python。
 *
 * @路由  /ai/chat-config?mode=add 新增；/ai/chat-config?mode=edit&id=xx 编辑
 */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import {
  ArrowLeft,
  CaretRight,
  Check,
  CircleClose,
  CopyDocument,
  Delete,
  Document,
  Loading,
  Picture,
  Promotion,
  RefreshLeft,
} from '@element-plus/icons-vue'
import { chatConfigApi, fetchAllKbs, type ChatConfigData, type WebProviderPickData } from '@/api/ai/chat-config'
import { modelConfigApi, type ModelConfigData } from '@/api/ai/model-config'
import { webSearchConfigApi } from '@/api/ai/web-search-config'
import {
  streamChat,
  type ChatContentPart,
  type ChatImagePart,
  type ChatReference,
  type ChatSource,
  type ChatTextPart,
  type ChatWebError,
  type StreamChatMessage,
} from '@/api/ai/chat'
import { kbApi } from '@/api/ai/kb'
import type { KbData } from '@/api/ai/kb'
import { WEB_SEARCH_PROVIDERS } from '@/api/ai/web-search-config'

// ==================== 路由与状态 ====================
const route = useRoute()
const router = useRouter()
const isEdit = computed(() => route.query.mode === 'edit')
const configId = Number(route.query.id ?? 0)

const savedId = ref(isEdit.value ? configId : 0)
const saving = ref(false)
const formRef = ref<FormInstance>()

const form = reactive({
  name: '',
  system_prompt: '',
  memory_rounds: 10,
  kb_ids: [] as number[],
  has_long_memory: false,
  memory_extract_interval: 5,
  memory_isolated: true,
  memory_retention_days: 30,
  memory_vector_backend: '',
  kb_top_k: 3,
  kb_expansion: false,
  kb_expansion_times: 2,
  kb_citations: false,
  memory_top_k: 5,
  memory_expansion: false,
  memory_expansion_times: 2,
  web_search: false,
  /** 联网搜索返回条数（null=未设置，取搜索配置 count） */
  web_top_k: null as number | null,
  /** 联网搜索服务商选择：字符串键 "provider:scope"（如 "bocha:user"），空=默认逻辑 */
  web_providers: [] as string[],
  show_thinking: false,
  web_citations: false,
  web_error_feedback: false,
  greeting: '',
  temperature: 0.7,
  max_tokens: 2048,
  is_default: false,
  status: '0',
  remark: '',
})

const formRules = {
  name: [{ required: true, message: '请输入名称', trigger: 'blur' }],
  system_prompt: [{ required: true, message: '请输入人设', trigger: 'blur' }],
}

// ==================== 数据加载 ====================
const kbOptions = ref<KbData[]>([])
const modelOptions = ref<ModelConfigData[]>([])
const selectedModelId = ref<number | null>(null)

/** 联网搜索服务商可选选项（仅展示已配置且启用的项，来源区分"自己的/共享的"） */
interface WebProviderOption {
  /** 唯一键：provider:scope（如 bocha:user） */
  key: string
  provider: 'bocha' | 'tavily'
  scope: 'user' | 'shared'
  label: string
}

/** 服务商展示名映射（选项文案复用，与联网搜索配置页一致） */
const PROVIDER_LABELS: Record<string, string> = { bocha: '博查 Bocha', tavily: 'Tavily' }

/** 当前用户已配置且启用的联网搜索服务商选项（user=自己的配置 / shared=共享配置） */
const providerOptions = ref<WebProviderOption[]>([])

/** 加载可选服务商：读取当前用户全部搜索配置（用户级+共享级），仅保留启用的作为选项 */
const loadWebProviderOptions = async () => {
  try {
    const configs = await webSearchConfigApi.getCurrent()
    const enabled = configs.filter((c) => c.status === '0')
    providerOptions.value = enabled
      .map((c): WebProviderOption => {
        const provider = (c.provider as 'bocha' | 'tavily') in PROVIDER_LABELS ? (c.provider as 'bocha' | 'tavily') : 'bocha'
        const scope = c.scope === 'shared' ? 'shared' : 'user'
        const origin = scope === 'shared' ? '共享的' : '自己的'
        return {
          key: `${provider}:${scope}`,
          provider,
          scope,
          label: `${origin} ${PROVIDER_LABELS[provider]}`,
        }
      })
      // 同一 (provider, scope) 去重（按配置保留首个即可）
      .filter((opt, idx, arr) => arr.findIndex((o) => o.key === opt.key) === idx)
    // 清理已失效的已选服务商（对应配置被停用/删除后自动移除）
    const validKeys = new Set(providerOptions.value.map((o) => o.key))
    form.web_providers = form.web_providers.filter((k) => validKeys.has(k))
  } catch {
    providerOptions.value = []
  }
}

const loadOptions = async () => {
  try {
    kbOptions.value = await fetchAllKbs()
  } catch {
    kbOptions.value = []
  }
  try {
    // usableOnly=true：只返回当前用户可对话的模型（本人用户级+共享级），
    // 管理员在"全部用户"视角下不会把他人 user-level 模型混入下拉框（选中对话会被后端归属校验拒绝）
    const result = await modelConfigApi.list({ page: 1, pageSize: 100, usableOnly: true })
    modelOptions.value = result.list.filter((m) => m.status === '0')
    const defaultModel = modelOptions.value.find((m) => m.is_default)
    selectedModelId.value = defaultModel?.id ?? modelOptions.value[0]?.id ?? null
  } catch {
    modelOptions.value = []
  }
}

const loadConfig = async () => {
  if (!isEdit.value || !configId) return
  try {
    const data = await chatConfigApi.detail(configId)
    form.name = data.name
    form.system_prompt = data.system_prompt
    form.memory_rounds = data.memory_rounds
    form.kb_ids = [...data.kb_ids]
    form.has_long_memory = data.has_long_memory
    form.memory_extract_interval = data.memory_extract_interval ?? 5
    form.memory_isolated = data.memory_isolated ?? true
    form.memory_retention_days = data.memory_retention_days ?? 30
    form.memory_vector_backend = data.memory_vector_backend ?? ''
    form.kb_top_k = data.kb_top_k ?? 3
    form.kb_expansion = data.kb_expansion ?? false
    form.kb_expansion_times = data.kb_expansion_times ?? 2
    form.kb_citations = data.kb_citations ?? false
    form.memory_top_k = data.memory_top_k ?? 5
    form.memory_expansion = data.memory_expansion ?? false
    form.memory_expansion_times = data.memory_expansion_times ?? 2
    form.web_search = data.web_search ?? false
    form.web_top_k = data.web_top_k ?? null
    form.web_providers = (data.web_providers ?? []).map((p) => `${p.provider}:${p.scope}`)
    form.show_thinking = data.show_thinking ?? false
    form.web_citations = data.web_citations ?? false
    form.web_error_feedback = data.web_error_feedback ?? false
    form.greeting = data.greeting ?? ''
    form.temperature = data.temperature
    form.max_tokens = data.max_tokens
    form.is_default = data.is_default
    form.status = data.status
    form.remark = data.remark ?? ''
  } catch {
    ElMessage.error('配置加载失败')
  }
}

onMounted(async () => {
  loadOptions()
  loadMemoryVectorBackends()
  await loadConfig()
  // 服务商选项需在配置回显完成后加载：据此清理"已停用/删除配置"的已选服务商
  await loadWebProviderOptions()
})

// ==================== 长期记忆向量库后端 ====================
interface BackendOption {
  value: 'milvus' | 'chroma'
  label: string
  available: boolean
  reason: string | null
}

/** 向量库后端展示名（编辑回显 / 提示文案共用） */
const backendLabel = (value?: string): string =>
  value === 'milvus' ? 'Milvus' : value === 'chroma' ? 'Chroma' : '自动'

const backendOptions = ref<BackendOption[]>([])
const backendLoading = ref(false)

/** 探测 Milvus / Chroma 可用性：不可用项禁用并展示原因，默认选中首个可用后端 */
const loadMemoryVectorBackends = async () => {
  backendLoading.value = true
  try {
    const res = await chatConfigApi.getMemoryVectorBackends()
    backendOptions.value = [
      { value: 'milvus', label: 'Milvus', available: res.milvus.available, reason: res.milvus.reason },
      { value: 'chroma', label: 'Chroma', available: res.chroma.available, reason: res.chroma.reason },
    ]
    // 仅在新增态且未手动选择时，默认选中首个可用后端
    if (!isEdit.value && !form.memory_vector_backend) {
      form.memory_vector_backend = backendOptions.value.find((o) => o.available)?.value ?? ''
    }
  } finally {
    backendLoading.value = false
  }
}

// ==================== 保存 ====================
const buildPayload = () => ({
  name: form.name.trim(),
  system_prompt: form.system_prompt.trim(),
  memory_rounds: form.memory_rounds,
  kb_ids: form.kb_ids,
  has_long_memory: form.has_long_memory,
  memory_extract_interval: form.memory_extract_interval,
  memory_isolated: form.memory_isolated,
  memory_retention_days: form.memory_retention_days,
  // 记忆向量库仅创建时携带（创建后不可修改；未选择则走服务端 auto 自动解析）
  memory_vector_backend: !isEdit.value && form.memory_vector_backend ? form.memory_vector_backend : undefined,
  kb_top_k: form.kb_top_k,
  kb_expansion: form.kb_expansion,
  kb_expansion_times: form.kb_expansion_times,
  kb_citations: form.kb_citations,
  memory_top_k: form.memory_top_k,
  memory_expansion: form.memory_expansion,
  memory_expansion_times: form.memory_expansion_times,
  web_search: form.web_search,
  // 联网搜索条数：null 表示不设置（取搜索配置条数）；服务商选择：空数组表示走默认逻辑
  web_top_k: form.web_top_k ?? null,
  web_providers: form.web_providers.map((key): WebProviderPickData => {
    const [provider, scope] = key.split(':')
    return { provider: provider as WebProviderPickData['provider'], scope: scope as WebProviderPickData['scope'] }
  }),
  show_thinking: form.show_thinking,
  web_citations: form.web_citations,
  web_error_feedback: form.web_error_feedback,
  greeting: form.greeting.trim() || undefined,
  temperature: form.temperature,
  max_tokens: form.max_tokens,
  is_default: form.is_default,
  status: form.status,
  remark: form.remark.trim() || undefined,
})

const handleSave = async () => {
  saving.value = true
  try {
    if (savedId.value) {
      const valid = await formRef.value?.validate().catch(() => false)
      if (!valid) {
        ElMessage.warning('请完善必填项（名称、人设）后再保存')
        return
      }
      await chatConfigApi.update(savedId.value, buildPayload())
      ElMessage.success('配置已更新')
    } else {
      const ok = await createConfigAndSetId()
      if (ok) ElMessage.success('配置已创建，可继续预览对话')
    }
  } finally {
    saving.value = false
  }
}

/**
 * 新增配置：校验必填项并创建，成功则写入 savedId 并更新 URL 为编辑态（不重载页面）。
 * 校验失败时给出明确提示，避免此前"静默不保存"导致对话时配置能力（联网/记忆/知识库）不生效。
 * @returns 是否保存成功
 */
const createConfigAndSetId = async (): Promise<boolean> => {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) {
    ElMessage.warning('请完善必填项（名称、人设）后再保存，否则联网搜索/记忆/知识库不会生效')
    return false
  }
  const data = await chatConfigApi.create(buildPayload())
  savedId.value = data.id
  router.replace({ path: '/ai/chat-config', query: { mode: 'edit', id: data.id } })
  return true
}

const handleBack = () => {
  router.push({ path: '/ai/chat-config' })
}

// ==================== 对话 ====================
/** 单张待发送图片（url 为 base64 data URI，直接随消息发送） */
interface PendingImage {
  id: number
  url: string
}

interface ChatMessageItem {
  role: 'user' | 'assistant'
  /** 纯文本或多模态内容数组（OpenAI 格式，含图片块） */
  content: string | ChatContentPart[]
  streaming?: boolean
  interrupted?: boolean
  /** 当前处理阶段状态（如"正在检索知识库…""正在整合资料生成回答…"；正文开始后清除） */
  status?: string
  /** 模型思考内容（开启"返回思考内容"且模型为 reasoning 类型时返回） */
  thinking?: string
  /** 思考内容展开/折叠状态（默认折叠） */
  thinkingOpen?: boolean
  /** 知识库参考文件（开启"返回参考文件"时随 SSE 返回） */
  references?: ChatReference[]
  /** 联网搜索来源（开启"联网搜索"与"返回联网搜索链接"时随 SSE 返回） */
  sources?: ChatSource[]
  /** 联网搜索失败列表（开启"返回联网搜索失败"且部分/全部服务商失败时随 SSE 返回） */
  webErrors?: ChatWebError[]
}

const messages = ref<ChatMessageItem[]>([])
const inputText = ref('')
const streaming = ref(false)
const messageListRef = ref<HTMLElement>()
let controller: AbortController | null = null

// ==================== 多模态图片输入 ====================
/** 单轮最多携带图片数 */
const MAX_IMAGE_COUNT = 4
/** 单张图片大小上限（5MB，避免请求体过大） */
const MAX_IMAGE_SIZE = 5 * 1024 * 1024

const pendingImages = ref<PendingImage[]>([])
const imageInputRef = ref<HTMLInputElement>()

/** 当前选中模型（多模态能力标记来自模型配置自身的 support_image，由用户在模型配置中设置） */
const selectedModel = computed(() => modelOptions.value.find((m) => m.id === selectedModelId.value) ?? null)
const currentModelSupportImage = computed(() => !!selectedModel.value?.support_image)
const pendingImagesCanAdd = computed(() => pendingImages.value.length < MAX_IMAGE_COUNT)

const inputPlaceholder = computed(() => {
  if (!selectedModelId.value) return '请先选择模型'
  if (currentModelSupportImage.value) return '输入问题，可附带图片（Enter 发送，Shift+Enter 换行）'
  return '输入问题，Enter 发送（Shift+Enter 换行）'
})

/** 切换模型后：若新模型不支持图片，清除已选图片并提示 */
watch(selectedModelId, () => {
  if (!currentModelSupportImage.value && pendingImages.value.length) {
    pendingImages.value = []
    ElMessage.warning('当前模型不支持图片输入，已清除已选图片')
  }
})

/** 触发隐藏文件选择框 */
const triggerImagePick = () => {
  imageInputRef.value?.click()
}

/** 选择图片：base64 读取为 data URI，超出大小/数量上限时提示跳过 */
const onImageChange = (e: Event) => {
  const input = e.target as HTMLInputElement
  const files = input.files
  if (!files?.length) return
  const list = Array.from(files)
  const room = MAX_IMAGE_COUNT - pendingImages.value.length
  if (list.length > room) {
    ElMessage.warning(`最多上传 ${MAX_IMAGE_COUNT} 张图片，多余图片已忽略`)
  }
  list.slice(0, Math.max(room, 0)).forEach((file) => {
    if (!file.type.startsWith('image/')) return
    if (file.size > MAX_IMAGE_SIZE) {
      ElMessage.warning(`图片「${file.name}」超过 5MB，已跳过`)
      return
    }
    const reader = new FileReader()
    reader.onload = () => {
      pendingImages.value.push({ id: Date.now() + Math.random(), url: reader.result as string })
    }
    reader.readAsDataURL(file)
  })
  input.value = '' // 清空，允许重复选择同一文件
}

/** 移除一张待发送图片 */
const removeImage = (id: number) => {
  pendingImages.value = pendingImages.value.filter((img) => img.id !== id)
}

/** 文本块 / 图片块类型守卫（供多模态内容提取使用） */
const isTextPart = (p: ChatContentPart): p is ChatTextPart => p.type === 'text'
const isImagePart = (p: ChatContentPart): p is ChatImagePart => p.type === 'image_url'

/** 提取消息文本（多模态数组仅取 text 块，图片块忽略） */
const msgText = (m: ChatMessageItem): string => {
  if (typeof m.content === 'string') return m.content
  return (m.content ?? []).filter(isTextPart).map((p) => p.text).join('')
}

/** 提取消息中的图片地址（多模态数组取 image_url 块） */
const msgImages = (m: ChatMessageItem): string[] => {
  if (typeof m.content === 'string') return []
  return (m.content ?? []).filter(isImagePart).map((p) => p.image_url.url)
}

/** 组装用户消息内容：无图片时保持纯文本，有图片时构造 OpenAI 多模态 content 数组 */
const buildUserContent = (text: string): string | ChatContentPart[] => {
  if (!pendingImages.value.length) return text
  const parts: ChatContentPart[] = []
  if (text) parts.push({ type: 'text', text })
  parts.push(
    ...pendingImages.value.map(
      (img): ChatImagePart => ({ type: 'image_url', image_url: { url: img.url } }),
    ),
  )
  return parts
}

/** 向消息追加流式文本（assistant 消息始终为字符串；若为数组则重置为文本） */
const appendContent = (m: ChatMessageItem, text: string) => {
  m.content = typeof m.content === 'string' ? m.content + text : text
}

/** 服务商显示名（联网搜索失败提示展示用） */
const providerLabel = (provider: string) =>
  WEB_SEARCH_PROVIDERS.find((p) => p.value === provider)?.label ?? provider

const canSend = computed(
  () => (!!inputText.value.trim() || pendingImages.value.length > 0) && !!selectedModelId.value && !streaming.value,
)

const scrollToBottom = () => {
  requestAnimationFrame(() => {
    const el = messageListRef.value
    if (el) el.scrollTop = el.scrollHeight
  })
}

/** 展开/折叠消息的思考内容 */
const toggleThinking = (m: ChatMessageItem) => {
  m.thinkingOpen = !m.thinkingOpen
}

/** 按记忆轮数裁剪历史（0 表示仅当前问题）；空数组 content 归一化为空串并过滤，避免后端校验 422 */
const buildSendMessages = (): StreamChatMessage[] => {
  const msgs = messages.value
    .map((m) => ({
      role: m.role,
      content: Array.isArray(m.content) && !m.content.length ? '' : m.content,
    }))
    .filter((m) => m.content !== '')
  if (form.memory_rounds <= 0) return msgs.slice(-1)
  return msgs.slice(-form.memory_rounds * 2)
}

const handleSend = async () => {
  const text = inputText.value.trim()
  if (!text && !pendingImages.value.length) return
  if (!selectedModelId.value) {
    ElMessage.warning('请先选择模型')
    return
  }
  if (!currentModelSupportImage.value && pendingImages.value.length) {
    ElMessage.warning('当前模型不支持图片输入，请选择支持图片的模型或移除图片')
    return
  }
  if (streaming.value) return

  // 启用联网搜索/长期记忆/关联知识库等"配置能力"但配置尚未保存时，先自动保存，
  // 使 chat_config_id 生效（后端仅在有配置关联时执行联网搜索/记忆/知识库检索）
  if (savedId.value <= 0 && (form.web_search || form.has_long_memory || form.kb_ids.length)) {
    if (saving.value) return
    const ok = await createConfigAndSetId()
    if (!ok) {
      ElMessage.warning('配置未保存，联网搜索/记忆/知识库不会生效，已取消本次发送')
      return
    }
  }

  messages.value.push({ role: 'user', content: buildUserContent(text) })
  inputText.value = ''
  pendingImages.value = []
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
        system_prompt: form.system_prompt.trim(),
        kb_ids: form.kb_ids,
        temperature: form.temperature,
        max_tokens: form.max_tokens,
        // 仅已保存配置才参与记忆抽取/召回；新建未保存时传 undefined
        chat_config_id: savedId.value > 0 ? savedId.value : undefined,
        messages: sendMessages,
      },
      (evt) => {
        // 处理阶段状态：正文未开始时展示当前状态，正文开始后自动清除
        if (evt.status) assistantMsg.status = evt.status
        if (evt.content) {
          appendContent(assistantMsg, evt.content)
          assistantMsg.status = undefined
        }
        if (evt.thinking) assistantMsg.thinking = (assistantMsg.thinking ?? '') + evt.thinking
        if (evt.references) assistantMsg.references = evt.references
        if (evt.sources) assistantMsg.sources = evt.sources
        if (evt.web_errors) assistantMsg.webErrors = evt.web_errors
        if (evt.error) appendContent(assistantMsg, `\n\n[${evt.error}]`)
        scrollToBottom()
      },
      controller.signal,
    )
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      assistantMsg.interrupted = true
    } else {
      appendContent(assistantMsg, `\n\n[${err instanceof Error ? err.message : '对话失败'}]`)
    }
  } finally {
    assistantMsg.streaming = false
    streaming.value = false
    controller = null
    scrollToBottom()
  }
}

/** 中断对话 */
const handleStop = () => {
  controller?.abort()
}

/** 撤回上一轮：中断后移除最后一条 AI 回复与用户提问，并将提问回填输入框 */
const handleUndo = () => {
  if (streaming.value) {
    controller?.abort()
  }
  const lastAssistant = messages.value[messages.value.length - 1]
  if (lastAssistant?.role === 'assistant') {
    messages.value.pop()
  }
  const lastUser = messages.value[messages.value.length - 1]
  if (lastUser?.role === 'user') {
    const restored = messages.value.pop()!
    // 回填文本；若原消息带图片（多模态内容数组），一并恢复待发送图片
    inputText.value = msgText(restored)
    pendingImages.value = msgImages(restored).map((url) => ({ id: Date.now() + Math.random(), url }))
  }
}

/** 复制消息 */
const copyText = async (text: string) => {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制')
  } catch {
    ElMessage.error('复制失败，请手动复制')
  }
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

/** 清空会话 */
const handleClear = () => {
  ElMessageBox.confirm('确认清空当前预览会话？', '清空会话', {
    type: 'warning',
    confirmButtonText: '清空',
    cancelButtonText: '取消',
  })
    .then(() => {
      messages.value = []
    })
    .catch(() => undefined)
}
</script>

<style lang="scss" scoped>
.editor-container {
  display: flex;
  flex-direction: column;
  height: calc(100vh - var(--navbar-height, 84px) - 32px);
  background: #fff;
  border-radius: var(--el-border-radius-base);
  box-shadow: var(--el-box-shadow-lighter);
  overflow: hidden;
}

.editor-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 20px;
  border-bottom: 1px solid var(--el-border-color-lighter);

  .editor-title {
    font-size: 15px;
    font-weight: 600;
    color: var(--el-text-color-primary);
  }

  .saved-tip {
    font-size: 12px;
    color: var(--el-color-success);
  }

  .header-actions {
    margin-left: auto;
  }
}

.editor-body {
  display: flex;
  flex: 1;
  min-height: 0;
}

// ==================== 右栏：配置表单 ====================
.config-pane {
  width: 380px;
  flex-shrink: 0;
  border-left: 1px solid var(--el-border-color-lighter);
  background: var(--el-fill-color-blank);

  .config-scroll {
    height: 100%;
  }

  .config-form {
    padding: 8px 20px 20px;
  }
}

.form-tip {
  width: 100%;
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.4;
  color: var(--el-text-color-secondary);
}

.form-tip-inline {
  margin-left: 10px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

// ==================== 左栏：对话预览 ====================
.chat-pane {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  background: var(--el-bg-color);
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

.chat-messages {
  flex: 1;
  min-height: 0;
  padding: 16px;
  overflow-y: auto;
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

// 处理阶段状态（正文开始前展示，如"正在检索知识库…"）
.msg-status {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 8px;
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

// 模型思考过程（默认折叠，点击头部展开）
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

// 联网搜索失败提示（充值与排查指引）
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

// 知识库参考文件 / 联网来源（点击下载或跳转）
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

// 生成中/已中断角标：悬浮于气泡顶部外侧，不影响气泡高度
.msg-flag {
  position: absolute;
  top: -22px;
  right: 0;
}

// 复制按钮：悬浮于气泡外侧居中，hover 消息行时淡入；绝对定位不占文档流，避免增加消息高度
.msg-copy {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  padding: 0;
  opacity: 0;
  transition: opacity 0.2s;
  z-index: 2;
}

.msg-row.user .msg-copy {
  right: calc(100% + 10px);
}

.msg-row.assistant .msg-copy {
  left: calc(100% + 10px);
}

.msg-row:hover .msg-copy,
.msg-copy:focus-visible {
  opacity: 1;
}

// ==================== 多模态：模型能力标识 / 图片消息 / 图片上传预览 ====================
.model-opt-name {
  margin-right: 6px;
}

.model-opt-tag {
  vertical-align: middle;
}

.capability-tag {
  flex-shrink: 0;

  .capability-icon {
    margin-right: 2px;
    vertical-align: -2px;
  }
}

// 用户消息中的图片（多模态内容渲染）
.msg-images {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;

  .msg-img {
    max-width: 180px;
    max-height: 180px;
    border-radius: 6px;
    object-fit: cover;
    border: 1px solid rgba(255, 255, 255, 0.4);
  }
}

// 输入框上方的已选图片预览
.img-preview-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}

.img-preview-item {
  position: relative;

  .img-preview-thumb {
    width: 56px;
    height: 56px;
    border-radius: 6px;
    object-fit: cover;
    border: 1px solid var(--el-border-color-lighter);
  }

  .img-preview-remove {
    position: absolute;
    top: -6px;
    right: -6px;
    padding: 1px;
    font-size: 14px;
    color: #fff;
    background: rgba(0, 0, 0, 0.55);
    border-radius: 50%;
    cursor: pointer;
  }
}

.img-toolbar {
  display: inline-flex;
  align-items: center;
  margin-right: auto;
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

.mr-1 {
  margin-right: 4px;
}
</style>
