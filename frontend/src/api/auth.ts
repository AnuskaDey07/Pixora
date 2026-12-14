import { api, setTokens, clearTokens } from './client'
import { sendPresence } from './presence'

export interface User {
  id: string
  email: string
  role: 'user' | 'admin'
  is_active?: boolean;
  credits?: number;
  created_at?: string
  avatar_url?: string | null
  banner_url?: string | null
}

export type ProfileImageKind = 'avatar' | 'banner'

export async function uploadProfileImage(kind: ProfileImageKind, file: File): Promise<User> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await api.post(`/auth/me/${kind}`, form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export async function removeProfileImage(kind: ProfileImageKind): Promise<User> {
  const { data } = await api.delete(`/auth/me/${kind}`)
  return data
}

export async function register(email: string, password: string): Promise<User> {
  const { data } = await api.post('/auth/register', { email, password })
  return data
}

export async function login(email: string, password: string): Promise<User> {
  const { data } = await api.post('/auth/login', { email, password })
  setTokens(data.access_token, data.refresh_token)
  return data.user
}

export async function googleClientId(): Promise<string> {
  const { data } = await api.get('/auth/google/config')
  return data.client_id
}

export async function loginWithGoogle(credential: string): Promise<User> {
  const { data } = await api.post('/auth/google', { credential })
  setTokens(data.access_token, data.refresh_token)
  return data.user
}

export async function me(): Promise<User> {
  const { data } = await api.get('/auth/me')
  return data
}

export function logout() {
  sendPresence('offline') // before the token is removed, so finished jobs are emailed from now on
  clearTokens()
}
