<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'
import { googleClientId } from '@/api/auth'
import { useAuthStore } from '@/stores/auth'
import { friendlyError } from '@/composables/friendlyError'

const emit = defineEmits<{ 'signed-in': [] }>()

const auth = useAuthStore()
const enabled = ref(false)
const slot = ref<HTMLElement | null>(null)
const error = ref<string | null>(null)

const SCRIPT_URL = 'https://accounts.google.com/gsi/client'

// Google's script is loaded once, and only when sign-in is configured.
function loadScript(): Promise<void> {
  if ((window as any).google?.accounts?.id) return Promise.resolve()
  return new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = SCRIPT_URL
    script.async = true
    script.onload = () => resolve()
    script.onerror = () => { script.remove(); reject(new Error('gsi_load_failed')) }
    document.head.appendChild(script)
  })
}

async function onCredential(response: { credential: string }) {
  error.value = null
  try {
    await auth.loginWithGoogle(response.credential)
    emit('signed-in')
  } catch {
    error.value = auth.error ?? 'login_failed'
  }
}

onMounted(async () => {
  try {
    const clientId = await googleClientId()
    if (!clientId) return
    await loadScript()
    enabled.value = true
    await nextTick()
    if (!slot.value) return // the page was left while loading
    const id = (window as any).google.accounts.id
    id.initialize({ client_id: clientId, callback: onCredential })
    id.renderButton(slot.value, {
      theme: 'filled_black',
      size: 'large',
      text: 'continue_with',
      width: Math.min(400, slot.value.clientWidth),
    })
  } catch {
    enabled.value = false // offline or blocked: email sign-in still works
  }
})
</script>

<template>
  <div v-if="enabled" class="mt-4 space-y-3">
    <div class="flex items-center gap-3 text-xs uppercase text-slate-500">
      <span class="h-px flex-1 bg-slate-800"></span>or<span class="h-px flex-1 bg-slate-800"></span>
    </div>
    <div ref="slot" class="flex justify-center"></div>
    <div v-if="error" role="alert" class="rounded-md bg-rose-500/10 px-3 py-2 text-sm text-rose-300">
      {{ friendlyError(error) }}
    </div>
  </div>
</template>
