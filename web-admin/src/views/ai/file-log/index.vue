<!--
AI 文件日志查看页面（只读）
@功能
  - 查看 Python AI 服务运行日志 logs/app.log（tail 读取最近 N 行）
  - 支持 行数 / 日志级别 / 关键词 过滤，一键刷新
  - 可选自动刷新（默认 30s），便于持续观察运行状态

@权限标识（由后端菜单控制）
  - ai:file-log:list    查看文件日志
-->
<template>
  <div class="page-container">
    <!-- 筛选区 -->
    <div class="search-bar">
      <el-form :model="query" inline @keyup.enter="fetchLogs">
        <el-form-item label="行数">
          <el-select v-model="query.lines" style="width: 110px">
            <el-option v-for="n in [100, 200, 500, 1000, 2000]" :key="n" :label="n" :value="n" />
          </el-select>
        </el-form-item>
        <el-form-item label="级别">
          <el-select v-model="query.level" placeholder="全部" clearable style="width: 130px">
            <el-option label="DEBUG" value="DEBUG" />
            <el-option label="INFO" value="INFO" />
            <el-option label="WARNING" value="WARNING" />
            <el-option label="ERROR" value="ERROR" />
            <el-option label="CRITICAL" value="CRITICAL" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input
            v-model="query.keyword"
            placeholder="按内容过滤（如路径/模块名）"
            clearable
            style="width: 200px"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="fetchLogs">搜索</el-button>
          <el-button :icon="Refresh" @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 元信息与操作栏 -->
    <div class="table-action-bar">
      <div class="meta-info">
        <el-tag type="info" effect="plain">{{ data?.file ?? '-' }}</el-tag>
        <span class="meta-text">大小：{{ formatSize(data?.size ?? 0) }}</span>
        <span class="meta-text">显示 {{ data?.total ?? 0 }} 行</span>
        <span class="meta-text">{{ data?.lines?.length ? '读取自文件尾部' : '' }}</span>
      </div>
      <div class="actions">
        <span class="auto-refresh">
          自动刷新
          <el-switch v-model="autoRefresh" />
        </span>
        <el-button :icon="Refresh" circle :loading="loading" @click="fetchLogs" />
      </div>
    </div>

    <!-- 日志表格 -->
    <el-table v-loading="loading" :data="displayLines" stripe size="small" height="calc(100vh - 320px)">
      <el-table-column label="#" type="index" width="60" align="center" />
      <el-table-column label="级别" width="110" align="center">
        <template #default="{ row }">
          <el-tag v-if="row.level" size="small" :type="row.type">{{ row.level }}</el-tag>
          <span v-else>-</span>
        </template>
      </el-table-column>
      <el-table-column label="日志内容" min-width="300" show-overflow-tooltip>
        <template #default="{ row }">
          <span class="log-line">{{ row.content }}</span>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { Search, Refresh } from '@element-plus/icons-vue'
import { fileLogApi, type FileLogData } from '@/api/ai/file-log'

/** 日志级别 -> 标签颜色 */
type TagType = 'primary' | 'success' | 'warning' | 'danger' | 'info'
const LEVEL_TYPE: Record<string, TagType> = {
  DEBUG: 'info',
  INFO: 'primary',
  WARNING: 'warning',
  ERROR: 'danger',
  CRITICAL: 'danger',
}

/** 从日志行提取级别（行格式：时间 | 级别 | 模块 | 消息） */
const parseLevel = (line: string): { level: string; type: TagType } => {
  const match = line.match(/\s\|\s([A-Z]+)\s\|/)
  const level = match?.[1] ?? ''
  return { level, type: LEVEL_TYPE[level] ?? 'info' }
}

/** 文件大小格式化 */
const formatSize = (bytes: number): string => {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(1024))
  return `${(bytes / Math.pow(1024, i)).toFixed(i === 0 ? 0 : 1)} ${units[i]}`
}

// ==================== 查询 ====================
const loading = ref(false)
const data = ref<FileLogData | null>(null)
const query = reactive({ lines: 200, keyword: '', level: '' })

/** 展示行（附带解析出的级别） */
const displayLines = computed(() =>
  (data.value?.lines ?? []).map((line) => {
    const { level, type } = parseLevel(line)
    return { content: line, level, type }
  }),
)

const fetchLogs = async () => {
  loading.value = true
  try {
    data.value = await fileLogApi.getFileLogs({
      lines: query.lines,
      keyword: query.keyword || undefined,
      level: query.level || undefined,
    })
  } finally {
    loading.value = false
  }
}

const handleReset = () => {
  query.lines = 200
  query.keyword = ''
  query.level = ''
  fetchLogs()
}

// ==================== 自动刷新 ====================
const autoRefresh = ref(false)
const AUTO_REFRESH_INTERVAL = 30_000
let timer: number | undefined

const stopTimer = () => {
  if (timer !== undefined) {
    window.clearInterval(timer)
    timer = undefined
  }
}

// 自动刷新开关变化时启停定时器
watch(autoRefresh, (val) => {
  if (val) {
    if (timer === undefined) {
      timer = window.setInterval(() => {
        if (!loading.value) fetchLogs()
      }, AUTO_REFRESH_INTERVAL)
    }
  } else {
    stopTimer()
  }
})

// 组件卸载时清理定时器
onBeforeUnmount(stopTimer)

fetchLogs()
</script>

<style scoped lang="scss">
.page-container {
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
  height: 100%;
  box-sizing: border-box;
}

.table-action-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.meta-info {
  display: flex;
  align-items: center;
  gap: 12px;
}

.meta-text {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.auto-refresh {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--el-text-color-regular);
}

.log-line {
  font-family: 'JetBrains Mono', Consolas, 'Courier New', monospace;
  font-size: 12px;
  white-space: pre;
}
</style>
