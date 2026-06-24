<template>
  <div class="chart-wrapper">
    <!-- 顶部占比说明 -->
    <div class="chart-info" v-if="dataPercent.length">
      <div v-for="item in dataPercent" :key="item.name" class="info-item">
        <span class="color-dot" :style="{ backgroundColor: item.color }"></span>
        {{ item.name }}：{{ item.percent }}%
      </div>
    </div>

    <!-- 图表区域 -->
    <div ref="chartRef" class="chart-container"></div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, onBeforeUnmount, watch, computed } from 'vue'
// import * as echarts from 'echarts/core'
// import { PieChart } from 'echarts/charts'
// import { TooltipComponent, LegendComponent } from 'echarts/components'
// import { LabelLayout } from 'echarts/features'
// import { CanvasRenderer } from 'echarts/renderers'
import echarts from '@/utils/echarts'

// echarts.use([TooltipComponent, LegendComponent, PieChart, CanvasRenderer, LabelLayout])
//这里可以通过emitter获取EmotionAnalyse-input传过来的数据
// emitter.on('text-updated', (text) => {
//   console.log('Received text-updated with text:', text)
// })
// onUnmounted(() => {
//   emitter.off('text-updated')
// })

// 获取父元素的传参（使用类型安全的 props）
interface DataItem {
  value: number
  name: string
}

const props = withDefaults(defineProps<{ data?: DataItem[]; title?: string }>(), {
  data: () => [
    { value: 500, name: '积极' },
    { value: 300, name: '消极' },
    { value: 200, name: '中性' },
  ],
  title: '情感分析结果',
})

const chartRef = ref<HTMLDivElement | null>(null) // 图表容器
let chartInstance: echarts.ECharts | null = null // ECharts 实例
let resizeObserver: ResizeObserver | null = null // ResizeObserver 实例

// 一组颜色和图表保持一致
const chartColors = ['#409EFF', '#F56C6C', '#E6A23C', '#67C23A', '#909399']

// 计算每项的百分比（保留 1 位小数）
const dataPercent = computed(() => {
  const data = (props.data ?? []) as DataItem[]
  const total = data.reduce((sum, d) => sum + d.value, 0)
  return data.map((d, index) => ({
    ...d,
    percent: total ? Number(((d.value / total) * 100).toFixed(1)) : 0, // 转为 number
    color: chartColors[index % chartColors.length],
  }))
})

const initChart = () => {
  if (!chartRef.value) return

  if (chartInstance) chartInstance.dispose()
  chartInstance = echarts.init(chartRef.value)

  const option = {
    tooltip: { trigger: 'item' },
    legend: { top: '10%', left: 'center', show: false },
    series: [
      {
        name: props.title,
        type: 'pie',
        radius: ['40%', '70%'],
        avoidLabelOverlap: false,
        itemStyle: {
          borderRadius: 10,
          borderColor: '#fff',
          borderWidth: 2,
        },
        label: { show: false, position: 'center' },
        emphasis: { label: { show: true, fontSize: 28, fontWeight: 'bold' } },
        labelLine: { show: false },
        color: chartColors,
        data: props.data,
      },
    ],
  }

  chartInstance.setOption(option)
}

// 监听数据变化
watch(
  () => props.data,
  () => {
    if (chartInstance) {
      chartInstance.setOption({
        series: [{ data: props.data }],
      })
    }
  },
  { deep: true },
)

onMounted(() => {
  if (!chartRef.value) return
  resizeObserver = new ResizeObserver((entries) => {
    const entry = entries[0]
    if (!entry) return
    const { width, height } = entry.contentRect
    if (width > 0 && height > 0) {
      if (!chartInstance) {
        initChart()
      } else {
        chartInstance.resize()
      }
    }
  })
  resizeObserver.observe(chartRef.value)
})

onBeforeUnmount(() => {
  if (resizeObserver) resizeObserver.disconnect()
  if (chartInstance) chartInstance.dispose()
})
</script>

<style scoped>
.chart-wrapper {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 100%;
  height: 100%;
}

.chart-info {
  display: flex;
  justify-content: center;
  gap: 1.2rem;
  margin-bottom: 10px;
  flex-wrap: wrap;
}

.info-item {
  font-size: 14px;
  color: #333;
  display: flex;
  align-items: center;
  gap: 5px;
}

.color-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.chart-container {
  width: 100%;
  height: 100%;
  min-height: 300px;
}
</style>
