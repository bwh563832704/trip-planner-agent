import axios from 'axios'
import type {
  TripPlanResponse,
  ChatRequest,
  ChatResponse,
  ChatHistoryResponse,
  ChatContextResponse
} from '@/types'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000,
  headers: {
    'Content-Type': 'application/json'
  }
})

// 请求拦截器
apiClient.interceptors.request.use(
  (config) => {
    return config
  },
  (error) => {
    console.error('请求错误:', error)
    return Promise.reject(error)
  }
)

// 响应拦截器
apiClient.interceptors.response.use(
  (response) => {
    return response
  },
  (error) => {
    console.error('响应错误:', error.response?.status, error.message)
    return Promise.reject(error)
  }
)

// ========== 对话式接口 ==========

/**
 * 发送对话消息
 */
export async function sendChatMessage(request: ChatRequest): Promise<ChatResponse> {
  try {
    const response = await apiClient.post<ChatResponse>('/api/chat/', request)
    return response.data
  } catch (error: any) {
    console.error('对话请求失败:', error)
    throw new Error(error.response?.data?.detail || error.message || '对话请求失败')
  }
}

/**
 * 从对话上下文生成旅行计划
 */
export async function generatePlanFromChat(sessionId: string): Promise<TripPlanResponse> {
  try {
    const response = await apiClient.post<TripPlanResponse>('/api/chat/plan', {
      session_id: sessionId
    })
    return response.data
  } catch (error: any) {
    console.error('生成计划失败:', error)
    throw new Error(error.response?.data?.detail || error.message || '生成计划失败')
  }
}

/**
 * 获取对话历史
 */
export async function getChatHistory(sessionId: string): Promise<ChatHistoryResponse> {
  try {
    const response = await apiClient.get<ChatHistoryResponse>(`/api/chat/${sessionId}/history`)
    return response.data
  } catch (error: any) {
    console.error('获取对话历史失败:', error)
    throw new Error(error.response?.data?.detail || error.message || '获取对话历史失败')
  }
}

/**
 * 获取旅行上下文
 */
export async function getTripContext(sessionId: string): Promise<ChatContextResponse> {
  try {
    const response = await apiClient.get<ChatContextResponse>(`/api/chat/${sessionId}/context`)
    return response.data
  } catch (error: any) {
    console.error('获取上下文失败:', error)
    throw new Error(error.response?.data?.detail || error.message || '获取上下文失败')
  }
}

/**
 * 清空对话消息
 */
export async function clearChatMessages(sessionId: string): Promise<{ success: boolean; message: string }> {
  try {
    const response = await apiClient.post(`/api/chat/${sessionId}/clear`)
    return response.data
  } catch (error: any) {
    console.error('清空对话失败:', error)
    throw new Error(error.response?.data?.detail || error.message || '清空对话失败')
  }
}

/**
 * 获取所有会话列表
 */
export async function getSessions(): Promise<{ success: boolean; sessions: any[] }> {
  try {
    const response = await apiClient.get('/api/chat/sessions')
    return response.data
  } catch (error: any) {
    console.error('获取会话列表失败:', error)
    throw new Error(error.response?.data?.detail || error.message || '获取会话列表失败')
  }
}

/**
 * 删除会话
 */
export async function deleteSession(sessionId: string): Promise<{ success: boolean; message: string }> {
  try {
    const response = await apiClient.delete(`/api/chat/${sessionId}`)
    return response.data
  } catch (error: any) {
    console.error('删除会话失败:', error)
    throw new Error(error.response?.data?.detail || error.message || '删除会话失败')
  }
}

export default apiClient
