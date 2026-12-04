<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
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
  <!-- ADMIN: top bar -->
  <nav v-if="auth.isAdmin" aria-label="Admin" class="relative z-50 border-b border-slate-800 bg-slate-900/70 backdrop-blur">
    <div class="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-4">
      <RouterLink to="/admin" class="font-display text-xl font-bold">Pixora</RouterLink>
      <div class="flex flex-wrap items-center gap-5 text-sm">
        <RouterLink to="/admin" class="font-medium text-amber-300 hover:text-amber-200">Dashboard</RouterLink>
        <RouterLink to="/admin/users" class="text-slate-300 hover:text-white">Users</RouterLink>
        <RouterLink to="/admin/nsfw-queue" class="text-slate-300 hover:text-white">Queue</RouterLink>
        <RouterLink to="/admin/jobs" class="text-slate-300 hover:text-white">Jobs</RouterLink>
        <RouterLink to="/profile" class="text-slate-400 hover:text-white" :title="auth.user?.email ?? ''">{{ name }}</RouterLink>
        <button class="rounded-md border border-slate-700 px-3 py-1.5 text-slate-300 hover:border-slate-500 hover:text-white"
          @click="handleLogout">Log out</button>
      </div>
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
