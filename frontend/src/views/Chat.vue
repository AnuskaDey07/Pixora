<script setup lang="ts">
import Icon from '@/components/Icon.vue'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import ChatComposer from '@/components/chat/ChatComposer.vue'
import ChatMessageItem from '@/components/chat/ChatMessageItem.vue'
import FullScreenEditor from '@/components/FullScreenEditor.vue'
import { listChatImages, type ChatImage, type ChatMessage, type ChatSession, type SendPayload } from '@/api/chat'
import { useChatStore } from '@/stores/chat'
import { useFullScreenStore } from '@/stores/fullscreen'
import { askConfirm, notify } from '@/composables/useToast'

const chat = useChatStore()
const fullScreen = useFullScreenStore()

const composer = ref<InstanceType<typeof ChatComposer> | null>(null)
const thread = ref<HTMLElement | null>(null)
const sidebarOpen = ref(window.innerWidth >= 1024)
const page = ref<'chat' | 'images'>('chat')
const gallery = ref<ChatImage[]>([])
const search = ref('')
const renaming = ref<string | null>(null)
const renameText = ref('')
const dragOver = ref(false)
const atBottom = ref(true)

const examples = [
  { title: 'Create an image', text: 'A cosy reading corner by a rainy window, warm lamp light' },
  { title: 'Product shot', text: 'A glass bottle of orange juice on a marble table, studio lighting' },
  { title: 'Poster art', text: 'A retro travel poster of Darjeeling tea gardens at sunrise' },
  { title: 'Sticker', text: 'A cute cartoon dog sticker with a thick white outline' },
]

// Pinned first, then by age.
const groups = computed(() => {
  const day = 86_400_000
  const today = new Date().setHours(0, 0, 0, 0)
  const out: { name: string; items: ChatSession[] }[] = ['Pinned', 'Today', 'Yesterday', 'Previous 7 days', 'Older']
    .map((name) => ({ name, items: [] }))
  for (const s of chat.sessions) {
    // The server sends UTC without a zone.
    const made = new Date(/[Z+]/.test(s.created_at) ? s.created_at : `${s.created_at}Z`).getTime()
    const i = s.pinned ? 0 : made >= today ? 1 : made >= today - day ? 2 : made >= today - 7 * day ? 3 : 4
    out[i].items.push(s)
  }
  return out.filter((g) => g.items.length)
})

let searchTimer: ReturnType<typeof setTimeout> | undefined
watch(search, (q) => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => chat.fetchSessions(q.trim()), 250)
})

function scrollDown(smooth = true) {
  nextTick(() => thread.value?.scrollTo({ top: thread.value.scrollHeight, behavior: smooth ? 'smooth' : 'auto' }))
}
function onScroll() {
  const el = thread.value!
  atBottom.value = el.scrollHeight - el.scrollTop - el.clientHeight < 80
}
watch(() => chat.messages, () => { if (atBottom.value) scrollDown() }, { deep: true })

function closeSidebarOnPhone() {
  if (window.innerWidth < 1024) sidebarOpen.value = false
}

function newChat() {
  chat.newChat()
  page.value = 'chat'
  composer.value?.clear()
  closeSidebarOnPhone()
  nextTick(() => composer.value?.focus())
}

async function openChat(id: string) {
  page.value = 'chat'
  atBottom.value = true
  composer.value?.clear()
  closeSidebarOnPhone()
  await chat.open(id)
  scrollDown(false)
}

async function openGallery() {
  page.value = 'images'
  closeSidebarOnPhone()
  try { gallery.value = await listChatImages() } catch { notify("Couldn't load your images", { kind: 'error' }) }
}

async function send(payload: SendPayload) {
  atBottom.value = true
  if (await chat.send(payload)) composer.value?.clear()
}

function startRename(s: ChatSession) {
  renaming.value = s.id
  renameText.value = s.title
}
function saveRename() {
  const id = renaming.value
  renaming.value = null
  if (id && renameText.value.trim()) chat.update(id, { title: renameText.value.trim() })
}

async function remove(s: ChatSession) {
  const ok = await askConfirm({
    title: 'Delete chat?', message: `"${s.title}" will be removed. Its images stay in your library.`,
    confirmLabel: 'Delete', danger: true,
  })
  if (ok) chat.remove(s.id)
}

function view(image: ChatImage) {
  const sid = chat.activeId
  const list = chat.pictures.length ? chat.pictures : [image]
  fullScreen.openSet(
    list.map((i, n) => ({ imageId: i.id, url: i.url, label: `Image ${n + 1}` })),
    image.id,
    sid ? (imageId, label) => chat.addImage(sid, imageId, label) : undefined,
  )
}

function viewFromGallery(image: ChatImage) {
  fullScreen.openSet([{ imageId: image.id, url: image.url, label: 'Image' }], image.id, async (imageId, label) => {
    await openChat(image.session_id!)
    chat.addImage(image.session_id!, imageId, label)
  })
}

const rewrite = (m: ChatMessage) => composer.value?.rewrite(m.id, m.content)

function onDrop(e: DragEvent) {
  dragOver.value = false
  composer.value?.addFiles(Array.from(e.dataTransfer?.files ?? []))
}

function onKey(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === 'o') {
    e.preventDefault()
    newChat()
  }
}

onMounted(() => {
  window.addEventListener('keydown', onKey)
  chat.fetchSessions()
  if (chat.activeId) openChat(chat.activeId)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  clearTimeout(searchTimer)
  fullScreen.isOpen = false
})

const nav = 'flex w-full items-center gap-3 rounded-xl px-3 py-2 text-left text-sm text-slate-200 transition hover:bg-white/10'
const small = 'grid h-7 w-7 shrink-0 place-items-center rounded-lg text-slate-400 hover:bg-white/10 hover:text-white'
</script>

<template>
  <div class="relative flex h-[calc(100dvh-6.75rem)] overflow-hidden lg:h-screen"
    @dragover.prevent="dragOver = true" @dragleave.self="dragOver = false" @drop.prevent="onDrop">
    <!-- History -->
    <aside v-if="sidebarOpen" class="absolute inset-y-0 left-0 z-20 flex w-72 flex-col border-r border-white/10 bg-surface-900 lg:static">
      <div class="space-y-1 p-3">
        <div class="flex items-center justify-between pb-1">
          <span class="px-2 font-display font-semibold text-white">Pixora Chat</span>
          <button type="button" :class="small" aria-label="Hide history" title="Hide history" @click="sidebarOpen = false"><Icon name="panel" /></button>
        </div>
        <button type="button" :class="nav" title="Ctrl+Shift+O" @click="newChat"><Icon name="pencil" class="text-slate-400" />New chat</button>
        <button type="button" :class="[nav, page === 'images' ? 'bg-white/10' : '']" @click="openGallery"><Icon name="grid" class="text-slate-400" />Images</button>
        <div class="relative">
          <input v-model="search" type="text" placeholder="Search chats" aria-label="Search chats" autocomplete="off"
            class="w-full rounded-xl border border-white/10 bg-surface-950 py-2 pl-3 pr-9 text-sm text-slate-100 outline-none placeholder:text-slate-500 focus:border-brand-400"
            @keydown.esc="search = ''" />
          <button v-if="search" type="button" aria-label="Clear search" title="Clear search"
            class="absolute right-1.5 top-1/2 grid h-6 w-6 -translate-y-1/2 place-items-center rounded-full text-slate-300 hover:bg-white/15 hover:text-white"
            @click="search = ''">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M18 6L6 18M6 6l12 12" /></svg>
          </button>
        </div>
      </div>

      <div class="min-h-0 flex-1 overflow-y-auto px-3 pb-3">
        <section v-for="g in groups" :key="g.name" class="mb-3">
          <h2 class="px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500">{{ g.name }}</h2>
          <div v-for="s in g.items" :key="s.id" class="group flex items-center rounded-xl pr-1"
            :class="chat.activeId === s.id && page === 'chat' ? 'bg-white/10' : 'hover:bg-white/5'">
            <input v-if="renaming === s.id" v-model="renameText" aria-label="Chat name" maxlength="255"
              class="m-1 min-w-0 flex-1 rounded-lg bg-surface-950 px-2 py-1 text-sm outline-none ring-1 ring-brand-400"
              :ref="(el) => (el as HTMLInputElement | null)?.focus()"
              @keydown.enter="saveRename" @keydown.esc="renaming = null" @blur="saveRename" />
            <template v-else>
              <button type="button" class="min-w-0 flex-1 truncate px-3 py-2 text-left text-sm text-slate-200" @click="openChat(s.id)">{{ s.title }}</button>
              <div class="flex lg:hidden lg:group-focus-within:flex lg:group-hover:flex">
                <button type="button" :class="small" :title="s.pinned ? 'Unpin' : 'Pin'" :aria-label="s.pinned ? 'Unpin' : 'Pin'" @click="chat.update(s.id, { pinned: !s.pinned })"><Icon name="star" :size="15" :fill="s.pinned" /></button>
                <button type="button" :class="small" title="Rename" aria-label="Rename" @click="startRename(s)"><Icon name="pencil" :size="15" /></button>
                <button type="button" :class="small" title="Delete" aria-label="Delete" @click="remove(s)"><Icon name="close" :size="15" /></button>
              </div>
            </template>
          </div>
        </section>
        <p v-if="!chat.sessions.length" class="px-3 pt-4 text-sm text-slate-500">{{ search ? 'No chats match.' : 'No chats yet.' }}</p>
      </div>
    </aside>

    <!-- Conversation -->
    <section class="flex min-w-0 flex-1 flex-col">
      <header class="flex h-14 shrink-0 items-center gap-2 px-4">
        <button v-if="!sidebarOpen" type="button" :class="small" aria-label="Show history" title="Show history" @click="sidebarOpen = true"><Icon name="panel" /></button>
        <button v-if="!sidebarOpen" type="button" :class="small" aria-label="New chat" title="New chat" @click="newChat"><Icon name="pencil" /></button>
        <h1 class="truncate text-sm font-medium text-slate-300">
          {{ page === 'images' ? 'Images' : chat.sessions.find((s) => s.id === chat.activeId)?.title ?? 'New chat' }}
        </h1>
      </header>

      <div v-if="page === 'images'" class="min-h-0 flex-1 overflow-y-auto px-4 pb-6">
        <div class="mx-auto grid max-w-5xl grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4">
          <figure v-for="img in gallery" :key="img.id" class="overflow-hidden rounded-2xl border border-white/10">
            <button type="button" aria-label="Open full screen" class="block w-full" @click="viewFromGallery(img)">
              <img :src="img.url" alt="" loading="lazy" class="aspect-square w-full object-cover transition hover:scale-105" />
            </button>
            <figcaption><button type="button" class="w-full py-1.5 text-xs text-slate-400 hover:text-white" @click="openChat(img.session_id!)">Open chat</button></figcaption>
          </figure>
        </div>
        <p v-if="!gallery.length" class="pt-16 text-center text-sm text-slate-500">Pictures from your chats will appear here.</p>
      </div>

      <template v-else>
        <div ref="thread" class="min-h-0 flex-1 overflow-y-auto px-4" @scroll="onScroll">
          <div v-if="!chat.messages.length && !chat.loading" class="mx-auto flex h-full max-w-3xl flex-col items-center justify-center gap-8">
            <div class="text-center">
              <h2 class="font-display text-4xl font-bold text-white">What are we making today?</h2>
              <p class="mt-2 text-sm text-slate-400">Describe a picture, attach one to edit, or reply to an earlier result.</p>
            </div>
            <div class="grid w-full gap-3 sm:grid-cols-2">
              <button v-for="x in examples" :key="x.title" type="button"
                class="rounded-2xl border border-white/10 bg-white/5 p-4 text-left transition hover:border-brand-400/50 hover:bg-white/10"
                @click="composer?.fill(x.text)">
                <span class="block text-sm font-medium text-white">{{ x.title }}</span>
                <span class="mt-1 block text-sm text-slate-400">{{ x.text }}</span>
              </button>
            </div>
          </div>
          <div v-else class="mx-auto flex max-w-3xl flex-col gap-6 py-4">
            <ChatMessageItem v-for="m in chat.messages" :key="m.id" :message="m" :busy="chat.busy"
              @view="view" @reply="(img) => composer?.replyTo(m, img)" @edit-text="rewrite(m)" @retry="chat.retry(m)" />
            <div v-if="chat.sending" class="h-4 w-4 animate-spin rounded-full border-2 border-white/20 border-t-brand-400"></div>
          </div>
        </div>

        <div class="relative px-4 pb-3">
          <button v-if="!atBottom" type="button" aria-label="Scroll to latest" class="absolute -top-12 left-1/2 grid h-9 w-9 -translate-x-1/2 place-items-center rounded-full border border-white/10 bg-surface-900 text-white shadow-lg" @click="scrollDown()"><Icon name="down" /></button>
          <ChatComposer ref="composer" :busy="chat.busy" :can-stop="!!chat.running" @send="send" @stop="chat.stop" />
          <p class="pt-2 text-center text-xs text-slate-500">Pixora can make mistakes. Check the results.</p>
        </div>
      </template>
    </section>

    <div v-if="dragOver" class="pointer-events-none absolute inset-3 z-30 grid place-items-center rounded-3xl border-2 border-dashed border-brand-400 bg-surface-950/80 text-white">Drop pictures to attach</div>
    <FullScreenEditor v-if="fullScreen.isOpen" />
  </div>
</template>
