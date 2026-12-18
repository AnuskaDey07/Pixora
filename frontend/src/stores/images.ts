import { defineStore } from 'pinia'
import { ref } from 'vue'
import * as imagesApi from '@/api/images'
import type { ImageRecord } from '@/api/images'

export const useImagesStore = defineStore('images', () => {
  const items = ref<ImageRecord[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  // The whole library, loaded a batch at a time, for pickers that are not paged like the Library page.
  const library = ref<ImageRecord[]>([])
  const libraryDone = ref(false)
  const libraryLoading = ref(false)
  const BATCH = 40

  async function loadLibrary(reset = false) {
    if (libraryLoading.value || (libraryDone.value && !reset)) return
    if (reset) { library.value = []; libraryDone.value = false }
    libraryLoading.value = true
    try {
      const res = await imagesApi.listImages(BATCH, library.value.length)
      const known = new Set(library.value.map((i) => i.id))
      library.value = [...library.value, ...res.images.filter((i) => !known.has(i.id))]
      if (res.images.length < BATCH) libraryDone.value = true
    } catch (e: any) {
      error.value = e?.response?.data?.error ?? 'load_failed'
    } finally {
      libraryLoading.value = false
    }
  }

  /** A picture that was just made or uploaded: show it first everywhere. */
  function add(record: ImageRecord) {
    if (!items.value.some((i) => i.id === record.id)) items.value = [record, ...items.value]
    if (!library.value.some((i) => i.id === record.id)) library.value = [record, ...library.value]
  }

  async function refresh(limit = 40, offset = 0) {
    loading.value = true
    error.value = null
    try {
      const res = await imagesApi.listImages(limit, offset)
      items.value = res.images
    } catch (e: any) {
      error.value = e?.response?.data?.error ?? 'load_failed'
    } finally {
      loading.value = false
    }
  }

  async function upload(file: File) {
    loading.value = true
    error.value = null
    try {
      const record = await imagesApi.uploadImage(file)
      add(record)
      return record
    } catch (e: any) {
      error.value = e?.response?.data?.error ?? 'upload_failed'
      throw e
    } finally {
      loading.value = false
    }
  }

  async function remove(id: string) {
    await imagesApi.deleteImage(id)
    items.value = items.value.filter((i) => i.id !== id)
    library.value = library.value.filter((i) => i.id !== id)
  }

  return { items, library, libraryDone, libraryLoading, loading, error, refresh, loadLibrary, add, upload, remove }
})
