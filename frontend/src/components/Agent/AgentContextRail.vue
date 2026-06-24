<template>
  <aside class="context-rail">
    <div class="rail-tabs">
      <button
        v-for="tab in tabs"
        :key="tab.value"
        type="button"
        class="rail-tab"
        :class="{ active: activeTab === tab.value }"
        @click="activeTab = tab.value"
      >
        {{ tab.label }}
      </button>
    </div>

    <div class="rail-panel">
      <div class="panel-card" :class="{ active: activeTab === 'knowledge' }">
        <div class="card-title">当前知识库</div>
        <template v-if="activeKnowledgeBase">
          <strong>{{ activeKnowledgeBase.name || `知识库 #${activeKnowledgeBase.id}` }}</strong>
          <p>当前会话已挂载知识库上下文，可继续围绕这组材料精读、分析或翻译。</p>
        </template>
        <p v-else>当前还没有激活知识库，选择知识库后会在这里显示研究底座。</p>
      </div>

      <div class="panel-card" :class="{ active: activeTab === 'articles' }">
        <div class="card-title">文献列表</div>
        <div v-if="selectedArticles.length" class="article-list">
          <label v-for="item in selectedArticles" :key="item.id || item.news_id" class="article-item">
            <el-checkbox :model-value="true" disabled />
            <div>
              <strong>{{ item.title || item.name }}</strong>
              <p>{{ item.source || item.publisher || '未知来源' }}</p>
            </div>
          </label>
        </div>
        <p v-else>在消息区勾选搜索结果后，这里会汇总当前研究链路中选中的文献。</p>
      </div>

      <div class="panel-card" :class="{ active: activeTab === 'analysis' }">
        <div class="card-title">分析概览</div>
        <template v-if="analysisSummary">
          <strong>{{ analysisSummary.title }}</strong>
          <p>{{ analysisSummary.summary || '当前已生成分析规划，可继续进入方法选择。' }}</p>
          <ul v-if="analysisSummary.algorithms?.length" class="algo-list">
            <li v-for="algo in analysisSummary.algorithms.slice(0, 4)" :key="algo.name || algo.key">
              {{ algo.name || algo.key }}
            </li>
          </ul>
        </template>
        <div v-if="compareSummary" class="compare-block">
          <strong>{{ compareSummary.title }}</strong>
          <p>{{ compareSummary.summary }}</p>
        </div>
        <p v-if="!analysisSummary && !compareSummary">分析建议和比较结果会在这里沉淀。</p>
      </div>

      <div class="panel-card" :class="{ active: activeTab === 'translation' }">
        <div class="card-title">翻译对照</div>
        <template v-if="translationPreview">
          <strong>{{ translationPreview.translatedTitle || translationPreview.sourceTitle || '翻译结果' }}</strong>
          <div class="translation-grid">
            <div>
              <span>原文</span>
              <p>{{ translationPreview.sourceText || '暂无原文摘录' }}</p>
            </div>
            <div>
              <span>译文</span>
              <p>{{ translationPreview.translatedText || '暂无译文摘录' }}</p>
            </div>
          </div>
        </template>
        <p v-else>英文全文翻译或译文追问会在这里展示原文与译文对照。</p>
      </div>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'

interface RailTab {
  value: 'articles' | 'knowledge' | 'analysis' | 'translation'
  label: string
}

const props = defineProps<{
  preferredTab?: RailTab['value']
  mode?: '研究' | '分析' | '翻译'
  selectedArticles: any[]
  activeKnowledgeBase?: {
    id?: number
    name?: string
    count?: number
  }
  analysisSummary?: {
    title?: string
    summary?: string
    algorithms?: Array<Record<string, any>>
  }
  compareSummary?: {
    title?: string
    summary?: string
    commonPoints?: any[]
    differences?: any[]
    controversies?: any[]
  }
  translationPreview?: {
    sourceTitle?: string
    translatedTitle?: string
    sourceText?: string
    translatedText?: string
  }
}>()

const tabs: RailTab[] = [
  { value: 'articles', label: '材料' },
  { value: 'knowledge', label: '知识库' },
  { value: 'analysis', label: '分析' },
  { value: 'translation', label: '翻译' },
]

const activeTab = ref<RailTab['value']>('articles')

watch(
  () => props.preferredTab,
  (value) => {
    if (value) activeTab.value = value
  },
  { immediate: true },
)
</script>

<style scoped>
.context-rail {
  border-left: 1px solid rgba(211, 223, 240, 0.9);
  background: rgba(250, 252, 255, 0.9);
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.rail-tabs {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 0;
  border: 1px solid #dbe7f7;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.9);
  overflow: hidden;
}

.rail-tab {
  border: 0;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: #607085;
  padding: 13px 8px 11px;
  font-size: 12px;
  cursor: pointer;
}

.rail-tab.active {
  background: #ffffff;
  border-bottom-color: #2563eb;
  color: #2563eb;
  font-weight: 700;
}

.rail-panel {
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.panel-card {
  border: 1px solid #dbe7f7;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.96);
  padding: 16px;
  color: #607085;
}

.panel-card.active {
  border-color: #cfe0fb;
  box-shadow: 0 8px 18px rgba(37, 99, 235, 0.06);
}

.card-title {
  color: #1f2937;
  font-weight: 700;
  margin-bottom: 10px;
}

.panel-card strong {
  color: #1f2937;
}

.panel-card p {
  margin: 10px 0 0;
  line-height: 1.7;
}

.article-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.article-item {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 8px;
  align-items: flex-start;
}

.article-item p,
.translation-grid p {
  margin: 4px 0 0;
  font-size: 12px;
}

.algo-list {
  margin: 10px 0 0;
  padding-left: 18px;
  color: #526070;
}

.compare-block {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #e7eef9;
}

.mini-section {
  margin-top: 10px;
}

.mini-section span,
.translation-grid span {
  display: block;
  color: #2563eb;
  font-size: 12px;
  font-weight: 700;
}

.mini-section ul {
  margin: 6px 0 0;
  padding-left: 18px;
  color: #526070;
}

.translation-grid {
  display: grid;
  gap: 12px;
  margin-top: 12px;
}
</style>
