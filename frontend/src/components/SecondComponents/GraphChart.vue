<template>
  <div class="graph-container">
    <!-- 关系图切换器 -->
    <div class="graph-switch">
      <button
        v-for="(label, key) in { politics: '政治关系', economy: '经济关系', tech: '科技关系' }"
        :key="key"
        @click="activeGraphDomain = key"
        :class="['switch-btn', activeGraphDomain === key ? `active-${key}` : '']"
      >
        {{ label }}
      </button>
    </div>

    <!-- 图表容器 -->
    <div ref="chartRef" class="chart-wrapper"></div>

    <!-- 加载状态 -->
    <div v-if="isLoading" class="loading-wrapper">
      <Loader2 class="loading-icon" />
    </div>
  </div>
</template>

<script setup>
import { ref, watch, nextTick, onUnmounted } from 'vue';
import { Loader2 } from 'lucide-vue-next';
import * as echarts from 'echarts';


const props = defineProps({
  isOpen: Boolean,
  board: Object
});

const emit = defineEmits(['close']);

const chartRef = ref(null);
const isLoading = ref(true);
const activeGraphDomain = ref('politics');
let myChart = null;

// 简单的防抖函数实现
const useDebounce = (fn, delay) => {
  let timer = null;
  return (...args) => {
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => {
      fn.apply(this, args);
    }, delay);
  };
};

// 渲染关系图
const renderGraph = (domainKey) => {
  if (!myChart || !props.board) return;
  const chartData = props.board.chartData?.domainsData?.[domainKey];
  if (!chartData) return;

  const domainColors = { politics: '#00E5FF', economy: '#FFD700', tech: '#FF00FF' };
  const color = domainColors[domainKey];

  const option = {
    backgroundColor: 'transparent',
    animationDurationUpdate: 1500,
    tooltip: {
      trigger: 'item',
      backgroundColor: 'rgba(15,23,42,0.95)',
      borderColor: color,
      padding: 16,
      textStyle: { color: '#e2e8f0' },
      formatter: (p) => {
        if (p.dataType === 'node') {
          return `<div style="font-size:16px; font-weight:900; color:#fff">${p.data.name}</div>
                  <div style="font-size:12px; color:#94a3b8; margin-top:4px">影响力权重: <span style="font-size:14px; color:#fff">${p.data.value}</span></div>`;
        } else if (p.dataType === 'edge') {
          const s = p.data;
          const isCoop = s.type === 'coop';
          const typeLabel = isCoop ? '合作共赢' : '博弈竞争';
          const typeColor = isCoop ? '#10b981' : '#ef4444';

          let kwHtml = (s.keywords || []).map(k => `<span style="font-size:10px; background:#374151; color:#94a3b8; border: 1px solid #4b5563; padding:2px 4px; margin-right:4px; margin-bottom:4px; display:inline-block">${k}</span>`).join('');

          return `
            <div style="min-width:240px">
              <div style="font-size:12px; color:#94a3b8; text-transform:uppercase; letter-spacing:1px; margin-bottom:8px">${domainKey} RELATIONSHIP</div>
              <div style="font-size:16px; font-weight:900; color:#fff; display:flex; align-items:center; justify-content:space-between; margin-bottom:12px; border-bottom:1px solid #374151; padding-bottom:12px">
                <span>${s.source} ↔ ${s.target}</span>
                <span style="font-size:12px; background:${typeColor}20; color:${typeColor}; border: 1px solid ${typeColor}50">${typeLabel}</span>
              </div>

              <div style="display:grid; grid-template-columns:repeat(2, 1fr); gap:16px; margin-bottom:16px">
                <div>
                  <div style="font-size:12px; color:#94a3b8; margin-bottom:8px">互动强度</div>
                  <div style="font-size:24px; font-weight:900; color:#fff">${s.value}<span style="font-size:12px; color:#94a3b8; margin-left:4px">LV</span></div>
                </div>
                <div>
                  <div style="font-size:10px; color:#94a3b8; margin-bottom:8px">关系评分</div>
                  <div style="font-size:24px; font-weight:900; color:${color}">${s.score}<span style="font-size:12px; color:#94a3b8; margin-left:4px">/100</span></div>
                </div>
              </div>

              <div style="font-size:10px; color:#94a3b8; margin-bottom:8px">关键驱动因素</div>
              <div style="display:flex; flex-wrap:wrap; gap:4px">${kwHtml}</div>
            </div>
          `;
        }
      }
    },
    series: [{
      type: 'graph',
      layout: 'force',
      data: chartData.nodes.map(n => ({
        ...n, itemStyle: { color, shadowBlur:15, shadowColor:color }
      })),
      links: chartData.links.map(l => ({
        ...l, lineStyle: {
          width: l.lineStyle?.width * 2,
          curveness: l.lineStyle?.curveness || 0,
          type: l.type === 'coop'?'solid':'dashed',
          color,
          opacity: l.type==='coop'?0.7:0.3,
        }
      })),
      roam: true,
      label: { show:true, color:'#fff', fontSize:13, fontWeight:'bold' },
      force: { repulsion:1200, edgeLength:[100,300] },
      emphasis: { focus:'adjacency' },
    }]
  };
  myChart.setOption(option, true);
};

// 初始化图表
const initChart = async () => {
  if (!props.isOpen || !props.board) return;
  isLoading.value = true;

  await nextTick();
  if (myChart) myChart.dispose();
  myChart = echarts.init(chartRef.value);
  renderGraph(activeGraphDomain.value);

  isLoading.value = false;
};

// 监听切换
watch(activeGraphDomain, () => {
  if (myChart) renderGraph(activeGraphDomain.value);
});

// 提取resize函数，避免重复添加/移除事件监听器，并使用防抖优化性能
const handleResize = useDebounce(() => {
  myChart?.resize();
}, 300);

// 监听显示/隐藏
watch(() => props.isOpen, (val) => {
  if (val) {
    initChart();
    window.addEventListener('resize', handleResize);
  } else {
    window.removeEventListener('resize', handleResize);
    if(myChart) {
      myChart?.dispose();
      myChart = null;
    }
  }
});

onUnmounted(() => {
  window.removeEventListener('resize', handleResize);
  if(myChart) {
    myChart.dispose();
    myChart = null;
  }
});
</script>

<style scoped>
.graph-container {
  width: 100%;
  height: 100%;
  position: relative;
  background: #0f172a;
}

/* 切换器 */
.graph-switch {
  position: absolute;
  top: 20px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 10;
  background: rgba(30,41,59,0.8);
  padding: 8px;
  border-radius: 16px;
  display: flex;
  gap: 8px;
}

.switch-btn {
  padding: 8px 20px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: #94a3b8;
  font-weight: bold;
  cursor: pointer;
  transition: 0.3s;
}

.switch-btn:hover { color: #fff; }
.active-politics { background: #00E5FF; color: #000; }
.active-economy { background: #FFD700; color: #000; }
.active-tech { background: #FF00FF; color: #fff; }

/* 图表 */
.chart-wrapper {
  width: 100%;
  height: 100%;
}

/* 加载 */
.loading-wrapper {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(15,23,42,0.5);
}

.loading-icon {
  width: 40px;
  height: 40px;
  color: #00E5FF;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
