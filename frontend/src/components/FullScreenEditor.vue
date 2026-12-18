<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useFullScreenStore } from '@/stores/fullscreen'
import { uploadImage } from '@/api/images'
import { copyImage, downloadImage, shareImage, type Format } from '@/composables/imageActions'
import { useVoice } from '@/composables/useVoice'
import type { Shape } from '@/composables/maskStrokes'
import { MASK_SIDE, drawStrokes, maskDataUrl, type Stroke } from '@/composables/maskStrokes'

type Mode = 'hand' | 'markup' | 'comment' | 'erase' | 'crop' | 'resize' | 'adjust' | 'more' | 'blur'
interface Box { x: number; y: number; w: number; h: number } // fractions of the picture

const fs = useFullScreenStore()

const mode = ref<Mode>('hand')
const prompt = ref('')

// --- Picture ---
const src = ref('')
const natural = ref({ w: 0, h: 0 })
const imgEl = ref<HTMLImageElement | null>(null)

function onImageLoad() {
  const img = imgEl.value!
  natural.value = { w: img.naturalWidth, h: img.naturalHeight }
  width.value = img.naturalWidth
  height.value = img.naturalHeight
  if (mode.value === 'crop') resetCrop()
  nextTick(redraw)
}

// --- Zoom and pan ---
const stage = ref<HTMLElement | null>(null)
const stageSize = ref({ w: 0, h: 0 })
const zoom = ref<number | null>(null) // null = fit to screen
const offset = ref({ x: 0, y: 0 }) // of the picture's centre from the stage's centre
const MIN_ZOOM = 0.05
const MAX_ZOOM = 8

const fitScale = computed(() => {
  const { w, h } = natural.value
  if (!w || !stageSize.value.w) return 1
  return Math.max(MIN_ZOOM, Math.min((stageSize.value.w - 32) / w, (stageSize.value.h - 32) / h))
})
const scale = computed(() => zoom.value ?? fitScale.value)
const shown = computed(() => ({ w: natural.value.w * scale.value, h: natural.value.h * scale.value }))
const frameStyle = computed(() => ({
  width: `${shown.value.w}px`,
  height: `${shown.value.h}px`,
  left: `${(stageSize.value.w - shown.value.w) / 2 + offset.value.x}px`,
  top: `${(stageSize.value.h - shown.value.h) / 2 + offset.value.y}px`,
}))

function fit() {
  zoom.value = null
  offset.value = { x: 0, y: 0 }
}

// Some of the picture must always stay on screen.
function clampOffset(x: number, y: number) {
  const limit = (size: number, room: number) => Math.max(0, (size + room) / 2 - 80)
  const mx = limit(shown.value.w, stageSize.value.w)
  const my = limit(shown.value.h, stageSize.value.h)
  return { x: Math.min(mx, Math.max(-mx, x)), y: Math.min(my, Math.max(-my, y)) }
}

/** Zoom keeping the point (cx, cy), measured from the stage's centre, in place. */
function zoomTo(next: number, cx = 0, cy = 0) {
  const z = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, next))
  const k = z / scale.value
  const x = cx - (cx - offset.value.x) * k
  const y = cy - (cy - offset.value.y) * k
  zoom.value = z
  offset.value = clampOffset(x, y)
}

function onWheel(e: WheelEvent) {
  const box = stage.value!.getBoundingClientRect()
  zoomTo(
    scale.value * Math.exp(-e.deltaY * 0.0015),
    e.clientX - box.left - box.width / 2,
    e.clientY - box.top - box.height / 2,
  )
}

function onZoomMenu(e: Event) {
  const el = e.target as HTMLSelectElement
  if (el.value === 'fit') fit()
  else { zoomTo(Number(el.value)); offset.value = { x: 0, y: 0 } }
  el.blur()
}

// --- Pointer: pan, paint, box ---
const spaceHeld = ref(false)
const panning = ref(false)
const panMode = computed(() => spaceHeld.value || mode.value === 'hand' || ['resize', 'crop', 'adjust', 'more'].includes(mode.value))

type Drag =
  | { kind: 'pan'; x: number; y: number; base: { x: number; y: number } }
  | { kind: 'paint' }
  | { kind: 'box'; from: [number, number] }
  | { kind: 'crop'; handle: string; from: [number, number]; base: Box }
let drag: Drag | null = null

const frame = ref<HTMLElement | null>(null)

/** Pointer position as fractions of the picture, kept inside it. */
function at(e: PointerEvent): [number, number] {
  const r = frame.value!.getBoundingClientRect()
  const clamp = (v: number) => Math.min(1, Math.max(0, v))
  return [clamp((e.clientX - r.left) / r.width), clamp((e.clientY - r.top) / r.height)]
}

function onPointerDown(e: PointerEvent) {
  if (!natural.value.w || (e.button !== 0 && e.button !== 1)) return
  e.preventDefault()
  ;(document.activeElement as HTMLElement | null)?.blur()
  stage.value!.setPointerCapture(e.pointerId)
  const handle = (e.target as HTMLElement).dataset.handle
  if (e.button === 1 || spaceHeld.value) return startPan(e)
  if (mode.value === 'crop' && handle) {
    drag = { kind: 'crop', handle, from: at(e), base: { ...crop.value } }
  } else if (panMode.value || fs.busy) {
    startPan(e)
  } else if (mode.value === 'comment') {
    drag = { kind: 'box', from: at(e) }
    box.value = null
  } else {
    drag = { kind: 'paint' }
    // Brush size is in screen pixels, so it feels the same at every zoom.
    const size = Math.max(1, Math.round(brush.value * maskSize.value[0] / shown.value.w))
    const markup = mode.value === 'markup'
    if (markup && shape.value === 'text') {
      drag = null
      if (!label.value.trim()) { fs.error = 'Type the text first, then click where it goes.'; return }
      strokes.value = [...strokes.value, { size: Math.max(8, size / 2), colour: colour.value, shape: 'text', text: label.value.trim(), points: [maskPoint(e)] }]
      return
    }
    current = { size: markup ? Math.max(2, size / 4) : size, colour: markup ? colour.value : undefined,
      shape: markup ? shape.value : 'pen', points: [maskPoint(e)] }
    redraw()
  }
}

function startPan(e: PointerEvent) {
  drag = { kind: 'pan', x: e.clientX, y: e.clientY, base: { ...offset.value } }
  panning.value = true
}

function onPointerMove(e: PointerEvent) {
  if (!drag) return
  if (drag.kind === 'pan') {
    offset.value = clampOffset(drag.base.x + e.clientX - drag.x, drag.base.y + e.clientY - drag.y)
  } else if (drag.kind === 'paint') {
    if (current?.shape === 'pen') current.points.push(maskPoint(e))
    else if (current) current.points = [current.points[0], maskPoint(e)]
    redraw()
  } else if (drag.kind === 'box') {
    const [x, y] = at(e)
    const [fx, fy] = drag.from
    box.value = { x: Math.min(x, fx), y: Math.min(y, fy), w: Math.abs(x - fx), h: Math.abs(y - fy) }
  } else {
    moveCrop(drag, at(e))
  }
}

function onPointerUp() {
  if (drag?.kind === 'paint' && current) {
    strokes.value = [...strokes.value, current]
    current = null
    redraw()
  }
  if (drag?.kind === 'box' && box.value && (box.value.w < 0.01 || box.value.h < 0.01)) box.value = null
  drag = null
  panning.value = false
}

// --- Paint (markup and erase) ---
const canvas = ref<HTMLCanvasElement | null>(null)
const strokes = ref<Stroke[]>([])
const brush = ref(40)
const colours = ['#ff3b30', '#ffcc00', '#34c759', '#0a84ff', '#ffffff', '#000000']
const colour = ref(colours[0])
let current: Stroke | null = null
const shape = ref<Shape>('pen')
const shapes: { id: Shape; label: string }[] = [{ id: 'pen', label: 'Pen' }, { id: 'arrow', label: 'Arrow' }, { id: 'box', label: 'Box' }, { id: 'text', label: 'Text' }]
const label = ref('')

const maskSize = computed<[number, number]>(() => {
  const { w, h } = natural.value
  const s = MASK_SIDE / Math.max(w, h, 1)
  return [Math.max(1, Math.round(w * s)), Math.max(1, Math.round(h * s))]
})

function maskPoint(e: PointerEvent): [number, number] {
  const [x, y] = at(e)
  return [Math.round(x * maskSize.value[0]), Math.round(y * maskSize.value[1])]
}

function redraw() {
  const el = canvas.value
  if (!el) return
  const ctx = el.getContext('2d')!
  ctx.clearRect(0, 0, el.width, el.height)
  drawStrokes(ctx, current ? [...strokes.value, current] : strokes.value, '#ff00ff')
}

watch(strokes, redraw)

// --- Comment box ---
const box = ref<Box | null>(null)

function boxMask(b: Box): string {
  const [w, h] = maskSize.value
  const el = document.createElement('canvas')
  el.width = w
  el.height = h
  const ctx = el.getContext('2d')!
  ctx.fillStyle = '#000'
  ctx.fillRect(0, 0, w, h)
  ctx.fillStyle = '#fff'
  ctx.fillRect(b.x * w, b.y * h, b.w * w, b.h * h)
  return el.toDataURL('image/png')
}

const percent = (b: Box) => ({ left: `${b.x * 100}%`, top: `${b.y * 100}%`, width: `${b.w * 100}%`, height: `${b.h * 100}%` })

// --- Crop ---
const crop = ref<Box>({ x: 0, y: 0, w: 1, h: 1 })
const ratios = [
  { label: 'Free', value: 0 },
  { label: 'Original', value: -1 },
  { label: '1:1', value: 1 },
  { label: '4:3', value: 4 / 3 },
  { label: '3:4', value: 3 / 4 },
  { label: '16:9', value: 16 / 9 },
  { label: '9:16', value: 9 / 16 },
]
const ratio = ref(0)
const handles = computed(() => {
  const corners = ['nw', 'ne', 'sw', 'se']
  return ratio.value ? corners : [...corners, 'n', 's', 'e', 'w']
})
const handleStyle: Record<string, string> = {
  nw: 'left:0;top:0;cursor:nwse-resize', ne: 'left:100%;top:0;cursor:nesw-resize',
  sw: 'left:0;top:100%;cursor:nesw-resize', se: 'left:100%;top:100%;cursor:nwse-resize',
  n: 'left:50%;top:0;cursor:ns-resize', s: 'left:50%;top:100%;cursor:ns-resize',
  w: 'left:0;top:50%;cursor:ew-resize', e: 'left:100%;top:50%;cursor:ew-resize',
}

const cropPixels = computed(() => ({
  w: Math.max(1, Math.round(crop.value.w * natural.value.w)),
  h: Math.max(1, Math.round(crop.value.h * natural.value.h)),
}))

/** Width over height in fractions of the picture, 0 when free. */
function lockedShape() {
  const r = ratio.value === -1 ? natural.value.w / natural.value.h : ratio.value
  return r ? r * natural.value.h / natural.value.w : 0
}

function resetCrop() {
  const s = lockedShape()
  const w = !s ? 1 : Math.min(1, s)
  const h = !s ? 1 : Math.min(1, 1 / s)
  crop.value = { x: (1 - w) / 2, y: (1 - h) / 2, w, h }
}

function setRatio(value: number) {
  ratio.value = value
  resetCrop()
}

function moveCrop(d: Extract<Drag, { kind: 'crop' }>, [px, py]: [number, number]) {
  const b = d.base
  const dx = px - d.from[0]
  const dy = py - d.from[1]
  if (d.handle === 'move') {
    crop.value = {
      ...b,
      x: Math.min(1 - b.w, Math.max(0, b.x + dx)),
      y: Math.min(1 - b.h, Math.max(0, b.y + dy)),
    }
    return
  }
  const min = 0.03
  const west = d.handle.includes('w')
  const north = d.handle.includes('n')
  const shape = lockedShape()
  if (shape) {
    // The opposite corner stays where it is.
    const ax = west ? b.x + b.w : b.x
    const ay = north ? b.y + b.h : b.y
    const roomW = west ? ax : 1 - ax
    const roomH = north ? ay : 1 - ay
    const w = Math.min(Math.max(min, Math.abs(px - ax)), roomW, roomH * shape)
    const h = w / shape
    crop.value = { x: west ? ax - w : ax, y: north ? ay - h : ay, w, h }
    return
  }
  let left = b.x, top = b.y, right = b.x + b.w, bottom = b.y + b.h
  if (west) left = Math.min(right - min, Math.max(0, left + dx))
  if (d.handle.includes('e')) right = Math.max(left + min, Math.min(1, right + dx))
  if (north) top = Math.min(bottom - min, Math.max(0, top + dy))
  if (d.handle.includes('s')) bottom = Math.max(top + min, Math.min(1, bottom + dy))
  crop.value = { x: left, y: top, w: right - left, h: bottom - top }
}

// --- Resize ---
const width = ref(0)
const height = ref(0)
const keepShape = ref(true)

function onSide(side: 'w' | 'h') {
  if (!keepShape.value) return
  const r = natural.value.w / natural.value.h
  if (side === 'w' && width.value) height.value = Math.max(1, Math.round(width.value / r))
  if (side === 'h' && height.value) width.value = Math.max(1, Math.round(height.value * r))
}

const validSize = computed(() => [width.value, height.value].every((v) => Number.isInteger(v) && v >= 1 && v <= 8192))

// --- Adjust ---
const canFilter = typeof CanvasRenderingContext2D !== 'undefined' && 'filter' in CanvasRenderingContext2D.prototype
const neutral = { brightness: 100, contrast: 100, saturation: 100, warmth: 0, blur: 0 }
const adjust = ref({ ...neutral })
const sliders = [
  { key: 'brightness', label: 'Brightness', min: 40, max: 160 },
  { key: 'contrast', label: 'Contrast', min: 40, max: 160 },
  { key: 'saturation', label: 'Saturation', min: 0, max: 200 },
  { key: 'warmth', label: 'Warmth', min: 0, max: 100 },
  { key: 'blur', label: 'Blur', min: 0, max: 20 },
] as const
const presets = [
  { label: 'Vivid', values: { contrast: 112, saturation: 140 } },
  { label: 'Soft', values: { brightness: 108, contrast: 90 } },
  { label: 'Warm', values: { warmth: 40, saturation: 110 } },
  { label: 'Mono', values: { saturation: 0, contrast: 110 } },
  { label: 'Vintage', values: { warmth: 65, contrast: 92, saturation: 80 } },
]
/** Blur is in pixels, so it is scaled from the size on screen to the real picture. */
function filterFor(pixelScale: number) {
  const a = adjust.value
  return `brightness(${a.brightness}%) contrast(${a.contrast}%) saturate(${a.saturation}%) sepia(${a.warmth}%) blur(${a.blur * pixelScale}px)`
}
const changed = computed(() => Object.entries(neutral).some(([k, v]) => adjust.value[k as keyof typeof neutral] !== v))

async function applyAdjust() {
  const { w, h } = natural.value
  const el = document.createElement('canvas')
  el.width = w
  el.height = h
  const ctx = el.getContext('2d')!
  ctx.filter = filterFor(Math.max(w, h) / 1000)
  ctx.drawImage(imgEl.value!, 0, 0)
  if (await fs.addEdited(await toWebp(el), 'Adjusted')) done()
}

// --- Blur by hand ---
const blurKind = ref<'blur' | 'pixelate'>('blur')

async function applyBlur() {
  const { w, h } = natural.value
  const make = () => {
    const el = document.createElement('canvas')
    el.width = w
    el.height = h
    return el
  }
  const base = make()
  const bctx = base.getContext('2d')!
  bctx.drawImage(imgEl.value!, 0, 0)

  // The softened copy of the whole picture, cut down to the painted area.
  const soft = make()
  const sctx = soft.getContext('2d')!
  if (blurKind.value === 'pixelate') {
    const tiny = document.createElement('canvas')
    const block = Math.max(12, Math.round(Math.max(w, h) / 40))
    tiny.width = Math.max(1, Math.round(w / block))
    tiny.height = Math.max(1, Math.round(h / block))
    tiny.getContext('2d')!.drawImage(imgEl.value!, 0, 0, tiny.width, tiny.height)
    sctx.imageSmoothingEnabled = false
    sctx.drawImage(tiny, 0, 0, w, h)
  } else {
    sctx.filter = `blur(${Math.max(w, h) / 45}px)`
    sctx.drawImage(imgEl.value!, 0, 0)
  }
  const cut = make().getContext('2d')!
  cut.scale(w / maskSize.value[0], h / maskSize.value[1])
  drawStrokes(cut, strokes.value, '#000')
  cut.setTransform(1, 0, 0, 1, 0, 0)
  cut.globalCompositeOperation = 'source-in'
  cut.drawImage(soft, 0, 0)
  bctx.drawImage(cut.canvas, 0, 0)
  if (await fs.addEdited(await toWebp(base), 'Blurred')) done()
}

async function censorPrivate() {
  mode.value = 'hand'
  clearSelection()
  await fs.runJob('censor', { mode: blurKind.value }, 'Private areas blurred')
}

// --- Rotate and flip ---
async function turn(kind: 'left' | 'right' | 'flip') {
  const { w, h } = natural.value
  const el = document.createElement('canvas')
  const sideways = kind !== 'flip'
  el.width = sideways ? h : w
  el.height = sideways ? w : h
  const ctx = el.getContext('2d')!
  ctx.translate(el.width / 2, el.height / 2)
  if (kind === 'flip') ctx.scale(-1, 1)
  else ctx.rotate(kind === 'left' ? -Math.PI / 2 : Math.PI / 2)
  ctx.drawImage(imgEl.value!, -w / 2, -h / 2)
  await fs.addEdited(await toWebp(el), kind === 'flip' ? 'Flipped' : 'Rotated')
}

// --- Compare with the first picture ---
const comparing = ref(false)
const split = ref(50)
const beforeSrc = ref('')

// The picture this one was made from, or else the one before it.
const before = computed(() => {
  const i = fs.versions.findIndex((v) => v.key === fs.activeKey)
  return fs.versions.find((v) => v.key === fs.active?.from) ?? fs.versions[i - 1] ?? null
})

async function toggleCompare() {
  comparing.value = !comparing.value
  if (!comparing.value) return
  mode.value = 'hand'
  clearSelection()
  try {
    beforeSrc.value = await fs.load(before.value!)
  } catch {
    comparing.value = false
    fs.error = 'The earlier picture could not be opened.'
  }
}

// --- Analyse ---
const analysis = ref<{ title: string; lines: string[] } | null>(null)
const boxes = ref<{ label: string; box: Box }[]>([])

async function runAnalysis(type: 'detect_objects' | 'detect_ai' | 'detect_nsfw', title: string) {
  analysis.value = null
  boxes.value = []
  const meta = await fs.analyse(type, title)
  if (!meta) return
  let lines: string[]
  if (type === 'detect_objects') {
    const found: any[] = meta.objects ?? []
    boxes.value = found.map((o) => ({
      label: `${o.label} ${Math.round(o.confidence * 100)}%`,
      box: { x: o.bbox[0] / meta.image_width, y: o.bbox[1] / meta.image_height, w: (o.bbox[2] - o.bbox[0]) / meta.image_width, h: (o.bbox[3] - o.bbox[1]) / meta.image_height },
    }))
    lines = found.length ? boxes.value.map((b) => b.label) : ['No objects found.']
  } else if (type === 'detect_ai' && meta.ai_probability !== undefined) {
    const pct = meta.ai_probability * 100
    lines = [pct > 50 ? 'Appears AI-generated' : 'Appears real', `AI probability ${pct.toFixed(1)}%`]
  } else {
    lines = Object.entries(meta)
      .filter(([k, v]) => !['model', 'version', 'elapsed_ms'].includes(k) && typeof v !== 'object')
      .map(([k, v]) => `${k.replace(/_/g, ' ')}: ${v}`)
  }
  analysis.value = { title, lines }
}

async function dehaze() {
  if (await fs.runJob('dehaze', { size: 'B', dataset: 'OTS' }, 'Dehazed')) done()
}

// --- Reference picture and voice for the prompt ---
const reference = ref<{ id: string; url: string } | null>(null)
const attaching = ref(false)
const voice = useVoice((said) => { prompt.value = `${prompt.value} ${said}`.trim() })

async function attach(e: Event) {
  const el = e.target as HTMLInputElement
  const file = el.files?.[0]
  el.value = ''
  if (!file) return
  attaching.value = true
  try {
    const record = await uploadImage(file)
    reference.value = { id: record.id, url: record.thumb_url || record.original_url! }
  } catch (err: any) {
    fs.error = err?.response?.data?.error ?? "Couldn't upload that picture"
  } finally {
    attaching.value = false
  }
}

// --- Actions ---
function clearSelection() {
  strokes.value = []
  current = null
  box.value = null
}

function setMode(next: Mode) {
  comparing.value = false
  analysis.value = null
  boxes.value = []
  adjust.value = { ...neutral }
  mode.value = mode.value === next ? 'hand' : next
  clearSelection()
  fs.error = null
  if (mode.value === 'crop') { ratio.value = 0; resetCrop(); fit() }
  if (mode.value === 'resize') { width.value = natural.value.w; height.value = natural.value.h }
}

function done() {
  mode.value = 'hand'
  prompt.value = ''
  reference.value = null
  adjust.value = { ...neutral }
  clearSelection()
}

/** Draw part of the picture, with any markup, into a new file. */
function render(area: Box, markup: Stroke[]): Promise<Blob> {
  const { w, h } = natural.value
  const el = document.createElement('canvas')
  el.width = Math.max(1, Math.round(area.w * w))
  el.height = Math.max(1, Math.round(area.h * h))
  const ctx = el.getContext('2d')!
  ctx.translate(-Math.round(area.x * w), -Math.round(area.y * h))
  ctx.drawImage(imgEl.value!, 0, 0)
  ctx.scale(w / maskSize.value[0], h / maskSize.value[1])
  drawStrokes(ctx, markup, '#ff00ff')
  return toWebp(el)
}

// PNG, not WebP: lossy re-encoding on every edit slowly shifts colours.
function toWebp(el: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) =>
    el.toBlob((b) => (b ? resolve(b) : reject(new Error('no blob'))), 'image/png'))
}

async function applyCrop() {
  if (await fs.addEdited(await render(crop.value, []), 'Cropped')) done()
}

async function applyMarkup() {
  if (await fs.addEdited(await render({ x: 0, y: 0, w: 1, h: 1 }, strokes.value), 'Markup')) done()
}

async function removeBackground() {
  mode.value = 'hand'
  clearSelection()
  await fs.runJob('remove_bg', {}, 'Background removed')
}

async function applyResize() {
  if (!validSize.value) return
  if (await fs.runJob('resize', { width: width.value, height: height.value }, 'Resized')) done()
}

const showPrompt = computed(() => ['hand', 'comment', 'erase'].includes(mode.value))
const placeholder = computed(() => {
  if (mode.value === 'comment') return box.value ? 'What should change here?' : 'Drag a box on the image, then describe the change'
  if (mode.value === 'erase') return 'Leave empty to erase, or say what goes there'
  return 'Describe edits'
})
const canSend = computed(() => {
  if (!natural.value.w || fs.busy) return false
  if (mode.value === 'erase') return strokes.value.length > 0
  const hasText = !!prompt.value.trim()
  return mode.value === 'comment' ? !!box.value && hasText : hasText
})

async function send() {
  if (!canSend.value) return
  const text = prompt.value.trim()
  let ok: boolean
  if (mode.value === 'erase') {
    ok = await fs.runJob('inpaint', { mask: maskDataUrl(strokes.value, ...maskSize.value), prompt: text }, text ? 'Replaced' : 'Erased')
  } else if (mode.value === 'comment') {
    ok = await fs.runJob('inpaint', { mask: boxMask(box.value!), prompt: text }, 'Edited area')
  } else {
    ok = await fs.runJob('img2img', { prompt: text, ...(reference.value ? { reference_image_ids: [reference.value.id] } : {}) }, 'Edited')
  }
  if (ok) done()
}

const formats: Format[] = ['png', 'jpeg', 'webp']
const saveMenu = ref(false)

function download(format: Format) {
  saveMenu.value = false
  if (src.value) downloadImage(src.value, `pixora_${fs.active!.label.toLowerCase().replace(/\s+/g, '-')}`, format)
}

function step(by: number) {
  const i = fs.versions.findIndex((v) => v.key === fs.activeKey)
  const next = fs.versions[i + by]
  if (next) fs.show(next.key)
}

// --- Load the picture that is selected ---
watch(() => fs.activeKey, async () => {
  const v = fs.active
  src.value = ''
  natural.value = { w: 0, h: 0 }
  clearSelection()
  comparing.value = false
  analysis.value = null
  boxes.value = []
  adjust.value = { ...neutral }
  fit()
  if (!v) return
  try {
    const url = await fs.load(v)
    if (fs.activeKey === v.key) src.value = url
  } catch {
    fs.error = 'That image could not be opened.'
  }
}, { immediate: true })

// --- Keyboard ---
const typing = (e: KeyboardEvent) => ['INPUT', 'TEXTAREA', 'SELECT'].includes((e.target as HTMLElement).tagName)

function onKeyDown(e: KeyboardEvent) {
  if (e.key === 'Escape') {
    if (mode.value !== 'hand') setMode('hand')
    else fs.close()
    return
  }
  if (typing(e)) return
  if ((e.ctrlKey || e.metaKey) && e.key === 'z') {
    e.preventDefault()
    strokes.value = strokes.value.slice(0, -1)
  } else if (e.ctrlKey || e.metaKey) return
  else if (e.key === ' ') {
    e.preventDefault()
    spaceHeld.value = true
  } else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') step(-1)
  else if (e.key === 'ArrowRight' || e.key === 'ArrowDown') step(1)
  else if (e.key === 'h') setMode('hand')
  else if (e.key === '+' || e.key === '=') zoomTo(scale.value * 1.25)
  else if (e.key === '-') zoomTo(scale.value / 1.25)
  else if (e.key === '0') fit()
}

function onKeyUp(e: KeyboardEvent) {
  if (e.key === ' ') spaceHeld.value = false
}

let observer: ResizeObserver | null = null
let overflow = ''

onMounted(() => {
  window.addEventListener('keydown', onKeyDown)
  window.addEventListener('keyup', onKeyUp)
  overflow = document.body.style.overflow
  document.body.style.overflow = 'hidden'
  observer = new ResizeObserver(([entry]) => {
    stageSize.value = { w: entry.contentRect.width, h: entry.contentRect.height }
  })
  observer.observe(stage.value!)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeyDown)
  window.removeEventListener('keyup', onKeyUp)
  document.body.style.overflow = overflow
  observer?.disconnect()
})

const tools: { id: Mode | 'remove_bg'; label: string; icon: string }[] = [
  { id: 'hand', label: 'Hand', icon: 'M18 11V6a2 2 0 0 0-4 0M14 10V4a2 2 0 0 0-4 0v2M10 10.5V6a2 2 0 0 0-4 0v8M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15' },
  { id: 'markup', label: 'Markup', icon: 'M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z' },
  { id: 'comment', label: 'Comment', icon: 'M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z' },
  { id: 'remove_bg', label: 'Remove BG', icon: 'M3 3h18v18H3zM3 15l12-12M9 21L21 9' },
  { id: 'blur', label: 'Blur', icon: 'M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z' },
  { id: 'erase', label: 'Erase', icon: 'M7 21h14M5 13l8-8a2 2 0 0 1 3 0l3 3a2 2 0 0 1 0 3l-9 9H8l-3-3a2 2 0 0 1 0-4zM9 9l6 6' },
  { id: 'crop', label: 'Crop', icon: 'M6 2v14a2 2 0 0 0 2 2h14M18 22V8a2 2 0 0 0-2-2H2' },
  { id: 'resize', label: 'Resize', icon: 'M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7' },
  { id: 'adjust', label: 'Adjust', icon: 'M4 6h10M18 6h2M4 12h2M10 12h10M4 18h12M20 18h0M16 4v4M8 10v4M18 16v4' },
  { id: 'more', label: 'More', icon: 'M5 12h.01M12 12h.01M19 12h.01' },
]

const round = 'grid h-10 w-10 shrink-0 place-items-center rounded-full border border-white/10 bg-surface-900 text-slate-200 transition hover:bg-white/10'
const apply = 'h-9 rounded-full bg-cta px-5 text-sm font-semibold text-white transition hover:brightness-110 disabled:opacity-40'
const plain = 'h-9 rounded-full px-3 text-sm text-slate-300 transition hover:bg-white/10 disabled:opacity-40'
</script>

<template>
  <div role="dialog" aria-modal="true" aria-label="Full screen editor" class="fixed inset-0 z-50 flex flex-col bg-surface-950">
    <!-- Top bar -->
    <header class="flex items-center justify-end gap-2 px-3 py-3">
      <span class="mr-auto text-sm font-medium text-slate-300">{{ fs.active?.label }}
        <span v-if="natural.w" class="ml-2 text-xs text-slate-500">{{ natural.w }} × {{ natural.h }}</span>
      </span>
      <button v-if="before" type="button" :aria-pressed="comparing" :disabled="!src"
        class="h-10 rounded-full border border-white/10 px-4 text-sm transition" :class="comparing ? 'bg-cta text-white' : 'bg-surface-900 text-slate-200 hover:bg-white/10'" @click="toggleCompare">Compare</button>
      <button type="button" aria-label="Zoom out" :class="round" @click="zoomTo(scale / 1.25)">−</button>
      <select aria-label="Zoom" :value="'now'" @change="onZoomMenu"
        class="h-10 rounded-full border border-white/10 bg-surface-900 px-3 text-sm text-slate-200 outline-none">
        <option value="now" hidden>{{ zoom === null ? 'Fit' : Math.round(scale * 100) + '%' }}</option>
        <option value="fit">Fit</option>
        <option value="0.5">50%</option>
        <option value="1">100%</option>
        <option value="2">200%</option>
      </select>
      <button type="button" aria-label="Zoom in" :class="round" @click="zoomTo(scale * 1.25)">+</button>
      <button type="button" aria-label="Copy image" title="Copy image" :class="round" :disabled="!src" @click="copyImage(src)">⧉</button>
      <button type="button" aria-label="Share" title="Share" :class="round" :disabled="!src" @click="shareImage(src)">↗</button>
      <div class="relative">
        <button type="button" aria-label="Download" title="Download" :class="round" :disabled="!src" :aria-expanded="saveMenu" @click="saveMenu = !saveMenu">
          <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3" /></svg>
        </button>
        <div v-if="saveMenu" class="absolute right-0 top-full z-20 mt-2 w-32 rounded-2xl border border-white/10 bg-surface-900 p-1.5 shadow-2xl">
          <button v-for="f in formats" :key="f" type="button" class="block w-full rounded-xl px-3 py-2 text-left text-sm uppercase text-slate-200 hover:bg-white/10" @click="download(f)">{{ f === 'jpeg' ? 'jpg' : f }}</button>
        </div>
      </div>
      <button type="button" aria-label="Close" title="Close and keep this image" :class="round" @click="fs.close()">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18" /></svg>
      </button>
    </header>

    <div class="flex min-h-0 flex-1">
      <!-- Original and results -->
      <nav aria-label="Original and results" class="flex w-[76px] shrink-0 flex-col items-center gap-3 overflow-y-auto py-2">
        <button v-for="v in fs.versions" :key="v.key" type="button" :title="v.label" :aria-label="v.label"
          :aria-pressed="v.key === fs.activeKey" @click="fs.show(v.key)"
          class="h-14 w-14 shrink-0 rounded-xl p-[2px] transition"
          :class="v.key === fs.activeKey ? 'bg-cta shadow-glow-sm' : 'bg-white/10 opacity-60 hover:opacity-100'">
          <img :src="v.url" alt="" class="h-full w-full rounded-[10px] object-cover" />
        </button>
      </nav>

      <!-- Picture -->
      <div ref="stage" class="relative min-w-0 flex-1 touch-none select-none overflow-hidden"
        :class="panning ? 'cursor-grabbing' : panMode ? 'cursor-grab' : 'cursor-crosshair'"
        @pointerdown="onPointerDown" @pointermove="onPointerMove" @pointerup="onPointerUp" @pointercancel="onPointerUp"
        @wheel.prevent="onWheel">
        <div ref="frame" class="absolute" :style="frameStyle" :class="natural.w ? '' : 'invisible'">
          <img v-if="src" ref="imgEl" :src="src" alt="" draggable="false" class="block h-full w-full max-w-none" @load="onImageLoad"
            :style="mode === 'adjust' ? { filter: filterFor(Math.max(shown.w, shown.h) / 1000) } : {}" />
          <div v-if="comparing && beforeSrc" class="pointer-events-none absolute inset-0">
            <img :src="beforeSrc" alt="Before" class="absolute inset-0 h-full w-full bg-surface-950 object-contain" :style="{ clipPath: `inset(0 ${100 - split}% 0 0)` }" />
            <div class="absolute inset-y-0 w-0.5 bg-white shadow" :style="{ left: split + '%' }"></div>
          </div>
          <div v-for="(b, i) in boxes" :key="i" class="pointer-events-none absolute border-2 border-cyan-400" :style="percent(b.box)">
            <span class="absolute left-0 top-0 whitespace-nowrap bg-cyan-400 px-1 text-[11px] font-semibold text-black">{{ b.label }}</span>
          </div>
          <canvas v-show="mode === 'markup' || mode === 'erase' || mode === 'blur'" ref="canvas" :width="maskSize[0]" :height="maskSize[1]"
            class="absolute inset-0 h-full w-full" :class="mode === 'erase' || mode === 'blur' ? 'opacity-50' : ''" />
          <div v-if="mode === 'comment' && box" class="pointer-events-none absolute border-2 border-brand-400 bg-brand-500/20" :style="percent(box)" />
          <div v-if="mode === 'crop'" class="absolute inset-0 overflow-hidden">
            <div data-handle="move" class="absolute cursor-move border border-white shadow-[0_0_0_9999px_rgba(12,8,32,0.7)]" :style="percent(crop)" />
          </div>
          <div v-if="mode === 'crop'" class="pointer-events-none absolute" :style="percent(crop)">
            <span v-for="h in handles" :key="h" :data-handle="h" :style="handleStyle[h]"
              class="pointer-events-auto absolute h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-brand-500 bg-white" />
          </div>
        </div>

        <div v-if="analysis" class="absolute right-3 top-3 w-56 rounded-2xl border border-white/10 bg-surface-900/95 p-4 shadow-2xl" @pointerdown.stop>
          <div class="flex items-center justify-between">
            <h3 class="text-sm font-semibold text-white">{{ analysis.title }}</h3>
            <button type="button" aria-label="Close results" class="text-slate-400 hover:text-white" @click="analysis = null; boxes = []">×</button>
          </div>
          <p v-for="(line, i) in analysis.lines" :key="i" class="mt-1 text-sm text-slate-300">{{ line }}</p>
        </div>
        <div v-if="!src && !fs.error" class="absolute inset-0 grid place-items-center text-sm text-slate-500">Loading…</div>
        <div v-if="fs.busy" class="pointer-events-none absolute inset-0 flex flex-col items-center justify-center gap-3 bg-surface-950/50">
          <span class="h-8 w-8 animate-spin rounded-full border-4 border-white/20 border-t-brand-400"></span>
          <span class="text-sm font-medium text-white">Working…</span>
        </div>
      </div>
      <div class="hidden w-[76px] shrink-0 sm:block"></div>
    </div>

    <!-- Bottom bar -->
    <footer class="flex flex-col items-center gap-2 px-3 pb-4 pt-2">
      <label v-if="comparing" class="flex items-center gap-3 text-xs text-slate-400">Before
        <input v-model.number="split" type="range" min="0" max="100" aria-label="Compare position" class="w-64 accent-brand-500" />After
      </label>
      <p v-if="fs.error" role="alert" class="rounded-xl bg-rose-500/10 px-3 py-1.5 text-sm text-rose-300">{{ fs.error }}</p>
      <button v-if="fs.busy" type="button" :class="plain" @click="fs.cancel()">Cancel</button>

      <div v-else-if="mode !== 'hand'" class="flex max-w-full flex-wrap items-center justify-center gap-2 rounded-3xl border border-white/10 bg-surface-900 px-3 py-2">
        <template v-if="mode === 'markup' || mode === 'erase'">
          <template v-if="mode === 'markup'">
            <button v-for="c in colours" :key="c" type="button" :aria-label="'Colour ' + c" :aria-pressed="colour === c"
              class="h-6 w-6 rounded-full border border-white/30" :class="colour === c ? 'ring-2 ring-brand-400 ring-offset-2 ring-offset-surface-900' : ''"
              :style="{ background: c }" @click="colour = c" />
          </template>
          <label class="flex items-center gap-2 text-xs text-slate-400">Brush
            <input v-model.number="brush" type="range" min="4" max="120" class="w-28 accent-brand-500" /></label>
          <button type="button" :class="plain" :disabled="!strokes.length" @click="strokes = strokes.slice(0, -1)">Undo</button>
          <button type="button" :class="plain" :disabled="!strokes.length" @click="strokes = []">Clear</button>
          <template v-if="mode === 'markup'">
            <button v-for="s in shapes" :key="s.id" type="button" :aria-pressed="shape === s.id" :class="[plain, shape === s.id ? 'bg-white/15 text-white' : '']" @click="shape = s.id">{{ s.label }}</button>
            <input v-if="shape === 'text'" v-model="label" maxlength="80" placeholder="Type, then click the image" aria-label="Text to place" class="h-9 w-52 rounded-lg border border-white/10 bg-surface-950 px-2 text-sm text-slate-100 outline-none focus:border-brand-400" />
          </template>
          <button v-if="mode === 'markup'" type="button" :class="apply" :disabled="!strokes.length" @click="applyMarkup">Apply</button>
          <button v-else type="button" :class="apply" :disabled="!canSend" @click="send">{{ prompt.trim() ? 'Replace' : 'Erase' }}</button>
        </template>
        <template v-else-if="mode === 'blur'">
          <span class="text-sm text-slate-400">Paint over what to hide.</span>
          <button v-for="k in (['blur', 'pixelate'] as const)" :key="k" type="button" :aria-pressed="blurKind === k" :class="[plain, blurKind === k ? 'bg-white/15 text-white' : '']" @click="blurKind = k">{{ k === 'blur' ? 'Soft blur' : 'Pixelate' }}</button>
          <label class="flex items-center gap-2 text-xs text-slate-400">Brush
            <input v-model.number="brush" type="range" min="4" max="120" class="w-28 accent-brand-500" /></label>
          <button type="button" :class="plain" :disabled="!strokes.length" @click="strokes = strokes.slice(0, -1)">Undo</button>
          <button type="button" :class="apply" :disabled="!strokes.length" @click="applyBlur">Apply</button>
        </template>
        <template v-else-if="mode === 'comment'">
          <span class="text-sm text-slate-400">{{ box ? 'Describe the change below.' : 'Drag a box over the part to change.' }}</span>
        </template>
        <template v-else-if="mode === 'crop'">
          <button v-for="r in ratios" :key="r.label" type="button" :aria-pressed="ratio === r.value"
            :class="[plain, ratio === r.value ? 'bg-white/15 text-white' : '']" @click="setRatio(r.value)">{{ r.label }}</button>
          <span class="px-1 text-xs text-slate-400">{{ cropPixels.w }} × {{ cropPixels.h }}</span>
          <button type="button" :class="apply" :disabled="!natural.w" @click="applyCrop">Apply crop</button>
          <button type="button" :class="plain" title="Rotate left" @click="turn('left')">⟲ Rotate</button>
          <button type="button" :class="plain" title="Rotate right" @click="turn('right')">⟳ Rotate</button>
          <button type="button" :class="plain" @click="turn('flip')">⇋ Flip</button>
        </template>
        <template v-else-if="mode === 'adjust'">
          <template v-if="canFilter">
            <button v-for="x in presets" :key="x.label" type="button" :class="plain" @click="adjust = { ...neutral, ...x.values }">{{ x.label }}</button>
            <label v-for="s in sliders" :key="s.key" class="flex items-center gap-1.5 text-xs text-slate-400">{{ s.label }}
              <input v-model.number="adjust[s.key]" type="range" :min="s.min" :max="s.max" class="w-24 accent-brand-500" /></label>
            <button type="button" :class="plain" :disabled="!changed" @click="adjust = { ...neutral }">Reset</button>
            <button type="button" :class="apply" :disabled="!changed" @click="applyAdjust">Apply</button>
          </template>
          <span v-else class="text-sm text-slate-400">This browser can't apply adjustments. Try Chrome, Edge or Firefox.</span>
        </template>
        <template v-else-if="mode === 'more'">
          <button type="button" :class="plain" title="Finds exposed private areas and blurs them" @click="censorPrivate">Blur private areas</button>
          <button type="button" :class="plain" @click="dehaze">Dehaze</button>
          <button type="button" :class="plain" @click="runAnalysis('detect_objects', 'Find objects')">Find objects</button>
          <button type="button" :class="plain" @click="runAnalysis('detect_ai', 'AI-made check')">AI-made check</button>
          <button type="button" :class="plain" @click="runAnalysis('detect_nsfw', 'Safety check')">Safety check</button>
        </template>
        <template v-else>
          <label class="flex items-center gap-2 text-sm text-slate-400">W
            <input v-model.number="width" type="number" min="1" max="8192" @input="onSide('w')" class="h-9 w-24 rounded-lg border border-white/10 bg-surface-950 px-2 text-slate-100 outline-none focus:border-brand-400" /></label>
          <label class="flex items-center gap-2 text-sm text-slate-400">H
            <input v-model.number="height" type="number" min="1" max="8192" @input="onSide('h')" class="h-9 w-24 rounded-lg border border-white/10 bg-surface-950 px-2 text-slate-100 outline-none focus:border-brand-400" /></label>
          <label class="flex items-center gap-1.5 text-xs text-slate-400"><input v-model="keepShape" type="checkbox" class="accent-brand-500" />Keep shape</label>
          <button type="button" :class="apply" :disabled="!natural.w || !validSize" @click="applyResize">Resize</button>
        </template>
        <button type="button" :class="plain" @click="setMode('hand')">Cancel</button>
      </div>

      <div class="flex max-w-full gap-1 overflow-x-auto rounded-2xl border border-white/10 bg-surface-900 p-1">
        <button v-for="t in tools" :key="t.id" type="button" :disabled="!!fs.busy || !natural.w"
          :aria-pressed="mode === t.id"
          class="flex shrink-0 items-center gap-2 rounded-xl px-3 py-2 text-sm transition disabled:opacity-40"
          :class="mode === t.id ? 'bg-white/15 text-white' : 'text-slate-300 hover:bg-white/10'"
          @click="t.id === 'remove_bg' ? removeBackground() : t.id === 'hand' ? (mode !== 'hand' && setMode('hand')) : setMode(t.id)">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="t.icon" /></svg>
          {{ t.label }}
        </button>
      </div>

      <form v-if="showPrompt" class="flex w-full max-w-3xl items-center gap-2 rounded-full border border-white/10 bg-surface-900 py-2 pl-2 pr-2" @submit.prevent="send">
        <label v-if="mode === 'hand'" title="Add a reference picture" class="grid h-9 w-9 shrink-0 cursor-pointer place-items-center rounded-full text-xl text-slate-300 hover:bg-white/10">
          <span aria-hidden="true">{{ attaching ? '…' : '+' }}</span>
          <input type="file" accept="image/png,image/jpeg,image/webp" class="sr-only" aria-label="Add a reference picture" @change="attach" />
        </label>
        <span v-else class="w-3"></span>
        <button v-if="reference && mode === 'hand'" type="button" title="Remove reference" class="shrink-0" @click="reference = null">
          <img :src="reference.url" alt="Reference" class="h-9 w-9 rounded-lg object-cover ring-1 ring-brand-400" />
        </button>
        <input v-model="prompt" type="text" maxlength="500" :placeholder="placeholder" aria-label="Describe edits"
          class="min-w-0 flex-1 bg-transparent text-sm text-slate-100 outline-none placeholder:text-slate-500" />
        <button v-if="voice.supported" type="button" aria-label="Speak" class="grid h-9 w-9 shrink-0 place-items-center rounded-full text-slate-300 hover:bg-white/10" :class="voice.listening.value ? 'animate-pulse bg-rose-500/30' : ''" @click="voice.toggle">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5 11a7 7 0 0 0 14 0M12 18v3" /></svg>
        </button>
        <button type="submit" aria-label="Send" :disabled="!canSend" class="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-cta text-white disabled:opacity-40">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5 12l7-7 7 7" /></svg>
        </button>
      </form>
    </footer>
  </div>
</template>
