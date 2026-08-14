<template>
  <div class="page-container">
    <!-- 搜索栏 -->
    <div class="search-bar">
      <el-form :inline="true" :model="queryParams" @submit.prevent>
        <el-form-item v-if="isSuperAdmin" label="归属用户">
          <el-select
            v-model="queryParams.userId"
            placeholder="全部用户"
            clearable
            filterable
            style="width: 180px"
          >
            <el-option v-for="u in userOptions" :key="u.id" :label="u.username" :value="String(u.id)" />
          </el-select>
        </el-form-item>
        <el-form-item label="AI 配置">
          <el-select
            v-model="queryParams.chatConfigId"
            placeholder="全部配置"
            clearable
            filterable
            style="width: 180px"
          >
            <el-option v-for="cfg in configOptions" :key="cfg.id" :label="cfg.name" :value="cfg.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键字">
          <el-input
            v-model="queryParams.keyword"
            placeholder="记忆内容"
            clearable
            style="width: 200px"
            @keyup.enter="handleSearch"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 操作栏 -->
    <div class="table-action-bar">
      <el-button type="primary" plain :icon="Plus" v-permissions="'ai:memory:add'" @click="handleAdd">
        新增记忆
      </el-button>
      <el-button
        type="warning"
        plain
        :icon="Delete"
        v-permissions="'ai:memory:cleanup'"
        :loading="cleaning"
        @click="handleCleanup"
      >
        清理过期记忆
      </el-button>
      <el-button circle :icon="Refresh" @click="fetchList" />
    </div>

    <!-- 表格 -->
    <el-table v-loading="loading" :data="tableData" stripe>
        <el-table-column label="归属用户" width="130" show-overflow-tooltip>
          <template #default="{ row }">
            {{ userLabel(row.user_id) }}
          </template>
        </el-table-column>
        <el-table-column label="记忆内容" min-width="260" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="mem-content">{{ row.content }}</span>
          </template>
        </el-table-column>
        <el-table-column label="AI 配置" min-width="130" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.chat_config_name || configName(row.chat_config_id) || `#${row.chat_config_id}` }}
          </template>
        </el-table-column>
        <el-table-column label="向量库" width="90" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="backendTagType(row.memory_vector_backend)" effect="plain">
              {{ backendLabel(row.memory_vector_backend) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="类型" width="100" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="categoryTagType(row.category)">{{ categoryLabel(row.category) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="重要性" width="160" align="center">
          <template #default="{ row }">
            <el-progress
              :percentage="row.importance"
              :stroke-width="8"
              :color="importanceColor(row.importance)"
              :format="() => String(row.importance)"
            />
          </template>
        </el-table-column>
        <el-table-column label="来源" width="90" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="row.source === 'auto' ? 'warning' : 'info'" effect="plain">
              {{ row.source === 'auto' ? '对话抽取' : '手动' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="80" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="row.status === '0' ? 'success' : 'info'">
              {{ row.status === '0' ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="updated_at" label="更新时间" width="170" align="center" />
        <el-table-column label="操作" width="120" align="center" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" v-permissions="'ai:memory:edit'" @click="handleEdit(row)">
              编辑
            </el-button>
            <el-button link type="danger" v-permissions="'ai:memory:remove'" @click="handleDelete(row)">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :total="pagination.total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          background
          @change="fetchList"
        />
      </div>

    <!-- 新增 / 编辑弹窗 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="560px" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="formRules" label-width="90px">
        <el-form-item label="AI 配置" prop="chat_config_id">
          <el-select
            v-model="form.chat_config_id"
            placeholder="选择归属配置"
            filterable
            style="width: 100%"
            :disabled="!!editingId"
          >
            <el-option v-for="cfg in configOptions" :key="cfg.id" :label="cfg.name" :value="cfg.id" />
          </el-select>
          <div class="form-tip">记忆归属于某个 AI 配置，对话召回时按该配置生效</div>
        </el-form-item>
        <el-form-item label="记忆内容" prop="content">
          <el-input
            v-model="form.content"
            type="textarea"
            :rows="4"
            placeholder="如：用户偏好喝美式咖啡，每周四下午会询问新品"
            maxlength="2000"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="类型" prop="category">
          <el-select v-model="form.category" style="width: 100%">
            <el-option
              v-for="cat in categoryOptions"
              :key="cat.value"
              :label="cat.label"
              :value="cat.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="重要性" prop="importance">
          <el-slider v-model="form.importance" :min="0" :max="100" show-input style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSubmit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
/**
 * 长期记忆管理页
 * @description 长期记忆条目的增删改查：支持按 AI 配置 / 关键字过滤；
 * 超级管理员可查看全部用户记忆并按归属用户筛选，展示每条记忆的归属用户与 AI 配置。
 * 条目来源：对话自动抽取（source=auto）与手动维护（source=manual）；
 * 对话时按 AI 配置语义召回注入上下文，本页可查看、修正或删除。
 *
 * @路由 /ai/memory
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { Delete, Plus, Refresh, Search } from '@element-plus/icons-vue'
import {
  MEMORY_CATEGORIES,
  MEMORY_CATEGORY_LABELS,
  memoryApi,
  type MemoryData,
} from '@/api/ai/memory'
import { chatConfigApi, type ChatConfigData } from '@/api/ai/chat-config'
import { userApi, type UserVo } from '@/api/system/user'
import { useUserStore } from '@/stores/modules/user'
import config from '@/config'

const userStore = useUserStore()

/** 超级管理员：可查看全部用户的记忆并按用户筛选（与网关 isSuperAdmin 判定一致） */
const isSuperAdmin = computed(() => userStore.username === config.superAdmin)

// ==================== 查询 ====================
const loading = ref(false)
const tableData = ref<MemoryData[]>([])
const queryParams = reactive({
  chatConfigId: undefined as number | undefined,
  keyword: '',
  userId: undefined as string | undefined,
})
const pagination = reactive({ page: 1, pageSize: 10, total: 0 })

const fetchList = async () => {
  loading.value = true
  try {
    const result = await memoryApi.list({
      page: pagination.page,
      pageSize: pagination.pageSize,
      chatConfigId: queryParams.chatConfigId,
      keyword: queryParams.keyword || undefined,
      userId: isSuperAdmin.value ? queryParams.userId : undefined,
    })
    tableData.value = result.list
    pagination.total = result.total
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  pagination.page = 1
  fetchList()
}

const handleReset = () => {
  queryParams.chatConfigId = undefined
  queryParams.keyword = ''
  queryParams.userId = undefined
  handleSearch()
}

// ==================== 归属用户（管理员视角区分"哪个用户"） ====================
const userOptions = ref<UserVo[]>([])

/** 加载用户列表供管理员筛选与展示用户名映射（非管理员不加载） */
const loadUsers = async () => {
  if (!isSuperAdmin.value) return
  try {
    const result = await userApi.getUserList({ page: 1, pageSize: 100 })
    userOptions.value = result.list
  } catch {
    userOptions.value = []
  }
}

/** 记忆归属用户展示：当前登录用户显示用户名，其他用户从用户列表映射，均失败则显示 user_id */
const userLabel = (userId: string) => {
  if (!userId) return '-'
  if (userStore.userInfo && String(userStore.userInfo.id) === userId) {
    return userStore.nickname || userStore.username
  }
  return userOptions.value.find((u) => String(u.id) === userId)?.nickname || userId
}

// ==================== AI 配置选项（归属下拉 + 列展示兜底） ====================
const configOptions = ref<ChatConfigData[]>([])

const loadConfigs = async () => {
  try {
    const result = await chatConfigApi.list({ page: 1, pageSize: 100 })
    configOptions.value = result.list.filter((c) => c.status === '0')
  } catch {
    configOptions.value = []
  }
}

const configName = (id: number) => configOptions.value.find((c) => c.id === id)?.name ?? ''

// ==================== 向量库后端展示（记忆来自 Chroma / Milvus） ====================
const backendLabel = (backend?: string) =>
  backend === 'milvus' ? 'Milvus' : backend === 'chroma' ? 'Chroma' : '自动'

const backendTagType = (backend?: string): 'primary' | 'warning' | 'info' =>
  backend === 'milvus' ? 'primary' : backend === 'chroma' ? 'warning' : 'info'

// ==================== 类型 / 重要性展示 ====================
const categoryOptions = MEMORY_CATEGORIES.map((value) => ({
  value,
  label: MEMORY_CATEGORY_LABELS[value],
}))

const categoryLabel = (category: string) =>
  MEMORY_CATEGORY_LABELS[category as keyof typeof MEMORY_CATEGORY_LABELS] ?? category

const categoryTagType = (category: string): 'success' | 'primary' | 'warning' | 'info' => {
  const map: Record<string, 'success' | 'primary' | 'warning' | 'info'> = {
    user_profile: 'success',
    preference: 'warning',
    fact: 'primary',
    general: 'info',
  }
  return map[category] ?? 'info'
}

const importanceColor = (importance: number) => {
  if (importance >= 80) return '#f56c6c'
  if (importance >= 50) return '#e6a23c'
  return '#67c23a'
}

// ==================== 新增 / 编辑 ====================
const dialogVisible = ref(false)
const dialogTitle = computed(() => (editingId.value ? '编辑记忆' : '新增记忆'))
const editingId = ref<number | null>(null)
const saving = ref(false)
const formRef = ref<FormInstance>()

const form = reactive({
  chat_config_id: undefined as number | undefined,
  content: '',
  category: 'general',
  importance: 50,
})

const formRules = {
  chat_config_id: [{ required: true, message: '请选择 AI 配置', trigger: 'change' }],
  content: [
    { required: true, message: '请输入记忆内容', trigger: 'blur' },
    { min: 1, max: 2000, message: '长度 1-2000 字符', trigger: 'blur' },
  ],
  category: [{ required: true, message: '请选择类型', trigger: 'change' }],
}

const handleAdd = () => {
  editingId.value = null
  form.chat_config_id = configOptions.value[0]?.id
  form.content = ''
  form.category = 'general'
  form.importance = 50
  dialogVisible.value = true
}

const handleEdit = (row: MemoryData) => {
  editingId.value = row.id
  form.chat_config_id = row.chat_config_id
  form.content = row.content
  form.category = row.category
  form.importance = row.importance
  dialogVisible.value = true
}

const handleSubmit = async () => {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  if (!form.chat_config_id) {
    ElMessage.warning('请选择 AI 配置')
    return
  }
  saving.value = true
  try {
    if (editingId.value) {
      await memoryApi.update(editingId.value, {
        content: form.content.trim(),
        category: form.category,
        importance: form.importance,
      })
      ElMessage.success('记忆已更新')
    } else {
      await memoryApi.create({
        chat_config_id: form.chat_config_id,
        content: form.content.trim(),
        category: form.category,
        importance: form.importance,
      })
      ElMessage.success('记忆已新增')
    }
    dialogVisible.value = false
    fetchList()
  } finally {
    saving.value = false
  }
}

// ==================== 删除 ====================
const handleDelete = (row: MemoryData) => {
  ElMessageBox.confirm('确认删除该条记忆？删除后对话将不再召回此信息。', '删除确认', {
    type: 'warning',
    confirmButtonText: '删除',
    cancelButtonText: '取消',
  })
    .then(async () => {
      await memoryApi.remove(row.id)
      ElMessage.success('删除成功')
      fetchList()
    })
    .catch(() => undefined)
}

// ==================== 清理过期记忆 ====================
const cleaning = ref(false)

const handleCleanup = () => {
  ElMessageBox.confirm(
    '将清理所有超过保留天数的记忆（AI 配置中「保存时间」为 0=永久保留 的不受影响），确认继续？',
    '清理过期记忆',
    { type: 'warning', confirmButtonText: '立即清理', cancelButtonText: '取消' },
  )
    .then(async () => {
      cleaning.value = true
      try {
        const result = await memoryApi.cleanup()
        ElMessage.success(result.message || '清理完成')
        fetchList()
      } finally {
        cleaning.value = false
      }
    })
    .catch(() => undefined)
}

onMounted(() => {
  fetchList()
  loadConfigs()
  loadUsers()
})
</script>

<style lang="scss" scoped>
.search-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
  margin-bottom: 16px;

  :deep(.el-form-item) {
    margin-bottom: 0;
  }
}

.table-action-bar {
  display: flex;
  gap: 12px;
  align-items: center;
  margin-bottom: 16px;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.mem-content {
  font-size: 13px;
  color: var(--el-text-color-primary);
}

.form-tip {
  width: 100%;
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.4;
  color: var(--el-text-color-secondary);
}
</style>
