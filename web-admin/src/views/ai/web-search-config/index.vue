<template>
  <div class="page-container">
    <el-card class="config-card">
      <!-- 顶部说明 -->
      <div class="card-header">
        <div class="header-title">联网搜索配置</div>
        <div class="header-desc">
          支持多服务商（博查 Bocha / Tavily），各自独立配置与启用。AI 对话开启"联网搜索"后，
          会分别调用所有已启用服务商进行实时检索；同时启用则各搜索一次并合并结果。全部未配置/未启用时则不进行联网搜索。
        </div>
      </div>

      <!-- 共享回退开关（两级作用域：user-我的配置 / shared-共享配置） -->
      <div class="pref-bar">
        <el-switch v-model="useShared" :loading="togglingPref" @change="handlePrefChange" />
        <span class="pref-text">
          用户级未配置的服务商，回退使用<el-tag size="small" type="primary" class="pref-tag">共享配置</el-tag>进行联网搜索
          <el-tooltip
            content="共享配置为平台公共联网搜索能力（由超级管理员统一维护），
            某服务商你没有配置（或已停用）时，若此处开启则自动使用共享配置联网；关闭后仅使用你的配置。"
            placement="top"
          >
            <span class="pref-help">?</span>
          </el-tooltip>
        </span>
        <el-tag v-if="!useShared" size="small" type="warning">仅使用我的配置</el-tag>
      </div>

      <el-divider />

      <!-- 每服务商一张用户级配置表单（左右并排两列）+ 下方共享配置展示 -->
      <div class="provider-grid">
        <div v-for="p in WEB_SEARCH_PROVIDERS" :key="p.value" class="provider-form">
          <div class="provider-title">
            <span class="provider-name">{{ p.label }}</span>
            <el-tag v-if="configs[p.value]" size="small" :type="configs[p.value]?.status === '0' ? 'success' : 'info'">
              {{ configs[p.value]?.status === '0' ? '已启用' : '已停用' }}
            </el-tag>
            <el-tag v-else size="small" type="warning">未配置</el-tag>
            <span v-if="configs[p.value]" class="update-time">最近更新：{{ configs[p.value]?.updated_at }}</span>
          </div>

          <el-form
            :ref="(el: FormInstance | null) => setFormRef(p.value, el)"
            :model="formOf(p.value)"
            label-width="110px"
            class="provider-form-body"
            @submit.prevent
          >
          <el-form-item label="API Key" :prop="'api_key'" :rules="keyRule(p.value)">
            <el-input
              v-model="formOf(p.value).api_key"
              type="password"
              show-password
              autocomplete="new-password"
              style="max-width: 360px"
              :placeholder="configs[p.value] ? '留空表示不修改原 Key' : `填写${p.label}开放平台的 API Key`"
            />
            <div class="form-tip">
              服务端 AES 加密存储，页面仅展示掩码（{{ p.keyPrefix }}***）；编辑时留空表示不修改原 Key
            </div>
          </el-form-item>

          <el-form-item label="Base URL">
            <el-input
              v-model="formOf(p.value).base_url"
              style="max-width: 360px"
              :placeholder="`默认 ${p.baseUrl}`"
            />
          </el-form-item>

          <el-form-item label="返回条数">
            <el-input-number v-model="formOf(p.value).count" :min="1" :max="10" />
            <span class="form-tip-inline">每次联网搜索返回的网页条数（1-10）</span>
          </el-form-item>

          <el-form-item label="时间过滤">
            <el-select v-model="formOf(p.value).freshness" style="max-width: 360px">
              <el-option
                v-for="f in freshnessOptions(p.value)"
                :key="f.value"
                :label="f.label"
                :value="f.value"
              />
            </el-select>
            <div class="form-tip">仅检索该时间范围内发布的网页（服务商参数自动转换）</div>
          </el-form-item>

          <el-form-item label="启用状态">
            <el-radio-group v-model="formOf(p.value).status">
              <el-radio value="0">启用</el-radio>
              <el-radio value="1">停用</el-radio>
            </el-radio-group>
            <div class="form-tip">仅"启用"状态的服务商会在对话时参与联网搜索</div>
          </el-form-item>

          <el-form-item label="备注">
            <el-input v-model="formOf(p.value).remark" type="textarea" :rows="2" maxlength="500" style="max-width: 360px" />
          </el-form-item>

          <el-form-item>
            <el-button
              type="primary"
              :loading="saving === p.value"
              v-permissions="'ai:web-search:edit'"
              @click="handleSave(p.value)"
            >
              保存配置
            </el-button>
            <el-button
              v-if="configs[p.value]"
              type="danger"
              plain
              v-permissions="'ai:web-search:remove'"
              @click="handleClear(p.value)"
            >
              清除配置
            </el-button>
          </el-form-item>
        </el-form>

          <!-- 共享配置区（平台公共，超级管理员维护；全员只读展示） -->
          <div class="shared-section">
            <div class="shared-header">
              <span class="shared-label">共享配置</span>
              <el-tag v-if="sharedConfigs[p.value]" size="small" :type="sharedConfigs[p.value]?.status === '0' ? 'success' : 'info'">
                {{ sharedConfigs[p.value]?.status === '0' ? '已启用' : '已停用' }}
              </el-tag>
              <el-tag v-else size="small" type="info">未配置</el-tag>
              <el-tooltip
                content="平台公共联网搜索配置，仅超级管理员可维护；
                用户级未配置该服务商时，会自动回退使用（受顶部开关控制）"
                placement="top"
              >
                <span class="pref-help">?</span>
              </el-tooltip>
            </div>

            <template v-if="sharedConfigs[p.value]">
              <div class="shared-item">
                API Key：<code>{{ sharedConfigs[p.value]?.api_key }}</code>
              </div>
              <div v-if="sharedConfigs[p.value]?.base_url" class="shared-item">
                Base URL：<code>{{ sharedConfigs[p.value]?.base_url }}</code>
              </div>
              <div class="shared-item">
                返回条数：{{ sharedConfigs[p.value]?.count }}　时间过滤：{{
                  freshnessLabel(p.value, sharedConfigs[p.value]?.freshness ?? '')
                }}
              </div>
              <div v-if="sharedConfigs[p.value]?.remark" class="shared-item">
                备注：{{ sharedConfigs[p.value]?.remark }}
              </div>
              <div class="shared-item muted">最近更新：{{ sharedConfigs[p.value]?.updated_at }}</div>
              <div v-if="isSuperAdmin" class="shared-actions">
                <el-button size="small" @click="openSharedEdit(p.value)">编辑共享配置</el-button>
                <el-button size="small" type="danger" plain @click="handleSharedClear(p.value)">清除共享配置</el-button>
              </div>
            </template>
            <template v-else>
              <div class="shared-item muted">
                尚未配置共享 {{ p.label }} Key
                <template v-if="isSuperAdmin">（点击"编辑共享配置"为全员配置）</template>
                <template v-else>（由超级管理员配置后自动生效）</template>
              </div>
              <div v-if="isSuperAdmin" class="shared-actions">
                <el-button size="small" type="primary" plain @click="openSharedEdit(p.value)">编辑共享配置</el-button>
              </div>
            </template>
          </div>
        </div>
      </div>
    </el-card>

    <!-- 共享配置编辑对话框（仅超级管理员） -->
    <el-dialog
      v-model="sharedDialogVisible"
      :title="`共享配置 - ${providerLabel(sharedDialogProvider)}`"
      width="520px"
      @closed="resetSharedForm"
    >
      <el-form :model="sharedForm" label-width="110px">
        <el-form-item label="API Key">
          <el-input
            v-model="sharedForm.api_key"
            type="password"
            show-password
            autocomplete="new-password"
            :placeholder="sharedConfigs[sharedDialogProvider] ? '留空表示不修改原 Key' : '填写共享的开放平台 API Key'"
          />
          <div class="form-tip">共享配置为全员联网使用的公共 Key，请使用平台统一申请的账号；服务端加密存储</div>
        </el-form-item>
        <el-form-item label="Base URL">
          <el-input v-model="sharedForm.base_url" :placeholder="`默认 ${providerDefaultBaseUrl(sharedDialogProvider)}`" />
        </el-form-item>
        <el-form-item label="返回条数">
          <el-input-number v-model="sharedForm.count" :min="1" :max="10" />
          <span class="form-tip-inline">每次联网搜索返回条数（1-10）</span>
        </el-form-item>
        <el-form-item label="时间过滤">
          <el-select v-model="sharedForm.freshness" style="width: 100%">
            <el-option
              v-for="f in freshnessOptions(sharedDialogProvider)"
              :key="f.value"
              :label="f.label"
              :value="f.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="启用状态">
          <el-radio-group v-model="sharedForm.status">
            <el-radio value="0">启用</el-radio>
            <el-radio value="1">停用</el-radio>
          </el-radio-group>
          <div class="form-tip">停用后全员不再回退使用该服务商</div>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="sharedForm.remark" type="textarea" :rows="2" maxlength="500" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="sharedDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingShared" @click="handleSharedSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
/**
 * 联网搜索配置页（多服务商表单 + 共享配置）
 * @description 支持博查 Bocha / Tavily，两级作用域：
 * - user 用户级：本页主表单，各自独立配置与启用（保存/清除）
 * - shared 共享级：平台公共配置，仅超级管理员可维护，全员只读展示；
 *   用户级未配置某服务商时按顶部开关（默认开启）回退使用共享配置联网。
 *
 * @路由 /ai/web-search-config
 * @权限  ai:web-search:list / query / edit / remove（共享配置维护需超级管理员）
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormItemRule } from 'element-plus'
import { useUserStore } from '@/stores/modules/user'
import config from '@/config'
import {
  WEB_SEARCH_PROVIDERS,
  freshnessOptions,
  providerDefaultBaseUrl,
  webSearchConfigApi,
  type WebSearchConfigData,
} from '@/api/ai/web-search-config'

/** 单个服务商的用户级表单模型 */
interface ProviderForm {
  api_key: string
  base_url: string
  count: number
  freshness: string
  status: string
  remark: string
}

const userStore = useUserStore()
/** 超级管理员：可维护共享配置（与网关 isSuperAdmin 判定一致） */
const isSuperAdmin = computed(() => userStore.username === config.superAdmin)

const loading = ref(false)
const saving = ref('')
const formRefs = ref<Record<string, FormInstance>>({})

/** v-for 中按服务商收集 el-form 实例（回调 ref；卸载时为 null 则移除） */
function setFormRef(provider: string, el: FormInstance | null) {
  if (el) formRefs.value[provider] = el
  else delete formRefs.value[provider]
}

/** 各服务商用户级已保存的配置（provider -> config；未配置的 provider 不存在） */
const configs = reactive<Record<string, WebSearchConfigData>>({})
/** 各服务商共享级配置（provider -> config） */
const sharedConfigs = reactive<Record<string, WebSearchConfigData>>({})
/** 各服务商用户级表单 */
const forms = reactive<Record<string, ProviderForm>>({})

// 初始化各服务商空表单
for (const p of WEB_SEARCH_PROVIDERS) {
  forms[p.value] = emptyForm()
}

function emptyForm(): ProviderForm {
  return { api_key: '', base_url: '', count: 5, freshness: 'noLimit', status: '0', remark: '' }
}

/** 模板安全取表单：所有服务商均已在初始化时填充空表单，故此索引必存在 */
function formOf(provider: string): ProviderForm {
  return forms[provider]!
}

/** API Key 校验规则：该服务商未配置时必填；已配置时留空表示不修改 */
function keyRule(provider: string): FormItemRule[] {
  return [
    {
      validator: (_rule: unknown, value: string, callback: (error?: Error) => void) => {
        if (!configs[provider] && !value?.trim()) {
          callback(new Error('请填写 API Key'))
        } else {
          callback()
        }
      },
      trigger: 'blur',
    },
  ]
}

/** 时间过滤显示名 */
function freshnessLabel(provider: string, value: string): string {
  return freshnessOptions(provider).find((f) => f.value === value)?.label ?? value
}

// ==================== 共享回退偏好 ====================

/** 是否回退使用共享配置（默认开启） */
const useShared = ref(true)
const togglingPref = ref(false)

/** 拉取用户偏好 */
const fetchPref = async () => {
  try {
    const pref = await webSearchConfigApi.getPref()
    useShared.value = pref.use_shared
  } catch {
    useShared.value = true // 读取失败按默认启用处理
  }
}

/** 切换共享回退开关 */
const handlePrefChange = async (value: boolean) => {
  togglingPref.value = true
  try {
    const pref = await webSearchConfigApi.setPref(value)
    useShared.value = pref.use_shared
    ElMessage.success(useShared.value ? '已启用共享配置回退' : '已关闭共享配置回退，仅使用我的配置')
  } catch {
    useShared.value = !value // 失败回滚
  } finally {
    togglingPref.value = false
  }
}

// ==================== 数据加载 ====================

/** 拉取全部配置（用户级 + 共享级）并按服务商回显 */
const fetchCurrent = async () => {
  loading.value = true
  try {
    const list = await webSearchConfigApi.getCurrent()
    for (const key of Object.keys(configs)) delete configs[key]
    for (const key of Object.keys(sharedConfigs)) delete sharedConfigs[key]
    for (const item of list) {
      if (item.scope === 'shared') {
        sharedConfigs[item.provider] = item
        continue
      }
      configs[item.provider] = item
      forms[item.provider] = {
        // API Key 永不明文回显，编辑时留空表示不修改
        api_key: '',
        base_url: item.base_url ?? '',
        count: item.count,
        freshness: item.freshness,
        status: item.status,
        remark: item.remark ?? '',
      }
    }
    for (const p of WEB_SEARCH_PROVIDERS) {
      if (!configs[p.value]) forms[p.value] = emptyForm()
    }
  } finally {
    loading.value = false
  }
}

// ==================== 用户级保存 / 清除 ====================

const handleSave = async (provider: string) => {
  const formRef = formRefs.value[provider]
  const valid = await formRef?.validate().catch(() => false)
  if (!valid) return
  saving.value = provider
  try {
    const form = forms[provider]!
    const saved = await webSearchConfigApi.save({
      provider,
      // 留空表示不修改原 Key（首次配置必填，由校验保证）
      api_key: form.api_key.trim() || undefined,
      base_url: form.base_url.trim() || undefined,
      count: form.count,
      freshness: form.freshness,
      status: form.status,
      remark: form.remark.trim() || undefined,
    })
    configs[provider] = saved
    forms[provider]!.api_key = ''
    ElMessage.success('配置已保存')
  } finally {
    saving.value = ''
  }
}

const handleClear = (provider: string) => {
  ElMessageBox.confirm(`确认清除${providerLabel(provider)}搜索配置？清除后对话将不再使用该服务商联网。`, '清除确认', {
    type: 'warning',
    confirmButtonText: '清除',
    cancelButtonText: '取消',
  })
    .then(async () => {
      await webSearchConfigApi.removeCurrent(provider)
      delete configs[provider]
      forms[provider] = emptyForm()
      ElMessage.success('配置已清除')
    })
    .catch(() => undefined)
}

// ==================== 共享级配置（超级管理员维护） ====================

const sharedDialogVisible = ref(false)
const sharedDialogProvider = ref('')
const savingShared = ref(false)
/** 共享配置编辑表单 */
const sharedForm = reactive<ProviderForm>(emptyForm())

/** 打开共享配置编辑对话框（回显掩码态：Key 永不明文） */
function openSharedEdit(provider: string) {
  sharedDialogProvider.value = provider
  const current = sharedConfigs[provider]
  sharedForm.api_key = ''
  sharedForm.base_url = current?.base_url ?? ''
  sharedForm.count = current?.count ?? 5
  sharedForm.freshness = current?.freshness ?? 'noLimit'
  sharedForm.status = current?.status ?? '0'
  sharedForm.remark = current?.remark ?? ''
  sharedDialogVisible.value = true
}

/** 关闭对话框后重置表单 */
function resetSharedForm() {
  sharedDialogProvider.value = ''
  Object.assign(sharedForm, emptyForm())
}

/** 保存共享配置（首次配置 api_key 必填） */
const handleSharedSave = async () => {
  const hasExisting = !!sharedConfigs[sharedDialogProvider.value]
  if (!hasExisting && !sharedForm.api_key.trim()) {
    ElMessage.warning('首次配置共享服务商必须填写 API Key')
    return
  }
  savingShared.value = true
  try {
    const provider = sharedDialogProvider.value
    const saved = await webSearchConfigApi.saveShared(provider, {
      api_key: sharedForm.api_key.trim() || undefined,
      base_url: sharedForm.base_url.trim() || undefined,
      count: sharedForm.count,
      freshness: sharedForm.freshness,
      status: sharedForm.status,
      remark: sharedForm.remark.trim() || undefined,
    })
    sharedConfigs[provider] = saved
    sharedDialogVisible.value = false
    ElMessage.success('共享配置已保存')
  } finally {
    savingShared.value = false
  }
}

/** 清除共享配置（需二次确认） */
const handleSharedClear = (provider: string) => {
  ElMessageBox.confirm(
    `确认清除${providerLabel(provider)}共享配置？清除后所有用户在该服务商上不再回退联网搜索。`,
    '清除共享配置',
    { type: 'warning', confirmButtonText: '清除', cancelButtonText: '取消' },
  )
    .then(async () => {
      await webSearchConfigApi.removeShared(provider)
      delete sharedConfigs[provider]
      ElMessage.success('共享配置已清除')
    })
    .catch(() => undefined)
}

// ==================== 展示辅助 ====================

const providerLabel = (provider: string) =>
  WEB_SEARCH_PROVIDERS.find((p) => p.value === provider)?.label ?? provider

onMounted(() => {
  fetchPref()
  fetchCurrent()
})
</script>

<style lang="scss" scoped>
.config-card {
  max-width: 1180px;

  .card-header {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .header-title {
    font-size: 16px;
    font-weight: 600;
  }

  .header-desc {
    font-size: 13px;
    line-height: 1.6;
    color: var(--el-text-color-secondary);
  }
}

/* 共享回退开关栏 */
.pref-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 2px 0;

  .pref-text {
    font-size: 13px;
    color: var(--el-text-color-regular);
  }

  .pref-tag {
    margin: 0 2px;
  }

  .pref-help {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 14px;
    height: 14px;
    margin-left: 6px;
    border-radius: 50%;
    font-size: 11px;
    line-height: 14px;
    color: var(--el-text-color-secondary);
    background: var(--el-fill-color-light);
    cursor: help;
  }
}

/* 左右并排两列表单 */
.provider-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  align-items: start;
}

.provider-form {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  padding: 16px;

  .provider-title {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 16px;
  }

  .provider-name {
    font-size: 15px;
    font-weight: 600;
  }

  .update-time {
    margin-left: auto;
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }
}

/* 共享配置区 */
.shared-section {
  margin-top: 12px;
  border-top: 1px dashed var(--el-border-color-lighter);
  padding-top: 12px;

  .shared-header {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 8px;
  }

  .shared-label {
    font-size: 13px;
    font-weight: 600;
    color: var(--el-color-primary);
  }

  .shared-item {
    font-size: 13px;
    line-height: 1.9;
    color: var(--el-text-color-regular);

    code {
      padding: 0 4px;
      border-radius: 3px;
      font-size: 12px;
      background: var(--el-fill-color-light);
    }
  }

  .muted {
    color: var(--el-text-color-secondary);
  }

  .shared-actions {
    margin-top: 8px;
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
</style>
