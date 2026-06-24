<template>
  <div class="agent-action-bar">
    <el-button
      v-for="action in actions"
      :key="action.action"
      size="small"
      plain
      @click="$emit('action', action)"
    >
      {{ action.label }}
    </el-button>
  </div>
</template>

<script setup lang="ts">
import type { AgentAction } from '@/api/agent'

defineProps<{
  actions: AgentAction[]
}>()

defineEmits<{
  action: [action: AgentAction]
}>()
</script>

<style scoped>
.agent-action-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.agent-action-bar :deep(.el-button) {
  margin-left: 0;
}
</style>
