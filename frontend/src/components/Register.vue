<template>
  <el-form class="el-form" label-position="left">
    <el-form-item class="el-form-item">
      <el-input
        v-model="phonenumber"
        type="text"
        id="phonenumber"
        style="width: 330px"
        placeholder="手机号"
      />
    </el-form-item>
    <el-form-item class="el-form-item">
      <el-input
        v-model="verify"
        type="text"
        id="verifycode"
        style="width: 220px"
        placeholder="输入验证码"
        show-password
      />
      <el-button type="primary" @click="handleget" class="getcode-btn">获取验证码</el-button>
    </el-form-item>

    <!-- 密码和确认密码：仅验证码通过后显示 -->
    <transition name="fade-slide">
      <template v-if="codeVerified">
        <div style="width: 100%; margin-left: 230px">
          <el-form-item class="el-form-item" label=" 密码 " label-width="70px">
            <el-input
              v-model="regpassword"
              type="password"
              id="register-password"
              class="field-input"
              placeholder="请输入"
              show-password
            />
          </el-form-item>
          <el-form-item class="el-form-item" label="确认密码" label-width="70px">
            <el-input
              v-model="confirmPassword"
              type="password"
              id="register-confirm-password"
              class="field-input"
              placeholder="请再次输入"
              show-password
              :class="{ 'input-error': confirmPassword && regpassword !== confirmPassword }"
            />
            <span v-if="confirmPassword && regpassword !== confirmPassword" class="error-tip">
              两次密码不一致
            </span>
          </el-form-item>
        </div>
      </template>
    </transition>

    <!-- 按钮 -->
    <el-form-item class="el-form-item">
      <el-input
        v-model="regpassword"
        type="password"
        id="register-password"
        style="width: 330px"
        placeholder="密码"
        show-password
      />
    </el-form-item>
    <el-form-item class="el-form-item" label="">
      <el-input
        type="password"
        style="width: 330px"
        placeholder="确认密码"
        show-password
      />
    </el-form-item>
    <el-form-item class="el-form-item">
      <el-button
        type="primary"
        class="login-btn"
        @click="handleregister"
        :disabled="!codeVerified || !regpassword || regpassword !== confirmPassword"
        :loading="registering"
      >登录</el-button>
      <!-- <el-button @click="resetregister">取消</el-button> -->
    </el-form-item>
  </el-form>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { Check } from '@element-plus/icons-vue'
import { login, register, getcode, verifycode } from '@/api/users'
import { ElMessage } from 'element-plus'
import router from '@/router'

const regpassword = ref('')
const confirmPassword = ref('')
const phonenumber = ref('')
const verify = ref('')

// 验证码状态
const codeSending = ref(false)
const codeSent = ref(false)
const countdown = ref(60)
const codeVerified = ref(false)
const verifying = ref(false)
const registering = ref(false)

let countdownTimer: ReturnType<typeof setInterval> | null = null

// 获取验证码
const handleget = async () => {
  if (!phonenumber.value) {
    ElMessage.warning('请先输入手机号')
    return
  }
  codeSending.value = true
  try {
    const res = await getcode({ phone: phonenumber.value })
    console.log('获取验证码的res: ', res)
    ElMessage.success('验证码已发送')
    codeSent.value = true
    countdown.value = 60
    countdownTimer = setInterval(() => {
      countdown.value--
      if (countdown.value <= 0) {
        clearInterval(countdownTimer!)
        codeSent.value = false
        countdown.value = 60
      }
    }, 1000)
  } catch (e) {
    ElMessage.error('发送验证码失败，请重试')
  } finally {
    codeSending.value = false
  }
}

// 验证验证码
const handleVerifyCode = async () => {
  if (!verify.value) {
    ElMessage.warning('请输入验证码')
    return
  }
  verifying.value = true
  try {
    const res = await verifycode({
      phone: phonenumber.value,
      code: verify.value,
      purpose: 'register',
    })
    console.log('验证完之后的res: ', res)
    codeVerified.value = true
    ElMessage.success('验证码验证成功，请设置密码')
    if (countdownTimer) {
      clearInterval(countdownTimer)
    }
  } catch (e) {
    ElMessage.error('验证码错误或已过期，请重新获取')
  } finally {
    verifying.value = false
  }
}

// 注册逻辑
const handleregister = async () => {
  if (regpassword.value !== confirmPassword.value) {
    ElMessage.error('两次密码不一致')
    return
  }
  registering.value = true
  try {
    const tokenRes = await verifycode({
      phone: phonenumber.value,
      code: verify.value,
      purpose: 'register',
    })
    const token = (tokenRes as any).token

    await register({
      password: regpassword.value,
      phone: phonenumber.value,
      token,
    })
    ElMessage.success('注册成功，请登录')
    router.push('/LoginRegister')
  } catch (e) {
    ElMessage.error('注册失败，请重试')
  } finally {
    registering.value = false
  }
}

const resetregister = () => {
  regpassword.value = ''
  confirmPassword.value = ''
  phonenumber.value = ''
  verify.value = ''
  codeVerified.value = false
  codeSent.value = false
  if (countdownTimer) clearInterval(countdownTimer)
}
</script>

<style scoped>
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
  margin-bottom: 24px;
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
:deep(.getcode-btn) {
  height: 38px; /* 和输入框同高 */
  border-radius: 20px; /* 同款圆角 */
  font-size: 16px;
}
</style>
