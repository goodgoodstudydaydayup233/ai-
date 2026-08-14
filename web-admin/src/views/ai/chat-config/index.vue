<template>
  <chat-config-editor v-if="isEditor" />
  <div v-else class="page-container">
    <!-- 搜索栏 -->
    <div class="search-bar">
      <el-form :inline="true" :model="queryParams" @submit.prevent>
        <el-form-item label="关键字">
          <el-input
            v-model="queryParams.keyword"
            placeholder="名称 / 人设"
            clearable
            style="width: 200px"
            @keyup.enter="handleSearch"
          />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="queryParams.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="启用" value="0" />
            <el-option label="停用" value="1" />
          </el-select>
        </el-form-item>
        <!-- 所属用户筛选（仅超级管理员显示，用于查看指定用户的 AI 配置） -->
        <user-filter v-model="queryParams.userId" />
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 操作栏 -->
    <div class="table-action-bar">
      <el-button
        type="primary"
        plain
        :icon="Plus"
        v-permissions="'ai:chat:add'"
        @click="handleAdd"
      >
        新增 AI 配置
      </el-button>
      <el-button circle :icon="Refresh" @click="fetchList" />
    </div>

    <!-- 表格 -->
    <el-table v-loading="loading" :data="tableData" stripe>
        <el-table-column prop="name" label="名称" min-width="140" show-overflow-tooltip>
          <template #default="{ row }">
            <span>{{ row.name }}</span>
            <el-tag v-if="row.is_default" size="small" type="success" class="default-tag">默认</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="所属用户" width="120" align="center">
          <template #default="{ row }">
            <span v-if="row.username">{{ row.username }}</span>
            <span v-else class="empty-text">-</span>
          </template>
        </el-table-column>
        <el-table-column label="人设" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">{{ row.system_prompt }}</template>
        </el-table-column>
        <el-table-column prop="memory_rounds" label="记忆轮数" width="90" align="center">
          <template #default="{ row }">{{ row.memory_rounds || '不记忆' }}</template>
        </el-table-column>
        <el-table-column label="关联知识库" min-width="160">
          <template #default="{ row }">
            <template v-if="row.kb_names.length">
              <el-tooltip :content="row.kb_names.join('、')" placement="top">
                <span class="kb-names">{{ row.kb_names.join('、') }}</span>
              </el-tooltip>
            </template>
            <span v-else class="empty-text">-</span>
          </template>
        </el-table-column>
        <el-table-column label="长期记忆" width="90" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="row.has_long_memory ? 'primary' : 'info'">
              {{ row.has_long_memory ? '是' : '否' }}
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
        <el-table-column label="操作" width="190" align="center" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="!row.is_default"
              link
              type="success"
              v-permissions="'ai:chat:edit'"
              @click="handleSetDefault(row)"
            >
              设默认
            </el-button>
            <el-button link type="primary" v-permissions="'ai:chat:edit'" @click="handleEdit(row)">
              编辑
            </el-button>
            <el-button link type="danger" v-permissions="'ai:chat:remove'" @click="handleDelete(row)">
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
  </div>
</template>

<script setup lang="ts">
/**
 * AI 配置管理列表页
 * @description 列表查询 + 设默认/删除；新增与编辑跳转独立页面（editor.vue）边配边聊。
 * 数据经 Node 网关（/ai/chat-configs）透传 Python 服务，按用户隔离。
 *
 * @路由
 * - /ai/chat-config            列表
 * - /ai/chat-config?mode=add   新增（editor 视图）
 * - /ai/chat-config?mode=edit&id=xx  编辑（editor 视图）
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh, Search } from '@element-plus/icons-vue'
import { chatConfigApi, type ChatConfigData } from '@/api/ai/chat-config'
import UserFilter from '@/components/UserFilter/index.vue'
import ChatConfigEditor from './editor.vue'

const route = useRoute()
const router = useRouter()

// 独立编辑页视图（query 切换）
const isEditor = computed(() => route.query.mode === 'add' || route.query.mode === 'edit')

// ==================== 查询 ====================
const loading = ref(false)
const tableData = ref<ChatConfigData[]>([])
const queryParams = reactive({ keyword: '', status: '', userId: '' })
const pagination = reactive({ page: 1, pageSize: 10, total: 0 })

const fetchList = async () => {
  loading.value = true
  try {
    const result = await chatConfigApi.list({
      page: pagination.page,
      pageSize: pagination.pageSize,
      keyword: queryParams.keyword || undefined,
      status: queryParams.status || undefined,
      userId: queryParams.userId || undefined,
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
  queryParams.keyword = ''
  queryParams.status = ''
  queryParams.userId = ''
  handleSearch()
}

// ==================== 跳转独立编辑页 ====================
const handleAdd = () => {
  router.push({ path: '/ai/chat-config', query: { mode: 'add' } })
}

const handleEdit = (row: ChatConfigData) => {
  router.push({ path: '/ai/chat-config', query: { mode: 'edit', id: row.id } })
}

// ==================== 设为默认 / 删除 ====================
const handleSetDefault = async (row: ChatConfigData) => {
  try {
    await chatConfigApi.update(row.id, { is_default: true })
    ElMessage.success(`已将「${row.name}」设为默认配置`)
    fetchList()
  } catch {
    /* 全局错误提示 */
  }
}

const handleDelete = (row: ChatConfigData) => {
  const suffix = row.is_default ? '（默认配置删除后将自动回退为最新启用配置）' : ''
  ElMessageBox.confirm(`确认删除 AI 配置「${row.name}」？${suffix}`, '删除确认', {
    type: 'warning',
    confirmButtonText: '删除',
    cancelButtonText: '取消',
  })
    .then(async () => {
      await chatConfigApi.remove(row.id)
      ElMessage.success('删除成功')
      fetchList()
    })
    .catch(() => undefined)
}

onMounted(() => {
  fetchList()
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

.default-tag {
  margin-left: 6px;
}

.kb-names {
  font-size: 13px;
  color: var(--el-text-color-primary);
}

.empty-text {
  color: var(--el-text-color-placeholder);
}
</style>
