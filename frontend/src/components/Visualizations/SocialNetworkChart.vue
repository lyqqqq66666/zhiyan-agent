<template>
  <div ref="chartRef" class="chart-container"></div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch, onUnmounted, nextTick } from 'vue'
import echarts from '@/utils/echarts'

const props = defineProps<{
  data: {
    title?: string
    detected_domain?: string
    nodes: any[]
    links: any[]
    categories: any[]
  }
}>()

const emit = defineEmits<{
  (e: 'node-click', nodeData: any): void
}>()

const chartRef = ref<HTMLElement | null>(null)
let chart: echarts.ECharts | null = null

const initChart = () => {
  if (!chartRef.value) return
  if (chartRef.value.clientWidth === 0 || chartRef.value.clientHeight === 0) return

  chart = echarts.init(chartRef.value)

  // Listen for clicks on nodes
  chart.on('click', (params: any) => {
    if (params.dataType === 'node') {
      emit('node-click', params.data)
    }
  })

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

  if (!props.data || !props.data.nodes || props.data.nodes.length === 0) {
    chart.clear()
    return
  }

  const option = {
    backgroundColor: 'transparent',
    title: {
      text: props.data.title || '社会网络分析',
      subtext: '领域识别: ' + (props.data.detected_domain || 'general'),
      left: 'center',
      top: '5%',
      textStyle: { fontSize: 20, fontWeight: 'bold' }
    },
    tooltip: {
      show: true,
      trigger: 'item',
      backgroundColor: 'rgba(255, 255, 255, 0.98)',
      borderColor: '#eee',
      borderWidth: 1,
      padding: 0,
      extraCssText: 'max-width: 270px; max-height: 290px; overflow-y: auto; white-space: normal; box-shadow: 0 6px 16px rgba(0,0,0,0.12); border-radius: 6px;',
      textStyle: {
        color: '#333',
      },
      formatter: (params: any) => {
        if (params.dataType !== 'node') return ''
        const node = params.data
        const meta = node.meta || {}
        
        const articlesHtml = (meta.articles || []).slice(0, 4).map((art: any, index: number) => {
          return `<div style="margin-bottom: 3px; font-size: 11px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: #606266;"><span style="color:#909399;">${index + 1}.</span> ${art.file} <span style="color:#409eff;">(${art.count}次)</span></div>`
        }).join('')
        
        const remainingCount = meta.articles ? Math.max(0, meta.articles.length - 4) : 0
        const remainingHtml = remainingCount > 0 ? `<div style="color: #c0c4cc; font-size: 11px; margin-top: 4px; text-align: center;">... 还有 ${remainingCount} 篇未展示</div>` : ''

        return `
          <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; min-width: 250px; color: #333; padding: 12px;">
            <!-- Header -->
            <div style="display: flex; justify-content: space-between; align-items: start; border-bottom: 1px solid #ebeef5; padding-bottom: 8px; margin-bottom: 10px;">
              <div style="font-weight: bold; font-size: 14px; color: #303133;">
                ${node.name}
              </div>
              <div style="font-size: 10px; background: #ecf5ff; color: #409eff; padding: 2px 6px; border-radius: 4px; margin-left: 10px; line-height: 1.2;">
                ${meta.community_topic || '未知主题'}
              </div>
            </div>
            
            <!-- Grid Data -->
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 6px 10px; font-size: 12px; margin-bottom: 12px;">
              <div style="display: flex; align-items: center; justify-content: space-between;">
                <span style="color: #909399; margin-right: 4px;">PR权重:</span>
                <span style="font-family: monospace; font-size: 11px;">${Number(meta.pagerank || 0).toFixed(4)}</span>
              </div>
              <div><span style="color: #909399; margin-right: 4px;">词频:</span><b>${meta.frequency || 0}</b></div>
              <div><span style="color: #909399; margin-right: 4px;">度中心性:</span><b>${meta.degree || 0}</b></div>
              <div><span style="color: #909399; margin-right: 4px;">出现篇数:</span><b>${meta.article_count || 0}</b></div>
            </div>

            <!-- Articles -->
            <div style="background: #f8f9fa; border-radius: 4px; padding: 6px 8px;">
              <div style="font-size: 11px; font-weight: bold; margin-bottom: 6px; color: #606266;">相关文章快照：</div>
              ${articlesHtml ? articlesHtml : '<div style="color: #999; font-size: 11px;">无相关文章</div>'}
              ${remainingHtml}
            </div>
          </div>
        `
      }
    },
    legend: [
      {
        orient: 'vertical',
        left: '2%',
        top: '5%',
        data: (props.data.categories || []).map((a: any) => a.name),
        textStyle: { color: '#333', fontSize: 12 },
        itemWidth: 20,
        itemHeight: 10,
        borderRadius: 4
      }
    ],
    series: [
      {
        type: 'graph',
        layout: 'force',
        data: props.data.nodes,
        links: props.data.links,
        categories: props.data.categories,
        roam: true,
        label: {
          show: true,
          position: 'right',
          formatter: '{b}',
          fontSize: 12,
          color: '#333'
        },
        itemStyle: {
          borderColor: '#fff',
          borderWidth: 1,
          shadowBlur: 10,
          shadowColor: 'rgba(0, 0, 0, 0.1)'
        },
        force: {
          repulsion: 300,      // Nodes further apart
          edgeLength: [50, 200], // Allow longer edges
          friction: 0.2,
          gravity: 0.1
        },
        lineStyle: {
          color: 'source',
          curveness: 0,
          opacity: 0.4
        },
        emphasis: {
          focus: 'adjacency',
          lineStyle: {
            width: 3,
            opacity: 1
          }
        }
      }
    ]
  }

  // Clear previous options totally before setting to ensure no ghosting data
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
