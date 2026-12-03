<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { api } from '@/api/client'
import { createCheckoutSession } from '@/api/payments';

const auth = useAuthStore()

const oldPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const saving = ref(false)
const message = ref<string | null>(null)
const error = ref<string | null>(null)
const buying = ref(false);
const showToast = ref(false);

async function changePassword() {
  message.value = null
  error.value = null

  if (newPassword.value !== confirmPassword.value) {
    error.value = 'passwords_do_not_match'
    return
  }
  if (newPassword.value.length < 8) {
    error.value = 'password_too_short'
    return
  }
  if (oldPassword.value === newPassword.value) {
    error.value = 'same_password'
    return
  }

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

const handleBuyCredits = async (amount: number) => {
  try {
    buying.value = true;
    const { session_url } = await createCheckoutSession(amount);
    // Redirect user to Stripe Checkout
    window.location.href = session_url;
  } catch (err: any) {
    console.error('Failed to create checkout session', err);
    alert(err.response?.data?.error || 'Payment failed to initialize.');
  } finally {
    buying.value = false;
  }
};

onMounted(async () => {
  // Refetch user data to get updated credits
  await auth.bootstrap();
  
  if (window.location.search.includes('success=true')) {
    showToast.value = true;
    // Clean URL so refreshing doesn't show the toast again
    window.history.replaceState({}, document.title, window.location.pathname);
    
    // Auto-hide toast after 5 seconds
    setTimeout(() => {
      showToast.value = false;
    }, 5000);
  }
});
</script>

<template>
  <div class="mx-auto max-w-2xl px-6 py-8 relative">
    
    <!-- Sophisticated Toast Notification -->
    <Transition
      enter-active-class="transition duration-300 ease-out"
      enter-from-class="transform translate-y-[-1rem] opacity-0"
      enter-to-class="transform translate-y-0 opacity-100"
      leave-active-class="transition duration-200 ease-in"
      leave-from-class="transform translate-y-0 opacity-100"
      leave-to-class="transform translate-y-[-1rem] opacity-0"
    >
      <div v-if="showToast" class="absolute top-0 left-0 right-0 z-50 mx-auto w-full max-w-md">
        <div class="flex items-center gap-3 rounded-lg border border-emerald-500/30 bg-emerald-900/80 px-4 py-3 shadow-lg backdrop-blur-md">
          <div class="flex h-8 w-8 items-center justify-center rounded-full bg-emerald-500/20 text-emerald-400">
            <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" />
            </svg>
          </div>
          <div>
            <p class="text-sm font-medium text-emerald-100">Payment Successful</p>
            <p class="text-xs text-emerald-300">Your credits have been added.</p>
          </div>
        </div>
      </div>
    </Transition>

    <h1 class="text-2xl font-bold">Profile</h1>
    <p class="mt-1 text-sm text-slate-400">Account details and security.</p>

    <!-- Account info -->
    <section class="mt-6 rounded-lg border border-slate-800 bg-slate-900/50 p-6">
      <h2 class="text-sm uppercase tracking-wide text-slate-500">Account</h2>
      <dl class="mt-4 grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
        <div>
          <dt class="text-slate-500">Email</dt>
          <dd class="mt-0.5 text-slate-200">{{ auth.user?.email }}</dd>
        </div>
        <div>
          <dt class="text-slate-500">Role</dt>
          <dd class="mt-0.5">
            <span
              class="rounded-full px-2 py-0.5 text-xs"
              :class="auth.isAdmin
                ? 'bg-amber-500/20 text-amber-300'
                : 'bg-slate-700/50 text-slate-300'"
            >{{ auth.user?.role }}</span>
          </dd>
        </div>
        <!-- Credits Display -->
        <div>
          <dt class="text-slate-500">Available Credits</dt>
          <dd class="mt-0.5 font-semibold text-indigo-400">
            {{ auth.user?.credits ?? 0 }} ✨
          </dd>
        </div>
        <div>
          <dt class="text-slate-500">User ID</dt>
          <dd class="mt-0.5 font-mono text-xs text-slate-400">{{ auth.user?.id }}</dd>
        </div>
        <div v-if="auth.user?.created_at">
          <dt class="text-slate-500">Member since</dt>
          <dd class="mt-0.5 text-slate-200">{{ new Date(auth.user.created_at).toLocaleDateString() }}</dd>
        </div>
      </dl>
    </section>

    <!-- Buy Credits -->
    <section class="mt-6 rounded-lg border border-indigo-900/50 bg-indigo-900/10 p-6 relative overflow-hidden">
      <div class="absolute -right-10 -top-10 h-32 w-32 rounded-full bg-indigo-500/20 blur-3xl"></div>
      <h2 class="text-sm uppercase tracking-wide text-indigo-400">Top up Credits</h2>
      <p class="mt-1 text-sm text-slate-400">Power your heavy ML features like Text-to-Image and Inpainting.</p>
      
      <div class="mt-4 flex flex-wrap gap-4">
        <button 
          @click="handleBuyCredits(100)" 
          :disabled="buying"
          class="flex-1 rounded-md border border-indigo-500/50 bg-indigo-600/20 px-4 py-3 text-sm font-medium text-indigo-200 transition hover:bg-indigo-600/40 disabled:opacity-50"
        >
          <div class="text-lg font-bold text-white">100 Credits</div>
          <div class="text-xs text-indigo-300">$1.00</div>
        </button>
        <button 
          @click="handleBuyCredits(500)" 
          :disabled="buying"
          class="flex-1 rounded-md border border-indigo-500/50 bg-indigo-600/20 px-4 py-3 text-sm font-medium text-indigo-200 transition hover:bg-indigo-600/40 disabled:opacity-50"
        >
          <div class="text-lg font-bold text-white">500 Credits</div>
          <div class="text-xs text-indigo-300">$5.00</div>
        </button>
        <button 
          @click="handleBuyCredits(1000)" 
          :disabled="buying"
          class="flex-1 rounded-md border border-indigo-500/50 bg-indigo-600/20 px-4 py-3 text-sm font-medium text-indigo-200 transition hover:bg-indigo-600/40 disabled:opacity-50"
        >
          <div class="text-lg font-bold text-white">1000 Credits</div>
          <div class="text-xs text-indigo-300">$10.00</div>
        </button>
      </div>
    </section>

    <!-- Change password -->
    <section class="mt-6 rounded-lg border border-slate-800 bg-slate-900/50 p-6">
      <h2 class="text-sm uppercase tracking-wide text-slate-500">Change password</h2>

      <form @submit.prevent="changePassword" class="mt-4 space-y-3">
        <div>
          <label class="block text-xs text-slate-400">Current password</label>
          <input
            v-model="oldPassword"
            type="password"
            required
            autocomplete="current-password"
            class="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label class="block text-xs text-slate-400">New password</label>
          <input
            v-model="newPassword"
            type="password"
            required
            minlength="8"
            autocomplete="new-password"
            class="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label class="block text-xs text-slate-400">Confirm new password</label>
          <input
            v-model="confirmPassword"
            type="password"
            required
            minlength="8"
            autocomplete="new-password"
            class="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
          />
        </div>

        <div v-if="message === 'password_changed'" class="rounded-md bg-emerald-500/10 px-3 py-2 text-sm text-emerald-300">
          Password changed successfully.
        </div>
        <div v-if="error" class="rounded-md bg-rose-500/10 px-3 py-2 text-sm text-rose-300">
          {{ error }}
        </div>

        <button
          type="submit"
          :disabled="saving"
          class="rounded-md bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-500 disabled:opacity-50"
        >{{ saving ? 'Saving…' : 'Change password' }}</button>
      </form>
    </section>
  </div>
</template>