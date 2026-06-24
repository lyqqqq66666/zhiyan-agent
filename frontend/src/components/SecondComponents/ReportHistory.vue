<template>
  <div class="history-card glass-panel">
    <div class="history-header">
      <div v-if="!showContent" style="display:flex; align-items:center; gap:12px;">
        <el-button v-if="fromPersonal" plain size="small" @click="goBackToPersonal">
          <el-icon><ArrowLeft /></el-icon>
          个人中心
        </el-button>
        <h2>历史报告</h2>
      </div>
      <div v-else class="back-btn">
        <h2>{{ currentReport?.title }}</h2>
        <div class="zoom-controls">
          <el-button-group class="ratio-btn">
            <el-button :icon="ZoomOut" @click="handleZoomOut" :disabled="scale <= minScale" title="缩小">-</el-button>
            <el-button @click="handleResetZoom" :icon="Refresh" title="重置">{{ Math.round(scale * 100) }}%</el-button>
            <el-button :icon="ZoomIn" @click="handleZoomIn" :disabled="scale >= maxScale" title="放大">+</el-button>
          </el-button-group>
        </div>
        <el-button plain size="default" @click="handleBack">
          <el-icon><ArrowLeft /></el-icon>
          返回列表
        </el-button>
      </div>
      <el-button v-if="!showContent && !isBatchMode" plain size="default" @click="toggleBatchMode(true)">批量操作</el-button>
      <div v-if="!showContent && isBatchMode" class="batch-action-btns">
        <el-button type="danger" plain size="default" @click="handleBatchDelete">删除</el-button>
        <el-button type="primary" plain size="default" @click="toggleBatchMode(false)">返回</el-button>
      </div>
    </div>

    <div v-if="!showContent" class="history-list">
      <div v-for="report in historyData" :key="report.id" class="history-item" @click="handleViewReport(report)">
        <div class="report-title">{{ report.title }}</div>
        <div class="report-actions">
          <span class="report-time" :style="{ opacity: isBatchMode ? 0.3 : 1 }">生成时间: {{ formatDate(report.date) }}</span>
          <el-button v-if="!isBatchMode" link class="delete-btn" @click.stop="handleDeleteReport(report.id)">
            <el-icon size="18"><img src="@/assets/删除.svg"></el-icon>
          </el-button>
          <el-checkbox v-else v-model="report.checked" class="circle-checkbox" size="large" @click.stop />
        </div>
      </div>
    </div>

    <div v-else class="history-content">
      <div class="report-paper" :style="{ transform: `scale(${scale})`, transformOrigin: 'top center' }">
        <div class="paper-meta">生成时间: {{ formatDate(currentReport?.date) }}</div>
        <template v-if="parsedContent.length > 0">
          <component
            v-for="(item, index) in parsedContent"
            :key="index"
            :is="item.type"
            :class="`${item.type}-content`"
            v-html="item.content"
          ></component>
        </template>
      </div>
    </div>

    <div v-if="!showContent" class="no-more">暂时没有更多了...</div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ArrowLeft, ZoomIn, ZoomOut, Refresh } from '@element-plus/icons-vue'

const router = useRouter()
const route = useRoute()

const fromPersonal = computed(() => route.query.from === 'personal')

const goBackToPersonal = () => {
  router.push('/personalcenter')
}

interface HistoryReport {
  id: number
  title: string
  date: string
  content: string
  checked: boolean
}

const props = defineProps<{
  historyData: HistoryReport[]
  isBatchMode: boolean
  initialReportId?: number
}>()

const emit = defineEmits(['toggle-batch-mode', 'delete-report', 'batch-delete'])

const showContent = ref(false)
const currentReport = ref<HistoryReport | null>(null)

// 缩放控制
const scale = ref(1)
const minScale = 0.5
const maxScale = 2
const scaleStep = 0.1

const handleZoomIn = () => {
  if (scale.value < maxScale) {
    scale.value = Math.min(scale.value + scaleStep, maxScale)
  }
}

const handleZoomOut = () => {
  if (scale.value > minScale) {
    scale.value = Math.max(scale.value - scaleStep, minScale)
  }
}

const handleResetZoom = () => {
  scale.value = 1
}

const handleViewReport = (report: HistoryReport) => {
  currentReport.value = report
  showContent.value = true
}

const handleBack = () => {
  showContent.value = false
  currentReport.value = null
}

const toggleBatchMode = (mode: boolean) => {
  emit('toggle-batch-mode', mode)
}

const handleDeleteReport = (reportId: number) => {
  emit('delete-report', reportId)
}

const handleBatchDelete = () => {
  emit('batch-delete')
}

const formatDate = (dateStr: string | undefined) => {
  if (!dateStr) return ''
  const date = new Date(dateStr)
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

// 解析报告内容
const parsedContent = computed(() => {
  if (!currentReport.value?.content) return []
  const lines = currentReport.value.content.split('\n')
  return lines.map((line, index) => {
    const trimmedLine = line.trim()
    // 处理空行
    if (!trimmedLine) return null
    // 处理分割线
    const isDivider = /^\s*-{3,}\s*$/.test(line)
    if (isDivider) {
      return { type: 'hr', content: '' }
    }
    // 判断标题级别
    let type = 'p'
    let rawContent = line
    if (line.startsWith('###')) {
      type = 'h3'
      rawContent = line.replace(/^###\s*/, '')
    } else if (line.startsWith('##')) {
      type = 'h2'
      rawContent = line.replace(/^##\s*/, '')
    } else if (line.startsWith('#')) {
      type = 'h1'
      rawContent = line.replace(/^#\s*/, '')
    }
    // 处理加粗和斜体
    let processedContent = rawContent
      .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.*?)\*/g, '<em>$1</em>')
    return {
      type,
      content: processedContent,
      isHtml: true
    }
  }).filter(item => item !== null)
})

watch(
  () => [props.initialReportId, props.historyData.length],
  () => {
    if (!props.initialReportId || !props.historyData.length) return
    const target = props.historyData.find((item) => item.id === props.initialReportId)
    if (target) {
      handleViewReport(target)
    }
  },
  { immediate: true },
)
</script>

<style scoped>
/* 玻璃拟态公共类 */
.glass-panel {
  background: rgba(255, 255, 255, 0.1);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid rgba(255, 255, 255, 0.5);
  border-radius: 12px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.05);
}

/* 历史报告卡片 */
.history-card {
  width: 800px;
  padding: 30px 40px;
}
.history-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-bottom: 20px;
  border-bottom: 2px solid #1f2937;
  margin-bottom: 10px;
}
.history-header h2 { font-size: 20px; font-weight: 600; color: #111827; margin: 0; }
.back-btn { display: flex; align-items: center; justify-content: space-between; width: 100%; gap: 16px; }
.zoom-controls { display: flex; align-items: center; }
.ratio-btn { margin-right: 12px; }
.history-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 0;
  border-bottom: 1px solid rgba(0,0,0,0.05);
  cursor: pointer;
  transition: background-color 0.2s ease;
}
.history-item:hover {
  background-color: rgba(0,0,0,0.02);
}
.report-title { font-size: 15px; color: #374151; font-weight: 500; }
.report-actions { display: flex; align-items: center; gap: 20px; }
.report-time { font-size: 13px; color: #9ca3af; }
.delete-btn { color: #4b5563; }
.delete-btn img { width: 27px; height: 27px; }

/* 批量操作及复选框样式 */
.batch-action-btns {
  display: flex;
  gap: 12px;
}
:deep(.circle-checkbox .el-checkbox__inner) {
  border-radius: 50% !important;
  width: 20px;
  height: 20px;
}
:deep(.circle-checkbox .el-checkbox__inner::after) {
  height: 12px;
  width: 5px;
  border-width: 2px;
}

/* 详情渲染 */
.history-content {
  flex: 1;
  max-height: calc(90vh - 80px);
  overflow-y: auto;
  padding: 30px;
  background: rgba(255,255,255,0.3);
}
.report-paper {
  background: #fff;
  max-width: 800px;
  margin: 0 auto;
  padding: 60px 50px;
  min-height: 100%;
  box-shadow: 0 10px 40px rgba(0,0,0,0.08);
  border-radius: 4px;
  transition: transform 0.3s ease;
}
.paper-title { font-size: 26px; font-weight: bold; text-align: center; margin-bottom: 16px; color: #1f2937; }
.paper-meta { font-size: 13px; color: #6b7280; text-align: center; margin-bottom: 40px; }
.meta-tag { color: #3b82f6; font-weight: 500; }
.paper-section { margin-bottom: 30px; color: #374151; line-height: 1.8; font-size: 15px; }
.paper-section h3 { font-size: 16px; font-weight: bold; margin-bottom: 12px; color: #111827; }
.paper-content { margin-top: 30px; }

/* 动态内容样式 */
.h1-content { font-size: 26px; font-weight: bold; text-align: center; margin-bottom: 16px; color: #1f2937; }
.h2-content { font-size: 20px; font-weight: bold; margin-bottom: 14px; color: #1f2937; margin-top: 24px; }
.h3-content { font-size: 16px; font-weight: bold; margin-bottom: 12px; color: #111827; margin-top: 20px; }
.p-content { margin-bottom: 12px; color: #374151; line-height: 1.8; font-size: 15px; }
.hr-content { border: none; border-top: 1px solid #e5e7eb; margin: 24px 0; }
/* 使用 :deep 确保样式能穿透到 v-html 内部 */
:deep(.p-content strong),
:deep(.h1-content strong),
:deep(.h2-content strong),
:deep(.h3-content strong) {
  font-weight: bold;
  color: #000;
}

:deep(.p-content em) {
  font-style: italic;
}

.no-more { text-align: center; margin-top: 40px; font-size: 13px; color: #9ca3af; }
</style>
