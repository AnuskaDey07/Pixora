<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useImagesStore } from '@/stores/images'
import { useJobsStore } from '@/stores/jobs'
import { useAuthStore } from '@/stores/auth'
import ImageCard from '@/components/ImageCard.vue'
import { friendlyError } from '@/composables/friendlyError'
import { askConfirm, notify } from '@/composables/useToast'
import { deleteImage } from '@/api/images'

const images = useImagesStore()
const jobs = useJobsStore()
const auth = useAuthStore()
const router = useRouter()

const PAGE_SIZE = 12
const page = ref(0)

const canPrev = computed(() => page.value > 0)
const canNext = computed(() => images.items.length === PAGE_SIZE)
const name = computed(() => auth.user?.email?.split('@')[0] ?? '')

const quick = [
  { tool: 'generate', title: 'Text to image', text: 'Create from a prompt', bg: 'from-[#b5176b] to-[#6d28d9]' },
  { tool: 'remove_bg', title: 'Remove background', text: 'Cut out the subject', bg: 'from-[#075985] to-[#4338ca]' },
  { tool: 'inpaint', title: 'Erase or replace', text: 'Generative fill on any area', bg: 'from-[#047857] to-[#0e7490]' },
  { tool: 'detect_ai', title: 'Check if AI-made', text: 'Run AI detection', bg: 'from-[#b45309] to-[#be185d]' },
]

const jobNames: Record<string, string> = {
  resize: 'Resize', convert: 'Format conversion', remove_bg: 'Background removal', inpaint: 'Erase or replace',
  dehaze: 'Dehaze', generate: 'Text to image', img2img: 'Restyle', controlnet: 'Sketch guided',
  detect_objects: 'Find objects', detect_ai: 'AI-made check', detect_nsfw: 'Safety check', embed: 'Search indexing',
}
const jobName = (t: string) => jobNames[t] ?? t

async function loadPage() {
  await images.refresh(PAGE_SIZE, page.value * PAGE_SIZE)
}
function nextPage() {
  if (!canNext.value) return
  page.value += 1
  loadPage()
}
function prevPage() {
  if (!canPrev.value) return
  page.value -= 1
  loadPage()
}

onMounted(async () => {
  await Promise.all([loadPage(), jobs.refresh({ limit: 10 })])
})

async function handleDelete(id: string) {
  const idx = images.items.findIndex((i) => i.id === id)
  if (idx < 0) return
  const ok = await askConfirm({
    title: 'Delete this image?',
    message: 'It leaves your library right away. You can undo for a few seconds.',
    confirmLabel: 'Delete',
    danger: true,
  })
  if (!ok) return
  const removed = images.items[idx]
  images.items = images.items.filter((i) => i.id !== id)
  let undone = false
  const timer = setTimeout(async () => {
    if (undone) return
    try {
      await deleteImage(id)
    } catch {
      images.items = [removed, ...images.items]
      notify("Couldn't delete the image, so it was put back.", { kind: 'error' })
    }
  }, 6000)
  notify(`${removed.filename ?? 'Image'} deleted`, {
    actionLabel: 'Undo',
    onAction: () => {
      undone = true
      clearTimeout(timer)
      images.items = [...images.items.slice(0, idx), removed, ...images.items.slice(idx)]
    },
  })
  if (images.items.length === 0 && page.value > 0) {
    page.value -= 1
    loadPage()
  }
}

function findSimilar(id: string) {
  router.push({ name: 'search', query: { similar: id } })
}
</script>

<template>
  <div class="mx-auto max-w-7xl space-y-8 px-6 py-8">
    <header class="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 class="font-display text-3xl font-semibold">Good to see you, {{ name }}</h1>
        <p class="mt-1 text-sm text-slate-300">Pick an image to edit, or start something new.</p>
      </div>
      <RouterLink to="/search" class="flex h-12 w-full items-center rounded-xl border border-slate-700 bg-slate-900 px-4 text-sm text-slate-300 sm:w-80">
        Describe an image to find it
      </RouterLink>
    </header>

    <section aria-label="Quick actions" class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <RouterLink v-for="q in quick" :key="q.title" :to="{ name: 'editor', query: { tool: q.tool } }"
        class="rounded-2xl bg-gradient-to-br p-5 transition hover:-translate-y-0.5" :class="q.bg">
        <span class="block font-semibold">{{ q.title }}</span>
        <span class="mt-1 block text-sm text-white/80">{{ q.text }}</span>
      </RouterLink>
    </section>

    <div class="flex flex-col gap-8 xl:flex-row xl:items-start">
      <section class="min-w-0 flex-1 space-y-5">
        <div class="flex items-center justify-between">
          <h2 class="font-display text-xl font-semibold">
            Your images
            <span v-if="images.items.length" class="ml-2 text-sm font-normal text-slate-400">page {{ page + 1 }}</span>
          </h2>
          <RouterLink to="/upload" class="rounded-xl bg-cta px-4 py-3 text-sm font-semibold text-white">Upload image</RouterLink>
        </div>

        <div v-if="images.loading && images.items.length === 0" class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4" aria-busy="true" aria-label="Loading your images">
          <div v-for="n in 6" :key="n" class="animate-pulse overflow-hidden rounded-2xl border border-slate-800 bg-slate-900">
            <div class="aspect-square bg-slate-800/70"></div>
            <div class="space-y-3 p-3"><div class="h-4 w-2/3 rounded bg-slate-800"></div><div class="h-3 w-1/3 rounded bg-slate-800/70"></div><div class="h-11 rounded-xl bg-slate-800/60"></div></div>
          </div>
        </div>

        <div v-else-if="images.error && images.items.length === 0" role="alert"
          class="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-10 text-center">
          <p class="text-lg font-semibold text-rose-200">{{ friendlyError(images.error) }}</p>
          <p class="mt-1 text-sm text-rose-200/70">Your images are safe. This is only a loading problem.</p>
          <button @click="loadPage" class="mt-5 rounded-xl bg-cta px-6 py-3 font-semibold text-white">Try again</button>
        </div>

        <div v-else-if="images.items.length === 0 && page === 0"
          class="rounded-2xl border-2 border-dashed border-slate-700 p-14 text-center">
          <p class="text-lg font-semibold">No images yet</p>
          <p class="mt-1 text-sm text-slate-400">Upload a PNG, JPEG or WebP to get started.</p>
          <RouterLink to="/upload" class="mt-5 inline-block rounded-xl bg-cta px-6 py-3 font-semibold text-white">Upload your first image</RouterLink>
        </div>

        <div v-else-if="images.items.length === 0" class="rounded-2xl border-2 border-dashed border-slate-700 p-14 text-center">
          <p class="text-slate-300">Nothing on this page.</p>
          <button @click="prevPage" class="mt-3 text-brand-400 hover:underline">← Previous page</button>
        </div>

        <div v-else class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
          <ImageCard v-for="img in images.items" :key="img.id" :image="img" @delete="handleDelete">
            <div class="flex gap-2">
              <RouterLink :to="{ name: 'editor', query: { image: img.id } }"
                class="flex-1 rounded-xl bg-violet-800/70 py-3 text-center text-sm font-semibold hover:bg-violet-700">Edit</RouterLink>
              <button @click="findSimilar(img.id)"
                class="flex-1 rounded-xl border border-slate-700 py-3 text-sm hover:border-brand-500">Similar</button>
            </div>
          </ImageCard>
        </div>

        <div v-if="images.items.length > 0" class="flex items-center justify-center gap-3 pt-2">
          <button @click="prevPage" :disabled="!canPrev"
            class="rounded-xl border border-slate-700 px-5 py-3 text-sm disabled:cursor-not-allowed disabled:opacity-40">← Previous</button>
          <span class="text-sm text-slate-400">Page {{ page + 1 }}</span>
          <button @click="nextPage" :disabled="!canNext"
            class="rounded-xl border border-slate-700 px-5 py-3 text-sm disabled:cursor-not-allowed disabled:opacity-40">Next →</button>
        </div>
      </section>

      <aside v-if="jobs.items.length > 0" aria-label="Activity"
        class="w-full shrink-0 rounded-2xl border border-slate-800 bg-slate-900 p-5 xl:w-80">
        <h2 class="mb-3 font-display text-lg font-semibold">Activity</h2>
        <ul>
          <li v-for="job in jobs.items.slice(0, 8)" :key="job.id"
            class="flex items-center gap-3 border-t border-slate-800 py-3 first:border-t-0">
            <span aria-hidden="true" class="h-2 w-2 shrink-0 rounded-full"
              :class="{
                'bg-amber-400': job.status === 'pending' || job.status === 'running',
                'bg-emerald-400': job.status === 'done',
                'bg-rose-400': job.status === 'failed' || job.status === 'timeout',
              }" />
            <span class="min-w-0 flex-1">
              <span class="block truncate text-sm font-semibold">{{ jobName(job.type) }}</span>
              <span class="block text-xs capitalize text-slate-400">{{ job.status }}</span>
            </span>
            <a v-if="job.result_url" :href="job.result_url" target="_blank" rel="noopener"
              class="p-2 text-sm text-brand-400 hover:underline">Open</a>
          </li>
        </ul>
      </aside>
    </div>
  </div>
</template>
