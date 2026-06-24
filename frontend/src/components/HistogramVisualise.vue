<template>
  <div ref="chartDom" class="chart-box"></div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { defineProps } from 'vue'
import echarts from '@/utils/echarts'

const props = defineProps({
  data: {
    type: Array,
    default: () => [
      { value: 500, name: '积极' },
      { value: 300, name: '消极' },
      { value: 200, name: '中性' },
    ],
  },
})

const chartDom = ref(null)
let myChart = null
let resizeObserver = null

const initChart = () => {
  if (!chartDom.value) return
  if (myChart) myChart.dispose()
  myChart = echarts.init(chartDom.value)
  const option = {
    title: { text: '情感柱状图' },
    tooltip: {},
    xAxis: { data: props.data.map((item) => item.name) },
    yAxis: {},
    series: [
      {
        name: '数量',
        type: 'bar',
        data: props.data.map((item) => item.value),
      },
    ],
  }
  myChart.setOption(option)
}

onMounted(() => {
  resizeObserver = new ResizeObserver((entries) => {
    const rect = entries[0].contentRect
    if (rect.width > 0 && rect.height > 0) {
      if (!myChart) initChart()
      else myChart.resize()
    }
  })
  resizeObserver.observe(chartDom.value)
})

onBeforeUnmount(() => {
  resizeObserver && resizeObserver.disconnect()
  myChart && myChart.dispose()
})
</script>

<style scoped>
.chart-box {
  width: 100%;
  height: 100%;
  min-height: 300px;
}
</style>
