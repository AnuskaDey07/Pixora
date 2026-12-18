<script setup lang="ts">
import Icon from '@/components/Icon.vue'
import { computed } from 'vue'
import type { ChatImage, ChatMessage } from '@/api/chat'
import { copyImage, downloadImage, shareImage } from '@/composables/imageActions'
import { notify } from '@/composables/useToast'

const props = defineProps<{ message: ChatMessage; busy: boolean }>()
defineEmits<{
  (e: 'view', image: ChatImage): void
  (e: 'reply', image: ChatImage | null): void
  (e: 'edit-text'): void
  (e: 'retry'): void
}>()

const stepNames: Record<string, string> = {
  generate: 'Creating your image', img2img: 'Editing your image', remove_bg: 'Removing the background',
  dehaze: 'Clearing the haze', resize: 'Resizing', convert: 'Converting', inpaint: 'Editing the area',
  detect_objects: 'Looking for objects', detect_ai: 'Checking if it is AI-made', detect_nsfw: 'Checking for sensitive content',
  censor: 'Blurring private areas', prompt_blur: 'Blurring the area', compose_bg: 'Adding the new background',
}

const running = computed(() => props.message.status === 'running')
const label = computed(() => {
  const name = stepNames[props.message.step ?? ''] ?? 'Working'
  const [at, total] = props.message.progress
  return total > 1 ? `${name} (${at} of ${total})` : name
})

async function copyText() {
  try {
    await navigator.clipboard.writeText(props.message.content)
    notify('Copied')
  } catch {
    notify("This browser didn't allow copying", { kind: 'error' })
  }
}

const icon = 'grid h-8 w-8 place-items-center rounded-lg text-slate-400 transition hover:bg-white/10 hover:text-white disabled:opacity-40'
</script>

<template>
  <article class="group flex flex-col gap-2" :class="message.role === 'user' ? 'items-end' : 'items-start'">
    <button v-if="message.reply" type="button" class="flex max-w-[85%] items-center gap-2 rounded-2xl border-l-4 border-brand-400 bg-white/5 py-1.5 pl-3 pr-3 text-left text-sm text-slate-400"
      :aria-label="'Replying to ' + (message.reply.text || 'a picture')" @click="message.reply.image && $emit('view', message.reply.image)">
      <img v-if="message.reply.image" :src="message.reply.image.thumb_url || message.reply.image.url" alt="" class="h-9 w-9 rounded-md object-cover" />
      <span class="truncate">{{ message.reply.text || 'Picture' }}</span>
    </button>
    <div v-if="message.role === 'user' && message.images.length" class="flex flex-wrap justify-end gap-2">
      <button v-for="img in message.images" :key="img.id" type="button" @click="$emit('view', img)">
        <img :src="img.url" alt="Attached picture" class="max-h-48 max-w-[220px] rounded-2xl object-cover" />
      </button>
    </div>

    <div v-if="message.content" class="max-w-[85%] whitespace-pre-wrap break-words text-[15px] leading-relaxed"
      :class="message.role === 'user' ? 'rounded-3xl bg-surface-800 px-5 py-2.5 text-white' : 'text-slate-200'">{{ message.content }}</div>

    <div v-if="message.role === 'assistant' && message.images.length" class="grid gap-3"
      :class="message.images.length > 1 ? 'grid-cols-2' : 'grid-cols-1'">
      <figure v-for="img in message.images" :key="img.id" class="group/img relative overflow-hidden rounded-2xl">
        <button type="button" aria-label="Open full screen" class="block" @click="$emit('view', img)">
          <img :src="img.url" alt="Result" class="max-h-[460px] max-w-full rounded-2xl"
            style="background: repeating-conic-gradient(#2a2250 0% 25%, #18113a 0% 50%) 0 0 / 20px 20px" />
        </button>
        <div class="absolute right-2 top-2 flex gap-1 rounded-xl bg-surface-950/80 p-1 backdrop-blur transition sm:opacity-0 sm:group-hover/img:opacity-100 sm:focus-within:opacity-100">
          <button type="button" :class="icon" title="Reply to this picture" aria-label="Reply to this picture" @click="$emit('reply', img)"><Icon name="reply" :size="15" /></button>
          <button type="button" :class="icon" title="Download" aria-label="Download" @click="downloadImage(img.url, 'pixora')">↓</button>
          <button type="button" :class="icon" title="Copy" aria-label="Copy image" @click="copyImage(img.url)">⧉</button>
          <button type="button" :class="icon" title="Share" aria-label="Share" @click="shareImage(img.url)">↗</button>
        </div>
      </figure>
    </div>

    <div v-if="running" role="status" class="flex items-center gap-3 text-sm text-slate-400">
      <span class="h-4 w-4 animate-spin rounded-full border-2 border-white/20 border-t-brand-400"></span>{{ label }}…
    </div>
    <div v-if="running && ['generate', 'img2img'].includes(message.step ?? '') && !message.images.length"
      class="h-64 w-64 animate-pulse rounded-2xl bg-gradient-to-br from-brand-900/60 via-surface-900 to-surface-800"></div>
    <p v-if="message.status === 'failed'" role="alert" class="rounded-xl bg-rose-500/10 px-3 py-2 text-sm text-rose-300">{{ message.error }}</p>
    <p v-if="message.status === 'stopped'" class="text-sm text-slate-500">Stopped.</p>

    <div class="flex gap-0.5 opacity-100 sm:opacity-0 sm:group-hover:opacity-100 sm:focus-within:opacity-100">
      <button v-if="message.content || message.images.length" type="button" :class="icon" title="Reply" aria-label="Reply" @click="$emit('reply', message.images[message.images.length - 1] ?? null)"><Icon name="reply" :size="15" /></button>
      <button v-if="message.content" type="button" :class="icon" title="Copy text" aria-label="Copy text" @click="copyText">⧉</button>
      <button v-if="message.role === 'user'" type="button" :class="icon" :disabled="busy" title="Edit message" aria-label="Edit message" @click="$emit('edit-text')">✎</button>
      <button v-if="message.role === 'assistant' && message.can_retry && !running" type="button" :class="icon" :disabled="busy" title="Try again" aria-label="Try again" @click="$emit('retry')">↻</button>
    </div>
  </article>
</template>
