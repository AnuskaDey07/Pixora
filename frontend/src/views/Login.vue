<script setup lang="ts">
import hero from '@/assets/hero.jpg'
import { ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import PasswordInput from '@/components/PasswordInput.vue'
import GoogleSignIn from '@/components/GoogleSignIn.vue'
import { friendlyError } from '@/composables/friendlyError'

const email = ref('')
const password = ref('')
const localError = ref<string | null>(null)

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

function goOn() {
  router.push((route.query.redirect as string) || '/dashboard')
}

async function submit() {
  localError.value = null
  try {
    await auth.login(email.value, password.value)
    goOn()
  } catch {
    localError.value = auth.error ?? 'login_failed'
  }
}
</script>

<template>
  <div class="grid min-h-screen lg:grid-cols-2">
    <aside class="hidden flex-col justify-between gap-8 bg-[#1a0b3b] p-14 lg:flex">
      <RouterLink to="/" class="font-display text-2xl font-bold">Pixora</RouterLink>
      <h2 class="font-display text-5xl font-bold leading-tight">One studio for every image job.</h2>
      <img :src="hero" alt="Painting of Lord Krishna holding a golden flute" class="w-full max-w-xl rounded-3xl" />
      <p class="text-slate-300">Generate, erase, cut out, dehaze, detect and search.</p>
    </aside>
    <div class="flex items-center justify-center p-6">
    <div class="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900/60 p-8">
      <h1 class="text-2xl font-bold">
        <span class="text-brand-400">Pixora</span>
      </h1>
      <p class="mt-1 text-sm text-slate-400">Sign in to your account</p>

      <form @submit.prevent="submit" class="mt-6 space-y-4">
        <div>
          <label for="login-email" class="block text-xs uppercase tracking-wide text-slate-400">Email</label>
          <input
            id="login-email"
            v-model="email"
            type="email"
            required
            autocomplete="email"
            class="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-brand-500"
          />
        </div>

        <div>
          <label for="login-password" class="block text-xs uppercase tracking-wide text-slate-400">Password</label>
          <PasswordInput id="login-password" v-model="password" required :minlength="8" autocomplete="current-password"
            input-class="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-brand-500" />
        </div>

        <div v-if="route.query.disabled && !localError" role="alert" class="rounded-md bg-amber-500/10 px-3 py-2 text-sm text-amber-200">
          You were signed out because an administrator disabled your account. You can sign in again once it is enabled.
        </div>

        <div v-if="localError" role="alert" class="rounded-md bg-rose-500/10 px-3 py-2 text-sm text-rose-300">
          {{ friendlyError(localError) }}
        </div>

        <button
          type="submit"
          :disabled="auth.loading"
          class="w-full rounded-md bg-cta px-4 py-3 font-medium text-white hover:bg-brand-500 disabled:opacity-50"
        >{{ auth.loading ? 'Signing in…' : 'Sign in' }}</button>
      </form>

      <GoogleSignIn @signed-in="goOn" />

      <p class="mt-4 text-center text-sm text-slate-500">
        No account?
        <RouterLink to="/register" class="text-brand-400 hover:underline">Register</RouterLink>
      </p>
    </div>
    </div>
  </div>
</template>
