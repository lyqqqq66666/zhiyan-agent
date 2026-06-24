<template>
  <div class="sidebar-wrapper">
    <div class="logo-container">
      <img
        src="/src/assets/weblogo.png"
        style="width: 40px; height: 40px; margin-right: 5px"
        alt=""
      />
      <div>
        <h1>知砚</h1>
        <p>后台管理系统</p>
      </div>
    </div>

    <el-menu
      :default-active="activeIndex"
      class="custom-menu"
      :border="false"
      @select="handleMenuSelect"
    >
      <el-menu-item index="1">首页</el-menu-item>
      <el-menu-item index="2">用户管理</el-menu-item>
      <el-menu-item index="3">违规文章管理</el-menu-item>
      <el-menu-item index="4">违规词设置</el-menu-item>
      <el-menu-item index="5">定时爬取设置</el-menu-item>
      <el-menu-item index="6">文章管理</el-menu-item>
      <el-menu-item index="7">🤖 爬虫智能体监控</el-menu-item>
    </el-menu>
  </div>
</template>

<script setup>
import { ref } from 'vue'

// 当前激活的菜单项
const activeIndex = ref('1')

// 处理菜单选择
const emit = defineEmits(['menu-select'])

const handleMenuSelect = (index) => {
  activeIndex.value = index
  emit('menu-select', index)
}
</script>

<style scoped>
.sidebar-wrapper {
  display: flex;
  flex-direction: column;
  height: 100%;
}
.logo-container {
  margin-right: auto;
  color: #1f2937;
  line-height: 1.2rem;
  text-align: start;
  padding: 20px;
  margin-bottom: 10px;
  display: flex;
  align-items: center;
}
.logo-container h1 {
  font-weight: 700;
}
.logo-container p {
  font-size: 12px;
  color: #888;
}

.custom-menu {
  border-right: none;
}
.custom-menu .el-menu-item {
  height: 44px;
  line-height: 44px;
  margin: 8px 16px;
  border-radius: 6px;
  color: #606266;
}
.custom-menu .el-menu-item.is-active {
  background-color: #ecf5ff; /* 浅蓝色背景 */
  color: #303133;
  font-weight: bold;
}
.custom-menu .el-menu-item:hover {
  background-color: #f5f7fa;
}
</style>
