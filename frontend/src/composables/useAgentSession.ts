import axios from 'axios'
import { computed, onUnmounted, ref, unref, watch, type MaybeRef } from 'vue'
import { ElMessage } from 'element-plus'
import { useRoute, useRouter } from 'vue-router'
import { getKnowledgeBase, getKnowledgeBaseItemDetail } from '@/api/collection'
import { transnews, translateTextToChinese } from '@/api/news'
import {
  confirmAgentAction,
  sendAgentMessage,
  type AgentAction,
  type AgentChatResponse,
  type AgentConfirmation,
  type AgentPageContext,
} from '@/api/agent'

export interface AgentSessionMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  response?: AgentChatResponse
  timestamp: number
  isError?: boolean
}

export interface AgentRecentSession {
  conversationId: string
  title: string
  lastUserMessage: string
  updatedAt: number
}

interface AgentSessionSnapshot {
  conversationId: string
  title: string
  messages: AgentSessionMessage[]
  lastResponse: AgentChatResponse | null
  selectedArticleIds: number[]
  activeArticleContext: Record<string, any> | null
  updatedAt: number
}

export interface AgentSessionOptions {
  pageContext: MaybeRef<AgentPageContext>
  baseContextPayload?: MaybeRef<Record<string, any> | undefined>
  storageKey?: string
  routeSync?: boolean
  onPreviewArticle?: (payload: Record<string, any>) => void | Promise<void>
}

const DEFAULT_STORAGE_KEY = 'agent_workspace_conversation_id'
const DEFAULT_RECENT_SESSIONS_KEY = 'agent_workspace_recent_sessions'
const DEFAULT_SESSION_SNAPSHOTS_KEY = 'agent_workspace_session_snapshots'

export const useAgentSession = (options: AgentSessionOptions) => {
  const router = useRouter()
  const route = useRoute()

  const message = ref('')
  const loading = ref(false)
  const lastResponse = ref<AgentChatResponse | null>(null)
  const confirmVisible = ref(false)
  const pendingConfirmation = ref<AgentConfirmation | null>(null)
  const conversationId = ref<string>()
  const selectedArticleIds = ref<number[]>([])
  const messages = ref<AgentSessionMessage[]>([])
  const activeArticleContext = ref<Record<string, any> | null>(null)
  const currentAbortController = ref<AbortController | null>(null)
  const recentSessions = ref<AgentRecentSession[]>([])
  const analysisStatusPollTimer = ref<number | null>(null)

  const storageKey = options.storageKey || DEFAULT_STORAGE_KEY
  const recentSessionsKey = `${storageKey}:${DEFAULT_RECENT_SESSIONS_KEY}`
  const snapshotsKey = `${storageKey}:${DEFAULT_SESSION_SNAPSHOTS_KEY}`

  const normalizedCards = computed(() => {
    const cards = lastResponse.value?.cards ? [...lastResponse.value.cards] : []
    if (lastResponse.value?.search_results?.length && !cards.some((card) => card.type === 'search_results')) {
      cards.push({
        type: 'search_results',
        title: '搜索结果',
        summary: `找到 ${lastResponse.value.search_results.length} 条相关材料`,
        items: lastResponse.value.search_results,
      })
    }
    return cards
  })

  const selectedArticles = computed(() => {
    const resultMap = new Map<number, any>()
    normalizedCards.value.forEach((card) => {
      const items = Array.isArray(card.items)
        ? card.items
        : Array.isArray(card.results)
          ? card.results
          : Array.isArray(card.articles)
            ? card.articles
            : []
      items.forEach((item: any) => {
        const id = Number(item?.id ?? item?.news_id ?? item?.item_id ?? 0)
        if (id) resultMap.set(id, item)
      })
    })
    return selectedArticleIds.value.map((id) => resultMap.get(id)).filter(Boolean)
  })

  const activeKnowledgeBase = computed(() => {
    for (const card of normalizedCards.value) {
      const knowledgeBaseId = card.kb_id || card.knowledge_base_id || card.payload?.knowledge_base_id
      const knowledgeBaseName =
        card.knowledge_base_name || card.kb_name || card.payload?.knowledge_base_name
      if (knowledgeBaseId || knowledgeBaseName) {
        return {
          id: knowledgeBaseId ? Number(knowledgeBaseId) : undefined,
          name: knowledgeBaseName,
          count: card.item_count ?? card.count,
        }
      }
    }
    return undefined
  })

  const analysisSummary = computed(() => {
    const analysisCard = normalizedCards.value.find((card) =>
      ['analysis_summary', 'analysis_planning', 'workflow_stage'].includes(card.type || ''),
    )
    if (!analysisCard) return undefined
    return {
      title: analysisCard.title || '分析建议',
      summary:
        analysisCard.summary ||
        analysisCard.content ||
        analysisCard.overview ||
        analysisCard.key_findings,
      algorithms: Array.isArray(analysisCard.algorithms)
        ? analysisCard.algorithms
        : Array.isArray(analysisCard.algorithm_names)
          ? analysisCard.algorithm_names
          : [],
      nextStage: analysisCard.next_stage,
      keyFindings: analysisCard.key_findings,
      algorithmInsights: analysisCard.algorithm_insights,
      progress: analysisCard.progress,
      status: analysisCard.status,
    }
  })

  const compareSummary = computed(() => {
    const compareCard = normalizedCards.value.find((card) => card.type === 'kb_compare')
    if (!compareCard) return undefined
    const items = Array.isArray(compareCard.items) ? compareCard.items : []
    return {
      title: compareCard.title || '文章比较结果',
      summary: compareCard.summary || '当前已完成文章异同与争议比较。',
      commonPoints: items.filter((item: any) => String(item?.title || '').includes('共同点')).slice(0, 3),
      differences: items.filter((item: any) => String(item?.title || '').includes('差异')).slice(0, 3),
      controversies: items.filter((item: any) => String(item?.title || '').includes('争议')).slice(0, 3),
    }
  })

  const translationPreview = computed(() => {
    const translationCard = normalizedCards.value.find((card) => card.type === 'translation')
    if (!translationCard) return undefined
    return {
      sourceTitle: translationCard.original_title,
      translatedTitle: translationCard.translated_title,
      sourceText: translationCard.original,
      translatedText: translationCard.translated,
    }
  })

  const routeConversationId = computed(() => {
    const raw = route.query.conversation_id
    return typeof raw === 'string' ? raw : undefined
  })

  const syncConversationId = (id?: string) => {
    if (!id) return
    conversationId.value = id
    if (typeof window !== 'undefined') {
      localStorage.setItem(storageKey, id)
    }
    if (options.routeSync !== false && route.query.conversation_id !== id) {
      void router.replace({
        query: {
          ...route.query,
          conversation_id: id,
        },
      })
    }
  }

  const clearConversationId = () => {
    conversationId.value = undefined
    if (typeof window !== 'undefined') {
      localStorage.removeItem(storageKey)
    }
    if (options.routeSync !== false && route.query.conversation_id) {
      const nextQuery = { ...route.query }
      delete nextQuery.conversation_id
      void router.replace({ query: nextQuery })
    }
  }

  const restoreConversationId = () => {
    if (routeConversationId.value) {
      syncConversationId(routeConversationId.value)
      return routeConversationId.value
    }
    if (typeof window === 'undefined') return undefined
    const stored = localStorage.getItem(storageKey) || undefined
    if (stored) syncConversationId(stored)
    return stored
  }

  const loadRecentSessions = () => {
    if (typeof window === 'undefined') return
    try {
      const raw = localStorage.getItem(recentSessionsKey)
      recentSessions.value = raw ? JSON.parse(raw) : []
    } catch (error) {
      console.error('Failed to restore recent sessions:', error)
      recentSessions.value = []
    }
  }

  const persistRecentSessions = () => {
    if (typeof window === 'undefined') return
    localStorage.setItem(recentSessionsKey, JSON.stringify(recentSessions.value.slice(0, 8)))
  }

  const loadSessionSnapshots = () => {
    if (typeof window === 'undefined') return {}
    try {
      const raw = localStorage.getItem(snapshotsKey)
      return raw ? JSON.parse(raw) : {}
    } catch (error) {
      console.error('Failed to restore session snapshots:', error)
      return {}
    }
  }

  const persistSessionSnapshot = (titleHint?: string) => {
    const id = conversationId.value
    if (!id) return
    const snapshots = loadSessionSnapshots()
    const title =
      titleHint ||
      recentSessions.value.find((item) => item.conversationId === id)?.title ||
      messages.value.find((item) => item.role === 'user')?.content?.slice(0, 18) ||
      '未命名对话'
    const snapshot: AgentSessionSnapshot = {
      conversationId: id,
      title,
      messages: messages.value,
      lastResponse: lastResponse.value,
      selectedArticleIds: selectedArticleIds.value,
      activeArticleContext: activeArticleContext.value,
      updatedAt: Date.now(),
    }
    snapshots[id] = snapshot
    localStorage.setItem(snapshotsKey, JSON.stringify(snapshots))
  }

  const removeSessionSnapshot = (id: string) => {
    if (typeof window === 'undefined') return
    const snapshots = loadSessionSnapshots()
    delete snapshots[id]
    localStorage.setItem(snapshotsKey, JSON.stringify(snapshots))
  }

  const updateRecentSessions = (lastUserMessage: string) => {
    const id = conversationId.value
    if (!id || !lastUserMessage.trim()) return
    const title = lastUserMessage.trim().slice(0, 18)
    const nextEntry: AgentRecentSession = {
      conversationId: id,
      title,
      lastUserMessage: lastUserMessage.trim(),
      updatedAt: Date.now(),
    }
    recentSessions.value = [
      nextEntry,
      ...recentSessions.value.filter((item) => item.conversationId !== id),
    ].slice(0, 8)
    persistRecentSessions()
    persistSessionSnapshot(title)
  }

  const createAssistantMessage = (response: AgentChatResponse): AgentSessionMessage => ({
    id: `assistant-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    role: 'assistant',
    content: response.reply || '',
    response,
    timestamp: Date.now(),
  })

  const processResponse = (response: AgentChatResponse) => {
    lastResponse.value = response
    pendingConfirmation.value = response.confirmation || null
    confirmVisible.value = Boolean(response.needs_confirmation && response.confirmation)
    syncConversationId(response.conversation_id || conversationId.value)
    messages.value.push(createAssistantMessage(response))
    persistSessionSnapshot()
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

  const buildKnowledgeBaseIntentContext = (content: string) => {
    const prompt = content.trim()
    const baseContext = unref(options.baseContextPayload) || {}
    const knowledgeBaseId = baseContext.knowledge_base_id
    if (!prompt || !knowledgeBaseId) return null

    const analyzeIntentPattern = /开始分析|启动分析|执行分析|做分析|聚类|情感分析|社会网络|回归分析/
    if (analyzeIntentPattern.test(prompt)) {
      return {
        analysis_mode: 'plan',
        knowledge_base_id: knowledgeBaseId,
        knowledge_base_name: baseContext.knowledge_base_name,
      }
    }

    const readIntentPattern = /解读|精读|总结|梳理|概括|归纳|争议|核心观点|研究空白/
    if (!readIntentPattern.test(prompt)) return null

    return {
      knowledge_sub_intent: 'read',
      knowledge_base_id: knowledgeBaseId,
      knowledge_base_name: baseContext.knowledge_base_name,
    }
  }

  const openReportBuilder = (payload: Record<string, any>) => {
    void router.push({
      path: '/datareport/preview',
      query: {
        knowledge_base_id: payload.knowledge_base_id,
        analysis_goal: payload.analysis_goal,
        analysis_result_preview_ids: JSON.stringify(payload.analysis_result_preview_ids || []),
      },
    })
  }

  const openAnalysisBuilder = (payload: Record<string, any>) => {
    void router.push({
      path: '/Analyse',
      query: {
        knowledge_base_id: payload.knowledge_base_id,
        algorithms: JSON.stringify(payload.algorithms || []),
        recommended_params: JSON.stringify(
          payload.recommended_params || payload.algorithm_params || {},
        ),
      },
    })
  }

  const openAnalysisResult = (payload: Record<string, any>) => {
    void router.push({
      path: '/Analyse',
      query: {
        knowledge_base_id: payload.knowledge_base_id,
        task_id: payload.task_id,
      },
    })
  }

  const handlePostActionNavigation = (response: AgentChatResponse) => {
    // 工作台内优先沉淀结果，不再因分析/报告结果自动跳转页面。
    // 详情页查看交由显式 action 按钮触发。
    void response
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
    if (action === 'run_analysis_task') {
      return `将为知识库 ${payload.knowledge_base_name || payload.knowledge_base_id || '未指定'} 启动综合分析任务。`
    }
    if (action === 'generate_report') {
      return '将基于当前知识库和研究目标生成真实报告。'
    }
    if (action === 'create_kb') {
      return `将创建知识库「${payload.kb_name || payload.name || '新建知识库'}」。`
    }
    return '知砚 Agent 将执行该操作，请确认是否继续。'
  }

  const sendMessage = async (content = message.value, contextOverrides: Record<string, any> = {}) => {
    const trimmed = content.trim()
    if (!trimmed) {
      ElMessage.info('请输入研究问题')
      return null
    }

    messages.value.push({
      id: `user-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      role: 'user',
      content: trimmed,
      timestamp: Date.now(),
    })

    loading.value = true
    currentAbortController.value = new AbortController()
    try {
      const response = await sendAgentMessage({
        message: trimmed,
        page_context: unref(options.pageContext),
        context_payload: {
          ...(unref(options.baseContextPayload) || {}),
          ...contextOverrides,
          ...(buildKnowledgeBaseIntentContext(trimmed) || {}),
          selected_article_ids: selectedArticleIds.value,
          ...(buildArticleContextForMessage(trimmed) || {}),
        },
        conversation_id: conversationId.value,
      }, {
        signal: currentAbortController.value.signal,
      })
      processResponse(response)
      updateRecentSessions(trimmed)
      message.value = ''
      return response
    } catch (error) {
      if (axios.isCancel(error) || (error instanceof Error && error.name === 'CanceledError')) {
        ElMessage.info('已停止当前生成')
        return null
      }
      console.error('Agent request failed:', error)
      let errorMessage = '知砚 Agent 暂时无法响应，请稍后重试'
      if (axios.isAxiosError(error)) {
        if (error.code === 'ECONNABORTED') {
          errorMessage = '知砚 Agent 响应超时了，你可以稍后重试，或缩短当前问题范围。'
        } else if (!error.response) {
          errorMessage = '知砚 Agent 当前连不上后端服务，请确认本地后端是否正常运行。'
        } else if (error.response.status >= 500) {
          errorMessage = '知砚 Agent 后端处理失败，请稍后重试。'
        }
      }
      ElMessage.error(errorMessage)
      messages.value.push({
        id: `error-${Date.now()}`,
        role: 'assistant',
        content: errorMessage,
        timestamp: Date.now(),
        isError: true,
      })
      return null
    } finally {
      loading.value = false
      currentAbortController.value = null
    }
  }

  const confirmAction = async (approved: boolean, extraPayload?: Record<string, any>) => {
    if (!pendingConfirmation.value) return null
    try {
      const confirmation = {
        ...pendingConfirmation.value,
        payload: {
          ...(pendingConfirmation.value.payload || {}),
          ...(extraPayload || {}),
        },
      }
      const response = await confirmAgentAction(confirmation, approved)
      processResponse(response)
      handlePostActionNavigation(response)
      persistSessionSnapshot()
      return response
    } catch (error) {
      console.error('Agent confirmation failed:', error)
      ElMessage.error('确认操作失败，请稍后重试')
      return null
    }
  }

  const handleWorkflowAction = async (action: AgentAction, payload: Record<string, any>) => {
    if (action.action === 'workflow_continue') {
      const nextStage = payload.next_stage
      if (!nextStage) return false
      await sendMessage(
        `继续${nextStage === 'knowledge_base' ? '整理争议点' : nextStage === 'analyze' ? '推荐分析方法' : '准备报告'}`,
        {
          workflow_step_override: nextStage,
          workflow_plan: lastResponse.value?.workflow_plan,
          workflow_mode: 'multi_step',
        },
      )
      return true
    }
    if (action.action === 'open_report_builder') {
      openReportBuilder(payload)
      return true
    }
    if (action.action === 'open_analysis_builder') {
      openAnalysisBuilder(payload)
      return true
    }
    if (action.action === 'open_analysis_result') {
      openAnalysisResult(payload)
      return true
    }
    return false
  }

  const executeAgentAction = async (
    actionName: string,
    payload: Record<string, any>,
    options: { silent?: boolean } = {},
  ) => {
    try {
      if (!options.silent) {
        loading.value = true
      }
      const response = await confirmAgentAction(
        {
          action: actionName,
          payload,
        },
        true,
      )
      processResponse(response)
      handlePostActionNavigation(response)
      return response
    } catch (error) {
      console.error(`Agent action ${actionName} failed:`, error)
      if (!options.silent) {
        ElMessage.error('执行操作失败，请稍后重试')
      }
      return null
    } finally {
      if (!options.silent) {
        loading.value = false
      }
    }
  }

  const triggerKnowledgeBaseRead = async (kbId?: number, kbName?: string) => {
    if (!kbId) {
      ElMessage.info('当前没有可继续精读的知识库')
      return false
    }
    await sendMessage(
      `请基于知识库「${kbName || '当前知识库'}」做研究解读，直接给出核心议题、研究脉络、常见方法、主要发现、争议空白和下一步建议，不要返回报告参数。`,
      {
        knowledge_base_id: kbId,
        knowledge_base_name: kbName,
        knowledge_sub_intent: 'read',
      },
    )
    return true
  }

  const triggerKnowledgeBaseAnalysis = async (kbId?: number, kbName?: string) => {
    if (!kbId) {
      ElMessage.info('当前没有可继续分析的知识库')
      return false
    }
    await sendMessage('对知识库进行分析', {
      knowledge_base_id: kbId,
      knowledge_base_name: kbName,
      analysis_mode: 'plan',
    })
    return true
  }

  const triggerArticleTranslation = async (payload: Record<string, any>) => {
    const newsId = Number(payload.news_id || 0)
    const itemId = Number(payload.item_id || 0)
    if (!newsId && !itemId) {
      ElMessage.info('当前文章暂不支持全文翻译')
      return false
    }
    activeArticleContext.value = {
      ...(newsId ? { news_id: newsId } : {}),
      ...(itemId ? { item_id: itemId } : {}),
      article_title: payload.title,
      article_source: payload.source || payload.publisher,
      article_date: payload.date || payload.publishDate,
      language: payload.language,
    }
    loading.value = true
    try {
      let response: any
      let originalText = payload.clean_content || payload.content || ''

      if (newsId) {
        response = await transnews(newsId)
      } else {
        const detail: any = await getKnowledgeBaseItemDetail(itemId)
        const detailData = detail?.data || detail || {}
        const content = detailData.clean_content || detailData.content || ''
        if (!content) {
          ElMessage.info('当前条目暂无可翻译正文')
          return false
        }
        originalText = content
        response = await translateTextToChinese({
          title: detailData.title || payload.title,
          content,
          source_lang: detailData.language || payload.language || 'auto',
        })
      }

      const result = response?.data || response
      const translatedTitle = result?.data?.translated_title || result?.translated_title || ''
      const translatedContent = result?.data?.translated_content || result?.translated_content || ''
      if (!translatedContent) {
        ElMessage.error(result?.message || '翻译失败，请稍后重试')
        return false
      }

      processResponse({
        reply: `已按当前文章内容完成中文翻译。${translatedTitle ? `标题已同步翻译为「${translatedTitle}」。` : ''}`,
        cards: [
          {
            type: 'translation',
            title: translatedTitle || payload.title || '翻译结果',
            summary: `${payload.source || payload.publisher || '未知来源'} · ${payload.date || payload.publishDate || '未知日期'}`,
            original: originalText,
            translated: translatedContent,
            translated_title: translatedTitle,
            original_title: payload.title,
            source_lang: 'auto',
            target_lang: 'zh',
          },
        ],
      })
    } catch (error) {
      console.error('Translate article failed:', error)
      ElMessage.error('翻译失败，请稍后重试')
      return false
    } finally {
      loading.value = false
    }
    return true
  }

  const handleImmediateAction = (action: AgentAction, payload: Record<string, any>) => {
    if (['view_report', 'edit_report'].includes(action.action)) {
      void router.push({
        path: '/datareport/history',
        query: { report_id: payload.report_id || lastResponse.value?.report_id },
      })
      return true
    }
    if (action.action === 'export_pdf') {
      ElMessage.info('导出 PDF 入口将在报告页继续完成')
      void router.push('/datareport/history')
      return true
    }
    if (action.action === 'search_more') {
      message.value = ''
      return true
    }
    if (action.action === 'open_analysis_result') {
      openAnalysisResult(payload)
      return true
    }
    return false
  }

  const handleCardAction = async (action: AgentAction) => {
    const payload: Record<string, any> = {
      ...(unref(options.baseContextPayload) || {}),
      ...(action.payload || action.params || {}),
    }

    if (action.action === 'quick_send' && typeof payload.message === 'string') {
      await sendMessage(payload.message, payload.context_payload || {})
      return
    }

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

    if (
      ['collect_articles', 'run_analysis', 'run_analysis_task', 'generate_report', 'create_kb'].includes(
        action.action,
      )
    ) {
      pendingConfirmation.value = {
        action: action.action,
        title: action.label,
        description: buildActionDescription(action.action, payload),
        payload,
      }
      confirmVisible.value = true
      return
    }

    if (await handleWorkflowAction(action, payload)) return

    if (action.action === 'read_knowledge_base') {
      await triggerKnowledgeBaseRead(payload.knowledge_base_id, payload.knowledge_base_name)
      return
    }
    if (action.action === 'plan_kb_analysis') {
      await triggerKnowledgeBaseAnalysis(payload.knowledge_base_id, payload.knowledge_base_name)
      return
    }
    if (action.action === 'preview_article') {
      const articleId = Number(payload.id || payload.news_id || payload.item_id || 0)
      activeArticleContext.value = {
        news_id: articleId,
        article_title: payload.title,
        article_source: payload.source || payload.publisher,
        article_date: payload.date || payload.publishDate,
        language: payload.language,
      }
      await options.onPreviewArticle?.(payload)
      return
    }
    if (action.action === 'translate_article') {
      await triggerArticleTranslation(payload)
      return
    }

    if (['check_analysis_status', 'generate_analysis_overview', 'prepare_report'].includes(action.action)) {
      await executeAgentAction(action.action, payload)
      return
    }

    if (handleImmediateAction(action, payload)) return

    ElMessage.info('这个动作入口还在继续完善中')
  }

  watch(routeConversationId, (id) => {
    if (id && id !== conversationId.value) {
      conversationId.value = id
    }
  })

  loadRecentSessions()

  const clearAnalysisStatusPolling = () => {
    if (analysisStatusPollTimer.value) {
      window.clearInterval(analysisStatusPollTimer.value)
      analysisStatusPollTimer.value = null
    }
  }

  const startAnalysisStatusPolling = (taskId: string, payload: Record<string, any> = {}) => {
    if (typeof window === 'undefined' || !taskId) return
    clearAnalysisStatusPolling()
    analysisStatusPollTimer.value = window.setInterval(() => {
      void executeAgentAction(
        'check_analysis_status',
        {
          task_id: taskId,
          ...payload,
        },
        { silent: true },
      )
    }, 4000)
  }

  watch(
    lastResponse,
    (response) => {
      const statusCard = response?.cards?.find((card) => card.type === 'analysis_task_status')
      if (!statusCard?.task_id) {
        clearAnalysisStatusPolling()
        return
      }
      const status = String(statusCard.status || '')
      if (['pending', 'running'].includes(status)) {
        startAnalysisStatusPolling(statusCard.task_id, {
          kb_name: statusCard.kb_name,
        })
        return
      }
      clearAnalysisStatusPolling()
    },
    { deep: true },
  )

  onUnmounted(() => {
    clearAnalysisStatusPolling()
  })

  const stopGenerating = () => {
    currentAbortController.value?.abort()
  }

  const resumeConversation = (id: string) => {
    syncConversationId(id)
    const snapshot = loadSessionSnapshots()[id] as AgentSessionSnapshot | undefined
    if (snapshot) {
      messages.value = snapshot.messages || []
      lastResponse.value = snapshot.lastResponse || null
      selectedArticleIds.value = snapshot.selectedArticleIds || []
      activeArticleContext.value = snapshot.activeArticleContext || null
      pendingConfirmation.value = snapshot.lastResponse?.confirmation || null
      confirmVisible.value = false
      return
    }
    messages.value = []
    lastResponse.value = null
    pendingConfirmation.value = null
    confirmVisible.value = false
  }

  const createNewConversation = () => {
    currentAbortController.value?.abort()
    clearConversationId()
    messages.value = []
    lastResponse.value = null
    pendingConfirmation.value = null
    confirmVisible.value = false
    selectedArticleIds.value = []
    activeArticleContext.value = null
    message.value = ''
  }

  const renameConversation = (id: string, title: string) => {
    const trimmed = title.trim()
    if (!trimmed) return
    recentSessions.value = recentSessions.value.map((item) =>
      item.conversationId === id ? { ...item, title: trimmed } : item,
    )
    persistRecentSessions()
    const snapshots = loadSessionSnapshots()
    if (snapshots[id]) {
      snapshots[id].title = trimmed
      localStorage.setItem(snapshotsKey, JSON.stringify(snapshots))
    }
  }

  const deleteConversation = (id: string) => {
    recentSessions.value = recentSessions.value.filter((item) => item.conversationId !== id)
    persistRecentSessions()
    removeSessionSnapshot(id)
    if (conversationId.value === id) {
      const next = recentSessions.value[0]
      if (next) {
        resumeConversation(next.conversationId)
      } else {
        createNewConversation()
      }
    }
  }

  const currentConversationTitle = computed(() => {
    const id = conversationId.value
    if (!id) return '未命名研究会话'
    return (
      recentSessions.value.find((item) => item.conversationId === id)?.title ||
      messages.value.find((item) => item.role === 'user')?.content?.slice(0, 18) ||
      '未命名研究会话'
    )
  })

  return {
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
    compareSummary,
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
    canStop: computed(() => loading.value && Boolean(currentAbortController.value)),
    setMessage: (value: string) => {
      message.value = value
    },
  }
}
