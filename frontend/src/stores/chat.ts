import { defineStore } from 'pinia'
import { ref } from 'vue'

export interface ChatMessage {
  id?: string
  role: 'user' | 'assistant'
  content: string
  image_id?: string
  tool_used?: string
}

export interface ChatSession {
  id: string
  title: string
}

export const useChatStore = defineStore('chat', () => {
  const sessions = ref<ChatSession[]>([])
  const activeSessionId = ref<string | null>(null)
  const messages = ref<ChatMessage[]>([])
  const isLoading = ref(false)

  async function fetchSessions() {
    const res = await fetch('/api/chat/sessions', { headers: { Authorization: `Bearer ${localStorage.getItem('token')}` } })
    if (res.ok) sessions.value = await res.json()
  }

  async function createSession() {
    const res = await fetch('/api/chat/sessions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${localStorage.getItem('token')}` },
      body: JSON.stringify({ title: 'New Chat' })
    })
    if (res.ok) {
      const data = await res.json()
      sessions.value.unshift(data)
      activeSessionId.value = data.id
      messages.value = []
      return data.id
    }
  }

  async function loadSession(id: string) {
    activeSessionId.value = id
    const res = await fetch(`/api/chat/sessions/${id}`, { headers: { Authorization: `Bearer ${localStorage.getItem('token')}` } })
    if (res.ok) messages.value = await res.json()
  }

  async function sendMessage(content: string) {
    if (!activeSessionId.value) await createSession()
    
    // Add user message to UI immediately
    messages.value.push({ role: 'user', content })
    isLoading.value = true

    try {
      const res = await fetch(`/api/chat/sessions/${activeSessionId.value}/messages`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${localStorage.getItem('token')}` },
        body: JSON.stringify({ content })
      })
      if (res.ok) {
        const data = await res.json()
        messages.value.push(data)
      }
    } finally {
      isLoading.value = false
    }
  }

  return { sessions, activeSessionId, messages, isLoading, fetchSessions, createSession, loadSession, sendMessage }
})