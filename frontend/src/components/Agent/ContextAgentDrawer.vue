<template>
  <el-drawer
    :model-value="modelValue"
    :title="title"
    size="390px"
    class="agent-drawer"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div class="drawer-body">
      <p v-if="subtitle" class="drawer-subtitle">{{ subtitle }}</p>

      <div class="quick-prompts">
        <el-button
          v-for="prompt in quickPrompts"
          :key="prompt"
          size="small"
          round
          @click="send(prompt)"
        >
          {{ prompt }}
        </el-button>
      </div>

      <div class="conversation">
        <AgentResultCard
          v-if="lastResponse"
          :reply="lastResponse.reply"
          :cards="lastResponse.cards"
          :recommended-actions="lastResponse.recommended_actions"
          :search-results="lastResponse.search_results"
          :selected-item-ids="selectedArticleIds"
          @action="handleCardAction"
          @quick-send="send"
          @selection-change="selectedArticleIds = $event"
        />
        <div v-else class="empty-state">
          <strong>{{ emptyTitle }}</strong>
          <span>{{ emptyDescription }}</span>
        </div>
      </div>

      <div class="drawer-input">
        <el-input
          v-model="message"
          placeholder="输入你的问题"
          @keydown.enter.exact.prevent="send()"
        />
        <el-button type="primary" :loading="loading" @click="send()">发送</el-button>
      </div>
    </div>

    <AgentConfirmDialog
      v-model="confirmVisible"
      :confirmation="pendingConfirmation || lastResponse?.confirmation"
      @confirm="handleConfirm"
    />
  </el-drawer>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import AgentConfirmDialog from './AgentConfirmDialog.vue'
import AgentResultCard from './AgentResultCard.vue'
import { useAgentSession } from '@/composables/useAgentSession'
import type { AgentPageContext } from '@/api/agent'

const props = withDefaults(
  defineProps<{
    modelValue: boolean
    title?: string
    subtitle?: string
    pageContext: AgentPageContext
    contextPayload?: Record<string, any>
    quickPrompts?: string[]
    emptyTitle?: string
    emptyDescription?: string
  }>(),
  {
    title: '知砚 Agent',
    subtitle: '',
    contextPayload: () => ({}),
    quickPrompts: () => [],
    emptyTitle: '上下文助手已就绪',
    emptyDescription: '我会基于当前页面内容回答，不改变原页面流程。',
  },
)

defineEmits<{
  'update:modelValue': [value: boolean]
}>()

const {
  message,
  loading,
  lastResponse,
  confirmVisible,
  pendingConfirmation,
  selectedArticleIds,
  sendMessage,
  confirmAction,
  handleCardAction,
} = useAgentSession({
  pageContext: computed(() => props.pageContext),
  baseContextPayload: computed(() => props.contextPayload || {}),
  routeSync: false,
  storageKey: `agent_drawer_${props.pageContext}`,
})

const send = (content = message.value) => sendMessage(content)
const handleConfirm = (approved: boolean, extraPayload?: Record<string, any>) => {
  void confirmAction(approved, extraPayload)
}
</script>

<style scoped>
.drawer-body {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.drawer-subtitle {
  margin: 0 0 12px;
  color: #607085;
  font-size: 13px;
  line-height: 1.6;
}

.quick-prompts {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 14px;
}

.quick-prompts :deep(.el-button) {
  margin-left: 0;
}

.conversation {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding-right: 4px;
}

.empty-state {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 16px;
  border: 1px solid #dbeafe;
  border-radius: 12px;
  background: #f8fbff;
  color: #607085;
  font-size: 13px;
  line-height: 1.6;
}

.empty-state strong {
  color: #1f2937;
  font-size: 15px;
}

.drawer-input {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 8px;
  padding-top: 14px;
  border-top: 1px solid #edf2f7;
  margin-top: 14px;
}
</style>

<style>
.agent-drawer .el-drawer__header {
  margin-bottom: 12px;
  color: #1f2937;
  font-weight: 700;
}
</style>
