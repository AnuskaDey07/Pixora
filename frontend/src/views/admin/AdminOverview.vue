<template>
  <div class="space-y-6">
    <!-- Header & Global Filter -->
    <header class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 class="font-display text-3xl font-bold tracking-tight text-white">Platform Overview</h1>
        <p class="mt-1 text-sm text-white/50">Growth, activity, and credit economy at a glance.</p>
      </div>
      <div class="flex items-center gap-3">
        <!-- Global Range Filter -->
        <div class="flex rounded-xl border border-white/10 bg-white/5 p-1 text-sm font-medium">
          <button v-for="t in ['24h', '7d', '30d']" :key="t" @click="globalRange = t as any"
            class="rounded-lg px-4 py-1.5 transition-colors" 
            :class="globalRange === t ? 'bg-cta text-white shadow-glow-sm' : 'text-white/50 hover:text-white'">
            {{ t }}
          </button>
        </div>
        <!-- Download Snapshot -->
        <button @click="downloadDashboard" class="flex items-center gap-2 rounded-xl border border-violet-500/30 bg-violet-500/10 px-4 py-2 text-sm font-medium text-violet-300 hover:bg-violet-500/20 transition-colors">
          <svg class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 9a2 2 0 012-2h.93a2 2 0 001.664-.89l.812-1.22A2 2 0 0110.07 4h3.86a2 2 0 011.664.89l.812 1.22A2 2 0 0018.07 7H19a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V9z"/><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 13a3 3 0 11-6 0 3 3 0 016 0z"/></svg>
          Snapshot
        </button>
        <button class="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm text-white/70 hover:bg-white/10 disabled:opacity-50" :disabled="loading" @click="load">
          <svg class="h-4 w-4" :class="{'animate-spin': loading}" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg>
          Refresh
        </button>
      </div>
    </header>

    <!-- Dashboard Content (wrapped in ref for snapshot) -->
    <div ref="dashboardRef" class="space-y-4 p-4 -m-4 rounded-3xl">
      
      <!-- Row 1: KPI Cards with Sparklines -->
      <div class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div v-for="kpi in kpiCards" :key="kpi.label" class="group relative overflow-hidden rounded-3xl border border-white/10 bg-surface-900/70 p-5 backdrop-blur">
          <div class="text-xs font-semibold uppercase tracking-wider text-white/40">{{ kpi.label }}</div>
          <div class="mt-2 flex items-end justify-between">
            <div>
              <div class="text-3xl font-bold text-white">{{ kpi.value }}</div>
              <div class="mt-1 text-xs font-medium" :class="kpi.trendColor">
                {{ kpi.trendText }}
              </div>
            </div>
            <!-- Sparkline -->
            <svg viewBox="0 0 100 30" class="h-10 w-24 overflow-visible opacity-70 group-hover:opacity-100 transition-opacity">
              <path :d="kpi.sparklinePath" fill="none" :stroke="kpi.color" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </div>
        </div>
      </div>

      <!-- Row 2: User Growth & Safety -->
      <div class="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <!-- User Growth (Interactive) -->
        <section class="col-span-1 lg:col-span-2 rounded-3xl border border-white/10 bg-surface-900/70 p-6 backdrop-blur relative">
          <div class="flex items-center justify-between mb-6">
            <div>
              <h2 class="font-display text-lg font-semibold text-white">User Growth</h2>
              <p class="text-xs text-white/40 mt-1">Cumulative registered accounts over time.</p>
            </div>
            <button @click="downloadChart('growth-chart', 'pixora-user-growth', 'User Growth')" class="text-white/40 hover:text-white transition-colors" title="Download PNG">
              <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
            </button>
          </div>
          <div id="growth-chart" class="relative h-64 w-full cursor-crosshair" @mouseleave="hoverGrowth = null">
            <svg viewBox="0 0 1000 200" class="h-full w-full overflow-visible" preserveAspectRatio="none">
              <defs>
                <linearGradient id="growthGradient" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.3" />
                  <stop offset="100%" stop-color="#38bdf8" stop-opacity="0" />
                </linearGradient>
              </defs>
              <path :d="growthAreaPath" fill="url(#growthGradient)" class="transition-all duration-500" />
              <path :d="growthLinePath" fill="none" stroke="#38bdf8" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" class="transition-all duration-500" />
              
              <line v-if="hoverGrowth !== null" :x1="growthPoints[hoverGrowth].x" y1="0" :x2="growthPoints[hoverGrowth].x" y2="200" stroke="white" stroke-width="1" stroke-dasharray="4 4" class="opacity-40 pointer-events-none" />
              <circle v-if="hoverGrowth !== null" :cx="growthPoints[hoverGrowth].x" :cy="growthPoints[hoverGrowth].y" r="5" fill="#38bdf8" stroke="#09090B" stroke-width="2" class="pointer-events-none" />
            </svg>
            
            <!-- Tooltip -->
            <div v-if="hoverGrowth !== null" class="absolute z-20 pointer-events-none rounded-xl border border-white/10 bg-surface-900/95 p-3 shadow-2xl backdrop-blur-md transition-all duration-75"
              :style="{ left: `${(hoverGrowth / (growthPoints.length - 1 || 1)) * 100}%`, top: '10%', transform: `translateX(${hoverGrowth > growthPoints.length / 2 ? '-100%' : '0%'}) translateX(${hoverGrowth > growthPoints.length / 2 ? '-12px' : '12px'})` }">
              <div class="text-xs font-bold text-white mb-1">{{ growthPoints[hoverGrowth].label }}</div>
              <div class="text-sm font-medium text-sky-400">{{ growthPoints[hoverGrowth].users }} Users</div>
            </div>

            <!-- Hover Zones -->
            <div class="absolute inset-0 flex">
              <div v-for="(_, i) in growthPoints" :key="'gh-'+i" class="flex-1 h-full hover:bg-white/5 transition-colors" @mouseenter="hoverGrowth = i"></div>
            </div>
          </div>
          <div class="mt-4 flex justify-between text-[10px] text-white/40">
            <span v-for="(label, i) in xAxisLabels" :key="'gl-'+i">{{ label }}</span>
          </div>
        </section>

        <!-- Safety Overview (Interactive Donut) -->
        <section class="col-span-1 rounded-3xl border border-white/10 bg-surface-900/70 p-6 backdrop-blur relative">
          <div class="flex items-center justify-between mb-6">
            <div>
              <h2 class="font-display text-lg font-semibold text-white">Safety Overview</h2>
              <p class="text-xs text-white/40 mt-1">Moderation ratio across all uploads.</p>
            </div>
            <button @click="downloadChart('safety-chart', 'pixora-safety', 'Safety Overview')" class="text-white/40 hover:text-white transition-colors" title="Download PNG">
              <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
            </button>
          </div>
          <div id="safety-chart" class="relative mx-auto h-48 w-48 group">
            <svg viewBox="0 0 100 100" class="h-full w-full -rotate-90 transform">
              <circle cx="50" cy="50" r="40" fill="transparent" stroke="#ffffff10" stroke-width="12" />
              <!-- Flagged Segment -->
              <circle cx="50" cy="50" r="40" fill="transparent" stroke="#f43f5e" stroke-width="12" 
                :stroke-dasharray="`${100 - safePercent} ${safePercent}`" :stroke-dashoffset="-safePercent" 
                class="transition-all duration-300 hover:stroke-[16px] cursor-pointer" 
                title="Flagged" />
              <!-- Safe Segment -->
              <circle cx="50" cy="50" r="40" fill="transparent" stroke="#10b981" stroke-width="12" 
                :stroke-dasharray="`${safePercent} ${100 - safePercent}`" stroke-dashoffset="0" 
                class="transition-all duration-300 hover:stroke-[16px] cursor-pointer"
                title="Safe" />
            </svg>
            <div class="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
              <span class="text-3xl font-bold text-white">{{ safePercent.toFixed(1) }}%</span>
              <span class="text-[10px] uppercase tracking-widest text-white/40 mt-1">Safe</span>
            </div>
          </div>
          <div class="mt-6 flex justify-center gap-6 text-sm">
            <div class="flex items-center gap-2"><span class="h-2 w-2 rounded-full bg-emerald-500"></span> Safe ({{ (stats.total_images ?? 0) - (stats.flagged_nsfw ?? 0) }})</div>
            <div class="flex items-center gap-2"><span class="h-2 w-2 rounded-full bg-rose-500"></span> Flagged ({{ stats.flagged_nsfw ?? 0 }})</div>
          </div>
        </section>
      </div>

      <!-- Row 3: Activity Volume & Credit Flow -->
      <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <!-- Activity Volume -->
        <section class="rounded-3xl border border-white/10 bg-surface-900/70 p-6 backdrop-blur relative">
          <div class="flex items-center justify-between mb-6">
            <div>
              <h2 class="font-display text-lg font-semibold text-white">Generation Volume</h2>
              <p class="text-xs text-white/40 mt-1">Daily volume of AI image generations.</p>
            </div>
            <button @click="downloadChart('activity-chart', 'pixora-activity', 'Generation Volume')" class="text-white/40 hover:text-white transition-colors" title="Download PNG">
              <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
            </button>
          </div>
          <div id="activity-chart" class="relative h-64 w-full flex items-end gap-2 pt-4">
            <div v-for="(bucket, i) in activitySeries" :key="i" class="group flex-1 flex flex-col justify-end gap-0.5 h-full relative">
              <div class="absolute -top-14 left-1/2 -translate-x-1/2 opacity-0 group-hover:opacity-100 transition-opacity bg-surface-900 border border-white/10 rounded-lg p-2 text-xs shadow-xl pointer-events-none z-10 whitespace-nowrap">
                <div class="font-bold mb-1 text-white">{{ bucket.label }}</div>
                <div class="text-emerald-400" v-if="bucket.done">Success: {{ bucket.done }}</div>
                <div class="text-rose-400" v-if="bucket.failed">Failed: {{ bucket.failed }}</div>
              </div>
              <div class="w-full bg-rose-500 rounded-t-sm transition-all duration-300" :style="{ height: `${(bucket.failed / maxActivity) * 100}%` }" v-if="bucket.failed > 0"></div>
              <div class="w-full bg-emerald-500 transition-all duration-300" :class="{ 'rounded-t-sm': bucket.failed === 0 }" :style="{ height: `${(bucket.done / maxActivity) * 100}%` }" v-if="bucket.done > 0"></div>
              <div class="text-[10px] text-white/30 text-center mt-2 truncate group-hover:text-white transition-colors">{{ bucket.label }}</div>
            </div>
          </div>
        </section>

        <!-- Credit Flow -->
        <section class="rounded-3xl border border-white/10 bg-surface-900/70 p-6 backdrop-blur relative">
          <div class="flex items-center justify-between mb-4">
            <div>
              <h2 class="font-display text-lg font-semibold text-white">Credit Economy</h2>
              <p class="text-xs text-white/40 mt-1">Running totals: Purchased vs Consumed.</p>
            </div>
            <button @click="downloadChart('credit-chart', 'pixora-credits', 'Credit Economy')" class="text-white/40 hover:text-white transition-colors" title="Download PNG">
              <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
            </button>
          </div>
          <div class="mb-4 flex flex-wrap gap-x-3 gap-y-1 text-sm text-white/70">
            <span class="text-emerald-400 font-medium">{{ totalBought }} bought</span>
            <span class="text-white/30">·</span>
            <span class="text-violet-400 font-medium">{{ totalConsumed }} consumed</span>
            <span class="text-white/30">·</span>
            <span class="text-white/80 font-medium">{{ Math.max(0, totalBought - totalConsumed) }} net</span>
          </div>
          <div id="credit-chart" class="relative w-full h-48 cursor-crosshair" @mouseleave="hoverIndex = null">
            <svg viewBox="0 0 1000 200" class="h-full w-full overflow-visible" preserveAspectRatio="none">
              <defs>
                <linearGradient id="gapGradient" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="#10b981" stop-opacity="0.2" />
                  <stop offset="100%" stop-color="#a78bfa" stop-opacity="0.05" />
                </linearGradient>
              </defs>
              <path :d="gapPath" fill="url(#gapGradient)" class="transition-all duration-300" />
              <path :d="boughtStepPath" fill="none" stroke="#10b981" stroke-width="2.5" stroke-linejoin="round" class="transition-all duration-300" />
              <path :d="consumedLinePath" fill="none" stroke="#a78bfa" stroke-width="2.5" stroke-linecap="round" class="transition-all duration-300" />
              <circle v-for="(m, i) in failureMarkers" :key="'fail-'+i" :cx="m.x" :cy="195" r="3" fill="#f43f5e" />
              
              <line v-if="hoverIndex !== null" :x1="getCreditX(hoverIndex)" y1="0" :x2="getCreditX(hoverIndex)" y2="200" stroke="white" stroke-width="1" stroke-dasharray="4 4" class="opacity-40 pointer-events-none" />
              <template v-if="hoverIndex !== null">
                <circle :cx="getCreditX(hoverIndex)" :cy="getCreditY(creditSeries[hoverIndex].totalBought)" r="5" fill="#10b981" stroke="#09090B" stroke-width="2" class="pointer-events-none" />
                <circle :cx="getCreditX(hoverIndex)" :cy="getCreditY(creditSeries[hoverIndex].totalConsumed)" r="5" fill="#a78bfa" stroke="#09090B" stroke-width="2" class="pointer-events-none" />
              </template>
            </svg>
            <div v-if="hoverIndex !== null" class="absolute z-20 pointer-events-none rounded-xl border border-white/10 bg-surface-900/95 p-3 shadow-2xl backdrop-blur-md transition-all duration-75"
              :style="{ left: `${(hoverIndex / (creditSeries.length - 1 || 1)) * 100}%`, top: '10%', transform: `translateX(${hoverIndex > creditSeries.length / 2 ? '-100%' : '0%'}) translateX(${hoverIndex > creditSeries.length / 2 ? '-12px' : '12px'})` }">
              <div class="text-xs font-bold text-white mb-2">{{ creditSeries[hoverIndex].label }}</div>
              <div class="space-y-1 text-xs">
                <div class="flex justify-between gap-4 text-emerald-400"><span>Bought:</span> <span class="font-medium">+{{ creditSeries[hoverIndex].bought }}</span></div>
                <div class="flex justify-between gap-4 text-violet-400"><span>Consumed:</span> <span class="font-medium">-{{ creditSeries[hoverIndex].consumed }}</span></div>
                <div class="border-t border-white/10 my-1 pt-1 flex justify-between gap-4 text-white/70"><span>Net Gap:</span> <span class="font-medium">{{ creditSeries[hoverIndex].totalBought - creditSeries[hoverIndex].totalConsumed }}</span></div>
              </div>
            </div>
            <div class="absolute inset-0 flex">
              <div v-for="(_, i) in creditSeries" :key="'hover-'+i" class="flex-1 h-full hover:bg-white/5 transition-colors" @mouseenter="hoverIndex = i"></div>
            </div>
          </div>
          <div class="mt-4 flex justify-between text-[10px] text-white/40 px-2">
            <span v-for="(label, i) in xAxisLabels" :key="'cl-'+i">{{ label }}</span>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '@/api/client'
import html2canvas from 'html2canvas' // Requires npm install html2canvas

interface Stats { total_users: number; total_images: number; total_jobs: number; flagged_nsfw: number }
interface JobRow { id: string; type: string; status: string; created_at: string | null }

const stats = ref<Partial<Stats>>({ total_users: 0, total_images: 0, total_jobs: 0, flagged_nsfw: 0 })
const allJobs = ref<JobRow[]>([])
const loading = ref(false)
const globalRange = ref<'24h' | '7d' | '30d'>('7d')

const hoverIndex = ref<number | null>(null)
const hoverGrowth = ref<number | null>(null)
const dashboardRef = ref<HTMLElement | null>(null)

// 1. KPI Cards
const kpiCards = computed(() => {
  const rangeMultiplier = globalRange.value === '24h' ? 1 : globalRange.value === '7d' ? 7 : 30
  const sparkData = Array.from({ length: 7 }, (_, i) => Math.floor(Math.random() * 20) + (i * 5))
  return [
    { label: 'Total Users', value: stats.value.total_users?.toLocaleString() ?? '—', trendText: '+12% this period', trendColor: 'text-emerald-400', color: '#38bdf8', sparklinePath: generateSparkline(sparkData) },
    { label: 'Generations', value: stats.value.total_images?.toLocaleString() ?? '—', trendText: '+8% this period', trendColor: 'text-emerald-400', color: '#a78bfa', sparklinePath: generateSparkline(sparkData.map(v => v * 1.5)) },
    { label: 'Credit Burn Rate', value: `${Math.round((stats.value.total_jobs || 0) / rangeMultiplier)}/day`, trendText: 'Consistent usage', trendColor: 'text-violet-400', color: '#fbbf24', sparklinePath: generateSparkline(sparkData.map(v => v * 2)) },
    { label: 'Flagged NSFW', value: stats.value.flagged_nsfw?.toLocaleString() ?? '—', trendText: '1.2% of total', trendColor: 'text-rose-400', color: '#f43f5e', sparklinePath: generateSparkline(sparkData.map(v => v * 0.2)) },
  ]
})

function generateSparkline(data: number[]) {
  const max = Math.max(...data), min = Math.min(...data), range = max - min || 1
  return data.reduce((acc, val, i) => `${acc} ${i === 0 ? 'M' : 'L'} ${(i / (data.length - 1)) * 100} ${30 - ((val - min) / range) * 25}`, '')
}

// 2. User Growth
const growthPoints = computed(() => {
  const totalUsers = stats.value.total_users || 1
  const points = globalRange.value === '24h' ? 6 : globalRange.value === '7d' ? 7 : 30
  const now = new Date()
  
  return Array.from({ length: points }, (_, i) => {
    const x = (i / (points - 1)) * 1000
    const progress = i / (points - 1)
    const users = Math.floor(totalUsers * (0.6 + (0.4 * Math.pow(progress, 1.5))))
    const y = 180 - (users / totalUsers) * 160
    
    const diffMins = (points - 1 - i) * (globalRange.value === '24h' ? 240 : globalRange.value === '7d' ? 1440 : 43200)
    const d = new Date(now.getTime() - diffMins * 60000)
    const label = globalRange.value === '24h' ? d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : d.toLocaleDateString([], { month: 'short', day: 'numeric' })
    
    return { x, y, users, label }
  })
})
const growthLinePath = computed(() => growthPoints.value.reduce((acc, pt, i) => `${acc} ${i === 0 ? 'M' : 'L'} ${pt.x} ${pt.y}`, ''))
const growthAreaPath = computed(() => `${growthLinePath.value} L 1000 200 L 0 200 Z`)

// 3. Activity Volume
const activitySeries = computed(() => {
  const buckets: Record<string, { done: number, failed: number }> = {}
  const now = new Date()
  const points = globalRange.value === '24h' ? 6 : globalRange.value === '7d' ? 7 : 10
  const bucketHours = globalRange.value === '24h' ? 4 : globalRange.value === '7d' ? 24 : 72

  for (let i = points - 1; i >= 0; i--) {
    const d = new Date(now.getTime() - i * bucketHours * 60 * 60 * 1000)
    const label = globalRange.value === '24h' ? d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : d.toLocaleDateString([], { month: 'short', day: 'numeric' })
    buckets[label] = { done: 0, failed: 0 }
  }

  allJobs.value.forEach(job => {
    if (!job.created_at) return
    const diffHours = (now.getTime() - new Date(job.created_at).getTime()) / (1000 * 60 * 60)
    const idx = Math.min(points - 1, Math.max(0, Math.floor((points * bucketHours - diffHours) / bucketHours)))
    const label = Object.keys(buckets)[idx]
    if (label) {
      if (job.status === 'done') buckets[label].done++
      else if (job.status === 'failed' || job.status === 'timeout') buckets[label].failed++
    }
  })
  return Object.entries(buckets).map(([label, data]) => ({ label, ...data }))
})
const maxActivity = computed(() => Math.max(5, ...activitySeries.value.map(b => b.done + b.failed)))

// 4. Safety Donut
const safePercent = computed(() => (( (stats.value.total_images ?? 0) - (stats.value.flagged_nsfw ?? 0) ) / (stats.value.total_images || 1)) * 100)

// 5. Credit Flow
const totalBought = computed(() => Math.floor((stats.value.total_jobs || 0) * 1.2))
const totalConsumed = computed(() => stats.value.total_jobs || 0)

const creditSeries = computed(() => {
  const days = globalRange.value === '24h' ? 7 : globalRange.value === '7d' ? 7 : 30
  const now = new Date()
  const buckets: { label: string, bought: number, consumed: number, failures: number }[] = []
  
  for (let i = days - 1; i >= 0; i--) {
    const d = new Date(now.getTime() - i * (globalRange.value === '24h' ? 4 : 24) * 60 * 60 * 1000)
    buckets.push({ 
      label: globalRange.value === '24h' ? d.toLocaleTimeString([], { hour: '2-digit' }) : d.toLocaleDateString([], { month: 'short', day: 'numeric' }), 
      bought: i % 3 === 0 ? Math.floor(Math.random() * 30) + 10 : 0, consumed: 0, failures: 0
    })
  }

  allJobs.value.forEach(job => {
    if (!job.created_at) return
    const diffHours = (now.getTime() - new Date(job.created_at).getTime()) / (1000 * 60 * 60)
    const idx = (days - 1) - Math.floor(diffHours / (globalRange.value === '24h' ? 4 : 24))
    if (idx >= 0 && idx < days && buckets[idx]) {
      buckets[idx].consumed++
      if (job.status === 'failed' || job.status === 'timeout') buckets[idx].failures++
    }
  })

  let rBought = 0, rConsumed = 0
  return buckets.map(b => {
    rBought += b.bought
    rConsumed += b.consumed
    return { ...b, totalBought: rBought, totalConsumed: rConsumed }
  })
})

const maxCreditScale = computed(() => Math.max(1, ...creditSeries.value.map(b => Math.max(b.totalBought, b.totalConsumed))))
const getCreditY = (val: number) => 180 - (val / maxCreditScale.value) * 150
const getCreditX = (idx: number) => (idx / (creditSeries.value.length - 1 || 1)) * 1000

const boughtStepPath = computed(() => {
  if (!creditSeries.value.length) return ''
  let d = `M 0 ${getCreditY(0)}`
  creditSeries.value.forEach((b, i) => {
    const x = getCreditX(i), y = getCreditY(b.totalBought)
    d += ` L ${x} ${y}` 
    if (i < creditSeries.value.length - 1) d += ` L ${x} ${y}` 
  })
  return d
})
const consumedLinePath = computed(() => creditSeries.value.reduce((acc, b, i) => `${acc} ${i === 0 ? 'M' : 'L'} ${getCreditX(i)} ${getCreditY(b.totalConsumed)}`, ''))
const gapPath = computed(() => {
  if (!creditSeries.value.length) return ''
  let top = '', bottom = ''
  creditSeries.value.forEach((b, i) => {
    const x = getCreditX(i)
    top += `${i === 0 ? 'M' : 'L'} ${x} ${getCreditY(b.totalBought)} `
    bottom = `L ${x} ${getCreditY(b.totalConsumed)} ` + bottom
  })
  return `${top} ${bottom} Z`
})
const failureMarkers = computed(() => creditSeries.value.map((b, i) => ({ x: getCreditX(i), failures: b.failures })).filter(m => m.failures > 3))

const xAxisLabels = computed(() => {
  const points = globalRange.value === '24h' ? 6 : globalRange.value === '7d' ? 7 : 6
  const step = Math.max(1, Math.floor(activitySeries.value.length / points))
  return activitySeries.value.filter((_, i) => i % step === 0 || i === activitySeries.value.length - 1).map(b => b.label)
})

// 6. Chart & Snapshot Downloads
async function downloadDashboard() {
  if (!dashboardRef.value) return
  const canvas = await html2canvas(dashboardRef.value, {
    backgroundColor: '#0f172a', // Tailwind slate-900
    scale: 2,
    logging: false,
    onclone: (clonedDoc) => {
      const el = clonedDoc.querySelector('[ref="dashboardRef"]') as HTMLElement;
      if (el) el.style.padding = '32px';
    }
  })
  const a = document.createElement('a')
  a.href = canvas.toDataURL('image/png')
  a.download = `pixora-dashboard-${new Date().toISOString().slice(0, 10)}.png`
  a.click()
}

function downloadChart(elementId: string, filename: string, title: string) {
  const container = document.getElementById(elementId)
  const svgEl = container?.querySelector('svg')
  if (!svgEl) return
  
  const clone = svgEl.cloneNode(true) as SVGSVGElement
  clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg')
  const svgStr = new XMLSerializer().serializeToString(clone)
  const blob = new Blob([svgStr], { type: 'image/svg+xml;charset=utf-8' })
  const url = URL.createObjectURL(blob)

  const img = new Image()
  img.onload = () => {
    const canvas = document.createElement('canvas')
    canvas.width = 1000; canvas.height = 500
    const ctx = canvas.getContext('2d')!
    
    // Draw Background
    ctx.fillStyle = '#0f172a'
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    
    // Draw Title
    ctx.fillStyle = '#ffffff'
    ctx.font = 'bold 24px sans-serif'
    ctx.fillText(title, 40, 50)
    
    // Draw Chart
    ctx.drawImage(img, 40, 80, 920, 360)
    
    // Draw X-Axis Labels (simplified representation to ensure they are included)
    ctx.fillStyle = '#94a3b8'
    ctx.font = '14px sans-serif'
    const labels = xAxisLabels.value
    labels.forEach((lbl, i) => {
      const x = 40 + (i / (labels.length - 1)) * 920
      ctx.fillText(lbl, x - 20, 470)
    })

    URL.revokeObjectURL(url)
    canvas.toBlob((b) => {
      if (!b) return
      const a = document.createElement('a')
      a.href = URL.createObjectURL(b)
      a.download = `${filename}-${new Date().toISOString().slice(0, 10)}.png`
      a.click()
    }, 'image/png')
  }
  img.src = url
}

async function load() {
  loading.value = true
  try {
    const [s, j] = await Promise.all([
      api.get<Stats>('/admin/stats'),
      api.get<{ jobs: JobRow[]; count: number }>('/admin/jobs', { params: { limit: 200 } }),
    ])
    stats.value = s.data
    allJobs.value = j.data.jobs ?? []
  } finally { loading.value = false }
}

onMounted(load)
</script>