<template>
  <div class="crawler-panel">
    <section class="panel-hero">
      <div class="hero-copy">
        <p class="eyebrow">Hermes Results</p>
        <h2>搜索结果与文章详情</h2>
        <p class="hero-desc">
          左侧输入搜索条件，右侧集中查看结果、阅读详情并选择加入知识库。切换到别的导航再回来，当前结果会继续保留。
        </p>
      </div>
      <div class="hero-meta">
        <div class="meta-card">
          <span class="meta-label">当前会话</span>
          <span class="meta-value">{{ conversationId || '等待创建' }}</span>
        </div>
        <div class="meta-card">
          <span class="meta-label">当前模式</span>
          <span class="meta-value">{{ searchTypeLabel }}</span>
        </div>
      </div>
    </section>

    <el-alert
      v-if="errorMessage"
      type="error"
      :closable="false"
      show-icon
      class="status-block"
      :title="errorMessage"
    />

    <section v-if="loading" class="progress-section">
      <div class="progress-panel">
        <div class="progress-title-row">
          <div>
            <div class="progress-title">正在搜索</div>
            <div class="progress-desc">{{ currentProgressText }}</div>
          </div>
          <div class="progress-time">
            已进行 {{ elapsedSeconds }} 秒 · 预计 {{ estimatedRemainingText }}
          </div>
        </div>

        <el-steps direction="vertical" :active="progressStepIndex" finish-status="success" class="progress-steps">
          <el-step
            v-for="(step, index) in progressSteps"
            :key="step.key"
            :title="step.title"
            :description="index === progressStepIndex ? step.description : step.secondary"
          />
        </el-steps>
      </div>
    </section>

    <section v-else-if="articles.length" class="results-section">
      <header class="results-header">
        <div class="results-summary">
          <div class="selection-meta">
            <el-checkbox
              :model-value="allSelected"
              :indeterminate="isIndeterminate"
              @change="handleToggleAll"
            >
              全选
            </el-checkbox>
            <span class="results-count">共 {{ articles.length }} 篇，已选 {{ selectedCount }} 篇</span>
          </div>
          <div class="result-meta-row">
            <span v-if="searchDurationMs" class="meta-info">耗时 {{ formatDuration(searchDurationMs) }}</span>
            <span v-if="sourcesUsed.length" class="meta-info">实际来源：{{ sourcesUsed.join('、') }}</span>
          </div>
        </div>
        <div class="header-actions">
          <el-button text @click="clearSelection" :disabled="selectedCount === 0">清空勾选</el-button>
          <el-button plain @click="handleClearResults">清空结果</el-button>
          <el-button type="success" :disabled="selectedCount === 0" @click="openKbDialog">
            加入知识库
          </el-button>
        </div>
      </header>

      <div class="article-list">
        <article
          v-for="(article, index) in articles"
          :key="buildArticleKey(article, index)"
          class="article-item"
          :class="{ active: article.checked }"
          @click="toggleArticle(index)"
        >
          <div class="article-check">
            <el-checkbox
              :model-value="article.checked"
              @click.stop
              @change="toggleArticle(index)"
            />
          </div>
          <div class="article-main">
            <div class="title-row">
              <h3>{{ article.displayTitle }}</h3>
              <div class="title-actions">
                <el-tag v-if="article.saved" size="small" type="success" effect="light">已入库</el-tag>
                <el-button text type="primary" @click.stop="openArticleDetail(article)">查看详情</el-button>
                <el-link
                  :href="article.source_url"
                  type="primary"
                  :underline="false"
                  target="_blank"
                  @click.stop
                >
                  原文链接
                </el-link>
              </div>
            </div>
            <p class="summary-text">{{ article.summary }}</p>
            <div v-if="article.content_preview" class="preview-text">正文预览：{{ article.content_preview }}</div>
            <div class="meta-row">
              <el-tag effect="plain" round>{{ article.source }}</el-tag>
              <span>{{ formatPublishDate(article.publish_date) }}</span>
              <span v-if="article.authors">作者：{{ article.authors }}</span>
            </div>
            <div v-if="article.keywords?.length" class="keyword-row">
              <el-tag
                v-for="keyword in article.keywords"
                :key="keyword"
                size="small"
                type="info"
                effect="light"
              >
                {{ keyword }}
              </el-tag>
            </div>
          </div>
        </article>
      </div>
    </section>

    <section v-else class="empty-shell">
      <div v-if="hasSearched" class="compact-empty-card">
        <el-empty description="没有检索到符合条件的文章，试着在左侧调整关键词、时效或语种范围。" />
      </div>
      <template v-else>
        <div class="compact-empty-card compact-empty-card--intro">
          <div class="compact-empty-copy">
            <h3>等待发起搜索</h3>
            <p>先在左侧输入检索条件。右侧会在这里展示搜索来源覆盖，开始搜索后再切换成结果与详情区。</p>
          </div>
        </div>
        <section v-if="sourceCategories.length" class="coverage-section">
          <div class="coverage-head">
            <div>
              <h3>搜索来源覆盖</h3>
              <p>还没开始搜索时，右侧先展示当前可覆盖的来源范围，帮助你判断检索面。</p>
            </div>
          </div>
          <div class="coverage-grid">
            <article v-for="source in sourceCategories" :key="source.key" class="coverage-card">
              <div class="coverage-title-row">
                <strong>{{ source.name }}</strong>
                <el-tag size="small" effect="plain">{{ source.sites.length }} 个来源</el-tag>
              </div>
              <p class="coverage-desc">{{ source.description }}</p>
              <div class="coverage-tags">
                <span v-for="site in source.sites" :key="site" class="coverage-tag">{{ site }}</span>
              </div>
            </article>
          </div>
        </section>
      </template>
    </section>

    <el-dialog
      v-model="kbDialogVisible"
      title="加入知识库"
      width="460px"
      :close-on-click-modal="false"
      align-center
    >
      <div class="kb-dialog-body">
        <div class="dialog-tip">将 {{ selectedCount }} 篇已勾选文章写入目标知识库。</div>
        <el-select v-model="targetKbId" placeholder="请选择知识库" style="width: 100%">
          <el-option v-for="kb in knowledgeBaseOptions" :key="kb.id" :label="kb.name" :value="kb.id" />
        </el-select>
      </div>
      <template #footer>
        <el-button @click="kbDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="addingToKb" @click="handleAddToKb">确认添加</el-button>
      </template>
    </el-dialog>

    <el-drawer
      v-model="detailDrawerVisible"
      title="文章详情"
      size="72%"
      destroy-on-close
      :with-header="true"
    >
      <div v-loading="detailLoading" class="detail-shell">
        <template v-if="detailArticle">
          <div class="detail-head">
            <h2>{{ detailArticle.title }}</h2>
            <div class="detail-meta">
              <span>来源：{{ detailArticle.publish || detailSourceName || '网页抓取' }}</span>
              <span v-if="detailArticle.date">时间：{{ detailArticle.date }}</span>
            </div>
            <div class="detail-url">
              原文链接：
              <el-link :href="detailArticle.url" target="_blank" type="primary">
                {{ detailArticle.url }}
              </el-link>
            </div>
          </div>

          <img
            v-if="detailArticle.image_url"
            :src="detailArticle.image_url"
            alt="article cover"
            class="detail-cover"
          />

          <div class="detail-content" v-html="renderArticleContent(detailArticle.content)"></div>
        </template>
        <el-empty v-else description="暂无详情内容" />
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { storeToRefs } from 'pinia'
import { ElMessage } from 'element-plus'
import { getKnowledgeBase } from '@/api/collection'
import { addToKb, getCrawlerArticleDetail, type CrawlerArticleDetail } from '@/api/crawler'
import { useHermesCrawlerStore } from '@/stores/hermesCrawler'

interface KnowledgeBaseOption {
  id: number
  name: string
  count?: number
}

const progressSteps = [
  { key: 'connect', title: '已连接搜索服务', description: '已向知砚后端发起请求，正在等待 Hermes 接管任务。', secondary: '准备就绪' },
  { key: 'search', title: '正在搜索候选来源', description: 'Hermes 正在调用搜索工具，筛选相关网页与文章列表。', secondary: '搜索候选来源' },
  { key: 'fetch', title: '正在抓取文章详情', description: '开始抓取正文并提取标题、摘要、日期与关键词。', secondary: '抓取文章详情' },
  { key: 'format', title: '整理搜索结果', description: '正在汇总结构化结果，即将返回前端。', secondary: '整理结构化结果' },
]

const hermesCrawlerStore = useHermesCrawlerStore()
const {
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

const addingToKb = ref(false)
const kbDialogVisible = ref(false)
const targetKbId = ref<number>()
const knowledgeBaseOptions = ref<KnowledgeBaseOption[]>([])
const detailDrawerVisible = ref(false)
const detailLoading = ref(false)
const detailArticle = ref<CrawlerArticleDetail | null>(null)
const detailSourceName = ref('')

const searchTypeLabel = computed(() => {
  if (searchType.value === 'news') return '新闻资讯'
  if (searchType.value === 'academic') return '学术文献'
  return '自动判断'
})

const currentProgressText = computed(() => progressSteps[progressStepIndex.value]?.description || '')
const estimatedRemainingText = computed(() => `${Math.max(estimatedRemainingSeconds.value, 5)} 秒`)
const selectedCount = computed(() => articles.value.filter((item) => item.checked).length)
const allSelected = computed(() => articles.value.length > 0 && articles.value.every((item) => item.checked))
const isIndeterminate = computed(
  () => selectedCount.value > 0 && selectedCount.value < articles.value.length,
)

const buildArticleKey = (article: any, index: number) =>
  `${article.source_url || article.title}-${article.publish_date}-${index}`

const formatPublishDate = (date: string) => (date ? `发布时间 ${date}` : '发布时间未提供')
const formatDuration = (durationMs: number) => (durationMs < 1000 ? `${durationMs} ms` : `${(durationMs / 1000).toFixed(1)} s`)

const clearSelection = () => {
  articles.value = articles.value.map((item) => ({ ...item, checked: false }))
}

const handleClearResults = () => {
  hermesCrawlerStore.clearResults()
  ElMessage.success('已清空当前搜索结果')
}

const toggleArticle = (index: number) => {
  const current = articles.value[index]
  if (!current) return
  articles.value[index] = { ...current, checked: !current.checked }
}

const handleToggleAll = (value: string | number | boolean) => {
  const checked = Boolean(value)
  articles.value = articles.value.map((item) => ({ ...item, checked }))
}

const fetchKnowledgeBases = async () => {
  try {
    const response: any = await getKnowledgeBase()
    const list = Array.isArray(response.data) ? response.data : []
    knowledgeBaseOptions.value = list.map((item: any) => ({
      id: Number(item.id || item.knowledge_base_id),
      name: item.name,
      count: item.item_count || item.count || 0,
    }))
    if (!targetKbId.value && knowledgeBaseOptions.value.length > 0) {
      targetKbId.value = knowledgeBaseOptions.value[0].id
    }
  } catch (error) {
    console.error('获取知识库列表失败:', error)
  }
}

const openKbDialog = async () => {
  if (selectedCount.value === 0) {
    ElMessage.warning('请先勾选要加入知识库的文章')
    return
  }
  if (knowledgeBaseOptions.value.length === 0) {
    await fetchKnowledgeBases()
  }
  if (knowledgeBaseOptions.value.length === 0) {
    ElMessage.warning('当前没有可用知识库，请先创建知识库')
    return
  }
  kbDialogVisible.value = true
}

const handleAddToKb = async () => {
  if (!targetKbId.value) {
    ElMessage.warning('请选择目标知识库')
    return
  }

  const selectedArticles = articles.value
    .filter((item) => item.checked)
    .map(({ checked, displayTitle, ...article }) => article)

  if (selectedArticles.length === 0) {
    ElMessage.warning('请先勾选要加入知识库的文章')
    return
  }

  addingToKb.value = true
  try {
    const response: any = await addToKb({
      articles: selectedArticles,
      kb_id: targetKbId.value,
    })
    const addedCount = Number(response.data?.added_count || selectedArticles.length)
    const skippedCount = Number(response.data?.skipped_count || 0)
    ElMessage.success(
      skippedCount > 0 ? `已加入 ${addedCount} 篇，跳过 ${skippedCount} 篇重复文章` : `已加入知识库，共 ${addedCount} 篇`,
    )
    const selectedUrls = new Set(selectedArticles.map((item) => item.source_url))
    articles.value = articles.value.map((item) =>
      selectedUrls.has(item.source_url) ? { ...item, checked: false, saved: true } : { ...item, checked: false },
    )
    kbDialogVisible.value = false
  } catch (error: any) {
    console.error('加入知识库失败:', error)
    const backendMessage =
      error?.response?.data?.detail || error?.response?.data?.message || error?.message || '添加失败'
    ElMessage.error(backendMessage)
  } finally {
    addingToKb.value = false
  }
}

const openArticleDetail = async (article: any) => {
  if (!article.source_url || article.source_url === '#') {
    ElMessage.warning('该文章缺少原文链接，暂时无法查看详情')
    return
  }

  detailDrawerVisible.value = true
  detailLoading.value = true
  detailArticle.value = null
  detailSourceName.value = article.source

  try {
    const response: any = await getCrawlerArticleDetail(article.source_url)
    const data = response.data || {}
    detailArticle.value = {
      title: data.title || article.displayTitle,
      content: data.content || article.content_preview || article.summary,
      publish: data.publish || article.source,
      country: data.country,
      date: data.date || article.publish_date,
      image_url: data.image_url,
      image_data: data.image_data,
      url: data.url || article.source_url,
      is_collected: data.is_collected,
    }
  } catch (error: any) {
    console.error('获取文章详情失败:', error)
    const backendMessage =
      error?.response?.data?.detail || error?.response?.data?.message || error?.message || '获取详情失败'
    ElMessage.error(backendMessage)
    detailDrawerVisible.value = false
  } finally {
    detailLoading.value = false
  }
}

const renderArticleContent = (content: string) => {
  if (!content) return '<p>暂无正文内容</p>'

  const normalized = content
    .replace(/\r\n/g, '\n')
    .replace(/\u00a0/g, ' ')
    .replace(/\u3000/g, '')
    .replace(/^(人民网|新华网|中新网|央视网|央广网|澎湃新闻)\1+/, '$1')
    .trim()

  const rawLines = normalized
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)

  const isLeadingMetaLine = (line: string) =>
    /^(首页|>|来源[:：]?|作者[:：]?|责编[:：]?|评论[:：]?|责任编辑[:：]?|原标题[:：]?|字号[:：]?|分享[:：]?|打印|关闭|收藏|转发)/.test(
      line,
    ) ||
    /^\d{4}[/-]\d{1,2}[/-]\d{1,2}/.test(line) ||
    /^(人民网|新华网|中新网|央视网|央广网|澎湃新闻|IT之家|量子位)$/.test(line) ||
    line === 'iPhone之家' ||
    line === 'iPhone新闻'

  const bodyStartIndex = rawLines.findIndex(
    (line) =>
      !isLeadingMetaLine(line) &&
      (/(消息|日电|报道|讯)[，,:：]/.test(line) || /。|！|？/.test(line) || line.length >= 18),
  )

  const bodyLines = (bodyStartIndex >= 0 ? rawLines.slice(bodyStartIndex) : rawLines).filter(
    (line) =>
      !/^(投诉水文|我要纠错|点击进入专题|责任编辑[:：]?|下载.*APP|本文来自|相关阅读|延伸阅读|广告声明|本文地址)/.test(
        line,
      ),
  )

  const rawParagraphs = bodyLines
    .join('\n')
    .replace(/\n{3,}/g, '\n\n')
    .split('\n\n')
    .map((block) =>
      block
        .split('\n')
        .map((line) => line.trim().replace(/^(人民网|新华网|中新网|央视网|央广网|澎湃新闻|IT之家)\1+/, '$1'))
        .filter(Boolean)
        .join('<br>'),
    )
    .filter(Boolean)

  return rawParagraphs.map((paragraph) => `<p>${paragraph}</p>`).join('')
}

fetchKnowledgeBases()
</script>

<style scoped>
.crawler-panel {
  display: flex;
  flex-direction: column;
  gap: 18px;
  min-height: 100%;
  width: 100%;
  padding: 18px 18px 22px;
  color: #1f2937;
  background: linear-gradient(180deg, rgba(248, 250, 252, 0.96) 0%, rgba(255, 255, 255, 0.98) 100%);
  border-radius: 14px;
  box-sizing: border-box;
}
.panel-hero {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(240px, 0.8fr);
  gap: 18px;
  align-items: stretch;
  padding: 22px 24px;
  border: 1px solid #e4ecf7;
  border-radius: 18px;
  background:
    radial-gradient(circle at top right, rgba(64, 158, 255, 0.18), transparent 34%),
    linear-gradient(135deg, #f8fbff 0%, #eef5ff 100%);
}
.eyebrow {
  margin: 0 0 8px;
  font-size: 12px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #409eff;
  font-weight: 700;
}
.hero-copy h2 {
  margin: 0;
  font-size: 28px;
  line-height: 1.35;
  font-weight: 700;
  color: #182230;
}
.hero-desc {
  margin: 14px 0 0;
  max-width: 760px;
  font-size: 14px;
  line-height: 1.75;
  color: #475467;
}
.hero-meta {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.meta-card {
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 16px 18px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.78);
  border: 1px solid rgba(64, 158, 255, 0.14);
}
.meta-label {
  font-size: 12px;
  color: #667085;
}
.meta-value {
  margin-top: 10px;
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
  font-size: 12px;
  line-height: 1.7;
  color: #1d2939;
  word-break: break-all;
}
.status-block {
  margin-top: -4px;
}
.progress-section {
  padding: 6px 0;
}
.progress-panel,
.article-item,
.detail-shell {
  background: #fff;
}
.progress-panel {
  padding: 22px;
  border-radius: 18px;
  border: 1px solid #dde7f3;
  background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
}
.progress-title-row,
.results-header,
.title-row {
  display: flex;
  justify-content: space-between;
  gap: 14px;
  align-items: flex-start;
}
.progress-title {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: #101828;
}
.progress-desc,
.results-count,
.meta-info,
.preview-text,
.dialog-tip,
.detail-meta,
.detail-url {
  font-size: 13px;
  color: #667085;
  line-height: 1.6;
}
.progress-time {
  padding: 8px 12px;
  font-size: 12px;
  color: #355684;
  background: #eef5ff;
  border-radius: 999px;
}
.progress-steps {
  margin-top: 16px;
}
.results-section {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.results-summary {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.selection-meta,
.header-actions,
.result-meta-row,
.meta-row,
.keyword-row,
.title-actions,
.detail-meta {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.article-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.article-item {
  display: grid;
  grid-template-columns: 26px minmax(0, 1fr);
  gap: 14px;
  padding: 18px;
  border-radius: 16px;
  border: 1px solid #e5edf6;
  cursor: pointer;
  transition:
    border-color 0.22s ease,
    box-shadow 0.22s ease,
    transform 0.22s ease;
}
.article-item:hover {
  transform: translateY(-1px);
  border-color: #bfd8ff;
  box-shadow: 0 12px 28px rgba(15, 23, 42, 0.08);
}
.article-item.active {
  border-color: #409eff;
  box-shadow: 0 14px 30px rgba(64, 158, 255, 0.14);
  background: linear-gradient(180deg, #ffffff 0%, #f7fbff 100%);
}
.article-check {
  padding-top: 4px;
}
.title-row h3 {
  margin: 0;
  font-size: 18px;
  line-height: 1.5;
  color: #101828;
}
.summary-text {
  margin: 12px 0 0;
  font-size: 14px;
  line-height: 1.8;
  color: #475467;
}
.preview-text {
  margin-top: 10px;
}
.meta-row,
.keyword-row {
  margin-top: 14px;
}
.empty-shell {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 8px 0 6px;
}
.compact-empty-card {
  padding: 20px 22px;
  border-radius: 18px;
  border: 1px solid #e4ecf7;
  background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
}
.compact-empty-card :deep(.el-empty) {
  padding: 6px 0;
}
.compact-empty-card :deep(.el-empty__image) {
  max-width: 140px;
}
.compact-empty-card--intro {
  display: flex;
  align-items: center;
  min-height: 112px;
}
.compact-empty-copy h3 {
  margin: 0;
  font-size: 20px;
  line-height: 1.45;
  color: #182230;
}
.compact-empty-copy p {
  margin: 10px 0 0;
  font-size: 14px;
  line-height: 1.75;
  color: #667085;
}
.kb-dialog-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.detail-shell {
  min-height: 100%;
  padding: 6px 8px 18px;
}
.detail-head,
.detail-content {
  max-width: 860px;
  margin-left: auto;
  margin-right: auto;
}
.detail-head h2 {
  margin: 0;
  font-size: 28px;
  line-height: 1.45;
  color: #182230;
}
.detail-url {
  margin-top: 8px;
  word-break: break-all;
}
.detail-cover {
  display: block;
  max-width: 100%;
  max-height: 320px;
  margin: 18px auto 0;
  border-radius: 12px;
  object-fit: cover;
}
.detail-content {
  margin-top: 20px;
  color: #1d2939;
  font-size: 16px;
  line-height: 1.95;
}
.detail-content :deep(p) {
  margin: 0 0 18px;
  text-indent: 2em;
}
.detail-content :deep(br) {
  line-height: 1.95;
}
.coverage-section {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 22px;
  border-radius: 18px;
  border: 1px solid #e4ecf7;
  background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
}
.coverage-head h3 {
  margin: 0;
  font-size: 20px;
  line-height: 1.45;
  color: #182230;
}
.coverage-head p,
.coverage-desc {
  margin: 8px 0 0;
  font-size: 13px;
  line-height: 1.75;
  color: #667085;
}
.coverage-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}
.coverage-card {
  padding: 16px 18px;
  border-radius: 16px;
  border: 1px solid #e5edf6;
  background: #fff;
}
.coverage-title-row,
.coverage-tags {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.coverage-tags {
  margin-top: 14px;
}
.coverage-tag {
  display: inline-flex;
  align-items: center;
  padding: 6px 12px;
  font-size: 12px;
  color: #355684;
  background: #eef5ff;
  border-radius: 999px;
}
@media (max-width: 1080px) {
  .panel-hero {
    grid-template-columns: 1fr;
  }
  .coverage-grid {
    grid-template-columns: 1fr;
  }
}
@media (max-width: 960px) {
  .progress-title-row,
  .results-header,
  .title-row {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
