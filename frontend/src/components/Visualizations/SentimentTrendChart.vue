<template>
  <div class="sentiment-chart-wrap">
    <div ref="chartRef" class="chart-el"></div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps<{ data?: any }>()
const chartRef = ref<HTMLElement | null>(null)
let chart: echarts.ECharts | null = null

const draw = () => {
  if (!chartRef.value) return
  if (!chart) chart = echarts.init(chartRef.value)

  const d = props.data || {}
  const times: string[] = d.times || d.dates || []
  const pos: number[] = d.positive || []
  const neu: number[] = d.neutral || []
  const neg: number[] = d.negative || []
  const events: any[] = d.key_events || d.events || []

  // If we have no real data, show a simple empty placeholder
  if (times.length === 0) {
    chart.setOption({ title: { text: '暂无情感数据', left: 'center', top: 'middle', textStyle: { color: '#aaa', fontSize: 14 } } })
    return
  }

  // Build markPoint data from key_events
  const posMarks = events
    .filter(e => e.type === 'positive')
    .map(e => ({ name: e.label || e.title || '', coord: [e.time || e.date, e.value], itemStyle: { color: '#52c41a' } }))

  const negMarks = events
    .filter(e => e.type === 'negative')
    .map(e => ({ name: e.label || e.title || '', coord: [e.time || e.date, e.value], itemStyle: { color: '#ff4d4f' } }))

  const allVals = [...pos, ...neu, ...neg].map(v => Math.abs(v))
  const yMax = Math.max(...allVals, 1) + 2

  chart.setOption({
    title: { show: false },
    tooltip: {
      trigger: 'axis',
      confine: true,
      extraCssText: 'max-width:180px; max-height:120px; overflow:hidden; font-size:12px; line-height:1.8;',
      formatter(params: any) {
        // markPoint hover returns a plain object, not array — handle both
        if (!Array.isArray(params)) {
          return `<b>${params.data?.name || ''}</b>`
        }
        const name = params[0]?.name ?? ''
        const rows = params
          .filter((p: any) => p.componentType !== 'markPoint')
          .map((p: any) => `${p.marker} ${p.seriesName}: <b>${Math.abs(Number(p.value) || 0)}</b>篇`)
          .join('<br/>')
        return `<b>${name}</b><br/>${rows}`
      },
    },
    legend: { data: ['正面', '中立', '负面'], top: 4, right: 10, itemWidth: 12, itemHeight: 8, textStyle: { fontSize: 12, color: '#555' } },
    grid: { left: 40, right: 16, top: 36, bottom: 60, containLabel: false },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: times,
      axisLabel: { fontSize: 11, color: '#666' },
      axisTick: { show: false },
      axisLine: { lineStyle: { color: '#ddd' } },
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: yMax,
      interval: Math.ceil(yMax / 5),
      splitLine: { lineStyle: { color: '#f0f0f0' } },
      axisLabel: { fontSize: 11, color: '#999', formatter: (v: number) => String(Math.round(v)) },
      axisLine: { show: false },
      axisTick: { show: false },
    },
    dataZoom: [{ type: 'slider', bottom: 4, height: 18, showDetail: false }],
    series: [
      {
        name: '正面', type: 'line', smooth: true, showSymbol: true, symbolSize: 5,
        lineStyle: { color: '#52c41a', width: 2 },
        itemStyle: { color: '#52c41a' },
        areaStyle: { color: 'rgba(82,196,26,0.15)' },
        data: pos,
        markPoint: {
          symbolSize: 36,
          label: { fontSize: 10, color: '#fff' },
          tooltip: { show: false },
          data: posMarks,
        },
      },
      {
        name: '中立', type: 'line', smooth: true, showSymbol: true, symbolSize: 5,
        lineStyle: { color: '#8c8c8c', width: 2 },
        itemStyle: { color: '#8c8c8c' },
        areaStyle: { color: 'rgba(140,140,140,0.10)' },
        data: neu,
      },
      {
        name: '负面', type: 'line', smooth: true, showSymbol: true, symbolSize: 5,
        lineStyle: { color: '#ff4d4f', width: 2 },
        itemStyle: { color: '#ff4d4f' },
        areaStyle: { color: 'rgba(255,77,79,0.12)' },
        data: neg,
        markPoint: {
          symbolSize: 36,
          label: { fontSize: 10, color: '#fff' },
          tooltip: { show: false },
          data: negMarks,
        },
      },
    ],
  }, true)
}

watch(() => props.data, draw, { deep: true })
onMounted(() => { draw(); window.addEventListener('resize', () => chart?.resize()) })
onBeforeUnmount(() => { window.removeEventListener('resize', () => chart?.resize()); chart?.dispose() })
</script>

<style scoped>
.sentiment-chart-wrap {
  width: 100%;
  height: 100%;
}
.chart-el {
  width: 100%;
  height: 380px;
}
</style>
