import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import * as chatApi from '@/api/chat'
import type { ChatImage, ChatMessage, ChatSession, SendPayload } from '@/api/chat'
import { notify } from '@/composables/useToast'

const POLL_MS = 1500
const GIVE_UP_MS = 900_000

export const useChatStore = defineStore('chat', () => {
  const sessions = ref<ChatSession[]>([])
  const activeId = ref<string | null>(null)
  const messages = ref<ChatMessage[]>([])
  const sending = ref(false)
  const loading = ref(false)
  const following = new Set<string>()

  const running = computed(() => messages.value.find((m) => m.status === 'running') ?? null)
  const busy = computed(() => sending.value || !!running.value)
  /** Every picture in the open conversation, oldest first. */
  const pictures = computed<ChatImage[]>(() => {
    const seen = new Map<string, ChatImage>()
    for (const m of messages.value) for (const i of m.images) seen.set(i.id, i)
    return [...seen.values()]
  })

  const reason = (e: any): string => e?.response?.data?.error ?? e?.message ?? 'Something went wrong'
  const fail = (e: unknown) => notify(reason(e), { kind: 'error' })

  // Typing fires several requests. Only the newest one may update the list, or a slow
  // answer for "su" could replace the results for "sunset".
  let latest = 0
  async function fetchSessions(q = '') {
    const mine = ++latest
    try {
      const found = await chatApi.listSessions(q)
      if (mine === latest) sessions.value = found
    } catch (e) { if (mine === latest) fail(e) }
  }

  function put(sid: string, message: ChatMessage) {
    if (activeId.value !== sid) return
    const i = messages.value.findIndex((m) => m.id === message.id)
    if (i >= 0) messages.value[i] = message
    else messages.value.push(message)
  }

  /** Keep a reply moving until it finishes, fails or is stopped. */
  async function follow(sid: string, message: ChatMessage) {
    if (message.status !== 'running' || following.has(message.id)) return
    following.add(message.id)
    const started = Date.now()
    let errors = 0
    let current = message
    try {
      while (current.status === 'running' && activeId.value === sid && Date.now() - started < GIVE_UP_MS) {
        try {
          const next = await chatApi.messageAction(sid, current.id, 'advance')
          if (messages.value.find((m) => m.id === next.id)?.status === 'stopped') return
          put(sid, next)
          current = next
          errors = 0
        } catch (e) {
          if (++errors > 4) throw e
        }
        if (current.status === 'running') await new Promise((r) => setTimeout(r, POLL_MS))
      }
    } catch (e) {
      fail(e)
    } finally {
      following.delete(message.id)
    }
  }

  function newChat() {
    activeId.value = null
    messages.value = []
  }

  async function open(id: string) {
    activeId.value = id
    messages.value = []
    loading.value = true
    try {
      const list = await chatApi.listMessages(id)
      if (activeId.value !== id) return
      messages.value = list
      list.forEach((m) => follow(id, m))
    } catch (e) {
      fail(e)
    } finally {
      loading.value = false
    }
  }

  async function ensureSession(): Promise<string> {
    if (activeId.value) return activeId.value
    const session = await chatApi.createSession()
    sessions.value.unshift(session)
    activeId.value = session.id
    return session.id
  }

  async function send(payload: SendPayload): Promise<boolean> {
    if (busy.value) return false
    sending.value = true
    try {
      const sid = await ensureSession()
      const data = await chatApi.sendMessage(sid, payload)
      const i = sessions.value.findIndex((s) => s.id === sid)
      if (i >= 0) sessions.value[i] = data.session
      if (activeId.value !== sid) return true
      if (payload.replace_from) {
        const from = messages.value.findIndex((m) => m.id === payload.replace_from)
        if (from >= 0) messages.value.splice(from)
      }
      messages.value.push(data.user, data.assistant)
      follow(sid, data.assistant)
      return true
    } catch (e) {
      fail(e)
      return false
    } finally {
      sending.value = false
    }
  }

  async function stop() {
    const m = running.value
    const sid = activeId.value
    if (!m || !sid) return
    try { put(sid, await chatApi.messageAction(sid, m.id, 'stop')) } catch (e) { fail(e) }
  }

  async function retry(m: ChatMessage) {
    const sid = activeId.value
    if (!sid || busy.value) return
    try {
      const reply = await chatApi.messageAction(sid, m.id, 'retry')
      put(sid, reply)
      follow(sid, reply)
    } catch (e) { fail(e) }
  }

  async function addImage(sid: string, imageId: string, label: string) {
    try { put(sid, await chatApi.addImage(sid, imageId, label)) } catch (e) { fail(e) }
  }

  async function update(id: string, changes: Partial<Pick<ChatSession, 'title' | 'pinned'>>) {
    try {
      const next = await chatApi.updateSession(id, changes)
      sessions.value = sessions.value.map((s) => (s.id === id ? next : s))
    } catch (e) { fail(e) }
  }

  async function remove(id: string) {
    try {
      await chatApi.deleteSession(id)
      sessions.value = sessions.value.filter((s) => s.id !== id)
      if (activeId.value === id) newChat()
    } catch (e) { fail(e) }
  }

  return {
    sessions, activeId, messages, sending, loading, running, busy, pictures,
    fetchSessions, newChat, open, send, stop, retry, addImage, update, remove,
  }
})
