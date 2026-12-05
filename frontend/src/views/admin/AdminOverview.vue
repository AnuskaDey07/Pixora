<template>
  <div ref="dashboardRef" class="space-y-5">
    <header class="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 class="font-display text-[34px] font-semibold leading-tight text-white">Mission control</h1>
        <p class="mt-1 text-sm text-[#BFB8E0]">{{ rangeText }} · updated {{ updatedText }}</p>
      </div>
      <div class="flex flex-wrap items-center gap-2.5" data-html2canvas-ignore>
        <div role="group" aria-label="Time range" class="flex rounded-[14px] border border-[#3B2C72] bg-[#18113A] p-1">
          <button v-for="r in ranges" :key="r" :aria-pressed="range === r" class="h-10 rounded-[10px] px-[18px] text-[13px] font-semibold text-white transition"
            :class="range === r ? 'bg-cta' : 'opacity-70 hover:opacity-100'" @click="setRange(r)">{{ r }}</button>
        </div>
        <button class="flex h-12 items-center gap-2.5 rounded-[14px] border border-[#4C3A8C] bg-[#18113A] px-[18px] text-[13px] font-semibold text-[#F2F3F8] hover:bg-[#241A55]" @click="downloadDashboard">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 9a2 2 0 0 1 2-2h2l1.5-2h7L17 7h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><circle cx="12" cy="13" r="3.5"/></svg>
          Snapshot
        </button>
        <button aria-label="Refresh data" title="Refresh data" class="flex h-12 w-12 items-center justify-center rounded-[14px] bg-cta text-white shadow-glow-sm disabled:opacity-60" :disabled="loading" @click="load">
          <svg :class="{ 'animate-spin': loading }" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 11a8 8 0 0 0-14.9-3M4 4v4h4M4 13a8 8 0 0 0 14.9 3M20 20v-4h-4"/></svg>
        </button>
      </div>
    </header>

    <div v-if="error" class="rounded-xl bg-rose-500/10 px-4 py-3 text-sm text-rose-300">Could not load everything: {{ error }}</div>

    <!-- tiles -->
    <section aria-label="Key numbers" class="grid grid-cols-1 gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
      <RouterLink v-for="t in tiles" :key="t.label" :to="t.to" class="flex min-h-[148px] flex-col gap-3.5 rounded-[20px] p-5 text-white transition hover:brightness-110" :style="{ background: t.bg }">
        <div class="flex items-center justify-between">
          <span class="text-sm font-semibold opacity-90">{{ t.label }}</span>
          <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-white/20">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="t.icon"/></svg>
          </span>
        </div>
        <div class="font-display text-[44px] font-bold leading-none">{{ t.value }}</div>
        <div class="text-[13px] opacity-90">{{ t.note }}</div>
      </RouterLink>
    </section>

    <div class="flex flex-wrap gap-5">
      <!-- activity pulse -->
      <section class="min-w-0 flex-[8_1_560px] rounded-[20px] border border-[#322660] bg-[#18113A] p-[22px]">
        <div class="flex flex-wrap justify-between gap-3">
          <div>
            <h2 class="font-display font-semibold text-white" style="font-size:19px">Activity pulse</h2>
            <p class="mt-1 text-[13px] text-[#BFB8E0]">Sign-ups and edits over time. Hover or tap a point.</p>
          </div>
          <div role="group" aria-label="Series" class="flex flex-wrap gap-2" data-html2canvas-ignore>
            <button v-for="s in seriesDefs" :key="s.key" :aria-pressed="show[s.key]" class="flex h-10 items-center gap-2 rounded-xl border px-3.5 text-[13px] font-semibold transition"
              :class="show[s.key] ? 'border-[#4C3A8C] bg-[#241A55] text-[#F2F3F8]' : 'border-[#322660] text-[#8F88B8]'" @click="show[s.key] = !show[s.key]">
              <span class="h-2.5 w-2.5 rounded-full" :style="{ background: show[s.key] ? s.color : '#4C3A8C' }"></span>{{ s.label }}
            </button>
          </div>
        </div>
        <div class="relative ml-[38px] mt-[18px] h-[270px]" @mouseleave="hoverI = null">
          <span v-for="k in ticks" :key="k.v" class="absolute -left-[38px] w-[30px] -translate-y-1/2 text-right text-[11px] text-[#BFB8E0]" :style="{ top: k.top + '%' }">{{ k.v }}</span>
          <svg viewBox="0 0 1000 220" preserveAspectRatio="none" width="100%" height="100%" role="img" aria-label="Activity over time" class="block overflow-visible">
            <defs><linearGradient id="ga" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#5FE0A8" stop-opacity="0.32"/><stop offset="100%" stop-color="#5FE0A8" stop-opacity="0"/></linearGradient></defs>
            <line v-for="k in ticks" :key="'g' + k.v" x1="0" x2="1000" :y1="k.y" :y2="k.y" stroke="#2B2056" stroke-width="1" vector-effect="non-scaling-stroke"/>
            <path v-if="show.done" :d="path('done') + ' L1000 220 L0 220 Z'" fill="url(#ga)"/>
            <template v-for="s in seriesDefs" :key="s.key">
              <path v-if="show[s.key]" :d="path(s.key)" fill="none" :stroke="s.color" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>
            </template>
            <line :x1="xAt(idx)" :x2="xAt(idx)" y1="0" y2="220" stroke="#F2F3F8" stroke-opacity=".5" stroke-dasharray="4 4" vector-effect="non-scaling-stroke"/>
          </svg>
          <template v-for="s in seriesDefs" :key="'d' + s.key">
            <span v-if="show[s.key]" aria-hidden="true" class="absolute h-3 w-3 rounded-full border-2 border-[#18113A]" :style="{ left: (xAt(idx) / 10) + '%', top: (yAt(buckets[idx][s.key]) / 220) * 100 + '%', margin: '-6px 0 0 -6px', background: s.color }"></span>
          </template>
          <div class="pointer-events-none absolute top-0 flex min-w-[150px] flex-col gap-1.5 rounded-[14px] border border-[#4C3A8C] bg-[#241A55] px-3.5 py-3 text-[13px] shadow-2xl"
            :style="{ left: (xAt(idx) / 10) + '%', transform: `translateX(${idx > (buckets.length - 1) / 2 ? 'calc(-100% - 16px)' : '16px'})` }">
            <strong>{{ buckets[idx].label }}</strong>
            <template v-for="s in seriesDefs" :key="'t' + s.key">
              <div v-if="show[s.key]" class="flex justify-between gap-[18px]" :style="{ color: s.color }"><span>{{ s.label }}</span><strong>{{ buckets[idx][s.key] }}</strong></div>
            </template>
          </div>
          <div class="absolute inset-0 flex">
            <button v-for="(b, i) in buckets" :key="i" :aria-label="b.label" class="flex-1 cursor-crosshair border-0 bg-transparent" @mouseenter="hoverI = i" @click="hoverI = i"></button>
          </div>
        </div>
        <div class="ml-[38px] mt-2 flex"><span v-for="b in buckets" :key="b.label" class="flex-1 text-center text-[11px] text-[#BFB8E0]">{{ b.short }}</span></div>
      </section>

      <!-- needs attention -->
      <section class="flex min-w-0 flex-[4_1_300px] flex-col gap-3.5 rounded-[20px] border border-[#322660] bg-[#18113A] p-[22px]">
        <div>
          <h2 class="font-display font-semibold text-white" style="font-size:19px">Needs attention</h2>
          <p class="mt-1 text-[13px] text-[#BFB8E0]">Things only an admin can clear.</p>
        </div>
        <RouterLink :to="{ name: 'admin-nsfw' }" class="flex flex-col gap-3 rounded-2xl border border-[#4C3A8C] bg-[#1F1748] p-4 text-[#F2F3F8] hover:bg-[#241A55]">
          <div class="flex items-center gap-3.5">
            <span class="font-display text-[40px] font-bold leading-none text-[#FF8FD0]">{{ queue.length }}</span>
            <span class="text-sm leading-snug">{{ queue.length === 1 ? 'image' : 'images' }} flagged and waiting for review.{{ oldestText }}</span>
          </div>
          <div class="flex gap-2">
            <span v-for="q in queue.slice(0, 4)" :key="q.id" class="h-[52px] w-[52px] overflow-hidden rounded-xl bg-black">
              <img v-if="q.thumb_url" :src="q.thumb_url" alt="" class="h-full w-full scale-[1.3] object-cover blur-[9px]" />
            </span>
          </div>
          <span class="flex items-center gap-2 text-[13px] font-semibold text-[#FF8FD0]">Start reviewing
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
          </span>
        </RouterLink>
        <RouterLink :to="{ name: 'admin-jobs' }" class="flex items-center gap-3.5 rounded-2xl border border-[#322660] bg-[#1F1748] p-4 text-[#F2F3F8] hover:bg-[#241A55]">
          <span class="font-display text-[34px] font-bold leading-none text-[#FF9AA8]">{{ failedLastHour }}</span>
          <span class="flex-1 text-sm leading-snug">failed {{ failedLastHour === 1 ? 'job' : 'jobs' }} in the last hour</span>
        </RouterLink>
        <RouterLink :to="{ name: 'admin-users' }" class="flex items-center gap-3.5 rounded-2xl border border-[#322660] bg-[#1F1748] p-4 text-[#F2F3F8] hover:bg-[#241A55]">
          <span class="font-display text-[34px] font-bold leading-none text-[#FFC86B]">{{ disabledCount }}</span>
          <span class="flex-1 text-sm leading-snug">disabled {{ disabledCount === 1 ? 'account' : 'accounts' }} to follow up</span>
        </RouterLink>
      </section>
    </div>

    <div class="flex flex-wrap gap-5">
      <!-- tools -->
      <section class="min-w-0 flex-[4_1_330px] rounded-[20px] border border-[#322660] bg-[#18113A] p-[22px]">
        <h2 class="font-display font-semibold text-white" style="font-size:19px">What people use</h2>
        <p class="mt-1 text-[13px] text-[#BFB8E0]">Runs per tool. The pink tail is the share that failed.</p>
        <p v-if="!tools.length" class="mt-4 text-sm text-white/40">No jobs in this range.</p>
        <div class="mt-4 flex flex-col gap-1.5">
          <button v-for="(t, k) in tools" :key="t.name" :aria-pressed="toolI === k" class="rounded-xl p-2.5 text-left text-[13px] text-[#F2F3F8]" :class="toolI === k ? 'bg-[#241A55]' : ''" @click="toolI = k" @mouseenter="toolI = k">
            <span class="mb-1.5 flex justify-between"><span class="font-semibold">{{ t.name }}</span><span class="text-[#BFB8E0]">{{ t.runs }} runs</span></span>
            <span class="flex h-2.5 overflow-hidden rounded-[5px] bg-[#2B2056]">
              <span class="bg-[#C4B5FD]" :style="{ width: ((t.runs - t.failed) / toolMax) * 100 + '%' }"></span>
              <span class="bg-[#FF8FA3]" :style="{ width: (t.failed / toolMax) * 100 + '%' }"></span>
            </span>
          </button>
        </div>
        <div v-if="tools[toolI]" class="mt-3.5 rounded-xl border border-[#2B2056] bg-[#120C2C] px-3.5 py-3 text-[13px] leading-relaxed text-[#BFB8E0]">
          <strong class="text-[#F2F3F8]">{{ tools[toolI].name }}</strong><br>{{ tools[toolI].runs }} runs, {{ tools[toolI].failed }} failed ({{ Math.round((tools[toolI].failed / tools[toolI].runs) * 100) }}%).
        </div>
      </section>

      <!-- heatmap -->
      <section class="min-w-0 flex-[5_1_420px] rounded-[20px] border border-[#322660] bg-[#18113A] p-[22px]">
        <h2 class="font-display font-semibold text-white" style="font-size:19px">Busiest hours</h2>
        <p class="mt-1 text-[13px] text-[#BFB8E0]">Edits by weekday and time of day. Brighter means busier.</p>
        <div class="mt-4 flex gap-2.5">
          <div class="flex flex-col gap-1"><span v-for="d in dayShort" :key="d" class="flex h-7 w-7 items-center text-[11px] text-[#BFB8E0]">{{ d }}</span></div>
          <div class="min-w-0 flex-1">
            <div class="grid grid-cols-12 gap-1">
              <button v-for="(c, k) in cells" :key="k" :aria-label="c.label" class="h-7 rounded-md border-2 p-0" :class="k === cellI ? 'border-[#F2F3F8]' : 'border-transparent'" :style="{ background: heatColor(c.v / cellMax) }" @click="cellI = k" @mouseenter="cellI = k"></button>
            </div>
            <div class="mt-1.5 grid grid-cols-4 text-[11px] text-[#BFB8E0]"><span>12am</span><span>6am</span><span>12pm</span><span>6pm</span></div>
          </div>
        </div>
        <div class="mt-3.5 rounded-xl border border-[#2B2056] bg-[#120C2C] px-3.5 py-3 text-[13px] leading-relaxed text-[#BFB8E0]">
          <strong class="text-[#F2F3F8]">{{ cellTitle }}</strong><br>{{ cells[cellI].v }} edits in this window. Busiest window overall has {{ cellMax }}.
        </div>
      </section>

      <!-- moderation -->
      <section class="flex min-w-0 flex-[3_1_300px] flex-col rounded-[20px] border border-[#322660] bg-[#18113A] p-[22px]">
        <h2 class="font-display font-semibold text-white" style="font-size:19px">Moderation</h2>
        <p class="mt-1 text-[13px] text-[#BFB8E0]">How many uploads needed a human look.</p>
        <div class="mt-4 font-display text-[40px] font-bold leading-none">{{ flagPct }}%</div>
        <div class="mt-1.5 text-[13px] text-[#BFB8E0]">{{ stats.flagged_nsfw.toLocaleString() }} of {{ stats.total_images.toLocaleString() }} images were flagged.</div>
        <div class="mt-[18px] flex flex-col gap-3.5">
          <div><div class="flex justify-between text-[13px]"><span>Passed automatically</span><strong>{{ clearCount.toLocaleString() }}</strong></div><div class="mt-1.5 h-3 rounded-md bg-[#5FE0A8]"></div></div>
          <div><div class="flex justify-between text-[13px]"><span>Flagged for review</span><strong>{{ stats.flagged_nsfw.toLocaleString() }}</strong></div>
            <div class="mt-1.5 flex h-3 overflow-hidden rounded-md bg-[#2B2056]"><span class="min-w-[4px] bg-[#FF8FD0]" :style="{ width: flagPct + '%' }"></span></div></div>
        </div>
        <div class="mt-[18px] text-xs text-[#BFB8E0]">How sure the model is about the {{ queue.length }} waiting</div>
        <div class="mt-2 flex h-4 gap-0.5 overflow-hidden rounded-lg bg-[#2B2056]">
          <button v-for="(m, k) in bands" v-show="m.n > 0" :key="m.name" :aria-label="m.name + ': ' + m.n" class="border-0 p-0" :style="{ flex: m.n, background: m.c, opacity: bandI === k ? 1 : 0.45 }" @click="bandI = k" @mouseenter="bandI = k"></button>
        </div>
        <div class="mt-2.5 rounded-xl border border-[#2B2056] bg-[#120C2C] px-3.5 py-3 text-[13px] leading-normal">
          <strong :style="{ color: bands[bandI].c }">{{ bands[bandI].name }}: {{ bands[bandI].n }}</strong><br><span class="text-[#BFB8E0]">{{ bands[bandI].line }}</span>
        </div>
      </section>
    </div>

    <div class="flex flex-wrap gap-5">
      <!-- reliability -->
      <section class="min-w-0 flex-[7_1_520px] rounded-[20px] border border-[#322660] bg-[#18113A] p-[22px]">
        <div class="flex flex-wrap justify-between gap-3">
          <div><h2 class="font-display font-semibold text-white" style="font-size:19px">Reliability</h2><p class="mt-1 text-[13px] text-[#BFB8E0]">Finished and failed edits per period. Pick a column.</p></div>
          <div class="flex items-center gap-4 text-[13px]">
            <span class="flex items-center gap-2"><span class="h-2.5 w-2.5 rounded-[3px] bg-[#5FE0A8]"></span>Done {{ totals.done }}</span>
            <span class="flex items-center gap-2"><span class="h-2.5 w-2.5 rounded-[3px] bg-[#FF8FA3]"></span>Failed {{ totals.failed }}</span>
          </div>
        </div>
        <div class="mt-4 flex h-[220px] items-end gap-1.5">
          <button v-for="(b, k) in buckets" :key="k" :aria-label="`${b.label}: ${b.done} done, ${b.failed} failed`" class="flex h-full flex-1 flex-col justify-end gap-0.5 rounded-[10px] px-1 pb-0" :class="relI === k ? 'bg-white/10' : ''" @click="relI = k" @mouseenter="relI = k">
            <span class="w-full rounded-t-md bg-[#FF8FA3]" :style="{ height: (b.failed / relMax) * 100 + '%' }"></span>
            <span class="w-full bg-[#5FE0A8]" :class="b.failed ? '' : 'rounded-t-md'" :style="{ height: (b.done / relMax) * 100 + '%' }"></span>
          </button>
        </div>
        <div class="mt-2 flex gap-1.5"><span v-for="b in buckets" :key="b.label" class="flex-1 text-center text-[11px] text-[#BFB8E0]">{{ b.short }}</span></div>
        <div class="mt-3.5 rounded-xl border border-[#2B2056] bg-[#120C2C] px-3.5 py-3 text-[13px] text-[#BFB8E0]">
          <strong class="text-[#F2F3F8]">{{ buckets[relI].label }}</strong> · done {{ buckets[relI].done }} · failed {{ buckets[relI].failed }} · success <strong :style="{ color: relRate >= 90 || relRate < 0 ? '#5FE0A8' : '#FF8FA3' }">{{ relRate < 0 ? '—' : relRate + '%' }}</strong>
        </div>
      </section>

      <!-- why jobs fail -->
      <section class="min-w-0 flex-[5_1_380px] rounded-[20px] border border-[#322660] bg-[#18113A] p-[22px]">
        <h2 class="font-display font-semibold text-white" style="font-size:19px">Why jobs fail</h2>
        <p class="mt-1 text-[13px] text-[#BFB8E0]">Top reasons this period. Pick one for a suggested fix.</p>
        <p v-if="!reasons.length" class="mt-4 text-sm text-[#5FE0A8]">No failures in this range.</p>
        <div class="mt-4 flex flex-col gap-1.5">
          <button v-for="(r, k) in reasons" :key="r.name" :aria-pressed="reasonI === k" class="rounded-xl p-2.5 text-left text-[13px] text-[#F2F3F8]" :class="reasonI === k ? 'bg-[#241A55]' : ''" @click="reasonI = k" @mouseenter="reasonI = k">
            <span class="mb-1.5 flex justify-between gap-3"><span class="truncate font-semibold">{{ r.name }}</span><span class="text-[#BFB8E0]">{{ r.n }}</span></span>
            <span class="flex h-2.5 overflow-hidden rounded-[5px] bg-[#2B2056]"><span class="bg-[#FF8FA3]" :style="{ width: (r.n / reasons[0].n) * 100 + '%' }"></span></span>
          </button>
        </div>
        <div v-if="reasons[reasonI]" class="mt-3.5 rounded-xl border border-[#2B2056] bg-[#120C2C] px-3.5 py-3 text-[13px] leading-relaxed text-[#BFB8E0]">
          <strong class="text-[#F2F3F8]">Suggested fix</strong><br>{{ reasons[reasonI].fix }}
        </div>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import html2canvas from 'html2canvas'
import { api } from '@/api/client'
import { listUsers, nsfwQueue, type AdminUser, type NsfwQueueItem } from '@/api/admin'

interface Stats { total_users: number; total_images: number; total_jobs: number; flagged_nsfw: number }
interface JobRow { id: string; user_id: string; type: string; status: string; created_at: string | null; error: string | null }
type SeriesKey = 'sign' | 'done' | 'failed'
interface Bucket { label: string; short: string; sign: number; done: number; failed: number }

const ranges = ['24h', '7d', '30d'] as const
type Range = (typeof ranges)[number]
const range = ref<Range>('7d')
const stats = ref<Stats>({ total_users: 0, total_images: 0, total_jobs: 0, flagged_nsfw: 0 })
const allJobs = ref<JobRow[]>([])
const users = ref<AdminUser[]>([])
const queue = ref<NsfwQueueItem[]>([])
const loading = ref(false)
const error = ref<string | null>(null)
const updatedAt = ref<number | null>(null)
const dashboardRef = ref<HTMLElement | null>(null)

const hoverI = ref<number | null>(null)
const toolI = ref(0)
const cellI = ref(0)
const bandI = ref(0)
const relI = ref(0)
const reasonI = ref(0)
const show = reactive<Record<SeriesKey, boolean>>({ sign: true, done: true, failed: true })
const seriesDefs: { key: SeriesKey; label: string; color: string }[] = [
  { key: 'sign', label: 'Sign-ups', color: '#67E8F9' },
  { key: 'done', label: 'Edits done', color: '#5FE0A8' },
  { key: 'failed', label: 'Edits failed', color: '#FF8FA3' },
]
const dayShort = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const dayFull = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

const rangeMs = computed(() => ({ '24h': 864e5, '7d': 7 * 864e5, '30d': 30 * 864e5 })[range.value])
const rangeText = computed(() => ({ '24h': 'Today, in 4-hour blocks', '7d': 'Last 7 days', '30d': 'Last 30 days, in 3-day blocks' })[range.value])
const updatedText = computed(() => {
  if (!updatedAt.value) return 'just now'
  const m = Math.round((Date.now() - updatedAt.value) / 60000)
  return m < 1 ? 'just now' : `${m} minute${m === 1 ? '' : 's'} ago`
})

function isFail(s: string) { return s === 'failed' || s === 'timeout' }
const jobs = computed(() => {
  const from = Date.now() - rangeMs.value
  return allJobs.value.filter((j) => j.created_at && new Date(j.created_at).getTime() >= from)
})

const buckets = computed<Bucket[]>(() => {
  const n = range.value === '24h' ? 6 : range.value === '7d' ? 7 : 10
  const size = rangeMs.value / n
  const start = Date.now() - rangeMs.value
  const out: Bucket[] = Array.from({ length: n }, (_, i) => {
    const d = new Date(start + (i + 1) * size)
    const label = range.value === '24h' ? d.toLocaleTimeString([], { hour: 'numeric' }) : d.toLocaleDateString([], { month: 'short', day: 'numeric' })
    const short = range.value === '7d' ? d.toLocaleDateString([], { weekday: 'short' }) : label
    return { label, short, sign: 0, done: 0, failed: 0 }
  })
  const at = (iso: string) => Math.min(n - 1, Math.floor((new Date(iso).getTime() - start) / size))
  for (const j of jobs.value) {
    const i = at(j.created_at as string)
    if (i < 0) continue
    if (j.status === 'done') out[i].done++
    else if (isFail(j.status)) out[i].failed++
  }
  for (const u of users.value) {
    if (!u.created_at) continue
    const i = at(u.created_at)
    if (i >= 0 && new Date(u.created_at).getTime() <= Date.now()) out[i].sign++
  }
  return out
})
const idx = computed(() => (hoverI.value === null || hoverI.value >= buckets.value.length ? buckets.value.length - 1 : hoverI.value))

const nice = computed(() => {
  let m = 4
  for (const b of buckets.value) for (const s of seriesDefs) if (show[s.key]) m = Math.max(m, b[s.key])
  return Math.ceil(m / 4) * 4
})
const xAt = (i: number) => (i / (buckets.value.length - 1)) * 1000
const yAt = (v: number) => 205 - (v / nice.value) * 190
const path = (k: SeriesKey) => buckets.value.map((b, i) => `${i ? 'L' : 'M'}${xAt(i).toFixed(1)} ${yAt(b[k]).toFixed(1)}`).join(' ')
const ticks = computed(() => [0, 1, 2, 3, 4].map((k) => { const v = Math.round((nice.value * k) / 4); return { v, y: yAt(v), top: (yAt(v) / 220) * 100 } }))

const totals = computed(() => ({
  done: jobs.value.filter((j) => j.status === 'done').length,
  failed: jobs.value.filter((j) => isFail(j.status)).length,
  signups: buckets.value.reduce((a, b) => a + b.sign, 0),
}))
const rate = computed(() => {
  const f = totals.value.done + totals.value.failed
  return f ? Math.round((totals.value.done / f) * 100) : null
})
const tiles = computed(() => [
  { label: 'People', value: stats.value.total_users.toLocaleString(), note: `+${totals.value.signups} new in this period`, bg: 'linear-gradient(135deg,#B5176B,#6D28D9)', icon: 'M17 21v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8M21 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75', to: { name: 'admin-users' } },
  { label: 'Edits run', value: jobs.value.length.toLocaleString(), note: `${stats.value.total_jobs.toLocaleString()} in total`, bg: 'linear-gradient(135deg,#075985,#4338CA)', icon: 'M13 2L3 14h8l-1 8 10-12h-8z', to: { name: 'admin-jobs' } },
  { label: 'Success rate', value: rate.value === null ? '—' : rate.value + '%', note: `${totals.value.failed} failed in this period`, bg: 'linear-gradient(135deg,#047857,#0E7490)', icon: 'M5 13l4 4L19 7', to: { name: 'admin-jobs' } },
  { label: 'Waiting for review', value: queue.value.length.toLocaleString(), note: 'Open the review queue', bg: 'linear-gradient(135deg,#B45309,#BE185D)', icon: 'M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z', to: { name: 'admin-nsfw' } },
])

const failedLastHour = computed(() => allJobs.value.filter((j) => isFail(j.status) && j.created_at && Date.now() - new Date(j.created_at).getTime() < 36e5).length)
const disabledCount = computed(() => users.value.filter((u) => !u.is_active).length)
const oldestText = computed(() => {
  const ts = queue.value.map((q) => (q.created_at ? new Date(q.created_at).getTime() : Date.now()))
  if (!ts.length) return ''
  const d = Math.floor((Date.now() - Math.min(...ts)) / 864e5)
  return d >= 1 ? ` Oldest: ${d} day${d === 1 ? '' : 's'}.` : ' Oldest: today.'
})

const tools = computed(() => {
  const m = new Map<string, { runs: number; failed: number }>()
  for (const j of jobs.value) {
    const e = m.get(j.type) ?? { runs: 0, failed: 0 }
    e.runs++
    if (isFail(j.status)) e.failed++
    m.set(j.type, e)
  }
  return [...m.entries()].map(([name, v]) => ({ name, ...v })).sort((a, b) => b.runs - a.runs).slice(0, 7)
})
const toolMax = computed(() => Math.max(1, tools.value[0]?.runs ?? 1))

const cells = computed(() => {
  const grid = Array.from({ length: 84 }, (_, k) => ({ v: 0, label: '', k }))
  for (const j of allJobs.value) {
    if (!j.created_at) continue
    const d = new Date(j.created_at)
    const day = (d.getDay() + 6) % 7
    grid[day * 12 + Math.floor(d.getHours() / 2)].v++
  }
  return grid.map((c) => ({ ...c, label: `${dayFull[Math.floor(c.k / 12)]} ${hourLabel((c.k % 12) * 2)}: ${c.v} edits` }))
})
const cellMax = computed(() => Math.max(1, ...cells.value.map((c) => c.v)))
const cellTitle = computed(() => { const b = cellI.value % 12; return `${dayFull[Math.floor(cellI.value / 12)]}, ${hourLabel(b * 2)} to ${hourLabel(b * 2 + 2)}` })
function hourLabel(h: number) { const x = h % 24; return (x % 12 === 0 ? 12 : x % 12) + (x < 12 ? 'am' : 'pm') }
function heatColor(t: number) {
  const A = [37, 27, 87], B = [109, 59, 235], C = [255, 92, 168]
  const u = t < 0.5 ? t * 2 : (t - 0.5) * 2
  const f = t < 0.5 ? A : B, g = t < 0.5 ? B : C
  const l = (a: number, b: number) => Math.round(a + (b - a) * u)
  return `rgb(${l(f[0], g[0])},${l(f[1], g[1])},${l(f[2], g[2])})`
}

const clearCount = computed(() => Math.max(0, stats.value.total_images - stats.value.flagged_nsfw))
const flagPct = computed(() => (stats.value.total_images ? Math.round((stats.value.flagged_nsfw / stats.value.total_images) * 1000) / 10 : 0))
const bands = computed(() => {
  const s = (q: NsfwQueueItem) => (q.nsfw_score ?? 0) * 100
  return [
    { name: 'Very likely', n: queue.value.filter((q) => s(q) >= 75).length, c: '#FF4FA3', line: 'Score of 75% or more. Quick to confirm.' },
    { name: 'Likely', n: queue.value.filter((q) => s(q) >= 55 && s(q) < 75).length, c: '#FFC86B', line: 'Score of 55 to 74%. Worth a careful look.' },
    { name: 'Borderline', n: queue.value.filter((q) => s(q) < 55).length, c: '#5FE0A8', line: 'Below 55%. Often safe to approve.' },
  ]
})

const relMax = computed(() => Math.max(3, ...buckets.value.map((b) => b.done + b.failed)))
const relRate = computed(() => { const b = buckets.value[Math.min(relI.value, buckets.value.length - 1)]; const t = b.done + b.failed; return t ? Math.round((b.done / t) * 100) : -1 })

function fixFor(msg: string) {
  const m = msg.toLowerCase()
  if (m.includes('timeout') || m.includes('timed out')) return 'Heavy jobs are queuing. Add a worker or raise the time limit for that tool.'
  if (m.includes('memory') || m.includes('oom') || m.includes('cuda')) return 'Probably a very large image. Downscale before running, or show a size warning.'
  if (m.includes('model') || m.includes('size')) return 'Check the model or size chosen in the Studio matches what the tool supports.'
  if (m.includes('decode') || m.includes('unreadable') || m.includes('cannot identify')) return 'Likely a damaged upload. Ask the user to re-upload the file.'
  return 'Open the job in the Jobs board to see the full error and the user it belongs to.'
}
const reasons = computed(() => {
  const m = new Map<string, number>()
  for (const j of jobs.value) if (isFail(j.status)) { const k = (j.error ?? 'No error message').slice(0, 80); m.set(k, (m.get(k) ?? 0) + 1) }
  return [...m.entries()].map(([name, n]) => ({ name, n, fix: fixFor(name) })).sort((a, b) => b.n - a.n).slice(0, 4)
})

function setRange(r: Range) { range.value = r; hoverI.value = null; relI.value = 0; toolI.value = 0; reasonI.value = 0 }

async function load() {
  loading.value = true
  error.value = null
  const [s, j, u, q] = await Promise.allSettled([
    api.get<Stats>('/admin/stats'),
    api.get<{ jobs: JobRow[]; count: number }>('/admin/jobs', { params: { limit: 200 } }),
    listUsers(),
    nsfwQueue(),
  ])
  if (s.status === 'fulfilled') stats.value = s.value.data
  if (j.status === 'fulfilled') allJobs.value = j.value.data.jobs ?? []
  if (u.status === 'fulfilled') users.value = u.value.users ?? []
  if (q.status === 'fulfilled') queue.value = q.value.images ?? []
  const bad = [s, j, u, q].find((r) => r.status === 'rejected') as PromiseRejectedResult | undefined
  if (bad) error.value = (bad.reason as any)?.response?.data?.error ?? 'some_requests_failed'
  updatedAt.value = Date.now()
  loading.value = false
}

async function downloadDashboard() {
  if (!dashboardRef.value) return
  const canvas = await html2canvas(dashboardRef.value, { backgroundColor: '#0C0820', scale: 2, logging: false })
  const a = document.createElement('a')
  a.href = canvas.toDataURL('image/png')
  a.download = `pixora-mission-control-${new Date().toISOString().slice(0, 10)}.png`
  a.click()
}

onMounted(load)
</script>
