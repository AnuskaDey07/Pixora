<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import PasswordInput from '@/components/PasswordInput.vue'
import { api } from '@/api/client'
import { createCheckoutSession } from '@/api/payments'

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

const packs = [
  { credits: 100, price: '$1', note: 'Try it out' },
  { credits: 500, price: '$5', note: 'Most popular' },
  { credits: 1000, price: '$10', note: 'Best value' },
]
const selected = ref(1)

const name = computed(() => auth.user?.email?.split('@')[0] ?? '')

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
    const { session_url } = await createCheckoutSession(packs[selected.value].credits)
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

onMounted(async () => {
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
  <div class="relative mx-auto max-w-3xl space-y-5 px-4 py-8 sm:px-6">
    <Transition enter-active-class="transition duration-300 ease-out" enter-from-class="-translate-y-4 opacity-0"
      enter-to-class="translate-y-0 opacity-100" leave-active-class="transition duration-200 ease-in"
      leave-from-class="translate-y-0 opacity-100" leave-to-class="-translate-y-4 opacity-0">
      <div v-if="showToast"
        class="fixed left-1/2 top-4 z-50 w-full max-w-md -translate-x-1/2 rounded-xl border border-emerald-400/30 bg-emerald-900/90 px-4 py-3 shadow-lg backdrop-blur">
        <p class="text-sm font-semibold text-emerald-100">Payment successful</p>
        <p class="text-xs text-emerald-300">Your credits will show up in a moment.</p>
      </div>
    </Transition>

    <!-- Hero -->
    <section class="flex flex-wrap items-center justify-between gap-6 rounded-3xl bg-cta p-7 text-white shadow-hero">
      <div class="min-w-0">
        <h1 class="truncate font-display text-3xl font-bold">{{ name }}</h1>
        <p class="mt-1 break-all text-sm text-white/80">{{ auth.user?.email }}</p>
        <p v-if="auth.user?.created_at" class="mt-1 text-xs text-white/70">
          Member since {{ new Date(auth.user.created_at).toLocaleDateString() }}
          <span v-if="auth.isAdmin" class="ml-2 rounded-full bg-white/20 px-2 py-0.5">admin</span>
        </p>
        <button class="mt-4 rounded-xl border border-white/40 px-4 py-2 text-sm hover:bg-white/10" @click="copyId">
          {{ copied ? 'Copied' : 'Copy user ID' }}
        </button>
      </div>
      <div class="text-right">
        <div class="font-display text-6xl font-bold leading-none">{{ currentCredits }}</div>
        <div class="mt-1 text-sm text-white/80">credits available</div>
      </div>
    </section>

    <!-- Add credits -->
    <section class="rounded-3xl border border-white/10 bg-surface-900/70 p-6 backdrop-blur">
      <h2 class="font-display text-xl font-semibold text-white">Add credits</h2>
      <p class="mt-1 text-sm text-slate-400">Credits power the heavier AI tools like Text to image and Erase or replace.</p>
      <div class="mt-4 grid gap-3 sm:grid-cols-3">
        <button v-for="(p, i) in packs" :key="p.credits" @click="selected = i"
          class="rounded-2xl border-2 p-4 text-left transition"
          :class="selected === i ? 'border-brand-400 bg-brand-400/10' : 'border-white/10 hover:border-white/30'">
          <span class="block font-display text-2xl font-bold text-white">{{ p.credits }}</span>
          <span class="block text-sm text-slate-300">credits for {{ p.price }}</span>
          <span class="mt-1 block text-xs text-slate-500">{{ p.note }}</span>
        </button>
      </div>
      <button :disabled="buying" @click="buy"
        class="mt-4 h-12 w-full rounded-2xl bg-cta text-sm font-semibold text-white shadow-glow-md transition hover:brightness-110 disabled:opacity-50">
        {{ buying ? 'Opening checkout…' : 'Continue to checkout' }}
      </button>
      <p v-if="buyError" class="mt-3 rounded-lg bg-rose-500/10 px-3 py-2 text-sm text-rose-300">{{ buyError }}</p>
    </section>

    <!-- Password -->
    <section class="rounded-3xl border border-white/10 bg-surface-900/70 p-6 backdrop-blur">
      <h2 class="font-display text-xl font-semibold text-white">Change password</h2>
      <form class="mt-4 space-y-3" @submit.prevent="changePassword">
        <label class="block text-sm text-slate-400">Current password
          <PasswordInput v-model="oldPassword" required autocomplete="current-password"
            input-class="mt-1 h-11 w-full rounded-xl border border-white/10 bg-surface-950 px-3 text-sm text-slate-100 outline-none focus:border-brand-400" />
        </label>
        <label class="block text-sm text-slate-400">New password (8+ characters)
          <PasswordInput v-model="newPassword" required :minlength="8" autocomplete="new-password"
            input-class="mt-1 h-11 w-full rounded-xl border border-white/10 bg-surface-950 px-3 text-sm text-slate-100 outline-none focus:border-brand-400" />
        </label>
        <label class="block text-sm text-slate-400">Confirm new password
          <PasswordInput v-model="confirmPassword" required :minlength="8" autocomplete="new-password"
            input-class="mt-1 h-11 w-full rounded-xl border border-white/10 bg-surface-950 px-3 text-sm text-slate-100 outline-none focus:border-brand-400" />
        </label>
        <p v-if="message === 'password_changed'" class="rounded-lg bg-emerald-500/10 px-3 py-2 text-sm text-emerald-300">
          Password changed.
        </p>
        <p v-if="error" class="rounded-lg bg-rose-500/10 px-3 py-2 text-sm text-rose-300">{{ friendly(error) }}</p>
        <button type="submit" :disabled="saving"
          class="h-11 rounded-xl border border-white/20 px-5 text-sm font-semibold text-white hover:bg-white/10 disabled:opacity-50">
          {{ saving ? 'Saving…' : 'Update password' }}
        </button>
      </form>
    </section>

    <button class="px-2 py-3 text-sm text-rose-300 hover:text-rose-200" @click="handleLogout">Log out</button>
  </div>
</template>
