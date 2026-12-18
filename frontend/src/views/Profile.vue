<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import PasswordInput from '@/components/PasswordInput.vue'
import ImageCropper from '@/components/ImageCropper.vue'
import { api } from '@/api/client'
import { removeProfileImage, uploadProfileImage, type ProfileImageKind } from '@/api/auth'
import { createCheckoutSession, DEFAULT_PACKS, fetchPacks, formatInr, type CreditPack } from '@/api/payments'

const auth = useAuthStore()
const router = useRouter()
const currentCredits = ref<number>(0)

const oldPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const saving = ref(false)
const message = ref<string | null>(null)
const error = ref<string | null>(null)
const buying = ref(false)
const buyError = ref<string | null>(null)
const showToast = ref(false)
const copied = ref(false)

const packs = ref<CreditPack[]>(DEFAULT_PACKS)
const packNotes = ['Try it out', 'Most popular', 'Best value']
const noteFor = (i: number) => (packs.value.length === packNotes.length ? packNotes[i] : '')
const selected = ref(1)
const selectedPack = computed(() => packs.value[selected.value] ?? packs.value[0])

const name = computed(() => auth.user?.email?.split('@')[0] ?? '')
const initial = computed(() => (name.value[0] ?? '?').toUpperCase())
const shortId = computed(() => {
  const id = String(auth.user?.id ?? '')
  return id.length > 10 ? `${id.slice(0, 4)}…${id.slice(-4)}` : id
})

const errorText: Record<string, string> = {
  passwords_do_not_match: 'The new passwords do not match.',
  password_too_short: 'Use at least 8 characters.',
  same_password: 'Choose a password different from the current one.',
  change_failed: 'Could not change the password. Try again.',
}
const friendly = (code: string) => errorText[code] ?? code

async function changePassword() {
  message.value = null
  error.value = null

  if (newPassword.value !== confirmPassword.value) { error.value = 'passwords_do_not_match'; return }
  if (newPassword.value.length < 8) { error.value = 'password_too_short'; return }
  if (oldPassword.value === newPassword.value) { error.value = 'same_password'; return }

  saving.value = true
  try {
    await api.post('/auth/change-password', {
      old_password: oldPassword.value,
      new_password: newPassword.value,
    })
    message.value = 'password_changed'
    oldPassword.value = ''
    newPassword.value = ''
    confirmPassword.value = ''
  } catch (e: any) {
    error.value = e?.response?.data?.error ?? 'change_failed'
  } finally {
    saving.value = false
  }
}

const BEFORE_KEY = 'pixora.creditsBeforeCheckout'

// Stripe sends the user back before its webhook has added the credits, so the first
// balance we load can be stale. Re-check for a few seconds until it goes up.
async function waitForCredits(before: number) {
  for (let i = 0; i < 10; i++) {
    if (currentCredits.value > before) return
    await new Promise((r) => setTimeout(r, 1500))
    try {
      const user = await auth.refresh()
      currentCredits.value = user.credits ?? currentCredits.value
    } catch { return }
  }
}

async function buy() {
  buyError.value = null
  buying.value = true
  try {
    try { sessionStorage.setItem(BEFORE_KEY, String(currentCredits.value)) } catch { /* storage unavailable */ }
    const { session_url } = await createCheckoutSession(selectedPack.value.credits)
    window.location.href = session_url
  } catch (err: any) {
    buyError.value = err?.response?.data?.error || 'Payment failed to initialize.'
  } finally {
    buying.value = false
  }
}

async function copyId() {
  if (!auth.user?.id) return
  try {
    await navigator.clipboard.writeText(String(auth.user.id))
    copied.value = true
    setTimeout(() => { copied.value = false }, 1800)
  } catch { /* clipboard unavailable */ }
}

function handleLogout() {
  auth.logout()
  router.push({ name: 'login' })
}

// Profile photo and banner
const avatarInput = ref<HTMLInputElement | null>(null)
const bannerInput = ref<HTMLInputElement | null>(null)
const mediaBusy = ref<ProfileImageKind | null>(null)
const mediaError = ref<string | null>(null)
const avatarBroken = ref(false)
const bannerBroken = ref(false)

const ACCEPTED_TYPES = ['image/png', 'image/jpeg', 'image/webp']
const LIMIT_MB: Record<ProfileImageKind, number> = { avatar: 5, banner: 8 }
// The picture is cropped and shrunk in the browser before upload, so the file you pick can be large.
const PICK_LIMIT_MB = 25
const CROP: Record<ProfileImageKind, { title: string; aspect: number; outWidth: number; outHeight: number; maxWidth: number; rounded: boolean }> = {
  avatar: { title: 'Adjust your photo', aspect: 1, outWidth: 512, outHeight: 512, maxWidth: 340, rounded: true },
  banner: { title: 'Adjust your banner', aspect: 1200 / 500, outWidth: 1200, outHeight: 500, maxWidth: 560, rounded: false },
}
const cropping = ref<{ kind: ProfileImageKind; file: File } | null>(null)

const avatarSrc = computed(() => (avatarBroken.value ? null : auth.user?.avatar_url ?? null))
const bannerSrc = computed(() => (bannerBroken.value ? null : auth.user?.banner_url ?? null))

watch(() => auth.user?.avatar_url, () => { avatarBroken.value = false })
watch(() => auth.user?.banner_url, () => { bannerBroken.value = false })

function mediaMessage(code: string | undefined, kind: ProfileImageKind) {
  if (code === 'file_too_large') return `That image is too large. The limit is ${LIMIT_MB[kind]} MB.`
  if (code === 'invalid_image') return 'That file could not be read as an image.'
  return 'The image could not be updated. Please try again.'
}

async function onPickImage(kind: ProfileImageKind, event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return

  mediaError.value = null
  if (!ACCEPTED_TYPES.includes(file.type)) { mediaError.value = 'Use a PNG, JPEG or WebP image.'; return }
  if (file.size > PICK_LIMIT_MB * 1024 * 1024) { mediaError.value = `That image is over ${PICK_LIMIT_MB} MB. Choose a smaller one.`; return }

  cropping.value = { kind, file }
}

async function onCropped(file: File) {
  const kind = cropping.value?.kind
  if (!kind) return
  mediaError.value = null
  mediaBusy.value = kind
  try {
    auth.$patch({ user: await uploadProfileImage(kind, file) })
    cropping.value = null
  } catch (e: any) {
    cropping.value = null
    mediaError.value = mediaMessage(e?.response?.data?.error, kind)
  } finally {
    mediaBusy.value = null
  }
}

async function onRemoveImage(kind: ProfileImageKind) {
  mediaError.value = null
  mediaBusy.value = kind
  try {
    auth.$patch({ user: await removeProfileImage(kind) })
  } catch (e: any) {
    mediaError.value = mediaMessage(e?.response?.data?.error, kind)
  } finally {
    mediaBusy.value = null
  }
}

onMounted(async () => {
  fetchPacks()
    .then((list) => {
      packs.value = list
      selected.value = Math.min(1, list.length - 1)
    })
    .catch(() => { /* the built-in list stays */ })

  try {
    const { data } = await api.get('/auth/me')
    currentCredits.value = data.credits
    auth.$patch({ user: data })
  } catch (e) {
    console.error('Failed to refresh user data', e)
  }

  if (window.location.search.includes('success=true')) {
    showToast.value = true
    window.history.replaceState({}, document.title, window.location.pathname)
    setTimeout(() => { showToast.value = false }, 5000)

    let before = currentCredits.value
    try {
      const saved = sessionStorage.getItem(BEFORE_KEY)
      if (saved !== null) before = Number(saved)
      sessionStorage.removeItem(BEFORE_KEY)
    } catch { /* storage unavailable */ }
    await waitForCredits(before)
  }
})
</script>

<template>
  <div class="relative mx-auto max-w-6xl px-4 py-6 sm:px-6">
    <Transition enter-active-class="transition duration-300 ease-out" enter-from-class="-translate-y-4 opacity-0"
      enter-to-class="translate-y-0 opacity-100" leave-active-class="transition duration-200 ease-in"
      leave-from-class="translate-y-0 opacity-100" leave-to-class="-translate-y-4 opacity-0">
      <div v-if="showToast" role="status"
        class="fixed left-1/2 top-4 z-50 flex w-full max-w-md -translate-x-1/2 items-start gap-3 rounded-2xl border border-emerald-400/30 bg-emerald-950/90 px-4 py-3 shadow-lg backdrop-blur">
        <span class="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-emerald-400/20 text-emerald-300">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12l5 5L20 7" /></svg>
        </span>
        <div>
          <p class="text-sm font-semibold text-emerald-100">Payment successful</p>
          <p class="text-xs text-emerald-300/90">Your credits will show up in a moment.</p>
        </div>
      </div>
    </Transition>

    <ImageCropper v-if="cropping" :file="cropping.file" :busy="mediaBusy !== null" v-bind="CROP[cropping.kind]"
      @cancel="cropping = null" @done="onCropped" />

    <div class="flex flex-wrap items-stretch gap-5">
      <!-- Identity -->
      <aside class="flex w-full flex-col rounded-[28px] border border-white/[0.09] bg-gradient-to-b from-[#22194e]/80 to-[#140e30]/80 shadow-[inset_0_1px_0_rgba(255,255,255,0.06),0_24px_48px_-24px_rgba(0,0,0,0.7)] lg:w-[300px] lg:shrink-0">
        <div class="relative h-[124px] shrink-0 overflow-hidden rounded-t-[28px]"
          :class="auth.isAdmin ? 'bg-gradient-to-br from-cyan-500 via-indigo-500 to-violet-600' : 'bg-gradient-to-br from-[#c81e7a] via-[#6d3beb] to-blue-500'">
          <img v-if="bannerSrc" :src="bannerSrc" alt="" class="absolute inset-0 h-full w-full object-cover" @error="bannerBroken = true" />
          <template v-else>
            <div class="pointer-events-none absolute inset-0 opacity-35"
              style="background-image: radial-gradient(circle at 18% 25%, #fff 0, transparent 38%), radial-gradient(circle at 88% 95%, #fff 0, transparent 34%)" />
            <div class="pointer-events-none absolute inset-0 opacity-20"
              style="background-image: radial-gradient(#fff 1px, transparent 1px); background-size: 14px 14px" />
          </template>
          <button type="button" :disabled="mediaBusy === 'banner'" @click="bannerInput?.click()"
            class="absolute right-3 top-3 flex h-8 items-center gap-1.5 rounded-full border border-white/30 bg-surface-950/50 px-3 text-xs font-semibold text-white backdrop-blur transition hover:bg-surface-950/70 disabled:opacity-60">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2" /><circle cx="9" cy="9" r="2" /><path d="M21 15l-5-5L5 21" /></svg>
            {{ mediaBusy === 'banner' ? 'Uploading…' : 'Change banner' }}
          </button>
          <input ref="bannerInput" type="file" accept="image/png,image/jpeg,image/webp" class="hidden" @change="onPickImage('banner', $event)" />
        </div>

        <div class="flex flex-1 flex-col px-6 pb-6">
          <div class="-mt-[46px] flex items-end justify-between">
            <div class="relative z-10 h-[92px] w-[92px]">
              <div class="flex h-full w-full items-center justify-center overflow-hidden rounded-[28px] border-4 font-display text-[40px] font-bold text-white"
                :class="auth.isAdmin
                  ? 'border-[#14153f] bg-gradient-to-br from-cyan-300 via-cyan-400 to-violet-600 shadow-[0_18px_30px_-8px_rgba(34,211,238,0.5)]'
                  : 'border-[#1a1340] bg-gradient-to-br from-brand-400 via-brand-500 to-violet-600 shadow-[0_18px_30px_-8px_rgba(200,30,122,0.55)]'">
                <img v-if="avatarSrc" :src="avatarSrc" alt="Profile photo" class="h-full w-full object-cover" @error="avatarBroken = true" />
                <span v-else>{{ initial }}</span>
              </div>
              <button type="button" aria-label="Change profile photo" :disabled="mediaBusy === 'avatar'" @click="avatarInput?.click()"
                class="absolute -bottom-2 -right-2 flex h-[34px] w-[34px] items-center justify-center rounded-full border-[3px] text-white transition hover:brightness-110 disabled:opacity-60"
                :class="auth.isAdmin ? 'border-[#14153f] bg-gradient-to-r from-cyan-600 to-indigo-500' : 'border-[#1a1340] bg-cta'">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z" /><circle cx="12" cy="13" r="4" /></svg>
              </button>
              <input ref="avatarInput" type="file" accept="image/png,image/jpeg,image/webp" class="hidden" @change="onPickImage('avatar', $event)" />
            </div>

            <span v-if="auth.isAdmin"
              class="mb-1.5 inline-flex items-center gap-1.5 rounded-full border border-cyan-300/35 bg-cyan-400/10 px-3 py-1 text-xs font-semibold text-cyan-200">
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z" /></svg>
              Administrator
            </span>
            <span v-else class="mb-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-semibold text-slate-300">Member</span>
          </div>

          <h1 class="mt-4 truncate font-display text-[26px] font-bold tracking-tight text-white">{{ name }}</h1>
          <p class="mt-0.5 break-all text-sm text-slate-400">{{ auth.user?.email }}</p>

          <p v-if="mediaError" role="alert" class="mt-3 rounded-xl bg-rose-500/10 px-3 py-2 text-xs text-rose-300">{{ mediaError }}</p>
          <div v-if="auth.user?.avatar_url || auth.user?.banner_url" class="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs">
            <button v-if="auth.user?.avatar_url" type="button" :disabled="mediaBusy === 'avatar'" class="text-slate-400 underline-offset-2 hover:text-white hover:underline disabled:opacity-60" @click="onRemoveImage('avatar')">Remove photo</button>
            <button v-if="auth.user?.banner_url" type="button" :disabled="mediaBusy === 'banner'" class="text-slate-400 underline-offset-2 hover:text-white hover:underline disabled:opacity-60" @click="onRemoveImage('banner')">Reset banner</button>
          </div>

          <dl class="mt-5 space-y-3.5 border-t border-white/[0.09] pt-[18px] text-sm">
            <div v-if="auth.user?.created_at" class="flex items-center justify-between gap-3">
              <dt class="text-slate-400">Member since</dt>
              <dd class="font-medium text-slate-200">{{ new Date(auth.user.created_at).toLocaleDateString() }}</dd>
            </div>
            <div class="flex items-center justify-between gap-3">
              <dt class="text-slate-400">Account</dt>
              <dd class="inline-flex items-center gap-1.5 font-medium text-slate-200">
                <span class="h-2 w-2 rounded-full bg-emerald-400 ring-4 ring-emerald-400/20" />Active
              </dd>
            </div>
            <div class="flex items-center justify-between gap-3">
              <dt class="text-slate-400">User ID</dt>
              <dd class="font-mono text-[13px] font-medium text-slate-200">{{ shortId }}</dd>
            </div>
          </dl>

          <div class="mt-auto flex flex-col gap-2 pt-6">
            <button type="button" @click="copyId"
              class="flex h-11 items-center justify-center gap-2 rounded-[14px] border border-white/[0.12] bg-white/[0.06] text-sm font-medium text-slate-200 transition hover:bg-white/10">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="12" height="12" rx="2" /><path d="M5 15V5a2 2 0 0 1 2-2h10" /></svg>
              {{ copied ? 'Copied' : 'Copy user ID' }}
            </button>
            <button type="button" @click="handleLogout"
              class="flex h-11 items-center justify-center gap-2 rounded-[14px] border border-rose-400/25 bg-rose-500/[0.06] text-sm font-medium text-rose-300 transition hover:bg-rose-500/10">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" /><path d="M16 17l5-5-5-5M21 12H9" /></svg>
              Log out
            </button>
          </div>
        </div>
      </aside>

      <div class="flex min-w-0 flex-1 basis-[560px] flex-col gap-5">
        <!-- Balance -->
        <section class="relative overflow-hidden rounded-[28px] px-8 py-7 shadow-hero"
          :class="auth.isAdmin ? 'bg-gradient-to-r from-cyan-700 via-indigo-500 to-violet-600' : 'bg-cta'">
          <svg width="340" height="340" viewBox="0 0 340 340" fill="none" aria-hidden="true" class="pointer-events-none absolute -right-[70px] -top-[90px]">
            <circle cx="170" cy="170" r="160" stroke="rgba(255,255,255,.14)" />
            <circle cx="170" cy="170" r="120" stroke="rgba(255,255,255,.18)" />
            <circle cx="170" cy="170" r="80" stroke="rgba(255,255,255,.24)" />
            <path d="M170 10a160 160 0 0 1 160 160" stroke="#fff" stroke-width="3" stroke-linecap="round" opacity=".55" />
          </svg>
          <div class="pointer-events-none absolute inset-0 opacity-[0.14]"
            style="background-image: radial-gradient(#fff 1px, transparent 1px); background-size: 14px 14px" />
          <div class="relative flex flex-wrap items-center justify-between gap-5">
            <div>
              <p class="text-xs font-semibold uppercase tracking-[0.12em] text-white/90">Available balance</p>
              <p class="mt-2 flex items-baseline gap-2.5 font-display font-bold text-white">
                <span class="text-6xl leading-none tabular-nums">{{ currentCredits }}</span>
                <span class="text-lg font-medium text-white/90">credits</span>
              </p>
            </div>
            <div class="max-w-[300px]">
              <p class="text-sm text-white/90">Credits power the heavier AI tools.</p>
              <div class="mt-2.5 flex flex-wrap gap-2">
                <span class="rounded-full border border-white/35 bg-white/15 px-3 py-1 text-xs font-medium text-white">Text to image</span>
                <span class="rounded-full border border-white/35 bg-white/15 px-3 py-1 text-xs font-medium text-white">Erase or replace</span>
              </div>
            </div>
          </div>
        </section>

        <div class="flex flex-1 flex-wrap items-stretch gap-5">
          <!-- Add credits -->
          <section class="flex min-w-0 flex-[3_1_380px] flex-col rounded-[28px] border border-white/[0.09] bg-gradient-to-b from-[#22194e]/80 to-[#140e30]/80 p-[26px] shadow-[inset_0_1px_0_rgba(255,255,255,0.06),0_24px_48px_-24px_rgba(0,0,0,0.7)]">
            <div class="flex items-center gap-3">
              <span class="flex h-10 w-10 items-center justify-center rounded-xl border border-brand-400/25 bg-brand-400/10 text-brand-400">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="5" width="20" height="14" rx="3" /><path d="M2 10h20" /></svg>
              </span>
              <div>
                <h2 class="font-display text-[19px] font-semibold text-white">Add credits</h2>
                <p class="text-[13px] text-slate-400">Pick a pack, then check out securely.</p>
              </div>
            </div>

            <div class="mt-5 grid grid-cols-[repeat(auto-fit,minmax(104px,1fr))] gap-3" role="radiogroup" aria-label="Credit packs">
              <button v-for="(p, i) in packs" :key="p.credits" type="button" role="radio" :aria-checked="selected === i"
                class="relative rounded-[18px] border px-3.5 py-4 text-left transition focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-400"
                :class="selected === i
                  ? 'border-brand-400 bg-brand-400/10 shadow-[0_0_22px_-4px_rgba(200,30,122,0.5)]'
                  : 'border-white/10 bg-white/[0.03] hover:border-white/30'"
                @click="selected = i">
                <span class="absolute right-2.5 top-2.5 flex h-[18px] w-[18px] items-center justify-center rounded-full border transition"
                  :class="selected === i ? 'border-brand-400 bg-brand-400 text-surface-950' : 'border-white/20'">
                  <svg v-if="selected === i" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12l5 5L20 7" /></svg>
                </span>
                <span class="block font-display text-3xl font-bold leading-tight text-white">{{ p.credits }}</span>
                <span class="mt-0.5 block text-[13px] text-slate-300">credits</span>
                <span class="mt-3.5 block font-display text-[19px] font-semibold text-white">{{ formatInr(p.price_inr) }}</span>
                <span v-if="noteFor(i)" class="mt-1.5 inline-block rounded-full bg-white/[0.08] px-2 py-0.5 text-[11px] font-medium text-slate-300">{{ noteFor(i) }}</span>
              </button>
            </div>

            <div class="mt-auto pt-5">
              <button :disabled="buying" @click="buy"
                class="h-12 w-full rounded-2xl bg-cta text-sm font-semibold text-white shadow-glow-md transition hover:brightness-110 disabled:opacity-50">
                {{ buying ? 'Opening checkout…' : `Continue to checkout · ${formatInr(selectedPack.price_inr)}` }}
              </button>
              <p v-if="buyError" class="mt-3 rounded-xl bg-rose-500/10 px-3 py-2 text-sm text-rose-300">{{ buyError }}</p>
            </div>
          </section>

          <!-- Security -->
          <section class="flex min-w-0 flex-[2_1_300px] flex-col rounded-[28px] border border-white/[0.09] bg-gradient-to-b from-[#22194e]/80 to-[#140e30]/80 p-[26px] shadow-[inset_0_1px_0_rgba(255,255,255,0.06),0_24px_48px_-24px_rgba(0,0,0,0.7)]">
            <div class="flex items-center gap-3">
              <span class="flex h-10 w-10 items-center justify-center rounded-xl border border-violet-300/30 bg-violet-300/10 text-violet-300">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="11" width="16" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" /></svg>
              </span>
              <div>
                <h2 class="font-display text-[19px] font-semibold text-white">Security</h2>
                <p class="text-[13px] text-slate-400">Change your password.</p>
              </div>
            </div>

            <form class="mt-[18px] flex flex-1 flex-col gap-3" @submit.prevent="changePassword">
              <label class="block text-[13px] font-medium text-slate-300">Current password
                <PasswordInput v-model="oldPassword" required autocomplete="current-password"
                  input-class="mt-1.5 h-[42px] w-full rounded-xl border border-white/10 bg-surface-950 px-3 text-sm text-slate-100 outline-none transition focus:border-brand-400 focus:ring-2 focus:ring-brand-400/20" />
              </label>
              <label class="block text-[13px] font-medium text-slate-300">New password <span class="font-normal text-slate-400">(8+ characters)</span>
                <PasswordInput v-model="newPassword" required :minlength="8" autocomplete="new-password"
                  input-class="mt-1.5 h-[42px] w-full rounded-xl border border-white/10 bg-surface-950 px-3 text-sm text-slate-100 outline-none transition focus:border-brand-400 focus:ring-2 focus:ring-brand-400/20" />
              </label>
              <label class="block text-[13px] font-medium text-slate-300">Confirm new password
                <PasswordInput v-model="confirmPassword" required :minlength="8" autocomplete="new-password"
                  input-class="mt-1.5 h-[42px] w-full rounded-xl border border-white/10 bg-surface-950 px-3 text-sm text-slate-100 outline-none transition focus:border-brand-400 focus:ring-2 focus:ring-brand-400/20" />
              </label>

              <p v-if="message === 'password_changed'" role="status" class="rounded-xl bg-emerald-500/10 px-3 py-2 text-sm text-emerald-300">Password changed.</p>
              <p v-if="error" role="alert" class="rounded-xl bg-rose-500/10 px-3 py-2 text-sm text-rose-300">{{ friendly(error) }}</p>

              <button type="submit" :disabled="saving"
                class="mt-auto h-[46px] rounded-[14px] border border-white/20 bg-white/[0.06] text-sm font-semibold text-white transition hover:bg-white/10 disabled:opacity-50">
                {{ saving ? 'Saving…' : 'Update password' }}
              </button>
            </form>
          </section>
        </div>
      </div>
    </div>
  </div>
</template>
