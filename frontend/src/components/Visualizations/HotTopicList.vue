<template>
  <div class="hot-topic-list">
    <div v-for="(item, index) in sortedData" :key="item.cluster_id" class="topic-card">
      <div class="card-header">
        <div class="rank-info">
          <span class="rank-label" :class="`rank-${index + 1}`">Top{{ index + 1 }}</span>
        </div>
        <div class="count-info">{{ item.article_count }}篇报道</div>
      </div>

      <div class="keywords-container">
        <span
          v-for="(keyword, kIndex) in item.keywords.slice(0, 5)"
          :key="kIndex"
          class="keyword-tag"
        >
          {{ keyword }}
        </span>
      </div>

      <div class="progress-container">
        <div class="progress-bar" :style="{ width: getProgressWidth(item.heat_score) + '%' }"></div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

interface TopicData {
  article_count: number
  cluster_id: number
  heat_score: number
  keywords: string[]
  representative_title: string
}

const props = defineProps<{
  data: TopicData[]
}>()

const sortedData = computed(() => {
  // Sort by heat_score or article_count descending
  return [...props.data].sort((a, b) => b.heat_score - a.heat_score)
})

const maxScore = computed(() => {
  if (props.data.length === 0) return 100
  return Math.max(...props.data.map((item) => item.heat_score))
})

const getProgressWidth = (score: number) => {
  // Determine width relative to max score, min 10%
  if (!maxScore.value) return 0
  return Math.max(10, (score / maxScore.value) * 100)
}
</script>

<style scoped>
.hot-topic-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
  width: 100%;
  height: 100%;
  overflow-y: auto;
  padding-right: 5px; /* Space for scrollbar */
}

.topic-card {
  background: rgba(235, 245, 255, 0.6);
  border-radius: 12px;
  padding: 16px;
  transition: all 0.3s ease;
  border: 1px solid rgba(255, 255, 255, 0.6);
}

.topic-card:hover {
  background: rgba(235, 245, 255, 0.9);
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.15);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.rank-label {
  font-size: 1.1rem;
  font-weight: 600;
  color: #409eff;
}

.count-info {
  font-size: 0.85rem;
  color: #606266;
}

.keywords-container {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}

.keyword-tag {
  background: #dbeafe; /* Tailwind blue-100 equivalent */
  color: #2563eb; /* Tailwind blue-600 */
  padding: 4px 10px;
  border-radius: 20px;
  font-size: 0.8rem;
  font-weight: 500;
}

.progress-container {
  height: 8px;
  background: #e5e7eb;
  border-radius: 4px;
  overflow: hidden;
}

.progress-bar {
  height: 100%;
  background: linear-gradient(90deg, #3b82f6 0%, #2563eb 100%);
  border-radius: 4px;
  transition: width 1s ease-out;
}

/* Custom scrollbar for container */
.hot-topic-list::-webkit-scrollbar {
  width: 6px;
}

.hot-topic-list::-webkit-scrollbar-track {
  background: transparent;
}

.hot-topic-list::-webkit-scrollbar-thumb {
  background: #dcdfe6;
  border-radius: 3px;
}
</style>
