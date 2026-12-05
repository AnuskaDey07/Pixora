<template>
  <div class="space-y-5">
    <header class="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 class="font-display text-[34px] font-semibold leading-tight text-white">People</h1>
        <p class="mt-1 text-sm text-[#BFB8E0]">{{ users.length }} accounts · {{ activeN }} active · {{ adminN }} admins</p>
      </div>
      <button class="flex h-12 items-center gap-2.5 rounded-[14px] border border-[#4C3A8C] bg-[#18113A] px-[18px] text-[13px] font-semibold text-[#F2F3F8] hover:bg-[#241A55]" @click="downloadCsv">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11M7 11l5 5 5-5M5 20h14"/></svg>
        Export CSV
      </button>
    </header>

    <div v-if="error" class="rounded-xl bg-rose-500/10 px-4 py-3 text-sm text-rose-300">{{ error }}</div>

    <div role="tablist" aria-label="Filter people" class="flex flex-wrap items-center gap-1.5 border-b border-[#2B2056]">
      <button v-for="t in tabs" :key="t.key" role="tab" :aria-selected="filter === t.key" class="-mb-px h-12 border-b-[3px] px-[18px] text-sm font-semibold transition"
        :class="filter === t.key ? 'border-[#FF4FA3] text-white' : 'border-transparent text-[#BFB8E0] hover:text-white'" @click="filter = t.key">{{ t.label }} <span class="ml-1 text-xs opacity-60">{{ t.n }}</span></button>
      <input v-model="q" type="search" placeholder="Search email…" class="mb-1 ml-auto h-10 w-56 rounded-xl border border-[#3B2C72] bg-[#18113A] px-3 text-sm text-white placeholder-white/30 focus:border-[#6D3BEB] focus:outline-none" />
    </div>

    <div class="flex flex-wrap items-start gap-5">
      <section aria-label="People list" class="flex min-w-0 flex-[5_1_440px] flex-col gap-1 rounded-[20px] border border-[#322660] bg-[#18113A] p-2">
        <button v-for="u in filtered" :key="u.id" :aria-pressed="selected?.id === u.id" class="flex min-h-[64px] items-center gap-3.5 rounded-[14px] border p-3 text-left text-[#F2F3F8]"
          :class="selected?.id === u.id ? 'border-[#6D3BEB] bg-[#241A55]' : 'border-transparent hover:bg-white/5'" @click="selectedId = u.id">
          <span aria-hidden="true" class="flex h-10 w-10 flex-none items-center justify-center rounded-full font-bold" :style="{ background: u.role === 'admin' ? '#6D28D9' : '#3B2C72' }">{{ u.email[0]?.toUpperCase() }}</span>
          <span class="flex min-w-0 flex-1 flex-col gap-[3px]">
            <span class="truncate font-semibold">{{ u.email }}</span>
            <span class="text-xs text-[#BFB8E0]">{{ u.role === 'admin' ? 'Admin' : 'User' }} · last edit {{ lastEdit(u.id) }}</span>
          </span>
          <span class="flex items-center gap-2 text-[13px] text-[#BFB8E0]"><span aria-hidden="true" class="h-[9px] w-[9px] rounded-full" :class="u.is_active ? 'bg-[#5FE0A8]' : 'bg-[#FF8FA3]'"></span>{{ u.is_active ? 'Active' : 'Disabled' }}</span>
        </button>
        <div v-if="!filtered.length" class="p-9 text-center text-sm text-[#BFB8E0]">{{ loading ? 'Loading…' : 'No one matches this filter.' }}</div>
      </section>

      <aside aria-label="Person details" class="flex min-w-0 flex-[4_1_360px] flex-col gap-5 rounded-[20px] border border-[#322660] bg-[#18113A] p-6">
        <div v-if="!selected" class="px-2.5 py-10 text-center text-sm text-[#BFB8E0]">Pick someone on the left to see their details.</div>
        <template v-else>
          <div class="flex items-center gap-4">
            <span aria-hidden="true" class="flex h-16 w-16 items-center justify-center rounded-full bg-cta font-display text-[26px] font-bold">{{ selected.email[0]?.toUpperCase() }}</span>
            <div class="min-w-0">
              <h2 class="break-words font-display text-[22px] font-semibold text-white">{{ selected.email }}</h2>
              <div class="mt-1.5 text-[13px] text-[#BFB8E0]">{{ selected.role === 'admin' ? 'Admin' : 'User' }} · joined {{ date(selected.created_at) }}</div>
            </div>
          </div>
          <div class="grid grid-cols-3 gap-2.5">
            <div class="rounded-[14px] p-3.5" style="background: linear-gradient(135deg,#B5176B,#6D28D9)"><div class="font-display text-[26px] font-bold">{{ mine.length }}</div><div class="text-xs opacity-90">edits run</div></div>
            <div class="rounded-[14px] p-3.5" style="background: linear-gradient(135deg,#075985,#4338CA)"><div class="font-display text-[26px] font-bold">{{ mineFailed }}</div><div class="text-xs opacity-90">failed</div></div>
            <div class="rounded-[14px] p-3.5" style="background: linear-gradient(135deg,#047857,#0E7490)"><div class="font-display text-[26px] font-bold">{{ memberDays }}</div><div class="text-xs opacity-90">days a member</div></div>
          </div>
          <div>
            <div class="flex items-baseline justify-between"><strong class="text-sm">Edits this week</strong><span class="text-[13px] text-[#BFB8E0]">{{ weekLabels[barI] }}: {{ week[barI] }} edits</span></div>
            <div class="mt-2.5 flex h-[110px] items-end gap-2">
              <button v-for="(v, k) in week" :key="k" :aria-label="`${weekLabels[k]}: ${v} edits`" class="flex h-full flex-1 items-end border-0 bg-transparent p-0" @click="barI = k" @mouseenter="barI = k">
                <span class="w-full rounded-t-md transition" :style="{ height: Math.max(4, (v / weekMax) * 100) + '%', background: barI === k ? '#FF8FD0' : '#6D3BEB' }"></span>
              </button>
            </div>
            <div class="mt-1.5 flex gap-2"><span v-for="l in weekLabels" :key="l" class="flex-1 text-center text-[11px] text-[#BFB8E0]">{{ l }}</span></div>
          </div>
          <div class="flex flex-wrap gap-2">
            <button class="h-12 flex-[1_1_100%] rounded-xl text-[13px] font-semibold disabled:opacity-50" :class="selected.is_active ? 'bg-[#FF8FA3]/20 text-[#FF8FA3]' : 'bg-[#5FE0A8]/20 text-[#5FE0A8]'" :disabled="busy" @click="patch(selected, { is_active: !selected.is_active })">{{ selected.is_active ? 'Disable account' : 'Enable account' }}</button>
          </div>
          <p v-if="notice" class="text-sm text-[#FFC86B]">{{ notice }}</p>
        </template>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { listUsers, listAllJobs, updateUser, type AdminUser } from '@/api/admin'
import { askConfirm, notify } from '@/composables/useToast'

interface JobLite { user_id: string; status: string; created_at: string | null }
const users = ref<AdminUser[]>([])
const jobs = ref<JobLite[]>([])
const loading = ref(false)
const busy = ref(false)
const error = ref<string | null>(null)
const notice = ref<string | null>(null)
const q = ref('')
const filter = ref<'all' | 'admin' | 'off'>('all')
const selectedId = ref<string | null>(null)
const barI = ref(6)

const activeN = computed(() => users.value.filter((u) => u.is_active).length)
const adminN = computed(() => users.value.filter((u) => u.role === 'admin').length)
const tabs = computed(() => [
  { key: 'all' as const, label: 'Everyone', n: users.value.length },
  { key: 'admin' as const, label: 'Admins', n: adminN.value },
  { key: 'off' as const, label: 'Disabled', n: users.value.length - activeN.value },
])
const filtered = computed(() => {
  const needle = q.value.trim().toLowerCase()
  return users.value.filter((u) => {
    if (filter.value === 'admin' && u.role !== 'admin') return false
    if (filter.value === 'off' && u.is_active) return false
    return !needle || u.email.toLowerCase().includes(needle)
  })
})
const selected = computed(() => filtered.value.find((u) => u.id === selectedId.value) ?? filtered.value[0] ?? null)

const mine = computed(() => jobs.value.filter((j) => j.user_id === selected.value?.id))
const mineFailed = computed(() => mine.value.filter((j) => j.status === 'failed' || j.status === 'timeout').length)
const memberDays = computed(() => (selected.value?.created_at ? Math.max(0, Math.floor((Date.now() - new Date(selected.value.created_at).getTime()) / 864e5)) : 0))
const weekLabels = computed(() => Array.from({ length: 7 }, (_, i) => new Date(Date.now() - (6 - i) * 864e5).toLocaleDateString([], { weekday: 'short' })))
const week = computed(() => {
  const out = Array.from({ length: 7 }, () => 0)
  const end = new Date(); end.setHours(23, 59, 59, 999)
  for (const j of mine.value) {
    if (!j.created_at) continue
    const i = 6 - Math.floor((end.getTime() - new Date(j.created_at).getTime()) / 864e5)
    if (i >= 0 && i < 7) out[i]++
  }
  return out
})
const weekMax = computed(() => Math.max(1, ...week.value))

function lastEdit(id: string) {
  const ts = jobs.value.filter((j) => j.user_id === id && j.created_at).map((j) => new Date(j.created_at as string).getTime())
  if (!ts.length) return 'none yet'
  const m = Math.max(0, Math.round((Date.now() - Math.max(...ts)) / 60000))
  if (m < 60) return `${m} min ago`
  if (m < 1440) return `${Math.round(m / 60)} h ago`
  return `${Math.round(m / 1440)} days ago`
}
function date(iso: string | null) { return iso ? new Date(iso).toLocaleDateString([], { day: 'numeric', month: 'short', year: 'numeric' }) : '—' }

async function load() {
  loading.value = true
  error.value = null
  try {
    const [u, j] = await Promise.all([listUsers(), listAllJobs(200)])
    users.value = u.users ?? []
    jobs.value = j.jobs ?? []
  } catch (e: any) {
    error.value = e?.response?.data?.error ?? 'load_failed'
  } finally {
    loading.value = false
  }
}

type Patch = { is_active: boolean }

function confirmFor(u: AdminUser, p: Patch) {
  if (!p.is_active) return { title: 'Disable this account?', message: `${u.email} gets a notice and is signed out within seconds. They can't log in again until you enable the account.`, confirmLabel: 'Disable account', danger: true }
  return null
}

function doneText(u: AdminUser, p: Patch) {
  return p.is_active ? `${u.email} enabled` : `${u.email} disabled`
}

async function patch(target: AdminUser, p: Patch, silent = false) {
  if (!silent) {
    const c = confirmFor(target, p)
    if (c && !(await askConfirm(c))) return
  }
  const before: Patch = { is_active: target.is_active }
  busy.value = true
  notice.value = null
  try {
    await updateUser(target.id, p)
    await load()
    notify(silent ? 'Change undone' : doneText(target, p), silent ? { kind: 'info', duration: 2500 } : { actionLabel: 'Undo', onAction: () => patch(target, before, true) })
  } catch (e: any) {
    const code = e?.response?.data?.error
    notice.value = code === 'cannot_modify_self' ? "You can't change your own account." : (code ?? 'Update failed')
    notify(notice.value as string, { kind: 'error' })
  } finally {
    busy.value = false
  }
}

function downloadCsv() {
  const rows = [['id', 'email', 'role', 'is_active', 'created_at']]
  for (const u of filtered.value) rows.push([u.id, u.email, u.role, String(u.is_active), u.created_at ?? ''])
  const csv = rows.map((r) => r.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(',')).join('\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }))
  a.download = `pixora-people-${new Date().toISOString().slice(0, 10)}.csv`
  a.click()
}

onMounted(load)
</script>
