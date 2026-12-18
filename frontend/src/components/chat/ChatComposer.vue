<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { uploadImage } from '@/api/images'
import type { ChatOptions, SendPayload } from '@/api/chat'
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
const target = ref<Attachment | null>(null) // picture from the chat picked with "Edit"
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
      images.items = [record, ...images.items]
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
  if (!images.items.length) await images.refresh()
}

function fromLibrary(id: string, preview: string) {
  if (attached.value.length < MAX && !attached.value.some((a) => a.id === id)) attached.value.push({ id, preview })
  menu.value = ''
}

function submit() {
  if (!canSend.value) return
  emit('send', {
    content: text.value.trim(),
    image_ids: attached.value.map((a) => a.id),
    target_image_id: target.value?.id,
    options: { ...options.value },
    replace_from: editing.value ?? undefined,
  })
}

/** Called once the message is accepted, so nothing typed is lost if it fails. */
function clear() {
  text.value = ''
  attached.value = []
  target.value = null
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
function pickTarget(a: Attachment) { target.value = a; focus() }
function rewrite(id: string, value: string) { editing.value = id; text.value = value; focus() }

function closeMenus(e: Event) {
  if (!root.value?.contains(e.target as Node)) menu.value = ''
}
onMounted(() => document.addEventListener('pointerdown', closeMenus))
onBeforeUnmount(() => document.removeEventListener('pointerdown', closeMenus))

defineExpose({ addFiles, clear, fill, focus, pickTarget, rewrite })

const chip = 'flex h-9 items-center gap-1.5 rounded-full px-3 text-sm text-slate-300 transition hover:bg-white/10'
const item = 'block w-full rounded-xl px-3 py-2 text-left text-sm text-slate-200 hover:bg-white/10'
const pop = 'absolute bottom-full left-0 z-20 mb-2 w-48 rounded-2xl border border-white/10 bg-surface-900 p-1.5 shadow-2xl'
</script>

<template>
  <div ref="root" class="mx-auto w-full max-w-3xl">
    <div class="rounded-[28px] border border-white/10 bg-surface-900 p-2 shadow-2xl focus-within:border-brand-400/60">
      <div v-if="editing" class="flex items-center justify-between px-3 pt-1 text-xs text-slate-400">
        Editing your message. Later replies will be replaced.
        <button type="button" class="text-brand-400 hover:underline" @click="clear">Cancel</button>
      </div>

      <div v-if="attached.length || target || uploading" class="flex flex-wrap gap-2 px-2 pt-2">
        <div v-if="target" class="relative">
          <img :src="target.preview" alt="Picture being edited" class="h-16 w-16 rounded-xl border-2 border-brand-400 object-cover" />
          <button type="button" aria-label="Stop editing this picture" class="absolute -right-1.5 -top-1.5 grid h-5 w-5 place-items-center rounded-full bg-white text-xs text-black" @click="target = null">×</button>
        </div>
        <div v-for="(a, i) in attached" :key="a.id" class="relative">
          <img :src="a.preview" alt="Attached picture" class="h-16 w-16 rounded-xl border border-white/15 object-cover" />
          <button type="button" aria-label="Remove attachment" class="absolute -right-1.5 -top-1.5 grid h-5 w-5 place-items-center rounded-full bg-white text-xs text-black" @click="attached.splice(i, 1)">×</button>
        </div>
        <div v-if="uploading" class="grid h-16 w-16 place-items-center rounded-xl border border-white/10">
          <span class="h-5 w-5 animate-spin rounded-full border-2 border-white/20 border-t-brand-400"></span>
        </div>
      </div>

      <textarea ref="area" v-model="text" rows="1" aria-label="Message" :maxlength="2000"
        :placeholder="attached.length || target ? 'Describe how to change it' : 'Describe an image, or attach one to edit'"
        class="max-h-44 w-full resize-none bg-transparent px-4 py-3 text-[15px] text-slate-100 outline-none placeholder:text-slate-500"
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
          <div v-if="menu === 'library'" class="absolute bottom-full left-0 z-20 mb-2 grid max-h-72 w-72 grid-cols-4 gap-2 overflow-y-auto rounded-2xl border border-white/10 bg-surface-900 p-3 shadow-2xl">
            <button v-for="img in images.items" :key="img.id" type="button" :title="img.filename ?? ''" @click="fromLibrary(img.id, img.thumb_url!)">
              <img :src="img.thumb_url || undefined" alt="" class="h-14 w-14 rounded-lg object-cover hover:ring-2 hover:ring-brand-400" />
            </button>
            <p v-if="!images.items.length" class="col-span-4 text-sm text-slate-500">Your library is empty.</p>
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
