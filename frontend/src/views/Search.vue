<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { semanticSearch, similarSearch, type SearchResult } from '@/api/search'
import { friendlyError } from '@/composables/friendlyError'

const route = useRoute()
const query = ref('')
const results = ref<SearchResult[]>([])
const more = ref<SearchResult[]>([])
const showMore = ref(false)
const visible = computed(() => (showMore.value ? [...results.value, ...more.value] : results.value))
const loading = ref(false)
const error = ref<string | null>(null)
const mode = ref<'semantic' | 'similar' | null>(null)
const lastSimilarId = ref<string | null>(null)

const suggestions = ['sunset over mountains', 'a bird close-up', 'portrait with flowers']

async function search() {
  if (!query.value.trim()) return
  loading.value = true
  error.value = null
  mode.value = 'semantic'
  more.value = []
  showMore.value = false
  try {
    const res = await semanticSearch(query.value, 30)
    results.value = res?.results ?? []
    more.value = res?.more ?? []
  } catch (e: any) {
    error.value = e?.response?.data?.error ?? 'search_failed'
    results.value = []
  } finally {
    loading.value = false
  }
}

async function similar(imageId: string) {
  lastSimilarId.value = imageId
  loading.value = true
  error.value = null
  mode.value = 'similar'
  more.value = []
  showMore.value = false
  try {
    const res = await similarSearch(imageId, 30)
    results.value = res?.results ?? []
    more.value = res?.more ?? []
  } catch (e: any) {
    error.value = e?.response?.data?.error ?? 'similar_failed'
    results.value = []
  } finally {
    loading.value = false
  }
}

function retry() {
  if (mode.value === 'similar' && lastSimilarId.value) similar(lastSimilarId.value)
  else search()
}

function clearAll() {
  query.value = ''
  results.value = []
  more.value = []
  showMore.value = false
  error.value = null
  mode.value = null
}

function useSuggestion(s: string) {
  query.value = s
  search()
}

function matchLabel(r: SearchResult) {
  return more.value.some((m) => m.image_id === r.image_id)
    ? { text: 'Possible match', cls: 'text-slate-400' }
    : { text: 'Strong match', cls: 'text-emerald-300' }
}

onMounted(() => {
  const id = route.query.similar
  if (typeof id === 'string' && id) similar(id)
})
</script>

<template>
  <div class="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6 sm:py-10">
    <header>
      <h1 class="font-display text-3xl font-semibold sm:text-4xl">Find it by describing it</h1>
      <p class="mt-2 text-sm text-slate-300">Search your own images with plain words, or open Similar on any image.</p>
    </header>

    <form @submit.prevent="search" class="flex max-w-3xl flex-col gap-3 sm:flex-row">
      <label class="relative flex-1">
        <span class="sr-only">Search your images</span>
        <svg class="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>
        <input v-model="query" placeholder="e.g. sunset over mountains"
          class="h-14 w-full rounded-2xl border border-violet-500/60 bg-slate-900 pl-12 pr-12 text-base outline-none focus:border-brand-400 sm:text-lg" />
        <button v-if="query || mode" type="button" aria-label="Clear search" @click="clearAll"
          class="absolute right-2 top-1/2 flex h-10 w-10 -translate-y-1/2 items-center justify-center rounded-xl text-slate-400 hover:text-white">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>
        </button>
      </label>
      <button type="submit" :disabled="loading || !query.trim()"
        class="h-14 rounded-2xl bg-cta px-8 font-semibold text-white shadow-glow-sm disabled:opacity-50">{{ loading ? 'Searching…' : 'Search' }}</button>
    </form>

    <div class="flex flex-wrap items-center gap-2">
      <span class="text-sm text-slate-400">Try</span>
      <button v-for="s in suggestions" :key="s" @click="useSuggestion(s)"
        class="rounded-full border border-slate-700 px-4 py-3 text-sm transition hover:border-brand-500 hover:bg-white/5">{{ s }}</button>
    </div>

    <div v-if="error" role="alert" class="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-rose-500/30 bg-rose-500/10 px-5 py-4">
      <span class="text-sm text-rose-200">{{ friendlyError(error) }}</span>
      <button type="button" @click="retry" class="rounded-xl border border-rose-400/40 px-4 py-2.5 text-sm font-semibold text-rose-100 hover:bg-rose-500/20">Try again</button>
    </div>

    <p v-if="mode === 'similar' && !loading && !error" class="text-sm text-slate-300">Showing images similar to your selection.</p>
    <p v-else-if="mode === 'semantic' && !loading && !error && visible.length" class="text-sm text-slate-400">{{ visible.length }} {{ visible.length === 1 ? 'result' : 'results' }}</p>

    <div v-if="loading" class="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4" aria-busy="true" aria-label="Searching">
      <div v-for="n in 8" :key="n" class="animate-pulse overflow-hidden rounded-2xl border border-slate-800 bg-slate-900">
        <div class="aspect-square bg-slate-800/70"></div>
        <div class="space-y-2 p-3"><div class="h-4 w-3/4 rounded bg-slate-800"></div><div class="h-3 w-1/3 rounded bg-slate-800/70"></div><div class="h-11 rounded-xl bg-slate-800/60"></div></div>
      </div>
    </div>

    <div v-else-if="visible.length > 0" class="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4">
      <article v-for="r in visible" :key="r.image_id"
        class="group overflow-hidden rounded-2xl border border-slate-800 bg-slate-900 transition hover:border-brand-500/60 hover:shadow-glow-sm">
        <div class="aspect-square overflow-hidden bg-slate-950">
          <img v-if="r.thumb_url" :src="r.thumb_url" :alt="r.filename ?? 'result'" loading="lazy" class="h-full w-full object-cover transition duration-300 group-hover:scale-105" />
          <div v-else class="flex h-full items-center justify-center text-xs text-slate-500">no thumbnail</div>
        </div>
        <div class="space-y-2 p-3">
          <div class="truncate text-sm font-semibold">{{ r.filename ?? r.image_id.slice(0, 8) }}</div>
          <div class="flex items-center gap-1.5 text-xs" :class="matchLabel(r).cls">
            <span class="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true"></span>{{ matchLabel(r).text }}
          </div>
          <div class="flex gap-2">
            <RouterLink :to="{ name: 'editor', query: { image: r.image_id } }"
              class="flex-1 rounded-xl bg-violet-800/70 py-3 text-center text-sm font-semibold hover:bg-violet-700">Edit</RouterLink>
            <button @click="similar(r.image_id)"
              class="flex-1 rounded-xl border border-slate-700 py-3 text-sm hover:border-brand-500">Similar</button>
          </div>
        </div>
      </article>
    </div>

    <div v-else-if="!error" class="rounded-2xl border-2 border-dashed border-slate-700 p-12 text-center">
      <p class="text-lg font-semibold">{{ mode !== null ? 'No strong matches' : 'Nothing searched yet' }}</p>
      <p class="mt-1 text-sm text-slate-400">{{ mode !== null ? 'Try different words, or upload more images to search through.' : 'Describe what you are looking for, or open Similar on any image.' }}</p>
      <RouterLink v-if="mode !== null" to="/upload" class="mt-5 inline-block rounded-xl border border-slate-700 px-5 py-3 text-sm hover:border-brand-500">Upload an image</RouterLink>
    </div>

    <div v-if="!loading && !showMore && more.length > 0" class="text-center">
      <button type="button" @click="showMore = true"
        class="rounded-xl border border-slate-700 px-6 py-3 text-sm hover:border-brand-500">Show more results ({{ more.length }})</button>
    </div>
  </div>
</template>
