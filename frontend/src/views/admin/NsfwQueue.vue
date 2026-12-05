<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { nsfwQueue, approveNsfw, rejectNsfw, type NsfwQueueItem } from '@/api/admin'

const items = ref<NsfwQueueItem[]>([])
const loading = ref(false)
const error = ref<string | null>(null)
const q = ref('')
const busyId = ref<string | null>(null)

const filtered = computed(() => {
  const needle = q.value.trim().toLowerCase()
  if (!needle) return items.value
  return items.value.filter((i) => (i.filename ?? '').toLowerCase().includes(needle))
})

async function refresh() {
  loading.value = true
  error.value = null
  try {
    const res = await nsfwQueue()
    items.value = res.images
  } catch (e: any) {
    error.value = e?.response?.data?.error ?? 'load_failed'
  } finally {
    loading.value = false
  }
}

async function approve(id: string) {
  busyId.value = id
  try {
    await approveNsfw(id)
    items.value = items.value.filter((i) => i.id !== id)
  } finally {
    busyId.value = null
  }
}

async function reject(id: string) {
  if (!confirm('Reject and permanently delete this image?')) return
  busyId.value = id
  try {
    await rejectNsfw(id)
    items.value = items.value.filter((i) => i.id !== id)
  } finally {
    busyId.value = null
  }
}

onMounted(refresh)
</script>

<template>
  <div class="space-y-4">
    <header class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 class="font-display text-3xl font-bold tracking-tight text-white">NSFW Queue</h1>
        <p class="text-sm text-white/60">
          {{ filtered.length }} of {{ items.length }} flagged images awaiting review.
        </p>
      </div>
      <div class="flex gap-2">
        <input
          v-model="q"
          type="search"
          placeholder="Search filename…"
          class="w-64 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-sm text-white placeholder-white/30 focus:border-brand-400/50 focus:outline-none"
        />
        <button
          class="rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-sm text-white/70 hover:bg-white/10 disabled:opacity-50"
          :disabled="loading"
          @click="refresh"
        >
          {{ loading ? 'Loading…' : 'Refresh' }}
        </button>
      </div>
    </header>

    <div v-if="error" class="rounded-lg bg-rose-500/10 px-3 py-2 text-sm text-rose-300">
      {{ error }}
    </div>

    <div
      v-if="!loading && !filtered.length"
      class="rounded-2xl border border-dashed border-white/10 bg-white/5 p-10 text-center text-sm text-white/40"
    >
      {{ items.length ? 'No images match your search.' : 'Nothing flagged. Queue is clean.' }}
    </div>

    <div v-else-if="!loading" class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
      <div
        v-for="item in filtered"
        :key="item.id"
        class="overflow-hidden rounded-2xl border border-white/10 bg-surface-900/70 backdrop-blur"
      >
        <a
          :href="item.original_url ?? '#'"
          target="_blank"
          rel="noopener"
          class="block aspect-square overflow-hidden bg-black/40"
        >
          <img
            v-if="item.thumb_url"
            :src="item.thumb_url ?? undefined"
            :alt="item.filename ?? 'flagged image'"
            class="h-full w-full object-cover transition hover:scale-105"
          />
          <div v-else class="flex h-full items-center justify-center text-xs text-white/30">no thumb</div>
        </a>
        <div class="space-y-2 p-4">
          <div class="flex items-center justify-between text-xs">
            <span class="truncate text-white/50" :title="item.filename ?? ''">
              {{ item.filename ?? 'untitled' }}
            </span>
            <span class="rounded-full bg-brand-500/20 px-2 py-0.5 text-brand-300">
              {{ item.nsfw_score?.toFixed(2) ?? '—' }}
            </span>
          </div>
          <div class="truncate font-mono text-xs text-white/40" :title="item.user_id">
            user: {{ item.user_id.slice(0, 8) }}…
          </div>
          <div class="flex gap-2">
            <button
              class="flex-1 rounded-lg bg-emerald-500/20 px-3 py-1.5 text-sm text-emerald-300 hover:bg-emerald-500/30 disabled:opacity-50"
              :disabled="busyId === item.id"
              @click="approve(item.id)"
            >
              Approve
            </button>
            <button
              class="flex-1 rounded-lg bg-rose-500/20 px-3 py-1.5 text-sm text-rose-300 hover:bg-rose-500/30 disabled:opacity-50"
              :disabled="busyId === item.id"
              @click="reject(item.id)"
            >
              Reject
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>