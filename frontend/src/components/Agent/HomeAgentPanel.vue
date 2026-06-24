<template>
  <section class="home-agent-panel">
    <div class="agent-top">
      <div class="agent-name">
        <span class="agent-mark">研</span>
        <div>
          <strong>知砚 Agent</strong>
          <p>从一个研究问题开始，帮你完成资料检索、知识库精读、数据分析与报告生成。</p>
        </div>
      </div>
      <span class="agent-badge">搜 · 读 · 析 · 写</span>
    </div>

    <div class="agent-input-wrap">
      <el-input
        v-model="message"
        type="textarea"
        :autosize="{ minRows: 2, maxRows: 3 }"
        resize="none"
        placeholder="试试：帮我找近一年关于中美贸易摩擦的文章，收藏前 10 篇并推荐分析方法"
        @keydown.enter.exact.prevent="handleSend()"
      />
      <el-button type="primary" :loading="loading" class="send-btn" @click="handleSend()">
        开始研究
      </el-button>
    </div>

    <div class="quick-actions">
      <el-button
        v-for="item in quickPrompts"
        :key="item.label"
        size="small"
        round
        @click="handleQuickPrompt(item.prompt)"
      >
        {{ item.label }}
      </el-button>
    </div>

    <div v-if="hasResult" class="result-area">
      <AgentResultCard
        :reply="lastResponse?.reply"
        :cards="lastResponse?.cards"
        :recommended-actions="lastResponse?.recommended_actions"
        :search-results="lastResponse?.search_results"
        :selected-item-ids="selectedArticleIds"
        @action="handleCardAction"
        @quick-send="handleQuickPrompt"
        @selection-change="selectedArticleIds = $event"
      />
    </div>

    <AgentConfirmDialog
      v-model="confirmVisible"
      :confirmation="pendingConfirmation || lastResponse?.confirmation"
      @confirm="handleConfirm"
    />

    <el-drawer
      v-model="previewDrawerVisible"
      title="文章详情预览"
      size="72%"
      destroy-on-close
    >
      <Newscontent :news="previewNews" :newsid="previewNewsId" />
    </el-drawer>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import router from '@/router'
import { getKnowledgeBase } from '@/api/collection'
import { getNewsContent } from '@/api/news'
import AgentConfirmDialog from './AgentConfirmDialog.vue'
import AgentResultCard from './AgentResultCard.vue'
import Newscontent from '@/components/Newscontent.vue'
import {
  confirmAgentAction,
  sendAgentMessage,
  type AgentAction,
  type AgentChatResponse,
  type AgentConfirmation,
} from '@/api/agent'

const message = ref('')
const loading = ref(false)
const lastResponse = ref<AgentChatResponse | null>(null)
const confirmVisible = ref(false)
const pendingConfirmation = ref<AgentConfirmation | null>(null)
const conversationId = ref<string>()
const selectedArticleIds = ref<number[]>([])
const previewDrawerVisible = ref(false)
const previewNews = ref<any>({})
const previewNewsId = ref(0)
const activeArticleContext = ref<Record<string, any> | null>(null)

const quickPrompts = [
  { label: '找资料', prompt: '帮我找一批关于区域国别研究的材料' },
  { label: '精读知识库', prompt: '总结我的知识库核心观点，并找出主要争议点' },
  { label: '做数据分析', prompt: '帮我判断这批文本适合做什么数据分析' },
  { label: '生成报告', prompt: '基于已有材料生成一份研究报告提纲' },
]

const hasResult = computed(() => {
  return Boolean(
    lastResponse.value?.reply ||
      lastResponse.value?.cards?.length ||
      lastResponse.value?.search_results?.length,
  )
})

const handleSend = async (content = message.value) => {
  const trimmed = content.trim()
  if (!trimmed) {
    ElMessage.info('请输入研究问题')
    return
  }

  loading.value = true
  try {
    const articleContext = buildArticleContextForMessage(trimmed)
    const response = await sendAgentMessage({
      message: trimmed,
      page_context: 'home',
      context_payload: {
        selected_article_ids: selectedArticleIds.value,
        workflow_plan: lastResponse.value?.workflow_plan,
        workflow_mode: lastResponse.value?.workflow_plan?.length ? 'multi_step' : undefined,
        knowledge_base_id: getCurrentKnowledgeBaseId(),
        ...(articleContext || {}),
      },
      conversation_id: conversationId.value,
    })
    lastResponse.value = response
    conversationId.value = response.conversation_id
    pendingConfirmation.value = response.confirmation || null
    confirmVisible.value = Boolean(response.needs_confirmation && response.confirmation)
    message.value = ''
  } catch (error) {
    console.error('Agent request failed:', error)
    ElMessage.error('知砚 Agent 暂时无法响应，请稍后重试')
  } finally {
    loading.value = false
  }
}

const handleQuickPrompt = (prompt: string) => {
  if (handleRecommendedShortcut(prompt)) return
  if (handleHomeQuickPrompt(prompt)) return
  message.value = prompt
  handleSend(prompt)
}

const handleConfirm = async (approved: boolean, extraPayload?: Record<string, any>) => {
  if (!pendingConfirmation.value) return
  try {
    const confirmation = {
      ...pendingConfirmation.value,
      payload: {
        ...(pendingConfirmation.value.payload || {}),
        ...(extraPayload || {}),
      },
    }
    lastResponse.value = await confirmAgentAction(confirmation, approved)
    conversationId.value = lastResponse.value.conversation_id || conversationId.value
    pendingConfirmation.value = lastResponse.value.confirmation || null
    handlePostActionNavigation(lastResponse.value)
  } catch (error) {
    console.error('Agent confirmation failed:', error)
    ElMessage.error('确认操作失败，请稍后重试')
  }
}

const fetchKnowledgeBaseOptions = async () => {
  const response = await getKnowledgeBase()
  const list = Array.isArray(response.data) ? response.data : []
  return list.map((item: any) => ({
    id: item.knowledge_base_id || item.id,
    name: item.name,
    count: item.item_count ?? item.count ?? 0,
  }))
}

const handleCardAction = async (action: AgentAction) => {
  const payload = { ...(action.payload || action.params || {}) }

  if (action.action === 'collect_articles') {
    if (!selectedArticleIds.value.length) {
      ElMessage.info('请先勾选想收藏的本地文章')
      return
    }
    payload.article_ids = selectedArticleIds.value
    if (!payload.knowledge_base_id) {
      try {
        const kbOptions = await fetchKnowledgeBaseOptions()
        if (!kbOptions.length) {
          ElMessage.info('当前还没有知识库，请先创建知识库')
          return
        }
        payload.knowledge_base_options = kbOptions
        payload.knowledge_base_id = kbOptions[0].id
      } catch (error) {
        console.error('Failed to fetch knowledge bases for agent action:', error)
        ElMessage.error('获取知识库列表失败，请稍后重试')
        return
      }
    }
  }

  if (['collect_articles', 'run_analysis', 'generate_report', 'create_kb'].includes(action.action)) {
    pendingConfirmation.value = {
      action: action.action,
      title: action.label,
      description: buildActionDescription(action.action, payload),
      payload,
    }
    confirmVisible.value = true
    return
  }

  if (handleWorkflowAction(action, payload)) {
    return
  }

  if (handleKnowledgeShortcutAction(action, payload)) {
    return
  }

  if (handleImmediateAction(action, payload)) {
    return
  }

  ElMessage.info('这个动作入口还在继续完善中')
}

const buildActionDescription = (action: string, payload: Record<string, any>) => {
  if (action === 'collect_articles') {
    const count = (payload.article_ids || []).length
    return payload.knowledge_base_id
      ? `将把选中的 ${count} 篇文章收藏到目标知识库。`
      : '请选择一个知识库后再执行收藏。'
  }
  if (action === 'run_analysis') {
    return `将为知识库 ${payload.knowledge_base_id || '未指定'} 启动 ${payload.analysis_type || '分析'}。`
  }
  if (action === 'generate_report') {
    return '将基于当前知识库和研究目标生成真实报告。'
  }
  if (action === 'create_kb') {
    return `将创建知识库「${payload.kb_name || payload.name || '新建知识库'}」。`
  }
  return '知砚 Agent 将执行该操作，请确认是否继续。'
}

const handlePostActionNavigation = (response: AgentChatResponse) => {
  if (response.report_handoff) {
    openReportBuilder(response.report_handoff)
    return
  }
  if (response.analysis_handoff) {
    openAnalysisBuilder(response.analysis_handoff)
    return
  }
  if (response.report_id) {
    router.push({ path: '/datareport/history', query: { report_id: response.report_id } })
    return
  }
  if (response.analysis_result_id) {
    router.push('/Analyse')
  }
}

const handleWorkflowAction = (action: AgentAction, payload: Record<string, any>) => {
  if (action.action === 'workflow_continue') {
    const nextStage = payload.next_stage
    if (nextStage) {
      sendAgentMessage({
        message: `继续${nextStage === 'knowledge_base' ? '整理争议点' : nextStage === 'analyze' ? '推荐分析方法' : '准备报告'}`,
        page_context: 'home',
        context_payload: {
          selected_article_ids: selectedArticleIds.value,
          workflow_step_override: nextStage,
          workflow_plan: lastResponse.value?.workflow_plan,
          workflow_mode: 'multi_step',
        },
        conversation_id: conversationId.value,
      }).then((response) => {
        lastResponse.value = response
        conversationId.value = response.conversation_id
        pendingConfirmation.value = response.confirmation || null
        confirmVisible.value = Boolean(response.needs_confirmation && response.confirmation)
      }).catch((error) => {
        console.error('Workflow continue failed:', error)
        ElMessage.error('继续流程失败，请稍后重试')
      })
      return true
    }
  }
  if (action.action === 'open_report_builder') {
    openReportBuilder(payload)
    return true
  }
  if (action.action === 'open_analysis_builder') {
    openAnalysisBuilder(payload)
    return true
  }
  return false
}

const handleKnowledgeShortcutAction = (action: AgentAction, payload: Record<string, any>) => {
  if (action.action === 'read_knowledge_base') {
    triggerKnowledgeBaseRead(payload.knowledge_base_id, payload.knowledge_base_name)
    return true
  }
  if (action.action === 'plan_kb_analysis') {
    triggerKnowledgeBaseAnalysis(payload.knowledge_base_id, payload.knowledge_base_name)
    return true
  }
  if (action.action === 'preview_article') {
    previewArticle(payload)
    return true
  }
  if (action.action === 'translate_article') {
    triggerArticleTranslation(payload)
    return true
  }
  return false
}

const handleRecommendedShortcut = (prompt: string) => {
  const kbId = getCurrentKnowledgeBaseId()
  const kbName = getCurrentKnowledgeBaseName()
  if (!kbId) return false

  if (prompt === '精读这个知识库') {
    triggerKnowledgeBaseRead(kbId, kbName)
    return true
  }
  if (prompt === '对知识库进行分析') {
    triggerKnowledgeBaseAnalysis(kbId, kbName)
    return true
  }
  if (prompt === '翻译英文文章') {
    const article = getCurrentEnglishArticle()
    if (!article) return false
    triggerArticleTranslation(article)
    return true
  }
  return false
}

const handleHomeQuickPrompt = (prompt: string) => {
  if (prompt === '总结我的知识库核心观点，并找出主要争议点') {
    loading.value = true
    sendAgentMessage({
      message: '列出可精读的知识库',
      page_context: 'home',
      context_payload: {
        knowledge_sub_intent: 'read',
      },
      conversation_id: conversationId.value,
    }).then((response) => {
      lastResponse.value = response
      conversationId.value = response.conversation_id
      pendingConfirmation.value = response.confirmation || null
      confirmVisible.value = Boolean(response.needs_confirmation && response.confirmation)
      message.value = ''
    }).catch((error) => {
      console.error('Home quick knowledge-base read failed:', error)
      ElMessage.error('获取知识库列表失败，请稍后重试')
    }).finally(() => {
      loading.value = false
    })
    return true
  }

  if (prompt === '帮我判断这批文本适合做什么数据分析') {
    loading.value = true
    sendAgentMessage({
      message: '列出可分析的知识库',
      page_context: 'home',
      context_payload: {
        analysis_mode: 'plan',
      },
      conversation_id: conversationId.value,
    }).then((response) => {
      lastResponse.value = response
      conversationId.value = response.conversation_id
      pendingConfirmation.value = response.confirmation || null
      confirmVisible.value = Boolean(response.needs_confirmation && response.confirmation)
      message.value = ''
    }).catch((error) => {
      console.error('Home quick analysis planning failed:', error)
      ElMessage.error('获取分析入口失败，请稍后重试')
    }).finally(() => {
      loading.value = false
    })
    return true
  }

  return false
}

const getCurrentKnowledgeBaseId = () => {
  const cards = lastResponse.value?.cards || []
  for (const card of cards) {
    const kbId = card.kb_id || card.knowledge_base_id || card.payload?.knowledge_base_id
    if (kbId) return Number(kbId)
  }
  return undefined
}

const getCurrentKnowledgeBaseName = () => {
  const cards = lastResponse.value?.cards || []
  for (const card of cards) {
    const title = card.title || ''
    const summary = card.summary || ''
    if (title || summary) return title || summary
  }
  return undefined
}

const triggerKnowledgeBaseRead = async (kbId?: number, kbName?: string) => {
  if (!kbId) {
    ElMessage.info('当前没有可继续精读的知识库')
    return
  }
  loading.value = true
  try {
    const response = await sendAgentMessage({
      message: '精读这个知识库',
      page_context: 'home',
      context_payload: {
        selected_article_ids: selectedArticleIds.value,
        knowledge_base_id: kbId,
        knowledge_base_name: kbName,
        knowledge_sub_intent: 'read',
      },
      conversation_id: conversationId.value,
    })
    lastResponse.value = response
    conversationId.value = response.conversation_id
  } catch (error) {
    console.error('Knowledge-base read request failed:', error)
    ElMessage.error('知识库精读失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

const triggerKnowledgeBaseAnalysis = async (kbId?: number, kbName?: string) => {
  if (!kbId) {
    ElMessage.info('当前没有可继续分析的知识库')
    return
  }
  loading.value = true
  try {
    const response = await sendAgentMessage({
      message: '对知识库进行分析',
      page_context: 'home',
      context_payload: {
        knowledge_base_id: kbId,
        knowledge_base_name: kbName,
        analysis_mode: 'plan',
      },
      conversation_id: conversationId.value,
    })
    lastResponse.value = response
    conversationId.value = response.conversation_id
  } catch (error) {
    console.error('Knowledge-base analysis request failed:', error)
    ElMessage.error('分析建议生成失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

const previewArticle = async (payload: Record<string, any>) => {
  const articleId = Number(payload.id || payload.news_id || payload.item_id || 0)
  if (!articleId) {
    ElMessage.info('当前文章暂不支持预览')
    return
  }
  activeArticleContext.value = {
    news_id: articleId,
    article_title: payload.title,
    article_source: payload.source || payload.publisher,
    article_date: payload.date || payload.publishDate,
    language: payload.language,
  }
  try {
    const res = await getNewsContent(articleId)
    previewNews.value = res.data || res
    previewNewsId.value = articleId
    previewDrawerVisible.value = true
  } catch (error) {
    console.error('Preview article failed:', error)
    ElMessage.error('获取文章详情失败，请稍后重试')
  }
}

const triggerArticleTranslation = async (payload: Record<string, any>) => {
  const articleId = Number(payload.id || payload.news_id || payload.item_id || 0)
  if (!articleId) {
    ElMessage.info('当前文章暂不支持全文翻译')
    return
  }
  activeArticleContext.value = {
    news_id: articleId,
    article_title: payload.title,
    article_source: payload.source || payload.publisher,
    article_date: payload.date || payload.publishDate,
    language: payload.language,
  }
  loading.value = true
  try {
    const response = await sendAgentMessage({
      message: `请把这篇英文文章翻译成中文：${payload.title || ''}`,
      page_context: 'home',
      context_payload: {
        news_id: articleId,
        article_id: articleId,
        article_title: payload.title,
        article_source: payload.source || payload.publisher,
        article_date: payload.date || payload.publishDate,
        translate_target_lang: 'zh',
      },
      conversation_id: conversationId.value,
    })
    lastResponse.value = response
    conversationId.value = response.conversation_id
  } catch (error) {
    console.error('Article translation failed:', error)
    ElMessage.error('文章翻译失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

const getCurrentEnglishArticle = () => {
  const cards = lastResponse.value?.cards || []
  for (const card of cards) {
    const results = Array.isArray(card.results) ? card.results : Array.isArray(card.items) ? card.items : []
    const hit = results.find((item: any) => item?.language === 'en' && Number(item?.id || item?.news_id || item?.item_id || 0))
    if (hit) return hit
  }
  return null
}

const buildArticleContextForMessage = (content: string) => {
  const prompt = content.trim()
  if (!prompt || !activeArticleContext.value) return null
  const isArticleFollowup = /这篇|该文|这篇文章|这条文章|原文|译文|翻译/.test(prompt)
  if (!isArticleFollowup) return null
  return {
    ...activeArticleContext.value,
    translate_target_lang: /翻译|译成中文|中文翻译/.test(prompt) ? 'zh' : undefined,
  }
}

const openReportBuilder = (payload: Record<string, any>) => {
  router.push({
    path: '/datareport/preview',
    query: {
      knowledge_base_id: payload.knowledge_base_id,
      analysis_goal: payload.analysis_goal,
      analysis_result_preview_ids: JSON.stringify(payload.analysis_result_preview_ids || []),
    },
  })
}

const openAnalysisBuilder = (payload: Record<string, any>) => {
  router.push({
    path: '/Analyse',
    query: {
      knowledge_base_id: payload.knowledge_base_id,
      algorithms: JSON.stringify(payload.algorithms || []),
      recommended_params: JSON.stringify(payload.recommended_params || {}),
    },
  })
}

const handleImmediateAction = (action: AgentAction, payload: Record<string, any>) => {
  if (['view_report', 'edit_report'].includes(action.action)) {
    router.push({ path: '/datareport/history', query: { report_id: payload.report_id || lastResponse.value?.report_id } })
    return true
  }
  if (action.action === 'export_pdf') {
    ElMessage.info('导出 PDF 入口将在报告页继续完成')
    router.push('/datareport/history')
    return true
  }
  if (action.action === 'search_more') {
    message.value = ''
    return true
  }
  return false
}
</script>

<style scoped>
.home-agent-panel {
  width: min(720px, calc(100vw - 32px));
  margin-top: 24px;
  padding: 18px;
  border: 1px solid rgba(201, 213, 232, 0.86);
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.78);
  box-shadow: 0 18px 44px rgba(31, 41, 55, 0.16);
  backdrop-filter: blur(16px);
}

.agent-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 14px;
}

.agent-name {
  display: flex;
  gap: 10px;
  min-width: 0;
  color: #1f2937;
}

.agent-name strong {
  display: block;
  font-size: 16px;
  line-height: 1.3;
}

.agent-name p {
  margin: 4px 0 0;
  color: #526070;
  font-size: 13px;
  line-height: 1.5;
}

.agent-mark {
  flex: none;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: #eaf2ff;
  color: #2563eb;
  font-weight: 800;
}

.agent-badge {
  flex: none;
  border-radius: 999px;
  padding: 5px 10px;
  background: #eef6ff;
  color: #2563eb;
  border: 1px solid #cfe4ff;
  font-size: 12px;
}

.agent-input-wrap {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 12px;
  align-items: stretch;
}

.agent-input-wrap :deep(.el-textarea__inner) {
  border-radius: 14px;
  border-color: #d7e2f1;
  box-shadow: none;
  line-height: 1.6;
}

.send-btn {
  align-self: stretch;
  border-radius: 12px;
  padding: 0 18px;
  font-weight: 700;
}

.quick-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.quick-actions :deep(.el-button) {
  margin-left: 0;
  background: rgba(248, 251, 255, 0.9);
}

.result-area {
  margin-top: 14px;
  max-height: 260px;
  overflow-y: auto;
  padding-right: 4px;
}

@media (max-width: 760px) {
  .agent-input-wrap {
    grid-template-columns: 1fr;
  }

  .send-btn {
    height: 40px;
  }
}
</style>
