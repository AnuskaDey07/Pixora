<script setup lang="ts">
import { ref, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { useImagesStore } from '@/stores/images'
import { friendlyError } from '@/composables/friendlyError'
import { notify } from '@/composables/useToast'

const images = useImagesStore()
const router = useRouter()

const file = ref<File | null>(null)
const previewUrl = ref<string | null>(null)
const uploading = ref(false)
const dragging = ref(false)
const localError = ref<string | null>(null)

function revokePreview() {
  if (previewUrl.value) {
    URL.revokeObjectURL(previewUrl.value)
    previewUrl.value = null
  }
}

const MAX_BYTES = 50 * 1024 * 1024
const ALLOWED = ['image/png', 'image/jpeg', 'image/webp']

function acceptFile(f: File) {
  if (!ALLOWED.includes(f.type)) {
    localError.value = 'unsupported_type'
    return
  }
  if (f.size > MAX_BYTES) {
    localError.value = 'file_too_large'
    return
  }
  file.value = f
  revokePreview()
  previewUrl.value = URL.createObjectURL(f)
  localError.value = null
}

function clearFile() {
  file.value = null
  revokePreview()
}

function onSelect(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0]
  if (f) acceptFile(f)
}

function onDragEnter(e: DragEvent) {
  e.preventDefault()
  dragging.value = true
}

function onDragOver(e: DragEvent) {
  e.preventDefault()
  if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy'
}

function onDragLeave(e: DragEvent) {
  e.preventDefault()
  // only exit when leaving the zone, not a child element
  if (e.target === e.currentTarget) dragging.value = false
}

function onDrop(e: DragEvent) {
  e.preventDefault()
  dragging.value = false
  const f = e.dataTransfer?.files?.[0]
  if (!f) return
  acceptFile(f)
}

async function submit(edit = false) {
  if (!file.value) return
  uploading.value = true
  localError.value = null
  try {
    const record = await images.upload(file.value)
    const id = record?.id
    notify('Image uploaded', id
      ? { actionLabel: edit ? 'Library' : 'Edit', onAction: () => router.push(edit ? '/gallery' : { name: 'editor', query: { image: id } }) }
      : {})
    if (edit && id) router.push({ name: 'editor', query: { image: id } })
    else router.push('/gallery')
  } catch {
    localError.value = images.error ?? 'upload_failed'
    notify(friendlyError(localError.value), { kind: 'error' })
  } finally {
    uploading.value = false
  }
}

onBeforeUnmount(revokePreview)
</script>

<template>
  <div class="mx-auto max-w-3xl space-y-6 px-6 py-8">
    <div>
      <h1 class="font-display text-3xl font-semibold">Upload</h1>
      <p class="mt-1 text-sm text-slate-300">PNG, JPEG or WebP, up to 50 MB.</p>
    </div>

    <form @submit.prevent="submit(false)" class="space-y-5">
      <label
        @dragenter="onDragEnter"
        @dragover="onDragOver"
        @dragleave="onDragLeave"
        @drop="onDrop"
        class="flex min-h-[22rem] cursor-pointer flex-col items-center justify-center rounded-3xl border-2 border-dashed px-6 py-12 text-center transition"
        :class="dragging ? 'border-brand-400 bg-brand-500/10' : 'border-violet-500/50 bg-slate-900/60 hover:border-brand-400'"
      >
        <input type="file" accept="image/png,image/jpeg,image/webp" class="sr-only" @change="onSelect" />
        <template v-if="!previewUrl">
          <svg class="mb-4 h-14 w-14 text-brand-400" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 16V4m-5 5 5-5 5 5M4 17v2a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-2" />
          </svg>
          <p class="font-display text-2xl font-semibold">Drag an image here</p>
          <p class="mt-2 text-sm text-slate-300">or click to browse your files</p>
        </template>
        <img v-else :src="previewUrl" alt="Selected image preview" class="max-h-80 rounded-2xl object-contain" />
      </label>

      <div v-if="file" class="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900 p-4">
        <div class="min-w-0">
          <div class="truncate font-semibold">{{ file.name }}</div>
          <div class="text-xs text-slate-400">{{ (file.size / 1024).toFixed(0) }} KB · ready to upload</div>
        </div>
        <button type="button" @click="clearFile" class="rounded-xl border border-slate-700 px-4 py-3 text-sm">Remove</button>
      </div>

      <div v-if="uploading" class="h-2 overflow-hidden rounded-full bg-slate-800" role="progressbar" aria-label="Uploading">
        <div class="h-full w-1/3 animate-pulse rounded-full bg-cta"></div>
      </div>

      <div v-if="localError" role="alert" class="rounded-xl bg-rose-500/10 px-4 py-3 text-sm text-rose-300">{{ friendlyError(localError) }}</div>

      <div class="flex flex-wrap gap-3">
        <button type="button" :disabled="!file || uploading" @click="submit(true)"
          class="rounded-xl bg-cta px-6 py-3 font-semibold text-white disabled:opacity-50">
          {{ uploading ? 'Uploading…' : 'Upload and edit' }}
        </button>
        <button type="submit" :disabled="!file || uploading"
          class="rounded-xl border border-slate-700 px-6 py-3 disabled:opacity-50">Upload only</button>
        <RouterLink to="/gallery" class="rounded-xl px-6 py-3 text-slate-300 hover:text-white">Cancel</RouterLink>
      </div>
    </form>

    <p class="text-sm text-slate-400">Each upload gets an automatic safety check and is indexed so you can search for it.</p>
  </div>
</template>
