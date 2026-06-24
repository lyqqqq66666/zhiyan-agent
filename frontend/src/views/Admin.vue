<template>
  <el-container class="admin-layout">
    <el-aside class="aside-container">
      <AdminSideBar @menu-select="handleMenuSelect" />
    </el-aside>

    <el-container class="main-container">
      <el-header class="header-container">
        <AdminHeaderBar :current-title="currentTitle" />
      </el-header>

      <el-main class="content-wrapper">
        <AdminContent v-if="currentMenu === '1'" />
        <AdminUsersManage v-else-if="currentMenu === '2'" />
        <div v-else-if="currentMenu === '3'" class="placeholder-content">
          <el-empty description="违规文章管理功能开发中" />
        </div>
        <div v-else-if="currentMenu === '4'" class="placeholder-content">
          <el-empty description="违规词设置功能开发中" />
        </div>
        <div v-else-if="currentMenu === '5'" class="placeholder-content">
          <el-empty description="定时爬取设置功能开发中" />
        </div>
        <div v-else-if="currentMenu === '6'" class="placeholder-content">
          <el-empty description="文章管理功能开发中" />
        </div>
        <AdminHermesMonitor v-else-if="currentMenu === '7'" />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { ref } from 'vue'
import AdminSideBar from '@/components/Admin/AdminSideBar.vue'
import AdminHeaderBar from '@/components/Admin/AdminHeaderBar.vue'
import AdminContent from '@/components/Admin/AdminContent.vue'
import AdminUsersManage from '@/components/Admin/AdminUsersManage.vue'
import AdminHermesMonitor from '@/components/Admin/AdminHermesMonitor.vue'

// 当前选中的菜单项
const currentMenu = ref('1')

// 当前标题
const currentTitle = ref('首页')

// 菜单标题映射
const menuTitleMap = {
  '1': '首页',
  '2': '用户管理',
  '3': '违规文章管理',
  '4': '违规词设置',
  '5': '定时爬取设置',
  '6': '文章管理',
  '7': '爬虫智能体监控'
}

// 处理菜单选择
const handleMenuSelect = (index) => {
  currentMenu.value = index
  currentTitle.value = menuTitleMap[index]
}
</script>

<style scoped>
.admin-layout {
  height: 100%;
  width: 100%;
  background-color: #f5f7fa;
}
.aside-container {
  background-color: #ffffff;
  border-right: 1px solid #ebeef5;
  overflow: hidden;
  height: 100%;
  width: 240px;
}
.main-container {
  display: flex;
  flex-direction: column;
  height: 100%;
  width: calc(100vw - 10px);
}
.header-container {
  height: 60px;
  background-color: #ffffff;
  border-bottom: 1px solid #ebeef5;
  padding: 0;
  flex-shrink: 0;
}
.content-wrapper {
  padding: 24px;
  width: calc(100vw - 240px);
  height: calc(100vh - 60px);
}
</style>
