<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { listImages, type ImageRecord } from '@/api/images'
import { listJobs, type Job } from '@/api/jobs'

const auth = useAuthStore()

const loading = ref(true)
const loadError = ref<string | null>(null)
const imgs = ref<ImageRecord[]>([])
const imgTotal = ref(0)
const jobList = ref<Job[]>([])

const range = ref<7 | 30>(7)
const selectedDay = ref<string | null>(null)
const selectedTool = ref<string | null>(null)

let timer: ReturnType<typeof setInterval> | undefined

async function load(silent = false) {
  try {
    const [i, j] = await Promise.all([listImages(100, 0), listJobs({ limit: 200 })])
    imgs.value = i.images
    imgTotal.value = typeof i.count === 'number' && i.count >= i.images.length ? i.count : i.images.length
    jobList.value = j.jobs
    loadError.value = null
  } catch (e: any) {
    if (!silent) loadError.value = e?.response?.data?.error ?? 'Could not load your dashboard.'
  } finally {
    loading.value = false
  }
}

const hasActive = computed(() => jobList.value.some((j) => j.status === 'pending' || j.status === 'running'))

onMounted(() => {
  load()
  timer = setInterval(() => { if (hasActive.value) load(true) }, 5000)
})
onUnmounted(() => { if (timer) clearInterval(timer) })

const jobNames: Record<string, string> = {
  resize: 'Resize', convert: 'Format conversion', remove_bg: 'Background removal', inpaint: 'Erase or replace',
  dehaze: 'Dehaze', generate: 'Text to image', img2img: 'Restyle', controlnet: 'Sketch guided',
  detect_objects: 'Find objects', detect_ai: 'AI-made check', detect_nsfw: 'Safety check', embed: 'Search indexing',
}
const jobName = (t: string) => jobNames[t] ?? t

const shortcuts = [
  { tool: 'generate', title: 'Text to image', text: 'Create from words', bg: 'from-[#b5176b] to-[#6d28d9]' },
  { tool: 'remove_bg', title: 'Remove background', text: 'Cut out the subject', bg: 'from-[#075985] to-[#4338ca]' },
  { tool: 'inpaint', title: 'Erase or replace', text: 'Fix any area', bg: 'from-[#047857] to-[#0e7490]' },
  { tool: 'detect_ai', title: 'AI-made check', text: 'Is it generated?', bg: 'from-[#b45309] to-[#be185d]' },
]

const name = computed(() => auth.user?.email?.split('@')[0] ?? '')
const greeting = computed(() => {
  const h = new Date().getHours()
  return h < 5 ? 'Working late' : h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening'
})
const today = new Date().toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' })

function dayKey(d: Date) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const inRange = computed(() => {
  const start = new Date()
  start.setHours(0, 0, 0, 0)
  start.setDate(start.getDate() - (range.value - 1))
  return jobList.value.filter((j) => j.created_at && new Date(j.created_at) >= start)
})

const days = computed(() => {
  const counts: Record<string, number> = {}
  for (const j of inRange.value) {
    const k = dayKey(new Date(j.created_at as string))
    counts[k] = (counts[k] ?? 0) + 1
  }
  const out: { key: string; label: string; count: number }[] = []
  for (let n = range.value - 1; n >= 0; n--) {
    const d = new Date()
    d.setHours(0, 0, 0, 0)
    d.setDate(d.getDate() - n)
    const k = dayKey(d)
    out.push({
      key: k,
      label: range.value === 7 ? d.toLocaleDateString(undefined, { weekday: 'short' }) : String(d.getDate()),
      count: counts[k] ?? 0,
    })
  }
  return out
})
const maxDay = computed(() => Math.max(1, ...days.value.map((d) => d.count)))

const toolUsage = computed(() => {
  const counts: Record<string, number> = {}
  for (const j of inRange.value) counts[j.type] = (counts[j.type] ?? 0) + 1
  return Object.entries(counts)
    .map(([type, count]) => ({ type, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 6)
})
const maxTool = computed(() => Math.max(1, ...toolUsage.value.map((t) => t.count)))

const finished = computed(() => inRange.value.filter((j) => ['done', 'failed', 'timeout'].includes(j.status)))
const successRate = computed(() =>
  finished.value.length ? Math.round((finished.value.filter((j) => j.status === 'done').length / finished.value.length) * 100) : null,
)
const flagged = computed(() => imgs.value.filter((i) => i.nsfw_flagged).length)

const feed = computed(() =>
  inRange.value
    .filter((j) => !selectedDay.value || dayKey(new Date(j.created_at as string)) === selectedDay.value)
    .filter((j) => !selectedTool.value || j.type === selectedTool.value)
    .slice(0, 8),
)
const filtering = computed(() => !!selectedDay.value || !!selectedTool.value)

function toggleDay(k: string) { selectedDay.value = selectedDay.value === k ? null : k }
function toggleTool(t: string) { selectedTool.value = selectedTool.value === t ? null : t }
function clearFilters() { selectedDay.value = null; selectedTool.value = null }
function setRange(r: 7 | 30) { range.value = r; selectedDay.value = null }

function thumbFor(job: Job) {
  return job.image_id ? imgs.value.find((i) => i.id === job.image_id)?.thumb_url ?? null : null
}

function ago(iso: string | null) {
  if (!iso) return ''
  const s = Math.max(1, Math.round((Date.now() - new Date(iso).getTime()) / 1000))
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`
  return `${Math.floor(s / 86400)} d ago`
}

const statusStyle: Record<string, string> = {
  done: 'bg-emerald-400/15 text-emerald-300',
  failed: 'bg-rose-400/15 text-rose-300',
  timeout: 'bg-rose-400/15 text-rose-300',
  running: 'bg-cyan-400/15 text-cyan-300',
  pending: 'bg-amber-400/15 text-amber-300',
}
const statusLabel: Record<string, string> = {
  done: 'Done', failed: 'Failed', timeout: 'Timed out', running: 'Working', pending: 'Queued',
}

const recent = computed(() => imgs.value.slice(0, 8))
</script>

<template>
  <div class="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
    <!-- Hero -->
    <section class="relative overflow-hidden rounded-3xl bg-cta p-7 text-white shadow-hero sm:p-9">
      <div class="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-white/15 blur-3xl"></div>
      <div class="pointer-events-none absolute -bottom-20 left-1/3 h-56 w-56 rounded-full bg-cyan-300/20 blur-3xl"></div>
      <div class="relative flex flex-wrap items-end justify-between gap-6">
        <div class="min-w-0">
          <p class="text-sm text-white/75">{{ today }}</p>
          <h1 class="mt-1 break-words font-display text-3xl font-bold sm:text-4xl">{{ greeting }}, {{ name }}</h1>
          <p class="mt-2 max-w-md text-sm text-white/80">
            <template v-if="hasActive">Your images are being worked on right now. This page updates itself.</template>
            <template v-else>Pick up where you left off, or start something new.</template>
          </p>
          <div class="mt-5 flex flex-wrap gap-2">
            <RouterLink to="/upload" class="rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-violet-700 transition hover:scale-[1.03]">
              + Upload image
            </RouterLink>
            <RouterLink to="/editor" class="rounded-xl border border-white/40 px-4 py-2.5 text-sm font-semibold transition hover:bg-white/10">
              Open Studio
            </RouterLink>
          </div>
        </div>
        <RouterLink to="/profile" class="group rounded-2xl border border-white/25 bg-white/10 px-6 py-4 text-right backdrop-blur transition hover:bg-white/20">
          <span class="block text-xs text-white/75">Credits</span>
          <span class="block font-display text-5xl font-bold leading-none">{{ auth.user?.credits ?? 0 }}</span>
          <span class="mt-1 block text-xs text-white/80 group-hover:underline">Top up</span>
        </RouterLink>
      </div>
    </section>

    <p v-if="loadError" class="rounded-xl border border-rose-400/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
      {{ loadError }}
      <button class="ml-2 underline" @click="load()">Try again</button>
    </p>

    <!-- Stats -->
    <section aria-label="Summary" class="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <template v-if="loading">
        <div v-for="n in 4" :key="n" class="h-24 animate-pulse rounded-2xl bg-white/5"></div>
      </template>
      <template v-else>
        <RouterLink to="/gallery" class="rounded-2xl border border-white/10 bg-surface-900/70 p-4 transition hover:-translate-y-0.5 hover:border-brand-400/50">
          <span class="text-xs text-slate-400">Images</span>
          <span class="mt-1 block font-display text-3xl font-bold text-white">{{ imgTotal }}</span>
          <span class="text-xs text-slate-500">in your library</span>
        </RouterLink>
        <div class="rounded-2xl border border-white/10 bg-surface-900/70 p-4">
          <span class="text-xs text-slate-400">Edits, last {{ range }} days</span>
          <span class="mt-1 block font-display text-3xl font-bold text-white">{{ inRange.length }}</span>
          <span class="text-xs text-slate-500">{{ hasActive ? 'some still running' : 'all finished' }}</span>
        </div>
        <div class="rounded-2xl border border-white/10 bg-surface-900/70 p-4">
          <span class="text-xs text-slate-400">Success rate</span>
          <span class="mt-1 block font-display text-3xl font-bold" :class="successRate === null ? 'text-slate-500' : 'text-emerald-300'">
            {{ successRate === null ? '–' : successRate + '%' }}
          </span>
          <div class="mt-1 h-1.5 overflow-hidden rounded-full bg-white/10">
            <div class="h-full rounded-full bg-emerald-400 transition-all duration-700" :style="{ width: (successRate ?? 0) + '%' }"></div>
          </div>
        </div>
        <div class="rounded-2xl border border-white/10 bg-surface-900/70 p-4">
          <span class="text-xs text-slate-400">Flagged images</span>
          <span class="mt-1 block font-display text-3xl font-bold" :class="flagged ? 'text-amber-300' : 'text-white'">{{ flagged }}</span>
          <span class="text-xs text-slate-500">{{ flagged ? 'needs a look' : 'all clear' }}</span>
        </div>
      </template>
    </section>

    <!-- Shortcuts -->
    <section aria-label="Quick start" class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <RouterLink v-for="s in shortcuts" :key="s.tool" :to="{ name: 'editor', query: { tool: s.tool } }"
        class="rounded-2xl bg-gradient-to-br p-5 transition hover:-translate-y-0.5 hover:shadow-glow-sm" :class="s.bg">
        <span class="block font-semibold text-white">{{ s.title }}</span>
        <span class="mt-1 block text-sm text-white/80">{{ s.text }}</span>
      </RouterLink>
    </section>

    <div class="grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
      <!-- Activity chart -->
      <section class="rounded-3xl border border-white/10 bg-surface-900/70 p-5 backdrop-blur">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 class="font-display text-lg font-semibold text-white">Your activity</h2>
            <p class="text-xs text-slate-400">Tap a bar to see that day.</p>
          </div>
          <div class="inline-flex rounded-full border border-white/10 bg-white/5 p-1 text-xs">
            <button class="rounded-full px-3 py-1 transition" :class="range === 7 ? 'bg-white/15 text-white' : 'text-slate-400'" @click="setRange(7)">7 days</button>
            <button class="rounded-full px-3 py-1 transition" :class="range === 30 ? 'bg-white/15 text-white' : 'text-slate-400'" @click="setRange(30)">30 days</button>
          </div>
        </div>

        <div class="mt-5 flex h-40 items-end gap-1.5" role="group" aria-label="Edits per day">
          <button v-for="d in days" :key="d.key" type="button" class="group flex h-full min-w-0 flex-1 flex-col items-center justify-end gap-1"
            :title="`${d.count} edit${d.count === 1 ? '' : 's'} on ${d.key}`" :aria-pressed="selectedDay === d.key" @click="toggleDay(d.key)">
            <span class="text-[10px] text-slate-400 opacity-0 transition group-hover:opacity-100" :class="selectedDay === d.key ? '!opacity-100' : ''">{{ d.count }}</span>
            <span class="w-full rounded-t-lg transition-all duration-500"
              :class="selectedDay === d.key ? 'bg-cta shadow-glow-sm' : d.count ? 'bg-violet-500/60 group-hover:bg-violet-400' : 'bg-white/10'"
              :style="{ height: d.count ? Math.max(8, (d.count / maxDay) * 100) + '%' : '4px' }"></span>
          </button>
        </div>
        <div class="mt-2 flex gap-1.5 text-[10px] text-slate-500">
          <span v-for="(d, i) in days" :key="'l' + d.key" class="min-w-0 flex-1 truncate text-center"
            :class="range === 30 && i % 5 !== 0 ? 'invisible' : ''">{{ d.label }}</span>
        </div>

        <h3 class="mt-6 text-xs font-semibold uppercase tracking-wider text-slate-400">Most used tools</h3>
        <p v-if="!toolUsage.length" class="mt-3 text-sm text-slate-500">Nothing yet. Run a tool in the Studio and it shows up here.</p>
        <ul v-else class="mt-3 space-y-2">
          <li v-for="t in toolUsage" :key="t.type">
            <button type="button" class="group block w-full text-left" :aria-pressed="selectedTool === t.type" @click="toggleTool(t.type)">
              <span class="flex justify-between text-sm" :class="selectedTool === t.type ? 'text-white' : 'text-slate-300'">
                <span>{{ jobName(t.type) }}</span><span class="text-slate-400">{{ t.count }}</span>
              </span>
              <span class="mt-1 block h-2 overflow-hidden rounded-full bg-white/10">
                <span class="block h-full rounded-full transition-all duration-700"
                  :class="selectedTool === t.type ? 'bg-cta' : 'bg-violet-500/70 group-hover:bg-violet-400'"
                  :style="{ width: (t.count / maxTool) * 100 + '%' }"></span>
              </span>
            </button>
          </li>
        </ul>
      </section>

      <!-- Feed -->
      <section class="rounded-3xl border border-white/10 bg-surface-900/70 p-5 backdrop-blur">
        <div class="flex items-center justify-between">
          <h2 class="font-display text-lg font-semibold text-white">Recent activity</h2>
          <button v-if="filtering" class="rounded-full bg-white/10 px-3 py-1 text-xs text-slate-200 hover:bg-white/20" @click="clearFilters">
            Clear filter ✕
          </button>
        </div>

        <div v-if="loading" class="mt-4 space-y-3">
          <div v-for="n in 4" :key="n" class="h-12 animate-pulse rounded-xl bg-white/5"></div>
        </div>
        <p v-else-if="!feed.length" class="mt-4 rounded-xl border border-dashed border-white/10 p-5 text-center text-sm text-slate-500">
          {{ filtering ? 'No edits match this filter.' : 'No edits yet. Try one of the quick starts.' }}
        </p>
        <ul v-else class="mt-4 space-y-2">
          <li v-for="j in feed" :key="j.id">
            <RouterLink :to="j.image_id ? { name: 'editor', query: { image: j.image_id, tool: j.type } } : { name: 'editor', query: { tool: j.type } }"
              class="flex items-center gap-3 rounded-xl p-2 transition hover:bg-white/5">
              <span class="h-11 w-11 shrink-0 overflow-hidden rounded-lg bg-white/5">
                <img v-if="j.result_url || thumbFor(j)" :src="(j.result_url || thumbFor(j)) as string" class="h-full w-full object-cover" alt="" />
              </span>
              <span class="min-w-0 flex-1">
                <span class="block truncate text-sm font-medium text-slate-100">{{ jobName(j.type) }}</span>
                <span class="block text-xs text-slate-500">{{ ago(j.created_at) }}</span>
              </span>
              <span class="shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-medium" :class="statusStyle[j.status] ?? 'bg-white/10 text-slate-300'">
                <span v-if="j.status === 'running' || j.status === 'pending'" class="mr-1 inline-block h-1.5 w-1.5 animate-pulse rounded-full bg-current"></span>{{ statusLabel[j.status] ?? j.status }}
              </span>
            </RouterLink>
          </li>
        </ul>
      </section>
    </div>

    <!-- Recent images -->
    <section class="rounded-3xl border border-white/10 bg-surface-900/70 p-5 backdrop-blur">
      <div class="flex items-center justify-between">
        <h2 class="font-display text-lg font-semibold text-white">Recent images</h2>
        <RouterLink to="/gallery" class="text-sm text-brand-300 hover:text-brand-200">View library →</RouterLink>
      </div>
      <div v-if="loading" class="mt-4 grid grid-cols-4 gap-3 sm:grid-cols-8">
        <div v-for="n in 8" :key="n" class="aspect-square animate-pulse rounded-xl bg-white/5"></div>
      </div>
      <div v-else-if="!recent.length" class="mt-4 rounded-2xl border border-dashed border-white/15 p-8 text-center">
        <p class="text-sm text-slate-400">Your library is empty.</p>
        <RouterLink to="/upload" class="mt-3 inline-block rounded-xl bg-cta px-5 py-2.5 text-sm font-semibold text-white">Upload your first image</RouterLink>
      </div>
      <div v-else class="mt-4 grid grid-cols-4 gap-3 sm:grid-cols-8">
        <RouterLink v-for="img in recent" :key="img.id" :to="{ name: 'editor', query: { image: img.id } }" :title="img.filename ?? img.id"
          class="group relative aspect-square overflow-hidden rounded-xl bg-white/5">
          <img :src="img.thumb_url || undefined" class="h-full w-full object-cover transition duration-300 group-hover:scale-110" alt="" />
          <span class="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/70 to-transparent p-1.5 text-center text-[11px] font-medium text-white opacity-0 transition group-hover:opacity-100">Edit</span>
        </RouterLink>
      </div>
    </section>
  </div>
</template>
