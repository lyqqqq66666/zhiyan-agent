<template>
  <div class="common-layout">
    <el-container class="main-container">
      <el-header class="el-header">
        <HeaderBar />
      </el-header>
      <el-main class="content-container">
        <!-- Sidebar: Settings -->
        <div class="sidebar left-panel glass-effect">
          <h2 class="panel-title-large">数据分析设置</h2>

          <div class="section">
            <h3 class="section-title">数据集选择</h3>
            <el-select v-model="selectedDataset" placeholder="请选择数据集" class="dataset-select">
              <el-option
                v-for="item in datasets"
                :key="item.knowledge_base_id"
                :label="item.name"
                :value="item.knowledge_base_id"
              />
            </el-select>
          </div>

          <div class="section">
            <h3 class="section-title">算法选择</h3>
            <div class="algorithm-list">
              <!-- Clustering Analysis Card -->
              <div
                class="algo-card"
                :class="{ active: selectedAlgos.includes('clustering') }"
                @click="selectAlgo('clustering')"
              >
                <div class="algo-header">
                  <div class="algo-icon-wrapper">
                    <el-icon :size="24" color="#fff"><DataAnalysis /></el-icon>
                  </div>
                  <div class="algo-info">
                    <div class="algo-name">聚类分析</div>
                    <div class="algo-desc">智能识别文本中的主题集群及特征差异</div>
                  </div>
                  <div class="algo-check" v-if="selectedAlgos.includes('clustering')">
                    <el-icon color="#fff" :size="16"><Select /></el-icon>
                  </div>
                </div>

                <!-- Clustering Settings (Embedded) -->
                <div
                  v-if="selectedAlgos.includes('clustering')"
                  class="algo-settings-embedded fade-in"
                  @click.stop
                >
                  <div class="setting-divider"></div>

                  <div class="setting-row">
                    <span class="setting-label">算法模型</span>
                    <el-radio-group
                      v-model="clusteringModel"
                      size="small"
                      class="custom-radio-group"
                    >
                      <el-radio-button label="K-Means">K-Means</el-radio-button>
                      <el-radio-button label="DBSCAN">DBSCAN</el-radio-button>
                    </el-radio-group>
                  </div>

                  <!-- K-Means Settings -->
                  <div v-if="clusteringModel === 'K-Means'" class="setting-block fade-in">
                    <div class="setting-row">
                      <div class="label-row">
                        <span class="setting-label">聚类数量</span>
                        <span class="value-tag">{{ clusterCount }}</span>
                      </div>
                      <el-slider v-model="clusterCount" :min="2" :max="20" size="small" />
                    </div>
                  </div>

                  <!-- DBSCAN Settings -->
                  <div v-if="clusteringModel === 'DBSCAN'" class="setting-block fade-in">
                    <div class="setting-row">
                      <div class="label-row">
                        <span class="setting-label">聚类松散度(eps)</span>
                        <span class="value-tag">{{ eps }}</span>
                      </div>
                      <div class="slider-container">
                        <span class="slider-hint">严格</span>
                        <el-slider
                          v-model="eps"
                          :min="0.3"
                          :max="2"
                          :step="0.01"
                          size="small"
                          class="custom-slider"
                        />
                        <span class="slider-hint">松散</span>
                      </div>
                    </div>

                    <div class="setting-row">
                      <div class="label-row">
                        <span class="setting-label">成团门槛(MinSamples)</span>
                        <span class="value-tag">{{ minSamples }}</span>
                      </div>
                      <div class="slider-container">
                        <span class="slider-hint">小众</span>
                        <el-slider
                          v-model="minSamples"
                          :min="2"
                          :max="10"
                          :step="1"
                          size="small"
                          class="custom-slider"
                        />
                        <span class="slider-hint">热门</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <!-- Regression Analysis -->
              <div
                class="algo-card"
                :class="{ active: selectedAlgos.includes('regression') }"
                @click="selectAlgo('regression')"
              >
                <div class="algo-header">
                  <div class="algo-icon-wrapper">
                    <el-icon :size="24" color="#fff"><TrendCharts /></el-icon>
                  </div>
                  <div class="algo-info">
                    <div class="algo-name">回归分析</div>
                    <div class="algo-desc">揭示变量间的统计学关系及预测趋势</div>
                  </div>
                  <div class="algo-check" v-if="selectedAlgos.includes('regression')">
                    <el-icon color="#fff" :size="16"><Select /></el-icon>
                  </div>
                </div>
              </div>

              <!-- Emotion Analysis -->
              <div
                class="algo-card"
                :class="{ active: selectedAlgos.includes('emotion') }"
                @click="selectAlgo('emotion')"
              >
                <div class="algo-header">
                  <div class="algo-icon-wrapper">
                    <el-icon :size="24" color="#fff"><PieChart /></el-icon>
                  </div>
                  <div class="algo-info">
                    <div class="algo-name">情感分析</div>
                    <div class="algo-desc">快速分析文本中的情感倾向与观点立场</div>
                  </div>
                  <div class="algo-check" v-if="selectedAlgos.includes('emotion')">
                    <el-icon color="#fff" :size="16"><Select /></el-icon>
                  </div>
                </div>
              </div>

              <!-- Social Network Analysis -->
              <div
                class="algo-card"
                :class="{ active: selectedAlgos.includes('social') }"
                @click="selectAlgo('social')"
              >
                <div class="algo-header">
                  <div class="algo-icon-wrapper">
                    <el-icon :size="24" color="#fff"><Share /></el-icon>
                  </div>
                  <div class="algo-info">
                    <div class="algo-name">社会网络分析</div>
                    <div class="algo-desc">可视化呈现个体或组织间的互动关系</div>
                  </div>
                  <div class="algo-check" v-if="selectedAlgos.includes('social')">
                    <el-icon color="#fff" :size="16"><Select /></el-icon>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div class="action-area">
            <el-button type="primary" class="start-btn" round @click="startAnalysis"
              >开始分析</el-button
            >
          </div>
        </div>

        <!-- Center: Visualization -->
        <!-- Center: Visualization -->
        <div class="center-panel glass-effect">
          <!-- Main Header (Always visible or only when data? Image shows title is visible) -->
          <div class="main-panel-header">
            <div class="panel-title-large">可视化结果</div>
          </div>

          <div v-if="isAnalyzing && hasData" class="running-progress-bar">
            <el-progress
              type="circle"
              :percentage="Math.floor(fakeProgress)"
              :color="progressColor"
              :width="58"
            />
            <div class="running-progress-text">
              <div class="running-progress-title">分析任务进行中</div>
              <div class="running-progress-message">{{ loadingText }}</div>
            </div>
          </div>

          <!-- Active Content (Only when data exists) -->
          <template v-if="hasData">
            <div class="algo-tags-row">
              <span
                class="algo-tag"
                :class="{ active: selectedAlgos.includes('clustering') }"
                @click="selectAlgo('clustering')"
                >聚类分析</span
              >
              <span
                class="algo-tag"
                :class="{ active: selectedAlgos.includes('regression') }"
                @click="selectAlgo('regression')"
                >回归分析</span
              >
              <span
                class="algo-tag"
                :class="{ active: selectedAlgos.includes('emotion') }"
                @click="selectAlgo('emotion')"
                >情感分析</span
              >
              <span
                class="algo-tag"
                :class="{ active: selectedAlgos.includes('social') }"
                @click="selectAlgo('social')"
                >社会网络分析</span
              >
            </div>

            <div class="viz-main-area">
              <!-- Left Column: Macro View (Chart) -->
              <div
                class="viz-column macro-column"
                :class="{ 'full-width': hotTopicData.length === 0 }"
              >
                <div class="col-header">
                  <div class="header-title">
                    {{ activeCharts[currentChartIndex]?.title || '可视化结果' }}
                  </div>
                  <div
                    v-if="clusterStats && activeCharts[currentChartIndex]?.isScatter"
                    class="header-stats"
                  >
                    总文章:{{ clusterStats.totalArticles }} | 聚类数:{{
                      clusterStats.clusterCount
                    }}
                    | 噪声点:{{ clusterStats.noiseCount }}
                  </div>
                </div>

                <!-- Multiple Charts: Carousel View -->
                <div v-if="activeCharts.length > 1" class="chart-wrapper carousel-container">
                  <div class="carousel-content">
                    <transition name="fade" mode="out-in">
                      <component
                        :is="activeCharts[currentChartIndex]?.component"
                        :data="activeCharts[currentChartIndex]?.data"
                        :key="currentChartIndex"
                        @node-click="handleNodeClick"
                      />
                    </transition>
                  </div>

                  <!-- Carousel Controls -->
                  <div class="carousel-controls">
                    <div class="nav-btn prev-btn" @click="prevChart">
                      <el-icon><ArrowLeft /></el-icon>
                    </div>
                    <div class="nav-btn next-btn" @click="nextChart">
                      <el-icon><ArrowRight /></el-icon>
                    </div>
                  </div>

                  <div class="carousel-indicators">
                    <span
                      v-for="(item, index) in activeCharts.length"
                      :key="index"
                      class="indicator-dot"
                      :class="{ active: currentChartIndex === index }"
                      @click="currentChartIndex = index"
                    ></span>
                  </div>
                </div>

                <!-- Single Chart: Standard View -->
                <div v-else-if="activeCharts.length === 1" class="chart-wrapper">
                  <component
                    :is="activeCharts[0].component"
                    :data="activeCharts[0].data"
                    @node-click="handleNodeClick"
                  />
                </div>
              </div>

              <!-- Right Column: Micro View (Hot Topics) -->
              <div class="viz-column micro-column" v-if="hotTopicData.length > 0">
                <div class="col-header">
                  <div class="header-title">内容视图:热点排行榜</div>
                </div>
                <div class="list-wrapper">
                  <HotTopicList :data="hotTopicData" />
                </div>
              </div>
            </div>
          </template>

          <!-- Initial Empty State (When no data) -->
          <div v-else class="global-empty-state">
            <template v-if="isAnalyzing">
              <div style="display: flex; flex-direction: column; align-items: center">
                <el-progress
                  type="circle"
                  :percentage="Math.floor(fakeProgress)"
                  :color="progressColor"
                  :width="120"
                />
                <p class="empty-text" style="margin-top: 15px">
                  {{ loadingText || '正在进行分析，可能需要一些时间，请稍候...' }}
                </p>
              </div>
            </template>
            <template v-else>
              <img src="@/assets/duck.jpg" alt="Waiting" class="duck-img floating" />
              <p class="empty-text">
                等待生成可视化结果...
              </p>
            </template>
          </div>
        </div>

        <!-- Right: Summary -->
        <div class="sidebar right-panel glass-effect">
          <div
            class="panel-header"
            style="display: flex; justify-content: space-between; align-items: center"
          >
            <span class="panel-title-large">{{
              overviewData ? '分析结果概览' : '分析结果概览'
            }}</span>
            <el-button
              v-if="analysisPreviewId"
              type="primary"
              size="small"
              round
              @click="openSaveDialog"
              >保存</el-button
            >
          </div>
          <div class="summary-content">
            <!-- Default Overview View -->
            <div v-if="overviewData" class="overview-box fade-in">
              <h4 class="overview-title">分析综述</h4>
              <p class="overview-text">{{ overviewData.overview }}</p>

              <h4 class="overview-title">关键发现</h4>
              <p class="overview-text">{{ overviewData.key_findings }}</p>

              <h4 class="overview-title">算法洞察</h4>
              <p class="overview-text">{{ overviewData.algorithm_insights }}</p>

              <h4 class="overview-title">学术价值</h4>
              <p class="overview-text">{{ overviewData.academic_value }}</p>

              <h4 class="overview-title">总结</h4>
              <p class="overview-text">{{ overviewData.summary }}</p>
            </div>
            <!-- Placeholder -->
            <div v-else class="empty-state">
              <p class="empty-text" style="font-size: 0.9rem; color: #999">
                {{ isAnalyzing ? '正在分析...' : '请在左侧选择算法并开始分析...' }}
              </p>
            </div>
          </div>
        </div>
      </el-main>
    </el-container>

    <!-- Node Detail Dialog -->
    <el-dialog v-model="nodeDialogVisible" title="节点详细信息" width="50%" destroy-on-close>
      <div v-if="selectedNetworkNode" class="node-detail-box fade-in" style="padding: 0 10px">
        <h3
          class="node-keyword"
          style="margin-top: 0; margin-bottom: 25px; font-size: 1.5rem; color: #303133"
        >
          关键词:
          <span style="font-weight: normal; color: #409eff">{{ selectedNetworkNode.name }}</span>
        </h3>

        <el-row
          :gutter="20"
          class="node-stats"
          style="margin-bottom: 25px; background: #f8f9fa; padding: 15px; border-radius: 8px"
        >
          <el-col :span="8">
            <div style="font-size: 13px; color: #909399; margin-bottom: 8px">PageRank权重</div>
            <div style="font-size: 16px; font-weight: bold; color: #303133">
              {{ Number(selectedNetworkNode.meta?.pagerank || 0).toFixed(6) }}
            </div>
          </el-col>
          <el-col :span="8">
            <div style="font-size: 13px; color: #909399; margin-bottom: 8px">词频(句级)</div>
            <div style="font-size: 16px; font-weight: bold; color: #303133">
              {{ selectedNetworkNode.meta?.frequency || 0 }}
            </div>
          </el-col>
          <el-col :span="8">
            <div style="font-size: 13px; color: #909399; margin-bottom: 8px">所属主题</div>
            <div style="font-size: 16px; font-weight: bold; color: #303133">
              {{ selectedNetworkNode.meta?.community_topic || '无' }}
            </div>
          </el-col>
        </el-row>

        <h4
          class="overview-title"
          style="
            margin-bottom: 15px;
            border-left: 4px solid #409eff;
            padding-left: 10px;
            color: #303133;
          "
        >
          包含该词的文章预览({{
            selectedNetworkNode.meta?.article_count ||
            selectedNetworkNode.meta?.articles?.length ||
            0
          }}篇)
        </h4>
        <div
          class="article-preview-list"
          style="max-height: 400px; overflow-y: auto; padding-right: 15px"
        >
          <div
            v-for="(article, idx) in selectedNetworkNode.meta?.articles || []"
            :key="idx"
            class="article-item"
            style="padding-bottom: 15px; border-bottom: 1px solid #ebeef5; margin-bottom: 15px"
          >
            <div style="color: #409eff; font-size: 1.2rem; font-weight: bold; margin-bottom: 8px">
              {{ Number(idx) + 1 }}
            </div>
            <div style="color: #606266; font-size: 0.9rem; margin-bottom: 5px">
              文件名: <span style="color: #303133">{{ article.file }}</span
              ><span style="margin: 0 10px; color: #dcdfe6">|</span>出现:
              <span style="color: #e6a23c; font-weight: bold">{{ article.count }}</span> 次
            </div>
            <div
              style="color: #303133; font-size: 0.95rem; line-height: 1.5"
              v-if="article.title !== article.file"
            >
              {{ article.title }}
            </div>
          </div>
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="nodeDialogVisible = false">关闭窗口</el-button>
          <el-button type="primary" @click="nodeDialogVisible = false">
            查看该词的全部
            {{
              selectedNetworkNode?.meta?.article_count ||
              selectedNetworkNode?.meta?.articles?.length ||
              0
            }}
            篇文章
          </el-button>
        </span>
      </template>
    </el-dialog>

    <!-- Save Dialog -->
    <el-dialog v-model="saveDialogVisible" title="保存分析结果概览" width="400px">
      <el-form label-position="top">
        <el-form-item label="概览标题 ">
          <el-input v-model="saveTitle" placeholder="请输入" clearable></el-input>
        </el-form-item>
        <el-form-item label="分类标签 (可选)">
          <el-select
            v-model="saveArea"
            placeholder="请选择或输入标签"
            filterable
            allow-create
            default-first-option
            clearable
            style="width: 100%"
          >
            <el-option
              v-for="item in existingTags"
              :key="item"
              :label="item"
              :value="item"
            />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="saveDialogVisible = false">取消</el-button>
          <el-button type="primary" @click="handleSaveOverview">确定</el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, onMounted, computed, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import {
  creatClusterAnalyse,
  kmeansCluster,
  getClusterAnalysis,
  streamClusterAnalysis,
  createMultipleClusterAnalysis,
  streamAnalysisTask,
  getAnalysisOverview,
  getAnlalyseNetwork,
  saveAnalysisOverview,
  getAnalysisTaskResults,
  getPersonalVisualizationTags,
} from '@/api/analyse'
import { streamSentimentAnalysis, getSentimentAnalysisResult } from '@/api/sentimentanalyse'
import { getKnowledgeBase } from '@/api/collection'
import HeaderBar from '@/components/HeaderBar.vue'
import ScatterChart from '@/components/ScatterChart.vue'
import ClusterBarChart from '@/components/Visualizations/ClusterBarChart.vue'
import ClusterWordCloud from '@/components/Visualizations/ClusterWordCloud.vue'
import HotTopicList from '@/components/Visualizations/HotTopicList.vue'
import SentimentTrendChart from '@/components/Visualizations/SentimentTrendChart.vue'
import SocialNetworkChart from '@/components/Visualizations/SocialNetworkChart.vue'
import { ElMessage } from 'element-plus'
import {
  DataAnalysis,
  TrendCharts,
  PieChart,
  Share,
  Select,
  ArrowLeft,
  ArrowRight,
} from '@element-plus/icons-vue'

const selectedDataset = ref('')
const selectedAlgos = ref<string[]>(['clustering'])
const clusteringModel = ref('K-Means')
const clusterCount = ref(4)
const eps = ref(0.45)
const minSamples = ref(3)

const overviewData = ref<any>(null) // Store the LLM analysis overview

const isKMeans = computed(() => {
  return selectedAlgos.value.includes('clustering') && clusteringModel.value === 'K-Means'
})

const isEmotion = computed(() => selectedAlgos.value.includes('emotion'))

const datasets = ref<any[]>([]) // Store fetched datasets
const isAnalyzing = ref(false)
const macroData = ref<any[]>([]) // Store scatter plot data
const barData = ref<any>({ categories: [], values: [] }) // Store bar chart data
const wordCloudData = ref<any[]>([]) // Store word cloud data
const hotTopicData = ref<any[]>([]) // Store hot topic data
const sentimentTrendData = ref<any>({}) // Store emotion chart data
const networkData = ref<any>(null) // Store social network data
const selectedNetworkNode = ref<any>(null) // Store clicked node target context
const loadingText = ref('等待生成可视化结果...') // Progress info from WS

const isSocialAnalysisWithNode = computed(() => {
  return selectedAlgos.value.includes('social') && selectedNetworkNode.value !== null
})

const fakeProgress = ref(0)
let progressInterval: number | null = null
let stopAnalysisTaskStream: (() => void) | null = null

const progressColor = computed(() => {
  if (fakeProgress.value < 30) return '#909399'
  if (fakeProgress.value < 70) return '#e6a23c'
  if (fakeProgress.value < 100) return '#409EFF'
  return '#67c23a'
})

const startFakeProgress = () => {
  fakeProgress.value = 0
  if (progressInterval) clearInterval(progressInterval)
  progressInterval = window.setInterval(() => {
    if (fakeProgress.value < 50) {
      fakeProgress.value += Math.random() * 2 + 0.5
    } else if (fakeProgress.value < 85) {
      fakeProgress.value += Math.random() * 1 + 0.2
    } else if (fakeProgress.value < 99) {
      fakeProgress.value += 0.2
    }
  }, 2000)
}

const finishFakeProgress = () => {
  if (progressInterval) clearInterval(progressInterval)
  fakeProgress.value = 100
}

const resetFakeProgress = () => {
  if (progressInterval) clearInterval(progressInterval)
  fakeProgress.value = 0
}

onUnmounted(() => {
  if (progressInterval) clearInterval(progressInterval)
  if (stopAnalysisTaskStream) stopAnalysisTaskStream()
})

const syncRealProgress = (rawProgress: any, fallbackText = '分析中') => {
  const realProgress = Number(
    rawProgress?.overall_progress ??
      rawProgress?.percent ??
      rawProgress?.progress ??
      rawProgress?.subtask_progress ??
      0,
  )
  if (!Number.isNaN(realProgress) && realProgress >= 0) {
    fakeProgress.value = Math.min(Math.max(realProgress, fakeProgress.value), 99)
  }

  const message = rawProgress?.current_step || rawProgress?.message || fallbackText
  loadingText.value = `${message} (${Math.floor(fakeProgress.value)}%)`
}

const currentChartIndex = ref(0) // dynamic index based on activeCharts
const nodeDialogVisible = ref(false)

const saveDialogVisible = ref(false)
const saveTitle = ref('')
const saveArea = ref('')
const analysisPreviewId = ref<string | null>(null)
const currentAnalysisTaskId = ref<string | null>(null)
const existingTags = ref<string[]>([])

const fetchTags = async () => {
  try {
    const res = await getPersonalVisualizationTags()
    if (res.code === 200 || res.data) {
      existingTags.value = res.data || []
    }
  } catch (error) {
    console.error('Failed to fetch tags:', error)
  }
}

const openSaveDialog = () => {
  saveTitle.value = ''
  saveArea.value = ''
  saveDialogVisible.value = true
  fetchTags()
}

const handleSaveOverview = async () => {
  // Use real UUID task_id if available, otherwise fall back to analysisPreviewId
  const taskIdToSend = currentAnalysisTaskId.value || analysisPreviewId.value
  if (!taskIdToSend) {
    ElMessage.warning('未能获取分析 task_id，无法保存')
    return
  }
  try {
    const payload: any = {
      task_id: String(taskIdToSend),
    }
    if (saveTitle.value && saveTitle.value.trim() !== '') {
      payload.title = saveTitle.value.trim()
    }
    if (saveArea.value && saveArea.value.trim() !== '') {
      payload.area = saveArea.value.trim()
    }
    console.log('【💾 保存请求】payload:', payload)

    // It's a POST request via saveAnalysisOverview
    const res = await saveAnalysisOverview(payload)
    console.log('【💾 保存响应】:', res)
    if (
      res.code === 200 ||
      res.status === 'success' ||
      res.msg === 'success' ||
      (res.data && res.data.status === 'success')
    ) {
      ElMessage.success('保存成功')
      saveDialogVisible.value = false
    } else {
      ElMessage.error(res.message || res.msg || '保存失败')
    }
  } catch (error: any) {
    console.error('Save overview failed:', error)
    // Handle specific fallback if the catch block intercepts a success structure implicitly
    if (error && (error.status === 'success' || error.msg === 'success' || error.code === 200)) {
      ElMessage.success('保存成功')
      saveDialogVisible.value = false
      return
    }
    ElMessage.error(error?.response?.data?.message || '保存请求失败')
  }
}

const handleNodeClick = (nodeData: any) => {
  console.log('Node clicked:', nodeData)
  selectedNetworkNode.value = nodeData
  nodeDialogVisible.value = true
}

const activeCharts = computed(() => {
  const charts: any[] = []
  if (macroData.value && macroData.value.length > 0) {
    charts.push({
      component: ScatterChart,
      title: '宏观视图:话题分布图',
      data: macroData.value,
      isScatter: true,
    })
  }
  if (barData.value && barData.value.categories && barData.value.categories.length > 0) {
    charts.push({ component: ClusterBarChart, title: '数据统计:分类分布', data: barData.value })
  }
  if (wordCloudData.value && wordCloudData.value.length > 0) {
    charts.push({
      component: ClusterWordCloud,
      title: '关键词云:热词分析',
      data: wordCloudData.value,
    })
  }
  if (sentimentTrendData.value && Object.keys(sentimentTrendData.value).length > 0) {
    charts.push({
      component: SentimentTrendChart,
      title: '情感演变堆叠面积图',
      data: sentimentTrendData.value,
    })
  }
  if (networkData.value && networkData.value.nodes && networkData.value.nodes.length > 0) {
    // Because we wrapped the component rendering with <component :data="data" :is="...">
    // we need a way to pass the events. Vue allows binding object of events if we use v-on,
    // but the `<component>` loop in template passes only `:data`.
    // Wait, let's inject a custom wrapper or just add @node-click listener directly in template.
    charts.push({
      component: SocialNetworkChart,
      title: '宏观视图:社会网络结构',
      data: networkData.value,
    })
  }
  return charts
})

const nextChart = () => {
  if (activeCharts.value.length === 0) return
  currentChartIndex.value = (currentChartIndex.value + 1) % activeCharts.value.length
}

const prevChart = () => {
  if (activeCharts.value.length === 0) return
  currentChartIndex.value =
    (currentChartIndex.value - 1 + activeCharts.value.length) % activeCharts.value.length
}

// Computed statistics for clustering results
const clusterStats = computed(() => {
  if (!macroData.value) return null

  if (macroData.value.length === 0) {
    return { totalArticles: 0, clusterCount: 0, noiseCount: 0 }
  }

  const totalArticles = macroData.value.length

  // Count unique clusters (excluding -1 and 'noise' status if available)
  const uniqueClusters = new Set(
    macroData.value
      .filter((item) => {
        // Check for noise id -1 or is_noise flag
        return String(item.cluster_id) !== '-1' && String(item.cluster_id) !== '-2'
      })
      .map((item) => String(item.cluster_id)),
  )
  const clusterCountVal = uniqueClusters.size

  // Count noise points
  const noiseCount = macroData.value.filter((item) => String(item.cluster_id) === '-1').length

  return {
    totalArticles,
    clusterCount: clusterCountVal,
    noiseCount,
  }
})

// Watch activeCharts to safely clamp the currentChartIndex
watch(
  () => activeCharts.value.length,
  (newLen) => {
    if (currentChartIndex.value >= newLen) {
      currentChartIndex.value = Math.max(0, newLen - 1)
    }
  },
)

const hasData = computed(() => {
  return (
    macroData.value.length > 0 ||
    hotTopicData.value.length > 0 ||
    Object.keys(sentimentTrendData.value).length > 0 ||
    (networkData.value && networkData.value.nodes && networkData.value.nodes.length > 0)
  )
})

const algorithms = [
  {
    id: 'clustering',
    name: '聚类分析',
    desc: '智能识别文本中的主题及其特征差异',
    icon: DataAnalysis,
  },
  { id: 'regression', name: '回归分析', desc: '揭示变量间的统计关系及预测趋势', icon: TrendCharts },
  { id: 'emotion', name: '情感分析', desc: '深度分析文本中的情感倾向与观点立场', icon: PieChart },
  { id: 'social', name: '社会网络分析', desc: '可视化呈现个体或组织间的互动关系', icon: Share },
]

const route = useRoute()

const applyAgentHandoffFromRoute = () => {
  const kbId = route.query.knowledge_base_id
  const algorithmsQuery = route.query.algorithms
  const paramsQuery = route.query.recommended_params

  if (typeof kbId === 'string' && kbId) {
    selectedDataset.value = kbId
  }

  if (typeof algorithmsQuery === 'string' && algorithmsQuery) {
    try {
      const parsedAlgorithms = JSON.parse(algorithmsQuery)
      if (Array.isArray(parsedAlgorithms) && parsedAlgorithms.length) {
        const nextSelected: string[] = []
        if (parsedAlgorithms.includes('kmeans') || parsedAlgorithms.includes('dbscan')) {
          nextSelected.push('clustering')
          clusteringModel.value = parsedAlgorithms.includes('dbscan') ? 'DBSCAN' : 'K-Means'
        }
        if (parsedAlgorithms.includes('sentiment')) {
          nextSelected.push('emotion')
        }
        if (parsedAlgorithms.includes('network')) {
          nextSelected.push('social')
        }
        if (parsedAlgorithms.includes('regression')) {
          nextSelected.push('regression')
        }
        if (nextSelected.length) {
          selectedAlgos.value = Array.from(new Set(nextSelected))
        }
      }
    } catch (error) {
      console.error('解析首页 Agent 传入的算法失败:', error)
    }
  }

  if (typeof paramsQuery === 'string' && paramsQuery) {
    try {
      const parsedParams = JSON.parse(paramsQuery)
      if (parsedParams?.kmeans?.k_value) {
        clusterCount.value = Number(parsedParams.kmeans.k_value)
      }
      if (parsedParams?.dbscan?.eps) {
        eps.value = Number(parsedParams.dbscan.eps)
      }
      if (parsedParams?.dbscan?.min_samples) {
        minSamples.value = Number(parsedParams.dbscan.min_samples)
      }
    } catch (error) {
      console.error('解析首页 Agent 传入的推荐参数失败:', error)
    }
  }
}

const selectAlgo = (id: string) => {
  const index = selectedAlgos.value.indexOf(id)
  if (index > -1) {
    // Already selected, deselect it
    // Optional: prevent deselecting if it's the last one, but let's allow empty for now
    if (selectedAlgos.value.length > 1) {
      selectedAlgos.value.splice(index, 1)
    } else {
      ElMessage.warning('至少需要选择一个分析算法')
    }
  } else {
    // Not selected, add it
    selectedAlgos.value.push(id)
  }
}

// Fetch knowledge bases on mount
onMounted(async () => {
  try {
    const res = await getKnowledgeBase()
    // Map to ensure uniform structure matching store logic
    const list = Array.isArray(res.data) ? res.data : []
    datasets.value = list.map((item: any) => ({
      // Use knowledge_base_id as id if id is missing, based on user feedback/context
      id: item.knowledge_base_id || item.id,
      name: item.name,
      // Keep original knowledge_base_id for API calls if needed explicitly
      knowledge_base_id: item.knowledge_base_id,
    }))

    if (datasets.value.length > 0) {
      // Optional: auto-select
    }
    applyAgentHandoffFromRoute()
  } catch (error) {
    console.error('Failed to fetch knowledge bases:', error)
  }
})

const startAnalysis = async () => {
  // Validate selection
  if (!selectedDataset.value) {
    ElMessage.warning('请先选择数据集')
    return
  }
  if (selectedAlgos.value.length === 0) {
    ElMessage.warning('请至少选择一个分析算法')
    return
  }

  isAnalyzing.value = true
  if (stopAnalysisTaskStream) {
    stopAnalysisTaskStream()
    stopAnalysisTaskStream = null
  }
  overviewData.value = null

  // 清空以往数据
  macroData.value = []
  barData.value = { categories: [], values: [] }
  wordCloudData.value = []
  hotTopicData.value = []
  sentimentTrendData.value = {}
  networkData.value = null
  selectedNetworkNode.value = null

  // 1. 如果只选择了一个算法，走原先独立的接口
  if (selectedAlgos.value.length === 1) {
    const singleAlgo = selectedAlgos.value[0]
    const knowledgeBaseId = parseInt(selectedDataset.value, 10)

    if (singleAlgo === 'clustering') {
      const payload: any = {
        knowledge_base_id: knowledgeBaseId,
        algorithm: clusteringModel.value === 'K-Means' ? 'kmeans' : 'dbscan',
      }

      if (clusteringModel.value === 'K-Means') {
        payload.k_value = clusterCount.value
        console.log('Starting streaming analysis for K-Means:', payload)
        startFakeProgress()
        let isFirstDataReceived = false

        await streamClusterAnalysis(
          payload,
          (data) => {
            console.log('【数据分析结果】K-Means流式进度数据:', data)
            const type = data.type || data.Type
            const updateData = () => {
              if (type === 'scatter_plot' || type === 'macro_view') {
                macroData.value = data.data
              } else if (type === 'bar_chart') {
                barData.value = data.data
              } else if (type === 'wordcloud') {
                wordCloudData.value = data.data
              } else if (type === 'content_view') {
                hotTopicData.value = data.data
              } else if (type === 'error') {
                // 后端流式响应中返回的错误事件
                console.error('K-Means stream error event:', data.message)
                resetFakeProgress()
                ElMessage.error(data.message || 'K-Means 分析失败')
                isAnalyzing.value = false
              } else if (type === 'complete') {
                const completeData = data.data || data
                if (completeData.overview) {
                  overviewData.value = completeData
                  if (completeData.task_id) currentAnalysisTaskId.value = completeData.task_id
                  if (completeData.analysis_result_preview_id) {
                    analysisPreviewId.value = completeData.analysis_result_preview_id
                  }
                }
              }
            }

            if (!isFirstDataReceived) {
              finishFakeProgress()
              isFirstDataReceived = true
              setTimeout(updateData, 600)
            } else {
              updateData()
            }
          },
          (error) => {
            resetFakeProgress()
            console.error('K-Means stream failure:', error)
            ElMessage.error('K-Means 分析请求失败/流式断开')
            isAnalyzing.value = false
          },
          () => {
            if (!isFirstDataReceived) finishFakeProgress()
            console.log('K-Means stream completed')
            ElMessage.success('K-Means 分析完成')
            isAnalyzing.value = false
          },
        )
      } else {
        // DBSCAN
        payload.eps = eps.value
        payload.min_samples = minSamples.value
        try {
          const res = await creatClusterAnalyse(payload)
          const resultData = res.data || res
          console.log('【数据分析结果】DBSCAN聚类分析:', resultData)

          if (resultData.macro_view_data || resultData.macro_view) {
            macroData.value = resultData.macro_view_data || resultData.macro_view
          } else if (Array.isArray(resultData)) {
            macroData.value = resultData
          }

          if (resultData.bar_data) barData.value = resultData.bar_data
          if (resultData.wordcloud_data) wordCloudData.value = resultData.wordcloud_data
          if (resultData.content_view_data) hotTopicData.value = resultData.content_view_data
          if (resultData.overview) {
            overviewData.value = resultData
            if (resultData.task_id) currentAnalysisTaskId.value = resultData.task_id
            if (resultData.analysis_result_preview_id) {
              analysisPreviewId.value = resultData.analysis_result_preview_id
            }
          }

          ElMessage.success('DBSCAN 分析完成')
        } catch (error) {
          console.error('DBSCAN analysis failed:', error)
          ElMessage.error('DBSCAN 分析请求失败')
        } finally {
          isAnalyzing.value = false
        }
      }
    } else if (singleAlgo === 'emotion') {
      loadingText.value = '正在连接情感分析计算服务...'
      startFakeProgress()
      streamSentimentAnalysis(
        knowledgeBaseId,
        (progressData) => {
          syncRealProgress(progressData, '情感分析中')
        },
        (completeData) => {
          finishFakeProgress()
          const payload = completeData.data || completeData
          console.log('【数据分析结果】情感分析完成:', payload)

          if (payload.sentiment_trend_data) {
            let parsedTrendData = payload.sentiment_trend_data
            if (typeof parsedTrendData === 'string') {
              try {
                parsedTrendData = JSON.parse(parsedTrendData)
              } catch (e) {
                console.error('Failed to parse trend data', e)
              }
            }
            sentimentTrendData.value = parsedTrendData
          } else {
            sentimentTrendData.value = { _temp: true }
          }

          if (payload.wordcloud_data) {
            let parsedWordcloudData = payload.wordcloud_data
            if (typeof parsedWordcloudData === 'string') {
              try {
                parsedWordcloudData = JSON.parse(parsedWordcloudData)
              } catch (e) {
                console.error('Failed to parse wordcloud data', e)
              }
            }
            wordCloudData.value = parsedWordcloudData
          }

          if (payload.overview) {
            overviewData.value = payload
            if (payload.task_id) currentAnalysisTaskId.value = payload.task_id
            if (payload.analysis_result_preview_id) {
              analysisPreviewId.value = payload.analysis_result_preview_id
            }
          }

          ElMessage.success('情感分析完成')
          isAnalyzing.value = false
        },
        (errorData) => {
          resetFakeProgress()
          console.error('Emotion analysis websocket failed:', errorData)
          ElMessage.error(errorData.message || '情感分析请求失败')
          isAnalyzing.value = false
        },
      )
    } else if (singleAlgo === 'social') {
      loadingText.value = '正在进行社会网络分析...'
      startFakeProgress()
      try {
        const res = await getAnlalyseNetwork(knowledgeBaseId)
        const resData = res.data || res
        console.log('【数据分析结果】社会网络分析:', resData)

        // Handle nested data structures if applicable from API response
        if (resData.nodes || resData.data?.nodes) {
          networkData.value = resData.data || resData

          const targetData = resData.data || resData
          if (targetData.overview) {
            overviewData.value = targetData
            if (targetData.task_id) currentAnalysisTaskId.value = targetData.task_id
            if (targetData.analysis_result_preview_id) {
              analysisPreviewId.value = targetData.analysis_result_preview_id
            }
          }

          ElMessage.success('社会网络分析完成')
        } else {
          ElMessage.info('未提取到社会网络图结数据')
        }
      } catch (error: any) {
        // Handle Axios interceptor erroneously rejecting successful requests because 'status: success' instead of 'code: 200'
        if (error && error.status === 'success' && (error.data || error.nodes)) {
          console.log('Intercepted erroneously rejected successful response:', error)
          const resData = error
          networkData.value = resData.data || resData
          ElMessage.success('社会网络分析完成')
          finishFakeProgress()
          return
        }

        console.error('Network analysis failed:', error)
        ElMessage.error('社会网络分析请求失败')
        resetFakeProgress()
      } finally {
        finishFakeProgress()
        isAnalyzing.value = false
      }
    } else {
      ElMessage.info('该单算法暂未接入接口')
      isAnalyzing.value = false
    }
    return // End of single-algorithm flow
  }

  // 2. 如果选择了多个算法，走综合分析与综述结果流
  let algosToRun: string[] = []
  const algorithmParams: Record<string, any> = {}
  const payload: any = {
    knowledge_base_id: parseInt(selectedDataset.value, 10),
    algorithm_params: algorithmParams,
  }

  // 映射选择的算法组合到后端要求的 "algorithms": ["kmeans", "sentiment"]
  if (selectedAlgos.value.includes('clustering')) {
    if (clusteringModel.value === 'K-Means') {
      algosToRun.push('kmeans')
      algorithmParams.kmeans = { k_value: clusterCount.value }
    } else {
      algosToRun.push('dbscan')
      algorithmParams.dbscan = {
        eps: eps.value,
        min_samples: minSamples.value,
      }
    }
  }
  if (selectedAlgos.value.includes('emotion')) {
    algosToRun.push('sentiment')
    algorithmParams.sentiment = {}
  }
  if (selectedAlgos.value.includes('regression')) {
    algosToRun.push('regression')
    algorithmParams.regression = {}
  }
  if (selectedAlgos.value.includes('social')) {
    algosToRun.push('network')
    algorithmParams.network = {}
  }

  payload.algorithms = algosToRun

  loadingText.value = '正在为您创建综合分析任务...'

  try {
    const res = await createMultipleClusterAnalysis(payload)
    const data = res.data || res
    console.log('【数据分析结果】综合分析任务创建:', data)

    // According to mock `{code: 200, data: {task_id: ...}}`
    const taskId = data.data ? data.data.task_id : data.task_id
    if (taskId) {
      loadingText.value = '任务已创建，等待流式分析...'

      startFakeProgress() // UX: Keep progress spinning

      // Helper function to extract and set chart data recursively
      const applyChartData = (source: any) => {
        if (!source) return
        if (source.scatter_plot_data) macroData.value = source.scatter_plot_data
        else if (source.macro_view_data) macroData.value = source.macro_view_data
        else if (source.macro_view) macroData.value = source.macro_view
        else if (Array.isArray(source) && source.length > 0 && source[0].cluster_id !== undefined)
          macroData.value = source

        if (source.bar_data) barData.value = source.bar_data

        if (source.wordcloud_data && wordCloudData.value.length === 0) {
          try {
            wordCloudData.value =
              typeof source.wordcloud_data === 'string'
                ? JSON.parse(source.wordcloud_data)
                : source.wordcloud_data
          } catch (e) {
            console.error('Failed parse wordcloud', e)
          }
        }
        if (source.content_view_data) hotTopicData.value = source.content_view_data

        if (source.sentiment_trend_data) {
          try {
            sentimentTrendData.value =
              typeof source.sentiment_trend_data === 'string'
                ? JSON.parse(source.sentiment_trend_data)
                : source.sentiment_trend_data
          } catch (e) {
            console.error('Failed parse trend', e)
          }
        }

        if (source.nodes && source.nodes.length > 0) {
          networkData.value = source
        } else if (source.data && source.data.nodes && source.data.nodes.length > 0) {
          networkData.value = source.data
        }

        // Deep extraction specifically matching the actual backend network response structure
        if (source.algorithm_results) {
          if (source.algorithm_results.kmeans) applyChartData(source.algorithm_results.kmeans)
          if (source.algorithm_results.dbscan) applyChartData(source.algorithm_results.dbscan)
          if (source.algorithm_results.sentiment) applyChartData(source.algorithm_results.sentiment)
          if (source.algorithm_results.network) applyChartData(source.algorithm_results.network)
        }
      }

      stopAnalysisTaskStream = streamAnalysisTask(
        taskId,
        async (progress) => {
          syncRealProgress(progress)

          if (progress.type === 'subtask_complete') {
            try {
              console.log(`【📥 收到 subtask_complete】准备提取分析进度 task_id: ${taskId}`)
              const res = await getAnalysisTaskResults(taskId)
              console.log('【数据分析结果】综合分析-分段算法图表数据:', res)

              const resData = res.data?.data || res.data || res
              if (resData) {
                // By passing resData, applyChartData will naturally look inside resData.algorithm_results
                // and pass down the specific algorithm nodes (e.g. kmeans, network) to itself recursively.
                applyChartData(resData)
              }
            } catch (e) {
              console.error('【❌ 获取分段结果失败】:', e)
            }
          }
        },
        async (completeData) => {
          stopAnalysisTaskStream = null
          finishFakeProgress()
          loadingText.value = '分析完成，正在生成 AI 综述...'

          // Attempt to grab any charts sent in complete data
          if (completeData && completeData.result) {
            applyChartData(completeData.result.kmeans || completeData.result.dbscan)
            applyChartData(completeData.result.sentiment)
            applyChartData(completeData.result.network)
            applyChartData(completeData.result)
          }

          try {
            console.log(`【🚀 请求开始】准备请求 AI 分析综述报告，参数：`, {
              task_id: taskId,
              llm_api_key: null,
            })
            // 最终获取 LLM 总结概览
            const overviewRes = await getAnalysisOverview({ task_id: taskId, llm_api_key: null })
            console.log(`【数据分析结果】AI分析综述返回:`, overviewRes)
            const overviewResData = overviewRes.data || overviewRes

            const analysisObj =
              overviewResData.llm_analysis || overviewResData.data?.llm_analysis || overviewResData
            overviewData.value = analysisObj

            // Deep search for analysis_result_preview_id to be extremely resilient
            const findAnalysisPreviewId = (obj: any): any => {
              if (!obj || typeof obj !== 'object') return null
              if (
                obj.analysis_result_preview_id !== undefined &&
                obj.analysis_result_preview_id !== null
              ) {
                return obj.analysis_result_preview_id
              }
              // If it has id and task_id inside the same block, it might be the right preview id, but riskier.
              // We'll prioritize exact match on 'analysis_result_preview_id'
              for (const key in obj) {
                const found = findAnalysisPreviewId(obj[key])
                if (found !== null) return found
              }
              return null
            }

            // First search the exact property name
            const exactId =
              findAnalysisPreviewId(overviewRes) || findAnalysisPreviewId(completeData)

            if (exactId !== null) {
              analysisPreviewId.value = exactId
            } else {
              // Fallback: If not found under exact name, try finding any top-level or data-level id
              analysisPreviewId.value =
                overviewResData.id || overviewResData.data?.id || analysisObj.id
            }

            // Set the real task UUID so the save endpoint gets the correct task_id
            currentAnalysisTaskId.value = taskId
            console.log(
              '【🔥 保存按钮状态】currentAnalysisTaskId:',
              currentAnalysisTaskId.value,
              'analysisPreviewId:',
              analysisPreviewId.value,
            )

            // Additionally check if charts came with overview
            applyChartData(overviewResData.data)
            applyChartData(overviewResData) // Handle axios intercepted unwrapped response
            applyChartData(overviewRes) // Handle raw response

            isAnalyzing.value = false
            ElMessage.success('综合分析与综述生成已完成')
          } catch (err) {
            console.error('【❌ 请求失败】获取 AI 概览报错:', err)
            ElMessage.error('综合分析完成，但获取分析综述失败，请检查控制台或等待时间是否过长')
            isAnalyzing.value = false
          }
        },
        (error) => {
          stopAnalysisTaskStream = null
          resetFakeProgress()
          console.error('Multiple Analysis stream error:', error)
          ElMessage.error('流式传输任务出错')
          isAnalyzing.value = false
        },
      )
    } else {
      ElMessage.error(data.message || '创建多维分析任务失败')
      isAnalyzing.value = false
    }
  } catch (error: any) {
    console.error('Create analysis task error:', error, error.response?.data)

    // Check if it's a 422 validation error
    let errorMsg = '多维分析任务请求异常'
    if (error.response?.status === 422 && error.response.data?.detail) {
      const detail = error.response.data.detail
      // Extract first validation error if it's an array
      const detailStr = Array.isArray(detail) ? JSON.stringify(detail[0]) : JSON.stringify(detail)
      errorMsg = `参数验证失败 (422): ${detailStr}`
    } else if (error.response?.data?.message) {
      errorMsg = error.response.data.message
    }

    ElMessage.error(errorMsg)
    isAnalyzing.value = false
  }
}
</script>

<style scoped>
/* Main Layout */
.common-layout,
.main-container {
  height: 100vh; /* Restore viewport height */
  width: 100vw;
  overflow: hidden;
  background: linear-gradient(135deg, #e0f2fe 0%, #f0f9ff 100%); /* Light blue gradient bg */
  display: flex;
  flex-direction: column;
}

.el-header {
  padding: 0;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
  z-index: 10;
  background: rgba(255, 255, 255, 0.9);
  flex-shrink: 0;
}

.content-container {
  padding: 20px;
  display: flex;
  gap: 20px;
  flex: 1; /* Take remaining space */
  overflow: hidden; /* Prevent outer scroll */
  min-height: 0; /* Critical for nested flex scrolling */
  height: auto; /* Remove calc height */
}

/* Glassmorphism Panels */
.glass-effect {
  background: rgba(255, 255, 255, 0.65);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-radius: 16px;
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: 0 8px 32px rgba(31, 38, 135, 0.07);
}

.left-panel {
  padding-bottom: 50px;
}

.sidebar {
  width: 320px;
  display: flex;
  flex-direction: column;
  padding: 20px;
  overflow-y: auto;
  flex-shrink: 0;
  height: 100%; /* Fill container */
}

.center-panel {
  flex: 1;
  display: flex;
  flex-direction: column;
  padding: 20px;
  overflow: hidden;
  position: relative;
}

/* Typography */
.panel-title {
  font-size: 1.25rem;
  font-weight: 600;
  color: #333;
  margin-bottom: 20px;
}

.panel-title-large {
  font-size: 1.5rem;
  font-weight: 700;
  color: #222;
  margin: 0;
  line-height: 1.2;
}

.section-title {
  font-size: 0.9rem;
  font-weight: 600;
  color: #409eff;
  margin-bottom: 10px;
}

.panel-header {
  font-weight: 600;
  color: #333;
  margin-bottom: 15px;
}

/* Left Panel Components */
.dataset-select {
  width: 100%;
  margin-bottom: 20px;
}

/* Algorithm Cards */
.algorithm-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.algo-card {
  background: white;
  border-radius: 12px;
  padding: 12px;
  cursor: pointer;
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.02);
}

.algo-card .algo-header {
  display: flex;
  align-items: center;
}

.algo-card .algo-icon-wrapper {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: #409eff; /* Default Blue */
  display: flex;
  align-items: center;
  justify-content: center;
  margin-right: 12px;
  flex-shrink: 0;
}

.algo-card .algo-info {
  flex: 1;
}

.algo-card .algo-name {
  font-size: 1rem;
  font-weight: 600;
  color: #333;
  margin-bottom: 2px;
}

.algo-card .algo-desc {
  font-size: 0.75rem;
  color: #909399;
  line-height: 1.2;
}

.algo-card .algo-check {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: #409eff;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-left: 8px;
}

/* Embedded Settings */
.algo-settings-embedded {
  margin-top: 12px;
  cursor: default; /* Don't trigger card select on settings click */
}

.setting-divider {
  height: 1px;
  background: #eee;
  margin: 0 4px 12px 4px;
}

.setting-row {
  margin-bottom: 12px;
}

.label-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}

.setting-label {
  font-size: 0.85rem;
  color: #909399; /* Light gray label */
}

.value-tag {
  font-size: 0.8rem;
  color: #409eff;
  font-weight: 600;
}

/* Customizing Radio Group to look like design */
:deep(.custom-radio-group .el-radio-button__inner) {
  border: none;
  background: #f0f2f5;
  color: #606266;
  border-radius: 4px;
  margin-right: 8px;
  padding: 6px 12px;
  font-size: 0.9rem;
  box-shadow: none !important;
}

:deep(.custom-radio-group .el-radio-button:last-child .el-radio-button__inner) {
  margin-right: 0;
  border-radius: 4px; /* Ensure last one has radius too */
}

:deep(.custom-radio-group .el-radio-button__original-radio:checked + .el-radio-button__inner) {
  background: #e6e8eb; /* Selected slightly darker gray/white? Or matching image white with text? */
  background: #fff;
  color: #303133;
  font-weight: bold;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1) !important;
}
/* Revert standard active blue for now to match cleaner look if needed, or stick to EL style but tweaked */

.slider-container {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.slider-hint {
  font-size: 0.7rem;
  color: #c0c4cc;
  min-width: 24px;
}

.custom-slider {
  flex: 1;
  margin: 0 8px;
}

/* Update slider symbols */
:deep(.el-slider__button) {
  border-color: #409eff;
  background-color: #409eff; /* Solid blue dot */
}

:deep(.el-slider__bar) {
  background-color: #dcdfe6; /* Grey bar */
}

.setting-row span {
  display: block;
  font-size: 0.85rem;
  color: #606266;
  margin-bottom: 5px;
}

.action-area {
  margin-top: auto;
  padding-top: 20px;
  text-align: center;
}

.start-btn {
  width: 100%;
  height: 44px;
  font-size: 1rem;
  font-weight: 600;
  background: linear-gradient(90deg, #409eff 0%, #3a8ee6 100%);
  border: none;
}

.start-btn:hover {
  opacity: 0.9;
  transform: scale(1.02);
}

/* Visualization & Summary Placeholders */
.visualization-content {
  flex: 1;
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 0;
}

.summary-content {
  flex: 1;
  overflow-y: auto;
  padding: 15px 20px;
  display: block;
}

.overview-box {
  width: 100%;
}

.overview-title {
  font-size: 17px;
  font-weight: bold;
  margin-top: 15px;
  margin-bottom: 10px;
  color: #000 !important;
  text-align: left !important;
}

.overview-text {
  font-size: 15px;
  color: #000 !important;
  line-height: 1.8;
  margin-bottom: 20px;
  text-align: justify !important;
}

.empty-state {
  text-align: center;
}

.duck-img {
  width: 150px;
  height: auto;
  margin-bottom: 20px;
}

.empty-text {
  font-size: 1.1rem;
  color: #606266;
  font-weight: 500;
}

/* Animations */
@keyframes float {
  0% {
    transform: translateY(0px);
  }
  50% {
    transform: translateY(-10px);
  }
  100% {
    transform: translateY(0px);
  }
}

.floating {
  animation: float 3s ease-in-out infinite;
}

.floating-delayed {
  animation: float 3.5s ease-in-out infinite 0.5s;
}

.fade-in {
  animation: fadeIn 0.4s ease-out;
}

@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(5px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(5px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* Main Layout for Center Panel */
.main-panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 15px;
}

.running-progress-bar {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 10px 12px;
  margin-bottom: 14px;
  background: rgba(255, 255, 255, 0.72);
  border: 1px solid rgba(64, 158, 255, 0.18);
  border-radius: 8px;
}

.running-progress-text {
  min-width: 0;
  flex: 1;
}

.running-progress-title {
  font-size: 0.92rem;
  font-weight: 700;
  color: #303133;
  margin-bottom: 4px;
}

.running-progress-message {
  font-size: 0.82rem;
  color: #606266;
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.panel-title-large {
  font-size: 1.5rem;
  font-weight: 600;
  color: #333;
}

.algo-tags-row {
  display: flex;
  gap: 20px;
  margin-bottom: 20px;
  padding-bottom: 10px;
}

/* Carousel Styles */
.carousel-container {
  position: relative;
  display: flex;
  flex-direction: column;
}

.carousel-content {
  flex: 1;
  position: relative;
  overflow: hidden;
}

.carousel-controls {
  position: absolute;
  top: 50%;
  left: 0;
  right: 0;
  transform: translateY(-50%);
  display: flex;
  justify-content: space-between;
  padding: 0 10px;
  pointer-events: none; /* Let clicks pass through except on buttons */
}

.nav-btn {
  pointer-events: auto;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.8);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: #409eff;
  transition: all 0.3s;
}

.nav-btn:hover {
  background: #409eff;
  color: white;
}

.carousel-indicators {
  display: flex;
  justify-content: center;
  gap: 8px;
  margin-top: 10px;
}

.indicator-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #dcdfe6;
  cursor: pointer;
  transition: all 0.3s;
}

.indicator-dot.active {
  background: #409eff;
  width: 12px; /* Slight scale up */
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

.algo-tag {
  font-size: 0.9rem;
  color: #606266;
  cursor: pointer;
  font-weight: 500;
}

.algo-tag.active {
  color: #409eff;
  font-weight: 600;
}

.viz-main-area {
  display: flex;
  gap: 20px;
  flex: 1; /* Changed from height: 100% to flex: 1 to fill remaining space */
  width: 100%;
  overflow: hidden;
  min-height: 0; /* Important for flex child scrolling */
}

.viz-column {
  display: flex;
  flex-direction: column;
  min-width: 0; /* Prevent flex overflow */
}

/* Macro Column (Chart) - Takes more space */
.macro-column {
  flex: 2; /* 2/3 space */
}

/* Micro Column (List) - Takes less space */
.micro-column {
  flex: 1; /* 1/3 space */
  display: flex;
  flex-direction: column;
}

.macro-column.full-width {
  flex: 1; /* Take all space if micro column is hidden */
}

/* Headers */
.col-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
  height: 30px; /* Fixed height for alignment */
}

.header-title {
  font-size: 1rem;
  font-weight: bold;
  color: #333;
}

.header-stats {
  font-size: 0.85rem;
  color: #666;
}

/* Chart Wrapper */
.chart-wrapper {
  flex: 1;
  width: 100%; /* Ensure width is explicitly set */
  border: 2px solid #409eff;
  background-color: #fff;
  border-radius: 4px;
  position: relative;
  overflow: hidden;
  display: flex;
  justify-content: center;
  align-items: center;
}

.carousel-container {
  display: flex;
  flex-direction: column;
}

.carousel-content {
  flex: 1;
  width: 100%;
  height: 100%;
  display: flex;
  justify-content: center;
  align-items: center;
  position: relative;
}

/* Ensure transition elements also take full width */
.carousel-content :deep(div) {
  width: 100%;
  height: 100%;
}

/* Chart container override */

/* List Wrapper */
.list-wrapper {
  flex: 1;
  background: white; /* Or transparent depending on design */
  border-radius: 8px;
  padding: 10px;
  overflow-y: hidden; /* Manage scroll inside component */
  display: flex;
  flex-direction: column;
  /* Optional: Border similar to chart? Design shows simple cards list */
}

.list-wrapper :deep(.hot-topic-list) {
  padding-right: 5px;
}

/* Empty State Helpers */
.empty-state {
  text-align: center;
  width: 100%;
}

.empty-state-small {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 100%;
  color: #999;
}

.global-empty-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  height: 100%;
  min-height: 400px; /* Ensure visible height */
}
</style>
