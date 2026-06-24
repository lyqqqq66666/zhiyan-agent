<template>
  <div class="text-center">
    <h1 class="text-4xl">面向文科研究的学术能力训练平台</h1>
    <p class="text-lg">聚焦文献研读、研究设计、数据分析与学术表达，提供系统化智能训练支持</p>
    <div class="card-container">
      <el-card
        class="el-card"
        style="max-width: 480px"
        shadow="hover"
        @click="router.push('/data-collect')"
      >
        <h3 class="card-title">数据采集</h3>
        <p>配置爬虫、导入外部数据（CSV/PDF），并进行数据清洗与格式化。</p>
      </el-card>
      <el-card
        class="el-card"
        style="max-width: 480px"
        shadow="hover"
        @click="router.push('/data-analyze')"
      >
        <h3 class="card-title">数据分析</h3>
        <p>利用机器学习算法对数据进行深度分析，挖掘潜在价值。</p>
      </el-card>
      <el-card
        class="el-card"
        style="max-width: 480px"
        shadow="hover"
        @click="router.push('/visualise')"
      >
        <h3 class="card-title">可视化展示</h3>
        <p>将分析结果以图表形式直观展示，支持多种图表类型。</p>
      </el-card>
    </div>
  </div>
</template>
<script setup lang="ts">
import router from '@/router'
</script>

<style scoped>
.text-4xl {
  font-size: 2.25rem; /* Tailwind CSS text-4xl */
  line-height: 2.5rem; /* Tailwind CSS leading-10 */
  font-weight: 800; /* Tailwind CSS font-bold */
  color: rgb(17 24 39 / var(--tw-text-opacity, 1));
}
.text-center {
  padding: 1rem 3rem;
  display: flex;
  justify-content: center;
  align-items: center;
  flex-direction: column;
}
.text-lg {
  line-height: 1.75rem; /* Tailwind CSS leading-7 */
  margin-top: 0.5rem; /* Tailwind CSS mt-2 */
  color: rgb(55 65 81 / var(--tw-text-opacity, 1));
}
.card-container {
  width: 100%;
  max-width: 1200px;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 1.5rem;
  margin-top: 3.5rem;
}

.el-card {
  border-radius: 0.5rem; /* Tailwind CSS rounded-lg */
}

.card-title {
  font-size: 1.25rem; /* Tailwind CSS text-xl */
  font-weight: 700; /* Tailwind CSS font-bold */
  margin-bottom: 0.75rem; /* Tailwind CSS mb-3 */
  color: rgb(17 24 39 / var(--tw-text-opacity, 1));
}
</style>
