<template>
  <div class="main-panel glass-panel">
    <template v-if="isGenerated">
      <div class="report-topbar">
        <div class="topbar-left">
          <span class="title">报告预览</span>
          <el-tag type="success" effect="light" round size="small">✓ 生成完毕</el-tag>
          <el-button link class="refresh-btn" @click="handleRegenerate">
            <el-icon><RefreshRight /></el-icon>重新生成
          </el-button>
          <span class="save-time">上次保存: 2025-10-25</span>
        </div>
        <div class="topbar-right">
          <el-button-group class="ratio-btn">
            <el-button :icon="ZoomOut" @click="handleZoomOut" :disabled="scale <= minScale" title="缩小">-</el-button>
            <el-button @click="handleResetZoom" :icon="Refresh" title="重置">{{ Math.round(scale * 100) }}%</el-button>
            <el-button :icon="ZoomIn" @click="handleZoomIn" :disabled="scale >= maxScale" title="放大">+</el-button>
          </el-button-group>
          <el-button type="primary" plain>进入编辑</el-button>
          <el-button plain>导出</el-button>
          <el-button plain @click="handleSaveClick">保存</el-button>

          <!-- 保存报告弹窗 -->
          <el-dialog
            v-model="showSaveDialog"
            title="保存报告"
            width="30%"
          >
            <el-form>
              <el-form-item label="报告标题">
                <el-input
                  v-model="reportTitle"
                  placeholder="请输入报告标题"
                  clearable
                />
              </el-form-item>
            </el-form>
            <template #footer>
              <span class="dialog-footer">
                <el-button @click="showSaveDialog = false">取消</el-button>
                <el-button type="primary" @click="handleConfirmSave">确认保存</el-button>
              </span>
            </template>
          </el-dialog>
        </div>
      </div>
      <div class="report-paper-container">
        <div class="report-paper" :style="{ transform: `scale(${scale})`, transformOrigin: 'top center' }">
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
    </template>

    <div v-else-if="isGenerating" class="empty-preview">
      <div class="report-topbar">
        <div class="topbar-left">
          <span class="title">报告预览</span>
          <el-tag type="success" effect="light" round size="small">正在生成</el-tag>
        </div>
      </div>
      <div class="empty-content">
        <el-icon class="empty-icon shake-animation"><img src="@/assets/正在生成报告.svg" alt=""></el-icon>
        <p class="shake-animation">等待生成报告预览...</p>
      </div>
    </div>
    <div v-else class="empty-preview">
      <div class="report-topbar">
        <div class="topbar-left">
          <span class="title">报告预览</span>
        </div>
      </div>
      <div class="empty-content">
        <el-icon class="empty-icon"><img src="@/assets/正在生成报告.svg" alt=""></el-icon>
        <p>请先设置报告参数并点击"开始生成报告"</p>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { RefreshRight, ZoomIn, ZoomOut, Refresh } from '@element-plus/icons-vue'
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { saveReportTitle } from '@/api/SecondApi/report'

const props = defineProps<{
  isGenerated: boolean
  isGenerating: boolean
  reportContent?: string
  reportId?: number | null
}>()

// 从报告内容中提取第一个#级标题作为默认标题
const extractDefaultTitle = (content?: string) => {
  if (!content) return ''
  const lines = content.split('\n')
  for (const line of lines) {
    const trimmed = line.trim()
    if (trimmed.startsWith('# ')) {
      return trimmed.replace(/^#\s+/, '').trim()
    }
  }
  return ''
}
const defaultTitle = computed(() => extractDefaultTitle(props.reportContent))
watch(
  () => props.reportContent,
  (newContent) => {
    if (newContent && !reportTitle.value) {
      reportTitle.value = extractDefaultTitle(newContent)
    }
  }
)

const emit = defineEmits(['regenerate'])

// 保存弹窗相关
const showSaveDialog = ref(false)
const reportTitle = ref('')

// 处理保存按钮点击
const handleSaveClick = () => {
  if (!reportTitle.value && defaultTitle.value) {
    reportTitle.value = defaultTitle.value
  }
  showSaveDialog.value = true
}

// 确认保存
const handleConfirmSave = async () => {
  if (!reportTitle.value.trim()) {
    ElMessage.warning('请输入报告标题')
    return
  }

  if (!props.reportId) {
    ElMessage.error('报告ID不存在，无法保存')
    return
  }

  try {
    await saveReportTitle(props.reportId, reportTitle.value)
    ElMessage.success('报告保存成功')
    showSaveDialog.value = false
  } catch (error) {
    console.error('保存报告失败:', error)
    ElMessage.error('保存报告失败，请重试')
  }
}

const handleRegenerate = () => {
  emit('regenerate')
  reportTitle.value = '' // 重置标题输入框
}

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

// 解析报告内容
const parsedContent = computed(() => {
  if (!props.reportContent) return []
  const lines = props.reportContent.split('\n')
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

/* 主面板 */
.main-panel {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

/* 空预览状态 */
.empty-preview {
  flex: 1;
  display: flex;
  flex-direction: column;
  height: 100%;
  background: rgba(255, 255, 255, 0.2);
}

.empty-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
}

.empty-icon {
  font-size: 80px;
  color: #3b82f6;
  margin-bottom: 20px;
}

.empty-preview p {
  font-size: 18px;
  color: #374151;
  letter-spacing: 1px;
}

/* 等待生成动画 */
@keyframes shake {
  0%, 100% { transform: translateX(0) scale(1); }
  10%, 30%, 50%, 70%, 90% { transform: scale(1.05); }
  20%, 40%, 60%, 80% { transform: scale(0.95); }
}
.shake-animation {
  animation: shake 10s infinite;
}

/* 报告顶部栏 */
.report-topbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 24px;
  border-bottom: 1px solid rgba(0,0,0,0.3);
}
.topbar-left {
  display: flex;
  align-items: center;
  gap: 12px;
}
.topbar-left .title {
  font-size: 18px;
  font-weight: 600;
  color: #111827;
}
.refresh-btn {
  font-size: 12px;
  color: #850e0e;
  background-color: #ffc8c8;
  padding: 3px 6px;
  border-radius: 999px;
}
.save-time {
  font-size: 12px;
  color: #9ca3af;
  margin-left: 10px;
}
.ratio-btn {
  margin-right: 12px;
}
/* A4纸张渲染 */
.report-paper-container {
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
</style>
