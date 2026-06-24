<template>
  <el-menu
    :default-active="activeIndex"
    class="el-menu-demo"
    mode="horizontal"
    :ellipsis="false"
    @select="handleSelect"
    router
  >
    <el-menu-item class="left-item">
      <img
        src="/src/assets/weblogo.png"
        style="width: 40px; height: 40px; margin-right: 5px"
        alt=""
      />
      <div>
        <h1>知砚</h1>
        <p>IntelliResearch</p>
      </div>
      </el-menu-item
    >
    <el-menu-item index="/" class="right-item">首页</el-menu-item>
    <el-menu-item index="/data-collect" class="right-item">数据采集</el-menu-item>
    <el-menu-item index="/data-analyse" class="right-item">数据分析</el-menu-item>
    <el-menu-item index="/visualise" class="right-item">可视化</el-menu-item>
    <el-sub-menu index="/datareport">
      <template #title>报告生成</template>
      <el-menu-item index="/datareport/preview" class="submenu-item">报告预览</el-menu-item>
      <div class="submenu-divider"></div>
      <el-menu-item index="/datareport/history">历史报告</el-menu-item>
    </el-sub-menu>
    <el-menu-item index="/about-zhiyan" class="right-item">关于知砚</el-menu-item>
    <el-menu-item index="/login" class="right-item" v-if="!isLogin">登录</el-menu-item>
    <el-menu-item index="/personalcenter" class="right-item" v-if="isLogin"
      ><img src="/src/assets/用户.svg" style="width: 25px; height: 25px" alt=""
    /></el-menu-item>
  </el-menu>
</template>
<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useRoute } from 'vue-router'
import { useUserStore } from '@/stores/users'
const route = useRoute()
// console.log(localStorage.getItem('token'))
const activeIndex = ref(route.path)
const handleSelect = (key: string, keyPath: string[]) => {
  console.log(key, keyPath)
}
const userStore = useUserStore()
const isLogin = computed(() => {
  return localStorage.getItem('loginstate')
})
</script>
<style scoped>
.el-menu-demo {
  background-color: #f5f5f5;
  border: none; /* 去掉底部边框 */
  width: 100%;
  position: absolute;
  min-width: 880px;
}
.left-item {
  margin-right: auto;
  color: #1f2937;
  line-height: 1.3rem;
  text-align: start;
  padding: 0 1rem;
  display: flex;
  align-items: center;
}
.left-item h1 {
  font-weight: 700;
}
.left-item p {
  font-weight: 600;
}
.right-item {
  font-weight: 500;
  color: #374151;
  padding: 0 2rem;
}
:deep(.el-sub-menu:hover) {
  background-color: #ecf5ff;
}
:deep(.el-sub-menu__title) {
  padding: 0 2rem;
}
:deep(.el-sub-menu__title:hover) {
  background-color: transparent !important;
}
:deep(.el-sub-menu__title .el-sub-menu__icon-arrow) {
  display: none;
}
:deep(.el-sub-menu.is-active > .el-sub-menu__title) {
  color: #409eff !important;
}
.submenu-divider {
  height: 1px;
  background-color: #307ef3;
  margin: 5px 10px;
}
</style>
