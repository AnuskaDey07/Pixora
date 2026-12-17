<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useImagesStore } from '@/stores/images'
import { useEditorStore, type EditorTool } from '@/stores/editor'
import MaskPainter from '@/components/MaskPainter.vue'

interface DetectedObject {
  label: string
  confidence: number
  bbox: [number, number, number, number]
}

interface ObjectResult {
  objects: DetectedObject[]
  image_width: number
  image_height: number
}

const route = useRoute()
const images = useImagesStore()
const editor = useEditorStore()

// --- Editor State ---
const isFullScreen = ref(false)
const zoomLevel = ref(1)
const view = ref<'result' | 'original'>('result')
const strip = ref<HTMLElement | null>(null)

function scrollStrip(dir: number) {
  strip.value?.scrollBy({ left: dir * 320, behavior: 'smooth' })
}

watch(isFullScreen, (val) => {
  if (!val) zoomLevel.value = 1
})

function handleZoom(e: Event) {
  const target = e.target as HTMLInputElement
  zoomLevel.value = parseInt(target.value) / 100
}

interface ToolInfo { id: EditorTool; label: string; hint: string }
interface ToolGroup { name: string; dot: string; tools: ToolInfo[] }

const groups: ToolGroup[] = [
  {
    name: 'Create', dot: 'bg-brand-400',
    tools: [
      { id: 'generate', label: 'Text to image', hint: 'Create a brand new image from a description.' },
      { id: 'img2img', label: 'Restyle', hint: 'Transform your image using a prompt.' },
      { id: 'controlnet', label: 'Sketch guided', hint: 'Turn a drawing into a finished picture with the same pose and layout.' },
    ],
  },
  {
    name: 'Edit', dot: 'bg-violet-400',
    tools: [
      { id: 'prompt_blur', label: 'Prompt blur', hint: 'Blur specific regions based on a text prompt.' },
      { id: 'inpaint', label: 'Erase or replace', hint: 'Paint over an area, then erase it or describe what goes there.' },
      { id: 'remove_bg', label: 'Remove background', hint: 'Cut out the subject in one click.' },
      { id: 'dehaze', label: 'Dehaze', hint: 'Clear fog and haze from a photo.' },
      { id: 'resize', label: 'Resize', hint: 'Set exact pixel dimensions.' },
      { id: 'convert', label: 'Convert format', hint: 'Save as PNG, JPEG or WebP.' },
    ],
  },
  {
    name: 'Analyze', dot: 'bg-cyan-400',
    tools: [
      { id: 'detect_ai', label: 'AI-made check', hint: 'Find out whether this image was AI generated.' },
      { id: 'detect_nsfw', label: 'Safety check', hint: 'Look for sensitive content.' },
      { id: 'detect_objects', label: 'Find objects', hint: 'Label what is in the picture.' },
    ],
  },
]

const allTools = groups.flatMap((g) => g.tools)
const toolInfo = computed(() => allTools.find((t) => t.id === editor.tool) ?? allTools[0])

const currentImage = computed(() =>
  editor.imageId ? images.items.find((i) => i.id === editor.imageId) : null,
)

const hasImage = computed(() => !!editor.imageId)
// Sketch guided fails on the server without a description, so don't let it start.
const needsPrompt = computed(
  () => editor.tool === 'controlnet' && !String(editor.params.prompt ?? '').trim(),
)
const needsMask = computed(() => editor.tool === 'inpaint' && !editor.strokes.length)
const originalUrl = computed(() => currentImage.value?.original_url || currentImage.value?.thumb_url || undefined)

const detectionMeta = computed<ObjectResult | null>(() => {
  const meta = editor.currentState.resultMeta
  if (!meta || !Array.isArray((meta as any).objects)) return null
  return meta as unknown as ObjectResult
})

const fullScreenUrl = computed(() => {
  if (editor.currentState.resultUrl) return editor.currentState.resultUrl
  if (detectionMeta.value) return currentImage.value?.original_url || currentImage.value?.thumb_url
  return null
})

const showingResult = computed(() => view.value === 'result' && !!editor.currentState.resultUrl)
const hasOutput = computed(
  () => !!editor.currentState.resultUrl || !!detectionMeta.value || !!editor.currentState.resultMeta,
)

// Helper to get AI percentage safely
const aiProbabilityPct = computed(() => {
  const prob = (editor.currentState.resultMeta as any)?.ai_probability
  if (prob === undefined) return 0
  return (prob * 100).toFixed(2)
})

watch(() => editor.currentState.resultUrl, (u) => { if (u) view.value = 'result' })
watch(() => editor.tool, (newTool) => {
  view.value = 'result'
  if (newTool === 'prompt_blur') {
    // Set a constant default strength of 30 if not already set
    if (!editor.params.blur_strength) {
      editor.params.blur_strength = 30
    }
  }
})
watch(() => editor.imageId, async (id) => {
  if (!id) return
  await nextTick()
  const el = strip.value?.querySelector(`[data-id="${id}"]`) as HTMLElement | null
  el?.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' })
})

const validTools = allTools.map((t) => t.id as string)

function applyToolFromQuery() {
  const qt = route.query.tool as string | undefined
  if (qt && validTools.includes(qt)) editor.setTool(qt as EditorTool)
}

onMounted(async () => {
  applyToolFromQuery()
  try {
    if (images.items.length === 0) await images.refresh()
  } catch (e) {
    console.error('Could not load images', e)
  }
  const qid = route.query.image as string | undefined
  if (qid) editor.setImage(qid)
  else if (!editor.imageId && images.items[0]) editor.setImage(images.items[0].id)
  applyToolFromQuery()
})

watch(() => route.query.tool, applyToolFromQuery)

async function run() {
  await editor.run()
}

const activeTab = computed<'original' | 'result'>(() =>
  view.value === 'original' || !hasOutput.value ? 'original' : 'result',
)

const activeUrl = computed<string | null>(() => {
  if (activeTab.value === 'original') return originalUrl.value ?? null
  return fullScreenUrl.value ?? originalUrl.value ?? null
})

// Analysis tools show the Result tab without producing a new file: that download is the original.
const downloadKind = computed<'original' | 'result'>(() =>
  activeTab.value === 'result' && editor.currentState.resultUrl ? 'result' : 'original',
)

const mimeExt: Record<string, string> = { 'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp' }

async function downloadUrl(url: string | null | undefined, kind: 'original' | 'result') {
  if (!url) return
  try {
    const base = currentImage.value?.filename?.split('.')[0] || 'image'
    const stamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19)

    let extension = (currentImage.value?.mime && mimeExt[currentImage.value.mime]) || 'png'
    try {
      const match = new URL(url).pathname.match(/\.(png|jpe?g|webp)$/i)
      if (match) extension = match[1].toLowerCase()
    } catch { /* keep fallback */ }

    const filename = kind === 'original'
      ? `${base}_original.${extension}`
      : `${base}_${editor.tool}_${stamp}.${extension}`

    const response = await fetch(url)
    const blob = await response.blob()
    const blobUrl = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = blobUrl
    link.download = filename
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(blobUrl)
  } catch (error) {
    console.error('Download failed:', error)
    window.open(url, '_blank')
  }
}

function downloadActive() { return downloadUrl(activeUrl.value, downloadKind.value) }
function downloadResult() { return downloadUrl(fullScreenUrl.value, 'result') }
</script>

<template>
  <div class="mx-auto max-w-[1500px] px-4 py-6 sm:px-6">
    <div class="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 class="font-display text-3xl font-bold tracking-tight text-white">Studio</h1>
        <p class="mt-1 text-sm text-slate-400">Pick a tool, tune it, press run.</p>
      </div>
      <div class="flex items-center gap-3">
        <span class="rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-slate-300">
          {{ editor.runningCount }} of 3 jobs running
        </span>
        <RouterLink to="/chat" class="rounded-full bg-brand-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-brand-500 transition">
          Open AI Chat
        </RouterLink>
      </div>
    </div>

    <div class="grid grid-cols-1 gap-5 lg:grid-cols-[230px_minmax(0,1fr)_320px]">
      <!-- Tools -->
      <aside class="h-fit rounded-3xl border border-white/10 bg-surface-900/70 p-4 backdrop-blur">
        <div v-for="g in groups" :key="g.name" class="mb-4 last:mb-0">
          <div class="mb-2 flex items-center gap-2 px-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            <span class="h-2 w-2 rounded-full" :class="g.dot"></span>{{ g.name }}
          </div>
          <button v-for="t in g.tools" :key="t.id" @click="editor.setTool(t.id)"
            class="mb-1 flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-left text-sm transition"
            :class="editor.tool === t.id ? 'bg-cta text-white shadow-glow-sm' : 'text-slate-300 hover:bg-white/5 hover:text-white'">
            <span class="font-medium">{{ t.label }}</span>
            <span v-if="editor.activeJobs[t.id]?.busy"
              class="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white"></span>
          </button>
        </div>
      </aside>

      <!-- Canvas -->
      <section class="min-w-0 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="inline-flex rounded-full border border-white/10 bg-white/5 p-1 text-sm">
            <button @click="view = 'original'" class="rounded-full px-4 py-1.5 transition"
              :class="activeTab === 'original' ? 'bg-white/15 text-white' : 'text-slate-400 hover:text-white'">Original</button>
            <button @click="view = 'result'" class="rounded-full px-4 py-1.5 transition"
              :class="activeTab === 'result' ? 'bg-white/15 text-white' : 'text-slate-400 hover:text-white'">Result</button>
          </div>
          <div class="flex items-center gap-2">
            <button v-if="activeUrl" @click="downloadActive"
              class="inline-flex items-center gap-1.5 rounded-full bg-cta px-4 py-1.5 text-sm font-medium text-white shadow-glow-sm transition hover:brightness-110">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><polyline points="7 10 12 15 17 10" /><line x1="12" y1="15" x2="12" y2="3" /></svg>
              Download {{ downloadKind }}
            </button>
            <button v-if="downloadKind === 'result'" @click="editor.saveResult()"
              :disabled="editor.currentState.saving || editor.currentState.saved"
              class="rounded-full border border-white/10 px-4 py-1.5 text-sm text-slate-200 hover:bg-white/10 disabled:opacity-60">
              {{ editor.currentState.saved ? 'Saved to library' : editor.currentState.saving ? 'Saving…' : 'Save to library' }}
            </button>
            <button v-if="activeUrl" @click="isFullScreen = true"
              class="rounded-full border border-white/10 px-4 py-1.5 text-sm text-slate-200 hover:bg-white/10">Full screen</button>
          </div>
        </div>

        <div class="relative flex min-h-[420px] items-center justify-center overflow-hidden rounded-3xl border border-white/10 bg-surface-950 p-4 lg:min-h-[560px]"
          style="background-image: radial-gradient(rgba(255,255,255,0.07) 1px, transparent 1px); background-size: 22px 22px">
          <img v-if="showingResult" :src="editor.currentState.resultUrl!"
            class="max-h-[700px] max-w-full cursor-pointer rounded-xl object-contain" @click="isFullScreen = true" />

          <div v-else-if="detectionMeta && currentImage && view === 'result'" class="relative inline-block max-h-[700px]">
            <img :src="originalUrl" class="block max-h-[700px] w-auto max-w-full cursor-pointer rounded-xl object-contain"
              @click="isFullScreen = true" />
            <svg class="pointer-events-none absolute inset-0 h-full w-full overflow-visible" viewBox="0 0 100 100"
              preserveAspectRatio="none">
              <rect v-for="(obj, i) in detectionMeta.objects" :key="i"
                :x="(obj.bbox[0] / detectionMeta.image_width) * 100"
                :y="(obj.bbox[1] / detectionMeta.image_height) * 100"
                :width="((obj.bbox[2] - obj.bbox[0]) / detectionMeta.image_width) * 100"
                :height="((obj.bbox[3] - obj.bbox[1]) / detectionMeta.image_height) * 100"
                fill="rgba(200, 30, 122, 0.12)" stroke="rgba(34, 211, 238, 1)" stroke-width="0.8" />
            </svg>
          </div>

          <!-- AI Detection Result Display (Image Only) -->
          <div v-else-if="(editor.currentState.resultMeta as any)?.result_text && view === 'result'" 
               class="flex flex-col items-center justify-center w-full h-full">
            <img v-if="originalUrl" :src="originalUrl" class="max-h-[700px] w-auto max-w-full rounded-xl object-contain shadow-2xl" />
          </div>

          <MaskPainter v-else-if="editor.tool === 'inpaint' && originalUrl" :key="editor.imageId ?? ''" :src="originalUrl" />

          <img v-else-if="originalUrl" :src="originalUrl" class="max-h-[700px] max-w-full rounded-xl object-contain"
            :class="editor.currentState.busy ? 'opacity-40' : ''" />

          <p v-else class="text-sm text-slate-500">
            {{ editor.tool === 'generate' ? 'Describe an image on the right and press Run.' : 'Choose an image below to begin.' }}
          </p>

          <div v-if="editor.currentState.busy"
            class="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-surface-950/50 text-white">
            <span class="h-8 w-8 animate-spin rounded-full border-4 border-white/20 border-t-brand-400"></span>
            <span class="text-sm font-medium">Working… {{ editor.currentState.job?.status ?? 'starting' }}</span>
          </div>
        </div>

        <div v-if="detectionMeta?.objects && detectionMeta.objects.length > 0" class="flex flex-wrap gap-2">
          <span v-for="(obj, i) in detectionMeta.objects" :key="'pill-' + i"
            class="rounded-full border border-cyan-400/30 bg-cyan-400/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-cyan-200">
            {{ obj.label }} {{ Math.round(obj.confidence * 100) }}%
          </span>
        </div>

        <!-- Source picker -->
        <div class="rounded-3xl border border-white/10 bg-surface-900/70 p-4 backdrop-blur">
          <div class="mb-3 flex items-center justify-between gap-3 px-1">
            <div class="min-w-0">
              <span class="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Your images</span>
              <p class="truncate text-sm text-slate-200">{{ currentImage?.filename ?? 'Pick one to edit' }}</p>
            </div>
            <span class="shrink-0 rounded-full bg-white/5 px-2.5 py-1 text-xs text-slate-400">{{ images.items.length }}</span>
          </div>

          <div class="relative">
            <div class="pointer-events-none absolute inset-y-0 left-0 z-10 w-8 bg-gradient-to-r from-surface-900 to-transparent"></div>
            <div class="pointer-events-none absolute inset-y-0 right-0 z-10 w-8 bg-gradient-to-l from-surface-900 to-transparent"></div>
            <button type="button" aria-label="Scroll left" @click="scrollStrip(-1)"
              class="absolute left-0 top-1/2 z-20 hidden h-8 w-8 -translate-y-1/2 place-items-center rounded-full border border-white/15 bg-surface-950/90 text-white shadow-lg backdrop-blur transition hover:scale-110 hover:bg-white/10 sm:grid">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="15 18 9 12 15 6" /></svg>
            </button>
            <button type="button" aria-label="Scroll right" @click="scrollStrip(1)"
              class="absolute right-0 top-1/2 z-20 hidden h-8 w-8 -translate-y-1/2 place-items-center rounded-full border border-white/15 bg-surface-950/90 text-white shadow-lg backdrop-blur transition hover:scale-110 hover:bg-white/10 sm:grid">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6" /></svg>
            </button>

            <div ref="strip" class="strip flex items-center gap-3 overflow-x-auto scroll-smooth px-8 py-3">
              <RouterLink to="/upload"
                class="group flex h-[76px] w-[76px] shrink-0 flex-col items-center justify-center gap-1 rounded-2xl border-2 border-dashed border-white/20 text-slate-400 transition hover:border-brand-400 hover:bg-brand-400/10 hover:text-white">
                <span class="grid h-7 w-7 place-items-center rounded-full bg-cta text-lg font-light leading-none text-white transition group-hover:scale-110">+</span>
                <span class="text-[10px] font-medium">Upload</span>
              </RouterLink>

              <button v-for="img in images.items" :key="img.id" :data-id="img.id" @click="editor.setImage(img.id)"
                :title="img.filename ?? img.id" :aria-pressed="editor.imageId === img.id"
                class="relative h-[76px] w-[76px] shrink-0 rounded-2xl p-[3px] transition duration-200 ease-out"
                :class="editor.imageId === img.id
                  ? 'scale-110 bg-cta shadow-glow-md'
                  : 'bg-white/5 opacity-70 hover:-translate-y-1 hover:scale-105 hover:opacity-100'">
                <img :src="img.thumb_url || undefined" class="h-full w-full rounded-[13px] object-cover" />
                <span v-if="editor.imageId === img.id"
                  class="absolute -right-1 -top-1 grid h-5 w-5 place-items-center rounded-full bg-white text-brand-600 shadow">
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12" /></svg>
                </span>
              </button>

              <p v-if="!images.items.length" class="px-2 text-sm text-slate-500">No images yet. Upload one to start.</p>
            </div>
          </div>
        </div>
      </section>

      <!-- Right Sidebar (Settings + Gauge Result) -->
      <aside class="flex h-fit flex-col gap-4">
        
        <div class="rounded-3xl border border-white/10 bg-surface-900/70 p-5 backdrop-blur">
          <div>
            <h2 class="font-display text-xl font-bold text-white">{{ toolInfo.label }}</h2>
            <p class="mt-1 text-sm text-slate-400">{{ toolInfo.hint }}</p>
          </div>

          <div class="mt-4 grid grid-cols-2 gap-3">
            <template v-if="editor.tool === 'prompt_blur'">
              <label class="col-span-2 text-sm">
                <span class="mb-1 block text-slate-400">Prompt (what to blur)</span>
                <input type="text" v-model="editor.params.prompt as string" placeholder="e.g., person, background" class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm text-slate-100 outline-none focus:border-brand-400 focus:ring-1 focus:ring-brand-400 transition" />
              </label>
              
            </template>
            <template v-if="editor.tool === 'resize'">
              <label class="text-sm"><span class="mb-1 block text-slate-400">Width</span>
                <input type="number" v-model.number="editor.params.width as number" class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm text-slate-100 outline-none focus:border-brand-400 focus:ring-1 focus:ring-brand-400 transition" /></label>
              <label class="text-sm"><span class="mb-1 block text-slate-400">Height</span>
                <input type="number" v-model.number="editor.params.height as number" class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm text-slate-100 outline-none focus:border-brand-400 focus:ring-1 focus:ring-brand-400 transition" /></label>
            </template>
            <template v-else-if="editor.tool === 'convert'">
              <label class="col-span-2 text-sm"><span class="mb-1 block text-slate-400">Format</span>
                <select v-model="editor.params.format as string" class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm text-slate-100 outline-none focus:border-brand-400 focus:ring-1 focus:ring-brand-400 transition">
                  <option>PNG</option><option>JPEG</option><option>WEBP</option>
                </select></label>
            </template>
            <template v-else-if="editor.tool === 'detect_objects'">
              <label class="col-span-2 text-sm"><span class="mb-1 block text-slate-400">Minimum confidence (0.01 to 1)</span>
                <input type="number" step="0.05" min="0.01" max="1"
                  v-model.number="editor.params.confidence_threshold as number" class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm text-slate-100 outline-none focus:border-brand-400 focus:ring-1 focus:ring-brand-400 transition" /></label>
            </template>
            <template v-else-if="['generate', 'img2img', 'inpaint', 'controlnet'].includes(editor.tool)">
              <label class="col-span-2 text-sm"><span class="mb-1 block text-slate-400">{{ editor.tool === 'inpaint' ? 'What goes there' : 'Describe it' }}</span>
                <textarea v-model="editor.params.prompt as string" rows="5" :placeholder="editor.tool === 'inpaint' ? 'Leave empty to erase' : ''" class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm text-slate-100 outline-none focus:border-brand-400 focus:ring-1 focus:ring-brand-400 transition"></textarea></label>
              <template v-if="editor.tool === 'generate'">
                <label class="text-sm"><span class="mb-1 block text-slate-400">Width</span>
                  <input type="number" v-model.number="editor.params.width as number" class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm text-slate-100 outline-none focus:border-brand-400 focus:ring-1 focus:ring-brand-400 transition" /></label>
                <label class="text-sm"><span class="mb-1 block text-slate-400">Height</span>
                  <input type="number" v-model.number="editor.params.height as number" class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm text-slate-100 outline-none focus:border-brand-400 focus:ring-1 focus:ring-brand-400 transition" /></label>
              </template>
              <label v-if="editor.tool === 'img2img'" class="col-span-2 text-sm">
                <span class="mb-1 block text-slate-400">Strength (0 to 1)</span>
                <input type="number" step="0.05" min="0" max="1" v-model.number="editor.params.strength as number" class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm text-slate-100 outline-none focus:border-brand-400 focus:ring-1 focus:ring-brand-400 transition" />
              </label>
              <div v-if="editor.tool === 'inpaint'" class="col-span-2 space-y-3 text-sm">
                <label class="block">
                  <span class="mb-1 block text-slate-400">Brush size</span>
                  <input type="range" min="10" max="120" v-model.number="editor.brushSize" class="w-full accent-brand-500" />
                </label>
                <div class="grid grid-cols-2 gap-3">
                  <button type="button" :disabled="!editor.strokes.length" @click="editor.setStrokes(editor.strokes.slice(0, -1))"
                    class="rounded-xl border border-white/15 py-2 text-slate-200 hover:bg-white/10 disabled:opacity-40">Undo</button>
                  <button type="button" :disabled="!editor.strokes.length" @click="editor.setStrokes([])"
                    class="rounded-xl border border-white/15 py-2 text-slate-200 hover:bg-white/10 disabled:opacity-40">Clear</button>
                </div>
                <p class="text-xs text-slate-500">Paint on the Original view. Cover the whole object, including its shadow.</p>
              </div>
              <p v-if="editor.tool === 'controlnet'" class="col-span-2 text-xs text-slate-500">
                Pick a line drawing from your images (clear lines on a plain background), then describe the picture you want. Run it again for a different version.
              </p>
            </template>
            <template v-else-if="editor.tool === 'dehaze'">
              <label class="col-span-2 text-sm"><span class="mb-1 block text-slate-400">Scene</span>
                <select v-model="editor.params.dataset as string" class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm text-slate-100 outline-none focus:border-brand-400 focus:ring-1 focus:ring-brand-400 transition">
                  <option value="OTS">Outdoor (OTS)</option>
                  <option value="ohaze">O-HAZE</option>
                  <option value="densehaze">Dense haze</option>
                  <option value="ITS">Indoor (ITS, needs size L)</option>
                </select></label>
              <label class="col-span-2 text-sm"><span class="mb-1 block text-slate-400">Model size</span>
                <select v-model="editor.params.size as string" class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm text-slate-100 outline-none focus:border-brand-400 focus:ring-1 focus:ring-brand-400 transition">
                  <option value="B">B (faster)</option>
                  <option value="L">L (higher quality, slower)</option>
                </select></label>
              <p class="col-span-2 text-xs text-slate-500">Indoor (ITS) needs size L. The others work with B.</p>
            </template>
            <template v-else>
              <div class="col-span-2 rounded-xl border border-dashed border-white/10 p-4 text-center text-sm text-slate-500">
                No settings needed. Just press run.
              </div>
            </template>
          </div>

          <button v-if="!editor.currentState.busy" @click="run" :disabled="(!hasImage && editor.tool !== 'generate') || needsPrompt || needsMask"
            class="mt-4 h-12 w-full rounded-2xl bg-cta text-sm font-semibold text-white shadow-glow-md transition hover:brightness-110 disabled:opacity-40 disabled:shadow-none">
            Run {{ toolInfo.label.toLowerCase() }}
          </button>
          <button v-else @click="editor.cancel(editor.tool)"
            class="mt-4 h-12 w-full rounded-2xl border border-rose-400/40 bg-rose-500/10 text-sm font-semibold text-rose-300 transition hover:bg-rose-500/20">
            Cancel
          </button>

          <p v-if="needsPrompt && !editor.currentState.busy" class="mt-2 text-center text-xs text-slate-500">
            Add a description to run.
          </p>
          <p v-if="needsMask && hasImage && !editor.currentState.busy" class="mt-2 text-center text-xs text-slate-500">
            Paint over the area to change.
          </p>

          <div v-if="editor.currentState.error"
            class="mt-4 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
            {{ editor.currentState.error }}
          </div>

          <!-- NEW: Semi-Circle Gauge Result Card -->
          <div v-if="(editor.currentState.resultMeta as any)?.result_text" 
               class="mt-6 rounded-3xl border border-white/10 bg-surface-900/80 p-5 shadow-2xl backdrop-blur-md">
            
                        <!-- Gauge Chart -->
            <div class="relative flex flex-col items-center justify-center h-48 mt-2">
                            <svg viewBox="0 0 100 50" class="w-full h-full drop-shadow-2xl overflow-visible">
                <defs>
                  <linearGradient id="gaugeGradient" x1="0%" y1="0%" x2="100%" y2="0%">
                    <stop offset="0%" stop-color="#10b981" /> <!-- Green -->
                    <stop offset="100%" stop-color="#ef4444" /> <!-- Red -->
                  </linearGradient>
                  <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
                    <feGaussianBlur stdDeviation="2" result="blur" />
                    <feComposite in="SourceGraphic" in2="blur" operator="over" />
                  </filter>
                </defs>

                <!-- Background Arc (Grey) -->
                <path d="M 10 50 A 40 40 0 0 1 90 50" fill="none" stroke="#1e293b" stroke-width="7" stroke-linecap="butt" />
                
                <!-- Animated Value Arc -->
                <path d="M 10 50 A 40 40 0 0 1 90 50" fill="none" 
                      stroke="url(#gaugeGradient)" 
                      stroke-width="7" stroke-linecap="butt"
                      stroke-dasharray="125.6" 
                      :stroke-dashoffset="125.6 - (125.6 * (Number(aiProbabilityPct) / 100))"
                      class="transition-all duration-1000 ease-out"
                      filter="url(#glow)" />

                <!-- THE ONLY DOT: Slightly larger (r=8) to stick out from the arc -->
                <circle 
                  :cx="10 + 80 * (Number(aiProbabilityPct) / 100)" 
                  :cy="50 - 40 * Math.sin((Number(aiProbabilityPct) / 100) * Math.PI)" 
                  r="6" 
                  :fill="Number(aiProbabilityPct) > 50 ? '#ef4444' : '#10b981'"
                  class="transition-all duration-1000 ease-out" 
                  filter="url(#glow)"
                />
              </svg>
              
              <!-- Center Text (Moved down and made smaller) -->
              <div class="absolute top-[80px] flex flex-col items-center">
                <span class="text-2xl font-display font-bold text-white tracking-tight">{{ aiProbabilityPct }}%</span>
                <span class="text-[10px] font-semibold tracking-widest text-slate-400 uppercase mt-0.5">AI Probability</span>
              </div>
            </div>

            <!-- Breakdown List -->
            <div class="mt-2 space-y-2 text-sm">
              <div class="flex items-center justify-between">
                <div class="flex items-center gap-2">
                  <span class="w-2.5 h-2.5 rounded-full bg-rose-500"></span>
                  <span class="text-slate-300">AI-generated</span>
                </div>
                <span class="font-medium text-white">{{ aiProbabilityPct }}%</span>
              </div>
            </div>

            <!-- Alert Banner -->
            <div class="mt-5 flex items-center gap-2 rounded-xl px-4 py-3"
                 :class="Number(aiProbabilityPct) > 50 ? 'bg-rose-500/10 text-rose-300' : 'bg-emerald-500/10 text-emerald-300'">
              <svg v-if="Number(aiProbabilityPct) > 50" class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/></svg>
              <svg v-else class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
              <span class="text-sm font-semibold">
                {{ Number(aiProbabilityPct) > 50 ? 'Appears AI-generated' : 'Appears Real' }}
              </span>
            </div>

            <div class="mt-4 flex gap-2">
              <button v-if="fullScreenUrl" @click="downloadResult"
                class="flex-1 rounded-xl bg-white/10 py-2 text-sm font-medium text-white hover:bg-white/20 transition">Download</button>
              <button v-if="fullScreenUrl" @click="view = 'result'; isFullScreen = true"
                class="flex-1 rounded-xl border border-white/15 py-2 text-sm text-slate-200 hover:bg-white/10 transition">View</button>
            </div>
          </div>

        </div>
      </aside>
    </div>
  </div>

  <!-- Full Screen Modal (unchanged) -->
  <div v-if="isFullScreen && activeUrl" class="fixed inset-0 z-50 flex flex-col bg-surface-950/95 backdrop-blur-md">
    <div class="flex items-center justify-between px-6 py-4">
      <div class="flex items-center gap-2 text-slate-300">
        <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none"
          stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
          <circle cx="8.5" cy="8.5" r="1.5"></circle>
          <polyline points="21 15 16 10 5 21"></polyline>
        </svg>
        <span class="font-medium text-sm tracking-wide">Image Viewer</span>
      </div>
      <div class="flex items-center bg-slate-900 border border-slate-800 rounded-lg shadow-lg h-10">
        <div class="flex items-center gap-3 px-4 h-full border-r border-slate-800">
          <button @click="zoomLevel = Math.max(0.5, zoomLevel - 0.25)" class="text-slate-400 hover:text-white transition">
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none"
              stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <line x1="5" y1="12" x2="19" y2="12"></line>
            </svg>
          </button>
          <input type="range" min="50" max="300" :value="zoomLevel * 100" @input="handleZoom"
            class="w-24 accent-brand-500 cursor-pointer h-1 rounded-full bg-slate-700 appearance-none" />
          <button @click="zoomLevel = Math.min(3, zoomLevel + 0.25)" class="text-slate-400 hover:text-white transition">
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none"
              stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <line x1="12" y1="5" x2="12" y2="19"></line>
              <line x1="5" y1="12" x2="19" y2="12"></line>
            </svg>
          </button>
          <span class="text-xs font-mono text-slate-400 w-10 text-right">{{ Math.round(zoomLevel * 100) }}%</span>
        </div>
        <div class="flex items-center px-2 h-full gap-1">
          <button @click="downloadActive"
            class="flex items-center justify-center w-8 h-8 rounded-md hover:bg-slate-800 text-slate-400 hover:text-white transition"
            title="Download Image">
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none"
              stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
              <polyline points="7 10 12 15 17 10"></polyline>
              <line x1="12" y1="15" x2="12" y2="3"></line>
            </svg>
          </button>
          <button @click="isFullScreen = false"
            class="flex items-center justify-center w-8 h-8 rounded-md hover:bg-rose-500/20 text-slate-400 hover:text-rose-400 transition"
            title="Close">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none"
              stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <line x1="18" y1="6" x2="6" y2="18"></line>
              <line x1="6" y1="6" x2="18" y2="18"></line>
            </svg>
          </button>
        </div>
      </div>
    </div>
    <div class="flex-1 overflow-hidden relative flex items-center justify-center cursor-grab active:cursor-grabbing p-8 pb-16"
      @click="isFullScreen = false">
      <img :src="activeUrl!"
        class="max-h-full max-w-full object-contain transition-transform duration-75 ease-out rounded-sm"
        :style="{ transform: `scale(${zoomLevel})` }" @click.stop />
    </div>
  </div>
</template>

<style scoped>
.strip { scrollbar-width: none; -ms-overflow-style: none; }
.strip::-webkit-scrollbar { display: none; }
</style>