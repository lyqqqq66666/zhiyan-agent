<template>
  <div class="monitor-shell">
    <section class="monitor-hero">
      <div>
        <p class="hero-label">Hermes Agent Ops</p>
        <h2>爬虫智能体监控</h2>
        <p class="hero-desc">
          查看最近阶段的调用规模、成功率、活跃用户、热门检索主题与实时调用日志，帮助管理员快速判断 Hermes 搜索服务的运行状态。
        </p>
      </div>
      <div class="hero-actions">
        <el-segmented v-model="days" :options="dayOptions" @change="handleRangeChange" />
        <el-button :loading="loading" @click="refreshAll">刷新数据</el-button>
      </div>
    </section>

    <section class="metrics-grid">
      <div v-for="metric in metricCards" :key="metric.label" class="metric-panel">
        <div class="metric-label">{{ metric.label }}</div>
        <div class="metric-value" :class="metric.tone">{{ metric.value }}</div>
        <div class="metric-note">{{ metric.note }}</div>
      </div>
    </section>

    <el-alert
      v-if="errorMessage"
      :closable="false"
      show-icon
      type="warning"
      class="status-alert"
      :title="errorMessage"
    />

    <el-row :gutter="20" class="content-grid">
      <el-col :xs="24" :xl="14">
        <section class="monitor-panel chart-panel">
          <div class="panel-head">
            <div>
              <h3>调用趋势</h3>
              <p>按天观察总调用量与成功调用量，快速识别波峰与异常回落。</p>
            </div>
            <el-tag effect="plain" type="info">近 {{ days }} 天</el-tag>
          </div>
          <div ref="trendChartRef" class="chart-canvas"></div>
        </section>
      </el-col>

      <el-col :xs="24" :md="12" :xl="10">
        <section class="monitor-panel pie-panel">
          <div class="panel-head">
            <div>
              <h3>执行成功率</h3>
              <p>根据当前时间范围内的调用统计，展示成功与失败的占比。</p>
            </div>
          </div>
          <div ref="successChartRef" class="chart-canvas chart-canvas--compact"></div>
        </section>
      </el-col>

      <el-col :xs="24" :lg="12">
        <section class="monitor-panel query-panel">
          <div class="panel-head">
            <div>
              <h3>热门查询主题</h3>
              <p>基于最近日志聚合出的高频检索内容，便于判断当前热门研究方向。</p>
            </div>
          </div>
          <div v-if="topQueries.length" class="query-ranking">
            <div v-for="(query, index) in topQueries" :key="`${query.keyword}-${index}`" class="query-pill">
              <div class="query-rank">TOP {{ index + 1 }}</div>
              <div class="query-text">{{ query.keyword }}</div>
              <div class="query-count">{{ query.count }} 次</div>
            </div>
          </div>
          <el-empty v-else description="暂无查询主题数据" />
        </section>
      </el-col>

      <el-col :xs="24" :lg="12">
        <section class="monitor-panel summary-panel">
          <div class="panel-head">
            <div>
              <h3>运行概览</h3>
              <p>从近 {{ days }} 天数据快速判断健康度与使用强度。</p>
            </div>
          </div>
          <div class="summary-list">
            <div class="summary-item">
              <span>成功调用</span>
              <strong>{{ successCalls }}</strong>
            </div>
            <div class="summary-item">
              <span>失败调用</span>
              <strong>{{ failedCalls }}</strong>
            </div>
            <div class="summary-item">
              <span>峰值日期</span>
              <strong>{{ peakDayLabel }}</strong>
            </div>
            <div class="summary-item">
              <span>最近查询数</span>
              <strong>{{ stats.recent_queries.length }}</strong>
            </div>
          </div>
        </section>
      </el-col>
    </el-row>

    <section class="monitor-panel logs-panel">
      <div class="panel-head">
        <div>
          <h3>最近调用日志</h3>
          <p>查看检索内容、执行状态、返回文章数与执行耗时，便于追踪异常请求。</p>
        </div>
        <el-tag effect="plain" type="success">实时接口</el-tag>
      </div>

      <el-table v-loading="loading" :data="logs" stripe class="logs-table">
        <el-table-column prop="query" label="查询内容" min-width="320" show-overflow-tooltip />
        <el-table-column prop="user_id" label="用户ID" width="92" />
        <el-table-column label="状态" width="92">
          <template #default="{ row }">
            <el-tag :type="row.success ? 'success' : 'danger'" size="small">
              {{ row.success ? '成功' : '失败' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="article_count" label="文章数" width="92" />
        <el-table-column label="耗时" width="116">
          <template #default="{ row }">
            {{ formatDuration(row.duration_ms) }}
          </template>
        </el-table-column>
        <el-table-column label="时间" min-width="180">
          <template #default="{ row }">
            {{ formatDateTime(row.created_at) }}
          </template>
        </el-table-column>
      </el-table>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import echarts from '@/utils/echarts'
import { getHermesLogs, getHermesStats } from '@/api/SecondApi/admin'

interface HermesTrendItem {
  date: string
  count: number
  success: number
}

interface HermesStats {
  total_calls: number
  success_rate: number
  active_users: number
  avg_daily_calls: number
  daily_trend: HermesTrendItem[]
  recent_queries: string[]
}

interface HermesLogItem {
  id?: number
  query: string
  user_id: number | string
  success: boolean
  article_count: number
  duration_ms: number
  created_at: string
}

interface QueryRankItem {
  keyword: string
  count: number
}

const dayOptions = [
  { label: '7天', value: 7 },
  { label: '15天', value: 15 },
  { label: '30天', value: 30 },
]

const trendChartRef = ref<HTMLElement>()
const successChartRef = ref<HTMLElement>()
let trendChart: echarts.ECharts | null = null
let successChart: echarts.ECharts | null = null
const loading = ref(false)
const errorMessage = ref('')
const days = ref(7)
const stats = ref<HermesStats>({
  total_calls: 0,
  success_rate: 0,
  active_users: 0,
  avg_daily_calls: 0,
  daily_trend: [],
  recent_queries: [],
})
const logs = ref<HermesLogItem[]>([])

const metricCards = computed(() => [
  {
    label: '总调用次数',
    value: stats.value.total_calls,
    note: `最近 ${days.value} 天内 Hermes 触发次数`,
    tone: 'tone-default',
  },
  {
    label: '成功率',
    value: `${stats.value.success_rate}%`,
    note: '成功调用 / 总调用',
    tone: stats.value.success_rate >= 80 ? 'tone-success' : 'tone-danger',
  },
  {
    label: '活跃用户数',
    value: stats.value.active_users,
    note: '至少调用过一次 Hermes 的用户',
    tone: 'tone-default',
  },
  {
    label: '日均调用',
    value: stats.value.avg_daily_calls,
    note: '按时间范围折算的平均值',
    tone: 'tone-accent',
  },
])

const successCalls = computed(() =>
  stats.value.daily_trend.reduce((sum, item) => sum + Number(item.success || 0), 0),
)

const failedCalls = computed(() => Math.max(0, Number(stats.value.total_calls || 0) - successCalls.value))

const peakDayLabel = computed(() => {
  const peakDay = [...stats.value.daily_trend].sort((a, b) => b.count - a.count)[0]
  return peakDay ? `${peakDay.date} (${peakDay.count})` : '--'
})

const topQueries = computed<QueryRankItem[]>(() => {
  const counts = new Map<string, number>()
  for (const query of stats.value.recent_queries || []) {
    const normalized = repairDisplayText(String(query || '')).trim()
    if (!normalized) continue
    counts.set(normalized, (counts.get(normalized) || 0) + 1)
  }

  return Array.from(counts.entries())
    .map(([keyword, count]) => ({ keyword, count }))
    .sort((a, b) => b.count - a.count || a.keyword.length - b.keyword.length)
    .slice(0, 8)
})

const ensureTrendChart = () => {
  if (!trendChartRef.value) return null
  if (!trendChart) {
    trendChart = echarts.init(trendChartRef.value)
  }
  return trendChart
}

const ensureSuccessChart = () => {
  if (!successChartRef.value) return null
  if (!successChart) {
    successChart = echarts.init(successChartRef.value)
  }
  return successChart
}

const renderTrendChart = () => {
  const chart = ensureTrendChart()
  if (!chart) return

  const trend = stats.value.daily_trend || []
  chart.setOption({
    animationDuration: 500,
    grid: { left: 24, right: 18, top: 24, bottom: 24, containLabel: true },
    tooltip: { trigger: 'axis' },
    legend: { top: 0, right: 0, textStyle: { color: '#667085' } },
    xAxis: {
      type: 'category',
      data: trend.map((item) => item.date),
      axisLine: { lineStyle: { color: '#d0d5dd' } },
      axisLabel: { color: '#667085' },
    },
    yAxis: {
      type: 'value',
      axisLine: { show: false },
      splitLine: { lineStyle: { color: '#eaecf0' } },
      axisLabel: { color: '#667085' },
    },
    series: [
      {
        name: '总调用',
        type: 'line',
        smooth: true,
        symbolSize: 8,
        data: trend.map((item) => item.count),
        lineStyle: { color: '#7ab8ff', width: 3 },
        itemStyle: { color: '#7ab8ff' },
        areaStyle: { color: 'rgba(122, 184, 255, 0.16)' },
      },
      {
        name: '成功调用',
        type: 'line',
        smooth: true,
        symbolSize: 8,
        data: trend.map((item) => item.success),
        lineStyle: { color: '#409eff', width: 3 },
        itemStyle: { color: '#409eff' },
      },
    ],
  })
}

const renderSuccessChart = () => {
  const chart = ensureSuccessChart()
  if (!chart) return

  chart.setOption({
    animationDuration: 500,
    tooltip: { trigger: 'item' },
    legend: {
      bottom: 0,
      icon: 'circle',
      textStyle: { color: '#667085' },
    },
    series: [
      {
        name: '调用结果',
        type: 'pie',
        radius: ['52%', '74%'],
        center: ['50%', '44%'],
        label: {
          formatter: '{b}\n{d}%',
          color: '#344054',
          fontSize: 12,
        },
        labelLine: { length: 14, length2: 10 },
        data: [
          { value: successCalls.value, name: '成功', itemStyle: { color: '#409eff' } },
          { value: failedCalls.value, name: '失败', itemStyle: { color: '#f97066' } },
        ],
      },
    ],
    graphic: [
      {
        type: 'text',
        left: 'center',
        top: '34%',
        style: {
          text: `${stats.value.success_rate}%`,
          fill: '#101828',
          fontSize: 28,
          fontWeight: 700,
        },
      },
      {
        type: 'text',
        left: 'center',
        top: '47%',
        style: {
          text: '成功率',
          fill: '#667085',
          fontSize: 12,
        },
      },
    ],
  })
}

const renderCharts = () => {
  renderTrendChart()
  renderSuccessChart()
}

const normalizeTrend = (trend: unknown): HermesTrendItem[] =>
  Array.isArray(trend)
    ? trend.map((item: any) => ({
        date: String(item?.date || ''),
        count: Number(item?.count || 0),
        success: Number(item?.success || 0),
      }))
    : []

const mojibakePattern = /[ÃÂÐÑØÙÚÛÜÝÞßæçèéêëìíîïðñòóôõöøœšžŸ€™]/i

const cp1252Map: Record<string, number> = {
  '€': 0x80,
  '‚': 0x82,
  'ƒ': 0x83,
  '„': 0x84,
  '…': 0x85,
  '†': 0x86,
  '‡': 0x87,
  'ˆ': 0x88,
  '‰': 0x89,
  'Š': 0x8a,
  '‹': 0x8b,
  'Œ': 0x8c,
  'Ž': 0x8e,
  '‘': 0x91,
  '’': 0x92,
  '“': 0x93,
  '”': 0x94,
  '•': 0x95,
  '–': 0x96,
  '—': 0x97,
  '˜': 0x98,
  '™': 0x99,
  'š': 0x9a,
  '›': 0x9b,
  'œ': 0x9c,
  'ž': 0x9e,
  'Ÿ': 0x9f,
}

const toCp1252Byte = (char: string) => {
  if (char in cp1252Map) return cp1252Map[char]
  const code = char.charCodeAt(0)
  return code <= 0xff ? code : null
}

const tryDecodeUtf8Mojibake = (value: string) => {
  try {
    const bytes = Array.from(value)
      .map((char) => toCp1252Byte(char))
      .filter((byte): byte is number => byte !== null)

    if (!bytes.length) return value

    return new TextDecoder('utf-8', { fatal: true }).decode(new Uint8Array(bytes))
  } catch {
    return value
  }
}

const repairDisplayText = (value: string) => {
  const text = String(value || '')
  if (!text || !mojibakePattern.test(text)) return text

  const repaired = tryDecodeUtf8Mojibake(text)
  return repaired && repaired !== text ? repaired : text
}

const normalizeLogs = (data: unknown): HermesLogItem[] =>
  Array.isArray(data)
    ? data.map((item: any) => ({
        id: item?.id,
        query: repairDisplayText(String(item?.query || '')),
        user_id: item?.user_id ?? '--',
        success: Boolean(item?.success),
        article_count: Number(item?.article_count || 0),
        duration_ms: Number(item?.duration_ms || 0),
        created_at: String(item?.created_at || ''),
      }))
    : []

const loadStats = async () => {
  const response: any = await getHermesStats(days.value)
  const data = response.data || {}
  stats.value = {
    total_calls: Number(data.total_calls || 0),
    success_rate: Number(data.success_rate || 0),
    active_users: Number(data.active_users || 0),
    avg_daily_calls: Number(data.avg_daily_calls || 0),
    daily_trend: normalizeTrend(data.daily_trend),
    recent_queries: Array.isArray(data.recent_queries)
      ? data.recent_queries.map((item: any) => repairDisplayText(String(item)))
      : [],
  }
}

const loadLogs = async () => {
  const response: any = await getHermesLogs(50)
  logs.value = normalizeLogs(response.data)
}

const refreshAll = async () => {
  loading.value = true
  errorMessage.value = ''

  try {
    await Promise.all([loadStats(), loadLogs()])
  } catch (error: any) {
    console.error('加载 Hermes 监控数据失败:', error)
    errorMessage.value =
      error?.response?.data?.detail || error?.response?.data?.message || error?.message || '监控数据加载失败'
  } finally {
    loading.value = false
    await nextTick()
    renderCharts()
  }
}

const handleRangeChange = async () => {
  await refreshAll()
}

const formatDuration = (durationMs: number) => {
  const value = Number(durationMs || 0)
  return value >= 1000 ? `${(value / 1000).toFixed(1)}s` : `${value}ms`
}

const formatDateTime = (value: string) => {
  if (!value) return '--'
  return value.replace('T', ' ').slice(0, 19)
}

const handleResize = () => {
  trendChart?.resize()
  successChart?.resize()
}

onMounted(async () => {
  await refreshAll()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  trendChart?.dispose()
  successChart?.dispose()
  trendChart = null
  successChart = null
})
</script>

<style scoped>
.monitor-shell {
  display: flex;
  flex-direction: column;
  gap: 20px;
  color: #1f2937;
}

.monitor-hero {
  display: flex;
  justify-content: space-between;
  gap: 24px;
  align-items: flex-end;
  padding: 24px 28px;
  border-radius: 20px;
  border: 1px solid #e5edf6;
  background:
    radial-gradient(circle at right top, rgba(64, 158, 255, 0.18), transparent 28%),
    linear-gradient(135deg, #f8fbff 0%, #f2f7ff 100%);
}

.hero-label {
  margin: 0 0 8px;
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: #409eff;
}

.monitor-hero h2 {
  margin: 0;
  font-size: 28px;
  font-weight: 700;
  color: #182230;
}

.hero-desc {
  margin: 14px 0 0;
  max-width: 760px;
  font-size: 14px;
  line-height: 1.75;
  color: #475467;
}

.hero-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.metrics-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.status-alert {
  border-radius: 16px;
}

.metric-panel,
.monitor-panel {
  border-radius: 18px;
  border: 1px solid #e5edf6;
  background: #fff;
}

.metric-panel {
  padding: 20px;
}

.metric-label {
  font-size: 13px;
  color: #667085;
}

.metric-value {
  margin-top: 14px;
  font-size: 34px;
  font-weight: 700;
  line-height: 1;
  color: #111827;
}

.metric-note {
  margin-top: 12px;
  font-size: 12px;
  line-height: 1.6;
  color: #98a2b3;
}

.tone-success {
  color: #079455;
}

.tone-danger {
  color: #d92d20;
}

.tone-accent {
  color: #409eff;
}

.content-grid {
  margin: 0 !important;
}

.monitor-panel {
  padding: 20px;
  height: 100%;
}

.panel-head {
  display: flex;
  justify-content: space-between;
  gap: 14px;
  align-items: flex-start;
  margin-bottom: 18px;
}

.panel-head h3 {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: #101828;
}

.panel-head p {
  margin: 8px 0 0;
  font-size: 13px;
  color: #667085;
  line-height: 1.6;
}

.chart-canvas {
  width: 100%;
  height: 320px;
}

.chart-canvas--compact {
  height: 300px;
}

.query-ranking {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.query-pill {
  display: grid;
  grid-template-columns: 78px minmax(0, 1fr) auto;
  align-items: center;
  gap: 12px;
  min-height: 56px;
  padding: 12px 14px;
  font-size: 13px;
  line-height: 1.6;
  color: #355684;
  background: #f6faff;
  border: 1px solid #dbe8f8;
  border-radius: 14px;
}

.query-rank {
  font-size: 12px;
  font-weight: 700;
  color: #409eff;
}

.query-text {
  color: #1f2937;
}

.query-count {
  font-weight: 600;
  color: #667085;
}

.summary-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.summary-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 16px;
  border-radius: 14px;
  background: linear-gradient(180deg, #fbfdff 0%, #f4f8fd 100%);
  border: 1px solid #e4edf7;
}

.summary-item span {
  font-size: 12px;
  color: #667085;
}

.summary-item strong {
  font-size: 22px;
  color: #111827;
}

.logs-panel {
  padding-bottom: 10px;
}

.logs-table :deep(.el-table__cell) {
  padding-top: 14px;
  padding-bottom: 14px;
}

@media (max-width: 1200px) {
  .metrics-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 900px) {
  .monitor-hero {
    flex-direction: column;
    align-items: stretch;
  }
}

@media (max-width: 640px) {
  .metrics-grid {
    grid-template-columns: 1fr;
  }

  .query-pill,
  .summary-list {
    grid-template-columns: 1fr;
  }
}
</style>
