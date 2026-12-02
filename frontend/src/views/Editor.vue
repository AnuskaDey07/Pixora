<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useImagesStore } from '@/stores/images'
import { useEditorStore, type EditorTool } from '@/stores/editor'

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

// State variables
const isFullScreen = ref(false)
const zoomLevel = ref(1)
const panX = ref(0)
const panY = ref(0)

// Reset zoom when the modal closes
watch(isFullScreen, (val) => {
  if (!val) {
    zoomLevel.value = 1
    panX.value = 0
    panY.value = 0
  }
})

function handleZoom(e: Event) {
  const target = e.target as HTMLInputElement
  zoomLevel.value = parseInt(target.value) / 100
}

const tools: { id: EditorTool; label: string; group: string }[] = [
  { id: 'resize', label: 'Resize', group: 'Basic' },
  { id: 'convert', label: 'Convert format', group: 'Basic' },
  { id: 'remove_bg', label: 'Remove background', group: 'Edit' },
  { id: 'inpaint', label: 'Inpaint / erase', group: 'Edit' },
  { id: 'img2img', label: 'Image to image', group: 'Generate' },
  { id: 'generate', label: 'Text to image', group: 'Generate' },
  { id: 'controlnet', label: 'Sketch guided', group: 'Generate' },
  { id: 'detect_nsfw', label: 'Detect NSFW', group: 'Detect' },
  { id: 'detect_ai', label: 'Detect AI', group: 'Detect' },
  { id: 'detect_objects', label: 'Detect objects', group: 'Detect' },
  { id: 'embed', label: 'Embed (CLIP)', group: 'Search' },
  { id: 'dehaze', label: 'Dehaze', group: 'Edit' },
]

const currentImage = computed(() =>
  editor.imageId ? images.items.find((i) => i.id === editor.imageId) : null,
)

const hasImage = computed(() => !!editor.imageId)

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
onMounted(async () => {
  if (images.items.length === 0) await images.refresh()
  const qid = route.query.image as string | undefined
  if (qid) editor.setImage(qid)
  else if (images.items[0]) editor.setImage(images.items[0].id)
})

async function run() {
  await editor.run()
}

async function downloadResult() {
  if (!fullScreenUrl.value) return

  try {
    // 1. Generate a dynamic filename
    const originalName = currentImage.value?.filename?.split('.')[0] || 'image'
    const toolName = editor.tool || 'result'
    const timestamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19)

    // 2. Determine the correct file extension from the URL
    // MinIO URLs look like: http://localhost:9000/pixora-results/.../file.jpg?X-Amz-...
    let extension = 'png' // Default fallback
    try {
      const url = new URL(fullScreenUrl.value)
      const path = url.pathname
      // Check if the path ends with .jpg, .jpeg, .webp, .png
      const match = path.match(/\.(png|jpe?g|webp)$/i)
      if (match) {
        extension = match[1].toLowerCase()
      }
    } catch (e) {
      console.warn("Could not parse extension from URL", e)
    }

    // Example: beagle_convert_2026-11-27T10-30-00.jpg
    const filename = `${originalName}_${toolName}_${timestamp}.${extension}`

    // 3. Fetch and download
    const response = await fetch(fullScreenUrl.value)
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
    console.error("Download failed:", error)
  }
}
</script>

<template>
  <div class="relative min-h-screen">
    <!-- Ambient Glow Background -->
    <div class="absolute top-0 left-1/2 -translate-x-1/2 w-[800px] h-[400px] bg-glow pointer-events-none"></div>

    <div class="relative mx-auto max-w-7xl px-6 py-10">
      <!-- Header -->
      <div class="mb-8">
        <h1 class="text-3xl font-bold tracking-tight">Studio</h1>
        <p class="mt-1 text-sm text-slate-400">Select a tool, adjust parameters, and let the AI do the work.</p>
      </div>

      <div class="grid grid-cols-1 gap-6 lg:grid-cols-[300px_1fr]">

        <!-- Sidebar -->
        <aside class="glass-panel rounded-2xl p-5 h-fit">
          <div class="flex items-center justify-between mb-4">
            <h2 class="text-xs font-semibold uppercase tracking-wider text-slate-400">Tools</h2>
            <span
              class="text-[10px] font-mono px-2 py-1 rounded-md bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
              {{ editor.runningCount }} / 3 Active
            </span>
          </div>

          <div class="space-y-5">
            <div v-for="group in ['Basic', 'Edit', 'Generate', 'Detect', 'Search']" :key="group">
              <div class="mb-2 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">{{ group }}</div>

              <button v-for="t in tools.filter((x) => x.group === group)" :key="t.id" @click="editor.setTool(t.id)"
                class="flex items-center justify-between w-full rounded-xl px-3 py-2.5 mb-1 text-left text-sm transition-all duration-200 group"
                :class="editor.tool === t.id ? 'bg-indigo-600 text-white shadow-glow-sm' : 'text-slate-300 hover:bg-white/5 hover:text-white'">
                <span class="font-medium">{{ t.label }}</span>
                <span v-if="editor.activeJobs[t.id]?.busy"
                  class="animate-spin h-4 w-4 border-2 border-white/30 border-t-white rounded-full"></span>
              </button>
            </div>
          </div>

          <div class="mt-8 pt-5 border-t border-white/5">
            <label class="mb-2 block text-[11px] font-semibold uppercase tracking-wider text-slate-500">Source
              Image</label>
            <select :value="editor.imageId ?? ''"
              @change="(e) => editor.setImage((e.target as HTMLSelectElement).value || null)"
              class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm text-slate-200 outline-none focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 transition-all">
              <option value="">— Select an image —</option>
              <option v-for="img in images.items" :key="img.id" :value="img.id">
                {{ img.filename ?? img.id.slice(0, 8) }}
              </option>
            </select>
          </div>
        </aside>

        <!-- Main Content -->
        <section class="space-y-6">

          <!-- Params Panel -->
          <div class="glass-panel rounded-2xl p-6">
            <div class="flex items-center justify-between mb-5">
              <h2 class="text-sm font-semibold text-slate-200">Parameters</h2>
              <span class="text-xs text-slate-500 capitalize">{{ editor.tool.replace('_', ' ') }}</span>
            </div>

            <div class="grid grid-cols-2 gap-4">
              <!-- Resize -->
              <template v-if="editor.tool === 'resize'">
                <label class="text-sm">
                  <span class="text-slate-400 mb-1 block">Width</span>
                  <input type="number" v-model.number="editor.params.width as number"
                    class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm outline-none focus:border-indigo-500 transition-all" />
                </label>
                <label class="text-sm">
                  <span class="text-slate-400 mb-1 block">Height</span>
                  <input type="number" v-model.number="editor.params.height as number"
                    class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm outline-none focus:border-indigo-500 transition-all" />
                </label>
              </template>

              <!-- Convert -->
              <template v-else-if="editor.tool === 'convert'">
                <label class="text-sm col-span-2">
                  <span class="text-slate-400 mb-1 block">Format</span>
                  <select v-model="editor.params.format as string"
                    class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm outline-none focus:border-indigo-500 transition-all">
                    <option>PNG</option>
                    <option>JPEG</option>
                    <option>WEBP</option>
                  </select>
                </label>
              </template>

              <!-- Detect Objects Params -->
              <template v-else-if="editor.tool === 'detect_objects'">
                <label class="text-sm col-span-2">
                  <span class="text-slate-400 mb-1 block">Confidence Threshold</span>
                  <input type="number" step="0.05" min="0.01" max="1"
                    v-model.number="editor.params.confidence_threshold as number"
                    class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm outline-none focus:border-indigo-500 transition-all" />
                </label>
              </template>

              <!-- Generate / Img2Img / Inpaint / Controlnet -->
              <template v-else-if="['generate', 'img2img', 'inpaint', 'controlnet'].includes(editor.tool)">
                <label class="text-sm col-span-2">
                  <span class="text-slate-400 mb-1 block">Prompt</span>
                  <textarea v-model="editor.params.prompt as string" rows="3"
                    class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm outline-none focus:border-indigo-500 transition-all"></textarea>
                </label>
                <template v-if="editor.tool === 'generate'">
                  <label class="text-sm">
                    <span class="text-slate-400 mb-1 block">Width</span>
                    <input type="number" v-model.number="editor.params.width as number"
                      class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm outline-none focus:border-indigo-500 transition-all" />
                  </label>
                  <label class="text-sm">
                    <span class="text-slate-400 mb-1 block">Height</span>
                    <input type="number" v-model.number="editor.params.height as number"
                      class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm outline-none focus:border-indigo-500 transition-all" />
                  </label>
                </template>
                <template v-if="editor.tool === 'img2img'">
                  <label class="text-sm">
                    <span class="text-slate-400 mb-1 block">Strength (0–1)</span>
                    <input type="number" step="0.05" min="0" max="1" v-model.number="editor.params.strength as number"
                      class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm outline-none focus:border-indigo-500 transition-all" />
                  </label>
                </template>
                <template v-if="editor.tool === 'controlnet'">
                  <label class="text-sm">
                    <span class="text-slate-400 mb-1 block">Control strength</span>
                    <input type="number" step="0.1" v-model.number="editor.params.control_strength as number"
                      class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm outline-none focus:border-indigo-500 transition-all" />
                  </label>
                </template>
              </template>

              <!-- Dehaze -->
              <template v-else-if="editor.tool === 'dehaze'">
                <label class="text-sm col-span-2">
                  <span class="text-slate-400 mb-1 block">Scene</span>
                  <select v-model="editor.params.dataset as string"
                    class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm outline-none focus:border-indigo-500 transition-all">
                    <option value="OTS">Outdoor (OTS)</option>
                    <option value="ohaze">O-HAZE</option>
                    <option value="densehaze">Dense haze</option>
                    <option value="ITS">Indoor (ITS, needs size L)</option>
                  </select>
                </label>
                <label class="text-sm col-span-2">
                  <span class="text-slate-400 mb-1 block">Model size</span>
                  <select v-model="editor.params.size as string"
                    class="w-full rounded-xl border border-white/10 bg-surface-950 px-3 py-2.5 text-sm outline-none focus:border-indigo-500 transition-all">
                    <option value="B">B (faster)</option>
                    <option value="L">L (higher quality, slower)</option>
                  </select>
                </label>
                <p class="col-span-2 text-xs text-slate-500">
                  Indoor (ITS) needs size L. The others work with B.
                </p>
              </template>

              <!-- Detection / Embed -->
              <template v-else>
                <div class="col-span-2 rounded-xl border border-dashed border-white/10 p-4 text-center">
                  <p class="text-sm text-slate-500">No parameters required for this tool.</p>
                </div>
              </template>
            </div>

            <!-- Action Buttons -->
            <div class="mt-6 flex items-center gap-3">
              <button v-if="!editor.currentState.busy" @click="run" :disabled="!hasImage && editor.tool !== 'generate'"
                class="rounded-xl bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white shadow-glow-md hover:bg-indigo-500 hover:shadow-glow-lg disabled:opacity-50 disabled:shadow-none transition-all duration-200">
                Run Tool
              </button>

              <button v-if="editor.currentState.busy" @click="editor.cancel(editor.tool)"
                class="rounded-xl border border-rose-500/30 bg-rose-500/10 px-6 py-2.5 text-sm font-semibold text-rose-400 hover:bg-rose-500/20 transition-all duration-200">
                Cancel
              </button>

              <span v-if="editor.currentState.busy" class="text-xs text-slate-400 flex items-center gap-2">
                <span class="animate-pulse h-2 w-2 bg-indigo-400 rounded-full"></span>
                {{ editor.currentState.job?.status ?? 'starting' }}...
              </span>
            </div>
          </div>

          <!-- Preview Grid -->
          <div class="grid grid-cols-1 gap-6 md:grid-cols-2">

            <!-- Source Panel -->
            <div class="glass-panel rounded-2xl p-4">
              <h3 class="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">Source</h3>
              <div
                class="relative flex aspect-video items-center justify-center overflow-hidden rounded-xl bg-surface-950 border border-white/5">
                <img v-if="currentImage" :src="currentImage.original_url || currentImage.thumb_url || undefined"
                  class="max-h-full max-w-full object-contain" />
                <p v-else class="text-sm text-slate-600">No image selected</p>
              </div>
            </div>

            <!-- Result Panel -->
            <div class="glass-panel rounded-2xl p-4">
              <h3 class="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">Result</h3>
              <div
                class="relative flex aspect-video items-center justify-center overflow-hidden rounded-xl bg-surface-950 border border-white/5">

                <img v-if="editor.currentState.resultUrl" :src="editor.currentState.resultUrl"
                  class="max-h-full max-w-full object-contain cursor-pointer hover:opacity-90 transition-all duration-300"
                  @click="isFullScreen = true" />

                <!-- Object Detection Overlay -->
                <div v-else-if="detectionMeta && currentImage" class="relative inline-block max-h-full">
                  <img :src="currentImage.original_url || currentImage.thumb_url || undefined"
                    class="block max-h-full w-auto max-w-full object-contain cursor-pointer hover:opacity-90 transition-all"
                    @click="isFullScreen = true" />
                  <svg class="absolute inset-0 w-full h-full pointer-events-none overflow-visible" viewBox="0 0 100 100"
                    preserveAspectRatio="none">
                    <rect v-for="(obj, i) in detectionMeta.objects" :key="i"
                      :x="(obj.bbox[0] / detectionMeta.image_width) * 100"
                      :y="(obj.bbox[1] / detectionMeta.image_height) * 100"
                      :width="((obj.bbox[2] - obj.bbox[0]) / detectionMeta.image_width) * 100"
                      :height="((obj.bbox[3] - obj.bbox[1]) / detectionMeta.image_height) * 100"
                      fill="rgba(99, 102, 241, 0.1)" stroke="rgba(99, 102, 241, 1)" stroke-width="0.8" />
                  </svg>
                </div>

                <!-- JSON Fallback -->
                <pre v-else-if="editor.currentState.resultMeta"
                  class="max-h-full overflow-auto p-4 text-xs text-indigo-300 font-mono">{{
                    JSON.stringify(editor.currentState.resultMeta, null, 2) }}</pre>

                <p v-else class="text-sm text-slate-600">Awaiting execution</p>
              </div>

              <!-- Object labels -->
              <div v-if="detectionMeta?.objects && detectionMeta.objects.length > 0"
                class="mt-4 flex flex-wrap gap-2 justify-center">
                <span v-for="(obj, i) in detectionMeta?.objects || []" :key="'pill-' + i"
                  class="px-3 py-1 bg-indigo-500/10 border border-indigo-500/30 text-indigo-300 text-[10px] font-bold uppercase rounded-full tracking-wider shadow-sm">
                  {{ obj.label }} {{ Math.round(obj.confidence * 100) }}%
                </span>
              </div>
            </div>
          </div>

          <!-- Error Display -->
          <div v-if="editor.currentState.error"
            class="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-400 flex items-center gap-3">
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none"
              stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <circle cx="12" cy="12" r="10"></circle>
              <line x1="12" y1="8" x2="12" y2="12"></line>
              <line x1="12" y1="16" x2="12.01" y2="16"></line>
            </svg>
            {{ editor.currentState.error }}
          </div>

        </section>
      </div>
    </div>
  </div>

  <!-- Full Screen Image Viewer (Same as before, just keeping it intact) -->
  <div v-if="isFullScreen && fullScreenUrl" class="fixed inset-0 z-50 flex flex-col bg-surface-950/95 backdrop-blur-md">
    <!-- Top Bar -->
    <div class="flex items-center justify-between px-6 py-4">
      <!-- Left: Title -->
      <div class="flex items-center gap-2 text-slate-300">
        <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none"
          stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
          <circle cx="8.5" cy="8.5" r="1.5"></circle>
          <polyline points="21 15 16 10 5 21"></polyline>
        </svg>
        <span class="font-medium text-sm tracking-wide">Image Viewer</span>
      </div>

      <!-- Right: Unified Toolbar -->
      <div class="flex items-center bg-slate-900 border border-slate-800 rounded-lg shadow-lg h-10">
        <!-- Zoom Controls -->
        <div class="flex items-center gap-3 px-4 h-full border-r border-slate-800">
          <button @click="zoomLevel = Math.max(0.5, zoomLevel - 0.25)"
            class="text-slate-400 hover:text-white transition">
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
        <!-- Action Buttons -->
        <div class="flex items-center px-2 h-full gap-1">
          <button @click="downloadResult"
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
    <!-- Image Container -->
    <div
      class="flex-1 overflow-hidden relative flex items-center justify-center cursor-grab active:cursor-grabbing p-8 pb-16"
      @click="isFullScreen = false">
      <img :src="fullScreenUrl"
        class="max-h-full max-w-full object-contain transition-transform duration-75 ease-out rounded-sm"
        :style="{ transform: `scale(${zoomLevel})` }" @click.stop />
    </div>
  </div>
</template>