<template>
  <div class="crawler-sidebar">
    <section class="intro-card">
      <p class="eyebrow">Hermes Crawler Agent</p>
      <h3>面向互联网公开内容的自然语言搜索</h3>
      <p class="intro-desc">
        左侧负责输入与搜索，右侧负责结果、详情与保存。切去别的导航再回来，这次搜索会继续保留。
      </p>
    </section>

    <section class="search-card">
      <div class="search-toolbar">
        <span class="toolbar-label">检索模式</span>
        <el-radio-group v-model="searchType" size="small">
          <el-radio-button label="auto" value="auto">自动判断</el-radio-button>
          <el-radio-button label="news" value="news">新闻资讯</el-radio-button>
          <el-radio-button label="academic" value="academic">学术文献</el-radio-button>
        </el-radio-group>
      </div>

      <el-input
        v-model="query"
        type="textarea"
        :rows="7"
        resize="none"
        class="query-input"
        placeholder="例如：搜索最近一个月关于中美半导体博弈的深度分析文章；或查找 AI Agent 在教育领域应用的英文报道。按 Ctrl + Enter 可快捷搜索。"
        @keydown.ctrl.enter.prevent="handleSearch"
      />

      <div class="tip-row">
        <span class="tip-chip">支持主题 / 时效 / 语种描述</span>
        <span class="tip-chip">结果不会自动入库</span>
      </div>

      <div class="action-row">
        <span class="toolbar-tip">长任务可能需要 30-60 秒。</span>
        <div class="action-buttons">
          <el-button type="primary" :loading="loading" @click="handleSearch">搜索文章</el-button>
          <el-button v-if="loading" plain type="danger" @click="handleAbortSearch">中断搜索</el-button>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { storeToRefs } from 'pinia'
import { ElMessage } from 'element-plus'
import { crawlerSearch, getCrawlerSources, type CrawlerSourceCategory } from '@/api/crawler'
import { useHermesCrawlerStore } from '@/stores/hermesCrawler'

const hermesCrawlerStore = useHermesCrawlerStore()
const {
  query,
  hasSearched,
  errorMessage,
  articles,
  conversationId,
  searchType,
  sourceCategories,
  sourcesUsed,
  searchDurationMs,
  loading,
  elapsedSeconds,
  estimatedRemainingSeconds,
  progressStepIndex,
} = storeToRefs(hermesCrawlerStore)

const progressTimer = ref<number>()
const elapsedTimer = ref<number>()
const searchAbortController = ref<AbortController | null>(null)

const buildConversationId = () => `hermes_session_${Date.now()}`

const normalizeArticles = (list: any[]) =>
  list.map((item: any) => ({
    title: item.title || '未命名文章',
    summary: item.summary || '暂无摘要',
    source: item.source || '未知来源',
    source_url: item.source_url || '#',
    publish_date: item.publish_date || '',
    keywords: Array.isArray(item.keywords) ? item.keywords : [],
    content_preview: item.content_preview || '',
    title_zh: item.title_zh || '',
    authors: item.authors || '',
    checked: false,
    displayTitle: item.title_zh || item.title || '未命名文章',
    saved: false,
  }))

const clearTimers = () => {
  if (progressTimer.value) {
    window.clearInterval(progressTimer.value)
    progressTimer.value = undefined
  }
  if (elapsedTimer.value) {
    window.clearInterval(elapsedTimer.value)
    elapsedTimer.value = undefined
  }
}

const resetSearchFeedback = () => {
  loading.value = false
  elapsedSeconds.value = 0
  estimatedRemainingSeconds.value = 45
  progressStepIndex.value = 0
}

const startProgressSimulation = () => {
  clearTimers()
  progressStepIndex.value = 0
  estimatedRemainingSeconds.value = 55
  elapsedSeconds.value = 0
  elapsedTimer.value = window.setInterval(() => {
    elapsedSeconds.value += 1
  }, 1000)
  progressTimer.value = window.setInterval(() => {
    if (estimatedRemainingSeconds.value > 8) {
      estimatedRemainingSeconds.value -= 4
    }
    if (estimatedRemainingSeconds.value <= 42 && progressStepIndex.value < 1) {
      progressStepIndex.value = 1
    } else if (estimatedRemainingSeconds.value <= 26 && progressStepIndex.value < 2) {
      progressStepIndex.value = 2
    } else if (estimatedRemainingSeconds.value <= 12 && progressStepIndex.value < 3) {
      progressStepIndex.value = 3
    }
  }, 4000)
}

const fetchCrawlerSources = async () => {
  try {
    const response: any = await getCrawlerSources()
    const data = response.data || {}
    sourceCategories.value = Object.entries(data).map(([key, value]) => ({
      key,
      ...(value as CrawlerSourceCategory),
    }))
  } catch (error) {
    console.error('获取搜索来源失败:', error)
    sourceCategories.value = []
  }
}

const handleSearch = async () => {
  if (!query.value.trim()) {
    ElMessage.warning('请输入搜索内容')
    return
  }

  if (loading.value) {
    return
  }

  loading.value = true
  hasSearched.value = true
  errorMessage.value = ''
  searchDurationMs.value = 0
  sourcesUsed.value = []
  articles.value = []
  if (!conversationId.value) {
    conversationId.value = buildConversationId()
  }
  searchAbortController.value = new AbortController()
  startProgressSimulation()

  try {
    const response: any = await crawlerSearch({
      query: query.value.trim(),
      conversation_id: conversationId.value,
      search_type: searchType.value,
    }, {
      signal: searchAbortController.value.signal,
    })
    const data = response.data || {}
    articles.value = normalizeArticles(Array.isArray(data.articles) ? data.articles : [])
    sourcesUsed.value = Array.isArray(data.sources_used) ? data.sources_used : []
    searchDurationMs.value = Number(data.duration_ms || 0)
    progressStepIndex.value = 3

    if (articles.value.length === 0) {
      ElMessage.info(response.message || '没有找到相关文章')
    } else {
      ElMessage.success(response.message || `已找到 ${articles.value.length} 篇相关文章`)
    }
  } catch (error: any) {
    console.error('Hermes 搜索失败:', error)
    const backendMessage =
      error?.response?.data?.detail || error?.response?.data?.message || error?.message || error?.detail || '搜索失败'

    if (
      String(error?.code || '').includes('ERR_CANCELED') ||
      String(error?.message || '').toLowerCase().includes('canceled')
    ) {
      hermesCrawlerStore.clearResults()
      ElMessage.info('已中断本次搜索')
    } else if (
      error?.code === 500 &&
      typeof error?.message === 'string' &&
      error.message.includes('未找到相关文章')
    ) {
      articles.value = []
      sourcesUsed.value = []
      searchDurationMs.value = 0
      errorMessage.value = ''
      ElMessage.info(error.message)
    } else if (
      String(error?.code || '').includes('ECONNABORTED') ||
      String(error?.message || '').toLowerCase().includes('timeout')
    ) {
      errorMessage.value = '搜索时间超过前端等待上限，Hermes 仍可能在后台继续执行。请稍后重试，或缩小主题范围。'
    } else {
      errorMessage.value = backendMessage
    }
  } finally {
    clearTimers()
    resetSearchFeedback()
    searchAbortController.value = null
  }
}

const handleAbortSearch = () => {
  if (!loading.value) return
  searchAbortController.value?.abort()
}

onMounted(async () => {
  if (!conversationId.value) {
    conversationId.value = buildConversationId()
  }
  await fetchCrawlerSources()
})

onBeforeUnmount(() => {
  clearTimers()
})
</script>

<style scoped>
.crawler-sidebar {
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 12px 4px 18px;
  height: 100%;
  box-sizing: border-box;
}
.intro-card,
.search-card {
  border: 1px solid #e5edf6;
  border-radius: 16px;
  background: #fff;
}
.intro-card,
.search-card {
  padding: 18px;
}
.search-card {
  display: flex;
  flex-direction: column;
  gap: 16px;
  flex: 1;
}
.eyebrow {
  margin: 0 0 8px;
  font-size: 12px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #409eff;
  font-weight: 700;
}
.intro-card h3,
.toolbar-label {
  margin: 0;
  color: #182230;
}
.intro-desc,
.toolbar-tip,
.toolbar-label {
  margin: 10px 0 0;
  font-size: 13px;
  line-height: 1.75;
  color: #667085;
}
.intro-card h3 {
  margin: 0;
  font-size: 20px;
  line-height: 1.45;
  color: #182230;
}
.search-toolbar,
.action-row {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: center;
}
.query-input {
  margin-top: 14px;
}
.query-input :deep(.el-textarea__inner) {
  min-height: 168px;
  padding: 14px 16px;
  font-size: 14px;
  line-height: 1.7;
  border-radius: 14px;
  background: #f8fafc;
}
.tip-row,
.action-buttons {
  display: flex;
  gap: 8px;
  align-items: center;
}
.tip-row {
  display: flex;
  flex-wrap: wrap;
  margin-top: 14px;
}
.tip-chip {
  display: inline-flex;
  align-items: center;
  padding: 6px 10px;
  font-size: 12px;
  color: #355684;
  background: #eef5ff;
  border-radius: 999px;
}
.action-row {
  margin-top: 16px;
  margin-top: auto;
}
@media (max-width: 960px) {
  .search-toolbar,
  .action-row,
  .action-buttons {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
