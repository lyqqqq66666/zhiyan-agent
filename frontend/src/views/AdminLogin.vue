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
            <h1>你好，管理员</h1>
            <el-form class="el-form" label-position="left">
              <el-form-item class="el-form-item">
                <el-input
                  v-model="loginForm.username"
                  type="text"
                  id="username"
                  style="width: 330px"
                  placeholder="管理员账号"
                />
              </el-form-item>
              <el-form-item class="el-form-item">
                <el-input
                  v-model="loginForm.password"
                  type="password"
                  id="password"
                  style="width: 330px"
                  placeholder="密码"
                  show-password
                />
              </el-form-item>
              <el-form-item class="el-form-item">
                <el-button type="primary" class="login-btn" @click="handleLogin" :loading="loading">登录</el-button>
              </el-form-item>
            </el-form>
            <p class="backtips" @click="Backtolog">返回用户登录</p>
          </div>
        </div>
      </el-main>
    </el-container>
  </div>
</template>
<script setup>
import { useRouter } from 'vue-router'
import { ref, reactive } from 'vue'
import { ElMessage } from 'element-plus'
import HeaderBar from '@/components/HeaderBar.vue'
import { adminLogin } from '@/api/SecondApi/admin'
import { useAdminStore } from '@/stores/admin'

const router = useRouter()
const adminStore = useAdminStore()
const loading = ref(false)

// 登录表单数据
const loginForm = reactive({
  username: '',
  password: ''
})

// 返回用户登录
const Backtolog = () => {
  router.push('/Login')
}

// 处理登录
const handleLogin = async () => {
  // 表单验证
  if (!loginForm.username) {
    ElMessage.warning('请输入管理员账号')
    return
  }
  if (!loginForm.password) {
    ElMessage.warning('请输入密码')
    return
  }

  loading.value = true
  try {
    // 调用登录接口
    const res = await adminLogin(loginForm)

    if (res.code === 200) {
      ElMessage.success('登录成功')
      // 跳转到管理员页面
      router.push('/Admin')
    } else {
      ElMessage.error(res.message || '登录失败')
    }
  } catch (error) {
    console.error('登录错误:', error)
    ElMessage.error('登录失败，请检查账号密码')
  } finally {
    loading.value = false
  }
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
}
.el-form {
  display: flex;
  justify-content: center;
  align-items: center;
  flex-direction: column;
  margin: 40px 0 0 0;
  width: 100%;
  box-sizing: border-box;
}
.el-form-item {
  margin-bottom: 30px;
}
:deep(.el-input__wrapper) {
  width: 390px;
  height: 38px;
  opacity: 1;
  border-radius: 20px; /* 数值越大越圆 */
  padding: 3px 20px; /* 左右内边距 */
}
:deep(.login-btn) {
  width: 330px; /* 和输入框同宽 */
  height: 38px; /* 和输入框同高 */
  border-radius: 20px; /* 同款圆角 */
  font-size: 16px;
}
.backtips {
  cursor: pointer;
  font-size: 14px;
}
.backtips:hover {
  color: #409eff;
}
</style>
