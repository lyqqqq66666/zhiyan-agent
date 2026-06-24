import axios from 'axios'

const testurl = 'http://10.173.24.175:8000/api'
const testurl2 = 'http://10.173.200.87:8000/api'
const url = 'http://localhost:5001/api'
const service = axios.create({
  baseURL: url,
  timeout: 30000,  // 30秒超时，避免首次请求因LiteLLM初始化超时
})

service.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token')
    const admin_token = localStorage.getItem('admin_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    else if (admin_token) {
      config.headers.Authorization = `Bearer ${admin_token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  },
)
service.interceptors.response.use(
  (response) => {
    // 兼容两种响应格式：
    // 1. 旧格式: { code: 200, data: {...} }
    // 2. 新格式: { status: "success", data: {...} }
    const data = response.data
    if (
      data.code === 200 ||
      data.code === 0 ||
      data.status == 1 ||
      data.status === 'success' ||
      data.status === 'empty' ||
      data.status === 'error'
    ) {
      return data
    } else {
      return Promise.reject(data)
    }
  },
  (error) => {
    return Promise.reject(error)
  },
)

export default service
