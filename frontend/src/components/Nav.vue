<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { nsfwQueue } from '@/api/admin'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

// Admins (and anyone on an /admin page) always get the admin console shell
const isAdminView = computed(() => auth.isAdmin || route.path.startsWith('/admin'))

// Small screens: links live behind a menu button
const menuOpen = ref(false)
watch(() => route.fullPath, () => { menuOpen.value = false })

const adminLinks = [
  { to: '/admin', label: 'Overview', exact: true, icon: 'M3 12l9-9 9 9M5 10v10h14V10' },
  { to: '/admin/users', label: 'People', exact: false, icon: 'M17 21v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8M21 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75' },
  { to: '/admin/nsfw-queue', label: 'Review queue', exact: false, icon: 'M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z', badge: true },
  { to: '/admin/jobs', label: 'Jobs', exact: false, icon: 'M13 2L3 14h8l-1 8 10-12h-8z' },
]

function isActive(to: string, exact: boolean) {
  return exact ? route.path === to : route.path.startsWith(to)
}

const pending = ref(0)
async function loadPending() {
  if (!isAdminView.value) return
  try { pending.value = (await nsfwQueue()).count ?? 0 } catch { /* badge is optional */ }
}
onMounted(loadPending)
watch(() => route.path, loadPending)
const name = computed(() => auth.user?.email?.split('@')[0] ?? 'profile')

const links = [
  { to: '/dashboard', label: 'Dashboard' },
  { to: '/gallery', label: 'Library' },
  { to: '/editor', label: 'Studio' },
  { to: '/search', label: 'Search' },
]

function handleLogout() {
  auth.logout()
  router.push({ name: 'login' })
}
</script>

<template>
  <!-- ADMIN: same sidebar, admin links -->
  <nav v-if="isAdminView" aria-label="Admin"
    class="sticky top-0 z-30 flex flex-col border-b border-slate-800 bg-slate-900/90 p-4 backdrop-blur lg:h-screen lg:w-60 lg:shrink-0 lg:gap-5 lg:overflow-y-auto lg:border-b-0 lg:border-r">
    <div class="flex items-center justify-between">
      <RouterLink to="/admin" class="px-2 font-display text-2xl font-bold">
        Pixora <span class="ml-1 align-middle text-xs font-semibold text-slate-400">Admin</span>
      </RouterLink>
      <button class="flex h-11 w-11 items-center justify-center rounded-xl border border-slate-700 lg:hidden" :aria-expanded="menuOpen" aria-label="Menu" @click="menuOpen = !menuOpen">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path :d="menuOpen ? 'M6 6l12 12M18 6L6 18' : 'M4 7h16M4 12h16M4 17h16'"/></svg>
      </button>
    </div>

    <div class="mt-3 hidden flex-col gap-3 lg:mt-0 lg:flex lg:flex-1 lg:gap-5" :class="menuOpen ? '!flex' : ''">
      <div class="flex flex-col gap-1">
        <RouterLink v-for="l in adminLinks" :key="l.to" :to="l.to"
          class="flex items-center justify-between rounded-lg px-3 py-3 text-sm font-medium text-slate-300 hover:bg-white/5"
          :class="isActive(l.to, l.exact) ? '!bg-violet-800/60 !text-white' : ''">
          {{ l.label }}
          <span v-if="l.badge && pending > 0" class="rounded-full bg-brand-600 px-2 py-0.5 text-[11px] font-bold text-white">{{ pending }}</span>
        </RouterLink>
      </div>

      <div class="flex flex-col gap-1 lg:mt-auto">
        <RouterLink to="/profile" class="px-2 py-2 text-sm font-semibold" :title="auth.user?.email ?? ''">{{ name }}</RouterLink>
        <button class="px-2 py-2 text-left text-sm text-slate-400 hover:text-white" @click="handleLogout">Log out</button>
      </div>
    </div>
  </nav>

  <!-- USER: sidebar -->
  <nav v-else aria-label="Main"
    class="sticky top-0 z-30 flex flex-col border-b border-slate-800 bg-slate-900/90 p-4 backdrop-blur lg:h-screen lg:w-60 lg:shrink-0 lg:gap-5 lg:overflow-y-auto lg:border-b-0 lg:border-r">
    <div class="flex items-center justify-between">
      <RouterLink to="/dashboard" class="px-2 font-display text-2xl font-bold">Pixora</RouterLink>
      <div class="flex items-center gap-2 lg:hidden">
        <RouterLink to="/profile" class="rounded-lg border border-slate-700 px-3 py-2 text-sm font-semibold text-amber-300" aria-label="Credits">{{ auth.user?.credits ?? '…' }}</RouterLink>
        <button class="flex h-11 w-11 items-center justify-center rounded-xl border border-slate-700" :aria-expanded="menuOpen" aria-label="Menu" @click="menuOpen = !menuOpen">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path :d="menuOpen ? 'M6 6l12 12M18 6L6 18' : 'M4 7h16M4 12h16M4 17h16'"/></svg>
        </button>
      </div>
    </div>

    <div class="mt-3 hidden flex-col gap-3 lg:mt-0 lg:flex lg:flex-1 lg:gap-5" :class="menuOpen ? '!flex' : ''">
      <RouterLink to="/upload" class="rounded-xl bg-cta px-4 py-3 text-center text-sm font-semibold text-white">
        + Upload image
      </RouterLink>

      <div class="flex flex-col gap-1">
        <RouterLink v-for="l in links" :key="l.to" :to="l.to"
          class="rounded-lg px-3 py-3 text-sm font-medium text-slate-300 hover:bg-white/5"
          active-class="!bg-violet-800/60 !text-white">{{ l.label }}</RouterLink>
      </div>

      <div class="flex flex-col gap-3 lg:mt-auto">
        <RouterLink to="/profile" class="rounded-xl border border-slate-700 bg-slate-900 px-4 py-3">
          <span class="block text-xs text-slate-400">Credits</span>
          <span class="font-display text-2xl font-semibold text-amber-300">{{ auth.user?.credits ?? '…' }}</span>
          <span class="ml-2 text-xs text-slate-300">Top up</span>
        </RouterLink>
        <RouterLink to="/profile" class="px-2 py-2 text-sm font-semibold" :title="auth.user?.email ?? ''">{{ name }}</RouterLink>
        <button class="px-2 py-2 text-left text-sm text-slate-400 hover:text-white" @click="handleLogout">Log out</button>
      </div>
    </div>
  </nav>
</template>
