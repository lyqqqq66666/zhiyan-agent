<template>
  <div class="agent-results">
    <pre v-if="formattedReply" class="agent-reply">{{ formattedReply }}</pre>

    <div v-for="(card, index) in normalizedCards" :key="index" class="agent-card">
      <div class="card-header">
        <span class="card-type">{{ getTypeLabel(card.type) }}</span>
        <h4>{{ card.title || '知砚 Agent 结果' }}</h4>
      </div>

      <p v-if="card.summary || card.content" class="card-summary">
        {{ card.summary || card.content }}
      </p>

      <div v-if="card.type === 'workflow_stage'" class="workflow-meta">
        <span class="workflow-chip">阶段：{{ card.stage || 'workflow' }}</span>
        <span v-if="card.next_stage" class="workflow-chip plain">下一步：{{ card.next_stage }}</span>
      </div>

      <div v-if="card.type === 'analysis_task_draft'" class="draft-meta">
        <div class="draft-row">
          <span class="draft-label">知识库</span>
          <span class="draft-value">{{ card.knowledge_base_name || card.kb_name || card.knowledge_base_id || '未指定' }}</span>
        </div>
        <div class="draft-row">
          <span class="draft-label">算法</span>
          <div class="item-tags">
            <span
              v-for="algo in getAlgorithmTags(card)"
              :key="algo"
              class="item-tag"
            >
              {{ algo }}
            </span>
          </div>
        </div>
      </div>

      <div v-if="card.type === 'analysis_task_status'" class="task-status-wrap">
        <div class="task-status-header">
          <span class="workflow-chip">{{ formatStatus(card.status) }}</span>
          <span class="task-progress-text">{{ Number(card.progress || 0) }}%</span>
        </div>
        <el-progress :percentage="Number(card.progress || 0)" :stroke-width="10" :show-text="false" />
        <div v-if="card.current_step" class="item-summary task-step">{{ card.current_step }}</div>
        <div class="task-status-groups">
          <div v-if="getAlgorithmTags(card).length" class="task-status-group">
            <span class="draft-label">任务算法</span>
            <div class="item-tags">
              <span v-for="algo in getAlgorithmTags(card)" :key="algo" class="item-tag">{{ algo }}</span>
            </div>
          </div>
          <div v-if="Array.isArray(card.completed_algorithms) && card.completed_algorithms.length" class="task-status-group">
            <span class="draft-label">已完成</span>
            <div class="item-tags">
              <span v-for="algo in card.completed_algorithms" :key="algo" class="item-tag success">{{ algo }}</span>
            </div>
          </div>
          <div v-if="Array.isArray(card.failed_algorithms) && card.failed_algorithms.length" class="task-status-group">
            <span class="draft-label">失败项</span>
            <div class="item-tags">
              <span v-for="algo in card.failed_algorithms" :key="algo" class="item-tag danger">{{ algo }}</span>
            </div>
          </div>
        </div>
      </div>

      <div v-if="card.type === 'analysis_summary'" class="analysis-summary-wrap">
        <div v-if="card.overview" class="summary-section">
          <div class="summary-title">分析综述</div>
          <p class="card-summary">{{ card.overview }}</p>
        </div>
        <div v-if="card.key_findings" class="summary-section">
          <div class="summary-title">关键发现</div>
          <p class="card-summary">{{ card.key_findings }}</p>
        </div>
        <div v-if="card.algorithm_insights" class="summary-section">
          <div class="summary-title">算法洞察</div>
          <p class="card-summary">{{ card.algorithm_insights }}</p>
        </div>
        <div v-if="getAlgorithmTags(card).length" class="item-tags">
          <span v-for="algo in getAlgorithmTags(card)" :key="algo" class="item-tag">{{ algo }}</span>
        </div>
        <div class="inline-actions">
          <el-button
            size="small"
            plain
            @click="handleAction({
              label: '保存到我的可视化',
              action: 'save_analysis_overview',
              payload: { task_id: card.task_id, knowledge_base_id: card.knowledge_base_id, title: card.title }
            })"
          >
            保存到我的可视化
          </el-button>
          <el-button
            size="small"
            plain
            @click="handleAction({
              label: '查看分析记录',
              action: 'view_analysis_records',
              payload: { knowledge_base_id: card.knowledge_base_id }
            })"
          >
            查看分析记录
          </el-button>
        </div>
      </div>

      <div v-if="card.type === 'report_task_draft'" class="draft-meta">
        <div class="draft-row">
          <span class="draft-label">知识库</span>
          <span class="draft-value">{{ card.kb_name || card.knowledge_base_name || card.knowledge_base_id || '未指定' }}</span>
        </div>
        <div class="draft-row">
          <span class="draft-label">研究目标</span>
          <span class="draft-value">{{ card.analysis_goal || '未提供' }}</span>
        </div>
        <div class="draft-row">
          <span class="draft-label">分析证据</span>
          <span class="draft-value">{{ card.evidence_count ?? 0 }} 项</span>
        </div>
      </div>

      <div v-if="card.type === 'report_generated'" class="draft-meta">
        <div class="draft-row">
          <span class="draft-label">报告编号</span>
          <span class="draft-value">{{ card.report_id || '未返回' }}</span>
        </div>
        <div class="draft-row">
          <span class="draft-label">文献数</span>
          <span class="draft-value">{{ card.document_count ?? 0 }} 篇</span>
        </div>
        <div class="draft-row">
          <span class="draft-label">分析证据</span>
          <span class="draft-value">{{ card.overview_count ?? 0 }} 项</span>
        </div>
        <div v-if="card.preview" class="report-preview">{{ card.preview }}</div>
        <div class="inline-actions">
          <el-button
            size="small"
            plain
            @click="handleAction({
              label: '查看完整报告',
              action: 'view_report',
              payload: { report_id: card.report_id }
            })"
          >
            查看完整报告
          </el-button>
          <el-button
            size="small"
            plain
            @click="handleAction({
              label: '查看报告记录',
              action: 'view_report_records',
              payload: { report_id: card.report_id }
            })"
          >
            查看报告记录
          </el-button>
        </div>
      </div>

      <div v-if="card.type === 'analysis_planning' && Array.isArray(card.algorithms)" class="algo-list">
        <div v-for="(algo, algoIndex) in card.algorithms" :key="algoIndex" class="algo-item">
          <div class="item-title">{{ algo.name || algo.key || `算法 ${algoIndex + 1}` }}</div>
          <div v-if="algo.reason" class="item-summary">{{ algo.reason }}</div>
          <div v-if="algo.desc" class="item-meta">{{ algo.desc }}</div>
          <div v-if="formatParams(algo.params)" class="item-tags">
            <span class="item-tag">{{ formatParams(algo.params) }}</span>
          </div>
        </div>
      </div>

      <div v-if="card.type === 'translation'" class="translation-wrap">
        <div v-if="card.original_title || card.translated_title" class="translation-title-group">
          <div v-if="card.original_title" class="translation-title">
            原标题：{{ card.original_title }}
          </div>
          <div v-if="card.translated_title" class="translation-title translated">
            译标题：{{ card.translated_title }}
          </div>
        </div>
        <div class="translation-columns">
          <div class="translation-column">
            <div class="translation-label">原文</div>
            <pre class="translation-text">{{ card.original || '' }}</pre>
          </div>
          <div class="translation-column">
            <div class="translation-label">译文</div>
            <pre class="translation-text">{{ card.translated || '' }}</pre>
          </div>
        </div>
      </div>

      <div v-if="getItems(card).length" class="card-items">
        <div v-for="(item, itemIndex) in getItems(card)" :key="itemIndex" class="card-item">
          <div v-if="showSearchSelection(card, item)" class="item-select">
            <el-checkbox
              :model-value="selectedItemIds.includes(getItemId(item))"
              @change="toggleItemSelection(item)"
            >
              选中
            </el-checkbox>
          </div>
          <div class="item-title-row">
            <div class="item-title">
              {{ item.title || item.name || item.overview || `结果 ${itemIndex + 1}` }}
            </div>
            <el-button
              v-if="showPreviewButton(card, item)"
              size="small"
              circle
              plain
              class="preview-btn"
              @click="$emit('action', { label: '预览文章', action: 'preview_article', payload: item })"
            >
              <el-icon><View /></el-icon>
            </el-button>
            <el-button
              v-if="showTranslateButton(card, item)"
              size="small"
              plain
              class="preview-btn"
              @click="$emit('action', { label: '翻译文章', action: 'translate_article', payload: item })"
            >
              翻译
            </el-button>
          </div>
          <div v-if="getItemTags(item).length" class="item-tags">
            <span v-for="tag in getItemTags(item)" :key="tag" class="item-tag">{{ tag }}</span>
          </div>
          <div v-if="item.source || item.publisher || item.date || item.publishDate" class="item-meta">
            {{ item.source || item.publisher || '未知来源' }}
            <span v-if="item.date || item.publishDate"> · {{ item.date || item.publishDate }}</span>
          </div>
          <div v-if="item.url" class="item-link">{{ item.url }}</div>
          <div v-if="item.summary || item.content" class="item-summary">
            {{ item.summary || item.content }}
          </div>
        </div>
      </div>

      <div v-if="card.actions?.length" class="card-actions">
        <el-button
          v-for="(action, actionIndex) in card.actions"
          :key="`${action.action}-${actionIndex}`"
          size="small"
          @click="handleAction(action)"
        >
          {{ action.label }}
        </el-button>
      </div>
    </div>

    <div v-if="recommendedActions.length" class="recommendations">
      <span class="recommend-label">建议下一步</span>
      <div class="recommend-list">
        <el-button
          v-for="action in recommendedActions"
          :key="action"
          size="small"
          plain
          @click="$emit('quick-send', action)"
        >
          {{ action }}
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { View } from '@element-plus/icons-vue'
import type { AgentAction, AgentCard } from '@/api/agent'

const props = defineProps<{
  reply?: string
  cards?: AgentCard[]
  recommendedActions?: string[]
  searchResults?: any[]
  selectedItemIds?: number[]
}>()

const emit = defineEmits<{
  action: [action: AgentAction]
  'quick-send': [message: string]
  'selection-change': [ids: number[]]
}>()

const normalizedCards = computed(() => {
  const cards = props.cards ? [...props.cards] : []
  if (props.searchResults?.length && !cards.some((card) => card.type === 'search_results')) {
    cards.push({
      type: 'search_results',
      title: '搜索结果',
      summary: `找到 ${props.searchResults.length} 条相关材料`,
      items: props.searchResults,
    })
  }
  return cards
})

const recommendedActions = computed(() => props.recommendedActions || [])
const selectedItemIds = computed(() => props.selectedItemIds || [])
const formattedReply = computed(() => formatRichText(props.reply || ''))

const getItems = (card: AgentCard) => {
  if (Array.isArray(card.items)) return card.items
  if (Array.isArray(card.results)) return card.results
  if (Array.isArray(card.articles)) return card.articles
  return []
}

const getTypeLabel = (type?: string) => {
  const map: Record<string, string> = {
    search_results: '资料',
    search_actions: '操作',
    kb_option: '知识库',
    kb_reading: '精读',
    kb_evidence: '证据',
    kb_compare: '比较',
    kb_topic_expand: '扩展',
    analysis_planning: '分析',
    analysis_task_draft: '分析任务',
    analysis_task_status: '分析进度',
    analysis_summary: '分析摘要',
    report_task_draft: '报告任务',
    report_generated: '报告结果',
    report_handoff: '报告',
    workflow_stage: '流程',
    translation: '翻译',
    report: '报告',
  }
  return map[type || ''] || '结果'
}

const getItemId = (item: any) => Number(item.id ?? item.news_id ?? item.item_id ?? 0)

const getItemTags = (item: any) => {
  const tags: string[] = []
  if (item.origin === 'local') tags.push('本地收录')
  if (item.origin === 'external') tags.push('网络搜索')
  if (item.origin === 'knowledge_base') tags.push('知识库')
  if (item.language === 'en') tags.push('英文')
  if (item.match_reason === 'semantic') tags.push('语义相关')
  if (item.match_reason === 'keyword') tags.push('关键词相关')
  return tags
}

const formatParams = (params: any) => {
  if (!params || typeof params !== 'object' || !Object.keys(params).length) return ''
  return Object.entries(params)
    .map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(', ') : value}`)
    .join(' | ')
}

const getAlgorithmTags = (card: AgentCard) => {
  const values = card.algorithm_names || card.algorithms || []
  if (!Array.isArray(values)) return []
  return values.map((item: any) => (typeof item === 'string' ? item : item?.name || item?.key)).filter(Boolean)
}

const formatStatus = (status?: string) => {
  const map: Record<string, string> = {
    pending: '排队中',
    running: '进行中',
    completed: '已完成',
    partial: '部分完成',
    failed: '失败',
  }
  return map[status || ''] || '处理中'
}

const formatRichText = (text: string) => {
  if (!text) return ''
  return text
    .replace(/\*\*(.*?)\*\*/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/^#{1,6}\s*/gm, '')
    .replace(/\n{3,}/g, '\n\n')
    .trim()
}

const showSearchSelection = (card: AgentCard, item: any) => {
  return card.type === 'search_results' && Boolean(getItemId(item))
}

const showPreviewButton = (card: AgentCard, item: any) => {
  if (card.type === 'search_results' && getItemId(item)) return true
  if (card.type === 'kb_topic_expand' && getItemId(item)) return true
  return false
}

const showTranslateButton = (card: AgentCard, item: any) => {
  return card.type === 'search_results' && Boolean(getItemId(item)) && item.language === 'en'
}

const toggleItemSelection = (item: any) => {
  const itemId = getItemId(item)
  if (!itemId) return
  const current = new Set(selectedItemIds.value)
  if (current.has(itemId)) {
    current.delete(itemId)
  } else {
    current.add(itemId)
  }
  emit('selection-change', Array.from(current))
}

const handleAction = (action: AgentAction) => {
  if (action.action === 'quick_send' && action.payload?.message) {
    emit('quick-send', action.payload.message)
    return
  }
  emit('action', action)
}
</script>

<style scoped>
.agent-results {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.agent-reply {
  margin: 0;
  color: #303133;
  font-size: 14px;
  line-height: 1.7;
  white-space: pre-wrap;
  font-family: inherit;
}

.agent-card {
  border: 1px solid #dbeafe;
  background: #f8fbff;
  border-radius: 12px;
  padding: 12px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.card-type {
  flex: none;
  border-radius: 999px;
  padding: 2px 8px;
  background: #ecf5ff;
  color: #2563eb;
  border: 1px solid #cfe4ff;
  font-size: 12px;
  line-height: 20px;
}

.card-header h4 {
  margin: 0;
  min-width: 0;
  color: #1f2937;
  font-size: 15px;
  font-weight: 700;
}

.card-summary,
.item-summary {
  margin: 0;
  color: #526070;
  font-size: 13px;
  line-height: 1.6;
}

.translation-wrap {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.translation-title-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.translation-title {
  color: #1f2937;
  font-size: 13px;
  font-weight: 600;
}

.translation-title.translated {
  color: #2563eb;
}

.translation-columns {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.translation-column {
  min-width: 0;
  border: 1px solid #dbeafe;
  background: #ffffff;
  border-radius: 10px;
  padding: 10px;
}

.translation-label {
  margin-bottom: 8px;
  color: #2563eb;
  font-size: 12px;
  font-weight: 700;
}

.translation-text {
  margin: 0;
  max-height: 280px;
  overflow: auto;
  white-space: pre-wrap;
  word-break: break-word;
  color: #374151;
  font-size: 13px;
  line-height: 1.7;
  font-family: inherit;
}

@media (max-width: 720px) {
  .translation-columns {
    grid-template-columns: 1fr;
  }
}

.workflow-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}

.draft-meta,
.analysis-summary-wrap,
.task-status-wrap {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.draft-row,
.task-status-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.draft-label,
.summary-title {
  color: #607085;
  font-size: 12px;
  font-weight: 700;
}

.draft-value {
  color: #1f2937;
  font-size: 13px;
  line-height: 1.6;
}

.task-status-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.task-progress-text {
  color: #2563eb;
  font-size: 12px;
  font-weight: 700;
}

.task-step {
  margin-top: -2px;
}

.summary-section {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.inline-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 2px;
}

.report-preview {
  padding: 10px 12px;
  border-radius: 10px;
  background: #ffffff;
  border: 1px solid #e6edf7;
  color: #526070;
  font-size: 13px;
  line-height: 1.7;
  white-space: pre-wrap;
}

.workflow-chip {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  background: #dbeafe;
  color: #1d4ed8;
  font-size: 12px;
}

.workflow-chip.plain {
  background: #eef2ff;
  color: #4f46e5;
}

.algo-list,
.card-items {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 10px;
}

.algo-item,
.card-item {
  padding: 10px;
  border-radius: 8px;
  background: #ffffff;
  border: 1px solid #e6edf7;
}

.item-select {
  margin-bottom: 6px;
}

.item-title {
  color: #1f2937;
  font-size: 14px;
  font-weight: 700;
  line-height: 1.45;
}

.item-title-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.preview-btn {
  flex: none;
}

.item-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 6px;
}

.item-tag {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 999px;
  background: #eef4ff;
  color: #49617f;
  font-size: 11px;
  line-height: 1.6;
}

.item-meta {
  margin: 4px 0;
  color: #8a96a8;
  font-size: 12px;
}

.item-tag.success {
  background: #eefbf2;
  color: #15803d;
  border-color: #c7f0d5;
}

.item-tag.danger {
  background: #fff1f2;
  color: #be123c;
  border-color: #fecdd3;
}

.item-link {
  margin-bottom: 4px;
  color: #2563eb;
  font-size: 12px;
  line-height: 1.5;
  word-break: break-all;
}

.card-actions,
.recommend-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}

.recommendations {
  padding-top: 4px;
}

.recommend-label {
  display: block;
  margin-bottom: 8px;
  color: #607085;
  font-size: 12px;
}
</style>
