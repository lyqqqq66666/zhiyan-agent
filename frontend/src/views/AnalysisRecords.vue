<template>
  <div class="common-layout">
    <el-container class="main-container">
      <el-header class="el-header">
        <HeaderBar />
      </el-header>

      <el-main class="content-container">
        <!-- Breadcrumb / Back Navigation -->
        <div class="nav-header">
          <div class="nav-left">
            <el-button @click="handleBack" :icon="ArrowLeft" plain class="back-btn">
              {{ selectedRecord ? '返回列表' : '返回个人中心' }}
            </el-button>
            <h2 class="page-title">{{ selectedRecord ? selectedRecord.title : '分析结果记录' }}</h2>
          </div>
          <div class="nav-right" v-if="selectedRecord">
            <el-button 
              type="danger" 
              plain 
              :icon="Delete" 
              @click="handleDeleteRecord(selectedRecord)"
            >删除本条记录</el-button>
          </div>
        </div>

        <!-- List View -->
        <div v-if="!selectedRecord" class="records-list-container glass-effect fade-in">
          <div v-if="loading" class="loading-state">
            <el-skeleton :rows="5" animated />
          </div>
          <div v-else-if="visualizations.length === 0" class="empty-state">
            <img src="@/assets/duck.jpg" alt="Empty" class="duck-img floating" />
            <p class="empty-text">该知识库下暂无分析记录</p>
          </div>
          <div v-else class="records-grid">
            <el-card
              v-for="record in visualizations"
              :key="record.visualization_id"
              class="record-card"
              @click="selectRecord(record)"
            >
              <div class="record-card-content">
                <div class="record-info">
                  <h3 class="record-title">{{ record.title || '未命名分析' }}</h3>
                  <div class="record-meta">
                    <el-tag size="small" effect="plain" class="algo-tag">
                      {{ getAlgoName(record.algorithm) }}
                    </el-tag>
                    <el-tag v-if="record.area" size="small" type="success" effect="plain" class="area-tag">
                      {{ record.area }}
                    </el-tag>
                    <span class="time-tag">{{ formatDate(record.created_at) }}</span>
                  </div>
                </div>
                <div class="record-action">
                  <el-button 
                    link 
                    type="danger" 
                    :icon="Delete" 
                    class="delete-icon-btn"
                    @click.stop="handleDeleteRecord(record, $event)"
                  ></el-button>
                  <el-icon class="arrow-icon"><ArrowRight /></el-icon>
                </div>
              </div>
            </el-card>
          </div>
          
          <div class="pagination-wrapper" v-if="total > 0">
            <el-pagination
              v-model:current-page="currentPage"
              :page-size="pageSize"
              layout="prev, pager, next"
              :total="total"
              @current-change="fetchRecords"
            />
          </div>
        </div>

        <!-- Detail View (Reusing components from Analyse.vue) -->
        <div v-else class="record-detail-container fade-in">
          <div class="detail-layout">
            <!-- Left: Charts -->
            <div class="sidebar left-panel glass-effect detail-viz-panel">
              <div class="panel-header-row">
                <h3 class="panel-title-large">可视化结果</h3>
                <div v-if="clusterStats && activeCharts[currentChartIndex]?.isScatter" class="header-stats">
                  总文章:{{ clusterStats.totalArticles }} | 聚类数:{{ clusterStats.clusterCount }}
                </div>
              </div>

              <div class="viz-main-area">
                <div class="viz-column macro-column" :class="{ 'full-width': hotTopicData.length === 0 }">
                  <div class="col-header">
                    <div class="header-title">
                      {{ activeCharts[currentChartIndex]?.title || '图表展示' }}
                    </div>
                  </div>

                  <!-- Charts Carousel -->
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

                  <div v-else-if="activeCharts.length === 1" class="chart-wrapper">
                    <component
                      :is="activeCharts[0].component"
                      :data="activeCharts[0].data"
                      @node-click="handleNodeClick"
                    />
                  </div>
                  
                  <div v-else class="global-empty-state">
                    <p class="empty-text">该存档无图表数据</p>
                  </div>
                </div>

                <!-- Hot Topics Column -->
                <div class="viz-column micro-column" v-if="hotTopicData.length > 0">
                  <div class="col-header">
                    <div class="header-title">内容视图:热点排行榜</div>
                  </div>
                  <div class="list-wrapper">
                    <HotTopicList :data="hotTopicData" />
                  </div>
                </div>
              </div>
            </div>

            <!-- Right: Summary -->
            <div class="sidebar right-panel glass-effect detail-summary-panel">
              <div class="panel-header">
                <h3 class="panel-title-large">分析概览</h3>
              </div>
              <div class="summary-content">
                <div v-if="overviewData" class="overview-box fade-in">
                  <h4 class="overview-title">核心摘要</h4>
                  <p class="overview-text">{{ overviewData.overview || overviewData.summary || '暂无摘要' }}</p>

                  <h4 class="overview-title" v-if="overviewData.key_findings">核心结论</h4>
                  <p class="overview-text" v-if="overviewData.key_findings">{{ overviewData.key_findings }}</p>

                  <h4 class="overview-title" v-if="overviewData.algorithm_insights">算法洞察</h4>
                  <p class="overview-text" v-if="overviewData.algorithm_insights">{{ overviewData.algorithm_insights }}</p>

                  <h4 class="overview-title" v-if="overviewData.academic_value">学术价值</h4>
                  <p class="overview-text" v-if="overviewData.academic_value">{{ overviewData.academic_value }}</p>
                </div>
                <div v-else class="empty-state">
                  <p class="empty-text">暂无分析综述内容</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </el-main>
    </el-container>

    <!-- Node Detail Dialog (Simplified) -->
    <el-dialog v-model="nodeDialogVisible" title="知识节点详情" width="600px" append-to-body>
      <div v-if="selectedNetworkNode" class="node-detail-content">
        <h3 class="node-word">{{ selectedNetworkNode.id }}</h3>
        <el-row :gutter="20" style="margin: 20px 0">
          <el-col :span="12">
            <div class="stat-item">
              <div class="stat-label">重要度 (PageRank)</div>
              <div class="stat-value">{{ selectedNetworkNode.meta?.pagerank?.toFixed(4) || 'N/A' }}</div>
            </div>
          </el-col>
          <el-col :span="12">
            <div class="stat-item">
              <div class="stat-label">关联文章数</div>
              <div class="stat-value">{{ selectedNetworkNode.meta?.article_count || 0 }} 篇</div>
            </div>
          </el-col>
        </el-row>
        <div class="node-desc" v-if="selectedNetworkNode.meta?.community_topic">
          所属话题：{{ selectedNetworkNode.meta?.community_topic }}
        </div>
      </div>
      <template #footer>
        <el-button @click="nodeDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getPersonalVisualizationList, deletePersonalVisualizationHistory } from '@/api/analyse'
import HeaderBar from '@/components/HeaderBar.vue'
import ScatterChart from '@/components/ScatterChart.vue'
import ClusterBarChart from '@/components/Visualizations/ClusterBarChart.vue'
import ClusterWordCloud from '@/components/Visualizations/ClusterWordCloud.vue'
import HotTopicList from '@/components/Visualizations/HotTopicList.vue'
import SentimentTrendChart from '@/components/Visualizations/SentimentTrendChart.vue'
import SocialNetworkChart from '@/components/Visualizations/SocialNetworkChart.vue'
import { ArrowLeft, ArrowRight, Delete } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import 'element-plus/es/components/message-box/style/index'
import 'element-plus/es/components/message/style/index'

const route = useRoute()
const router = useRouter()
const kbId = computed(() => route.params.kbId as string)

// State
const loading = ref(false)
const visualizations = ref<any[]>([])
const selectedRecord = ref<any>(null)
const currentPage = ref(1)
const pageSize = ref(12)
const total = ref(0)

// Detail Page State (refs to match Analyse.vue)
const microData = ref<any[]>([])
const macroData = ref<any[]>([])
const barData = ref<any>({ categories: [], values: [] })
const wordCloudData = ref<any[]>([])
const hotTopicData = ref<any[]>([])
const sentimentTrendData = ref<any>({})
const networkData = ref<any>(null)
const overviewData = ref<any>(null)
const currentChartIndex = ref(0)
const nodeDialogVisible = ref(false)
const selectedNetworkNode = ref<any>(null)

// Computed for Details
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
  if (sentimentTrendData.value && Object.keys(sentimentTrendData.value).length > 0 && !sentimentTrendData.value._temp) {
    charts.push({
      component: SentimentTrendChart,
      title: '情感演变堆叠面积图',
      data: sentimentTrendData.value,
    })
  }
  if (networkData.value && networkData.value.nodes && networkData.value.nodes.length > 0) {
    charts.push({
      component: SocialNetworkChart,
      title: '宏观视图:社会网络结构',
      data: networkData.value,
    })
  }
  return charts
})

const clusterStats = computed(() => {
  if (!macroData.value || macroData.value.length === 0) return null
  const uniqueClusters = new Set(
    macroData.value
      .filter((item: any) => String(item.cluster_id) !== '-1' && String(item.cluster_id) !== '-2')
      .map((item: any) => String(item.cluster_id)),
  )
  return {
    totalArticles: macroData.value.length,
    clusterCount: uniqueClusters.size,
  }
})

// Methods
const fetchRecords = async () => {
  loading.value = true
  try {
    const res = await getPersonalVisualizationList(kbId.value)
    console.log('Fetched visualization list:', res)
    const data = res.data || res
    visualizations.value = data.visualizations || []
    total.value = data.total || visualizations.value.length
  } catch (error) {
    console.error('Failed to fetch records:', error)
    ElMessage.error('获取归档记录失败')
  } finally {
    loading.value = false
  }
}

const handleDeleteRecord = (record: any, event?: Event) => {
  if (event) {
    event.stopPropagation()
  }
  
  ElMessageBox.confirm(
    `确定要删除分析记录 "${record.title || '未命名分析'}" 吗？`,
    '提示',
    {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
      center: true,
    }
  ).then(async () => {
    try {
      const res = await deletePersonalVisualizationHistory(record.visualization_id)
      if (res.code === 200 || res.success) {
        ElMessage.success('删除成功')
        if (selectedRecord.value && selectedRecord.value.visualization_id === record.visualization_id) {
          selectedRecord.value = null
        }
        fetchRecords()
      } else {
        ElMessage.error(res.message || '删除失败')
      }
    } catch (error) {
      console.error('Delete error:', error)
      ElMessage.error('删除操作失败')
    }
  }).catch(() => {})
}

const selectRecord = (record: any) => {
  resetData()
  selectedRecord.value = record
  applyChartData(record.chart_data)
  overviewData.value = record.llm_analysis
  currentChartIndex.value = 0
}

const applyChartData = (source: any) => {
  if (!source) return
  
  // Scatter / Macro
  if (source.scatter_plot_data) macroData.value = source.scatter_plot_data
  else if (source.macro_view_data) macroData.value = source.macro_view_data
  else if (source.macro_view) macroData.value = source.macro_view
  
  // Bar Chart
  if (source.bar_chart_data) barData.value = source.bar_chart_data
  else if (source.bar_data) barData.value = source.bar_data
  
  // Wordcloud
  if (source.wordcloud_data) {
    wordCloudData.value = typeof source.wordcloud_data === 'string' 
      ? JSON.parse(source.wordcloud_data) 
      : source.wordcloud_data
  }
  
  // Hot Topics (Content View)
  // Map clusters_data to HotTopicList format if content_view_data missing
  if (source.content_view_data) {
    hotTopicData.value = source.content_view_data
  } else if (source.clusters_data) {
    hotTopicData.value = source.clusters_data.map((c: any) => ({
      cluster_id: c.cluster_id,
      article_count: c.article_count,
      heat_score: c.article_count, // Use count as proxy
      keywords: c.keywords.map((k: any) => typeof k === 'string' ? k : k.name),
      representative_title: c.representatives?.[0]?.title || '无核心摘要'
    }))
  }
  
  // Sentiment
  if (source.sentiment_trend_data) {
    sentimentTrendData.value = typeof source.sentiment_trend_data === 'string'
      ? JSON.parse(source.sentiment_trend_data)
      : source.sentiment_trend_data
  }
  
  // Network
  if (source.nodes || (source.algorithm === 'network' && source.chart_data?.nodes)) {
    networkData.value = source.nodes ? source : source.chart_data
  } else if (source.network_data) {
    networkData.value = source.network_data
  }
}

const resetData = () => {
  macroData.value = []
  barData.value = { categories: [], values: [] }
  wordCloudData.value = []
  hotTopicData.value = []
  sentimentTrendData.value = {}
  networkData.value = null
  overviewData.value = null
}

const handleBack = () => {
  if (selectedRecord.value) {
    selectedRecord.value = null
  } else {
    router.push('/personalcenter')
  }
}

const nextChart = () => {
  if (activeCharts.value.length === 0) return
  currentChartIndex.value = (currentChartIndex.value + 1) % activeCharts.value.length
}

const prevChart = () => {
  if (activeCharts.value.length === 0) return
  currentChartIndex.value = (currentChartIndex.value - 1 + activeCharts.value.length) % activeCharts.value.length
}

const handleNodeClick = (node: any) => {
  selectedNetworkNode.value = node
  nodeDialogVisible.value = true
}

const getAlgoName = (algo: string) => {
  const map: Record<string, string> = {
    kmeans: 'K-Means 聚类',
    dbscan: 'DBSCAN 聚类',
    sentiment: '情感分析',
    network: '社会网络分析',
    regression: '回归分析',
  }
  return map[algo] || algo
}

const formatDate = (dateStr: string) => {
  if (!dateStr) return ''
  const d = new Date(dateStr)
  return d.toLocaleString()
}

onMounted(() => {
  fetchRecords()
})
</script>

<style scoped>
.common-layout {
  height: 100vh;
  background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
  display: flex;
  flex-direction: column;
}

.main-container {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.el-header {
  height: 60px;
  padding: 0;
  z-index: 100;
}

.content-container {
  flex: 1;
  padding: 24px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
}

.nav-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 24px;
}

.nav-left {
  display: flex;
  align-items: center;
  gap: 20px;
}

.page-title {
  margin: 0;
  font-size: 1.8rem;
  color: #2c3e50;
  font-weight: 700;
}

.glass-effect {
  background: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(10px);
  border-radius: 16px;
  border: 1px solid rgba(255, 255, 255, 0.3);
  box-shadow: 0 8px 32px rgba(31, 38, 135, 0.1);
}

.records-list-container {
  padding: 30px;
  min-height: 400px;
}

.records-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 20px;
}

.record-card {
  cursor: pointer;
  transition: all 0.3s ease;
  border-radius: 12px;
  border: none;
}

.record-card:hover {
  transform: translateY(-5px);
  box-shadow: 0 8px 20px rgba(64, 158, 255, 0.2);
}

.record-card-content {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.record-title {
  margin: 0 0 10px 0;
  font-size: 1.1rem;
  color: #303133;
}

.record-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.record-action {
  display: flex;
  align-items: center;
  gap: 8px;
}

.delete-icon-btn {
  font-size: 1.2rem;
  padding: 4px;
  opacity: 0;
  transition: all 0.3s;
}

.record-card:hover .delete-icon-btn {
  opacity: 1;
}

.arrow-icon {
  font-size: 1.1rem;
  color: #909399;
}

.time-tag {
  font-size: 0.8rem;
  color: #909399;
}

.pagination-wrapper {
  margin-top: 30px;
  display: flex;
  justify-content: center;
}

/* Detail View Layout (Shared with Analyse.vue) */
.record-detail-container {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.detail-layout {
  display: grid;
  grid-template-columns: 2fr 1fr;
  gap: 20px;
  height: calc(100vh - 200px);
  min-height: 600px;
}

.sidebar {
  display: flex;
  flex-direction: column;
  padding: 20px;
  overflow: hidden;
}

.detail-viz-panel {
  flex: 2;
}

.detail-summary-panel {
  flex: 1;
}

.panel-header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.panel-title-large {
  font-size: 1.3rem;
  font-weight: 600;
  color: #333;
  margin: 0;
}

.header-stats {
  font-size: 0.9rem;
  color: #666;
}

.viz-main-area {
  display: flex;
  gap: 20px;
  flex: 1;
  overflow: hidden;
}

.viz-column {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.macro-column {
  flex: 2;
}

.micro-column {
  flex: 1;
}

.full-width {
  flex: 1;
}

.col-header {
  height: 30px;
  margin-bottom: 10px;
}

.header-title {
  font-size: 0.95rem;
  font-weight: 600;
  color: #666;
}

.chart-wrapper {
  flex: 1;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  position: relative;
  overflow: hidden;
}

.carousel-container {
  position: relative;
}

.carousel-content {
  flex: 1;
  width: 100%;
}

.carousel-controls {
  position: absolute;
  top: 50%;
  left: 10px;
  right: 10px;
  transform: translateY(-50%);
  display: flex;
  justify-content: space-between;
  pointer-events: none;
}

.nav-btn {
  pointer-events: auto;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.9);
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: #409eff;
}

.carousel-indicators {
  display: flex;
  justify-content: center;
  gap: 6px;
  margin-top: 10px;
}

.indicator-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #dcdfe6;
  cursor: pointer;
}

.indicator-dot.active {
  background: #409eff;
  width: 10px;
}

.list-wrapper {
  flex: 1;
  background: #fff;
  border-radius: 8px;
  padding: 10px;
  overflow-y: hidden;
}

.summary-content {
  flex: 1;
  overflow-y: auto;
  padding-right: 10px;
}

.overview-title {
  font-size: 1.1rem;
  font-weight: 700;
  color: #2c3e50;
  margin: 20px 0 10px 0;
  padding-left: 10px;
  border-left: 4px solid #409eff;
}

.overview-text {
  font-size: 0.95rem;
  line-height: 1.7;
  color: #4a5568;
  text-align: justify;
  margin-bottom: 20px;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: #909399;
}

.duck-img {
  width: 120px;
  margin-bottom: 20px;
}

.node-word {
  font-size: 2rem;
  color: #409eff;
  text-align: center;
}

.stat-item {
  text-align: center;
  background: #f8fafc;
  padding: 15px;
  border-radius: 8px;
}

.stat-label {
  font-size: 0.8rem;
  color: #64748b;
  margin-bottom: 5px;
}

.stat-value {
  font-size: 1.2rem;
  font-weight: 700;
  color: #1e293b;
}

.node-desc {
  margin-top: 20px;
  font-size: 1rem;
  color: #475569;
  text-align: center;
}

.fade-in { animation: fadeIn 0.5s ease-out; }
@keyframes fadeIn { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }

.fade-enter-active, .fade-leave-active { transition: opacity 0.3s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>

<style>
/* Global styles for the confirmation dialog (rendered outside scoped component) */
.el-message-box {
  border-radius: 12px !important;
  padding: 20px !important;
  background-color: #ffffff !important;
  border: 1px solid #ebeef5 !important;
}

.el-message-box__title {
  color: #303133 !important;
  font-weight: 600 !important;
}

.el-message-box__content {
  color: #606266 !important;
  font-size: 15px !important;
  padding: 20px 0 !important;
}

.el-message-box__btns .el-button--primary {
  background-color: #409eff !important;
  border-color: #409eff !important;
}
</style>
