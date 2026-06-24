import request from './index'
import { useUserStore } from '@/stores/users'

interface user {
  id: string
  phone: string
  token: string
}
interface LoginResult {
  code: number
  message: string
  data: {
    user_id: number
    phone: string
  }
  token: string
}
export const login = async (data: Object) => {
  const userStore = useUserStore()

  try {
    // 等待后端返回结果
    const res: any = await request.post<LoginResult>('/user/login', data)
    // console.log(res)
    // 假设后端返回结构是 { token: 'xxx', userInfo: { ... } }
    // console.log(res.token)
    const token = res.token
    const userInfo = res.data.data || {}
    console.log(token, userInfo)
    // 设置到 store
    // userStore.setUserInfo(userInfo)
    localStorage.setItem('token', token)
    localStorage.setItem('loginstate', 'true')

    return res // 可选：返回结果给调用方
  } catch (err) {
    console.error('登录失败:', err)
    throw err
  }
}

//发送验证码
export const getcode = async (dta: Object) => {
  const res: any = await request.post('/user/send-code', dta)
  console.log('📩 发送验证码响应（含验证码）:', res)
  return res
}
//验证验证码
export const verifycode = (data: Object) => {
  return request.post('/user/verify-code', data)
}
//以下是跟注册有关的
export const register = (data: Object) => {
  return request.post('/user/register', data)
}

//获取用户资料
export const getuserinfo = () => {
  return request.get('/user/profile')
}

//更新用户资料
export const updateuserinfo = (data: Object) => {
  return request.put('/user/profile', data)
}

//上传头像
export const uploadavatar = (data: Object) => {
  return request.post('/user/avatar', data)
}

//获取研究领域列表
export const getresearchfield = () => {
  return request.get('/user/research-fields')
}
