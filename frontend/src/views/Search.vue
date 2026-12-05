<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { semanticSearch, similarSearch, type SearchResult } from '@/api/search'

const route = useRoute()
const query = ref('')
const results = ref<SearchResult[]>([])
const more = ref<SearchResult[]>([])
const showMore = ref(false)
const visible = computed(() => (showMore.value ? [...results.value, ...more.value] : results.value))
const loading = ref(false)
const error = ref<string | null>(null)
const mode = ref<'semantic' | 'similar' | null>(null)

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
  <div class="mx-auto max-w-6xl space-y-6 px-6 py-10">
    <h1 class="font-display text-4xl font-semibold">Find it by describing it</h1>

    <form @submit.prevent="search" class="flex max-w-3xl flex-col gap-3 sm:flex-row">
      <label class="flex-1">
        <span class="sr-only">Search your images</span>
        <input v-model="query" placeholder="e.g. sunset over mountains"
          class="h-14 w-full rounded-2xl border border-violet-500/60 bg-slate-900 px-5 text-lg outline-none focus:border-brand-400" />
      </label>
      <button type="submit" :disabled="loading"
        class="h-14 rounded-2xl bg-cta px-8 font-semibold text-white disabled:opacity-50">{{ loading ? 'Searching…' : 'Search' }}</button>
    </form>

    <div class="flex flex-wrap items-center gap-2">
      <span class="text-sm text-slate-400">Try</span>
      <button v-for="s in suggestions" :key="s" @click="useSuggestion(s)"
        class="rounded-full border border-slate-700 px-4 py-3 text-sm hover:border-brand-500">{{ s }}</button>
    </div>

    <div v-if="error" class="rounded-xl bg-rose-500/10 px-4 py-3 text-sm text-rose-300">{{ error }}</div>

    <p v-if="mode === 'similar' && !loading" class="text-sm text-slate-300">Showing images similar to your selection.</p>

    <p v-if="loading" class="py-10 text-center text-slate-400">Searching…</p>

    <div v-else-if="visible.length > 0" class="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4">
      <article v-for="r in visible" :key="r.image_id"
        class="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900">
        <div class="aspect-square bg-slate-950">
          <img v-if="r.thumb_url" :src="r.thumb_url" :alt="r.filename ?? 'result'" class="h-full w-full object-cover" />
          <div v-else class="flex h-full items-center justify-center text-xs text-slate-500">no thumbnail</div>
        </div>
        <div class="space-y-2 p-3">
          <div class="truncate text-sm font-semibold">{{ r.filename ?? r.image_id.slice(0, 8) }}</div>
          <div class="text-xs" :class="matchLabel(r).cls">{{ matchLabel(r).text }}</div>
          <div class="flex gap-2">
            <RouterLink :to="{ name: 'editor', query: { image: r.image_id } }"
              class="flex-1 rounded-xl bg-violet-800/70 py-3 text-center text-sm font-semibold hover:bg-violet-700">Edit</RouterLink>
            <button @click="similar(r.image_id)"
              class="flex-1 rounded-xl border border-slate-700 py-3 text-sm hover:border-brand-500">Similar</button>
          </div>
        </div>
      </article>
    </div>

    <div v-else class="rounded-2xl border-2 border-dashed border-slate-700 p-12 text-center text-slate-400">
      {{ mode !== null ? 'No strong matches.' : 'Describe what you are looking for, or open Similar on any image.' }}
    </div>

    <div v-if="!loading && !showMore && more.length > 0" class="text-center">
      <button type="button" @click="showMore = true"
        class="rounded-xl border border-slate-700 px-6 py-3 text-sm hover:border-brand-500">Show more results ({{ more.length }})</button>
    </div>
  </div>
</template>
