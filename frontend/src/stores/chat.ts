import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/api/client'
import { uploadImage } from '@/api/images'
import { createJob, getJob, type Job } from '@/api/jobs'

export interface ChatMessage {
  id?: string
  role: 'user' | 'assistant'
  content: string
  image_id?: string | null
  image_url?: string | null
  download_url?: string | null
  tool_used?: string | null
}

export interface ChatSession {
  id: string
  title: string
}

interface Step { tool: string; params: Record<string, unknown> }
interface ImageInfo { id: string; width: number; height: number }

async function waitFor(id: string): Promise<Job> {
  for (let i = 0; i < 300; i++) {
    const job = await getJob(id)
    if (job.status === 'done') return job
    if (job.status === 'failed' || job.status === 'timeout') throw new Error(job.error || job.status)
    await new Promise((r) => setTimeout(r, 2000))
  }
  throw new Error('timed out waiting for the job')
}

function jobParams(step: Step, image: ImageInfo | null) {
  const { scale, ...rest } = step.params
  if (!scale || !image) return step.params
  const size = (n: number) => Math.min(4096, Math.max(16, Math.round(n * Number(scale))))
  return { ...rest, width: size(image.width), height: size(image.height) }
}

export const useChatStore = defineStore('chat', () => {
  const sessions = ref<ChatSession[]>([])
  const activeSessionId = ref<string | null>(null)
  const messages = ref<ChatMessage[]>([])
  const isLoading = ref(false)
  const status = ref('Thinking...')

  async function fetchSessions() {
    sessions.value = (await api.get('/chat/sessions')).data
  }

  async function createSession() {
    const { data } = await api.post('/chat/sessions', { title: 'New Chat' })
    sessions.value.unshift(data)
    activeSessionId.value = data.id
    messages.value = []
    return data.id
  }

  async function loadSession(id: string) {
    activeSessionId.value = id
    messages.value = (await api.get(`/chat/sessions/${id}`)).data
  }

  async function sendMessage(content: string, file?: File | null) {
    isLoading.value = true
    status.value = file ? 'Uploading...' : 'Thinking...'
    let sid = activeSessionId.value
    // Only show replies if the person is still on the same chat
    const show = (m: ChatMessage) => { if (activeSessionId.value === sid) messages.value.push(m) }
    try {
      if (!sid) sid = (await createSession()) as string
      const imageId = file ? (await uploadImage(file)).id : undefined
      const at = messages.value.length
      show({ role: 'user', content })

      const { data } = await api.post(`/chat/sessions/${sid}/messages`, { content, image_id: imageId })
      if (activeSessionId.value === sid) messages.value[at] = data.user
      show(data.assistant)

      let image: ImageInfo | null = data.image
      for (const step of data.steps as Step[]) {
        status.value = `Running ${step.tool}...`
        const job = await createJob({
          type: step.tool,
          image_id: step.tool === 'generate' ? undefined : image?.id,
          params: jobParams(step, image),
        })
        await waitFor(job.id)
        const result = (await api.post(`/chat/sessions/${sid}/results`, { job_id: job.id })).data
        show(result.message)
        image = result.image ?? image
      }
    } catch (e: any) {
      show({ role: 'assistant', content: `Something went wrong: ${e?.response?.data?.error ?? e?.message}` })
    } finally {
      isLoading.value = false
    }
  }

  return { sessions, activeSessionId, messages, isLoading, status, fetchSessions, createSession, loadSession, sendMessage }
})
