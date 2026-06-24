<template>
  <div ref="chartRef" class="chart-container"></div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch, onUnmounted, nextTick } from 'vue'
import echarts from '@/utils/echarts'

const props = defineProps<{
  data: {
    name: string
    value: number
  }[]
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

  console.log('WordCloud Update:', props.data?.length)

  if (!props.data || props.data.length === 0) {
    chart.clear()
    return
  }

  const option = {
    backgroundColor: 'transparent',
    tooltip: {
      show: true,
      confine: true, // Ensure tooltip stays within chart container
      extraCssText: 'max-width: 200px; max-height: 200px; overflow-y: auto; white-space: normal;',
    },
    series: [
      {
        type: 'wordCloud',
        shape: 'circle', // circle (default), cardioid, diamond, triangle-forward, triangle, star, etc.
        left: 'center',
        top: 'center',
        width: '90%',
        height: '90%',
        right: null,
        bottom: null,
        sizeRange: [12, 60], // Font size range
        rotationRange: [-45, 90], // Rotation range
        rotationStep: 45,
        gridSize: 8,
        drawOutOfBound: false,
        layoutAnimation: true,
        textStyle: {
          fontFamily: 'sans-serif',
          fontWeight: 'bold',
          color: function () {
            // Random color
            return (
              'rgb(' +
              [
                Math.round(Math.random() * 160),
                Math.round(Math.random() * 160),
                Math.round(Math.random() * 160),
              ].join(',') +
              ')'
            )
          },
        },
        emphasis: {
          focus: 'self',
          textStyle: {
            shadowBlur: 10,
            shadowColor: '#333',
          },
        },
        data: props.data,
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
      console.log(`[WordCloud] ResizeObserver: width=${width}, height=${height}`)
      if (width > 0 && height > 0) {
        if (!chart) {
          console.log('[WordCloud] ResizeObserver triggering initChart')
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
