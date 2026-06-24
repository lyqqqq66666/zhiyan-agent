<template>
  <div class="common-layout">
    <el-container class="el-container">
      <el-header class="el-header">
        <HeaderBar />
      </el-header>
      <el-main class="el-main">
        <!-- Step 1: Intro -->
        <div v-if="step === 1" class="step-container intro-step">
          <div class="intro-content">
            <h1 class="main-title">面向文科研究的学术能力训练平台</h1>
            <p class="sub-title">聚焦文献研读、研究设计、数据分析与学术表达，提供系统化智能训练支持</p>
            <el-button
              type="primary"
              size="large"
              class="enter-btn"
              @click="router.push('/Analyse')"
            >
              进入数据分析
            </el-button>

            <div class="analysis-agent-panel">
              <div class="agent-panel-header">
                <span class="agent-mark">析</span>
                <div>
                  <strong>分析助手</strong>
                  <p>推荐算法、解释参数，不改变原有分析入口。</p>
                </div>
              </div>
              <div class="agent-suggestion">
                选择知识库后，我可以根据文本数量、主题分布和研究目标，推荐 K-Means、DBSCAN、情感分析或社会网络分析。
              </div>
              <div class="agent-actions">
                <el-button size="small" type="primary" plain @click="agentDrawerVisible = true">
                  推荐分析方法
                </el-button>
                <el-button size="small" @click="router.push('/Analyse')">进入配置</el-button>
              </div>
            </div>

            <!-- Analysis Feature Cards -->
            <div class="analysis-cards">
              <div v-for="(card, index) in featureCards" :key="index" class="feature-card">
                <div class="card-icon">
                  <!-- Use an image if card.icon is provided, otherwise show placeholder -->
                  <img v-if="card.icon" :src="card.icon" class="actual-icon" />
                  <div v-else class="icon-placeholder"></div>
                </div>
                <h3 class="card-title">{{ card.title }}</h3>
                <p class="card-desc">{{ card.desc }}</p>
              </div>
            </div>
          </div>
        </div>
      </el-main>
    </el-container>
    <ContextAgentDrawer
      v-model="agentDrawerVisible"
      title="分析助手"
      subtitle="我会基于当前知识库、算法和研究目标推荐分析方法与参数。"
      page-context="analyze"
      :context-payload="{ source: 'data-analyse-entry' }"
      :quick-prompts="analysisPrompts"
      empty-title="分析助手已就绪"
      empty-description="你可以让我推荐算法、解释参数，或把分析结果整理成报告结论。"
    />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import HeaderBar from '@/components/HeaderBar.vue'
import router from '@/router'
import icon1 from '@/assets/2.svg'
import icon2 from '@/assets/3.svg'
import icon3 from '@/assets/4.svg'
import icon4 from '@/assets/1.svg'
import icon5 from '@/assets/5.svg'
import ContextAgentDrawer from '@/components/Agent/ContextAgentDrawer.vue'
// TIP: For local images in Vite/Vue, you can use:
// import icon1 from '@/assets/icons/clustering.png'
// or: new URL('@/assets/icons/clustering.png', import.meta.url).href

const step = ref(1)
const agentDrawerVisible = ref(false)
const analysisPrompts = [
  '我应该选择哪种分析方法？',
  '帮我解释 K-Means 和 DBSCAN 的区别',
  '如何设置聚类参数？',
  '分析完成后怎么写报告结论？',
]

const featureCards = ref([
  {
    title: '聚类分析',
    desc: '智能识别文本中的主题集群及特征差异',
    icon: icon1, // Add your image path here, e.g., '/images/clustering.png'
  },
  {
    title: '回归分析',
    desc: '揭示变量间的统计学关系及预测趋势',
    icon: icon2,
  },
  // {
  //   title: '相似度检测',
  //   desc: '智能识别相似文献与重复研究内容',
  //   icon: icon3,
  // },
  {
    title: '情感分析',
    desc: '快速分析文本中的情感倾向与观点立场',
    icon: icon4,
  },
  {
    title: '社会网络分析',
    desc: '挖掘文本中的主体关系与互动网络，辅助开展区域国别、政治传播等议题研究',
    icon: icon5,
  },
])
</script>

<style scoped>
.common-layout {
  width: 100vw;
  height: 100vh;
  display: flex;
  flex-direction: column;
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
  padding: 0;
}

.el-container {
  height: 100%;
}

.el-main {
  padding: 0;
  overflow: hidden;
  position: relative;
  background-color: #f0f2f5;
}

.step-container {
  width: 100%;
  height: 100%;
  position: relative;
}

/* Intro Step Styles */
.intro-step {
  background-image: url('@/assets/ana.jpg');
  background-size: cover;
  background-position: center;
  display: flex;
  align-items: center;
  justify-content: center;
}

.intro-content {
  text-align: center;
  width: 90%;
  max-width: 1400px;
  position: relative;
}

.main-title {
  font-size: 2.5rem;
  font-weight: bold;
  color: #1f2937;
  margin-bottom: 10px;
  letter-spacing: 2px;
}

.sub-title {
  font-size: 1.25rem;
  color: #4b5563;
  margin-bottom: 30px;
}

.enter-btn {
  width: 220px;
  height: 54px;
  font-size: 1.1rem;
  border-radius: 27px;
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%);
  border: none;
  box-shadow: 0 4px 15px rgba(37, 99, 235, 0.3);
  margin-bottom: 60px;
  transition:
    transform 0.2s,
    box-shadow 0.2s;
}

.enter-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(37, 99, 235, 0.4);
}

.analysis-agent-panel {
  position: absolute;
  top: 96px;
  right: 0;
  width: 330px;
  text-align: left;
  padding: 16px;
  border-radius: 16px;
  border: 1px solid rgba(214, 226, 242, 0.92);
  background: rgba(255, 255, 255, 0.82);
  box-shadow: 0 16px 38px rgba(15, 23, 42, 0.14);
  backdrop-filter: blur(14px);
}

.agent-panel-header {
  display: flex;
  align-items: center;
  gap: 10px;
}

.agent-mark {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: #eaf2ff;
  color: #2563eb;
  font-weight: 800;
}

.agent-panel-header strong {
  color: #1f2937;
  font-size: 16px;
}

.agent-panel-header p {
  margin: 3px 0 0;
  color: #607085;
  font-size: 12px;
}

.agent-suggestion {
  margin-top: 12px;
  color: #4b5563;
  font-size: 13px;
  line-height: 1.7;
}

.agent-actions {
  display: flex;
  gap: 8px;
  margin-top: 12px;
}

/* Analysis Cards Styles */
.analysis-cards {
  display: flex;
  justify-content: center;
  gap: 20px;
  width: 100%;
  padding: 20px 0;
}

.feature-card {
  flex: 1;
  max-width: 240px;
  height: 320px;
  background: rgba(255, 255, 255, 0.2);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(255, 255, 255, 0.3);
  border-radius: 16px;
  padding: 30px 20px;
  display: flex;
  flex-direction: column;
  align-items: center;
  transition:
    transform 0.3s ease,
    background 0.3s ease;
}

.feature-card:hover {
  transform: translateY(-10px);
  background: rgba(255, 255, 255, 0.3);
}

.card-icon {
  width: 60px;
  height: 60px;
  background: rgba(59, 130, 246, 0.2);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 25px;
}

.icon-placeholder {
  width: 30px;
  height: 30px;
  /* border: 2px solid #3b82f6; */
  border-radius: 4px;
  opacity: 0.7;
}

.actual-icon {
  width: 60px;
  height: 60px;
  object-fit: contain;
}

.card-title {
  font-size: 1.5rem;
  font-weight: 600;
  color: #111827;
  margin-bottom: 15px;
}

.card-desc {
  font-size: 0.95rem;
  color: #4b5563;
  line-height: 1.6;
  text-align: center;
}

/* Adjustments for different card icon styles as per design */
.feature-card:nth-child(2) .icon-placeholder {
  border-radius: 50%;
}
.feature-card:nth-child(3) .icon-placeholder {
  transform: rotate(45deg);
}
.feature-card:nth-child(4) .icon-placeholder {
  height: 15px;
}

@media (max-width: 1100px) {
  .analysis-agent-panel {
    position: static;
    width: min(100%, 420px);
    margin: 0 auto 24px;
  }
}
</style>
