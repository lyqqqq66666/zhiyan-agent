import request from '../index'
import { useAdminStore } from '@/stores/admin'

// 管理员登录接口参数类型
interface AdminLoginParams {
  username: string
  password: string
}

// 管理员登录返回数据类型
interface AdminLoginResult {
  code: number
  message: string
  data: {
    admin_id: number
    username: string
  }
  token: string
}

/**
 * 管理员登录
 * @param data 登录参数 {username, password}
 * @returns 登录结果
 */
export const adminLogin = async (data: AdminLoginParams) => {
  const adminStore = useAdminStore()

  try {
    // 调用后端登录接口
    const res: any = await request.post<AdminLoginResult>('/admin/login', data)

    // 提取 token 和管理员信息
    const token = res.token
    const adminInfo = res.data || {}

    // 存储到 store 和 localStorage
    adminStore.setAdminInfo({
      admin_id: adminInfo.admin_id,
      username: adminInfo.username,
      token: token
    })

    localStorage.setItem('admin_token', token)
    localStorage.setItem('admin_loginstate', 'true')

    return res
  } catch (err) {
    console.error('管理员登录失败:', err)
    throw err
  }
}

/**
 * 管理员登出
 */
export const adminLogout = async () => {
  const adminStore = useAdminStore()

  try {
    localStorage.removeItem('admin_token')
    localStorage.removeItem('admin_loginstate')
    // 清除本地存储和 store
    adminStore.clearAdminInfo()

    return { code: 200, message: '登出成功' }
  } catch (err) {
    console.error('管理员登出失败:', err)
    throw err
  }
}


// 获取统计数据
export const getStatistics = async() => {
  const res = await request.get('/admin/stats')
  return res
}

// 获取用户列表
export const getUserList = async(
  skip: number, //跳过记录数（分页用）
  limit: number, //返回记录数（最大1000）
  nickname: string, //按用户名搜索（可选）
  phone: string, //按手机号搜索（可选）
  email: string, //按邮箱搜索（可选）
  institution: string, //按所属机构搜索（可选）
  is_active: number //按账号状态筛选（可选，填1）
) => {
  const res = await request.get('/admin/users', {
    params: {
      skip,
      limit,
      nickname,
      phone,
      email,
      institution,
      is_active
    }
  })
  return res
}

export const getHermesStats = async(days: number = 7) => {
  const res = await request.get('/admin/hermes/stats', {
    params: { days }
  })
  return res
}

export const getHermesLogs = async(limit: number = 50) => {
  const res = await request.get('/admin/hermes/logs', {
    params: { limit }
  })
  return res
}
