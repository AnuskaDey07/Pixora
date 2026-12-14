<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'
import Nav from '@/components/Nav.vue'
import ToastHost from '@/components/ToastHost.vue'
import { useAuthStore } from '@/stores/auth'
import { ACCOUNT_DISABLED_EVENT, hasToken } from '@/api/client'
import { me } from '@/api/auth'
import { notify } from '@/composables/useToast'
import { usePresence } from '@/composables/usePresence'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const sidebar = computed(() => !route.meta.public)
usePresence()

// When an admin disables this account: warn wherever the user is, then sign them out.
let signingOut = false
function onAccountDisabled() {
  if (signingOut || !hasToken()) return
  signingOut = true
  notify('An administrator disabled your account. You are being signed out.', { kind: 'error', duration: 5500 })
  setTimeout(() => {
    auth.logout()
    router.push({ name: 'login', query: { disabled: '1' } })
    signingOut = false
  }, 6000)
}

// Catch it even if the user is idle: a quiet check every 10 seconds.
let pollTimer: ReturnType<typeof setInterval> | undefined
async function checkAccount() {
  if (!hasToken() || signingOut) return
  try { auth.user = await me() } catch { /* a disabled account is reported by the request interceptor */ }
}

onMounted(() => {
  auth.bootstrap()
  window.addEventListener(ACCOUNT_DISABLED_EVENT, onAccountDisabled)
  pollTimer = setInterval(checkAccount, 10_000)

  // Prevent the browser from opening dropped files when the user
  // misses the drop zone.
  const stop = (e: DragEvent) => { e.preventDefault() }
  window.addEventListener('dragover', stop)
  window.addEventListener('drop', stop)
})

onBeforeUnmount(() => {
  window.removeEventListener(ACCOUNT_DISABLED_EVENT, onAccountDisabled)
  if (pollTimer) clearInterval(pollTimer)
})
</script>

<template>
  <div class="flex min-h-screen flex-col lg:flex-row bg-surface-950 font-sans text-slate-100">
    <Nav v-if="sidebar" />
    <main class="flex-1 overflow-x-hidden" :class="sidebar ? '' : 'w-full'">
      <RouterView />
    </main>
    <ToastHost />
  </div>
</template>