import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { useJobsStore } from './jobs'
import { useImagesStore } from './images'
import type { Job } from '@/api/jobs'
import * as jobsApi from '@/api/jobs'
import router from '@/router'
import { maskDataUrl, type Stroke } from '@/composables/maskStrokes'
import { notify } from '@/composables/useToast'
import { askNotifyPermission, notifyWhenAway } from '@/composables/useDesktopNotify'

const toolNames: Record<string, string> = {
  resize: 'Resize', convert: 'Format conversion', remove_bg: 'Background removal', inpaint: 'Erase or replace',
  dehaze: 'Dehaze', generate: 'Text to image', img2img: 'Restyle', controlnet: 'Sketch guided',
  detect_objects: 'Find objects', detect_ai: 'AI-made check', detect_nsfw: 'Safety check',
}

export type EditorTool =
  | 'resize' | 'convert' | 'remove_bg' | 'dehaze' |'detect_nsfw' | 'detect_ai'
  | 'detect_objects' | 'generate' | 'img2img' | 'inpaint' | 'controlnet' | 'prompt_blur'

export const useEditorStore = defineStore('editor', () => {
  const imageId = ref<string | null>(null)
  const tool = ref<EditorTool>('resize')
  const params = ref<Record<string, unknown>>(defaultsFor(tool.value))
  
  // Area painted for Erase or replace. The job receives it as params.mask.
  const strokes = ref<Stroke[]>([])
  const maskSize = ref<[number, number]>([0, 0])
  const brushSize = ref(40)

  function setStrokes(next: Stroke[]) {
    strokes.value = next
    if (next.length) params.value.mask = maskDataUrl(next, ...maskSize.value)
    else delete params.value.mask
  }

  // We store state per tool so they don't overwrite each other
  const activeJobs = ref<Record<string, {
    job: Job | null
    resultUrl: string | null
    resultMeta: Record<string, unknown> | null
    error: string | null
    busy: boolean
    saving?: boolean
    saved?: boolean
  }>>({})

  function _initTool(t: EditorTool) {
    if (!activeJobs.value[t]) {
      activeJobs.value[t] = { job: null, resultUrl: null, resultMeta: null, error: null, busy: false }
    }
  }

  // Helper to get the current tool's state
  const currentState = computed(() => {
    _initTool(tool.value)
    return activeJobs.value[tool.value]
  })

  const isRunning = computed(() => Object.values(activeJobs.value).some(s => s.busy))
  const runningCount = computed(() => Object.values(activeJobs.value).filter(s => s.busy).length)

  function setImage(id: string | null) {
    if (imageId.value === id) return // same image: keep results
    imageId.value = id
    setStrokes([])
    activeJobs.value = {} // Clear all results when changing image
  }

  // Bring a finished result into view (used by the "View" button on notifications)
  function showResult(t: EditorTool, id: string | null) {
    setImage(id)
    _initTool(t)
    tool.value = t
    if (router.currentRoute.value.name !== 'editor') {
      router.push({ name: 'editor', query: id ? { image: id, tool: t } : { tool: t } })
    }
  }

  function isViewing(t: EditorTool, id: string | null) {
    return router.currentRoute.value.name === 'editor' && tool.value === t && imageId.value === id
  }

  function setTool(t: EditorTool) {
    tool.value = t
    _initTool(t)
    params.value = defaultsFor(t)
    strokes.value = []
  }

  function cancel(t: EditorTool) {
    if (activeJobs.value[t]) {
      if (activeJobs.value[t].job) jobsApi.cancelJob(activeJobs.value[t].job!.id)
      activeJobs.value[t].busy = false
      activeJobs.value[t].job = null
    }
  }

  function defaultsFor(t: EditorTool): Record<string, unknown> {
    switch (t) {
      case 'resize': return { width: 512, height: 512 }
      case 'convert': return { format: 'PNG' }
      case 'detect_objects': return { confidence_threshold: 0.15 }
      case 'generate': return { prompt: '', width: 512, height: 512 }
      case 'controlnet': return { prompt: '' }
      case 'dehaze': return { size: 'B', dataset: 'OTS' }
      default: return {}
    }
  }

  async function run() {
    if (!imageId.value && tool.value !== 'generate') return
    
    // Check concurrency limit
    if (runningCount.value >= 3) {
      currentState.value.error = 'Maximum 3 concurrent features. Wait or cancel one.'
      return
    }

    const t = tool.value
    const runImage = imageId.value
    _initTool(t)
    const state = activeJobs.value[t]
    const label = toolNames[t] ?? t
    const stillHere = () => activeJobs.value[t] === state && imageId.value === runImage
    const viewAction = () => (stillHere() && !isViewing(t, runImage)
      ? { actionLabel: 'View', onAction: () => showResult(t, runImage) }
      : {})
    
    askNotifyPermission() // runs inside the click that started the job, as browsers require
    state.busy = true
    state.error = null
    state.job = null
    state.resultUrl = null
    state.resultMeta = null
    state.saving = false
    state.saved = false

    try {
      const jobsStore = useJobsStore()
      const j = await jobsStore.create({
        type: t,
        image_id: imageId.value ?? undefined,
        params: params.value,
      })

      // If cancelled while starting
      if (!state.busy) { jobsApi.cancelJob(j.id); return }
      state.job = j

      const TIMEOUT_MS = 600_000
      const started = Date.now()

      while (Date.now() - started < TIMEOUT_MS) {
        if (!state.busy) return                       // cancelled

        const current = await jobsApi.getJob(j.id)
        if (!state.busy) return
        state.job = current

        if (current.status === 'done') {
          state.resultUrl = current.result_url
          state.resultMeta = current.meta
          notify(`${label} finished`, { ...viewAction(), duration: 8000 })
          notifyWhenAway(`${label} finished`, 'Your result is ready. Click to open it.', current.result_url)
          return
        }
        if (current.status === 'failed' || current.status === 'timeout') {
          state.error = current.error ?? current.status
          notify(`${label} didn't finish`, { kind: 'error', ...viewAction(), duration: 8000 })
          return
        }
        const waited = Date.now() - started
        await new Promise((r) => setTimeout(r, waited > 60_000 ? 5000 : 2000))
      }
      state.error = 'timed_out_client_side'
      notify(`${label} is taking too long and was stopped`, { kind: 'error', ...viewAction() })
    } catch (e: any) {
      state.error = e?.message ?? 'run_failed'
      notify(`${label} couldn't start`, { kind: 'error' })
    } finally {
      state.busy = false
    }
  }

  async function saveResult() {
    const state = currentState.value
    const job = state.job
    if (!job || !state.resultUrl || state.saving || state.saved) return
    state.saving = true
    try {
      const record = await jobsApi.saveJobResult(job.id)
      const images = useImagesStore()
      // Add to the strip without switching images, so the current results stay on screen.
      if (!images.items.some((i) => i.id === record.id)) images.items = [record, ...images.items]
      if (state.job?.id === job.id) state.saved = true
      notify('Saved to your library')
    } catch {
      notify("Couldn't save to your library", { kind: 'error' })
    } finally {
      state.saving = false
    }
  }

  return {
    imageId, tool, params, activeJobs,
    strokes, maskSize, brushSize, setStrokes,
    currentState, isRunning, runningCount,
    setImage, setTool, cancel, run, showResult, saveResult
  }
})