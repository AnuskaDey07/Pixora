<script setup lang="ts">
import type { ImageRecord } from '@/api/images'

defineProps<{ image: ImageRecord }>()
defineEmits<{ (e: 'delete', id: string): void }>()
</script>

<template>
  <article class="group overflow-hidden rounded-2xl border border-slate-800 bg-slate-900 transition hover:border-brand-500/60 hover:shadow-glow-sm">
    <div class="relative aspect-square overflow-hidden bg-slate-950">
      <img
        v-if="image.thumb_url"
        :src="image.thumb_url"
        :alt="image.filename ?? 'image'"
        class="h-full w-full object-cover transition duration-300 group-hover:scale-105"
        loading="lazy"
      />
      <div v-else class="flex h-full items-center justify-center text-sm text-slate-500">no thumbnail</div>
      <button
        @click="$emit('delete', image.id)"
        aria-label="Delete image"
        class="absolute right-2 top-2 rounded-lg bg-black/60 px-3 py-2 text-xs text-white opacity-100 backdrop-blur hover:bg-rose-600 lg:opacity-0 lg:group-hover:opacity-100 lg:focus:opacity-100"
      >Delete</button>
    </div>

    <div class="space-y-3 p-3">
      <div>
        <div class="truncate text-sm font-semibold">{{ image.filename ?? 'untitled' }}</div>
        <div class="mt-1 text-xs text-slate-400">
          {{ image.width }}×{{ image.height }} · {{ (image.size_bytes / 1024).toFixed(0) }} KB
        </div>
      </div>
      <slot />
    </div>
  </article>
</template>
