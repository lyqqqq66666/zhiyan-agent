<template>
  <div class="header-content">
    <el-breadcrumb separator="/">
      <el-breadcrumb-item>{{ currentTitle }}</el-breadcrumb-item>
    </el-breadcrumb>

    <el-dropdown trigger="click">
      <span class="user-dropdown-link">
        <el-avatar :size="32" style="background-color: #66b1ff;">管</el-avatar>
        <span class="username">{{ adminStore.adminInfo.username || '未登录' }}</span>
        <el-icon class="el-icon--right"><arrow-down /></el-icon>
      </span>
      <template #dropdown v-if="adminStore.adminInfo.username">
        <el-dropdown-menu>
          <el-dropdown-item>个人中心</el-dropdown-item>
          <el-dropdown-item divided @click="handleLogout">退出登录</el-dropdown-item>
        </el-dropdown-menu>
      </template>
    </el-dropdown>
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import { ElMessageBox, ElMessage } from 'element-plus'
import { ArrowDown } from '@element-plus/icons-vue'
import { useAdminStore } from '@/stores/admin'
import { adminLogout } from '@/api/SecondApi/admin'

const router = useRouter()
const adminStore = useAdminStore()

// 定义props
const props = defineProps({
  currentTitle: {
    type: String,
    default: '首页'
  }
})

// 处理退出登录
const handleLogout = async () => {
  try {

    // 调用退出登录接口
    await adminLogout()

    ElMessage.success('已成功退出登录')

    // 跳转到登录页面
    router.push('/AdminLogin')
  } catch (error) {
    if (error !== 'cancel') {
      console.error('退出登录失败:', error)
      ElMessage.error('退出登录失败，请稍后重试')
    }
  }
}
</script>

<style scoped>
.header-content {
  height: 100%;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 30px;
}
:deep(.el-breadcrumb__inner) {
  font-size: 16px;
  font-weight: 600;
  color: #303133 !important;
}
.user-dropdown-link {
  display: flex;
  align-items: center;
  cursor: pointer;
  outline: none;
}
.username {
  margin-left: 10px;
  font-size: 14px;
  color: #303133;
}
</style>
