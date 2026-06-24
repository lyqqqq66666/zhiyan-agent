<template>
  <section class="workspace-shell">
    <div
      class="workspace-main"
      :class="{
        'history-collapsed': historyCollapsed,
        'research-collapsed': researchCollapsed,
        'both-collapsed': historyCollapsed && researchCollapsed,
      }"
    >
      <AgentHistoryRail
        v-show="!historyCollapsed"
        class="history-column"
        :sidebar-collapsed="historyCollapsed"
        :active-conversation-id="activeConversationId"
        :current-conversation-items="currentConversationItems"
        :recent-sessions="recentSessions"
        @jump="$emit('jump', $event)"
        @resume="$emit('resume', $event)"
        @rename="$emit('rename', $event)"
        @delete="$emit('delete', $event)"
        @new="$emit('new')"
        @back="$emit('back')"
        @toggle-sidebar="$emit('toggle-sidebar')"
      />
      <div class="center-column">
        <div class="conversation-panel">
          <div class="conversation-header">
            <div class="conversation-heading-group">
              <el-tooltip :content="historyCollapsed ? '展开左侧对话栏' : '收起左侧对话栏'" placement="bottom">
                <button
                  type="button"
                  class="panel-toggle"
                  :aria-label="historyCollapsed ? '展开左侧对话栏' : '收起左侧对话栏'"
                  @click="$emit('toggle-sidebar')"
                >
                  <el-icon><Expand /></el-icon>
                </button>
              </el-tooltip>

              <div class="conversation-heading">
                <template v-if="!editingTitle">
                  <h2 class="conversation-title">{{ conversationTitle }}</h2>
                  <button type="button" class="edit-link" @click="startEdit">编辑标题</button>
                </template>
                <el-input
                  v-else
                  ref="titleInputRef"
                  v-model="editableTitle"
                  class="conversation-title-input"
                  @blur="commitTitle"
                  @keydown.enter.prevent="commitTitle"
                  @keydown.esc.prevent="cancelEdit"
                />
              </div>
            </div>

            <div class="header-actions">
              <el-tooltip :content="researchCollapsed ? '展开右侧研究栏' : '收起右侧研究栏'" placement="bottom">
                <button
                  type="button"
                  class="panel-toggle"
                  :aria-label="researchCollapsed ? '展开右侧研究栏' : '收起右侧研究栏'"
                  @click="$emit('toggle-research')"
                >
                  <el-icon><Operation /></el-icon>
                </button>
              </el-tooltip>
            </div>
          </div>

          <div ref="messageScrollRef" class="message-scroll">
            <AgentMessageList
              :messages="messages"
              :selected-item-ids="selectedItemIds"
              :loading="loading"
              @action="$emit('action', $event)"
              @quick-send="$emit('quick-send', $event)"
              @selection-change="$emit('selection-change', $event)"
            />
          </div>

          <div class="composer-wrap">
            <AgentComposer
              :model-value="draft"
              :loading="loading"
              :can-stop="canStop"
              :mode="mode"
              :selected-knowledge-base-id="selectedKnowledgeBaseId"
              :selected-knowledge-base-name="selectedKnowledgeBaseName"
              :knowledge-base-options="knowledgeBaseOptions"
              :selected-file-name="selectedFileName"
              @update:model-value="$emit('update:draft', $event)"
              @update:selected-knowledge-base-id="$emit('update:selectedKnowledgeBaseId', $event)"
              @select-file="$emit('selectFile', $event)"
              @submit="$emit('submit', $event)"
              @stop="$emit('stop')"
            />
          </div>
        </div>
      </div>
      <AgentResearchRail
        v-show="!researchCollapsed"
        class="context-column"
        :view-mode="researchRailView"
        :knowledge-bases="researchKnowledgeBases"
        :active-knowledge-base-id="selectedKnowledgeBaseId || activeKnowledgeBase?.id"
        :active-knowledge-base-name="selectedKnowledgeBaseName || activeKnowledgeBase?.name"
        :articles="researchArticles"
        :analysis-records="analysisRecords"
        :report-records="reportRecords"
        :analysis-summary="analysisSummary"
        :translation-preview="translationPreview"
        @change-view="$emit('update:researchRailView', $event)"
        @open-knowledge-base="$emit('openKnowledgeBase', $event)"
        @knowledge-command="$emit('knowledgeCommand', $event)"
        @article-command="$emit('articleCommand', $event)"
        @open-article="$emit('openArticle', $event)"
        @open-analysis-records="$emit('openAnalysisRecords')"
        @open-report-records="$emit('openReportRecords', $event)"
      />
    </div>
  </section>
</template>

<script setup lang="ts">
import { Expand, Operation } from '@element-plus/icons-vue'
import { nextTick, ref, watch } from 'vue'
import AgentComposer from './AgentComposer.vue'
import AgentHistoryRail from './AgentHistoryRail.vue'
import AgentMessageList from './AgentMessageList.vue'
import AgentResearchRail from './AgentResearchRail.vue'
import type { AgentAction } from '@/api/agent'
import type { AgentRecentSession, AgentSessionMessage } from '@/composables/useAgentSession'

const props = defineProps<{
  draft: string
  loading?: boolean
  canStop?: boolean
  mode: '研究' | '分析' | '翻译'
  historyCollapsed?: boolean
  researchCollapsed?: boolean
  conversationTitle?: string
  activeConversationId?: string
  messages: AgentSessionMessage[]
  currentConversationItems: Array<{ id: string; label: string }>
  recentSessions: AgentRecentSession[]
  selectedKnowledgeBaseId?: number
  selectedKnowledgeBaseName?: string
  knowledgeBaseOptions: Array<{ id: number; name: string }>
  selectedFileName?: string
  selectedItemIds: number[]
  researchRailView: 'knowledge-list' | 'article-list'
  researchKnowledgeBases: Array<{ id: number; name: string; count?: number; description?: string; updatedLabel?: string }>
  researchArticles: any[]
  analysisRecords: Array<{ id: string | number; title: string; subtitle?: string }>
  reportRecords: Array<{ id: string | number; title: string; subtitle?: string }>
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
  translationPreview?: {
    sourceTitle?: string
    translatedTitle?: string
    sourceText?: string
    translatedText?: string
  }
}>()

const emit = defineEmits<{
  submit: [value: string]
  action: [action: AgentAction]
  'update:mode': [value: '研究' | '分析' | '翻译']
  'update:researchRailView': [value: 'knowledge-list' | 'article-list']
  renameTitle: [value: string]
  'quick-send': [message: string]
  'selection-change': [ids: number[]]
  'update:draft': [value: string]
  'update:selectedKnowledgeBaseId': [value?: number]
  selectFile: [file: File]
  stop: []
  jump: [id: string]
  resume: [conversationId: string]
  rename: [payload: { conversationId: string; title: string }]
  delete: [conversationId: string]
  new: []
  back: []
  'toggle-sidebar': []
  'toggle-research': []
  openKnowledgeBase: [id: number]
  knowledgeCommand: [payload: { command: string; knowledgeBase: { id: number; name: string } }]
  articleCommand: [payload: { command: string; article: Record<string, any> }]
  openArticle: [article: Record<string, any>]
  openAnalysisRecords: []
  openReportRecords: [reportId?: string | number]
}>()

const messageScrollRef = ref<HTMLElement | null>(null)
const editingTitle = ref(false)
const editableTitle = ref('')
const titleInputRef = ref()

watch(
  () => props.conversationTitle,
  (value) => {
    editableTitle.value = value || '未命名研究会话'
  },
  { immediate: true },
)

watch(
  () => [props.messages.length, props.loading],
  async () => {
    await nextTick()
    const el = messageScrollRef.value
    if (el) {
      el.scrollTop = el.scrollHeight
    }
  },
  { immediate: true },
)

const startEdit = async () => {
  editingTitle.value = true
  editableTitle.value = props.conversationTitle || '未命名研究会话'
  await nextTick()
  titleInputRef.value?.focus?.()
}

const commitTitle = () => {
  const next = editableTitle.value.trim()
  if (next && next !== props.conversationTitle) {
    emit('renameTitle', next)
  }
  editingTitle.value = false
}

const cancelEdit = () => {
  editableTitle.value = props.conversationTitle || '未命名研究会话'
  editingTitle.value = false
}
</script>

<style scoped>
.workspace-shell {
  height: 100%;
  min-height: 0;
  min-width: 0;
  background: rgba(255, 255, 255, 0.72);
  overflow: hidden;
}

.workspace-main {
  height: 100%;
  min-height: 0;
  min-width: 0;
  display: grid;
  grid-template-columns: 228px minmax(0, 1fr) 318px;
}

.workspace-main.history-collapsed {
  grid-template-columns: minmax(0, 1fr) 318px;
}

.workspace-main.research-collapsed {
  grid-template-columns: 228px minmax(0, 1fr);
}

.workspace-main.both-collapsed {
  grid-template-columns: minmax(0, 1fr);
}

.center-column {
  position: relative;
  min-height: 0;
  min-width: 0;
  padding: 12px 12px 14px;
  overflow: hidden;
}

.conversation-panel {
  height: 100%;
  min-height: 0;
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  border: 1px solid #dce7f7;
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.97);
  box-shadow: 0 14px 30px rgba(31, 41, 55, 0.05);
  overflow: hidden;
}

.conversation-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  padding: 12px 16px 11px;
  border-bottom: 1px solid #e6edf9;
  background: rgba(251, 253, 255, 0.98);
}

.conversation-heading-group {
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 10px;
}

.conversation-heading {
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 10px;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.panel-toggle {
  width: 34px;
  height: 34px;
  border: 1px solid #d7e4f8;
  border-radius: 11px;
  background: rgba(255, 255, 255, 0.96);
  color: #5f7492;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition:
    border-color 0.2s ease,
    color 0.2s ease,
    background 0.2s ease;
}

.panel-toggle:hover {
  color: #2563eb;
  border-color: #bfd4f5;
  background: #ffffff;
}

.conversation-title {
  margin: 0;
  color: #1d2d4b;
  font-size: 15px;
  font-weight: 700;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.edit-link {
  border: 0;
  background: transparent;
  color: #6c7f9c;
  font-size: 12px;
  cursor: pointer;
}

.conversation-title-input {
  width: min(520px, 100%);
}

.message-scroll {
  min-height: 0;
  height: 100%;
  overflow-y: auto;
  padding: 14px 14px 4px;
  display: flex;
  justify-content: center;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.99), rgba(248, 251, 255, 0.97));
  overscroll-behavior: contain;
}

.history-column,
.context-column {
  min-height: 0;
}

.composer-wrap {
  padding: 0 12px 12px;
}

@media (max-width: 1100px) {
  .workspace-main {
    grid-template-columns: 1fr;
  }

  .history-column,
  .context-column {
    border-top: 1px solid rgba(211, 223, 240, 0.9);
  }
}
</style>
