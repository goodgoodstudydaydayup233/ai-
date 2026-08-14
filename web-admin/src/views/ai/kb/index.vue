<!--
AI 知识库管理页面
@功能
  - 知识库分页列表（创建时间倒序）
  - 新建 / 编辑 / 删除知识库（删除级联清理向量库/物理文件/文档记录/关联配置）
  - 向指定知识库上传文档（按知识库分目录存储，异步解析向量化）
  - 查看知识库文档列表，支持 下载 / 重命名 / 删除 文档
  - 支持「共享级」知识库（平台公共资产，全员可检索使用；仅超级管理员可创建/维护，可存在多个）

@权限标识（由后端菜单控制）
  - ai:kb:list    列表/文档列表
  - ai:kb:add     新增知识库
  - ai:kb:edit    修改知识库 / 文档重命名 / 删除文档
  - ai:kb:remove  删除知识库
  - ai:kb:upload  上传文档
-->
<template>
  <div class="page-container">
    <!-- 筛选区（仅超级管理员：可按所属用户查看） -->
    <div v-if="isSuperAdmin" class="search-bar">
      <el-form :inline="true" :model="query" @submit.prevent>
        <user-filter v-model="query.userId" />
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 操作栏 -->
    <div class="table-action-bar">
      <div>
        <el-button
          type="primary"
          plain
          :icon="Plus"
          v-permissions="'ai:kb:add'"
          @click="openCreateDialog"
        >
          新建知识库
        </el-button>
      </div>
      <el-button circle :icon="Refresh" @click="fetchKbList" />
    </div>

    <!-- 知识库表格 -->
    <el-table v-loading="loading" :data="list" stripe>
      <el-table-column prop="id" label="ID" width="80" align="center" />
      <el-table-column label="作用域" width="90" align="center">
        <template #default="{ row }">
          <el-tag size="small" :type="row.scope === 'shared' ? 'primary' : 'info'">
            {{ row.scope === 'shared' ? '共享级' : '用户级' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="name" label="知识库名称" min-width="150" show-overflow-tooltip />
      <el-table-column prop="description" label="描述" min-width="220" show-overflow-tooltip>
        <template #default="{ row }">
          <span>{{ row.description || '-' }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="file_count" label="文档数" width="100" align="center">
        <template #default="{ row }">
          <el-tag size="small" :type="row.file_count > 0 ? 'primary' : 'info'">
            {{ row.file_count }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="向量库" width="100" align="center">
        <template #default="{ row }">
          <el-tag size="small" :type="row.vector_backend === 'milvus' ? 'primary' : 'success'">
            {{ backendLabel(row.vector_backend) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="170" align="center" />
      <el-table-column label="操作" width="260" align="center" fixed="right">
        <template #default="{ row }">
          <!-- 共享级知识库仅超级管理员可维护；用户级按正常权限 -->
          <el-tooltip v-if="isSuperAdmin || row.scope !== 'shared'" content="上传文档" placement="top">
            <el-button
              link
              type="primary"
              :icon="UploadFilled"
              v-permissions="'ai:kb:upload'"
              @click="openUploadDialog(row)"
            />
          </el-tooltip>
          <!-- 文档列表全员可查看（共享级只读） -->
          <el-tooltip content="文档列表" placement="top">
            <el-button
              link
              type="success"
              :icon="Document"
              v-permissions="'ai:kb:list'"
              @click="openDocDialog(row)"
            />
          </el-tooltip>
          <el-tooltip v-if="isSuperAdmin || row.scope !== 'shared'" content="编辑" placement="top">
            <el-button
              link
              type="warning"
              :icon="Edit"
              v-permissions="'ai:kb:edit'"
              @click="openEditDialog(row)"
            />
          </el-tooltip>
          <el-tooltip v-if="isSuperAdmin || row.scope !== 'shared'" content="删除" placement="top">
            <el-button
              link
              type="danger"
              :icon="Delete"
              v-permissions="'ai:kb:remove'"
              @click="handleDeleteKb(row)"
            />
          </el-tooltip>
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
        @size-change="fetchKbList"
        @current-change="fetchKbList"
      />
    </div>

    <!-- 新建/编辑知识库弹窗 -->
    <el-dialog v-model="formVisible" :title="editingId ? '编辑知识库' : '新建知识库'" width="480px" append-to-body>
      <el-form ref="createFormRef" :model="createForm" :rules="createRules" label-width="80px">
        <el-form-item label="名称" prop="name">
          <el-input v-model="createForm.name" placeholder="请输入知识库名称" maxlength="100" />
        </el-form-item>
        <el-form-item label="描述" prop="description">
          <el-input
            v-model="createForm.description"
            type="textarea"
            :rows="3"
            placeholder="请输入知识库描述（可选）"
            maxlength="500"
          />
        </el-form-item>
        <!-- 作用域：仅超级管理员可创建共享级（创建后不可修改）；普通用户固定用户级 -->
        <el-form-item v-if="isSuperAdmin && !editingId" label="作用域" prop="scope">
          <el-radio-group v-model="createForm.scope">
            <el-radio value="user">用户级</el-radio>
            <el-radio value="shared">共享级</el-radio>
          </el-radio-group>
          <div class="backend-hint">共享级知识库为平台公共资产，全员可检索使用，仅超级管理员可上传/维护文档；可存在多个共享级知识库</div>
        </el-form-item>
        <el-form-item v-if="!editingId" label="向量库" prop="vectorBackend">
          <div style="width: 100%">
            <el-radio-group v-model="createForm.vectorBackend" :disabled="backendLoading">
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
            <div class="backend-hint">
              <template v-if="backendLoading">正在探测向量库可用性…</template>
              <template v-else-if="!createForm.vectorBackend">没有可用的向量库后端，请检查环境后重试</template>
              <template v-else>该知识库的向量数据将存储于 {{ backendLabel(createForm.vectorBackend) }}，创建后不可更改</template>
            </div>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取 消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">确 定</el-button>
      </template>
    </el-dialog>

    <!-- 上传文档弹窗 -->
    <el-dialog v-model="uploadVisible" :title="`上传文档 - ${currentKb?.name ?? ''}`" width="520px" append-to-body>
      <el-upload
        drag
        :auto-upload="false"
        :limit="1"
        :on-change="onFileChange"
        :on-remove="onFileRemove"
        accept=".pdf,.doc,.docx,.md,.txt,.markdown"
      >
        <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
        <div class="el-upload__text">拖拽文件到此处，或<em>点击选择文件</em></div>
        <template #tip>
          <div class="el-upload__tip">支持 PDF / Word / Markdown / TXT 文档，单文件不超过 100MB</div>
        </template>
      </el-upload>
      <template #footer>
        <el-button @click="uploadVisible = false">取 消</el-button>
        <el-button type="primary" :loading="submitting" :disabled="!selectedFile" @click="submitUpload">
          上传
        </el-button>
      </template>
    </el-dialog>

    <!-- 文档列表弹窗 -->
    <el-dialog v-model="docVisible" :title="`文档列表 - ${currentKb?.name ?? ''}`" width="820px" append-to-body>
      <el-table v-loading="docLoading" :data="docList" stripe>
        <el-table-column prop="id" label="ID" width="70" align="center" />
        <el-table-column prop="file_name" label="文件名" min-width="200" show-overflow-tooltip />
        <el-table-column prop="file_size" label="大小" width="100" align="center">
          <template #default="{ row }">{{ formatSize(row.file_size) }}</template>
        </el-table-column>
        <el-table-column prop="parse_status" label="解析状态" width="110" align="center">
          <template #default="{ row }">
            <el-tooltip v-if="row.parse_detail" :content="row.parse_detail" placement="top" :show-after="200">
              <el-tag size="small" :type="parseStatusMap[row.parse_status]?.type ?? 'info'">
                {{ parseStatusMap[row.parse_status]?.label ?? row.parse_status }}
              </el-tag>
            </el-tooltip>
            <el-tag v-else size="small" :type="parseStatusMap[row.parse_status]?.type ?? 'info'">
              {{ parseStatusMap[row.parse_status]?.label ?? row.parse_status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="上传时间" width="170" align="center" />
        <el-table-column label="操作" width="170" align="center">
          <template #default="{ row }">
            <el-tooltip content="下载" placement="top">
              <el-button link type="primary" :icon="Download" @click="handleDownloadDoc(row)" />
            </el-tooltip>
            <!-- 共享级知识库文档仅超级管理员可重命名/删除，其余人员只读 -->
            <el-tooltip v-if="canMaintainCurrentKb" content="重命名" placement="top">
              <el-button link type="warning" :icon="EditPen" @click="openRenameDialog(row)" />
            </el-tooltip>
            <el-tooltip v-if="canMaintainCurrentKb" content="删除" placement="top">
              <el-button link type="danger" :icon="Delete" @click="handleDeleteDoc(row)" />
            </el-tooltip>
          </template>
        </el-table-column>
      </el-table>
      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="docQuery.page"
          v-model:page-size="docQuery.pageSize"
          :total="docTotal"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next"
          background
          @size-change="fetchDocList"
          @current-change="fetchDocList"
        />
      </div>
    </el-dialog>

    <!-- 重命名文档弹窗 -->
    <el-dialog v-model="renameVisible" title="重命名文档" width="420px" append-to-body>
      <el-form :model="renameForm" label-width="70px" @submit.prevent>
        <el-form-item label="文件名">
          <el-input
            v-model="renameForm.file_name"
            placeholder="请输入新文件名（保留原扩展名）"
            maxlength="255"
            @keyup.enter="submitRename"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="renameVisible = false">取 消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitRename">确 定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type UploadFile } from 'element-plus'
import {
  Plus,
  Refresh,
  Search,
  UploadFilled,
  Document,
  Edit,
  Delete,
  Download,
  EditPen,
} from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/modules/user'
import config from '@/config'
import UserFilter from '@/components/UserFilter/index.vue'
import { kbApi, type KbData, type KbDocumentData } from '@/api/ai/kb'

const userStore = useUserStore()
/** 超级管理员：可创建/维护共享级知识库及其文档（与网关 isSuperAdmin 判定一致） */
const isSuperAdmin = computed(() => userStore.username === config.superAdmin)

/** 向量库后端选项（可用性由服务端实时探测，创建知识库时禁用不可用项） */
interface BackendOption {
  value: 'milvus' | 'chroma'
  label: string
  available: boolean
  reason: string | null
}

/** 向量库后端展示名（列表列 / 提示文案共用） */
const backendLabel = (value?: string): string =>
  value === 'milvus' ? 'Milvus' : value === 'chroma' ? 'Chroma' : '自动'

/** 创建知识库弹窗的向量库后端选项与探测状态 */
const backendOptions = ref<BackendOption[]>([])
const backendLoading = ref(false)

/** 探测两个向量库后端可用性：不可用的禁用并展示原因，默认选中首个可用后端 */
const loadVectorBackends = async () => {
  backendLoading.value = true
  try {
    const res = await kbApi.getVectorBackends()
    backendOptions.value = [
      { value: 'milvus', label: 'Milvus', available: res.milvus.available, reason: res.milvus.reason },
      { value: 'chroma', label: 'Chroma', available: res.chroma.available, reason: res.chroma.reason },
    ]
    const firstAvailable = backendOptions.value.find((o) => o.available)
    createForm.vectorBackend = firstAvailable?.value ?? undefined
  } finally {
    backendLoading.value = false
  }
}

/** 解析状态展示映射 */
const parseStatusMap: Record<string, { label: string; type: 'primary' | 'success' | 'warning' | 'danger' | 'info' }> = {
  pending: { label: '待解析', type: 'primary' },
  parsing: { label: '解析中', type: 'warning' },
  success: { label: '已就绪', type: 'success' },
  failed: { label: '解析失败', type: 'danger' },
}

/** 文件大小格式化 */
const formatSize = (bytes: number): string => {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(1024))
  return `${(bytes / Math.pow(1024, i)).toFixed(i === 0 ? 0 : 1)} ${units[i]}`
}

/** 触发浏览器下载（兼容 http.download 的 blob/响应两种返回形态） */
const triggerDownload = (res: unknown, fileName: string) => {
  const blob = res instanceof Blob ? res : (res as { data?: Blob }).data
  if (!blob) return
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  link.click()
  URL.revokeObjectURL(url)
}

// ==================== 知识库列表 ====================
const loading = ref(false)
const list = ref<KbData[]>([])
const total = ref(0)
const query = reactive({ page: 1, pageSize: 10, userId: '' })

const fetchKbList = async () => {
  loading.value = true
  try {
    const res = await kbApi.getKbList({
      page: query.page,
      pageSize: query.pageSize,
      userId: query.userId || undefined,
    })
    list.value = res.list
    total.value = res.total
  } finally {
    loading.value = false
  }
}
fetchKbList()

/** 按用户筛选：跳回第一页并刷新 */
const handleSearch = () => {
  query.page = 1
  fetchKbList()
}

/** 重置筛选：清空所属用户并刷新 */
const handleReset = () => {
  query.userId = ''
  query.page = 1
  fetchKbList()
}

// ==================== 新建 / 编辑知识库 ====================
const formVisible = ref(false)
const editingId = ref<number | null>(null)
const submitting = ref(false)
const createFormRef = ref<FormInstance>()
const createForm = reactive({
  name: '',
  description: '',
  scope: 'user',
  vectorBackend: undefined as string | undefined,
})
const createRules = {
  name: [{ required: true, message: '请输入知识库名称', trigger: 'blur' }],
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
  vectorBackend: [{ required: true, message: '请选择向量库后端', trigger: 'change' }],
}

const openCreateDialog = () => {
  editingId.value = null
  createForm.name = ''
  createForm.description = ''
  createForm.scope = 'user'
  formVisible.value = true
  // 探测向量库可用性：不可用项禁用并提示原因，默认选中首个可用后端
  loadVectorBackends()
}

const openEditDialog = (row: KbData) => {
  editingId.value = row.id
  createForm.name = row.name
  createForm.description = row.description ?? ''
  formVisible.value = true
}

const submitForm = async () => {
  const valid = await createFormRef.value?.validate().catch(() => false)
  if (!valid) return
  submitting.value = true
  try {
    const payload = {
      name: createForm.name.trim(),
      description: createForm.description.trim() || undefined,
      // 仅创建时携带作用域与向量库后端（创建后不可修改）
      scope: editingId.value ? undefined : createForm.scope,
      vector_backend: editingId.value ? undefined : createForm.vectorBackend,
    }
    if (editingId.value) {
      await kbApi.updateKb(editingId.value, payload)
      ElMessage.success('保存成功')
    } else {
      await kbApi.createKb(payload)
      ElMessage.success('创建成功')
    }
    formVisible.value = false
    fetchKbList()
  } finally {
    submitting.value = false
  }
}

// ==================== 删除知识库 ====================
const handleDeleteKb = (row: KbData) => {
  ElMessageBox.confirm(
    `确定删除知识库「${row.name}」吗？将同步删除其 ${row.file_count} 个文档的向量数据、原始文件，并清理 AI 配置中的关联引用，此操作不可恢复。`,
    '删除确认',
    { type: 'warning', confirmButtonText: '删 除', cancelButtonText: '取 消' },
  )
    .then(async () => {
      const res = await kbApi.deleteKb(row.id)
      ElMessage.success(`删除成功${res.updated_configs ? `，已清理 ${res.updated_configs} 个配置的关联引用` : ''}`)
      fetchKbList()
    })
    .catch(() => undefined)
}

// ==================== 上传文档 ====================
const uploadVisible = ref(false)
const currentKb = ref<KbData | null>(null)
const selectedFile = ref<File | null>(null)

/** 当前知识库是否可维护（共享级仅超级管理员可上传/重命名/删除文档，其余人员只读） */
const canMaintainCurrentKb = computed(
  () => isSuperAdmin.value || currentKb.value?.scope !== 'shared',
)

const openUploadDialog = (row: KbData) => {
  currentKb.value = row
  selectedFile.value = null
  uploadVisible.value = true
}

const onFileChange = (file: UploadFile) => {
  selectedFile.value = (file.raw as File) ?? null
}

const onFileRemove = () => {
  selectedFile.value = null
}

const submitUpload = async () => {
  if (!currentKb.value || !selectedFile.value) return
  submitting.value = true
  try {
    await kbApi.uploadDocument(currentKb.value.id, selectedFile.value)
    ElMessage.success('上传成功')
    uploadVisible.value = false
    fetchKbList()
  } finally {
    submitting.value = false
  }
}

// ==================== 文档列表 ====================
const docVisible = ref(false)
const docLoading = ref(false)
const docList = ref<KbDocumentData[]>([])
const docTotal = ref(0)
const docQuery = reactive({ page: 1, pageSize: 10 })

const openDocDialog = (row: KbData) => {
  currentKb.value = row
  docQuery.page = 1
  docVisible.value = true
  fetchDocList()
}

const fetchDocList = async () => {
  if (!currentKb.value) return
  docLoading.value = true
  try {
    const res = await kbApi.getDocumentList(currentKb.value.id, {
      page: docQuery.page,
      pageSize: docQuery.pageSize,
    })
    docList.value = res.list
    docTotal.value = res.total
  } finally {
    docLoading.value = false
  }
}

// ==================== 下载 / 重命名 / 删除文档 ====================
const handleDownloadDoc = async (row: KbDocumentData) => {
  try {
    const res = await kbApi.downloadDocument(row.id)
    triggerDownload(res, row.file_name || `文档_${row.id}`)
  } catch {
    /* 全局拦截器已提示 */
  }
}

const renameVisible = ref(false)
/** 当前待重命名文档 id（在 openRenameDialog 时记录，提交时使用） */
const renamingDocId = ref<number | null>(null)
const renameForm = reactive({ file_name: '' })

const openRenameDialog = (row: KbDocumentData) => {
  renamingDocId.value = row.id
  renameForm.file_name = row.file_name
  renameVisible.value = true
}

const submitRename = async () => {
  if (renamingDocId.value === null) return
  const name = renameForm.file_name.trim()
  if (!name) {
    ElMessage.warning('请输入文件名')
    return
  }
  submitting.value = true
  try {
    await kbApi.renameDocument(renamingDocId.value, name)
    ElMessage.success('重命名成功')
    renameVisible.value = false
    fetchDocList()
    fetchKbList()
  } finally {
    submitting.value = false
  }
}

const handleDeleteDoc = (row: KbDocumentData) => {
  ElMessageBox.confirm(
    `确定删除文档「${row.file_name}」吗？将同步清理其向量数据与原始文件，此操作不可恢复。`,
    '删除确认',
    { type: 'warning', confirmButtonText: '删 除', cancelButtonText: '取 消' },
  )
    .then(async () => {
      await kbApi.deleteDocument(row.id)
      ElMessage.success('删除成功')
      fetchDocList()
      fetchKbList()
    })
    .catch(() => undefined)
}
</script>

<style scoped lang="scss">
.page-container {
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.table-action-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.backend-hint {
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--el-text-color-secondary);
}
</style>
