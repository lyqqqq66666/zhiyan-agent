import { defineStore } from 'pinia'
import { ref, watch } from 'vue'

type SearchType = 'auto' | 'news' | 'academic'

export interface HermesArticleState {
  title: string
  summary: string
  source: string
  source_url: string
  publish_date: string
  keywords: string[]
  content_preview?: string
  title_zh?: string
  authors?: string
  checked: boolean
  displayTitle: string
  saved: boolean
}

export interface HermesSourceCategoryState {
  key: string
  name: string
  sites: string[]
  description: string
}

interface PersistedHermesCrawlerState {
  query: string
  hasSearched: boolean
  errorMessage: string
  articles: HermesArticleState[]
  conversationId: string
  searchType: SearchType
  sourceCategories: HermesSourceCategoryState[]
  sourcesUsed: string[]
  searchDurationMs: number
  loading: boolean
  elapsedSeconds: number
  estimatedRemainingSeconds: number
  progressStepIndex: number
}

const STORAGE_KEY = 'zhiyan_hermes_crawler_state'

export const useHermesCrawlerStore = defineStore('hermesCrawler', () => {
  const query = ref('')
  const hasSearched = ref(false)
  const errorMessage = ref('')
  const articles = ref<HermesArticleState[]>([])
  const conversationId = ref('')
  const searchType = ref<SearchType>('auto')
  const sourceCategories = ref<HermesSourceCategoryState[]>([])
  const sourcesUsed = ref<string[]>([])
  const searchDurationMs = ref(0)
  const loading = ref(false)
  const elapsedSeconds = ref(0)
  const estimatedRemainingSeconds = ref(45)
  const progressStepIndex = ref(0)

  const hydrate = () => {
    if (typeof window === 'undefined') return
    const raw = window.sessionStorage.getItem(STORAGE_KEY)
    if (!raw) return
    try {
      const parsed = JSON.parse(raw) as Partial<PersistedHermesCrawlerState>
      query.value = parsed.query || ''
      hasSearched.value = Boolean(parsed.hasSearched)
      errorMessage.value = parsed.errorMessage || ''
      articles.value = Array.isArray(parsed.articles) ? parsed.articles : []
      conversationId.value = parsed.conversationId || ''
      searchType.value = (parsed.searchType as SearchType) || 'auto'
      sourceCategories.value = Array.isArray(parsed.sourceCategories) ? parsed.sourceCategories : []
      sourcesUsed.value = Array.isArray(parsed.sourcesUsed) ? parsed.sourcesUsed : []
      searchDurationMs.value = Number(parsed.searchDurationMs || 0)
      loading.value = false
      elapsedSeconds.value = 0
      estimatedRemainingSeconds.value = 45
      progressStepIndex.value = 0
    } catch (error) {
      console.error('恢复 Hermes 爬虫状态失败:', error)
    }
  }

  const persist = () => {
    if (typeof window === 'undefined') return
    const payload: PersistedHermesCrawlerState = {
      query: query.value,
      hasSearched: hasSearched.value,
      errorMessage: errorMessage.value,
      articles: articles.value,
      conversationId: conversationId.value,
      searchType: searchType.value,
      sourceCategories: sourceCategories.value,
      sourcesUsed: sourcesUsed.value,
      searchDurationMs: searchDurationMs.value,
      loading: false,
      elapsedSeconds: 0,
      estimatedRemainingSeconds: 45,
      progressStepIndex: 0,
    }
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(payload))
  }

  const clearPersistedState = () => {
    query.value = ''
    hasSearched.value = false
    errorMessage.value = ''
    articles.value = []
    conversationId.value = ''
    searchType.value = 'auto'
    sourceCategories.value = []
    sourcesUsed.value = []
    searchDurationMs.value = 0
    loading.value = false
    elapsedSeconds.value = 0
    estimatedRemainingSeconds.value = 45
    progressStepIndex.value = 0
    if (typeof window !== 'undefined') {
      window.sessionStorage.removeItem(STORAGE_KEY)
    }
  }

  const clearResults = () => {
    hasSearched.value = false
    errorMessage.value = ''
    articles.value = []
    sourcesUsed.value = []
    searchDurationMs.value = 0
    loading.value = false
    elapsedSeconds.value = 0
    estimatedRemainingSeconds.value = 45
    progressStepIndex.value = 0
  }

  hydrate()

  watch(
    [query, hasSearched, errorMessage, articles, conversationId, searchType, sourceCategories, sourcesUsed, searchDurationMs],
    () => {
      persist()
    },
    { deep: true },
  )

  return {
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
    clearResults,
    clearPersistedState,
  }
})
