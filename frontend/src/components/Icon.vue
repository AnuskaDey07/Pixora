<script setup lang="ts">
/** One-colour line icons. Paths come from the Lucide set (ISC licence), drawn on a 24px grid. */
const paths: Record<string, string> = {
  plus: 'M12 5v14M5 12h14',
  panel: 'M3 5h18v14H3zM9 5v14',
  grid: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',
  star: 'M12 3l2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.8 6.2 20.9l1.1-6.5L2.6 9.8l6.5-.9z',
  pencil: 'M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z',
  close: 'M18 6L6 18M6 6l12 12',
  reply: 'M9 14L4 9l5-5M4 9h10a6 6 0 0 1 6 6v3',
  down: 'M12 5v14M5 12l7 7 7-7',
  search: 'M21 21l-4.3-4.3M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0z',
}
defineProps<{ name: keyof typeof paths | string; size?: number; fill?: boolean }>()
defineExpose({ paths })
</script>

<template>
  <svg :width="size ?? 18" :height="size ?? 18" viewBox="0 0 24 24" :fill="fill ? 'currentColor' : 'none'" stroke="currentColor"
    stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path :d="paths[name as string]" />
  </svg>
</template>
