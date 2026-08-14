<!--
AI 模型配置管理页面
@功能
  - 模型配置分页列表（关键字/服务商过滤）
  - 新增/编辑模型配置（服务商下拉联动默认 Base URL 与推荐模型）
  - API Key 服务端加密存储，列表仅展示掩码；编辑时留空表示不修改
  - 启用/停用快速切换、设为默认（同用户默认唯一）
  - 支持「共享级」模型配置（平台公共模型，全员可见可用；仅超级管理员可维护，可存在多个，共享级不可设为默认）
  - 删除（软删）

@权限标识（由后端菜单控制）
  - ai:model:list    列表/服务商选项
  - ai:model:add     新增
  - ai:model:edit    更新（含启用停用/设默认）
  - ai:model:remove  删除
-->
<template>
  <div class="page-container">
    <!-- 搜索栏 -->
    <el-card class="filter-card" shadow="never">
      <el-form inline :model="query" @submit.prevent>
        <el-form-item label="关键字">
          <el-input
            v-model="query.keyword"
            placeholder="名称 / 模型名"
            clearable
            style="width: 200px"
            @keyup.enter="handleSearch"
            @clear="handleSearch"
          />
        </el-form-item>
        <el-form-item label="服务商">
          <el-select
            v-model="query.provider"
            placeholder="全部服务商"
            clearable
            style="width: 180px"
            @change="handleSearch"
          >
            <el-option v-for="p in providers" :key="p.value" :label="p.label" :value="p.value" />
          </el-select>
        </el-form-item>
        <!-- 所属用户筛选（仅超级管理员显示，用于查看指定用户的模型配置） -->
        <user-filter v-model="query.userId" />
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">搜索</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 操作栏 -->
    <div class="table-action-bar">
      <el-button
        type="primary"
        plain
        :icon="Setting"
        v-permissions="'ai:model:provider'"
        @click="openProviderDialog"
      >
        服务商配置
      </el-button>
      <el-button
        type="primary"
        :icon="Plus"
        v-permissions="'ai:model:add'"
        @click="openCreateDialog"
      >
        新增模型配置
      </el-button>
      <el-button circle :icon="Refresh" @click="fetchList" />
    </div>

    <!-- 模型配置表格 -->
    <el-table v-loading="loading" :data="list" stripe>
      <el-table-column prop="id" label="ID" width="70" align="center" />
      <el-table-column prop="name" label="配置别名" min-width="130" show-overflow-tooltip />
      <el-table-column label="作用域" width="90" align="center">
        <template #default="{ row }">
          <el-tag size="small" :type="row.scope === 'shared' ? 'primary' : 'info'">
            {{ row.scope === 'shared' ? '共享级' : '用户级' }}
          </el-tag>
        </template>
      </el-table-column>
      <!-- 所属用户：网关列表接口按 user_id 注入 username，共享级展示创建者 -->
      <el-table-column label="所属用户" width="120" align="center" show-overflow-tooltip>
        <template #default="{ row }">
          <template v-if="row.scope === 'shared' && row.username">
            <el-icon style="vertical-align: -2px; margin-right: 2px"><Star /></el-icon>{{ row.username }}
          </template>
          <span v-else>{{ row.username || '-' }}</span>
        </template>
      </el-table-column>
      <el-table-column label="服务商" width="170" show-overflow-tooltip>
        <template #default="{ row }">
          {{ providerLabel(row.provider) }}
        </template>
      </el-table-column>
      <el-table-column prop="model_name" label="模型名" min-width="140" show-overflow-tooltip />
      <el-table-column prop="api_key" label="API Key" width="180">
        <template #default="{ row }">
          <el-tag size="small" type="danger" effect="plain">{{ row.api_key }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="Base URL" min-width="180" show-overflow-tooltip>
        <template #default="{ row }">{{ row.base_url || '-' }}</template>
      </el-table-column>
      <el-table-column label="默认" width="80" align="center">
        <template #default="{ row }">
          <el-tag size="small" :type="row.is_default ? 'success' : 'info'">
            {{ row.is_default ? '默认' : '否' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="图片输入" width="100" align="center">
        <template #default="{ row }">
          <el-tag size="small" :type="row.support_image ? 'success' : 'info'" effect="plain">
            {{ row.support_image ? '支持' : '不支持' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="90" align="center">
        <template #default="{ row }">
          <el-switch
            :model-value="row.status === '0'"
            inline-prompt
            active-text="启用"
            inactive-text="停用"
            :disabled="row.scope === 'shared' && !isSuperAdmin"
            v-permissions="'ai:model:edit'"
            @change="(val: string | number | boolean) => toggleStatus(row, val)"
          />
        </template>
      </el-table-column>
      <el-table-column prop="updated_at" label="更新时间" width="165" align="center" />
      <el-table-column label="操作" width="170" align="center" fixed="right">
        <template #default="{ row }">
          <!-- 共享级配置不可设为默认；且仅超级管理员可维护（编辑/删除/状态切换） -->
          <el-button
            v-if="!row.is_default && row.scope !== 'shared'"
            link
            type="warning"
            v-permissions="'ai:model:edit'"
            @click="setDefault(row)"
          >
            设为默认
          </el-button>
          <el-button
            v-if="isSuperAdmin || row.scope !== 'shared'"
            link
            type="primary"
            v-permissions="'ai:model:edit'"
            @click="openEditDialog(row)"
          >
            编辑
          </el-button>
          <el-button
            v-if="isSuperAdmin || row.scope !== 'shared'"
            link
            type="danger"
            v-permissions="'ai:model:remove'"
            @click="handleDelete(row)"
          >
            删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <div class="pagination-wrapper">
      <el-pagination
        v-model:current-page="query.page"
        v-model:page-size="query.pageSize"
        :total="total"
        :page-sizes="[10, 20, 50, 100]"
        layout="total, sizes, prev, pager, next, jumper"
        background
        @size-change="fetchList"
        @current-change="fetchList"
      />
    </div>

    <!-- 新增 / 编辑弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="560px"
      append-to-body
      @closed="resetForm"
    >
      <el-form ref="formRef" :model="form" :rules="formRules" label-width="90px">
        <el-form-item label="配置别名" prop="name">
          <el-input v-model="form.name" placeholder="如：生产 GPT-4o" maxlength="100" />
        </el-form-item>
        <!-- 作用域：仅超级管理员可创建共享级（创建后不可修改）；普通用户固定用户级 -->
        <el-form-item v-if="isSuperAdmin && !editing" label="作用域" prop="scope">
          <el-radio-group v-model="form.scope">
            <el-radio value="user">用户级</el-radio>
            <el-radio value="shared">共享级</el-radio>
          </el-radio-group>
          <div class="form-tip">共享级模型为平台公共模型，全员可见可用，仅超级管理员可维护；可存在多个共享级配置，共享级不可设为默认</div>
        </el-form-item>
        <el-form-item label="服务商" prop="provider">
          <el-select v-model="form.provider" placeholder="请选择服务商" style="width: 100%" @change="onProviderChange">
            <el-option v-for="p in providers" :key="p.value" :label="p.label" :value="p.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="模型名" prop="model_name">
          <div class="model-name-row">
            <el-select
              v-model="form.model_name"
              placeholder="选择或输入模型名"
              filterable
              allow-create
              default-first-option
              style="flex: 1"
            >
              <el-option v-for="m in currentModels" :key="m" :label="m" :value="m" />
            </el-select>
            <el-button
              v-permissions="'ai:model:provider'"
              type="primary"
              plain
              :disabled="!canAddModel"
              :loading="addingModel"
              @click="addModelToProvider"
            >
              加入推荐
            </el-button>
          </div>
          <div class="form-tip">
            推荐模型在「服务商配置」中统一维护，可随时增删，应对服务商下架/上新模型；此处可一键将新模型加入推荐列表
          </div>
        </el-form-item>
        <el-form-item label="API Key" prop="api_key">
          <el-input
            v-model="form.api_key"
            type="password"
            show-password
            :placeholder="editing ? '留空则不修改原 Key' : '请输入 API Key'"
            autocomplete="new-password"
          />
          <div v-if="editing" class="form-tip">服务端加密存储，编辑时留空保持原 Key 不变</div>
        </el-form-item>
        <el-form-item label="Base URL" prop="base_url">
          <el-input
            v-model="form.base_url"
            placeholder="留空使用服务商默认地址"
            maxlength="500"
            @input="onBaseUrlInput"
          />
          <div class="form-tip">支持 OpenAI 兼容协议，自定义部署或网关可在此覆盖</div>
        </el-form-item>
        <el-form-item label="默认模型" prop="is_default">
          <el-radio-group v-model="form.is_default" :disabled="form.scope === 'shared'">
            <el-radio :value="true">设为默认</el-radio>
            <el-radio :value="false">不设默认</el-radio>
          </el-radio-group>
          <div v-if="form.scope === 'shared'" class="form-tip">共享级配置为全员公共模型，不可设为「我的默认」</div>
        </el-form-item>
        <el-form-item label="图片输入" prop="support_image">
          <el-switch
            v-model="form.support_image"
            active-value="1"
            inactive-value="0"
            inline-prompt
            active-text="支持"
            inactive-text="不支持"
          />
          <div class="form-tip">多模态模型（如 gpt-4o、qwen-vl-plus、glm-4v 等）请开启，对话时即可上传图片</div>
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-radio-group v-model="form.status">
            <el-radio value="0">启用</el-radio>
            <el-radio value="1">停用</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="备注" prop="remark">
          <el-input
            v-model="form.remark"
            type="textarea"
            :rows="2"
            placeholder="用途说明（可选）"
            maxlength="500"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取 消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确 定</el-button>
      </template>
    </el-dialog>

    <!-- 服务商配置弹窗（服务商为全局字典，后台可配置） -->
    <el-dialog v-model="providerDialogVisible" title="服务商配置" width="880px" append-to-body>
      <div class="provider-tip">
        服务商为全局字典，配置后可在「新增/编辑模型配置」弹窗中作为下拉选项；停用后新建模型配置不可选，历史配置不受影响。
      </div>
      <el-table v-loading="providerLoading" :data="managedProviders" stripe>
        <el-table-column prop="id" label="ID" width="60" align="center" />
        <el-table-column prop="provider" label="标识" width="110" show-overflow-tooltip />
        <el-table-column prop="label" label="名称" width="160" show-overflow-tooltip />
        <el-table-column label="默认 Base URL" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">{{ row.default_base_url || '-' }}</template>
        </el-table-column>
        <el-table-column label="推荐模型" min-width="170">
          <template #default="{ row }">
            <template v-if="row.default_models.length">
              <el-tag v-for="m in row.default_models" :key="m" size="small" class="model-tag">{{ m }}</el-tag>
            </template>
            <span v-else class="empty-text">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="sort" label="排序" width="70" align="center" />
        <el-table-column label="状态" width="90" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="row.status === '0' ? 'success' : 'info'">
              {{ row.status === '0' ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="130" align="center">
          <template #default="{ row }">
            <el-button link type="primary" @click="openProviderEdit(row)">编辑</el-button>
            <el-button link type="danger" @click="handleProviderDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <template #footer>
        <el-button type="primary" :icon="Plus" @click="openProviderCreate">新增服务商</el-button>
        <el-button @click="providerDialogVisible = false">关 闭</el-button>
      </template>
    </el-dialog>

    <!-- 服务商新增/编辑表单弹窗 -->
    <el-dialog
      v-model="providerFormVisible"
      :title="providerFormTitle"
      width="520px"
      append-to-body
      @closed="resetProviderForm"
    >
      <el-form ref="providerFormRef" :model="providerForm" :rules="providerFormRules" label-width="110px">
        <el-form-item label="服务商标识" prop="provider">
          <el-input
            v-model="providerForm.provider"
            placeholder="如 deepseek、moonshot"
            maxlength="50"
            :disabled="providerEditing"
          />
          <div class="form-tip">唯一标识，创建后不可修改</div>
        </el-form-item>
        <el-form-item label="显示名称" prop="label">
          <el-input v-model="providerForm.label" placeholder="如 DeepSeek" maxlength="100" />
        </el-form-item>
        <el-form-item label="默认 Base URL" prop="default_base_url">
          <el-input v-model="providerForm.default_base_url" placeholder="OpenAI 兼容地址，留空则需在模型配置中填写" maxlength="500" />
        </el-form-item>
        <el-form-item label="推荐模型" prop="default_models">
          <el-select
            v-model="providerForm.default_models"
            multiple
            filterable
            allow-create
            default-first-option
            placeholder="输入模型名后回车添加"
            style="width: 100%"
          >
            <el-option v-for="m in providerForm.default_models" :key="m" :label="m" :value="m" />
          </el-select>
          <div class="form-tip">模型配置页「模型名」下拉的推荐项，也可手动输入其他模型</div>
        </el-form-item>
        <el-form-item label="排序" prop="sort">
          <el-input-number v-model="providerForm.sort" :min="0" :max="999" />
          <span class="form-tip-inline">越小越靠前</span>
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-radio-group v-model="providerForm.status">
            <el-radio value="0">启用</el-radio>
            <el-radio value="1">停用</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="备注" prop="remark">
          <el-input v-model="providerForm.remark" type="textarea" :rows="2" maxlength="500" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="providerFormVisible = false">取 消</el-button>
        <el-button type="primary" :loading="providerSubmitting" @click="handleProviderSubmit">确 定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { Plus, Refresh, Search, Setting, Star } from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/modules/user'
import config from '@/config'
import UserFilter from '@/components/UserFilter/index.vue'
import {
  modelConfigApi,
  type ModelConfigData,
  type ProviderManagedData,
  type ProviderOption,
} from '@/api/ai/model-config'

const userStore = useUserStore()
/** 超级管理员：可创建/维护共享级模型配置（与网关 isSuperAdmin 判定一致） */
const isSuperAdmin = computed(() => userStore.username === config.superAdmin)

// ==================== 服务商元数据 ====================
const providers = ref<ProviderOption[]>([])
const providerMap = computed(() => {
  const map = new Map<string, ProviderOption>()
  providers.value.forEach((p) => map.set(p.value, p))
  return map
})
const providerLabel = (value: string): string => providerMap.value.get(value)?.label ?? value

/** 当前服务商的推荐模型列表（支持自定义输入） */
const currentModels = computed<string[]>(() => {
  const p = providerMap.value.get(form.provider)
  return p?.default_models ?? []
})

const fetchProviders = async () => {
  try {
    providers.value = await modelConfigApi.listProviders()
  } catch {
    providers.value = []
  }
}

/** 服务商 value → 管理 id 映射（"加入推荐"需通过管理接口按 id 更新） */
const providerIdMap = ref<Record<string, number>>({})
const fetchProviderIdMap = async () => {
  try {
    const managed = await modelConfigApi.listManagedProviders()
    providerIdMap.value = Object.fromEntries(managed.map((m) => [m.provider, m.id]))
  } catch {
    providerIdMap.value = {} // 无 ai:model:provider 权限时静默，仅影响"加入推荐"快捷操作
  }
}

/** 当前模型名是否可加入推荐列表（已存在或未填则禁用） */
const addingModel = ref(false)
const canAddModel = computed(() => {
  const name = form.model_name.trim()
  return !!form.provider && !!name && !currentModels.value.includes(name)
})

/** 将当前输入的新模型名一键加入该服务商推荐列表（"上新模型"场景） */
const addModelToProvider = async () => {
  const providerId = providerIdMap.value[form.provider]
  if (!providerId) {
    ElMessage.warning('未能获取服务商配置，请刷新页面后重试')
    return
  }
  const name = form.model_name.trim()
  addingModel.value = true
  try {
    await modelConfigApi.updateProvider(providerId, {
      default_models: [...currentModels.value, name],
    })
    ElMessage.success(`已将「${name}」加入推荐模型`)
    fetchProviders()
  } finally {
    addingModel.value = false
  }
}

// ==================== 列表 ====================
const loading = ref(false)
const list = ref<ModelConfigData[]>([])
const total = ref(0)
const query = reactive({ page: 1, pageSize: 10, keyword: '', provider: '', userId: '' })

const fetchList = async () => {
  loading.value = true
  try {
    const res = await modelConfigApi.list({
      page: query.page,
      pageSize: query.pageSize,
      keyword: query.keyword.trim(),
      provider: query.provider,
      userId: query.userId || undefined,
    })
    list.value = res.list
    total.value = res.total
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  query.page = 1
  fetchList()
}

const handleReset = () => {
  query.keyword = ''
  query.provider = ''
  query.userId = ''
  query.page = 1
  fetchList()
}

// ==================== 新增 / 编辑 ====================
const dialogVisible = ref(false)
const submitting = ref(false)
const editing = ref(false)
const formRef = ref<FormInstance>()
const dialogTitle = computed(() => (editing.value ? '编辑模型配置' : '新增模型配置'))

const form = reactive({
  name: '',
  provider: '',
  model_name: '',
  api_key: '',
  base_url: '',
  is_default: false,
  /** 是否支持图片输入（多模态）: 0-否 1-是 */
  support_image: '0',
  status: '0',
  remark: '',
  scope: 'user',
})

/** 记录是否已手动修改过 Base URL（服务商联动时避免覆盖用户输入） */
const baseUrlTouched = ref(false)

const formRules = {
  name: [{ required: true, message: '请输入配置别名', trigger: 'blur' }],
  provider: [{ required: true, message: '请选择服务商', trigger: 'change' }],
  model_name: [{ required: true, message: '请输入模型名', trigger: 'change' }],
  scope: [
    {
      validator: (_rule: unknown, value: string, callback: (err?: Error) => void) => {
        if (value !== 'user' && value !== 'shared') {
          callback(new Error('请选择作用域'))
        } else {
          callback()
        }
      },
      trigger: 'change',
    },
  ],
  api_key: [
    {
      validator: (_rule: unknown, value: string, callback: (err?: Error) => void) => {
        if (!editing.value && !value) {
          callback(new Error('请输入 API Key'))
        } else {
          callback()
        }
      },
      trigger: 'blur',
    },
  ],
}

const resetForm = () => {
  form.name = ''
  form.provider = ''
  form.model_name = ''
  form.api_key = ''
  form.base_url = ''
  form.is_default = false
  form.support_image = '0'
  form.status = '0'
  form.remark = ''
  form.scope = 'user'
  baseUrlTouched.value = false
  formRef.value?.clearValidate()
}

const onProviderChange = (value: string) => {
  // 切换服务商：自动填充默认 Base URL 与推荐模型（未手动改过才覆盖）
  const p = providerMap.value.get(value)
  if (!p) return
  if (!baseUrlTouched.value) {
    form.base_url = p.default_base_url
  }
  form.model_name = p.default_models[0] ?? ''
}

const onBaseUrlInput = () => {
  baseUrlTouched.value = true
}

const openCreateDialog = () => {
  editing.value = false
  resetForm()
  dialogVisible.value = true
}

const openEditDialog = (row: ModelConfigData) => {
  editing.value = true
  editId.value = row.id
  resetForm()
  form.name = row.name
  form.provider = row.provider
  form.model_name = row.model_name
  form.api_key = ''
  form.base_url = row.base_url ?? ''
  form.is_default = row.is_default
  form.support_image = row.support_image ? '1' : '0'
  form.status = row.status
  form.remark = row.remark ?? ''
  form.scope = row.scope
  baseUrlTouched.value = !!row.base_url
  dialogVisible.value = true
}

const handleSubmit = async () => {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  submitting.value = true
  try {
    const payload = {
      name: form.name.trim(),
      provider: form.provider,
      model_name: form.model_name.trim(),
      base_url: form.base_url.trim() || undefined,
      is_default: form.is_default,
      support_image: form.support_image,
      status: form.status,
      remark: form.remark.trim() || undefined,
    }
    if (editing.value) {
      // 编辑时 api_key 留空不传，Python 侧保留原 Key
      if (form.api_key) {
        await modelConfigApi.update(editId.value, { ...payload, api_key: form.api_key })
      } else {
        await modelConfigApi.update(editId.value, payload)
      }
      ElMessage.success('更新成功')
    } else {
      // 创建时携带作用域（共享级仅超级管理员可创建，且后端拒绝共享级设为默认）
      await modelConfigApi.create({ ...payload, api_key: form.api_key, scope: form.scope })
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    fetchList()
  } finally {
    submitting.value = false
  }
}

const editId = ref(0)

// ==================== 状态 / 默认 / 删除 ====================
const toggleStatus = async (row: ModelConfigData, val: string | number | boolean) => {
  const next = val ? '0' : '1'
  try {
    await modelConfigApi.update(row.id, { status: next })
    row.status = next
    ElMessage.success(val ? '已启用' : '已停用')
  } catch {
    // 失败时回滚 UI
    row.status = next === '0' ? '1' : '0'
  }
}

const setDefault = async (row: ModelConfigData) => {
  try {
    await modelConfigApi.update(row.id, { is_default: true })
    ElMessage.success(`已将「${row.name}」设为默认模型`)
    fetchList()
  } catch {
    /* 失败由全局提示兜底 */
  }
}

const handleDelete = (row: ModelConfigData) => {
  ElMessageBox.confirm(
    `确认删除模型配置「${row.name}」？删除后不可恢复。`,
    '删除确认',
    { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
  )
    .then(async () => {
      await modelConfigApi.remove(row.id)
      ElMessage.success('删除成功')
      // 若当前页删空且非第一页，回退一页
      if (list.value.length === 1 && query.page > 1) {
        query.page -= 1
      }
      fetchList()
    })
    .catch(() => undefined)
}

// ==================== 服务商配置（全局字典） ====================
const providerDialogVisible = ref(false)
const providerLoading = ref(false)
const managedProviders = ref<ProviderManagedData[]>([])

const providerFormVisible = ref(false)
const providerSubmitting = ref(false)
const providerEditing = ref(false)
const providerFormRef = ref<FormInstance>()
const editProviderId = ref(0)
const providerFormTitle = computed(() => (providerEditing.value ? '编辑服务商' : '新增服务商'))

const providerForm = reactive({
  provider: '',
  label: '',
  default_base_url: '',
  default_models: [] as string[],
  sort: 0,
  status: '0',
  remark: '',
})

const providerFormRules = {
  provider: [{ required: true, message: '请输入服务商标识', trigger: 'blur' }],
  label: [{ required: true, message: '请输入显示名称', trigger: 'blur' }],
}

const fetchManagedProviders = async () => {
  providerLoading.value = true
  try {
    managedProviders.value = await modelConfigApi.listManagedProviders()
  } finally {
    providerLoading.value = false
  }
}

const openProviderDialog = () => {
  providerDialogVisible.value = true
  fetchManagedProviders()
}

const resetProviderForm = () => {
  providerForm.provider = ''
  providerForm.label = ''
  providerForm.default_base_url = ''
  providerForm.default_models = []
  providerForm.sort = 0
  providerForm.status = '0'
  providerForm.remark = ''
  providerFormRef.value?.clearValidate()
}

const openProviderCreate = () => {
  providerEditing.value = false
  resetProviderForm()
  providerFormVisible.value = true
}

const openProviderEdit = (row: ProviderManagedData) => {
  providerEditing.value = true
  editProviderId.value = row.id
  providerForm.provider = row.provider
  providerForm.label = row.label
  providerForm.default_base_url = row.default_base_url ?? ''
  providerForm.default_models = [...row.default_models]
  providerForm.sort = row.sort
  providerForm.status = row.status
  providerForm.remark = row.remark ?? ''
  providerFormVisible.value = true
}

const handleProviderSubmit = async () => {
  const valid = await providerFormRef.value?.validate().catch(() => false)
  if (!valid) return
  providerSubmitting.value = true
  try {
    const payload = {
      label: providerForm.label.trim(),
      default_base_url: providerForm.default_base_url.trim() || undefined,
      default_models: providerForm.default_models,
      sort: providerForm.sort,
      status: providerForm.status,
      remark: providerForm.remark.trim() || undefined,
    }
    if (providerEditing.value) {
      await modelConfigApi.updateProvider(editProviderId.value, payload)
      ElMessage.success('服务商更新成功')
    } else {
      await modelConfigApi.createProvider({ ...payload, provider: providerForm.provider.trim() })
      ElMessage.success('服务商创建成功')
    }
    providerFormVisible.value = false
    fetchManagedProviders()
    fetchProviders() // 同步刷新模型配置页服务商下拉
  } finally {
    providerSubmitting.value = false
  }
}

const handleProviderDelete = (row: ProviderManagedData) => {
  ElMessageBox.confirm(
    `确认删除服务商「${row.label}」？删除后模型配置页下拉将不再展示，历史模型配置不受影响。`,
    '删除确认',
    { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
  )
    .then(async () => {
      await modelConfigApi.removeProvider(row.id)
      ElMessage.success('删除成功')
      fetchManagedProviders()
      fetchProviders()
    })
    .catch(() => undefined)
}

onMounted(() => {
  fetchProviders()
  fetchProviderIdMap()
  fetchList()
})
</script>

<style scoped lang="scss">
.filter-card {
  margin-bottom: 16px;

  :deep(.el-card__body) {
    padding-bottom: 0;
  }
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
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

.model-name-row {
  display: flex;
  width: 100%;
  gap: 8px;
  align-items: center;
}

.provider-tip {
  padding: 8px 12px;
  margin-bottom: 12px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-7);
  border-radius: var(--el-border-radius-base);
}

.model-tag {
  margin: 2px 4px 2px 0;
}

.empty-text {
  color: var(--el-text-color-placeholder);
}
</style>
