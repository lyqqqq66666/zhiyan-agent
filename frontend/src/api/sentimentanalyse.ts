import request from './index'

export const createSentimentAnalyse = async (item: any): Promise<any> => {
  const res = await request.post('/v1/sentiment-analysis', item, { timeout: 120000 })
  return res
}

// 获取具体的情感分析结果图表数据
export const getSentimentAnalysisResult = async (analysis_id: number): Promise<any> => {
  const res = await request.get(`/v1/sentiment-analysis/${analysis_id}`)
  return res
}

export const streamSentimentAnalysis = (
  knowledgeBaseId: number,
  onProgress: (data: any) => void,
  onComplete: (data: any) => void,
  onError: (error: any) => void,
) => {
  const token = localStorage.getItem('token') || ''
  // Use ws:// or wss:// depending on current protocol
  const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'

  // Hardcoded for now based on your image, but ideally this should be derived from environment
  const wsURL = `ws://localhost:5001/ws/sentiment-analysis/${knowledgeBaseId}?token=${token}`

  const ws = new WebSocket(wsURL)

  ws.onopen = () => {
    console.log('Sentiment Analysis WebSocket Connected')
  }

  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      // Different message types: "progress", "complete", "error"
      if (data.type === 'progress') {
        onProgress(data)
      } else if (data.type === 'complete') {
        onComplete(data)
        ws.close()
      } else if (data.type === 'error') {
        onError(data)
        ws.close()
      } else {
        // Fallback for unexpected types
        console.log('Unhandled WS message:', data)
      }
    } catch (err) {
      console.warn('Failed to parse WS message:', event.data)
    }
  }

  ws.onerror = (error) => {
    console.error('WebSocket Error:', error)
    onError({ type: 'error', message: 'WebSocket connection error' })
  }

  ws.onclose = () => {
    console.log('Sentiment Analysis WebSocket Closed')
  }

  // Return a function to allow manual abort/close if needed
  return () => {
    if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
      ws.close()
    }
  }
}
