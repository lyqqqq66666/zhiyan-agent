
import { ref, reactive } from 'vue'
import { defineStore } from 'pinia'

export const useAdminStore = defineStore('admin', () => {
  const loginstate = ref(localStorage.getItem('admin_loginstate') === 'true')
  const token = ref(localStorage.getItem('admin_token') || '')

  const adminInfo = reactive({
    admin_id: 0,
    username: '',
    token: token.value,
  })

  /**
   * 设置管理员信息
   * @param newInfo 管理员信息对象
   */
  function setAdminInfo(newInfo: { admin_id: number; username: string; token: string }) {
    Object.assign(adminInfo, newInfo)
    loginstate.value = true
    token.value = newInfo.token
  }

  /**
   * 获取管理员信息
   * @returns 管理员信息对象
   */
  function getAdminInfo() {
    return adminInfo
  }

  /**
   * 清除管理员信息
   */
  function clearAdminInfo() {
    adminInfo.admin_id = 0
    adminInfo.username = ''
    adminInfo.token = ''
    token.value = ''
    localStorage.removeItem('admin_token')
    localStorage.removeItem('admin_loginstate')
    loginstate.value = false
    console.log('Admin info cleared')
  }

  /**
   * 设置 token
   * @param newtoken 新的 token
   */
  function setToken(newtoken: string) {
    adminInfo.token = newtoken
    token.value = newtoken
    localStorage.setItem('admin_token', newtoken)
  }

  return {
    adminInfo,
    setAdminInfo,
    getAdminInfo,
    clearAdminInfo,
    loginstate,
    setToken,
    token
  }
})
