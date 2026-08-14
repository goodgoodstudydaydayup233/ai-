<!--
AI 领域统计页面
@功能
  - 统计总览：知识库/文档/模型配置/AI配置/记忆/联网搜索配置/操作日志数量（快照）
    + 对话/联网搜索/知识库检索次数（事件型），普通用户看本人，超管看全局
  - 事件型指标近 N 日趋势图（echarts 折线图）
  - 按用户统计表格（仅超管可见）
@权限标识（由后端菜单控制）
  - ai:stats:list    统计总览/趋势/按用户
@数据来源
  - 均为 ai-server 自身领域数据，不涉及网关侧系统数据
-->
<template>
  <div class="page-container">
    <!-- 标题与维度说明 -->
    <div class="page-header">
      <div class="header-left">
        <h2 class="page-title">AI 统计</h2>
        <el-tag size="small" :type="summary?.scope === 'global' ? 'warning' : 'info'" effect="plain">
          {{ summary?.scope === 'global' ? '全局维度（超级管理员）' : '本人维度' }}
        </el-tag>
      </div>
      <el-button :icon="Refresh" circle @click="loadAll" />
    </div>

    <!-- 事件型指标（对话/联网搜索/知识库检索次数） -->
    <div class="event-cards">
      <div class="event-card event-card--primary">
        <div class="event-label">AI 对话总次数</div>
        <div class="event-value">{{ summary?.event.chat_total ?? '-' }}</div>
        <div class="event-desc">正常完成计次，中断不计</div>
      </div>
      <div class="event-card event-card--success">
        <div class="event-label">联网搜索总次数</div>
        <div class="event-value">{{ summary?.event.web_search_total ?? '-' }}</div>
        <div class="event-desc">对话中实际执行联网检索</div>
      </div>
      <div class="event-card event-card--warning">
        <div class="event-label">知识库检索总次数</div>
        <div class="event-value">{{ summary?.event.kb_search_total ?? '-' }}</div>
        <div class="event-desc">对话中实际执行向量检索</div>
      </div>
      <div class="event-card event-card--danger">
        <div class="event-label">文件总大小</div>
        <div class="event-value">{{ formatBytes(summary?.snapshot.document_size_total) }}</div>
        <div class="event-desc">{{ summary?.snapshot.document_total ?? 0 }} 份文档</div>
      </div>
    </div>

    <!-- 资源概览（快照型指标） -->
    <div class="section-card">
      <div class="section-title">资源概览</div>
      <div class="stat-grid">
        <div class="stat-item">
          <div class="stat-label">知识库</div>
          <div class="stat-value">{{ snapshot.kb_total }}</div>
          <div class="stat-sub">用户级 {{ snapshot.kb_user }} / 共享级 {{ snapshot.kb_shared }}</div>
        </div>
        <div class="stat-item">
          <div class="stat-label">文档</div>
          <div class="stat-value">{{ snapshot.document_total }}</div>
          <div class="stat-sub">
            成功 {{ snapshot.document_success }} / 失败 {{ snapshot.document_failed }}
          </div>
          <div class="stat-sub" v-if="snapshot.document_parsing || snapshot.document_pending">
            解析中 {{ snapshot.document_parsing }} / 待解析 {{ snapshot.document_pending }}
          </div>
        </div>
        <div class="stat-item">
          <div class="stat-label">模型配置</div>
          <div class="stat-value">{{ snapshot.model_config_total }}</div>
          <div class="stat-sub">用户级 {{ snapshot.model_config_user }} / 共享级 {{ snapshot.model_config_shared }}</div>
        </div>
        <div class="stat-item">
          <div class="stat-label">AI 助手配置</div>
          <div class="stat-value">{{ snapshot.chat_config_total }}</div>
          <div class="stat-sub">人设/记忆/检索配置</div>
        </div>
        <div class="stat-item">
          <div class="stat-label">长期记忆</div>
          <div class="stat-value">{{ snapshot.memory_total }}</div>
          <div class="stat-sub">自动抽取 + 手动记录</div>
        </div>
        <div class="stat-item">
          <div class="stat-label">联网搜索配置</div>
          <div class="stat-value">{{ snapshot.web_search_config_total }}</div>
          <div class="stat-sub">用户级 {{ snapshot.web_search_config_user }} / 共享级 {{ snapshot.web_search_config_shared }}</div>
        </div>
        <div class="stat-item">
          <div class="stat-label">操作日志</div>
          <div class="stat-value">{{ snapshot.oper_log_total }}</div>
          <div class="stat-sub">写操作审计留痕</div>
        </div>
      </div>
    </div>

    <!-- 事件型指标趋势 -->
    <div class="section-card">
      <div class="section-title">
        使用趋势
        <div class="section-tools">
          <el-radio-group v-model="trendMetric" size="small" @change="loadTrend">
            <el-radio-button label="chat">对话</el-radio-button>
            <el-radio-button label="web_search">联网搜索</el-radio-button>
            <el-radio-button label="kb_search">知识库检索</el-radio-button>
          </el-radio-group>
          <el-select v-model="trendDays" size="small" style="width: 110px" @change="loadTrend">
            <el-option label="近 7 天" :value="7" />
            <el-option label="近 30 天" :value="30" />
            <el-option label="近 90 天" :value="90" />
          </el-select>
        </div>
      </div>
      <div ref="chartRef" class="trend-chart" />
    </div>

    <!-- 按用户统计（仅超管） -->
    <div v-if="isSuperAdmin" class="section-card">
      <div class="section-title">按用户统计</div>
      <el-table v-loading="byUserLoading" :data="byUserList" stripe>
        <el-table-column prop="username" label="用户名" width="110" align="center">
          <template #default="{ row }">{{ row.username || '-' }}</template>
        </el-table-column>
        <el-table-column prop="user_id" label="用户ID" min-width="110" show-overflow-tooltip />
        <el-table-column label="知识库" width="90" align="center">
          <template #default="{ row }">
            {{ row.kb_total }}
            <span v-if="row.kb_shared" class="sub-num">(共享{{ row.kb_shared }})</span>
          </template>
        </el-table-column>
        <el-table-column prop="document_total" label="文档" width="80" align="center" />
        <el-table-column label="模型配置" width="100" align="center">
          <template #default="{ row }">
            {{ row.model_config_total }}
            <span v-if="row.model_config_shared" class="sub-num">(共享{{ row.model_config_shared }})</span>
          </template>
        </el-table-column>
        <el-table-column prop="chat_config_total" label="AI配置" width="80" align="center" />
        <el-table-column prop="memory_total" label="记忆" width="80" align="center" />
        <el-table-column label="联网搜索配置" width="110" align="center">
          <template #default="{ row }">
            {{ row.web_search_config_total }}
            <span v-if="row.web_search_config_shared" class="sub-num">(共享{{ row.web_search_config_shared }})</span>
          </template>
        </el-table-column>
        <el-table-column prop="oper_log_total" label="操作日志" width="90" align="center" />
        <el-table-column prop="chat_total" label="对话次数" width="90" align="center" sortable />
        <el-table-column prop="web_search_total" label="联网搜索" width="90" align="center" sortable />
        <el-table-column prop="kb_search_total" label="检索次数" width="90" align="center" sortable />
      </el-table>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import { Refresh } from '@element-plus/icons-vue'
import { statsApi, type SnapshotStats, type StatsSummaryData, type UserStatsItem } from '@/api/ai/stats'
import { useUserStore } from '@/stores/modules/user'
import config from '@/config'

const userStore = useUserStore()
/** 超级管理员：可见全局维度与按用户统计（与网关 isSuperAdmin 判定一致） */
const isSuperAdmin = computed(() => userStore.username === config.superAdmin)

// ==================== 统计总览 ====================
const summary = ref<StatsSummaryData | null>(null)
/** 快照空默认值（未加载/加载失败时不展示 undefined） */
const EMPTY_SNAPSHOT: SnapshotStats = {
  kb_total: 0,
  kb_user: 0,
  kb_shared: 0,
  document_total: 0,
  document_success: 0,
  document_failed: 0,
  document_parsing: 0,
  document_pending: 0,
  document_size_total: 0,
  model_config_total: 0,
  model_config_user: 0,
  model_config_shared: 0,
  chat_config_total: 0,
  memory_total: 0,
  web_search_config_total: 0,
  web_search_config_user: 0,
  web_search_config_shared: 0,
  oper_log_total: 0,
}
const snapshot = computed(() => summary.value?.snapshot ?? EMPTY_SNAPSHOT)

const loadSummary = async () => {
  summary.value = await statsApi.getSummary()
}

// ==================== 按用户统计 ====================
const byUserLoading = ref(false)
const byUserList = ref<UserStatsItem[]>([])

const loadByUser = async () => {
  if (!isSuperAdmin.value) return
  byUserLoading.value = true
  try {
    const result = await statsApi.getByUser()
    byUserList.value = result.list
  } finally {
    byUserLoading.value = false
  }
}

// ==================== 趋势图（echarts） ====================
const chartRef = ref<HTMLDivElement>()
const trendMetric = ref<'chat' | 'web_search' | 'kb_search'>('chat')
const trendDays = ref(7)
let chart: echarts.ECharts | null = null

const METRIC_LABELS: Record<string, string> = {
  chat: '对话次数',
  web_search: '联网搜索次数',
  kb_search: '知识库检索次数',
}

const loadTrend = async () => {
  const result = await statsApi.getTrend(trendMetric.value, trendDays.value)
  renderTrend(result.list.map((p) => p.date), result.list.map((p) => p.count))
}

const renderTrend = (dates: string[], counts: number[]) => {
  if (!chartRef.value) return
  if (!chart) {
    chart = echarts.init(chartRef.value)
  }
  chart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: 50, right: 20, top: 30, bottom: 40 },
    xAxis: { type: 'category', data: dates, boundaryGap: false },
    yAxis: { type: 'value', minInterval: 1 },
    series: [
      {
        name: METRIC_LABELS[trendMetric.value],
        type: 'line',
        smooth: true,
        areaStyle: { opacity: 0.12 },
        data: counts,
        itemStyle: { color: '#409eff' },
      },
    ],
  })
}

/** 容器尺寸变化时重绘（页面/侧栏折叠等） */
const handleResize = () => chart?.resize()

const loadAll = async () => {
  await Promise.all([loadSummary(), isSuperAdmin.value ? loadByUser() : Promise.resolve(), loadTrend()])
}

onMounted(() => {
  loadAll()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  chart?.dispose()
  chart = null
})

// 超管身份变化（如刷新后重新登录）时补齐按用户统计
watch(isSuperAdmin, (val) => {
  if (val && byUserList.value.length === 0) loadByUser()
})

// ==================== 工具 ====================
/** 字节数格式化为可读大小 */
const formatBytes = (bytes?: number) => {
  if (bytes === undefined || bytes === null) return '-'
  if (bytes === 0) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  const i = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1)
  return `${(bytes / Math.pow(1024, i)).toFixed(i === 0 ? 0 : 1)} ${units[i]}`
}
</script>

<style scoped lang="scss">
.page-container {
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;

  .header-left {
    display: flex;
    align-items: center;
    gap: 12px;
  }

  .page-title {
    margin: 0;
    font-size: 18px;
  }
}

.event-cards {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;

  .event-card {
    padding: 18px 20px;
    border-radius: 8px;
    color: #fff;

    &--primary {
      background: linear-gradient(135deg, #409eff, #337ecc);
    }
    &--success {
      background: linear-gradient(135deg, #67c23a, #529b2e);
    }
    &--warning {
      background: linear-gradient(135deg, #e6a23c, #cf8a26);
    }
    &--danger {
      background: linear-gradient(135deg, #f56c6c, #d95050);
    }

    .event-label {
      font-size: 13px;
      opacity: 0.9;
    }

    .event-value {
      font-size: 30px;
      font-weight: 600;
      margin: 6px 0 2px;
    }

    .event-desc {
      font-size: 12px;
      opacity: 0.75;
    }
  }
}

.section-card {
  background: var(--el-bg-color);
  border-radius: 8px;
  padding: 18px 20px;
  box-shadow: var(--el-box-shadow-light);
}

.section-title {
  font-size: 15px;
  font-weight: 600;
  margin-bottom: 16px;
  display: flex;
  justify-content: space-between;
  align-items: center;

  .section-tools {
    display: flex;
    align-items: center;
    gap: 8px;
  }
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 14px;

  .stat-item {
    border: 1px solid var(--el-border-color-light);
    border-radius: 8px;
    padding: 14px 16px;

    .stat-label {
      font-size: 13px;
      color: var(--el-text-color-secondary);
    }

    .stat-value {
      font-size: 26px;
      font-weight: 600;
      margin: 4px 0 2px;
      color: var(--el-text-color-primary);
    }

    .stat-sub {
      font-size: 12px;
      color: var(--el-text-color-secondary);
    }
  }
}

.trend-chart {
  height: 320px;
  width: 100%;
}

.sub-num {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
</style>
