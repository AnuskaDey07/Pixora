<template>
  <div class="space-y-6">
    <!-- Header & Controls -->
    <header class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 class="font-display text-3xl font-bold tracking-tight text-white">All Jobs</h1>
        <p class="mt-1 text-sm text-white/50">
          Showing <span class="text-white/80 font-medium">{{ filtered.length }}</span> of {{ jobs.length }} jobs
        </p>
      </div>
      
      <div class="flex flex-wrap gap-3">
        <!-- Custom Status Dropdown -->
        <div class="relative" ref="dropdownRef">
          <button @click="isOpen = !isOpen" @blur="closeDropdown"
            class="flex min-w-[140px] items-center justify-between gap-2 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm text-white/80 transition-colors hover:bg-white/10 focus:outline-none focus:ring-2 focus:ring-violet-500/50">
            <span>{{ statusFilter || 'All statuses' }}</span>
            <svg class="h-4 w-4 text-white/40 transition-transform duration-200" :class="{ 'rotate-180': isOpen }" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7" />
            </svg>
          </button>
          
          <Transition enter-active-class="transition duration-100 ease-out" enter-from-class="transform scale-95 opacity-0" enter-to-class="transform scale-100 opacity-100" leave-active-class="transition duration-75 ease-in" leave-from-class="transform scale-100 opacity-100" leave-to-class="transform scale-95 opacity-0">
            <div v-if="isOpen" class="absolute right-0 z-50 mt-2 w-40 overflow-hidden rounded-xl border border-white/10 bg-slate-800 shadow-2xl backdrop-blur">
              <div class="p-1">
                <button v-for="opt in statusOptions" :key="opt.value" @mousedown.prevent="selectStatus(opt.value)"
                  class="flex w-full items-center rounded-lg px-3 py-1.5 text-left text-sm transition-colors"
                  :class="statusFilter === opt.value ? 'bg-violet-500/20 text-violet-300' : 'text-white/70 hover:bg-white/10 hover:text-white'">
                  {{ opt.label }}
                </button>
              </div>
            </div>
          </Transition>
        </div>

        <input v-model="q" type="search" placeholder="Search ID / type…"
          class="w-56 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm text-white placeholder-white/30 transition-colors focus:border-violet-500/50 focus:outline-none focus:ring-2 focus:ring-violet-500/20" />
          
        <button class="flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-sm font-medium text-emerald-300 transition-colors hover:bg-emerald-500/20 disabled:opacity-50"
          @click="downloadCsv" :disabled="!filtered.length">
          <svg class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
          Export
        </button>
      </div>
    </header>

    <!-- Table -->
    <section class="overflow-hidden rounded-3xl border border-white/10 bg-surface-900/70 shadow-xl backdrop-blur">
      <div class="overflow-x-auto">
        <table class="w-full text-left text-sm whitespace-nowrap">
          <thead class="border-b border-white/10 bg-white/[0.02] text-xs uppercase tracking-wider text-white/40">
            <tr>
              <th class="px-6 py-4 font-medium">Job ID</th>
              <th class="px-6 py-4 font-medium">User ID</th>
              <th class="px-6 py-4 font-medium">Type</th>
              <th class="px-6 py-4 font-medium">Status</th>
              <th class="px-6 py-4 font-medium">Created</th>
              <th class="px-6 py-4 font-medium">Error</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-white/5">
            <tr v-for="j in filtered" :key="j.id" class="group transition-colors hover:bg-white/[0.04]">
              <td class="px-6 py-3 font-mono text-xs text-white/60 group-hover:text-white/80 transition-colors">{{ j.id.slice(0, 8) }}…</td>
              <td class="px-6 py-3 font-mono text-xs text-white/40">{{ j.user_id.slice(0, 8) }}…</td>
              <td class="px-6 py-3 text-white/80">{{ j.type }}</td>
              <td class="px-6 py-3">
                <span class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium border"
                  :class="statusClass(j.status)">
                  <span class="h-1.5 w-1.5 rounded-full" :class="statusDot(j.status)"></span>
                  {{ j.status }}
                </span>
              </td>
              <td class="px-6 py-3 text-white/50">{{ formatDate(j.created_at) }}</td>
              <td class="max-w-[200px] truncate px-6 py-3 text-xs text-rose-300/80" :title="j.error ?? ''">{{ j.error ?? '—' }}</td>
            </tr>
            <tr v-if="!filtered.length">
              <td colspan="6" class="px-6 py-12 text-center text-white/40">
                <div class="flex flex-col items-center justify-center gap-2">
                  <svg class="h-8 w-8 text-white/20" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M20 13V6a2 2 0 00-2-2H6a2 2 0 00-2 2v7m16 0v5a2 2 0 01-2 2H6a2 2 0 01-2-2v-5m16 0h-2.586a1 1 0 00-.707.293l-2.414 2.414a1 1 0 01-.707.293h-3.172a1 1 0 01-.707-.293l-2.414-2.414A1 1 0 006.586 13H4"/></svg>
                  <span>No matching jobs found.</span>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { api } from '@/api/client'

interface JobRow { id: string; user_id: string; type: string; status: string; created_at: string | null; error: string | null }
const jobs = ref<JobRow[]>([])
const loading = ref(false)
const q = ref('')
const statusFilter = ref('')

// Custom Dropdown Logic
const isOpen = ref(false)
const dropdownRef = ref<HTMLElement | null>(null)
const statusOptions = [
  { label: 'All statuses', value: '' },
  { label: 'Pending',      value: 'pending' },
  { label: 'Running',      value: 'running' },
  { label: 'Done',         value: 'done' },
  { label: 'Failed',       value: 'failed' },
]

function selectStatus(val: string) {
  statusFilter.value = val
  isOpen.value = false
}
function closeDropdown() {
  setTimeout(() => { isOpen.value = false }, 150)
}

const filtered = computed(() => {
  const needle = q.value.trim().toLowerCase()
  return jobs.value.filter((j) => {
    if (statusFilter.value && j.status !== statusFilter.value) return false
    if (!needle) return true
    return j.id.toLowerCase().includes(needle) || j.type.toLowerCase().includes(needle)
  })
})

async function load() {
  loading.value = true
  try {
    const res = await api.get<{ jobs: JobRow[]; count: number }>('/admin/jobs', { params: { limit: 200 } })
    jobs.value = res.data.jobs ?? []
  } finally { loading.value = false }
}

function downloadCsv() {
  const rows = [['id', 'user_id', 'type', 'status', 'created_at', 'error']]
  for (const j of filtered.value) rows.push([j.id, j.user_id, j.type, j.status, j.created_at ?? '', j.error ?? ''])
  const csv = rows.map((r) => r.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(',')).join('\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }))
  a.download = `pixora-jobs-${new Date().toISOString().slice(0, 10)}.csv`
  a.click()
}

function statusClass(status: string) {
  if (status === 'done')    return 'bg-emerald-500/10 text-emerald-300 border-emerald-500/20'
  if (status === 'failed')  return 'bg-rose-500/10 text-rose-300 border-rose-500/20'
  if (status === 'running') return 'bg-violet-500/10 text-violet-300 border-violet-500/20'
  return 'bg-white/5 text-white/60 border-white/10'
}
function statusDot(status: string) {
  if (status === 'done')    return 'bg-emerald-400'
  if (status === 'failed')  return 'bg-rose-400'
  if (status === 'running') return 'bg-violet-400 animate-pulse'
  return 'bg-white/40'
}
function formatDate(iso: string | null) { return iso ? new Date(iso).toLocaleString() : '—' }

onMounted(() => {
  load()
  document.addEventListener('click', (e) => {
    if (dropdownRef.value && !dropdownRef.value.contains(e.target as Node)) {
      isOpen.value = false
    }
  })
})
</script>