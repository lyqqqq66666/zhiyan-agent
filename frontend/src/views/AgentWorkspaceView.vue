<template>
  <div class="workspace-page">
    <div class="workspace-backdrop"></div>
    <div class="workspace-frame">
      <AgentWorkspaceHeader :session-status="sessionStatus" />

      <AgentWorkspaceShell
        :draft="message"
        :loading="loading"
        :can-stop="canStop"
        :mode="mode"
        :history-collapsed="historyCollapsed"
        :research-collapsed="researchCollapsed"
        :conversation-title="currentConversationTitle"
        :active-conversation-id="conversationId"
        :messages="messages"
        :current-conversation-items="currentConversationItems"
        :recent-sessions="recentSessions"
        :selected-knowledge-base-id="selectedKnowledgeBaseId"
        :selected-knowledge-base-name="selectedKnowledgeBaseName"
        :knowledge-base-options="knowledgeBaseOptions"
        :selected-file-name="selectedFileName"
        :selected-item-ids="selectedArticleIds"
        :research-rail-view="researchRailView"
        :research-knowledge-bases="researchKnowledgeBases"
        :research-articles="knowledgeBaseArticles"
        :analysis-records="analysisRecordItems"
        :report-records="reportRecordItems"
        :active-knowledge-base="activeKnowledgeBase"
        :analysis-summary="analysisSummary"
        :translation-preview="translationPreview"
        @update:draft="setMessage"
        @update:mode="mode = $event"
        @update:research-rail-view="researchRailView = $event"
        @rename-title="handleRenameCurrentTitle"
        @submit="handleSubmit"
        @action="handleWorkspaceAction"
        @quick-send="handleQuickSend"
        @selection-change="selectedArticleIds = $event"
        @stop="stopGenerating"
        @jump="handleJumpToMessage"
        @resume="handleResumeConversation"
        @rename="handleRenameConversation"
        @delete="handleDeleteConversation"
        @new="handleNewConversation"
        @back="goHome"
        @toggle-sidebar="toggleHistorySidebar"
        @toggle-research="toggleResearchRail"
        @update:selectedKnowledgeBaseId="handleSelectKnowledgeBase"
        @selectFile="handleSelectFile"
        @open-knowledge-base="handleOpenKnowledgeBase"
        @knowledge-command="handleKnowledgeCommand"
        @article-command="handleArticleCommand"
        @open-article="openArticleDetailWindow"
        @open-analysis-records="openAnalysisRecords"
        @open-report-records="openReportRecords"
      />
    </div>

    <AgentConfirmDialog
      v-model="confirmVisible"
      :confirmation="pendingConfirmation || lastResponse?.confirmation"
      @confirm="confirmAction"
    />

    <el-drawer
      v-model="previewDrawerVisible"
      title="文章详情预览"
      size="72%"
      destroy-on-close
    >
      <Newscontent v-if="previewNewsId" :news="previewNews" :newsid="previewNewsId" />
      <div v-else-if="previewKnowledgeItem" class="knowledge-item-preview">
        <h2>{{ previewKnowledgeItem.title || '未命名条目' }}</h2>
        <div class="knowledge-item-meta">
          <span>{{ previewKnowledgeItem.source_publisher || '未知来源' }}</span>
          <span>{{ previewKnowledgeItem.source_date || '未知日期' }}</span>
        </div>
        <pre class="knowledge-item-content">{{ previewKnowledgeItem.clean_content || previewKnowledgeItem.content || '暂无内容' }}</pre>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import router from '@/router'
import { getKnowledgeBase, getKnowledgeBaseItemDetail, getKnowledgeBaseNews, uploadFileToKnowledgeBase } from '@/api/collection'
import { saveAnalysisOverview } from '@/api/analyse'
import { getNewsContent } from '@/api/news'
import { getAnalysisOverviewList, getReportHistory } from '@/api/SecondApi/report'
import Newscontent from '@/components/Newscontent.vue'
import AgentConfirmDialog from '@/components/Agent/AgentConfirmDialog.vue'
import AgentWorkspaceHeader from '@/components/Agent/AgentWorkspaceHeader.vue'
import AgentWorkspaceShell from '@/components/Agent/AgentWorkspaceShell.vue'
import { useAgentSession } from '@/composables/useAgentSession'

const route = useRoute()
const mode = ref<'研究' | '分析' | '翻译'>('研究')
const previewDrawerVisible = ref(false)
const previewNews = ref<any>({})
const previewNewsId = ref(0)
const previewKnowledgeItem = ref<any>(null)
const historyCollapsed = ref(false)
const researchCollapsed = ref(false)
const researchRailView = ref<'knowledge-list' | 'article-list'>('knowledge-list')
const selectedKnowledgeBaseId = ref<number>()
const selectedKnowledgeBaseName = ref('')
const selectedFileName = ref('')
const knowledgeBaseOptions = ref<Array<{ id: number; name: string; count?: number; updatedAt?: string; description?: string }>>([])
const knowledgeBaseArticles = ref<any[]>([])
const analysisOverviewRecords = ref<any[]>([])
const reportHistoryRecords = ref<any[]>([])

const {
  message,
  loading,
  messages,
  lastResponse,
  confirmVisible,
  pendingConfirmation,
  conversationId,
  selectedArticleIds,
  selectedArticles,
  currentConversationTitle,
  activeKnowledgeBase,
  analysisSummary,
  translationPreview,
  recentSessions,
  sendMessage,
  confirmAction,
  handleCardAction,
  restoreConversationId,
  stopGenerating,
  resumeConversation,
  createNewConversation,
  renameConversation,
  deleteConversation,
  canStop,
  setMessage,
} = useAgentSession({
  pageContext: 'home',
  storageKey: 'agent_workspace_conversation_id',
  baseContextPayload: computed(() => ({
    knowledge_base_id: selectedKnowledgeBaseId.value,
    knowledge_base_name: selectedKnowledgeBaseName.value || undefined,
  })),
  onPreviewArticle: async (payload) => {
    const articleId = Number(payload.news_id || payload.item_id || payload.id || 0)
    const newsId = Number(payload.news_id || 0)
    const itemId = Number(payload.item_id || 0)
    if (!articleId) return
    if (newsId) {
      const res = await getNewsContent(newsId)
      previewNews.value = res.data || res
      previewNewsId.value = newsId
      previewKnowledgeItem.value = null
    } else if (itemId) {
      const res: any = await getKnowledgeBaseItemDetail(itemId)
      previewKnowledgeItem.value = res.data || res
      previewNews.value = {}
      previewNewsId.value = 0
    } else {
      return
    }
    previewDrawerVisible.value = true
  },
})

const sessionStatus = computed(() => {
  if (loading.value) return '正在整理研究链路'
  if (messages.value.length) return '会话进行中'
  return '会话已就绪'
})

const researchKnowledgeBases = computed(() =>
  knowledgeBaseOptions.value.map((item) => ({
    id: item.id,
    name: item.name,
    count: item.count,
    description: item.description,
    updatedLabel: item.updatedAt ? `更新于 ${formatSimpleDate(item.updatedAt)}` : undefined,
  })),
)

const analysisRecordItems = computed(() =>
  analysisOverviewRecords.value.map((item: any, index: number) => ({
    id: item.id || item.analysis_result_preview_id || item.visualization_id || `analysis-${index}`,
    title: item.title || item.name || '未命名分析',
    subtitle: item.area || item.created_at || item.createdAt || '可在分析记录页查看详情',
  })),
)

const reportRecordItems = computed(() =>
  reportHistoryRecords.value.map((item: any, index: number) => ({
    id: item.report_id || item.id || `report-${index}`,
    title: item.title || item.report_title || '未命名报告',
    subtitle: item.created_at || item.updated_at || '可在报告记录页查看详情',
  })),
)

const currentConversationItems = computed(() =>
  messages.value
    .filter((item) => item.role === 'user')
    .map((item, index) => ({
      id: item.id,
      label: `Q${index + 1} · ${item.content.slice(0, 20) || '未命名问题'}`,
    })),
)

const handleSubmit = async (content: string) => {
  const contextOverrides: Record<string, any> = {}
  if (mode.value === '分析') {
    contextOverrides.analysis_mode = 'plan'
  }
  if (mode.value === '翻译') {
    contextOverrides.translate_target_lang = 'zh'
  }
  await sendMessage(content, contextOverrides)
}

const handleQuickSend = (content: string) => {
  void handleSubmit(content)
}

const handleWorkspaceAction = async (action: {
  action: string
  label: string
  payload?: Record<string, any>
  params?: Record<string, any>
}) => {
  const payload = { ...(action.payload || action.params || {}) }

  if (action.action === 'save_analysis_overview') {
    const taskId = String(payload.task_id || '')
    if (!taskId) {
      ElMessage.info('当前缺少分析任务 ID，无法保存到我的可视化')
      return
    }
    const title = window.prompt('请输入可视化标题（可留空）', payload.title || '')?.trim()
    const area = window.prompt('请输入分类标签（可留空）', payload.area || '')?.trim()
    try {
      const response: any = await saveAnalysisOverview({
        task_id: taskId,
        ...(title ? { title } : {}),
        ...(area ? { area } : {}),
      })
      if (response.code === 200 || response?.data) {
        ElMessage.success('已保存到我的可视化')
        await fetchAnalysisRecords(Number(payload.knowledge_base_id || selectedKnowledgeBaseId.value || 0))
      } else {
        ElMessage.error(response.message || '保存失败')
      }
    } catch (error: any) {
      console.error('Save analysis overview failed:', error)
      ElMessage.error(error?.response?.data?.message || '保存可视化失败')
    }
    return
  }

  if (action.action === 'view_analysis_records') {
    if (payload.knowledge_base_id) {
      selectedKnowledgeBaseId.value = Number(payload.knowledge_base_id)
    }
    openAnalysisRecords()
    return
  }

  if (action.action === 'view_report_records' || action.action === 'view_report') {
    openReportRecords(payload.report_id)
    return
  }

  await handleCardAction(action)
}

const goHome = () => {
  void router.push('/')
}

const handleResumeConversation = (id: string) => {
  resumeConversation(id)
}

const toggleHistorySidebar = () => {
  historyCollapsed.value = !historyCollapsed.value
  localStorage.setItem('agent_workspace_history_collapsed', historyCollapsed.value ? '1' : '0')
}

const toggleResearchRail = () => {
  researchCollapsed.value = !researchCollapsed.value
  localStorage.setItem('agent_workspace_research_collapsed', researchCollapsed.value ? '1' : '0')
}

const handleJumpToMessage = (id: string) => {
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

const handleNewConversation = () => {
  createNewConversation()
  selectedFileName.value = ''
}

const handleRenameConversation = ({
  conversationId,
  title,
}: {
  conversationId: string
  title: string
}) => {
  if (title.trim()) {
    renameConversation(conversationId, title.trim())
  }
}

const handleDeleteConversation = async (conversationId: string) => {
  try {
    await ElMessageBox.confirm('删除后将无法恢复这个研究会话，是否继续？', '删除对话', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      confirmButtonClass: 'el-button--danger',
      type: 'warning',
    })
    deleteConversation(conversationId)
  } catch {
    return
  }
}

const handleRenameCurrentTitle = (title: string) => {
  if (conversationId.value) {
    renameConversation(conversationId.value, title)
  }
}

const handleSelectKnowledgeBase = (id?: number) => {
  selectedKnowledgeBaseId.value = id
  selectedKnowledgeBaseName.value =
    knowledgeBaseOptions.value.find((item) => item.id === id)?.name || ''
  if (id) {
    researchRailView.value = 'article-list'
  }
}

const handleSelectFile = async (file: File) => {
  if (!selectedKnowledgeBaseId.value) {
    ElMessage.info('请先选择一个知识库，再上传文件')
    return
  }
  selectedFileName.value = file.name
  try {
    await uploadFileToKnowledgeBase(file, selectedKnowledgeBaseId.value)
    ElMessage.success('文件已上传到当前知识库')
  } catch (error) {
    console.error('Upload file failed:', error)
    ElMessage.error('上传文件失败，请稍后重试')
  }
}

const handleOpenKnowledgeBase = (id: number) => {
  handleSelectKnowledgeBase(id)
}

const handleKnowledgeCommand = async ({
  command,
  knowledgeBase,
}: {
  command: string
  knowledgeBase: { id: number; name: string }
}) => {
  if (command === 'interpret') {
    mode.value = '研究'
    await sendMessage(`请基于知识库「${knowledgeBase.name}」给我做一份研究解读，直接回答以下内容：1. 核心议题 2. 研究脉络 3. 常见方法 4. 主要发现 5. 争议与空白 6. 下一步研究建议。不要输出报告参数或流程配置。`, {
      knowledge_base_id: knowledgeBase.id,
      knowledge_base_name: knowledgeBase.name,
      knowledge_sub_intent: 'read',
    })
    return
  }
  if (command === 'view_articles') {
    handleOpenKnowledgeBase(knowledgeBase.id)
    return
  }
  if (command === 'analysis_records') {
    selectedKnowledgeBaseId.value = knowledgeBase.id
    selectedKnowledgeBaseName.value = knowledgeBase.name
    openAnalysisRecords()
    return
  }
  if (command === 'report_records') {
    selectedKnowledgeBaseId.value = knowledgeBase.id
    selectedKnowledgeBaseName.value = knowledgeBase.name
    openReportRecords()
  }
}

const handleArticleCommand = async ({
  command,
  article,
}: {
  command: string
  article: Record<string, any>
}) => {
  if (command === 'view') {
    openArticleDetailWindow(article)
    return
  }
  if (command === 'translate') {
    mode.value = '翻译'
    await handleCardAction({ label: '翻译文章', action: 'translate_article', payload: article })
    return
  }
  if (command === 'interpret') {
    mode.value = '研究'
    await sendMessage(`请解读这篇文章的研究问题、方法和主要结论：${article.title || ''}`, {
      news_id: article.id || article.news_id || article.item_id,
      article_id: article.id || article.news_id || article.item_id,
      article_title: article.title,
      article_source: article.source || article.publisher,
      article_date: article.publishDate || article.date,
      knowledge_base_id: selectedKnowledgeBaseId.value,
      knowledge_base_name: selectedKnowledgeBaseName.value,
    })
  }
}

const openAnalysisRecords = () => {
  if (!selectedKnowledgeBaseId.value) {
    ElMessage.info('请先选择一个知识库')
    return
  }
  void router.push(`/analysis-records/${selectedKnowledgeBaseId.value}`)
}

const openReportRecords = (reportId?: string | number) => {
  void router.push({
    path: '/datareport/history',
    query: reportId
      ? { report_id: reportId, from: 'workspace' }
      : selectedKnowledgeBaseId.value
        ? { from: 'workspace', knowledge_base_id: selectedKnowledgeBaseId.value }
        : { from: 'workspace' },
  })
}

const openArticleDetailWindow = (article: Record<string, any>) => {
  const newsId = Number(article.news_id || 0)
  const itemId = Number(article.item_id || 0)
  if (!newsId && !itemId) {
    ElMessage.info('当前文章暂不支持独立查看')
    return
  }
  const routeInfo = router.resolve({
    path: `/article/${newsId || itemId}`,
    query: {
      ...(newsId ? { news_id: newsId } : {}),
      ...(itemId ? { item_id: itemId } : {}),
      ...(article.source_type ? { source_type: article.source_type } : {}),
    },
  })
  window.open(routeInfo.href, '_blank', 'noopener')
}

const handleArticlePreviewMessage = async (event: MessageEvent) => {
  if (event.origin !== window.location.origin) return
  const data = event.data
  if (!data || data.source !== 'article-preview' || !data.article) return

  if (data.action === 'translate') {
    mode.value = '翻译'
    await handleCardAction({ label: '翻译文章', action: 'translate_article', payload: data.article })
    return
  }

  if (data.action === 'interpret') {
    mode.value = '研究'
    await sendMessage(`请解读这篇文章的研究问题、方法和主要结论：${data.article.title || ''}`, {
      news_id: data.article.id || data.article.news_id,
      article_id: data.article.id || data.article.news_id,
      article_title: data.article.title,
      article_source: data.article.source || data.article.publisher,
      article_date: data.article.publishDate || data.article.date,
      knowledge_base_id: selectedKnowledgeBaseId.value,
      knowledge_base_name: selectedKnowledgeBaseName.value,
    })
  }
}

const fetchKnowledgeBaseArticles = async (kbId?: number) => {
  if (!kbId) {
    knowledgeBaseArticles.value = []
    return
  }
  try {
        const response: any = await getKnowledgeBaseNews(kbId, 1, 20)
    const respData = response.data || {}
    const list = respData.data || respData.records || response.data || []
    knowledgeBaseArticles.value = Array.isArray(list)
      ? list.map((item: any) => ({
          id: item.news_id || item.id || item.item_id,
          item_id: item.item_id || item.id,
          news_id: item.news_id,
          title: item.title || item.name || '未命名文章',
          source: item.source || item.publisher || item.author,
          publisher: item.publisher,
          publishDate: item.date || item.publish_date || item.created_at,
          date: item.date || item.publish_date,
          language: item.language,
          source_type: item.source_type || item.file_type,
          ...item,
        }))
      : []
  } catch (error) {
    console.error('Load knowledge base articles failed:', error)
    knowledgeBaseArticles.value = []
  }
}

const fetchAnalysisRecords = async (kbId?: number) => {
  if (!kbId) {
    analysisOverviewRecords.value = []
    return
  }
  try {
    const response: any = await getAnalysisOverviewList(kbId)
    const list = response.data?.analysis_overviews || response.data?.records || response.data || []
    analysisOverviewRecords.value = Array.isArray(list) ? list : []
  } catch (error) {
    console.error('Load analysis records failed:', error)
    analysisOverviewRecords.value = []
  }
}

const fetchReportRecords = async (kbId?: number) => {
  if (!kbId) {
    reportHistoryRecords.value = []
    return
  }
  try {
    const response: any = await getReportHistory()
    const list = Array.isArray(response?.data?.reports)
      ? response.data.reports
      : Array.isArray(response?.reports)
        ? response.reports
        : []
    reportHistoryRecords.value = list.filter(
      (item: any) => Number(item.knowledge_base_id || item.kb_id || 0) === Number(kbId),
    )
  } catch (error) {
    console.error('Load report records failed:', error)
    reportHistoryRecords.value = []
  }
}

const hydrateResearchRail = async (kbId?: number) => {
  await Promise.all([fetchKnowledgeBaseArticles(kbId), fetchAnalysisRecords(kbId), fetchReportRecords(kbId)])
}

const formatSimpleDate = (value?: string) => {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}

onMounted(async () => {
  window.addEventListener('message', handleArticlePreviewMessage)
  restoreConversationId()
  historyCollapsed.value = localStorage.getItem('agent_workspace_history_collapsed') === '1'
  researchCollapsed.value = localStorage.getItem('agent_workspace_research_collapsed') === '1'
  try {
    const response = await getKnowledgeBase()
    const list = Array.isArray(response.data) ? response.data : []
    knowledgeBaseOptions.value = list.map((item: any) => ({
      id: item.knowledge_base_id || item.id,
      name: item.name,
      count: item.item_count ?? item.count ?? 0,
      updatedAt: item.updated_at || item.update_time || item.created_at,
      description: item.description,
    }))
    if (!selectedKnowledgeBaseId.value && knowledgeBaseOptions.value.length) {
      selectedKnowledgeBaseId.value = knowledgeBaseOptions.value[0].id
      selectedKnowledgeBaseName.value = knowledgeBaseOptions.value[0].name
    }
  } catch (error) {
    console.error('Load knowledge bases failed:', error)
  }
  const initialQuery = typeof route.query.q === 'string' ? route.query.q.trim() : ''
  if (initialQuery) {
    await sendMessage(initialQuery)
    const nextQuery = { ...route.query }
    delete nextQuery.q
    void router.replace({ query: nextQuery })
  }
  await hydrateResearchRail(selectedKnowledgeBaseId.value)
})

onUnmounted(() => {
  window.removeEventListener('message', handleArticlePreviewMessage)
})

watch(activeKnowledgeBase, (value) => {
  if (!value?.id && !value?.name) return
  if (value.id) {
    selectedKnowledgeBaseId.value = value.id
    researchRailView.value = 'article-list'
    const matchedName = knowledgeBaseOptions.value.find((item) => item.id === value.id)?.name
    if (matchedName) {
      selectedKnowledgeBaseName.value = matchedName
      return
    }
  }
  if (value.name) {
    selectedKnowledgeBaseName.value = value.name
  }
})

watch(selectedKnowledgeBaseId, (value) => {
  void hydrateResearchRail(value)
})
</script>

<style scoped>
.workspace-page {
  width: 100%;
  max-width: 100vw;
  height: 100dvh;
  min-height: 100dvh;
  position: relative;
  overflow: clip;
  background: #eef4fb;
}

.workspace-backdrop {
  position: absolute;
  inset: 0;
  background:
    linear-gradient(180deg, rgba(243, 248, 255, 0.9), rgba(238, 244, 252, 0.96)),
    url('@/assets/main.jpg') center/cover no-repeat;
  opacity: 0.22;
}

.workspace-frame {
  position: relative;
  z-index: 1;
  height: 100%;
  width: 100%;
  min-width: 0;
  min-height: 0;
  box-sizing: border-box;
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
  max-width: 100%;
  margin: 0 auto;
  padding: 12px 18px 18px;
  overflow: hidden;
}

.workspace-frame > :deep(.workspace-header),
.workspace-frame > :deep(.workspace-shell) {
  border-left: 1px solid rgba(211, 223, 240, 0.9);
  border-right: 1px solid rgba(211, 223, 240, 0.9);
}

.workspace-frame > :deep(.workspace-header) {
  border-top: 1px solid rgba(211, 223, 240, 0.9);
  border-top-left-radius: 24px;
  border-top-right-radius: 24px;
}

.workspace-frame > :deep(.workspace-shell) {
  border-bottom: 1px solid rgba(211, 223, 240, 0.9);
  border-bottom-left-radius: 24px;
  border-bottom-right-radius: 24px;
  overflow: hidden;
}

@media (max-width: 1100px) {
  .workspace-frame {
    padding: 10px;
  }
}

.knowledge-item-preview h2 {
  margin: 0 0 10px;
  color: #1b2a44;
  font-size: 22px;
}

.knowledge-item-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 16px;
  color: #6b7f9c;
  font-size: 13px;
}

.knowledge-item-content {
  margin: 0;
  white-space: pre-wrap;
  font-family: inherit;
  line-height: 1.8;
  color: #22324d;
}
</style>
