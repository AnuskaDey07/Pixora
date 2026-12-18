import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import router from '@/router'
import * as imagesApi from '@/api/images'
import * as jobsApi from '@/api/jobs'
import { useEditorStore } from './editor'
import { useImagesStore } from './images'
import { useJobsStore } from './jobs'
import { notify } from '@/composables/useToast'

/** One picture in the full screen history: the original or an edit of it. */
export interface Version {
  key: number
  label: string
  url: string
  imageId: string | null // null until the job result is saved to the library
  jobId: string | null
  from?: number // the version this one was made from
}

export interface OpenOptions {
  imageId: string | null
  originalUrl: string | null
  result: { url: string; jobId: string; label: string } | null
  showResult: boolean
}

const TIMEOUT_MS = 600_000

type Apply = (imageId: string, label: string) => unknown

export const useFullScreenStore = defineStore('fullscreen', () => {
  const isOpen = ref(false)
  const versions = ref<Version[]>([])
  const activeKey = ref(0)
  const busy = ref<string | null>(null) // label of the edit that is running
  const error = ref<string | null>(null)

  const active = computed(() => versions.value.find((v) => v.key === activeKey.value) ?? null)

  let nextKey = 1
  let openedKey = 0
  let edited = false
  let apply: Apply | null = null // where the chosen picture goes on close; null = Studio
  let run = 0 // goes up to drop the edit that is running
  let runningJob: string | null = null
  const blobs = new Map<number, string>()

  function add(v: Omit<Version, 'key'>): Version {
    const version = { ...v, key: nextKey++ }
    versions.value.push(version)
    return version
  }

  function reset() {
    cancel()
    blobs.forEach((u) => URL.revokeObjectURL(u))
    blobs.clear()
    versions.value = []
  }

  /** Open a set of library pictures, such as all the pictures of a chat. */
  function openSet(list: { imageId: string; url: string; label: string }[], selected: string, onApply?: Apply) {
    reset()
    for (const v of list) add({ ...v, jobId: null })
    const start = versions.value.find((v) => v.imageId === selected) ?? versions.value[0]
    if (!start) return
    activeKey.value = openedKey = start.key
    edited = false
    apply = onApply ?? (() => {})
    error.value = null
    isOpen.value = true
  }

  function open(o: OpenOptions) {
    apply = null
    const { imageId, result } = o
    const sameHistory = versions.value.some(
      (v) => (imageId && v.imageId === imageId) || (result && v.jobId === result.jobId),
    )
    if (!sameHistory) {
      reset()
      if (imageId && o.originalUrl) add({ label: 'Original', url: o.originalUrl, imageId, jobId: null })
    }
    let fromStudio: Version | undefined
    if (result) {
      fromStudio = versions.value.find((v) => v.jobId === result.jobId)
        ?? add({ label: result.label, url: result.url, imageId: null, jobId: result.jobId })
    }
    const input = versions.value.find((v) => v.imageId === imageId)
    const start = (o.showResult && fromStudio) || input || versions.value[0]
    if (!start) return
    activeKey.value = openedKey = start.key
    edited = false
    error.value = null
    isOpen.value = true
  }

  /** The picture as a local URL, so it can be drawn on a canvas and never expires. */
  async function load(v: Version): Promise<string> {
    const cached = blobs.get(v.key)
    if (cached) return cached
    let response = await fetch(v.url).catch(() => null)
    if (!response?.ok) {
      // Signed links last an hour: ask for a new one.
      const fresh = v.imageId
        ? (await imagesApi.getImage(v.imageId)).original_url
        : (await jobsApi.getJob(v.jobId!)).result_url
      if (!fresh) throw new Error('image_unavailable')
      v.url = fresh
      response = await fetch(fresh)
      if (!response.ok) throw new Error('image_unavailable')
    }
    const local = URL.createObjectURL(await response.blob())
    blobs.set(v.key, local)
    return local
  }

  function addToLibrary(record: imagesApi.ImageRecord) {
    const images = useImagesStore()
    if (!images.items.some((i) => i.id === record.id)) images.items = [record, ...images.items]
  }

  /** Jobs and Studio work on library images, so a result is saved before it is used. */
  async function ensureSaved(v: Version): Promise<string> {
    if (v.imageId) return v.imageId
    const record = await jobsApi.saveJobResult(v.jobId!)
    addToLibrary(record)
    v.imageId = record.id
    const state = useEditorStore().currentState
    if (state.job?.id === v.jobId) state.saved = true
    return record.id
  }

  function show(key: number) {
    activeKey.value = key
    error.value = null
  }

  function message(e: any): string {
    return e?.response?.data?.error ?? e?.message ?? 'failed'
  }

  /** Run a server tool on the picture on screen and add the result to the history. */
  async function runJob(type: string, params: Record<string, unknown>, label: string) {
    const base = active.value
    if (!base || busy.value) return false
    const id = ++run
    const from = router.currentRoute.value.fullPath
    busy.value = label
    error.value = null
    try {
      const imageId = await ensureSaved(base)
      if (id !== run) return false
      const job = await useJobsStore().create({ type, image_id: imageId, params })
      if (id !== run) { jobsApi.cancelJob(job.id); return false }
      runningJob = job.id

      const started = Date.now()
      while (Date.now() - started < TIMEOUT_MS) {
        await new Promise((r) => setTimeout(r, Date.now() - started > 60_000 ? 5000 : 2000))
        if (id !== run) return false
        const current = await jobsApi.getJob(job.id)
        if (id !== run) return false

        if (current.status === 'done' && current.result_url) {
          const made = add({ label, url: current.result_url, imageId: null, jobId: job.id, from: base.key })
          if (activeKey.value === base.key) activeKey.value = made.key
          edited = true
          if (!isOpen.value) {
            notify(`${label} finished`, {
              actionLabel: 'View',
              duration: 8000,
              onAction: () => {
                if (!versions.value.some((v) => v.key === made.key)) return
                activeKey.value = made.key
                isOpen.value = true
                router.push(from)
              },
            })
          }
          return true
        }
        if (current.status === 'failed' || current.status === 'timeout') {
          throw new Error(current.error ?? current.status)
        }
      }
      throw new Error('This is taking too long and was stopped.')
    } catch (e) {
      if (id === run) {
        error.value = message(e)
        if (!isOpen.value) notify(`${label} didn't finish`, { kind: 'error' })
      }
      return false
    } finally {
      if (id === run) { busy.value = null; runningJob = null }
    }
  }

  /** Add a picture made in the browser (crop, markup). */
  async function addEdited(blob: Blob, label: string) {
    const base = active.value
    if (!base || busy.value) return false
    const id = ++run
    busy.value = label
    error.value = null
    try {
      const ext = blob.type === 'image/webp' ? 'webp' : 'png'
      const record = await imagesApi.uploadImage(
        new File([blob], `${label.toLowerCase()}.${ext}`, { type: blob.type }),
      )
      addToLibrary(record)
      if (id !== run) return false
      const made = add({ label, url: record.original_url!, imageId: record.id, jobId: null, from: base.key })
      blobs.set(made.key, URL.createObjectURL(blob))
      activeKey.value = made.key
      edited = true
      return true
    } catch (e) {
      if (id === run) error.value = message(e)
      return false
    } finally {
      if (id === run) busy.value = null
    }
  }

  /** Run a detection tool and return what it found. No new picture. */
  async function analyse(type: string, label: string): Promise<Record<string, any> | null> {
    const base = active.value
    if (!base || busy.value) return null
    const id = ++run
    busy.value = label
    error.value = null
    try {
      const imageId = await ensureSaved(base)
      const job = await useJobsStore().create({ type, image_id: imageId, params: {} })
      runningJob = job.id
      const started = Date.now()
      while (id === run && Date.now() - started < TIMEOUT_MS) {
        await new Promise((r) => setTimeout(r, 1500))
        const current = await jobsApi.getJob(job.id)
        if (id !== run) break
        if (current.status === 'done') return current.meta
        if (current.status === 'failed' || current.status === 'timeout') throw new Error(current.error ?? current.status)
      }
      return null
    } catch (e) {
      if (id === run) error.value = message(e)
      return null
    } finally {
      if (id === run) { busy.value = null; runningJob = null }
    }
  }

  function cancel() {
    run++
    if (runningJob) jobsApi.cancelJob(runningJob)
    runningJob = null
    busy.value = null
  }

  /** Close, and make the picture on screen the input image in Studio. */
  async function close() {
    if (!isOpen.value) return
    isOpen.value = false
    const v = active.value
    if (!v || (!edited && v.key === openedKey)) return
    try {
      const id = await ensureSaved(v)
      if (apply) { await apply(id, v.label); return }
      useEditorStore().setImage(id)
      router.replace({ query: { ...router.currentRoute.value.query, image: id } })
    } catch {
      notify("Couldn't bring the edit into Studio", { kind: 'error' })
    }
  }

  return { isOpen, versions, activeKey, active, busy, error, open, openSet, close, load, show, runJob, addEdited, analyse, cancel }
})
