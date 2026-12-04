<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { createCheckoutSession } from '@/api/payments'

const auth = useAuthStore()
const router = useRouter()

function handleLogout() {
  auth.logout()
  router.push({ name: 'login' })
}

const showTopUp = ref(false)
const buying = ref(false)
const dropdownRef = ref<HTMLElement | null>(null)

const handleBuy = async (amount: number) => {
  try {
    buying.value = true
    const { session_url } = await createCheckoutSession(amount)
    window.location.href = session_url
  } catch (err) {
    console.error(err)
    alert('Payment failed to initialize')
  } finally {
    buying.value = false
    showTopUp.value = false
  }
}

const closeDropdown = (e: MouseEvent) => {
  if (dropdownRef.value && !dropdownRef.value.contains(e.target as Node)) showTopUp.value = false
}
onMounted(() => document.addEventListener('click', closeDropdown))
onUnmounted(() => document.removeEventListener('click', closeDropdown))
</script>

<template>
  <nav class="border-b border-slate-800 bg-slate-950/80 backdrop-blur relative z-50">
    <div class="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
      <RouterLink :to="auth.isAdmin ? '/admin' : '/gallery'" class="flex items-center gap-2">
        <span class="text-xl font-bold text-brand-400">Pixora</span>
      </RouterLink>

      <!-- ADMIN NAV -->
      <div v-if="auth.isAuthenticated && auth.isAdmin" class="flex items-center gap-5 text-sm">
        <RouterLink to="/admin" class="text-amber-300 hover:text-amber-200 font-medium">Dashboard</RouterLink>
        <RouterLink to="/admin/users" class="text-slate-300 hover:text-white">Users</RouterLink>
        <RouterLink to="/admin/nsfw-queue" class="text-slate-300 hover:text-white">Queue</RouterLink>
        <RouterLink to="/admin/jobs" class="text-slate-300 hover:text-white">Jobs</RouterLink>

        <RouterLink to="/profile" class="text-slate-400 hover:text-white" :title="auth.user?.email ?? ''">
          {{ auth.user?.email?.split('@')[0] ?? 'admin' }}
        </RouterLink>
        <button @click="handleLogout"
          class="rounded-md border border-slate-700 px-3 py-1.5 text-slate-300 hover:border-slate-500 hover:text-white">
          Log out
        </button>
      </div>

      <!-- USER NAV (unchanged) -->
      <div v-else-if="auth.isAuthenticated" class="flex items-center gap-5 text-sm">
        <RouterLink to="/gallery" class="text-slate-300 hover:text-white">Gallery</RouterLink>
        <RouterLink to="/upload" class="text-slate-300 hover:text-white">Upload</RouterLink>
        <RouterLink to="/editor" class="text-slate-300 hover:text-white">Editor</RouterLink>
        <RouterLink to="/search" class="text-slate-300 hover:text-white">Search</RouterLink>

        <div class="relative" ref="dropdownRef">
          <button @click="showTopUp = !showTopUp"
            class="flex items-center gap-2 font-medium text-indigo-400 bg-indigo-500/10 px-3 py-1.5 rounded-full border border-indigo-500/20 hover:bg-indigo-500/20 transition"
            title="Available Credits">
            {{ auth.user?.credits ?? 0 }} <span class="text-xs">✨</span>
            <svg class="w-4 h-4 ml-1 opacity-70" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"></path>
            </svg>
          </button>

          <Transition enter-active-class="transition duration-200 ease-out"
            enter-from-class="transform scale-95 opacity-0" enter-to-class="transform scale-100 opacity-100"
            leave-active-class="transition duration-75 ease-in" leave-from-class="transform scale-100 opacity-100"
            leave-to-class="transform scale-95 opacity-0">
            <div v-if="showTopUp"
              class="absolute right-0 mt-3 w-56 rounded-xl border border-slate-700/50 bg-slate-900/90 backdrop-blur-xl shadow-2xl overflow-hidden z-[100]">
              <div class="px-4 py-3 text-xs font-bold text-slate-400 uppercase tracking-wider bg-slate-800/50 border-b border-slate-700/50">
                Top Up Credits
              </div>
              <div class="p-2 space-y-1">
                <button @click="handleBuy(100)" :disabled="buying"
                  class="w-full text-left px-3 py-2 rounded-lg text-sm text-slate-200 hover:bg-indigo-500/20 hover:text-indigo-300 transition flex justify-between items-center disabled:opacity-50 group">
                  <span class="font-medium">100 Credits</span>
                  <span class="text-xs text-slate-500 group-hover:text-indigo-400">$1.00</span>
                </button>
                <button @click="handleBuy(500)" :disabled="buying"
                  class="w-full text-left px-3 py-2 rounded-lg text-sm text-slate-200 hover:bg-indigo-500/20 hover:text-indigo-300 transition flex justify-between items-center disabled:opacity-50 group">
                  <span class="font-medium">500 Credits</span>
                  <span class="text-xs text-slate-500 group-hover:text-indigo-400">$5.00</span>
                </button>
                <button @click="handleBuy(1000)" :disabled="buying"
                  class="w-full text-left px-3 py-2 rounded-lg text-sm text-slate-200 hover:bg-indigo-500/20 hover:text-indigo-300 transition flex justify-between items-center disabled:opacity-50 group">
                  <span class="font-medium">1000 Credits</span>
                  <span class="text-xs text-slate-500 group-hover:text-indigo-400">$10.00</span>
                </button>
              </div>
            </div>
          </Transition>
        </div>

        <RouterLink to="/profile" class="text-slate-400 hover:text-white" :title="auth.user?.email ?? ''">
          {{ auth.user?.email?.split('@')[0] ?? 'profile' }}
        </RouterLink>
        <button @click="handleLogout"
          class="rounded-md border border-slate-700 px-3 py-1.5 text-slate-300 hover:border-slate-500 hover:text-white">
          Log out
        </button>
      </div>

      <!-- GUEST -->
      <div v-else class="flex items-center gap-5 text-sm">
        <RouterLink to="/login" class="text-slate-300 hover:text-white">Log in</RouterLink>
        <RouterLink to="/register" class="rounded-md bg-brand-600 px-3 py-1.5 text-white hover:bg-brand-500">
          Sign up
        </RouterLink>
      </div>
    </div>
  </nav>
</template>