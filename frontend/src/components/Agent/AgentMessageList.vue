<template>
  <section class="message-list">
    <div v-if="!messages.length" class="empty-state">
      <strong>持续研究工作台已就绪</strong>
      <p>从资料检索开始，后续的知识库精读、分析建议、翻译和报告接管都会在同一个会话里连续展开。</p>
    </div>

    <AgentMessageBubble
      v-for="item in messages"
      :key="item.id"
      :message="item"
      :selected-item-ids="selectedItemIds"
      @action="$emit('action', $event)"
      @quick-send="$emit('quick-send', $event)"
      @selection-change="$emit('selection-change', $event)"
    />

    <div v-if="loading" class="typing-card">
      <span></span>
      <span></span>
      <span></span>
    </div>
  </section>
</template>

<script setup lang="ts">
import AgentMessageBubble from './AgentMessageBubble.vue'
import type { AgentAction } from '@/api/agent'
import type { AgentSessionMessage } from '@/composables/useAgentSession'

defineProps<{
  messages: AgentSessionMessage[]
  selectedItemIds: number[]
  loading?: boolean
}>()

defineEmits<{
  action: [action: AgentAction]
  'quick-send': [message: string]
  'selection-change': [ids: number[]]
}>()
</script>

<style scoped>
.message-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
  width: min(1060px, 100%);
}

.empty-state {
  padding: 24px 26px;
  border-radius: 20px;
  border: 1px dashed #d7e4f6;
  background: rgba(250, 252, 255, 0.92);
  color: #607085;
}

.empty-state strong {
  display: block;
  color: #1f2937;
  margin-bottom: 8px;
}

.empty-state p {
  margin: 0;
  line-height: 1.7;
}

.typing-card {
  width: 76px;
  padding: 12px 14px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.9);
  border: 1px solid #dbe7f7;
  display: inline-flex;
  gap: 6px;
}

.typing-card span {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: #9db7e7;
  animation: typing 1.1s infinite ease-in-out;
}

.typing-card span:nth-child(2) {
  animation-delay: 0.12s;
}

.typing-card span:nth-child(3) {
  animation-delay: 0.24s;
}

@keyframes typing {
  0%, 80%, 100% {
    transform: scale(0.8);
    opacity: 0.4;
  }
  40% {
    transform: scale(1);
    opacity: 1;
  }
}
</style>
