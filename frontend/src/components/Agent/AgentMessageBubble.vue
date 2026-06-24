<template>
  <article :id="message.id" class="message-row" :class="`role-${message.role}`">
    <div v-if="message.role === 'assistant'" class="assistant-avatar">研</div>
    <div class="message-card" :class="{ error: message.isError }">
      <div class="message-meta">
        <span>{{ message.role === 'user' ? '你' : '知砚 Agent' }}</span>
        <time>{{ timeText }}</time>
      </div>
      <pre v-if="message.role === 'user'" class="user-text">{{ message.content }}</pre>
      <div v-else>
        <pre v-if="message.isError" class="assistant-text">{{ message.content }}</pre>
        <AgentResultCard
          v-else
          :reply="message.response?.reply"
          :cards="message.response?.cards"
          :recommended-actions="message.response?.recommended_actions"
          :search-results="message.response?.search_results"
          :selected-item-ids="selectedItemIds"
          @action="$emit('action', $event)"
          @quick-send="$emit('quick-send', $event)"
          @selection-change="$emit('selection-change', $event)"
        />
      </div>
    </div>
  </article>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import AgentResultCard from './AgentResultCard.vue'
import type { AgentAction } from '@/api/agent'
import type { AgentSessionMessage } from '@/composables/useAgentSession'

const props = defineProps<{
  message: AgentSessionMessage
  selectedItemIds: number[]
}>()

defineEmits<{
  action: [action: AgentAction]
  'quick-send': [message: string]
  'selection-change': [ids: number[]]
}>()

const timeText = computed(() =>
  new Date(props.message.timestamp).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
  }),
)
</script>

<style scoped>
.message-row {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.role-user {
  justify-content: flex-end;
}

.role-assistant {
  justify-content: flex-start;
}

.assistant-avatar {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: #eaf2ff;
  color: #2563eb;
  font-weight: 800;
  flex: none;
}

.message-card {
  max-width: min(920px, 100%);
  border-radius: 20px;
  border: 1px solid #dbe7f7;
  background: rgba(255, 255, 255, 0.94);
  box-shadow: 0 10px 22px rgba(31, 41, 55, 0.06);
  padding: 16px 18px;
}

.role-user .message-card {
  max-width: min(760px, 100%);
  background: linear-gradient(180deg, #3174f4 0%, #2563eb 100%);
  border-color: #2563eb;
  color: #ffffff;
}

.message-card.error {
  border-color: #f2c3c3;
  background: #fff7f7;
}

.message-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
  color: #607085;
  font-size: 12px;
}

.role-user .message-meta {
  color: rgba(255, 255, 255, 0.82);
}

.user-text,
.assistant-text {
  margin: 0;
  white-space: pre-wrap;
  font-family: inherit;
  line-height: 1.7;
}
</style>
