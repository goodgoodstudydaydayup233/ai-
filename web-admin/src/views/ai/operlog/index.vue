<!--
AI 操作审计日志页面（只读）
@功能
  - 操作审计日志分页查询（仅本人数据，倒序展示）
  - 支持 关键字 / 状态 / 操作类型 过滤
  - 记录来源：Python 侧 OperLogMiddleware 自动采集写操作（新增/更新/删除）落库 ai_oper_log

@权限标识（由后端菜单控制）
  - ai:oper-log:list    列表
-->
<template>
  <div class="page-container">
    <!-- 筛选区 -->
    <div class="search-bar">
      <el-form :model="query" inline @keyup.enter="handleSearch">
        <el-form-item label="关键字">
          <el-input
            v-model="query.keyword"
            placeholder="模块/路径/操作人"
            clearable
            style="width: 180px"
          />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="query.status" placeholder="操作状态" clearable style="width: 130px">
            <el-option label="成功" value="0" />
            <el-option label="失败" value="1" />
          </el-select>
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="query.action" placeholder="操作类型" clearable style="width: 130px">
            <el-option label="新增" value="新增" />
            <el-option label="更新" value="更新" />
            <el-option label="删除" value="删除" />
          </el-select>
        </el-form-item>
        <!-- 所属用户筛选（仅超级管理员显示，用于查看指定用户的操作日志） -->
        <user-filter v-model="query.userId" />
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">搜索</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 操作栏 -->
    <div class="table-action-bar">
      <el-tag type="info" effect="plain">审计日志由系统自动采集，仅本人写操作记录</el-tag>
      <el-button :icon="Refresh" circle @click="fetchList" />
    </div>

    <!-- 表格 -->
    <el-table v-loading="loading" :data="list" stripe>
      <el-table-column prop="id" label="ID" width="80" align="center" />
      <el-table-column prop="username" label="操作人" width="100" align="center">
        <template #default="{ row }">{{ row.username || '-' }}</template>
      </el-table-column>
      <el-table-column prop="module" label="模块" width="110" align="center" />
      <el-table-column label="操作类型" width="100" align="center">
        <template #default="{ row }">
          <el-tag size="small" :type="actionTagType[row.action] ?? 'info'">
            {{ row.action }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="method" label="请求方式" width="90" align="center" />
      <el-table-column prop="path" label="请求路径" min-width="180" show-overflow-tooltip />
      <el-table-column label="请求参数" min-width="140" show-overflow-tooltip>
        <template #default="{ row }">
          <el-tooltip v-if="row.params" :content="row.params" placement="top" :show-after="200">
            <span class="params-text">{{ row.params }}</span>
          </el-tooltip>
          <span v-else>-</span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="80" align="center">
        <template #default="{ row }">
          <el-tag size="small" :type="row.status === '0' ? 'success' : 'danger'">
            {{ row.status === '0' ? '成功' : '失败' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="ip" label="IP" width="130" show-overflow-tooltip>
        <template #default="{ row }">{{ row.ip || '-' }}</template>
      </el-table-column>
      <el-table-column prop="duration_ms" label="耗时(ms)" width="90" align="center" />
      <el-table-column prop="created_at" label="操作时间" width="170" align="center" />
      <el-table-column label="失败原因" min-width="140" show-overflow-tooltip>
        <template #default="{ row }">
          <el-tooltip v-if="row.error_message" :content="row.error_message" placement="top" :show-after="200">
            <span class="error-text">{{ row.error_message }}</span>
          </el-tooltip>
          <span v-else>-</span>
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
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { Search, Refresh } from '@element-plus/icons-vue'
import UserFilter from '@/components/UserFilter/index.vue'
import { operLogApi, type OperLogData } from '@/api/ai/oper-log'

/** 操作类型 -> 标签颜色映射 */
const actionTagType: Record<string, 'primary' | 'success' | 'warning' | 'danger' | 'info'> = {
  新增: 'primary',
  更新: 'warning',
  删除: 'danger',
}

// ==================== 查询与列表 ====================
const loading = ref(false)
const list = ref<OperLogData[]>([])
const total = ref(0)
const query = reactive({ page: 1, pageSize: 10, keyword: '', status: '', action: '', userId: '' })

const fetchList = async () => {
  loading.value = true
  try {
    const res = await operLogApi.getOperLogList({
      page: query.page,
      pageSize: query.pageSize,
      keyword: query.keyword || undefined,
      status: query.status || undefined,
      action: query.action || undefined,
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
  query.page = 1
  query.keyword = ''
  query.status = ''
  query.action = ''
  query.userId = ''
  fetchList()
}

fetchList()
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
  margin-bottom: 16px;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.params-text,
.error-text {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}
</style>
