import request from '../index'


// 获取知识库/数据集id
export const getKnowledgeDataId = async () => {
  const res = await request.get('/knowledge-base')
  return res
}

// 获取模型配置
export const getModelConfig = async () => {
  const res = await request.get('/models')
  return res
}

// 基于选择的知识库id获取分析概览（关联技术证据）
export const getAnalysisOverviewList = async (knowledge_base_id: number) => {
  const res = await request.get('/analysis-overview/list', {
    params: {
      knowledge_base_id
    }
  })
  return res
}

// 保存报告
export const saveReportTitle = async (report_id:number, title: string) => {
  const res = await request.post('/report/save', null, {
    params: {
      report_id,
      title
    }
  })
  return res
}

// 获取历史报告列表
export const getReportHistory = async () => {
  const res = await request.get('/report/history')
  return res
}

// 删除历史报告
export const deleteReport = async (report_id: number) => {
  const res = await request.delete(`/report/${report_id}`)
  return res
}

// 基于fetch的流式生成报告接口
export const generateReportStream = async (params: {
  knowledge_base_id: number
  analysis_goal: string
  analysis_result_preview_ids?: String[]
  model_config_id?: number
  stream: boolean
},
onChunk: (chunk: string) => void,
onError?: (error: Error) => void,
onComplete?: () => void) => {
  try {
    // 获取token
    const token = localStorage.getItem('token')

    // 构建请求头
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    }

    // 如果有token，添加到请求头
    if (token) {
      headers.Authorization = `Bearer ${token}`
    }

    const response = await fetch('http://localhost:5001/api/report/generate', {
      method: 'POST',
      headers,
      body: JSON.stringify(params)
    })

    if (!response.ok) {
      throw new Error(`HTTP请求错误！状态： ${response.status}`)
    }

    const reader = response.body?.getReader()
    if (!reader) {
      throw new Error('响应体不可读取！！！')
    }

    const decoder = new TextDecoder()

    while (true) {
      const { done, value } = await reader.read()
      if (done) {
        onComplete?.()
        break
      }
      const chunk = decoder.decode(value, { stream: true })
      onChunk(chunk)
    }
  } catch (error) {
    onError?.(error as Error)
    throw error
  }
}
