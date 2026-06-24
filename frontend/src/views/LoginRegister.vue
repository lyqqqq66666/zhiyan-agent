<template>
  <div class="common-layout">
    <el-container class="el-container">
      <el-header class="el-header">
        <HeaderBar />
      </el-header>
      <el-main class="el-main">
        <div class="container">
          <div class="img-container"></div>
          <div class="form-container">
            <el-tabs
              v-model="activeName"
              class="demo-tabs"
              @tab-click="handleClick"
              :stretch="true"
            >
              <el-tab-pane label="密码登录" name="login">
                <el-form class="el-form" label-position="left">
                  <el-form-item class="el-form-item" label="">
                    <el-input
                      v-model="phone"
                      type="text"
                      id="login-username"
                      style="width: 330px"
                      placeholder="手机号"
                    />
                  </el-form-item>
                  <el-form-item class="el-form-item" label="">
                    <el-input
                      v-model="password"
                      type="password"
                      id="login-password"
                      style="width: 330px"
                      placeholder="密码"
                      show-password
                    />
                  </el-form-item>
                  <el-form-item class="el-form-item">
                    <el-button type="primary" @click="handlelogin" class="login-btn" :loading="loginLoading">
                      登录
                    </el-button>
                    <!-- <el-button @click="resetlogin">取消</el-button> -->
                  </el-form-item>
                </el-form>
              </el-tab-pane>
              <el-tab-pane label="验证码登录" name="login2">
                <verifycode />
              </el-tab-pane>
            </el-tabs>
            <div class="tipsregister" @click="router.push('/Register')">还没有账户?立即注册</div>
            <div class="otherlogin">
              <p class="othertitle">其他登录方式</p>
              <div class="wxlogin">
                <img src="@/assets/微信.svg" alt="" />
              </div>
            </div>
            <div class="tipsregister" @click="router.push('/AdminLogin')">管理员登录</div>
          </div>
        </div>
      </el-main>
    </el-container>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import HeaderBar from '@/components/HeaderBar.vue'
import { login, register } from '@/api/users'
import Register from '@/components/Register.vue'
import type { TabsPaneContext } from 'element-plus'
import router from '@/router'
import verifycode from '@/components/Verifycode.vue'
import { useRouter } from 'vue-router'
const activeName = ref('login')
const phone = ref('')
const password = ref('')
const regusername = ref('')
const regpassword = ref('')
const loginLoading = ref(false)
const handleClick = (tab: TabsPaneContext, event: Event) => {
  // console.log(tab, event)
}
const handlelogin = () => {
  loginLoading.value = true
  // 登录逻辑
  login({
    phone: phone.value,
    password: password.value,
    login_type: 'password',
  })
    .then((res) => {
      console.log(res)
      console.log('登录成功')
      console.log(localStorage.getItem('token'))
      router.push('/')
    })
    .catch((err) => {
      console.log(err)
    })
    .finally(() => {
      loginLoading.value = false
    })
}
const resetlogin = () => {
  phone.value = ''
  password.value = ''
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

.container {
  display: flex;
  width: 100%;
  height: 100%;
  background-image: url('@/assets/login.jpg');
  background-size: cover;
  background-position: center;
  background-repeat: no-repeat;
}
.img-container {
  width: 50%;
}
.form-container {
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
}
.el-form {
  display: flex;
  justify-content: center;
  align-items: center;
  flex-direction: column;
  margin-top: 80px;

  width: 100%;
  box-sizing: border-box;
}
.el-form-item {
  margin-bottom: 30px;
}
:deep(.login-btn) {
  width: 330px; /* 和输入框同宽 */
  height: 48px; /* 和输入框同高 */
  border-radius: 20px; /* 同款圆角 */
  font-size: 16px;
}
/* 登录页输入框圆角 */
:deep(.el-input__wrapper) {
  width: 390px;
  height: 38px;
  opacity: 1;
  border-radius: 20px; /* 数值越大越圆 */
  padding: 3px 20px; /* 左右内边距 */
}
.tipsregister {
  font-size: 14px;
  color: #606266;
  cursor: pointer;
  text-align: center;
  display: flex;
  justify-content: center;
}
.tipsregister:hover {
  color: #409eff;
}
.othertitle {
  margin-top: 10px;
  font-size: 14px;
  color: #606266;
  text-align: center;
}
.wxlogin {
  margin-top: 10px;
  display: flex;
  justify-content: center;
  align-items: center;
}
.wxlogin img {
  width: 28px;
  height: 28px;
  cursor: pointer;
}
</style>
