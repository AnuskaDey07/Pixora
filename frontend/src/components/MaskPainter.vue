<script setup lang="ts">
import { ref, watch } from 'vue'
import { useEditorStore } from '@/stores/editor'
import { MASK_SIDE, drawStrokes, type Stroke } from '@/composables/maskStrokes'

defineProps<{ src: string }>()

const editor = useEditorStore()
const canvas = ref<HTMLCanvasElement | null>(null)
let current: Stroke | null = null

function redraw() {
  const el = canvas.value
  if (!el) return
  const ctx = el.getContext('2d')!
  ctx.clearRect(0, 0, el.width, el.height)
  drawStrokes(ctx, current ? [...editor.strokes, current] : editor.strokes, '#ff00ff')
}

// The canvas takes the picture's shape, so the mask lines up whatever the screen size.
function onLoad(e: Event) {
  const img = e.target as HTMLImageElement
  const el = canvas.value!
  const scale = MASK_SIDE / Math.max(img.naturalWidth, img.naturalHeight)
  el.width = Math.round(img.naturalWidth * scale)
  el.height = Math.round(img.naturalHeight * scale)
  editor.maskSize = [el.width, el.height]
  redraw()
}

function point(e: PointerEvent): [number, number] {
  const el = canvas.value!
  const box = el.getBoundingClientRect()
  return [
    Math.round((e.clientX - box.left) * el.width / box.width),
    Math.round((e.clientY - box.top) * el.height / box.height),
  ]
}

function start(e: PointerEvent) {
  if (e.button !== 0 || editor.currentState.busy) return
  const el = canvas.value!
  el.setPointerCapture(e.pointerId)
  // Brush size is in screen pixels, so it feels the same on every picture.
  const size = Math.round(editor.brushSize * el.width / el.getBoundingClientRect().width)
  current = { size, points: [point(e)] }
  redraw()
}

function move(e: PointerEvent) {
  if (!current) return
  current.points.push(point(e))
  redraw()
}

function end() {
  if (!current) return
  const done = current
  current = null
  editor.setStrokes([...editor.strokes, done])
}

watch(() => editor.strokes, redraw)
</script>

<template>
  <div class="relative inline-block max-w-full">
    <img :src="src" class="block max-h-[700px] max-w-full select-none rounded-xl" draggable="false" @load="onLoad" />
    <canvas ref="canvas" aria-label="Paint the area to change"
      class="absolute inset-0 h-full w-full cursor-crosshair touch-none rounded-xl opacity-50"
      @pointerdown="start" @pointermove="move" @pointerup="end" @pointercancel="end" />
  </div>
</template>
