import request from './index'

export const creatClusterAnalyse = async (item: object): Promise<any> => {
  const res = await request.post('/cluster-analysis/create', item, { timeout: 60000 })
  return res
}

export const kmeansCluster = async (item: object): Promise<any> => {
  const res = await request.post('/cluster-analysis/kmeans-scatter', item, { timeout: 60000 })
  return res
}

// 获取聚类分析结果(轮询)
export const getClusterAnalysis = async (analysis_id: number): Promise<any> => {
  const res = await request.get(`/cluster-analysis/${analysis_id}`)
  return res
}

// 流式传输请求
export const streamClusterAnalysis = async (
  item: object,
  onMessage: (data: any) => void,
  onError: (error: any) => void,
  onComplete: () => void,
) => {
  const token = localStorage.getItem('token')
  // Use the baseURL from api/index configuration if possible, but here hardcoding or using relative path
  // Assuming proxies are set up for '/api' or similar.
  // Let's use the full URL from index.ts logic if needed, but '/cluster-analysis/create'
  // might be proxied by vite at '/api' prefix.
  // The user's request.post uses '/cluster-analysis/create', which implies it's handled by axios baseURL.
  // For fetch, we need the full URL or rely on proxy.
  // Based on api/index.ts, baseURL is 'http://43.139.48.60:5000/api'.
  // We should try to use the same base.

  const baseURL = 'http://localhost:5001/api'

  try {
    const response = await fetch(`${baseURL}/cluster-analysis/create`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: token ? `Bearer ${token}` : '',
      },
      body: JSON.stringify(item),
    })

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }

    const reader = response.body?.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''

    if (!reader) return

    while (true) {
      const { done, value } = await reader.read()
      if (done) {
        onComplete()
        break
      }

      const chunk = decoder.decode(value, { stream: true })
      buffer += chunk

      // Process complete lines
      const lines = buffer.split('\n\n')
      // The last part might be incomplete, keep it in buffer
      buffer = lines.pop() || ''

      for (const line of lines) {
        const trimmed = line.trim()
        if (trimmed.startsWith('data: ')) {
          const jsonStr = trimmed.slice(6)
          try {
            // Handle case where JSON might be broken or multiple data lines
            const data = JSON.parse(jsonStr)
            onMessage(data)
          } catch (e) {
            console.warn('SSSE JSON Parse Error', e)
          }
        }
      }
    }
  } catch (error) {
    onError(error)
  }
}

//多个数据分析
export const createMultipleClusterAnalysis = async (item: object): Promise<any> => {
  const res = await request.post('/analysis-task/create', item, { timeout: 60000 })
  return res
}

// 流式输出进度
export const streamAnalysisTask = (
  taskId: string,
  onProgress: (data: any) => void,
  onComplete: (data: any) => void,
  onError: (error: any) => void,
) => {
  const token = localStorage.getItem('token') || ''
  const wsURL = `ws://localhost:5001/ws/analysis-task/${taskId}?token=${token}`

  let ws: WebSocket
  let isCompleted = false
  let reconnectTimer: number | null = null
  let destroyRequested = false

  const connect = () => {
    if (destroyRequested) return
    ws = new WebSocket(wsURL)

    ws.onopen = () => {
      console.log(`Analysis Task WebSocket Connected for task: ${taskId}`)
    }

    ws.onmessage = (event) => {
      try {
        console.log('【⬇️ WS Receive:】', event.data)
        const data = JSON.parse(event.data)
        if (
          data.type === 'progress' ||
          data.type === 'subtask_complete' ||
          data.type === 'subtask_progress' ||
          data.type === 'connected' ||
          data.type === 'subtask_start'
        ) {
          onProgress(data)
        } else if (data.type === 'complete') {
          isCompleted = true
          destroyRequested = true
          onComplete(data)
          ws.close()
        } else if (data.type === 'error' || data.type === 'failed') {
          isCompleted = true
          destroyRequested = true
          onError({ message: data.message || data.error || '后端分析报告错误', details: data })
          ws.close()
        } else {
          console.log('Unhandled Analysis Task WS message:', data)
          onProgress(data)
        }
      } catch (err) {
        console.warn('Failed to parse Analysis Task WS message:', event.data)
      }
    }

    ws.onerror = (error) => {
      console.error('Analysis Task WebSocket Error:', error)
    }

    ws.onclose = (e) => {
      console.log(
        `Analysis Task WebSocket Closed (Code: ${e.code}, Reason: ${e.reason}, Clean: ${e.wasClean})`,
      )
      if (!isCompleted && !destroyRequested) {
        console.log('WebSocket prematurely closed. Auto-reconnecting in 2 seconds...')
        reconnectTimer = window.setTimeout(() => connect(), 2000)
      }
    }
  }

  connect()

  return () => {
    destroyRequested = true
    if (reconnectTimer) window.clearTimeout(reconnectTimer)
    if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
      ws.close()
    }
  }
}

// 获取分析结果概览
export const getAnalysisOverview = async (item: any): Promise<any> => {
  // Removed redundant /api prefix just in case it duplicates
  const res = await request.post('/analysis-overview/generate-by-task', item, { timeout: 120000 })
  return res
}

// 获取已完成的算法数据（用于 subtask_complete 后更新图表）
export const getAnalysisTaskResults = async (taskId: string): Promise<any> => {
  const res = await request.get(`/analysis-task/results/${taskId}`, { timeout: 60000 })
  return res
}

//保存分析结果概览
//{
//     "task_id": "string",
//     "title": "string",
//     "area": "string"
// }

export const saveAnalysisOverview = async (item: any): Promise<any> => {
  const res = await request.post('/personal-visualization/save', item, { timeout: 120000 })
  return res
}

//获取分析概览列表
export const getAnalysisOverviewList = async (knowledge_base_id: number): Promise<any> => {
  const res = await request.get('/analysis-overview/list', {
    params: { knowledge_base_id },
    timeout: 120000,
  })
  return res
}

//获取多个分析的已完成算法

//社会网络分析接口
export const getAnlalyseNetwork = async (knowledge_base_id: any): Promise<any> => {
  const res = await request.post('/network-analysis', null, {
    params: {
      knowledge_base_id,
    },
    timeout: 300000,  // 增加到300秒，大文章数量的网络分析需要更长时间
  })
  return res
}

//获取返回用户保存的所有可视化结果
export const getPersonalVisualizationList = async (knowledge_base_id: any): Promise<any> => {
  const res = await request.get('/personal-visualization/list', {
    params: { knowledge_base_id },
    timeout: 120000,
  })
  return res
}

//获取个人可视化的所有分类标签
export const getPersonalVisualizationTags = async (): Promise<any> => {
  const res = await request.get('/personal-visualization/tags', { timeout: 120000 })
  return res
}

//删除可视化
export const deletePersonalVisualizationHistory = async (id: any): Promise<any> => {
  const res = await request.delete(`/personal-visualization/${id}`)
  return res
}
