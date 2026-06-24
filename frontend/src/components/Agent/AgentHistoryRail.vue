<template>
  <aside class="history-rail">
    <div class="history-top">
      <div class="history-actions">
        <button type="button" class="toolbar-icon" aria-label="返回首页" @click="$emit('back')">
          <el-icon><House /></el-icon>
        </button>
        <el-button plain class="new-chat-btn" @click="$emit('new')">+ 新建对话</el-button>
      </div>
      <p class="history-caption">按时间整理你的研究会话，保留标题和更新时间，方便快速继续。</p>
    </div>

    <div class="history-section">
      <div class="section-title">对话历史</div>
      <div v-if="recentSessions.length" class="history-list">
        <div
          v-for="item in recentSessions"
          :key="item.conversationId"
          class="session-row"
          :class="{ active: item.conversationId === activeConversationId }"
        >
          <button
            v-if="editingConversationId !== item.conversationId"
            type="button"
            class="history-item"
            @click="$emit('resume', item.conversationId)"
          >
            <strong>{{ item.title }}</strong>
            <span>{{ formatSessionTime(item.updatedAt) }}</span>
          </button>
          <div v-else class="history-item editing">
            <el-input
              ref="renameInputRef"
              v-model="editingTitle"
              class="rename-input"
              maxlength="80"
              @blur="submitRename"
              @keydown.enter.prevent="submitRename"
              @keydown.esc.prevent="cancelRename"
            />
            <span>{{ formatSessionTime(item.updatedAt) }}</span>
          </div>
          <el-dropdown
            trigger="click"
            placement="bottom-end"
            @command="(command: string | number | object) => handleMenuCommand(String(command), item.conversationId, item.title)"
          >
            <button type="button" class="menu-trigger" aria-label="更多操作">
              <el-icon><MoreFilled /></el-icon>
            </button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="rename">重命名</el-dropdown-item>
                <el-dropdown-item command="delete" class="danger-item">
                  删除
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>
      <div v-else class="empty-tip">还没有历史会话，从第一条研究问题开始。</div>
    </div>

    <div class="history-section anchors">
      <div class="section-title">当前会话</div>
      <div v-if="currentConversationItems.length" class="anchor-list">
        <button
          v-for="item in currentConversationItems"
          :key="item.id"
          type="button"
          class="history-anchor"
          @click="$emit('jump', item.id)"
        >
          {{ item.label }}
        </button>
      </div>
      <div v-else class="empty-tip compact">当前会话还没有多轮轨迹。</div>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { House, MoreFilled } from '@element-plus/icons-vue'
import { nextTick, ref } from 'vue'
import type { AgentRecentSession } from '@/composables/useAgentSession'

defineProps<{
  activeConversationId?: string
  currentConversationItems: Array<{ id: string; label: string }>
  recentSessions: AgentRecentSession[]
  sidebarCollapsed?: boolean
}>()

const emit = defineEmits<{
  jump: [id: string]
  resume: [conversationId: string]
  rename: [payload: { conversationId: string; title: string }]
  delete: [conversationId: string]
  new: []
  back: []
  'toggle-sidebar': []
}>()

const editingConversationId = ref<string>()
const editingTitle = ref('')
const renameInputRef = ref()

const formatSessionTime = (updatedAt?: number) => {
  if (!updatedAt) return '刚刚'
  const date = new Date(updatedAt)
  const now = new Date()
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime()
  const startOfTarget = new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime()
  const diffDays = Math.floor((startOfToday - startOfTarget) / 86400000)
  const timeText = date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })

  if (diffDays === 0) return `今天 ${timeText}`
  if (diffDays === 1) return `昨天 ${timeText}`

  return `${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}

const startRename = async (conversationId: string, title: string) => {
  editingConversationId.value = conversationId
  editingTitle.value = title
  await nextTick()
  renameInputRef.value?.focus?.()
  renameInputRef.value?.select?.()
}

const submitRename = () => {
  const conversationId = editingConversationId.value
  const title = editingTitle.value.trim()
  if (conversationId && title) {
    emit('rename', { conversationId, title })
  }
  editingConversationId.value = undefined
  editingTitle.value = ''
}

const cancelRename = () => {
  editingConversationId.value = undefined
  editingTitle.value = ''
}

const handleMenuCommand = async (command: string, conversationId: string, title: string) => {
  if (command === 'rename') {
    await startRename(conversationId, title)
    return
  }
  if (command === 'delete') {
    emit('delete', conversationId)
  }
}
</script>

<style scoped>
.history-rail {
  border-right: 1px solid rgba(211, 223, 240, 0.9);
  background:
    linear-gradient(180deg, rgba(248, 251, 255, 0.97), rgba(241, 246, 254, 0.94));
  padding: 18px 14px;
  display: flex;
  flex-direction: column;
  gap: 22px;
  min-height: 0;
  overflow-y: auto;
}

.history-top {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.history-actions {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 10px;
  align-items: center;
}

.toolbar-icon {
  width: 38px;
  height: 38px;
  border: 1px solid #d7e4f8;
  border-radius: 12px;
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

.toolbar-icon:hover {
  border-color: #bfd4f5;
  background: #ffffff;
  color: #2563eb;
}

.new-chat-btn {
  width: 100%;
  height: 44px;
  border-radius: 999px;
  font-weight: 700;
  color: #2563eb;
  border-color: #cfe0fb;
  background: rgba(255, 255, 255, 0.92);
}

.history-caption {
  margin: 0;
  color: #8091aa;
  font-size: 12px;
  line-height: 1.55;
}

.history-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.section-title {
  color: #5d7090;
  font-size: 13px;
  font-weight: 700;
}

.history-list,
.anchor-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.session-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 10px;
  align-items: start;
  padding: 10px 12px;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.84);
  border: 1px solid transparent;
  transition:
    background 0.2s ease,
    box-shadow 0.2s ease,
    border-color 0.2s ease;
}

.session-row:hover {
  background: rgba(255, 255, 255, 0.96);
  border-color: #dbe7f7;
  box-shadow: 0 10px 18px rgba(28, 58, 106, 0.06);
}

.session-row.active {
  background: rgba(236, 244, 255, 0.96);
  border-color: #cfe0fb;
  box-shadow: 0 12px 24px rgba(37, 99, 235, 0.08);
}

.history-item {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 8px 10px;
  text-align: left;
  cursor: pointer;
  background: transparent;
  border: 0;
  min-width: 0;
}

.history-item.editing {
  gap: 8px;
}

.history-item strong {
  color: #1d2d4b;
  font-size: 13px;
  line-height: 1.45;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.history-item span {
  color: #6b7f9c;
  font-size: 12px;
  line-height: 1.4;
}

.rename-input :deep(.el-input__wrapper) {
  border-radius: 12px;
  box-shadow: 0 0 0 1px #cfe0fb inset;
}

.menu-trigger {
  width: 34px;
  height: 34px;
  border: 1px solid transparent;
  border-radius: 12px;
  background: rgba(244, 248, 255, 0.96);
  color: #5f7492;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  margin-top: 2px;
  transition:
    border-color 0.2s ease,
    color 0.2s ease,
    background 0.2s ease;
}

.menu-trigger:hover {
  border-color: #d7e4f8;
  background: rgba(255, 255, 255, 0.98);
  color: #2563eb;
}

.history-anchor {
  padding: 9px 12px;
  border-radius: 12px;
  border: 1px dashed #d4e1f4;
  background: rgba(255, 255, 255, 0.8);
  color: #61758f;
  text-align: left;
  cursor: pointer;
  line-height: 1.45;
}

.empty-tip {
  color: #7b8ca7;
  font-size: 12px;
  line-height: 1.6;
}

.compact {
  padding-bottom: 8px;
}

:deep(.danger-item) {
  color: #dc2626;
}
</style>
