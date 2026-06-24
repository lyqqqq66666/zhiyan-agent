<template>
  <div class="dashboard-detail">
    <!-- 顶部区域 -->
    <div class="detail-header">
      <div class="header-left">
        <h2 class="detail-title">{{ title }}</h2>
        <div class="detail-tags">
          <el-tag
            v-for="tag in tags"
            :key="tag"
            size="small"
            type="info"
          >
            {{ tag }}
          </el-tag>
        </div>
      </div>
      <div class="header-right">
        <el-button circle @click="handleClose">
          <el-icon><Close /></el-icon>
        </el-button>
      </div>
    </div>

    <!-- 中间内容区域 -->
    <div class="detail-content">
      <div class="content-chart">
        <div class="chart-container">
          <GraphChart
            :is-open="visible"
            :board="dashboardData"
            @close="handleClose"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { Close } from '@element-plus/icons-vue'

import GraphChart from './GraphChart.vue'
// 定义props
interface DashboardData {
  id: number;
  title: string;
  tags: string[];
  image: string;
  type: string;
  chartData: {
    domainsData: {
      politics: any;
      economy: any;
      tech: any;
    }
  };
}

const props = defineProps({
  visible: {
    type: Boolean,
    default: false
  },
  dashboardData: {
    type: Object as () => DashboardData | null,
    default: null
  }
})

// 定义emit
const emit = defineEmits(['close'])

// 组件数据
const title = computed(() => props.dashboardData?.title)
const tags = computed(() => props.dashboardData?.tags)

// 事件处理
const handleClose = () => {
  emit('close')
}
</script>

<style lang="scss" scoped>
.dashboard-detail {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  background-color: #ffffff;
  position: relative;

  // 顶部区域样式
  .detail-header {
    padding: 20px 30px;
    // border-bottom: 1px solid #e4e7ed;
    display: flex;
    justify-content: space-between;
    align-items: center;
    color: #fff;
    background-color: transparent;
    position: absolute;
    z-index: 10;
    width: 100%;
    margin: 20px;
    .header-left {
      flex: 1;
      .detail-title {
        margin: 0 0 12px 0;
        font-size: 24px;
        font-weight: 600;
      }
      .detail-tags {
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
      }
    }
    .header-right {
      display: flex;
      align-items: center;
      margin-right: 40px;
    }
  }

  // 中间内容区域样式
  .detail-content {
    flex: 1;
    padding: 24px;
    overflow: hidden;
    .content-chart {
      width: 100%;
      height: 100%;
      min-height: 400px;
      .chart-container {
        width: 100%;
        height: 100%;
        background-color: #f5f7fa;
        border-radius: 8px;
        overflow: hidden;
      }
    }
  }
}
</style>
