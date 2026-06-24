<template>
  <div class="evidence-detail-panel" v-show="visible">
    <div class="detail-header">
      <h3>证据详情</h3>
      <el-button type="text" @click="$emit('close')">关闭</el-button>
    </div>
    <div class="detail-body">
      <pre v-if="content" style="white-space: pre-wrap; word-break: break-word;">{{ content }}</pre>
      <div v-else class="empty">暂无文本内容</div>
    </div>
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{
  content: string
  visible: boolean
}>()
</script>

<style scoped>
.evidence-detail-panel {
  width: 320px;
  background-color: #ffffff;
  border-radius: 12px;
  border: 1px solid #e5e7eb;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
  padding: 12px;
}
.detail-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.detail-body {
  max-height: 580px;
  overflow-y: auto;
  color: #374151;
  font-size: 14px;
  scrollbar-width: none;
}
.empty {
  color: #9ca3af;
}
</style>
