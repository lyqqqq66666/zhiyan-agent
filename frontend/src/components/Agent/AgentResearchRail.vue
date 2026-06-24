<template>
  <aside class="research-rail">
    <div class="rail-header">
      <div>
        <div class="eyebrow">研究栏</div>
        <h3>我的研究</h3>
      </div>
      <button
        v-if="viewMode === 'article-list'"
        type="button"
        class="back-button"
        @click="$emit('change-view', 'knowledge-list')"
      >
        返回知识库
      </button>
    </div>

    <div class="rail-body">
      <section v-if="viewMode === 'knowledge-list'" class="rail-section">
        <div class="section-title-row">
          <button type="button" class="section-toggle" @click="knowledgeSectionExpanded = !knowledgeSectionExpanded">
            <span class="section-title">我的知识库</span>
            <el-icon class="section-toggle-icon" :class="{ collapsed: !knowledgeSectionExpanded }"><ArrowDown /></el-icon>
          </button>
          <span class="section-count">{{ knowledgeBases.length }} 个</span>
        </div>
        <div v-if="knowledgeSectionExpanded && knowledgeBases.length" class="knowledge-list">
          <article
            v-for="kb in visibleKnowledgeBases"
            :key="kb.id"
            class="knowledge-card"
            :class="{ active: kb.id === activeKnowledgeBaseId }"
            @click="$emit('open-knowledge-base', kb.id)"
          >
            <div class="knowledge-icon">库</div>
            <div class="knowledge-main">
              <strong>{{ kb.name }}</strong>
              <p>{{ kb.description || '围绕这组材料继续精读、分析、翻译与写作。' }}</p>
              <div class="knowledge-meta">
                <span>{{ kb.count ?? 0 }} 篇文献</span>
                <span v-if="kb.updatedLabel">{{ kb.updatedLabel }}</span>
              </div>
            </div>
            <el-dropdown trigger="click" placement="bottom-end" @command="(command: string | number | object) => emitKnowledgeCommand(command, kb)">
              <button type="button" class="menu-trigger" aria-label="知识库更多操作" @click.stop>
                <el-icon><MoreFilled /></el-icon>
              </button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="interpret">解读</el-dropdown-item>
                  <el-dropdown-item command="view_articles">查看文章</el-dropdown-item>
                  <el-dropdown-item command="analysis_records">数据分析记录</el-dropdown-item>
                  <el-dropdown-item command="report_records">报告记录</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </article>
          <button
            v-if="knowledgeBases.length > defaultKnowledgeBaseCount"
            type="button"
            class="inline-expand-button"
            @click="showAllKnowledgeBases = !showAllKnowledgeBases"
          >
            {{ showAllKnowledgeBases ? '收起部分知识库' : `展开全部 ${knowledgeBases.length} 个知识库` }}
          </button>
        </div>
        <div v-else-if="knowledgeSectionExpanded" class="empty-block">当前还没有知识库，选择知识库后这里会显示你的研究底座。</div>
        <div v-else class="collapsed-summary">已收起知识库列表，展开后可快速切换和查看详情。</div>
      </section>

      <section v-else class="rail-section">
        <div class="section-title-row">
          <div>
            <span class="section-title">{{ activeKnowledgeBaseName || '当前知识库' }}</span>
            <div class="section-hint">点击文章可查看详情，或通过右侧菜单直接解读、翻译。</div>
          </div>
          <span class="section-count">{{ articles.length }} 篇</span>
        </div>
        <div v-if="articles.length" class="article-list">
          <article
            v-for="article in articles"
            :key="article.id"
            class="article-card"
            @click="$emit('open-article', article)"
          >
            <div class="article-main">
              <strong>{{ article.title }}</strong>
              <p>{{ article.source || article.publisher || '未知来源' }}</p>
              <div class="article-meta">
                <span v-if="article.publishDate || article.date">{{ article.publishDate || article.date }}</span>
                <span v-if="article.language === 'en'">英文</span>
              </div>
            </div>
            <el-dropdown trigger="click" placement="bottom-end" @command="(command: string | number | object) => emitArticleCommand(command, article)">
              <button type="button" class="menu-trigger" aria-label="文章更多操作" @click.stop>
                <el-icon><MoreFilled /></el-icon>
              </button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="interpret">解读</el-dropdown-item>
                  <el-dropdown-item command="translate">翻译</el-dropdown-item>
                  <el-dropdown-item command="view">查看文章</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </article>
        </div>
        <div v-else class="empty-block">当前知识库还没有可展示的文章，后续会随着知识库加载和会话沉淀逐步补齐。</div>
      </section>

      <section class="rail-section records-section">
        <div class="section-title-row">
          <span class="section-title">研究记录</span>
        </div>
        <div class="record-group">
          <div class="record-title">数据分析记录</div>
          <div v-if="analysisRecords.length" class="record-list">
            <button
              v-for="record in analysisRecords.slice(0, 4)"
              :key="record.id"
              type="button"
              class="record-item"
              @click="$emit('open-analysis-records')"
            >
              <strong>{{ record.title }}</strong>
              <span>{{ record.subtitle }}</span>
            </button>
          </div>
          <div v-else class="empty-inline">当前知识库下还没有可视化分析记录。</div>
        </div>
        <div class="record-group">
          <div class="record-title">报告记录</div>
          <div v-if="reportRecords.length" class="record-list">
            <button
              v-for="record in reportRecords.slice(0, 4)"
              :key="record.id"
              type="button"
              class="record-item"
              @click="$emit('open-report-records', record.id)"
            >
              <strong>{{ record.title }}</strong>
              <span>{{ record.subtitle }}</span>
            </button>
          </div>
          <div v-else class="empty-inline">当前知识库下还没有报告记录。</div>
        </div>
      </section>

      <section v-if="translationPreview || analysisSummary" class="rail-section insights-section">
        <div class="section-title-row">
          <span class="section-title">当前会话沉淀</span>
        </div>
        <div v-if="analysisSummary" class="insight-card">
          <strong>{{ analysisSummary.title || '分析摘要' }}</strong>
          <p>{{ analysisSummary.summary || '当前会话已生成分析建议。' }}</p>
        </div>
        <div v-if="translationPreview" class="insight-card">
          <strong>{{ translationPreview.translatedTitle || translationPreview.sourceTitle || '翻译结果' }}</strong>
          <p>{{ translationPreview.translatedText?.slice(0, 88) || '当前会话已生成译文。' }}</p>
        </div>
      </section>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { ArrowDown, MoreFilled } from '@element-plus/icons-vue'
import { computed, ref } from 'vue'

interface KnowledgeBaseRailItem {
  id: number
  name: string
  count?: number
  description?: string
  updatedLabel?: string
}

interface ArticleRailItem {
  id: number
  title: string
  source?: string
  publisher?: string
  publishDate?: string
  date?: string
  language?: string
  [key: string]: any
}

interface RecordRailItem {
  id: string | number
  title: string
  subtitle?: string
}

const props = defineProps<{
  viewMode: 'knowledge-list' | 'article-list'
  knowledgeBases: KnowledgeBaseRailItem[]
  activeKnowledgeBaseId?: number
  activeKnowledgeBaseName?: string
  articles: ArticleRailItem[]
  analysisRecords: RecordRailItem[]
  reportRecords: RecordRailItem[]
  analysisSummary?: {
    title?: string
    summary?: string
  }
  translationPreview?: {
    sourceTitle?: string
    translatedTitle?: string
    translatedText?: string
  }
}>()

const emit = defineEmits<{
  'change-view': [value: 'knowledge-list' | 'article-list']
  'open-knowledge-base': [id: number]
  'knowledge-command': [payload: { command: string; knowledgeBase: KnowledgeBaseRailItem }]
  'article-command': [payload: { command: string; article: ArticleRailItem }]
  'open-article': [article: ArticleRailItem]
  'open-analysis-records': []
  'open-report-records': [reportId?: string | number]
}>()

const defaultKnowledgeBaseCount = 5
const knowledgeSectionExpanded = ref(true)
const showAllKnowledgeBases = ref(false)

const visibleKnowledgeBases = computed(() =>
  showAllKnowledgeBases.value ? props.knowledgeBases : props.knowledgeBases.slice(0, defaultKnowledgeBaseCount),
)

const emitKnowledgeCommand = (command: string | number | object, knowledgeBase: KnowledgeBaseRailItem) => {
  emit('knowledge-command', { command: String(command), knowledgeBase })
}

const emitArticleCommand = (command: string | number | object, article: ArticleRailItem) => {
  emit('article-command', { command: String(command), article })
}
</script>

<style scoped>
.research-rail {
  border-left: 1px solid rgba(211, 223, 240, 0.9);
  background:
    linear-gradient(180deg, rgba(251, 253, 255, 0.96), rgba(245, 249, 255, 0.94));
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-height: 0;
}

.rail-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.eyebrow {
  color: #5a7fbd;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.rail-header h3 {
  margin: 4px 0 0;
  color: #1c2c49;
  font-size: 18px;
}

.back-button {
  border: 1px solid #d7e4f8;
  border-radius: 999px;
  background: #ffffff;
  color: #5f7492;
  padding: 7px 12px;
  cursor: pointer;
}

.rail-body {
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.rail-section {
  border: 1px solid #dbe7f7;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.96);
  padding: 14px;
}

.section-title-row {
  display: flex;
  align-items: start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.section-title {
  color: #1f2937;
  font-weight: 700;
}

.section-toggle {
  border: 0;
  padding: 0;
  background: transparent;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
}

.section-toggle-icon {
  color: #7a8ca8;
  transition: transform 0.2s ease;
}

.section-toggle-icon.collapsed {
  transform: rotate(-90deg);
}

.section-count {
  color: #7a8ca8;
  font-size: 12px;
}

.section-hint {
  margin-top: 6px;
  color: #7a8ca8;
  font-size: 12px;
  line-height: 1.5;
}

.knowledge-list,
.article-list,
.record-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.knowledge-card,
.article-card {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  gap: 10px;
  padding: 12px;
  border-radius: 16px;
  border: 1px solid #e4edf9;
  background: linear-gradient(180deg, #ffffff, #fbfdff);
  cursor: pointer;
}

.knowledge-card.active {
  border-color: #c9dcfb;
  box-shadow: 0 8px 20px rgba(37, 99, 235, 0.08);
}

.knowledge-icon {
  width: 34px;
  height: 34px;
  border-radius: 12px;
  background: #ebf3ff;
  color: #2563eb;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  flex: none;
}

.knowledge-main,
.article-main {
  min-width: 0;
}

.knowledge-main strong,
.article-main strong,
.record-item strong,
.insight-card strong {
  display: block;
  color: #1d2d4b;
  line-height: 1.45;
}

.knowledge-main p,
.article-main p,
.insight-card p {
  margin: 6px 0 0;
  color: #667a96;
  font-size: 12px;
  line-height: 1.6;
}

.knowledge-meta,
.article-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 8px;
  color: #7a8ca8;
  font-size: 12px;
}

.menu-trigger {
  width: 30px;
  height: 30px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  color: #7286a6;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.menu-trigger:hover {
  background: #f4f8ff;
  color: #2563eb;
}

.inline-expand-button {
  border: 0;
  background: #f5f9ff;
  color: #4d74b8;
  border-radius: 12px;
  min-height: 36px;
  padding: 0 12px;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}

.inline-expand-button:hover {
  background: #edf4ff;
}

.record-group + .record-group {
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid #edf2fa;
}

.record-title {
  color: #4d6483;
  font-size: 12px;
  font-weight: 700;
  margin-bottom: 8px;
}

.record-item {
  width: 100%;
  padding: 10px 12px;
  border: 1px solid #edf2fa;
  border-radius: 14px;
  background: #fbfdff;
  text-align: left;
  cursor: pointer;
}

.record-item span {
  display: block;
  margin-top: 4px;
  color: #7a8ca8;
  font-size: 12px;
}

.insight-card + .insight-card {
  margin-top: 10px;
}

.empty-block,
.empty-inline {
  color: #7b8ca7;
  font-size: 12px;
  line-height: 1.7;
}

.collapsed-summary {
  color: #7b8ca7;
  font-size: 12px;
  line-height: 1.7;
  padding: 2px 0;
}
</style>
