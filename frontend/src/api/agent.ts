import axios from 'axios'

const agentRequest = axios.create({
  baseURL: 'http://localhost:5001/api',
  timeout: 120000,
})

agentRequest.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  const adminToken = localStorage.getItem('admin_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  } else if (adminToken) {
    config.headers.Authorization = `Bearer ${adminToken}`
  }
  return config
})

export type AgentPageContext =
  | 'home'
  | 'data_collect'
  | 'knowledge_base'
  | 'analyze'
  | 'report'
  | 'visualise'

export interface AgentAction {
  label: string
  action: string
  payload?: Record<string, any>
  params?: Record<string, any>
}

export interface AgentCard {
  type?: string
  title?: string
  summary?: string
  content?: string
  items?: any[]
  actions?: AgentAction[]
  [key: string]: any
}

export interface AgentConfirmation {
  action: string
  title?: string
  description?: string
  payload?: Record<string, any>
}

export interface AgentChatRequest {
  message: string
  page_context: AgentPageContext
  context_payload?: Record<string, any>
  conversation_id?: string
}

export interface AgentChatResponse {
  reply?: string
  intent?: string
  cards?: AgentCard[]
  recommended_actions?: string[]
  needs_confirmation?: boolean
  confirmation?: AgentConfirmation
  search_results?: any[]
  analysis_result_id?: string
  report_id?: string
  workflow_plan?: Record<string, any>[]
  workflow_step?: string
  report_handoff?: Record<string, any>
  analysis_handoff?: Record<string, any>
  conversation_id?: string
  [key: string]: any
}

export interface AgentRequestOptions {
  signal?: AbortSignal
}

export const sendAgentMessage = async (
  payload: AgentChatRequest,
  options: AgentRequestOptions = {},
): Promise<AgentChatResponse> => {
  const response = await agentRequest.post('/agent/chat', payload, {
    signal: options.signal,
  })
  return response.data
}

export const confirmAgentAction = async (
  confirmation: AgentConfirmation,
  approved: boolean,
): Promise<AgentChatResponse> => {
  const response = await agentRequest.post('/agent/confirm', {
    approved,
    ...confirmation,
  })
  return response.data
}
