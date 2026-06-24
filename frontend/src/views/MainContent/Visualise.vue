<template>
  <div class="common-layout">
    <el-container class="el-container">
      <el-header class="el-header">
        <HeaderBar />
      </el-header>
      <el-container class="son-container">
        <el-aside class="custom-aside" v-if="token">
          <CategorySidebar
            :categories="categories"
            :selected-category="selectedCategory"
            @add-category="handleAddCategory"
            @select-category="selectedCategory = $event"
            @rename="handleRename"
            @delete="handleDelete"
          />
        </el-aside>
        <el-main class="custom-main">
          <el-button type="primary" class="visualise-agent-entry" @click="agentDrawerVisible = true">
            解释图表
          </el-button>
          <el-scrollbar>
            <el-row :gutter="50">
              <el-col
                v-for="item in filteredDashboards"
                :key="item.id"
                :xs="24" :sm="12" :md="8" :lg="8" :xl="6"
                class="dashboard-col"
              >
                <DashboardCard
                  :id="item.id"
                  :title="item.title"
                  :tags="item.tags"
                  :image="item.image"
                  @preview="handlePreview(item)"
                />
              </el-col>
            </el-row>
          </el-scrollbar>
        </el-main>
      </el-container>
    </el-container>
  </div>
  <div class="dashboard-detail-wrapper" :class="{ 'fullscreen': isFullscreen }">
    <DashboardDetail
      ref="dashboardDetailRef"
      :visible="isFullscreen"
      :dashboard-data="selectedDashboard"
      @close="handleCloseDetail"
    />
  </div>
  <ContextAgentDrawer
    v-model="agentDrawerVisible"
    title="图表解释助手"
    subtitle="我会结合当前可视化看板，生成图表解读和可放入报告的结论。"
    page-context="visualise"
    :context-payload="agentContextPayload"
    :quick-prompts="visualisePrompts"
    empty-title="图表解释助手已就绪"
    empty-description="打开某个看板后，可以让我解释图表、总结异常点或生成报告段落。"
  />
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { storeToRefs } from 'pinia'
import HeaderBar from '@/components/HeaderBar.vue'
import CategorySidebar from '@/components/SecondComponents/Categorysidebar.vue'
import DashboardCard from '@/components/SecondComponents/Dashboardcard.vue'
import DashboardDetail from '@/components/SecondComponents/DashboardDetail.vue'
import ContextAgentDrawer from '@/components/Agent/ContextAgentDrawer.vue'
import { useUserStore } from '@/stores/users'
import { dashboards, domains, refreshNetworkGraphData } from '@/stores/mockData'
// 导入图片资源
import networkGraph from '@/assets/Network-Graph.jpg'
import themeRiver from '@/assets/Theme-River.jpg'
import cnEnComparison from '@/assets/Cn-En-Comparison.jpg'
import confidenceIndex from '@/assets/confidence-index.jpg'

const userStore = useUserStore()
const { token } = storeToRefs(userStore)

// 状态管理
const selectedCategory = ref('all');
const isFullscreen = ref(false);
const selectedDashboard = ref<DashboardItem | null>(null);
const dashboardDetailRef = ref();
const agentDrawerVisible = ref(false);
const visualisePrompts = [
  '解释当前图表的主要结论',
  '帮我生成可写入报告的图表段落',
  '这个图表有哪些异常点？',
  '推荐下一步分析动作',
];
const agentContextPayload = computed(() => ({
  dashboard_id: selectedDashboard.value?.id,
  dashboard_title: selectedDashboard.value?.title,
  selected_category: selectedCategory.value,
}));

// 标签数据
const categories = ref(domains);
// 仪表盘数据
const dashboardData = ref(dashboards.map(item => {
  switch (item.id) {
    case 1: return { ...item, image: networkGraph, tags: ['国际关系'] };
    case 2: return { ...item, image: themeRiver, tags: ['国际关系'] };
    case 3: return { ...item, image: cnEnComparison, tags: ['宏观经济'] };
    case 4: return { ...item, image: confidenceIndex, tags: ['宏观经济'] };
    default: return { ...item, image: '', tags: [] };
  }
}));

// 根据选中分类过滤数据
const filteredDashboards = computed(() => {
  if (selectedCategory.value === 'all') {
    return dashboardData.value;
  }
  return dashboardData.value.filter(item => item.domainId === selectedCategory.value);
});

onMounted(async () => {
  const networkData = await refreshNetworkGraphData();
  if (networkData && networkData.domainsData) {
    const idx = dashboardData.value.findIndex(item => item.id === 1);
    if (idx !== -1) {
      dashboardData.value[idx].chartData = { domainsData: networkData.domainsData };
    }
  }
});

interface Category {
  id: string;
  name: string;
}

interface DashboardItem {
  id: number;
  domainId: string;
  title: string;
  type: string;
  description: string;
  chartData: any;
  image: string;
  tags: string[];
}

// 处理添加分类
const handleAddCategory = () => {
  console.log('添加分类');
};

// 处理重命名分类
const handleRename = (cat: Category) => {
  console.log('重命名', cat.name);
};

// 处理删除分类
const handleDelete = (cat: Category) => {
  console.log('删除', cat.name);
};

// 处理预览仪表盘
const handlePreview = (item: DashboardItem) => {
  selectedDashboard.value = item;
  isFullscreen.value = true;
};

// 处理关闭详情
const handleCloseDetail = () => {
  isFullscreen.value = false;
  setTimeout(() => {
    selectedDashboard.value = null;
  }, 300); // 等待动画完成
};
</script>

<style scoped>
.common-layout {
  width: 100vw;
  min-height: 100vh;
}
.el-header {
  background-color: #f5f5f5;
  color: #374151;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  flex-shrink: 0;
  z-index: 100;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}
.el-container {
  height: 100%;
}
.son-container {
  background-image: url('@/assets/main.jpg');
  background-position: center center;
  background-size: cover;
  background-attachment: fixed;
}
.custom-aside {
  background-color: rgba(255, 255, 255, 0.7);
  border-right: 1px solid #e4e7ed;
  padding: 20px;
  display: flex;
  flex-direction: column;
  width: 16vw;
}

/* 右侧内容样式 */
.custom-main {
  padding: 24px;
  background-color: transparent;
  position: relative;
}
.visualise-agent-entry {
  position: absolute;
  right: 34px;
  top: 24px;
  z-index: 12;
  box-shadow: 0 10px 24px rgba(37, 99, 235, 0.22);
}
.dashboard-col {
  margin-bottom: 24px;
}

/* 全屏容器样式 */
.dashboard-detail-wrapper {
  position: fixed;
  top: 0;
  left: 0;
  width: 100vw;
  height: 100vh;
  z-index: 2000;
  opacity: 0;
  visibility: hidden;
  transition: all 0.3s ease;
}

.dashboard-detail-wrapper.fullscreen {
  opacity: 1;
  visibility: visible;
}
</style>
