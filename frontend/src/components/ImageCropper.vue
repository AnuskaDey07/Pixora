<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps<{
  file: File
  title: string
  aspect: number // width divided by height of the finished picture
  outWidth: number
  outHeight: number
  maxWidth: number // widest the crop frame may be on screen, in px
  rounded?: boolean // soft corners, for the profile photo
  busy?: boolean
}>()

const emit = defineEmits<{
  (e: 'cancel'): void
  (e: 'done', file: File): void
}>()

const MAX_ZOOM = 4

const frame = ref<HTMLDivElement | null>(null)
const imgEl = ref<HTMLImageElement | null>(null)
const src = ref('')
const natural = ref({ w: 0, h: 0 })
const frameW = ref(0)
const zoom = ref(1)
const pos = ref({ x: 0, y: 0 }) // top-left corner of the picture inside the frame, in px
const loadFailed = ref(false)
const working = ref(false)
const dragging = ref(false)

const frameH = computed(() => frameW.value / props.aspect)
const cover = computed(() =>
  natural.value.w ? Math.max(frameW.value / natural.value.w, frameH.value / natural.value.h) : 1,
)
const scale = computed(() => cover.value * zoom.value)
const shownW = computed(() => natural.value.w * scale.value)
const shownH = computed(() => natural.value.h * scale.value)
const ready = computed(() => natural.value.w > 0 && frameW.value > 0)

function clamp(x: number, y: number, s: number) {
  const w = natural.value.w * s
  const h = natural.value.h * s
  return {
    x: Math.min(0, Math.max(frameW.value - w, x)),
    y: Math.min(0, Math.max(frameH.value - h, y)),
  }
}

function center() {
  zoom.value = 1
  pos.value = clamp(
    (frameW.value - shownW.value) / 2,
    (frameH.value - shownH.value) / 2,
    cover.value,
  )
}

// Zoom around the middle of the frame so the picture does not jump.
function setZoom(next: number) {
  const z = Math.min(MAX_ZOOM, Math.max(1, next))
  const cx = (frameW.value / 2 - pos.value.x) / scale.value
  const cy = (frameH.value / 2 - pos.value.y) / scale.value
  const s = cover.value * z
  zoom.value = z
  pos.value = clamp(frameW.value / 2 - cx * s, frameH.value / 2 - cy * s, s)
}

function onImageLoad() {
  const img = imgEl.value
  if (!img) return
  natural.value = { w: img.naturalWidth, h: img.naturalHeight }
  center()
}

let drag: { id: number; startX: number; startY: number; baseX: number; baseY: number } | null = null

function onPointerDown(e: PointerEvent) {
  if (!ready.value) return
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
  drag = { id: e.pointerId, startX: e.clientX, startY: e.clientY, baseX: pos.value.x, baseY: pos.value.y }
  dragging.value = true
}
function onPointerMove(e: PointerEvent) {
  if (!drag || e.pointerId !== drag.id) return
  pos.value = clamp(drag.baseX + e.clientX - drag.startX, drag.baseY + e.clientY - drag.startY, scale.value)
}
function onPointerUp() {
  drag = null
  dragging.value = false
}
function onWheel(e: WheelEvent) {
  setZoom(zoom.value * (e.deltaY < 0 ? 1.08 : 1 / 1.08))
}
function onFrameKey(e: KeyboardEvent) {
  const step = 12
  const moves: Record<string, [number, number]> = {
    ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step],
  }
  if (moves[e.key]) {
    e.preventDefault()
    pos.value = clamp(pos.value.x + moves[e.key][0], pos.value.y + moves[e.key][1], scale.value)
  } else if (e.key === '+' || e.key === '=') {
    e.preventDefault()
    setZoom(zoom.value * 1.1)
  } else if (e.key === '-') {
    e.preventDefault()
    setZoom(zoom.value / 1.1)
  }
}

async function save() {
  const img = imgEl.value
  if (!img || !ready.value || working.value) return
  working.value = true
  try {
    const canvas = document.createElement('canvas')
    canvas.width = props.outWidth
    canvas.height = props.outHeight
    const ctx = canvas.getContext('2d')
    if (!ctx) throw new Error('no canvas')
    ctx.imageSmoothingQuality = 'high'
    const s = scale.value
    ctx.drawImage(img, -pos.value.x / s, -pos.value.y / s, frameW.value / s, frameH.value / s, 0, 0, props.outWidth, props.outHeight)
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/webp', 0.92))
    if (!blob) throw new Error('no blob')
    const ext = blob.type === 'image/webp' ? 'webp' : 'png'
    emit('done', new File([blob], `cropped.${ext}`, { type: blob.type }))
  } catch {
    loadFailed.value = true
  } finally {
    working.value = false
  }
}

function onEscape(e: KeyboardEvent) {
  if (e.key === 'Escape' && !props.busy) emit('cancel')
}

let observer: ResizeObserver | null = null

onMounted(() => {
  src.value = URL.createObjectURL(props.file)
  window.addEventListener('keydown', onEscape)
  const el = frame.value
  if (!el) return
  frameW.value = el.clientWidth
  frame.value?.focus()
  observer = new ResizeObserver(() => {
    const w = el.clientWidth
    if (!w || w === frameW.value) return
    const ratio = frameW.value ? w / frameW.value : 1
    frameW.value = w
    pos.value = clamp(pos.value.x * ratio, pos.value.y * ratio, cover.value * zoom.value)
  })
  observer.observe(el)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onEscape)
  observer?.disconnect()
  if (src.value) URL.revokeObjectURL(src.value)
})
</script>

<template>
  <div class="fixed inset-0 z-50 flex items-center justify-center bg-surface-950/80 p-4 backdrop-blur-sm" @click.self="!busy && emit('cancel')">
    <div role="dialog" aria-modal="true" :aria-label="title"
      class="w-full max-w-xl rounded-[28px] border border-white/10 bg-gradient-to-b from-[#22194e] to-[#140e30] p-6 shadow-2xl">
      <h2 class="font-display text-xl font-semibold text-white">{{ title }}</h2>
      <p class="mt-1 text-sm text-slate-400">Drag to move the picture. Use the slider or scroll to zoom.</p>

      <div class="mt-5 flex justify-center">
        <div ref="frame" tabindex="0" role="application" aria-label="Crop area. Arrow keys move the picture, plus and minus zoom."
          class="relative w-full touch-none select-none overflow-hidden border border-white/20 bg-surface-950 outline-none ring-offset-2 ring-offset-surface-900 focus-visible:ring-2 focus-visible:ring-brand-400"
          :class="[rounded ? 'rounded-[30%]' : 'rounded-2xl', dragging ? 'cursor-grabbing' : 'cursor-grab']"
          :style="{ aspectRatio: String(aspect), maxWidth: maxWidth + 'px' }"
          @pointerdown="onPointerDown" @pointermove="onPointerMove" @pointerup="onPointerUp" @pointercancel="onPointerUp"
          @wheel.prevent="onWheel" @keydown="onFrameKey">
          <img v-if="src" ref="imgEl" :src="src" alt="" draggable="false"
            class="pointer-events-none absolute left-0 top-0 max-w-none"
            :style="{ width: shownW + 'px', height: shownH + 'px', transform: `translate(${pos.x}px, ${pos.y}px)`, visibility: ready ? 'visible' : 'hidden' }"
            @load="onImageLoad" @error="loadFailed = true" />
          <div class="pointer-events-none absolute inset-0 opacity-40"
            style="background-image: linear-gradient(to right, transparent 33.2%, rgba(255,255,255,.55) 33.3%, transparent 33.5%, transparent 66.4%, rgba(255,255,255,.55) 66.6%, transparent 66.8%), linear-gradient(to bottom, transparent 33.2%, rgba(255,255,255,.55) 33.3%, transparent 33.5%, transparent 66.4%, rgba(255,255,255,.55) 66.6%, transparent 66.8%)" />
        </div>
      </div>

      <p v-if="loadFailed" role="alert" class="mt-4 rounded-xl bg-rose-500/10 px-3 py-2 text-sm text-rose-300">
        That image could not be opened. Try a different file.
      </p>

      <div class="mt-5 flex items-center gap-3">
        <button type="button" aria-label="Zoom out" class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-white/15 text-slate-300 transition hover:bg-white/10" @click="setZoom(zoom / 1.2)">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M5 12h14" /></svg>
        </button>
        <input type="range" min="1" :max="MAX_ZOOM" step="0.01" :value="zoom" aria-label="Zoom"
          class="h-2 w-full cursor-pointer accent-brand-400" @input="setZoom(Number(($event.target as HTMLInputElement).value))" />
        <button type="button" aria-label="Zoom in" class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-white/15 text-slate-300 transition hover:bg-white/10" @click="setZoom(zoom * 1.2)">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14" /></svg>
        </button>
      </div>

      <div class="mt-6 flex items-center justify-between gap-3">
        <button type="button" class="text-sm text-slate-400 underline-offset-2 hover:text-white hover:underline" @click="center">Reset</button>
        <div class="flex gap-2">
          <button type="button" :disabled="busy" class="h-11 rounded-xl border border-white/15 px-5 text-sm font-medium text-slate-200 transition hover:bg-white/10 disabled:opacity-50" @click="emit('cancel')">Cancel</button>
          <button type="button" :disabled="busy || working || !ready || loadFailed" class="h-11 rounded-xl bg-cta px-6 text-sm font-semibold text-white shadow-glow-md transition hover:brightness-110 disabled:opacity-50" @click="save">
            {{ busy || working ? 'Saving…' : 'Save' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
