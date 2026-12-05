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

const adminLinks = [
  { to: '/admin', label: 'Overview', exact: true, icon: 'M3 12l9-9 9 9M5 10v10h14V10' },
  { to: '/admin/users', label: 'Users', exact: false, icon: 'M17 21v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8M21 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75' },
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
  <!-- ADMIN: console sidebar -->
  <nav v-if="isAdminView" aria-label="Admin"
    class="flex flex-wrap items-center gap-3 border-b border-amber-400/20 bg-[#0a0618]/90 p-4 backdrop-blur lg:sticky lg:top-0 lg:h-screen lg:w-64 lg:shrink-0 lg:flex-col lg:flex-nowrap lg:items-stretch lg:gap-5 lg:overflow-y-auto lg:border-b-0 lg:border-r">
    <RouterLink to="/admin" class="flex items-center gap-2 px-2">
      <span class="font-display text-2xl font-bold">Pixora</span>
      <span class="rounded-md bg-amber-400/15 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-widest text-amber-300">Admin</span>
    </RouterLink>

    <div class="flex flex-wrap gap-1 lg:flex-col">
      <p class="hidden px-3 pb-1 text-[10px] font-semibold uppercase tracking-widest text-slate-500 lg:block">Console</p>
      <RouterLink v-for="l in adminLinks" :key="l.to" :to="l.to"
        class="flex items-center justify-between gap-3 rounded-xl px-3 py-3 text-sm font-medium text-slate-300 transition hover:bg-white/5"
        :class="isActive(l.to, l.exact) ? '!bg-amber-400/15 !text-amber-200 shadow-[inset_3px_0_0_0_#fbbf24]' : ''">
        <span class="flex items-center gap-3">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="l.icon" /></svg>
          {{ l.label }}
        </span>
        <span v-if="l.badge && pending > 0" class="rounded-full bg-rose-500 px-2 py-0.5 text-[11px] font-bold text-white">{{ pending }}</span>
      </RouterLink>
    </div>

    <div class="ml-auto flex flex-wrap items-center gap-3 lg:ml-0 lg:mt-auto lg:flex-col lg:items-stretch">
      <RouterLink to="/profile" class="rounded-xl border border-white/10 bg-white/5 px-4 py-3 transition hover:bg-white/10">
        <span class="block text-[11px] text-slate-400">Signed in as</span>
        <span class="block truncate text-sm font-semibold" :title="auth.user?.email ?? ''">{{ name }}</span>
      </RouterLink>
      <button class="px-2 py-2 text-left text-sm text-slate-400 hover:text-white" @click="handleLogout">Log out</button>
    </div>
  </nav>

  <!-- USER: sidebar -->
  <nav v-else aria-label="Main"
    class="flex flex-wrap items-center gap-3 border-b border-slate-800 bg-slate-900/60 p-4 backdrop-blur lg:sticky lg:top-0 lg:h-screen lg:w-60 lg:shrink-0 lg:flex-col lg:flex-nowrap lg:items-stretch lg:gap-5 lg:overflow-y-auto lg:border-b-0 lg:border-r">
    <RouterLink to="/dashboard" class="px-2 font-display text-2xl font-bold">Pixora</RouterLink>

    <RouterLink to="/upload" class="rounded-xl bg-cta px-4 py-3 text-center text-sm font-semibold text-white">
      + Upload image
    </RouterLink>

    <div class="flex flex-wrap gap-1 lg:flex-col">
      <RouterLink v-for="l in links" :key="l.to" :to="l.to"
        class="rounded-lg px-3 py-3 text-sm font-medium text-slate-300 hover:bg-white/5"
        active-class="!bg-violet-800/60 !text-white">{{ l.label }}</RouterLink>
          </div>

    <div class="ml-auto flex flex-wrap items-center gap-3 lg:ml-0 lg:mt-auto lg:flex-col lg:items-stretch">
      <RouterLink to="/profile" class="rounded-xl border border-slate-700 bg-slate-900 px-4 py-3">
        <span class="block text-xs text-slate-400">Credits</span>
        <span class="font-display text-2xl font-semibold text-amber-300">{{ auth.user?.credits ?? 0 }}</span>
        <span class="ml-2 text-xs text-slate-300">Top up</span>
      </RouterLink>
      <RouterLink to="/profile" class="px-2 py-2 text-sm font-semibold" :title="auth.user?.email ?? ''">{{ name }}</RouterLink>
      <button class="px-2 py-2 text-left text-sm text-slate-400 hover:text-white" @click="handleLogout">Log out</button>
    </div>
  </nav>
</template>
