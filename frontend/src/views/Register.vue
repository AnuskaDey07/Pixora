<script setup lang="ts">
import hero from '@/assets/hero.jpg'
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { notify } from '@/composables/useToast'
import OtpInput from '@/components/OtpInput.vue'
import PasswordInput from '@/components/PasswordInput.vue'
import { friendlyError } from '@/composables/friendlyError'
import GoogleSignIn from '@/components/GoogleSignIn.vue'

const email = ref('')
const password = ref('')
const localError = ref<string | null>(null)
const showOtpModal = ref(false)
const otpCode = ref('')
const isVerifying = ref(false)
const isSendingOtp = ref(false)
const successMessage = ref<string | null>(null)

const auth = useAuthStore()
const router = useRouter()

async function handleInitialSubmit() {
  localError.value = null; isSendingOtp.value = true
  try {
    const res = await fetch('/api/auth/send-otp', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: email.value })
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) { localError.value = res.status === 429 ? 'too_many_attempts' : data.error?.startsWith('email_failed') ? 'otp_send_failed' : data.error || 'otp_send_failed'; return }
    showOtpModal.value = true
    notify(`We sent a 6-digit code to ${email.value}`, { kind: 'success' })
  } catch (err) {
    localError.value = 'Network Error'
  } finally { isSendingOtp.value = false }
}

async function handleVerifyOtp() {
  if (isVerifying.value || otpCode.value.length !== 6) return
  isVerifying.value = true; localError.value = null
  try {
    const res = await fetch('/api/auth/register-with-otp', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: email.value, password: password.value, otp: otpCode.value })
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      localError.value = res.status === 429 ? 'too_many_attempts' : data.error || 'register_failed'
      isVerifying.value = false; return
    }
    successMessage.value = "Email verified! Account created successfully."
    setTimeout(async () => {
      try { await auth.login(email.value, password.value); router.push('/dashboard') } 
      catch { router.push('/login') }
    }, 2500)
  } catch (err) {
    localError.value = 'register_failed'; isVerifying.value = false
  }
}

async function resendOtp() {
  localError.value = null
  try {
    const res = await fetch('/api/auth/resend-otp', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: email.value })
    })
    
    if (res.ok) {
      notify('A new OTP has been sent to your email.', { kind: 'success' })
      otpCode.value = ''
    } else {
      const d = await res.json().catch(() => ({}))
      localError.value = res.status === 429 ? 'too_many_attempts' : 'otp_send_failed'
    }
  } catch {
    localError.value = 'otp_send_failed'
  }
}

function cancelOtp() { showOtpModal.value = false; otpCode.value = ''; localError.value = null }
</script>

<template>
  <div class="grid min-h-screen lg:grid-cols-2">
    <aside class="hidden flex-col justify-between gap-8 bg-[#1a0b3b] p-14 lg:flex">
      <RouterLink to="/" class="font-display text-2xl font-bold">Pixora</RouterLink>
      <h2 class="font-display text-5xl font-bold leading-tight">One studio for every image job.</h2>
      <img :src="hero" class="w-full max-w-xl rounded-3xl" />
      <p class="text-slate-300">Generate, erase, cut out, dehaze, detect and search.</p>
    </aside>
    <div class="flex items-center justify-center p-6">
      <div class="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900/60 p-8">
        <h1 class="text-2xl font-bold"><span class="text-brand-400">Pixora</span></h1>
        <p class="mt-1 text-sm text-slate-400">Create your account</p>
        <form @submit.prevent="handleInitialSubmit" class="mt-6 space-y-4">
          <div>
            <label for="register-email" class="block text-xs uppercase tracking-wide text-slate-400">Email</label>
            <input id="register-email" v-model="email" type="email" autocomplete="email" required class="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-brand-500" />
          </div>
          <div>
            <label for="register-password" class="block text-xs uppercase tracking-wide text-slate-400">Password</label>
            <PasswordInput id="register-password" v-model="password" required :minlength="8" autocomplete="new-password"
              input-class="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-brand-500" />
            <p class="mt-1 text-xs text-slate-500">At least 8 characters</p>
          </div>
          <div v-if="localError" class="rounded-md bg-rose-500/10 px-3 py-2 text-sm text-rose-300">{{ friendlyError(localError) }}</div>
          <button type="submit" :disabled="isSendingOtp || auth.loading" class="w-full rounded-md bg-cta px-4 py-3 font-medium text-white hover:bg-brand-500 disabled:opacity-50">
            {{ isSendingOtp ? 'Sending code…' : 'Create account' }}
          </button>
        </form>
        <GoogleSignIn @signed-in="router.push('/dashboard')" />
        <p class="mt-4 text-center text-sm text-slate-500">Already have an account? <RouterLink to="/login" class="text-brand-400 hover:underline">Sign in</RouterLink></p>
      </div>
    </div>
  </div>
  <div v-if="showOtpModal" class="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
    <div class="w-full max-w-md rounded-2xl border border-slate-700 bg-slate-900 p-8 shadow-2xl">
      <h2 class="text-center text-2xl font-bold text-white">Verify your email</h2>
      <p class="mt-2 text-center text-sm text-slate-400">Enter the 6-digit code sent to <br/> <span class="font-medium text-brand-400">{{ email }}</span></p>
      <div class="mt-8"><OtpInput v-model="otpCode" @complete="handleVerifyOtp" /></div>
      <div v-if="localError" class="mt-4 rounded-md bg-rose-500/10 px-3 py-2 text-center text-sm text-rose-300">{{ friendlyError(localError) }}</div>
      <div v-if="successMessage" class="mt-4 rounded-md bg-green-500/10 px-3 py-2 text-center text-sm text-green-300">{{ successMessage }}</div>
      <button v-if="!successMessage" @click="handleVerifyOtp" :disabled="isVerifying || otpCode.length !== 6" class="mt-6 w-full rounded-md bg-brand-600 px-4 py-3 font-medium text-white hover:bg-brand-500 disabled:opacity-50">
        {{ isVerifying ? 'Verifying…' : 'Verify Email' }}
      </button>
      <div v-if="!successMessage" class="mt-4 flex items-center justify-between text-sm">
        <button @click="resendOtp" class="text-brand-400 hover:underline">Resend OTP</button>
        <button @click="cancelOtp" class="text-slate-500 hover:text-slate-300">Cancel</button>
      </div>
    </div>
  </div>
</template>