<template>
  <div class="common-layout">
    <el-container class="el-container">
      <el-header class="el-header">
        <HeaderBar />
      </el-header>
      <el-main class="el-main">
        <div class="main-container">
          <div class="img-container"></div>
          <div class="register-container">
            <h1>用户注册</h1>
            <Register />
            <p class="backtips" @click="Backtolog">已有账户,返回</p>
          </div>
        </div>
      </el-main>
    </el-container>
  </div>
</template>
<script setup>
import Register from '@/components/Register.vue'
import { useRouter } from 'vue-router'
import { ref } from 'vue'
import HeaderBar from '@/components/HeaderBar.vue'
const router = useRouter()
const Backtolog = () => {
  router.push('/Login')
}
</script>
<style scoped>
.common-layout {
  width: 100vw;
  min-height: 100vh;
}
.el-header {
  background-color: #f5f5f5; /* 测试可见效果 */
  color: #374151;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  flex-shrink: 0; /* 防止头部被压缩 */
  z-index: 100; /* 确保头部在最上层 */
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1); /* 添加阴影效果 */
}
.el-container {
  height: 100%; /* 让容器继承父级高度 */
}
.el-main {
  background-color: #f5f5f5; /* 测试可见效果 */
  display: flex;
  justify-content: center;
  align-items: center;
  padding: 0;
}
.main-container {
  display: flex;
  height: 100vh;
  width: 100vw;
  background-image: url('@/assets/login.jpg');
  background-size: cover;
  background-position: center;
  background-repeat: no-repeat;
}
.img-container {
  width: 50%;
}
.register-container {
  min-width: 400px;
  min-height: 400px;
  width: 543px;
  height: 603px;
  padding: 20px;
  background-color: #ffffff;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
  border-radius: 8px;
  height: 70%;
  margin-top: 50px;
  margin-left: 80px;
  background: rgba(255, 255, 255, 0);
  backdrop-filter: blur(100px);
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  overflow: hidden;
}
.title {
  color: #1a1a1a;
  font-size: 20px;
  font-weight: 600;
  margin-bottom: 8px;
}
.backtips {
  cursor: pointer;
  font-size: 14px;
  color: #1a1a1a;
}
.backtips:hover {
  color: #409eff;
}
</style>
