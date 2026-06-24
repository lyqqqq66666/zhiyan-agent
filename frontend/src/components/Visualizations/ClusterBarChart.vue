<template>
  <div ref="chartRef" class="chart-container"></div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch, onUnmounted, nextTick } from 'vue'
import echarts from '@/utils/echarts'

const props = defineProps<{
  data: {
    categories: string[] // Y-axis labels
    values: number[] // Bar lengths
  }
}>()

const chartRef = ref<HTMLElement | null>(null)
let chart: echarts.ECharts | null = null

const initChart = () => {
  if (!chartRef.value) return
  if (chartRef.value.clientWidth === 0 || chartRef.value.clientHeight === 0) return

  chart = echarts.init(chartRef.value)
  updateChart()
  window.addEventListener('resize', resizeChart)
}

const resizeChart = () => {
  chart?.resize()
}

const updateChart = () => {
  if (!chart && chartRef.value && chartRef.value.clientWidth > 0) {
    initChart()
  }
  if (!chart) return

  console.log('BarChart Update:', props.data)

  if (!props.data || !props.data.categories || props.data.categories.length === 0) {
    chart.clear()
    return
  }

  const option = {
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'shadow', // Use shadow pointer for bars
      },
      confine: true, // Ensure tooltip stays within chart container
      extraCssText: 'max-width: 200px; max-height: 200px; overflow-y: auto; white-space: normal;',
    },
    grid: {
      top: '5%',
      left: '3%',
      right: '4%',
      bottom: '10%',
      containLabel: true,
    },
    xAxis: {
      type: 'value',
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: {
        lineStyle: {
          type: 'dashed',
          color: '#eee',
        },
      },
    },
    yAxis: {
      type: 'category',
      data: props.data.categories,
      axisLine: {
        lineStyle: {
          color: '#ccc',
        },
      },
      axisLabel: {
        color: '#666',
        width: 150, // Limit width if labels are long
        overflow: 'truncate',
      },
    },
    series: [
      {
        name: '数量',
        type: 'bar',
        data: props.data.values,
        barWidth: '20px',
        itemStyle: {
          borderRadius: [0, 4, 4, 0], // Rounded right corners
          color: (params: any) => {
            // Assign different colors to bars for visual appeal
            const colors = [
              '#5470c6',
              '#91cc75',
              '#fac858',
              '#ee6666',
              '#73c0de',
              '#3ba272',
              '#fc8452',
              '#9a60b4',
              '#ea7ccc',
            ]
            return colors[params.dataIndex % colors.length]
          },
        },
        label: {
          show: true,
          position: 'right',
          valueAnimation: true,
        },
      },
    ],
  }

  chart.setOption(option)
}

watch(
  () => props.data,
  () => {
    updateChart()
  },
  { deep: true },
)

onMounted(() => {
  const resizeObserver = new ResizeObserver((entries) => {
    for (const entry of entries) {
      const { width, height } = entry.contentRect
      if (width > 0 && height > 0) {
        if (!chart) {
          initChart()
        } else {
          chart.resize()
        }
      }
    }
  })

  if (chartRef.value) {
    resizeObserver.observe(chartRef.value)
  }

  nextTick(() => {
    initChart()
  })

  onUnmounted(() => {
    resizeObserver.disconnect()
  })
})

onUnmounted(() => {
  window.removeEventListener('resize', resizeChart)
  chart?.dispose()
})
</script>

<style scoped>
.chart-container {
  width: 100%;
  height: 100%;
  min-height: 400px;
}
</style>
