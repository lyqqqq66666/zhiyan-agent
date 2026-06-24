<template>
  <div ref="chartRef" class="chart-container"></div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch, onUnmounted } from 'vue'
import * as echarts from 'echarts'

interface DataPoint {
  id: string | number
  x: number
  y: number
  cluster_id: number
  is_noise: boolean
  [key: string]: any
}

const props = defineProps<{
  data: DataPoint[]
}>()

const chartRef = ref<HTMLElement | null>(null)
let chartInstance: echarts.ECharts | null = null

// Color palette for clusters (Visual Excellence)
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

const handleResize = () => {
  chartInstance?.resize()
}

const updateChart = (chartData: DataPoint[]) => {
  if (!chartInstance) return

  // Group data by cluster_id for better legend/coloring
  // Noise (cluster_id === -1) should be handled separately or as a specific group
  const noiseData: any[] = []
  const clusters: Record<number, any[]> = {}

  chartData.forEach((item) => {
    if (item.is_noise || item.cluster_id === -1) {
      noiseData.push([item.x, item.y, item])
    } else {
      if (!clusters[item.cluster_id]) {
        clusters[item.cluster_id] = []
      }
      clusters[item.cluster_id].push([item.x, item.y, item])
    }
  })

  const series: any[] = []

  // Add Noise Series
  if (noiseData.length > 0) {
    series.push({
      name: '噪音点',
      type: 'scatter',
      data: noiseData,
      itemStyle: {
        color: '#b0b0b0', // Grey for noise
        opacity: 0.6,
      },
      symbolSize: 8,
    })
  }

  // Add Cluster Series
  let globalPointIndex = 0
  const extendedColors = [
    '#5470c6',
    '#91cc75',
    '#fac858',
    '#ee6666',
    '#73c0de',
    '#3ba272',
    '#fc8452',
    '#9a60b4',
    '#ea7ccc',
    '#2f4554',
    '#61a0a8',
    '#d48265',
    '#91c7ae',
    '#749f83',
    '#ca8622',
    '#bda29a',
    '#6e7074',
    '#546570',
    '#c4ccd3',
    '#f05b72',
    '#ef5b9c',
    '#f47920',
    '#905a3d',
    '#fab27b',
    '#2a5caa',
    '#444693',
    '#726930',
    '#b2d235',
    '#6d8346',
    '#ac6767',
    '#1d953f',
    '#6950a1',
    '#918597',
  ]

  Object.keys(clusters).forEach((key, index) => {
    const clusterId = parseInt(key)
    // Use extendedColors array to cycle through colors based on cluster index
    const color = extendedColors[index % extendedColors.length]

    const clusterData = clusters[clusterId].map((point) => {
      return {
        value: point, // point is [x, y, item]
        itemStyle: {
          color: color,
        },
      }
    })

    series.push({
      name: `簇 ${clusterId}`,
      type: 'scatter',
      data: clusterData,
      // Default series color for legend (optional, takes the first one or defined)
      itemStyle: {
        shadowBlur: 10,
        shadowColor: 'rgba(0, 0, 0, 0.2)',
      },
      symbolSize: 12,
      emphasis: {
        focus: 'series',
        itemStyle: {
          shadowBlur: 10,
          shadowColor: 'rgba(0,0,0,0.3)',
          borderColor: '#fff',
          borderWidth: 2,
        },
      },
    })
  })

  // Chart Options
  const option = {
    title: {
      text: '宏观视图: 话题分布图 ',
      subtext: `总文章: ${props.data.length} | 聚类数: ${Object.keys(clusters).length} | 噪音点: ${noiseData.length}`,
      left: 'center',
      top: 10,
      textStyle: {
        fontSize: 16,
        color: '#333',
        fontWeight: 600,
      },
      subtextStyle: {
        fontSize: 12,
        color: '#666',
      },
    },
    grid: {
      left: '5%',
      right: '5%',
      bottom: '10%',
      top: '15%',
      containLabel: true,
    },
    tooltip: {
      trigger: 'item',
      backgroundColor: 'rgba(255, 255, 255, 0.95)',
      borderColor: '#eee',
      borderWidth: 1,
      textStyle: {
        color: '#333',
      },
      formatter: (params: any) => {
        // params.value format: [x, y, item]
        const data = params.value || params.data
        const item = Array.isArray(data) && data.length > 2 ? data[2] : data
        if (!item) return ''

        const title = item.title || '无标题'
        const topic = item.topic || '未知话题'
        const clusterId = item.cluster_id !== undefined ? item.cluster_id : '?'
        const content = item.content || item.summary || '暂无详细内容...'
        const link = item.link || item.url || ''
        const xVal = Array.isArray(data) ? data[0].toFixed(2) : ''
        const yVal = Array.isArray(data) ? data[1].toFixed(2) : ''

        return `
            <div style="
              font-family: 'Helvetica Neue', Helvetica, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', Arial, sans-serif;
              color: #333;
              padding: 0;
              border-radius: 4px;
              max-width: 300px;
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
                   <span style="font-size: 11px; color: #909399;">Cluster: <b>${clusterId}</b></span>
                </div>
              </div>

              <!-- Body -->
              <div style="
                font-size: 12px;
                color: #606266;
                line-height: 1.5;
                margin-bottom: 8px;
                max-height: 200px;
                overflow-y: auto;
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
      },
    },
    xAxis: {
      type: 'value',
      scale: true,
      splitLine: {
        show: true,
        lineStyle: {
          color: '#eee',
          type: 'dashed',
        },
      },
      axisLine: {
        lineStyle: {
          color: '#999',
        },
      },
      axisLabel: {
        color: '#999',
      },
    },
    yAxis: {
      type: 'value',
      scale: true,
      splitLine: {
        show: true,
        lineStyle: {
          color: '#eee',
          type: 'dashed',
        },
      },
      axisLine: {
        lineStyle: {
          color: '#999',
        },
      },
      axisLabel: {
        color: '#999',
      },
    },
    dataZoom: [
      {
        type: 'inside',
        xAxisIndex: 0,
        filterMode: 'empty',
      },
      {
        type: 'inside',
        yAxisIndex: 0,
        filterMode: 'empty',
      },
    ],
    series: series,
    animationDurationUpdate: 1000,
    animationEasingUpdate: 'quinticInOut',
  }

  chartInstance.setOption(option as any)
}

// Add jitter to coordinates to separate overlapping points
const getJitteredData = (data: DataPoint[]) => {
  return data.map((item) => ({
    ...item,
    // Add small random noise to x and y for visualization only
    x: item.x + (Math.random() - 0.5) * 10,
    y: item.y + (Math.random() - 0.5) * 10,
  }))
}

watch(
  () => props.data,
  (newData) => {
    // Re-process with jitter only when data updates
    updateChart(getJitteredData(newData))
  },
  { deep: true },
)

onMounted(() => {
  if (chartRef.value) {
    chartInstance = echarts.init(chartRef.value)
    window.addEventListener('resize', handleResize)
    if (props.data.length > 0) {
      updateChart(getJitteredData(props.data))
    }
  }
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  chartInstance?.dispose()
})
</script>

<style scoped>
.chart-container {
  width: 100%;
  height: 100%;
  min-height: 400px; /* Ensure visibility */
  border-radius: 12px;
}
</style>
