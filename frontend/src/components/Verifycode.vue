<template>
  <div class="login-page">
    <div class="form-container">
      <div class="input-group">
        <input type="tel" v-model="form.phone" placeholder="手机号" class="custom-input" />
      </div>

      <div class="input-group code-row">
        <input
          type="text"
          v-model="form.code"
          placeholder="输入验证码"
          class="custom-input code-input"
        />
        <button
          class="code-btn"
          :class="{ disabled: isCounting }"
          @click="handleSendCode"
          :disabled="isCounting"
        >
          {{ buttonText }}
        </button>
      </div>

      <button class="login-btn" @click="handleLogin">登录</button>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref, computed, onUnmounted } from 'vue'

// 表单数据
const form = reactive({
  phone: '',
  code: '',
})

// 倒计时逻辑状态
const countdown = ref(0)
let timer = null

// 计算属性：判断是否正在倒计时
const isCounting = computed(() => countdown.value > 0)

// 计算属性：按钮文案
const buttonText = computed(() => {
  return isCounting.value ? `${countdown.value}s后重发` : '获取验证码'
})

// 获取验证码点击事件
const handleSendCode = () => {
  // 简单的手机号非空校验
  if (!form.phone) {
    alert('请输入手机号')
    return
  }
  // 这里可以添加手机号正则校验
  if (!/^1[3-9]\d{9}$/.test(form.phone)) {
    alert('请输入正确的手机号')
    return
  }

  // 模拟发送请求...
  console.log('发送验证码给:', form.phone)

  // 开始倒计时
  startCountdown()
}

// 倒计时函数
const startCountdown = () => {
  countdown.value = 60
  timer = setInterval(() => {
    countdown.value--
    if (countdown.value <= 0) {
      clearInterval(timer)
    }
  }, 1000)
}

// 登录点击事件
const handleLogin = () => {
  if (!form.phone || !form.code) {
    alert('请填写完整信息')
    return
  }
  // 执行登录逻辑
  console.log('登录提交:', form)
  alert('登录操作触发')
}

// 组件销毁时清除定时器，防止内存泄漏
onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<style scoped>
/* 页面背景，模拟截图中的淡蓝渐变 */
.login-page {
  display: flex;
  justify-content: center;
  align-items: center;
  padding: 20px;
  margin-top: 60px;
  margin-bottom: 10px;
}

.form-container {
  width: 100%;
  max-width: 375px; /* 模拟手机宽度 */
  display: flex;
  align-items: center;
  flex-direction: column;
}
.input-group {
  margin-bottom: 30px;
}
/* 输入框通用样式 */
.custom-input {
  width: 330px;
  height: 38px;
  border: 1px solid #ccc; /* 这里可以用 transparent 如果想要纯白背景 */
  background-color: #fff;
  border-radius: 20px; /* 大圆角 */
  padding: 0 15px;
  font-size: 16px;
  outline: none;
  box-sizing: border-box;
  color: #333;
  transition: border-color 0.3s;
}

.custom-input:focus {
  border-color: #409eff;
}

.custom-input::placeholder {
  color: #aaa;
}

/* 验证码这一行 */
.code-row {
  display: flex;
  gap: 10px;
  width: 330px;
}

.code-input {
  flex: 1; /* 占据剩余空间 */
}

/* 获取验证码按钮 */
.code-btn {
  height: 38px;
  width: 120px;
  border: none;
  background-color: #4a90e2; /* 截图中的蓝色 */
  color: white;
  border-radius: 25px;
  font-size: 14px;
  cursor: pointer;
  white-space: nowrap;
  transition: background-color 0.3s;
}

.code-btn:active {
  background-color: #357abd;
}

.code-btn.disabled {
  background-color: #a0cfff;
  cursor: not-allowed;
}

/* 登录大按钮 */
.login-btn {
  width: 100%;
  height: 50px;
  background-color: #4a90e2;
  color: white;
  border: none;
  border-radius: 25px;
  font-size: 18px;
  cursor: pointer;
  box-shadow: 0 4px 10px rgba(74, 144, 226, 0.3);
}

.login-btn:active {
  background-color: #357abd;
  transform: translateY(1px);
}
</style>
