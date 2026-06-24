import { ref, reactive } from 'vue'
import { defineStore } from 'pinia'

export const useUserStore = defineStore('user', () => {
  const loginstate = ref(false)
  const token = ref(localStorage.getItem('token') || '')

  const userInfo = reactive({
    id: '',
    phone: '',
    username: '',
    token: token.value,
  })

  function setUserInfo(newInfo: any) {
    Object.assign(userInfo, newInfo)
    loginstate.value = true
  }

  function getUserInfo() {
    return userInfo
  }

  function clearUserInfo() {
    userInfo.id = ''
    userInfo.username = ''
    userInfo.phone = ''
    userInfo.token = ''
    token.value = ''
    localStorage.removeItem('token')
    localStorage.removeItem('loginstate')
    loginstate.value = false
    console.log('User info cleared')
  }

  function settoken(newtoken: string) {
    userInfo.token = newtoken
  }

  return { userInfo, setUserInfo, getUserInfo, clearUserInfo, loginstate, settoken, token }
})
