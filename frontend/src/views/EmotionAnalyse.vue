<template>
  <div class="common-layout">
    <el-container class="el-container">
      <el-header class="el-header">情感分析结果</el-header>
      <el-main class="el-main">
        <div style="height: 100%">
          <el-splitter>
            <el-splitter-panel size="40%" min="30%">
              <div class="demo-panel">
                <EmotionAnalyseInput />
              </div>
            </el-splitter-panel>
            <el-splitter-panel min="40%">
              <div class="demo-panel">
                <div class="Chart" style="height: 40%; width: 100%">
                  <RingEmotion :data="emotiondata" />
                </div>
                <div
                  class="Chart"
                  style="height: 40%; width: 100%; display: flex; justify-content: center"
                >
                  <HistogramVisualise :data="emotiondata" />
                </div>
              </div>
            </el-splitter-panel>
          </el-splitter>
        </div>
      </el-main>
    </el-container>
  </div>
</template>
<script setup>
import { ref } from 'vue'
import EmotionAnalyseInput from '@/components/EmotionAnalyse-input.vue'
import RingEmotion from '@/components/RingEmotion.vue'
import HistogramVisualise from '@/components/HistogramVisualise.vue'
const emotiondata = ref([
  { value: 30, name: 'positive' },
  { value: 20, name: 'negative' },
  { value: 50, name: 'neutral' },
])
</script>
<style scoped>
.common-layout {
  width: 100vw;
  min-height: 100vh;
  background-color: white;
}
.el-header {
  color: #374151;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 600;
  font-size: 1.2rem;
  flex-shrink: 0; /* 防止头部被压缩 */
  z-index: 100; /* 确保头部在最上层 */
}
.el-main {
  padding-top: 0;
}
.el-container {
  height: 100%;
}
.demo-panel {
  display: flex;
  align-items: center;
  flex-direction: column;
  align-items: center;
  height: 100vh;
  width: 100%;
  position: relative;
}
</style>
