<template>
  <div class="space-y-5">
    <header class="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 class="font-display text-[34px] font-semibold leading-tight text-white">Jobs</h1>
        <p class="mt-1 text-sm text-[#BFB8E0]">Everything running on the platform, by stage. Latest {{ jobs.length }} jobs.</p>
      </div>
      <div class="flex flex-wrap items-center gap-3">
        <span class="flex items-center gap-2 text-[13px] text-[#BFB8E0]"><span aria-hidden="true" class="h-[9px] w-[9px] rounded-full bg-[#5FE0A8]"></span>Updates every 5 seconds</span>
        <input v-model="q" type="search" placeholder="Search id or tool…" class="h-12 w-52 rounded-[14px] border border-[#3B2C72] bg-[#18113A] px-3 text-sm text-white placeholder-white/30 focus:border-[#6D3BEB] focus:outline-none" />
        <button class="flex h-12 items-center gap-2.5 rounded-[14px] border border-[#4C3A8C] bg-[#18113A] px-[18px] text-[13px] font-semibold text-[#F2F3F8] hover:bg-[#241A55]" @click="downloadCsv">Export CSV</button>
        <button aria-label="Refresh jobs" title="Refresh jobs" class="flex h-12 w-12 items-center justify-center rounded-[14px] bg-cta text-white shadow-glow-sm" @click="load">
          <svg :class="{ 'animate-spin': loading }" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 11a8 8 0 0 0-14.9-3M4 4v4h4M4 13a8 8 0 0 0 14.9 3M20 20v-4h-4"/></svg>
        </button>
      </div>
    </header>

    <div v-if="error" class="rounded-xl bg-rose-500/10 px-4 py-3 text-sm text-rose-300">{{ error }}</div>

    <section class="rounded-[20px] border border-[#322660] bg-[#18113A] p-[22px]">
      <div class="flex flex-wrap justify-between gap-3">
        <div><h2 class="font-display font-semibold text-white" style="font-size:19px">Jobs per hour</h2><p class="mt-1 text-[13px] text-[#BFB8E0]">Last 12 hours. Hover or tap a bar.</p></div>
        <div class="flex items-center gap-4 text-[13px]">
          <span class="flex items-center gap-2"><span class="h-2.5 w-2.5 rounded-[3px] bg-[#5FE0A8]"></span>Done</span>
          <span class="flex items-center gap-2"><span class="h-2.5 w-2.5 rounded-[3px] bg-[#FF8FA3]"></span>Failed</span>
          <span class="flex items-center gap-2"><span class="h-2.5 w-2.5 rounded-[3px] bg-[#67E8F9]"></span>Other</span>
        </div>
      </div>
      <div class="mt-3.5 flex h-[150px] items-end gap-1.5">
        <button v-for="(h, k) in hours" :key="k" :aria-label="`${h.short}: ${h.done} done, ${h.failed} failed`" class="flex h-full flex-1 flex-col justify-end rounded-[10px] px-[3px]" :class="hourI === k ? 'bg-white/10' : ''" @click="hourI = k" @mouseenter="hourI = k">
          <span class="w-full rounded-t-md bg-[#67E8F9]" :style="{ height: (h.other / hourMax) * 100 + '%' }"></span>
          <span class="w-full bg-[#FF8FA3]" :style="{ height: (h.failed / hourMax) * 100 + '%' }"></span>
          <span class="w-full bg-[#5FE0A8]" :style="{ height: (h.done / hourMax) * 100 + '%' }"></span>
        </button>
      </div>
      <div class="mt-1.5 flex gap-1.5"><span v-for="h in hours" :key="h.short" class="flex-1 text-center text-[11px] text-[#BFB8E0]">{{ h.short }}</span></div>
      <div class="mt-3 rounded-xl border border-[#2B2056] bg-[#120C2C] px-3.5 py-3 text-[13px] text-[#BFB8E0]">
        <strong class="text-[#F2F3F8]">{{ hours[hourI].short }}</strong> · {{ hours[hourI].done }} done · {{ hours[hourI].failed }} failed · {{ hours[hourI].other }} queued or running
      </div>
    </section>

    <section aria-label="Job board" class="flex flex-wrap items-start gap-4">
      <div v-for="c in columns" :key="c.key" class="flex min-w-0 flex-[1_1_250px] flex-col gap-2.5 rounded-[20px] border border-[#322660] bg-[#18113A] p-3.5">
        <div class="flex items-center gap-2.5 px-1 py-0.5">
          <span aria-hidden="true" class="h-2.5 w-2.5 rounded-full" :style="{ background: c.color }"></span><strong class="text-sm">{{ c.label }}</strong><span class="ml-auto text-[13px] text-[#BFB8E0]">{{ c.items.length }}</span>
        </div>
        <div v-for="j in c.items.slice(0, 20)" :key="j.id" class="overflow-hidden rounded-[14px] border" :class="open === j.id ? 'border-[#6D3BEB] bg-[#241A55]' : 'border-[#2B2056] bg-[#1F1748]'">
          <button :aria-expanded="open === j.id" class="flex min-h-[64px] w-full flex-col gap-1 p-3 text-left text-sm text-[#F2F3F8]" @click="open = open === j.id ? null : j.id">
            <span class="font-semibold">{{ j.type }}</span>
            <span class="text-xs text-[#BFB8E0]">{{ who(j.user_id) }} · {{ ago(j.created_at) }}</span>
          </button>
          <div v-if="open === j.id" class="space-y-1 px-3 pb-3 text-xs leading-relaxed text-[#BFB8E0]">
            <div><strong class="text-[#F2F3F8]">Job:</strong> <span class="font-mono">{{ j.id.slice(0, 8) }}</span></div>
            <div><strong class="text-[#F2F3F8]">Status:</strong> {{ j.status }}</div>
            <div v-if="j.error"><strong class="text-[#F2F3F8]">Error:</strong> <span class="text-[#FF8FA3]">{{ j.error }}</span></div>
          </div>
        </div>
        <div v-if="!c.items.length" class="px-2 py-[22px] text-center text-[13px] text-[#8F88B8]">Nothing here.</div>
        <div v-else-if="c.items.length > 20" class="py-1 text-center text-xs text-[#BFB8E0]">+{{ c.items.length - 20 }} more (Export CSV)</div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { listAllJobs, listUsers } from '@/api/admin'

interface JobRow { id: string; user_id: string; type: string; status: string; created_at: string | null; error: string | null }
const jobs = ref<JobRow[]>([])
const emails = ref<Record<string, string>>({})
const loading = ref(false)
const error = ref<string | null>(null)
const q = ref('')
const open = ref<string | null>(null)
const hourI = ref(11)
let timer: ReturnType<typeof setInterval> | undefined

const filtered = computed(() => {
  const needle = q.value.trim().toLowerCase()
  return needle ? jobs.value.filter((j) => j.id.toLowerCase().includes(needle) || j.type.toLowerCase().includes(needle)) : jobs.value
})
const columns = computed(() => {
  const by = (fn: (s: string) => boolean) => filtered.value.filter((j) => fn(j.status))
  return [
    { key: 'queued', label: 'Queued', color: '#FFC86B', items: by((s) => s === 'pending' || s === 'queued') },
    { key: 'working', label: 'Working', color: '#67E8F9', items: by((s) => s === 'running') },
    { key: 'done', label: 'Done', color: '#5FE0A8', items: by((s) => s === 'done') },
    { key: 'failed', label: 'Failed', color: '#FF8FA3', items: by((s) => s === 'failed' || s === 'timeout') },
  ]
})

const hours = computed(() => {
  const now = Date.now()
  const out = Array.from({ length: 12 }, (_, i) => ({ short: new Date(now - (11 - i) * 36e5).toLocaleTimeString([], { hour: 'numeric' }), done: 0, failed: 0, other: 0 }))
  for (const j of jobs.value) {
    if (!j.created_at) continue
    const i = 11 - Math.floor((now - new Date(j.created_at).getTime()) / 36e5)
    if (i < 0 || i > 11) continue
    if (j.status === 'done') out[i].done++
    else if (j.status === 'failed' || j.status === 'timeout') out[i].failed++
    else out[i].other++
  }
  return out
})
const hourMax = computed(() => Math.max(3, ...hours.value.map((h) => h.done + h.failed + h.other)))

function who(id: string) { return emails.value[id] ?? id.slice(0, 6) }
function ago(iso: string | null) {
  if (!iso) return '—'
  const m = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000))
  return m < 1 ? 'just now' : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} d ago`
}

async function load() {
  loading.value = true
  error.value = null
  try {
    jobs.value = (await listAllJobs(200)).jobs ?? []
  } catch (e: any) {
    error.value = e?.response?.data?.error ?? 'load_failed'
  } finally {
    loading.value = false
  }
}
async function loadUsers() {
  try { emails.value = Object.fromEntries((await listUsers()).users.map((u) => [u.id, u.email])) } catch { /* names are optional */ }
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

onMounted(() => { load(); loadUsers(); timer = setInterval(load, 5000) })
onUnmounted(() => { if (timer) clearInterval(timer) })
</script>
