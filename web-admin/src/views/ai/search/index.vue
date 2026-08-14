<!--
AI 知识库检索页面
@功能
  - 选择知识库（下拉单选，企业级支持选择任意已创建知识库）
  - 输入问题/关键词，执行向量语义检索
  - 展示命中结果：相似度评分、命中分片内容（关键词高亮）、来源文档
  - 支持"查看原文"（下载/预览原始文档，经 Node 网关鉴权透传）
  - 检索历史（localStorage 记忆最近 10 条），一键回填重搜
  - topK 可调（默认 5，范围 1-20）

@权限标识
  - ai:kb:list    加载知识库下拉列表
  - ai:kb:search  执行检索 / 查看原文
-->
<template>
  <div class="page-container">
    <!-- 检索区 -->
    <el-card shadow="never" class="search-card">
      <el-form :inline="true" :model="searchForm" @submit.prevent="handleSearch">
        <el-form-item label="知识库">
          <el-select
            v-model="searchForm.kbId"
            placeholder="请选择知识库"
            style="width: 240px"
            :loading="kbLoading"
            filterable
          >
            <el-option
              v-for="kb in kbList"
              :key="kb.id"
              :label="kb.name"
              :value="kb.id"
            >
              <span>{{ kb.name }}</span>
              <span class="kb-option-count">{{ kb.file_count }} 个文档</span>
            </el-option>
          </el-select>
        </el-form-item>
        <el-form-item label="返回条数">
          <el-select v-model="searchForm.topK" style="width: 100px">
            <el-option v-for="n in [5, 10, 15, 20]" :key="n" :label="`${n} 条`" :value="n" />
          </el-select>
        </el-form-item>
        <el-form-item class="query-item">
          <el-input
            v-model="searchForm.query"
            placeholder="请输入检索内容，如：什么是知识库？"
            clearable
            maxlength="200"
            style="width: 380px"
            @keyup.enter="handleSearch"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" :loading="searching" @click="handleSearch">
            检 索
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 检索历史 -->
    <el-card v-if="history.length" shadow="never" class="history-card">
      <div class="history-header">
        <span class="history-title">最近检索</span>
        <el-button link type="danger" size="small" @click="clearHistory">清空</el-button>
      </div>
      <div class="history-tags">
        <el-tag
          v-for="(item, index) in history"
          :key="index"
          class="history-tag"
          closable
          effect="plain"
          @close="removeHistory(index)"
          @click="reuseHistory(item)"
        >
          {{ item.query }}（{{ kbName(item.kbId) }}）
        </el-tag>
      </div>
    </el-card>

    <!-- 检索中状态提示 -->
    <div v-if="searching" class="searching-tip">
      <el-icon class="is-loading" :size="16"><Loading /></el-icon>
      <span>正在检索「{{ kbName(searchForm.kbId) }}」知识库，请稍候…</span>
    </div>

    <!-- 检索结果 -->
    <div v-if="searched" v-loading="searching" element-loading-text="检索中…" class="result-list">
      <el-empty
        v-if="!searching && !results.length"
        description="未检索到相关内容，可尝试更换关键词或选择其他知识库"
      />
      <el-card v-for="(hit, index) in results" :key="index" shadow="hover" class="result-card">
        <div class="result-header">
          <div class="result-rank">{{ index + 1 }}</div>
          <div class="result-meta">
            <el-tag size="small" type="warning" effect="light">
              相似度 {{ hit.distance.toFixed(4) }}
            </el-tag>
            <el-tag size="small" type="info" effect="plain">第 {{ hit.chunk_index + 1 }} 段</el-tag>
            <span class="result-file">{{ hit.file_name }}</span>
          </div>
          <el-button
            link
            type="primary"
            size="small"
            :icon="View"
            :loading="downloadingId === hit.doc_id"
            @click="openOriginal(hit)"
          >
            查看原文
          </el-button>
        </div>
        <div class="result-content" v-html="highlight(hit.content, searchForm.query)" />
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Loading, Search, View } from '@element-plus/icons-vue'
import { kbApi, type KbData, type SearchHitData } from '@/api/ai/kb'

/** 知识库多选与检索参数 */
const searchForm = reactive({ kbId: undefined as number | undefined, query: '', topK: 5 })

/** 知识库下拉列表 */
const kbList = ref<KbData[]>([])
const kbLoading = ref(false)

/** 检索状态与结果 */
const searching = ref(false)
const searched = ref(false)
const results = ref<SearchHitData[]>([])

/** 下载状态（记录正在下载原文的 docId） */
const downloadingId = ref<number | null>(null)

/** 检索历史（localStorage 持久化） */
const HISTORY_KEY = 'ai-kb-search-history'
const history = ref<Array<{ query: string; kbId: number }>>([])

/** 知识库 ID → 名称映射（历史标签展示） */
const kbNameMap = computed(() => {
  const map: Record<number, string> = {}
  kbList.value.forEach((kb) => (map[kb.id] = kb.name))
  return map
})

const kbName = (id?: number): string =>
  id === undefined ? '' : kbNameMap.value[id] || `#${id}`

// ==================== 知识库下拉 ====================
const fetchKbList = async () => {
  kbLoading.value = true
  try {
    const res = await kbApi.getKbList({ page: 1, pageSize: 100 })
    kbList.value = res.list
  } finally {
    kbLoading.value = false
  }
}

// ==================== 检索 ====================
const handleSearch = async () => {
  const query = searchForm.query.trim()
  if (!searchForm.kbId) {
    ElMessage.warning('请先选择知识库')
    return
  }
  if (!query) {
    ElMessage.warning('请输入检索内容')
    return
  }
  searching.value = true
  try {
    const res = await kbApi.searchDocuments(searchForm.kbId, { query, top_k: searchForm.topK })
    results.value = res.list
    searched.value = true
    pushHistory(query, searchForm.kbId)
  } finally {
    searching.value = false
  }
}

// ==================== 查看原文 ====================
const openOriginal = async (hit: SearchHitData) => {
  downloadingId.value = hit.doc_id
  try {
    const res = await kbApi.downloadDocument(hit.doc_id)
    // 拦截器对 blob 返回 AxiosResponse（内含 data 字段），兼容两种返回形态
    const blob = res instanceof Blob ? res : (res as unknown as { data: Blob }).data
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.target = '_blank'
    link.rel = 'noopener noreferrer'
    link.download = hit.file_name || `文档_${hit.doc_id}`
    // 延迟挂载再触发点击，避免被浏览器拦截
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    setTimeout(() => URL.revokeObjectURL(url), 3000)
  } catch {
    // 错误提示已由请求层统一处理
  } finally {
    downloadingId.value = null
  }
}

// ==================== 关键词高亮 ====================
const highlight = (text: string, keyword: string): string => {
  const safeText = text.replace(/</g, '&lt;').replace(/>/g, '&gt;')
  const kw = keyword.trim()
  if (!kw) return safeText
  const escaped = kw.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  return safeText.replace(new RegExp(`(${escaped})`, 'gi'), '<mark class="hl">$1</mark>')
}

// ==================== 检索历史（localStorage） ====================
const loadHistory = () => {
  try {
    const raw = localStorage.getItem(HISTORY_KEY)
    history.value = raw ? (JSON.parse(raw) as Array<{ query: string; kbId: number }>) : []
  } catch {
    history.value = []
  }
}

const saveHistory = () => {
  localStorage.setItem(HISTORY_KEY, JSON.stringify(history.value))
}

const pushHistory = (query: string, kbId: number) => {
  // 去重：同库同关键词只保留最新一次
  history.value = history.value.filter((item) => !(item.kbId === kbId && item.query === query))
  history.value.unshift({ query, kbId })
  history.value = history.value.slice(0, 10)
  saveHistory()
}

const removeHistory = (index: number) => {
  history.value.splice(index, 1)
  saveHistory()
}

const clearHistory = () => {
  history.value = []
  saveHistory()
}

const reuseHistory = (item: { query: string; kbId: number }) => {
  searchForm.query = item.query
  searchForm.kbId = item.kbId
  handleSearch()
}

onMounted(() => {
  fetchKbList()
  loadHistory()
})
</script>

<style scoped lang="scss">
.page-container {
  padding: 20px;
}

.search-card {
  margin-bottom: 16px;
  :deep(.el-card__body) {
    padding-bottom: 8px;
  }
}

.searching-tip {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  margin-bottom: 16px;
  font-size: 13px;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-7);
  border-radius: var(--el-border-radius-base);

  .el-icon.is-loading {
    flex-shrink: 0;
  }
}

.result-list {
  min-height: 120px;
}

.history-card {
  margin-bottom: 16px;

  .history-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 8px;

    .history-title {
      font-size: 13px;
      color: var(--el-text-color-secondary);
    }
  }

  .history-tag {
    margin: 0 8px 8px 0;
    cursor: pointer;
  }
}

.result-card {
  margin-bottom: 12px;

  .result-header {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 8px;

    .result-rank {
      width: 24px;
      height: 24px;
      line-height: 24px;
      text-align: center;
      border-radius: 4px;
      background: var(--el-color-primary-light-8);
      color: var(--el-color-primary);
      font-weight: 600;
      font-size: 13px;
      flex-shrink: 0;
    }

    .result-meta {
      display: flex;
      align-items: center;
      gap: 8px;
      flex: 1;
      min-width: 0;

      .result-file {
        color: var(--el-text-color-secondary);
        font-size: 13px;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
    }
  }

  .result-content {
    font-size: 14px;
    line-height: 1.8;
    color: var(--el-text-color-regular);
    :deep(mark.hl) {
      background: #fde68a;
      color: #92400e;
      padding: 0 2px;
      border-radius: 2px;
    }
  }
}

.kb-option-count {
  float: right;
  color: var(--el-text-color-placeholder);
  font-size: 12px;
}
</style>
