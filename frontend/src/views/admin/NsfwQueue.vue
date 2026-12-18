<template>
  <div class="space-y-5">
    <header class="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 class="font-display text-[34px] font-semibold leading-tight text-white">Review queue</h1>
        <p class="mt-1 text-sm text-[#BFB8E0]">One image at a time. Images stay blurred until you choose to look. Keys: A approve · R reject · S skip.</p>
      </div>
      <div class="min-w-[240px] flex-[0_1_320px]">
        <div class="flex justify-between text-[13px] text-[#BFB8E0]"><span>{{ reviewed }} of {{ total }} reviewed</span><span>{{ items.length }} left</span></div>
        <div class="mt-2 h-2.5 overflow-hidden rounded-[5px] bg-[#2B2056]"><div class="h-full rounded-[5px] bg-cta transition-all" :style="{ width: pct + '%' }"></div></div>
      </div>
    </header>

    <div v-if="error" class="rounded-xl bg-rose-500/10 px-4 py-3 text-sm text-rose-300">{{ error }}</div>

    <section v-if="!loading && !current" class="flex flex-col items-center gap-3 rounded-[20px] border-2 border-dashed border-[#4C3A8C] bg-[#18113A] px-6 py-[72px] text-center">
      <span aria-hidden="true" class="flex h-16 w-16 items-center justify-center rounded-full bg-[#5FE0A8]/15 text-[#5FE0A8]">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 13l4 4L19 7"/></svg>
      </span>
      <h2 class="font-display text-[26px] font-semibold text-white">All clear</h2>
      <p class="text-sm text-[#BFB8E0]">{{ approved }} approved, {{ rejected }} rejected this session. Nothing else is waiting.</p>
      <button class="mt-2.5 h-12 rounded-[14px] border border-[#4C3A8C] px-[22px] text-[13px] font-semibold text-[#F2F3F8] hover:bg-white/5" @click="refresh">Check again</button>
    </section>

    <div v-else-if="current" class="flex flex-wrap items-start gap-5">
      <nav aria-label="Waiting images" class="flex min-w-[200px] flex-[0_1_220px] flex-col gap-2 rounded-[20px] border border-[#322660] bg-[#18113A] p-3">
        <button v-for="(it, i) in items.slice(0, 12)" :key="it.id" :aria-pressed="i === index" class="flex items-center gap-2.5 rounded-[14px] border-2 bg-[#120C2C] p-1.5 text-left text-xs text-[#F2F3F8]"
          :class="i === index ? 'border-[#FF4FA3]' : 'border-transparent'" @click="pick(i)">
          <span class="h-[52px] w-[52px] flex-none overflow-hidden rounded-[10px] bg-black"><img v-if="it.thumb_url" :src="it.thumb_url" alt="" class="h-full w-full scale-[1.3] object-cover blur-[8px]" /></span>
          <span class="flex min-w-0 flex-col gap-[3px]"><span class="truncate text-[13px] font-semibold">{{ it.filename ?? 'untitled' }}</span><span :style="{ color: scoreColor(pctOf(it)) }">{{ pctOf(it) }}% likely</span></span>
        </button>
        <p v-if="items.length > 12" class="px-1 text-center text-xs text-[#BFB8E0]">+{{ items.length - 12 }} more</p>
      </nav>

      <section aria-label="Current image" class="flex min-w-0 flex-[999_1_420px] flex-col gap-4 rounded-[20px] border border-[#322660] bg-[#18113A] p-[18px]">
        <div class="relative aspect-[16/10] overflow-hidden rounded-2xl bg-black">
          <img v-if="current.thumb_url" :src="shown ? current.original_url : current.thumb_url" :alt="shown ? (current.filename ?? 'flagged image') : 'Blurred flagged image'" class="h-full w-full object-contain transition duration-300" :style="{ filter: shown ? 'none' : 'blur(30px)', transform: shown ? 'none' : 'scale(1.15)' }" />
          <div v-else class="flex h-full items-center justify-center text-sm text-white/40">No preview available</div>
          <button class="absolute bottom-4 left-1/2 flex h-12 -translate-x-1/2 items-center gap-2.5 rounded-[14px] border border-white/25 bg-[#0C0820]/80 px-5 text-sm font-semibold text-[#F2F3F8]" @click="shown = !shown">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>
            {{ shown ? 'Blur it again' : 'Show image' }}
          </button>
        </div>
        <div class="flex flex-wrap gap-2.5">
          <button class="flex h-14 flex-[1_1_160px] items-center justify-center gap-2.5 rounded-[14px] bg-[#FF8FA3]/20 text-[15px] font-semibold text-[#FF8FA3] disabled:opacity-50" :disabled="busy" @click="reject">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>Reject
          </button>
          <button class="flex h-14 flex-[1_1_120px] items-center justify-center gap-2.5 rounded-[14px] border border-[#4C3A8C] text-[15px] font-semibold text-[#F2F3F8] hover:bg-white/5" @click="skip">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 5l8 7-8 7zM17 5v14"/></svg>Skip
          </button>
          <button class="flex h-14 flex-[1_1_160px] items-center justify-center gap-2.5 rounded-[14px] bg-[#5FE0A8]/20 text-[15px] font-semibold text-[#5FE0A8] disabled:opacity-50" :disabled="busy" @click="approve">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 13l4 4L19 7"/></svg>Approve
          </button>
        </div>
      </section>

      <aside aria-label="Image details" class="flex min-w-0 flex-[1_1_280px] flex-col gap-[18px] rounded-[20px] border border-[#322660] bg-[#18113A] p-[22px]">
        <div>
          <h2 class="break-words font-display text-xl font-semibold text-white">{{ current.filename ?? 'untitled' }}</h2>
          <div class="mt-1.5 text-[13px] text-[#BFB8E0]">{{ owner(current.user_id) }} · uploaded {{ ago(current.created_at) }}</div>
        </div>
        <div>
          <div class="flex items-baseline justify-between"><span class="text-[13px] text-[#BFB8E0]">Chance it shows sensitive content</span><strong class="font-display text-[28px] font-bold" :style="{ color: scoreColor(pctOf(current)) }">{{ pctOf(current) }}%</strong></div>
          <div class="relative mt-2.5 h-3.5 rounded-[7px]" style="background: linear-gradient(90deg,#2B2056,#5B2A6E)">
            <div class="absolute inset-y-0 left-0 rounded-[7px]" :style="{ width: pctOf(current) + '%', background: 'linear-gradient(90deg,#FFC86B,#FF4FA3)' }"></div>
            <div class="absolute -inset-y-[5px] left-1/2 w-0.5 bg-[#F2F3F8]"></div>
          </div>
          <div class="mt-2 flex justify-between text-[11px] text-[#BFB8E0]"><span>Clean</span><span>Flag line 50%</span><span>Explicit</span></div>
        </div>
        <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2.5 text-[13px]">
          <dt class="text-[#BFB8E0]">Type</dt><dd>{{ fileType(current.filename) }}</dd>
          <dt class="text-[#BFB8E0]">Owner's other flags</dt><dd>{{ ownerOthers === 0 ? 'None waiting' : ownerOthers + ' also waiting' }}</dd>
        </dl>
        <p class="text-xs leading-normal text-[#8F88B8]">Approve returns the image to its owner. Reject permanently deletes it.</p>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { nsfwQueue, approveNsfw, rejectNsfw, listUsers, type NsfwQueueItem } from '@/api/admin'
import { askConfirm, notify } from '@/composables/useToast'

const items = ref<NsfwQueueItem[]>([])
const emails = ref<Record<string, string>>({})
const index = ref(0)
const loading = ref(false)
const busy = ref(false)
const shown = ref(false)
const error = ref<string | null>(null)
const total = ref(0)
const approved = ref(0)
const rejected = ref(0)

const current = computed(() => items.value[Math.min(index.value, items.value.length - 1)] ?? null)
const reviewed = computed(() => approved.value + rejected.value)
const pct = computed(() => (total.value ? Math.round((reviewed.value / total.value) * 100) : 0))
const ownerOthers = computed(() => (current.value ? items.value.filter((i) => i.user_id === current.value!.user_id && i.id !== current.value!.id).length : 0))

function pctOf(i: NsfwQueueItem) { return Math.round(Math.min(1, Math.max(0, i.nsfw_score ?? 0)) * 100) }
function scoreColor(p: number) { return p >= 75 ? '#FF4FA3' : p >= 55 ? '#FFC86B' : '#5FE0A8' }
function owner(id: string) { return emails.value[id] ?? id.slice(0, 8) + '…' }
function fileType(name: string | null) { const e = name?.split('.').pop()?.toUpperCase(); return e && e.length <= 5 ? e : 'Image' }
function ago(iso: string | null) {
  if (!iso) return '—'
  const m = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000))
  return m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} days ago`
}

async function refresh() {
  loading.value = true
  error.value = null
  try {
    const [q, u] = await Promise.allSettled([nsfwQueue(), listUsers()])
    if (q.status === 'rejected') throw q.reason
    items.value = q.value.images
    total.value = q.value.images.length + reviewed.value
    index.value = 0
    shown.value = false
    if (u.status === 'fulfilled') emails.value = Object.fromEntries(u.value.users.map((x) => [x.id, x.email]))
  } catch (e: any) {
    error.value = e?.response?.data?.error ?? 'load_failed'
  } finally {
    loading.value = false
  }
}

function pick(i: number) { index.value = i; shown.value = false }
function removeCurrent() {
  if (!current.value) return
  const id = current.value.id
  items.value = items.value.filter((i) => i.id !== id)
  if (index.value >= items.value.length) index.value = 0
  shown.value = false
}

async function approve() {
  if (!current.value || busy.value) return
  const name = current.value.filename ?? 'Image'
  busy.value = true
  try { await approveNsfw(current.value.id); approved.value++; removeCurrent(); notify(`${name} approved. Its owner can see it again.`) } catch (e: any) { error.value = e?.response?.data?.error ?? 'approve_failed' } finally { busy.value = false }
}

async function reject() {
  if (!current.value || busy.value) return
  const ok = await askConfirm({
    title: 'Reject and delete this image?',
    message: "The image is permanently removed from storage. This can't be undone.",
    confirmLabel: 'Reject and delete',
    danger: true,
  })
  if (!ok) return
  const name = current.value.filename ?? 'Image'
  busy.value = true
  try { await rejectNsfw(current.value.id); rejected.value++; removeCurrent(); notify(`${name} rejected and removed.`, { kind: 'info' }) } catch (e: any) { error.value = e?.response?.data?.error ?? 'reject_failed' } finally { busy.value = false }
}

function skip() {
  if (items.value.length < 2) return
  index.value = (index.value + 1) % items.value.length
  shown.value = false
  notify('Skipped. Moving to the next image.', { kind: 'info', duration: 2500 })
}

function onKey(e: KeyboardEvent) {
  const t = e.target as HTMLElement | null
  if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA')) return
  const k = e.key.toLowerCase()
  if (k === 'a') approve()
  else if (k === 'r') reject()
  else if (k === 's') skip()
}

onMounted(() => { refresh(); window.addEventListener('keydown', onKey) })
onUnmounted(() => window.removeEventListener('keydown', onKey))
</script>
