<template>
  <div ref="chartRef" class="chart-container"></div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch, onUnmounted, nextTick } from 'vue'
import echarts from '@/utils/echarts'

const props = defineProps<{
  data: any[]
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
  // Try to init if not exists (e.g. data arrived before mount finished or size was ready)
  if (!chart && chartRef.value && chartRef.value.clientWidth > 0) {
    initChart()
  }

  // Always allow chart creation, just clear if no data
  if (!chart) return

  console.log('ScatterChart Update:', props.data?.length)

  if (!props.data || props.data.length === 0) {
    chart.clear()
    return
  }

  // Group data by cluster_id
  const clusters: Record<string, any[]> = {}
  // ... rest of logic ...

  // Sort or process to ensure consistent coloring if needed
  props.data.forEach((item) => {
    const cid = String(item.cluster_id)
    if (!clusters[cid]) {
      clusters[cid] = []
    }
    // ECharts scatter data format: [x, y, originalItem]
    // We pass the full item as the 3rd dimension to access in tooltip
    clusters[cid].push([item.x, item.y, item])
  })

  // Create series for each cluster
  const series = Object.keys(clusters).map((cid) => {
    const isNoise = parseInt(cid) === -1
    // Noise points usually grey or distinct
    return {
      name: isNoise ? '噪声点' : `聚类 ${cid}`,
      type: 'scatter',
      data: clusters[cid],
      symbolSize: 8, // Adjust size
      itemStyle: {
        // If noise, hardcode color, else let ECharts pick from palette
        color: isNoise ? '#ccc' : undefined,
        opacity: 0.8,
      },
      emphasis: {
        focus: 'series',
        itemStyle: {
          opacity: 1,
          borderColor: '#fff',
          borderWidth: 1,
        },
      },
    }
  })

  const option = {
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'item',
      confine: true, // Ensure tooltip stays within chart container
      extraCssText:
        'max-width: 300px; white-space: normal; word-break: break-all; max-height: 250px; overflow-y: auto;', // Limit size
      formatter: (params: any) => {
        if (params.seriesType === 'scatter') {
          const data = params.data
          // data format: [x, y, item]
          const item = Array.isArray(data) && data.length > 2 ? data[2] : data

          const title = item.title || '无标题'
          const topic = item.topic || '未知话题'
          const clusterId = item.cluster_id !== undefined ? item.cluster_id : '?'
          const content = item.content || item.summary || '暂无详细内容...'
          const link = item.link || item.url || ''
          const xVal = Array.isArray(data) ? data[0].toFixed(2) : ''
          const yVal = Array.isArray(data) ? data[1].toFixed(2) : ''

          // Card Style Template
          return `
            <div style="
              font-family: 'Helvetica Neue', Helvetica, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', Arial, sans-serif;
              color: #333;
              padding: 0;
              border-radius: 4px;
            ">
              <!-- Header -->
              <div style="
                border-bottom: 1px solid #eee;
                padding-bottom: 8px;
                margin-bottom: 8px;
              ">
                <div style="font-size: 14px; font-weight: 700; line-height: 1.4; color: #303133; margin-bottom: 4px;">
                  ${title}
                </div>
                <div style="display: flex; align-items: center; justify-content: space-between;">
                   <span style="
                      display: inline-block;
                      background-color: #ecf5ff;
                      color: #409eff;
                      padding: 2px 6px;
                      border-radius: 4px;
                      font-size: 11px;
                   ">
                     ${topic}
                   </span>
                   <div style="text-align: right; font-size: 11px; color: #909399;">
                     <div style="margin-bottom: 2px;">ID: <b>${item.article_id || item.id || '-'}</b></div>
                     <div>Cluster: <b>${clusterId}</b></div>
                   </div>
                </div>
              </div>

              <!-- Body -->
              <div style="
                font-size: 12px;
                color: #606266;
                line-height: 1.5;
                margin-bottom: 8px;
              ">
                ${content.length > 150 ? content.slice(0, 150) + '...' : content}
              </div>

              <!-- Footer -->
              <div style="
                border-top: 1px solid #f2f2f2;
                padding-top: 8px;
                display: flex;
                justify-content: space-between;
                align-items: center;
                font-size: 11px;
              ">
                <span style="color: #999;">Pos: (${xVal}, ${yVal})</span>
                ${link ? `<a href="${link}" target="_blank" style="color: #409eff; text-decoration: none;">查看原文 &rarr;</a>` : ''}
              </div>
            </div>
          `
        }
        return ''
      },
    },
    legend: {
      type: 'scroll',
      bottom: 0,
      textStyle: {
        color: '#666',
      },
    },
    grid: {
      top: '10%',
      left: '3%',
      right: '4%',
      bottom: '10%',
      containLabel: true,
    },
    xAxis: {
      type: 'value',
      scale: true,
      splitLine: {
        show: false, // Design shows cleaner look, maybe? Or keep grid. Let's keep but axis line arrow is key.
      },
      axisLine: {
        show: true,
        symbol: ['none', 'arrow'], // Add arrow
        symbolSize: [10, 15],
      },
      axisTick: {
        show: true,
      },
      axisLabel: {
        color: '#999',
      },
    },
    yAxis: {
      type: 'value',
      scale: true,
      splitLine: {
        show: false,
      },
      axisLine: {
        show: true,
        symbol: ['none', 'arrow'], // Add arrow
        symbolSize: [10, 15],
      },
      axisTick: {
        show: true,
      },
      axisLabel: {
        color: '#999',
      },
    },
    dataZoom: [{ type: 'inside' }, { type: 'slider', bottom: 30 }],
    series: series,
  }

  chart.setOption(option, true)
}

watch(
  () => props.data,
  () => {
    updateChart()
  },
  { deep: true },
)

onMounted(() => {
  // Use ResizeObserver to detect when the container has dimensions
  const resizeObserver = new ResizeObserver((entries) => {
    for (const entry of entries) {
      const { width, height } = entry.contentRect
      console.log(`[ScatterChart] ResizeObserver: width=${width}, height=${height}`)
      if (width > 0 && height > 0) {
        if (!chart) {
          console.log('[ScatterChart] ResizeObserver triggering initChart')
          initChart()
        } else {
          chart.resize()
        }
      }
    }
  })

  if (chartRef.value) {
    resizeObserver.observe(chartRef.value)
    console.log('[ScatterChart] Observer attached')
  }

  // Backup simple init
  nextTick(() => {
    // console.log('[ScatterChart] nextTick init call')
    initChart()
  })

  // Clean up observer on unmount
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
  min-height: 500px; /* Ensure visibility */
}
</style>
