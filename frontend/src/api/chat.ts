import { api } from './client'

export interface ChatImage {
  id: string
  width: number
  height: number
  url: string
  thumb_url: string | null
  session_id?: string
}

export interface ChatOptions { style?: string; aspect?: string; count?: number }

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  tool_used: string | null
  images: ChatImage[]
  status: 'running' | 'done' | 'failed' | 'stopped'
  step: string | null
  progress: [number, number]
  analysis: Record<string, any> | null
  error: string | null
  can_retry: boolean
  options: ChatOptions
  reply: { message_id: string | null; text: string; image: ChatImage | null } | null
}

export interface ChatSession { id: string; title: string; pinned: boolean; created_at: string }

export interface SendPayload {
  content: string
  image_ids?: string[]
  target_image_id?: string
  options?: ChatOptions
  replace_from?: string
  reply_to?: string
  reply_image_id?: string
}

const at = (sid: string) => `/chat/sessions/${sid}`

export const listSessions = async (q = '') => (await api.get<ChatSession[]>('/chat/sessions', { params: q ? { q } : {} })).data
export const createSession = async () => (await api.post<ChatSession>('/chat/sessions')).data
export const updateSession = async (id: string, changes: Partial<Pick<ChatSession, 'title' | 'pinned'>>) =>
  (await api.patch<ChatSession>(at(id), changes)).data
export const deleteSession = async (id: string) => { await api.delete(at(id)) }
export const listMessages = async (id: string) => (await api.get<ChatMessage[]>(at(id))).data
export const sendMessage = async (id: string, payload: SendPayload) =>
  (await api.post<{ user: ChatMessage; assistant: ChatMessage; session: ChatSession }>(`${at(id)}/messages`, payload)).data
export const messageAction = async (sid: string, mid: string, action: 'advance' | 'stop' | 'retry') =>
  (await api.post<ChatMessage>(`${at(sid)}/messages/${mid}/${action}`)).data
export const addImage = async (sid: string, image_id: string, label: string) =>
  (await api.post<ChatMessage>(`${at(sid)}/images`, { image_id, label })).data
export const listChatImages = async () => (await api.get<ChatImage[]>('/chat/images')).data
