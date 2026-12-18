<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { uploadImage } from '@/api/images'
import type { ChatImage, ChatMessage, ChatOptions, SendPayload } from '@/api/chat'
import { useImagesStore } from '@/stores/images'
import { useVoice } from '@/composables/useVoice'
import { notify } from '@/composables/useToast'

export interface Attachment { id: string; preview: string }

const props = defineProps<{ busy: boolean; canStop: boolean }>()
const emit = defineEmits<{ (e: 'send', payload: SendPayload): void; (e: 'stop'): void }>()

const images = useImagesStore()
const MAX = 3
const text = ref('')
const attached = ref<Attachment[]>([])
const uploading = ref(0)
const replying = ref<{ id: string; text: string; image: ChatImage | null } | null>(null)
const editing = ref<string | null>(null) // message being rewritten
const options = ref<ChatOptions>({})
const menu = ref<'' | 'add' | 'style' | 'aspect' | 'count' | 'library'>('')
const area = ref<HTMLTextAreaElement | null>(null)
const picker = ref<HTMLInputElement | null>(null)
const root = ref<HTMLElement | null>(null)

const styles = ['Photorealistic', 'Anime', 'Watercolor', 'Oil painting', '3D render', 'Pixel art', 'Line art', 'Cyberpunk', 'Vintage film']
const aspects = ['1:1', '3:4', '4:3', '16:9', '9:16']

const voice = useVoice((said) => { text.value = `${text.value} ${said}`.trim() })
const canSend = computed(() => !!text.value.trim() && !props.busy && !uploading.value)

async function addFiles(files: Iterable<File>) {
  for (const file of files) {
    if (!file.type.startsWith('image/')) { notify('Only pictures can be attached', { kind: 'error' }); continue }
    if (attached.value.length + uploading.value >= MAX) { notify(`Up to ${MAX} pictures at a time`, { kind: 'info' }); break }
    uploading.value++
    try {
      const record = await uploadImage(file)
      images.add(record)
      attached.value.push({ id: record.id, preview: record.thumb_url || record.original_url! })
    } catch (e: any) {
      notify(e?.response?.data?.error ?? "Couldn't upload that picture", { kind: 'error' })
    } finally {
      uploading.value--
    }
  }
}

function onPick(e: Event) {
  const el = e.target as HTMLInputElement
  addFiles(Array.from(el.files ?? []))
  el.value = ''
}

function onPaste(e: ClipboardEvent) {
  const files = Array.from(e.clipboardData?.files ?? [])
  if (files.length) { e.preventDefault(); addFiles(files) }
}

async function openLibrary() {
  menu.value = 'library'
  if (!images.library.length) await images.loadLibrary()
}

function fromLibrary(id: string, preview: string) {
  const at = attached.value.findIndex((a) => a.id === id)
  if (at >= 0) attached.value.splice(at, 1)
  else if (attached.value.length < MAX) attached.value.push({ id, preview })
  else notify(`Up to ${MAX} pictures at a time`, { kind: 'info' })
}

function submit() {
  if (!canSend.value) return
  emit('send', {
    content: text.value.trim(),
    image_ids: attached.value.map((a) => a.id),
    reply_to: replying.value?.id,
    reply_image_id: replying.value?.image?.id,
    options: { ...options.value },
    replace_from: editing.value ?? undefined,
  })
}

/** Called once the message is accepted, so nothing typed is lost if it fails. */
function clear() {
  text.value = ''
  attached.value = []
  replying.value = null
  editing.value = null
}

function onKey(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); submit() }
}

watch(text, async () => {
  await nextTick()
  const el = area.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 180)}px`
})

function focus() { area.value?.focus() }
function fill(value: string) { text.value = value; focus() }
/** Answer a message, or one of its pictures: the next edit starts from that picture. */
function replyTo(m: ChatMessage, image: ChatImage | null = m.images[m.images.length - 1] ?? null) {
  replying.value = { id: m.id, text: m.content, image }
  focus()
}
function rewrite(id: string, value: string) { editing.value = id; text.value = value; focus() }

function closeMenus(e: Event) {
  if (!root.value?.contains(e.target as Node)) menu.value = ''
}
onMounted(() => document.addEventListener('pointerdown', closeMenus))
onBeforeUnmount(() => document.removeEventListener('pointerdown', closeMenus))

defineExpose({ addFiles, clear, fill, focus, replyTo, rewrite })

const chip = 'flex h-9 items-center gap-1.5 rounded-full px-3 text-sm text-slate-300 transition hover:bg-white/10'
const item = 'block w-full rounded-xl px-3 py-2 text-left text-sm text-slate-200 hover:bg-white/10'
const pop = 'absolute bottom-full left-0 z-20 mb-2 w-48 rounded-2xl border border-white/10 bg-surface-900 p-1.5 shadow-2xl'
</script>

<template>
  <div ref="root" class="mx-auto w-full max-w-3xl">
    <div class="rounded-[28px] border border-white/10 bg-surface-900 p-2 shadow-2xl focus-within:border-white/20">
      <div v-if="editing" class="flex items-center justify-between px-3 pt-1 text-xs text-slate-400">
        Editing your message. Later replies will be replaced.
        <button type="button" class="text-brand-400 hover:underline" @click="clear">Cancel</button>
      </div>

      <div v-if="replying" class="mx-2 mt-2 flex items-center gap-3 rounded-2xl border-l-4 border-brand-400 bg-white/5 py-2 pl-3 pr-2">
        <img v-if="replying.image" :src="replying.image.thumb_url || replying.image.url" alt="" class="h-11 w-11 shrink-0 rounded-lg object-cover" />
        <div class="min-w-0 flex-1">
          <p class="text-xs font-medium text-brand-400">Replying{{ replying.image ? ' to this picture' : '' }}</p>
          <p class="truncate text-sm text-slate-300">{{ replying.text || 'Picture' }}</p>
        </div>
        <button type="button" aria-label="Cancel reply" class="grid h-7 w-7 place-items-center rounded-full text-slate-400 hover:bg-white/10 hover:text-white" @click="replying = null">×</button>
      </div>
      <div v-if="attached.length || uploading" class="flex flex-wrap gap-2 px-2 pt-2">
        <div v-for="(a, i) in attached" :key="a.id" class="relative">
          <img :src="a.preview" alt="Attached picture" class="h-16 w-16 rounded-xl border border-white/15 object-cover" />
          <button type="button" aria-label="Remove attachment" class="absolute -right-1.5 -top-1.5 grid h-5 w-5 place-items-center rounded-full bg-white text-xs text-black" @click="attached.splice(i, 1)">×</button>
        </div>
        <div v-if="uploading" class="grid h-16 w-16 place-items-center rounded-xl border border-white/10">
          <span class="h-5 w-5 animate-spin rounded-full border-2 border-white/20 border-t-brand-400"></span>
        </div>
      </div>

      <textarea ref="area" v-model="text" rows="1" aria-label="Message" :maxlength="2000"
        :placeholder="attached.length || replying?.image ? 'Describe how to change it' : 'Describe an image, or attach one to edit'"
        class="max-h-44 w-full resize-none bg-transparent px-4 py-3 text-[15px] text-slate-100 outline-none focus:outline-none focus-visible:outline-none focus:ring-0 placeholder:text-slate-500"
        @keydown="onKey" @paste="onPaste" />

      <div class="flex flex-wrap items-center gap-1">
        <div class="relative">
          <button type="button" aria-label="Add pictures" :class="chip" @click="menu = menu === 'add' ? '' : 'add'">
            <span class="text-xl leading-none">+</span>
          </button>
          <div v-if="menu === 'add'" :class="pop">
            <button type="button" :class="item" @click="menu = ''; picker?.click()">Upload pictures</button>
            <button type="button" :class="item" @click="openLibrary">Choose from library</button>
          </div>
          <div v-if="menu === 'library'" class="absolute bottom-full left-0 z-20 mb-2 max-h-80 w-80 overflow-y-auto rounded-2xl border border-white/10 bg-surface-900 p-3 shadow-2xl"
            @scroll.passive="(e) => { const el = e.target as HTMLElement; if (el.scrollHeight - el.scrollTop - el.clientHeight < 120) images.loadLibrary() }">
            <p class="mb-2 text-xs text-slate-400">Whole library · {{ images.library.length }}{{ images.libraryDone ? '' : '+' }} pictures</p>
            <div class="grid grid-cols-4 gap-2">
              <button v-for="img in images.library" :key="img.id" type="button" :title="img.filename ?? ''"
                :class="attached.some((a) => a.id === img.id) ? 'ring-2 ring-brand-400' : ''" class="rounded-lg"
                @click="fromLibrary(img.id, img.thumb_url!)">
                <img :src="img.thumb_url || undefined" alt="" loading="lazy" class="h-[68px] w-full rounded-lg object-cover" />
              </button>
            </div>
            <div v-if="images.libraryLoading" class="grid place-items-center py-3"><span class="h-5 w-5 animate-spin rounded-full border-2 border-white/20 border-t-brand-400"></span></div>
            <p v-if="!images.library.length && !images.libraryLoading" class="text-sm text-slate-500">Your library is empty.</p>
            <div class="sticky -bottom-3 -mx-3 mt-3 flex items-center justify-between gap-2 border-t border-white/10 bg-surface-900 px-3 py-2.5">
              <span class="text-sm text-slate-300">{{ attached.length ? `${attached.length} of ${MAX} selected` : 'Tap pictures to select' }}</span>
              <span class="flex gap-2">
                <button v-if="attached.length" type="button" class="rounded-full px-3 py-1.5 text-sm text-slate-300 hover:bg-white/10" @click="attached = []">Clear</button>
                <button type="button" class="rounded-full bg-cta px-4 py-1.5 text-sm font-semibold text-white hover:brightness-110" @click="menu = ''; focus()">{{ attached.length ? `Add ${attached.length}` : 'Close' }}</button>
              </span>
            </div>
          </div>
          <input ref="picker" type="file" accept="image/png,image/jpeg,image/webp" multiple class="hidden" @change="onPick" />
        </div>

        <div class="relative">
          <button type="button" :class="[chip, options.style ? 'bg-brand-500/20 text-white' : '']" @click="menu = menu === 'style' ? '' : 'style'">{{ options.style || 'Style' }}</button>
          <div v-if="menu === 'style'" :class="[pop, 'max-h-72 overflow-y-auto']">
            <button type="button" :class="item" @click="options.style = undefined; menu = ''">No style</button>
            <button v-for="s in styles" :key="s" type="button" :class="item" @click="options.style = s; menu = ''">{{ s }}</button>
          </div>
        </div>
        <div class="relative">
          <button type="button" :class="[chip, options.aspect ? 'bg-brand-500/20 text-white' : '']" @click="menu = menu === 'aspect' ? '' : 'aspect'">{{ options.aspect || 'Aspect' }}</button>
          <div v-if="menu === 'aspect'" :class="pop">
            <button type="button" :class="item" @click="options.aspect = undefined; menu = ''">Automatic</button>
            <button v-for="a in aspects" :key="a" type="button" :class="item" @click="options.aspect = a; menu = ''">{{ a }}</button>
            <p class="px-3 py-1 text-xs text-slate-500">For new images</p>
          </div>
        </div>
        <div class="relative">
          <button type="button" :class="[chip, (options.count ?? 1) > 1 ? 'bg-brand-500/20 text-white' : '']" @click="menu = menu === 'count' ? '' : 'count'">×{{ options.count ?? 1 }}</button>
          <div v-if="menu === 'count'" :class="pop">
            <button v-for="n in 4" :key="n" type="button" :class="item" @click="options.count = n; menu = ''">{{ n }} {{ n === 1 ? 'image' : 'variations' }}</button>
          </div>
        </div>

        <div class="ml-auto flex items-center gap-1">
          <button v-if="voice.supported" type="button" :aria-label="voice.listening.value ? 'Stop listening' : 'Speak'" :class="[chip, voice.listening.value ? 'animate-pulse bg-rose-500/30 text-white' : '']" @click="voice.toggle">
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5 11a7 7 0 0 0 14 0M12 18v3" /></svg>
          </button>
          <button v-if="canStop" type="button" aria-label="Stop" class="grid h-10 w-10 place-items-center rounded-full bg-white" @click="emit('stop')">
            <span class="h-3.5 w-3.5 rounded-sm bg-surface-950"></span>
          </button>
          <button v-else type="button" aria-label="Send" :disabled="!canSend" class="grid h-10 w-10 place-items-center rounded-full bg-cta text-white disabled:opacity-40" @click="submit">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5 12l7-7 7 7" /></svg>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
