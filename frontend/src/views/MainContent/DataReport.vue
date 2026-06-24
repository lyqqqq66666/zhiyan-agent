<template>
  <div class="common-layout">
    <el-container class="el-container">
      <el-header class="el-header">
        <HeaderBar />
      </el-header>
      <el-main class="el-main">
        <!-- 报告预览页面 -->
        <div v-if="activeTab === 'preview'" class="preview-layout">
          <ReportSettings
            v-model:dataset="dataset"
            v-model:goal="goal"
            v-model:search-query="searchQuery"
            v-model:selected-model="selectedModel"
            v-model:evidence-list="evidenceList"
            :knowledge-bases="knowledgeBases"
            :model-list="modelList"
            @generate="handleGenerate"
            @dataset-change="handleDatasetChange"
            @select-visible-change="handleSelectVisibleChange"
            @view-evidence="content => selectedEvidenceContent = content"
          />
          <EvidenceDetail
            :content="selectedEvidenceContent"
            :visible="selectedEvidenceContent !== ''"
            @close="selectedEvidenceContent = ''"
          />
          <ReportPreview
            :is-generated="isGenerated"
            :is-generating="isGenerating"
            :report-content="reportContent"
            :report-id="reportId"
            @regenerate="handleGenerate"
          />
        </div>
        <!-- 历史报告页面 -->
        <div v-else class="history-layout">
          <ReportHistory
            :history-data="historyData"
            :is-batch-mode="isBatchMode"
            :initial-report-id="initialReportId"
            @toggle-batch-mode="isBatchMode = $event"
            @delete-report="handleDeleteReport"
            @batch-delete="handleBatchDelete"
          />
        </div>
        <el-button
          v-if="activeTab === 'preview'"
          type="primary"
          class="report-agent-entry"
          @click="agentDrawerVisible = true"
        >
          报告写作助手
        </el-button>
      </el-main>
    </el-container>
    <ContextAgentDrawer
      v-model="agentDrawerVisible"
      title="报告写作助手"
      subtitle="已读取当前数据集、分析目标和证据列表，辅助生成大纲、改写段落和补充证据。"
      page-context="report"
      :context-payload="agentContextPayload"
      :quick-prompts="reportPrompts"
      empty-title="报告写作助手已就绪"
      empty-description="我会围绕当前报告设置和预览内容工作，不改变原报告生成流程。"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, ref, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import HeaderBar from '@/components/HeaderBar.vue'
import ReportSettings from '@/components/SecondComponents/ReportSettings.vue'
import ReportPreview from '@/components/SecondComponents/ReportPreview.vue'
import ReportHistory from '@/components/SecondComponents/ReportHistory.vue'
import EvidenceDetail from '@/components/SecondComponents/EvidenceDetail.vue'
import ContextAgentDrawer from '@/components/Agent/ContextAgentDrawer.vue'
import { getKnowledgeDataId, getReportHistory, deleteReport, getAnalysisOverviewList, getModelConfig, generateReportStream } from '@/api/SecondApi/report'

const route = useRoute()
const activeTab = ref('preview')// 默认激活的标签页
const isGenerated = ref(false)// 判断报告生成的状态
const isGenerating = ref(false)// 判断报告是否正在生成
const reportContent = ref('')// 存储报告内容
const reportId = ref<number | null>(null)// 存储报告id
const selectedEvidenceContent = ref('') // 选中证据详情内容
const agentDrawerVisible = ref(false)

// 报告预览数据
const dataset = ref('')
const goal = ref('')
const searchQuery = ref('')
const knowledgeBases = ref<any[]>([]) // 存储知识库列表
const selectedModel = ref<any>(null) // 存储选中的模型
const modelList = ref<any[]>([]) // 存储模型列表

// 获取知识库/数据集列表
const fetchKnowledgeBases = async () => {
  try {
    const response = await getKnowledgeDataId()
    if (response && response.data) {
      knowledgeBases.value = response.data
    }
  } catch (error) {
    console.error('获取知识库列表失败:', error)
  }
}

// 处理下拉框显示/隐藏事件
const handleSelectVisibleChange = (visible: boolean) => {
  if (visible && knowledgeBases.value.length === 0) {
    fetchKnowledgeBases()
  }
}

// 获取模型配置列表
const fetchModelList = async () => {
  try {
    const response = await getModelConfig()
    if (response && response.data) {
      modelList.value = response.data.map((model: any) => ({
        ...model,
        checked: false
      }))
      // 默认选中id为0的模型
      const modelWithId0 = modelList.value.find((model: any) => model.id === 0)
      if (modelWithId0) {
        selectedModel.value = modelWithId0.id
        modelWithId0.checked = true
      }
    }
  } catch (error) {
    console.error('获取模型列表失败:', error)
  }
}

// 处理数据集选择变化事件
const handleDatasetChange = async (value: number) => {
  if (value) {
    // 使用fetchEvidenceList函数更新关联技术证据列表
    fetchEvidenceList(value)
  }
}

const evidenceList = ref([
  { id: 1, types: ['DBSCAN聚类'], name: '东南亚地区政策文本聚类结果_v3', date: '2026-01-20', content: '这是DBSCAN聚类的示例内容', checked: true, bgColor: '#e0ebff', textColor: '#3b82f6' },
  { id: 2, types: ['情感分析'], name: '主流媒体情感倾向时间序列', date: '2026-01-21', content: '这是情感分析的示例内容', checked: false, bgColor: '#fce7f3', textColor: '#ec4899' },
  { id: 3, types: ['回归分析'], name: 'xxxxxxxxxxxxxxxxxxxxxx', date: 'yyyy-dd-mm', content: '这是回归分析的示例内容', checked: false, bgColor: '#dcfce7', textColor: '#22c55e' },
  { id: 4, types: ['相似度检测'], name: 'xxxxxxxxxxxxxxxxxxxxxx', date: 'yyyy-dd-mm', content: '这是相似度检测的示例内容', checked: false, bgColor: '#fef08a', textColor: '#ca8a04' },
  { id: 5, types: ['社会网络分析'], name: 'xxxxxxxxxxxxxxxxxxxxxx', date: 'yyyy-dd-mm', content: '这是社会网络分析的示例内容', checked: false, bgColor: '#ffedd5', textColor: '#ea580c' }
])

const reportPrompts = [
  '根据当前设置生成报告大纲',
  '帮我补充证据链',
  '把当前报告摘要写得更学术',
  '生成结论建议段落',
]

const agentContextPayload = computed(() => ({
  knowledge_base_id: dataset.value ? Number(dataset.value) : undefined,
  analysis_goal: goal.value,
  analysis_result_preview_ids: evidenceList.value
    .filter((item) => item.checked)
    .map((item) => String(item.id)),
  report_id: reportId.value,
  evidence_ids: evidenceList.value.filter((item) => item.checked).map((item) => item.id),
  generated: isGenerated.value,
}))

const applyAgentHandoffFromRoute = () => {
  const kbId = route.query.knowledge_base_id
  const analysisGoal = route.query.analysis_goal
  const previewIds = route.query.analysis_result_preview_ids

  if (typeof kbId === 'string' && kbId) {
    dataset.value = kbId
    fetchEvidenceList(Number(kbId))
  }
  if (typeof analysisGoal === 'string' && analysisGoal) {
    goal.value = analysisGoal
  }
  if (typeof previewIds === 'string' && previewIds) {
    try {
      const selectedIds = JSON.parse(previewIds)
      if (Array.isArray(selectedIds)) {
        evidenceList.value = evidenceList.value.map((item) => ({
          ...item,
          checked: selectedIds.includes(String(item.id)) || selectedIds.includes(item.id),
        }))
      }
    } catch (error) {
      console.error('解析首页 Agent 传入的报告证据失败:', error)
    }
  }
}

// 处理生成报告
const handleGenerate = async () => {
  try {
    // 设置正在生成状态
    isGenerating.value = true
    isGenerated.value = false
    reportContent.value = '' // 清空之前的报告内容

    // 获取选中的关联技术证据ID列表
    const selectedEvidenceIds = evidenceList.value
      .filter(item => item.checked)
      .map(item => String(item.id))

    // 准备请求参数
    const params = {
      knowledge_base_id: Number(dataset.value),
      analysis_goal: goal.value,
      analysis_result_preview_ids: selectedEvidenceIds.length > 0 ? selectedEvidenceIds : undefined,
      model_config_id: selectedModel.value,
      stream: true
    }

    // 使用流式接口生成报告
    await generateReportStream(
      params,
      // onChunk: 处理每个数据块
      (chunk: string) => {
        // 解析SSE格式的数据
        const lines = chunk.split('\n')
        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6))
              // 处理type为metadata的数据，提取report_id
              if (data.type === 'metadata' && data.data && data.data.report_id) {
                reportId.value = data.data.report_id
              }
              // 只处理type为content的数据
              if (data.type === 'content' && data.content) {
                reportContent.value += data.content
                // 当有内容时，退出动画状态，开始渲染报告
                isGenerated.value = true
                isGenerating.value = false
              }
            } catch (e) {
              console.error('解析数据失败:', e)
            }
          }
        }
      },
      // onError: 处理错误
      (error: Error) => {
        console.error('生成报告失败:', error)
        isGenerating.value = false
      },
      // onComplete: 完成时的回调
      () => {
        isGenerated.value = true
        isGenerating.value = false
      }
    )
  } catch (error) {
    console.error('生成报告失败:', error)
    isGenerating.value = false
  }
}

const isBatchMode = ref(false)// 批量操作状态

// 历史报告数据
const historyData = ref([
  { id: 1, title: '', date: '', content: '', checked: false }
])
const initialReportId = computed(() =>
  typeof route.query.report_id === 'string' ? Number(route.query.report_id) : undefined,
)

// 获取历史报告列表
const fetchHistoryReports = async () => {
  try {
    const response = await getReportHistory()
    const reports = response?.data?.data?.reports || response?.data?.reports || []
    if (Array.isArray(reports)) {
      historyData.value = reports.map((item: any) => ({
        id: item.report_id,
        title: item.title,
        date: item.generated_at,
        content: item.report_content,
        checked: false
      }))
    }
  } catch (error) {
    console.error('获取历史报告失败:', error)
  }
}

// 删除单个报告
const handleDeleteReport = async (reportId: number) => {
  try {
    await deleteReport(reportId)
    // 删除成功后重新获取列表
    fetchHistoryReports()
  } catch (error) {
    console.error('删除报告失败:', error)
  }
}

// 批量删除报告
const handleBatchDelete = async () => {
  const selectedIds = historyData.value.filter(item => item.checked).map(item => item.id)
  if (selectedIds.length === 0) {
    return
  }
  try {
    for (const id of selectedIds) {
      await deleteReport(id)
    }
    // 删除成功后重新获取列表
    fetchHistoryReports()
    isBatchMode.value = false
  } catch (error) {
    console.error('批量删除报告失败:', error)
  }
}

// 路由监听逻辑
const setActiveTabByPath = () => {
  const path = route.path
  if (path.includes('/datareport/preview')) {
    activeTab.value = 'preview'
    // 当进入报告预览页面时，获取模型列表
    fetchModelList()
    const kbId = typeof route.query.knowledge_base_id === 'string'
      ? Number(route.query.knowledge_base_id)
      : 0
    fetchEvidenceList(kbId || 0)
    applyAgentHandoffFromRoute()
  } else if (path.includes('/datareport/history')) {
    activeTab.value = 'history'
    // 当切换到历史报告页面时，获取历史报告列表
    fetchHistoryReports()
  }
}

// 将 algorithms 解析为数组
const parseAlgorithms = (algorithms: any): string[] => {
  if (!algorithms) return ['未分类']

  if (Array.isArray(algorithms)) {
    return algorithms.length > 0 ? algorithms : ['未分类']
  }

  if (typeof algorithms === 'string') {
    try {
      const parsed = JSON.parse(algorithms)
      if (Array.isArray(parsed)) {
        return parsed.length > 0 ? parsed : ['未分类']
      }
    } catch (e) {
      // 不是合法 JSON，就当作单个类型字符串处理
      const trimmed = algorithms.trim()
      return trimmed ? [trimmed] : ['未分类']
    }
  }

  return [String(algorithms)]
}

// 获取关联技术证据列表
const fetchEvidenceList = async (knowledgeBaseId: number) => {
  try {
    const response = await getAnalysisOverviewList(knowledgeBaseId)
    if (response && response.data) {
      let selectedIds: Array<string | number> = []
      if (typeof route.query.analysis_result_preview_ids === 'string') {
        try {
          const parsed = JSON.parse(route.query.analysis_result_preview_ids)
          if (Array.isArray(parsed)) {
            selectedIds = parsed
          }
        } catch (error) {
          console.error('解析证据选择失败:', error)
        }
      }
      // 更新关联技术证据列表
      evidenceList.value = response.data.map((item: any) => ({
        id: item.id,
        types: parseAlgorithms(item.algorithms),
        name: item.overview || '未命名',
        date: item.analysis_date || '',
        content: item.overview_content || '',
        checked: selectedIds.includes(String(item.id)) || selectedIds.includes(item.id),
        bgColor: '#e0ebff',
        textColor: '#3b82f6'
      }))
    }
  } catch (error) {
    console.error('获取分析概览列表失败:', error)
  }
}

watch(() => route.fullPath, setActiveTabByPath)
onMounted(() => {
  setActiveTabByPath()
  // 如果初始路径是历史报告页面，获取历史报告列表
  if (activeTab.value === 'history') {
    fetchHistoryReports()
  }
  // 获取模型列表
  fetchModelList()
})
</script>

<style scoped>
/* 全局布局与背景 */
.common-layout {
  width: 100vw;
  display: flex;
  flex-direction: column;
}
.el-header {
  background-color: #f5f5f5;
  color: #374151;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  flex-shrink: 0;
  z-index: 100;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  padding: 0;
}
.el-main {
  padding: 10px;
  background-image: url('@/assets/main.jpg');
  background-position: center center;
  background-size: cover;
  background-attachment: fixed;
  position: relative;
}
/* 报告预览布局 */
.preview-layout {
  display: flex;
  gap: 20px;
}
/* 历史报告布局 */
.history-layout {
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding-top: 40px;
  height: 100%;
}

.report-agent-entry {
  position: absolute;
  right: 28px;
  bottom: 28px;
  z-index: 20;
  box-shadow: 0 10px 24px rgba(37, 99, 235, 0.24);
}
</style>
