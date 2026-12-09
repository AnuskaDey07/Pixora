<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { nsfwQueue } from '@/api/admin'
import { useAuthStore } from '@/stores/auth'
import logoImage from '@/assets/logo.png'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

// Admins (and anyone on an /admin page) always get the admin console shell
const isAdminView = computed(() => auth.isAdmin || route.path.startsWith('/admin'))

// Small screens: links live behind a menu button
const menuOpen = ref(false)
watch(() => route.fullPath, () => { menuOpen.value = false })

// Collapse state for desktop
const isCollapsed = ref(false)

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

// UPDATED: Added icons for user links
const links = [
  { to: '/dashboard', label: 'Dashboard', icon: 'M3 12l9-9 9 9M5 10v10h14V10' },
  { to: '/gallery', label: 'Library', icon: 'M4 19.5A2.5 2.5 0 0 1 6.5 17H20M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z' },
  { to: '/editor', label: 'Studio', icon: 'M12 20h9M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z' },
  { to: '/search', label: 'Search', icon: 'M21 21l-6-6m2-5a7 7 0 1 1-14 0 7 7 0 0 1 14 0z' },
]

function handleLogout() {
  auth.logout()
  router.push({ name: 'login' })
}
</script>

<template>
  <!-- ADMIN: sidebar with toggle -->
  <nav v-if="isAdminView" aria-label="Admin"
    :class="isCollapsed ? 'lg:w-20' : 'lg:w-60'"
    class="sticky top-0 z-30 flex flex-col border-b border-slate-800 bg-slate-900/90 p-4 backdrop-blur transition-all duration-300 lg:h-screen lg:shrink-0 lg:gap-5 lg:overflow-y-auto lg:border-b-0 lg:border-r">
    
    <!-- Header -->
    <div class="flex flex-col gap-3">
      <RouterLink to="/admin" class="flex items-center gap-2 px-2 font-display text-2xl font-bold truncate">
        <img :src="logoImage" alt="Pixora Logo" class="h-8 w-8 object-contain" />
        <span v-if="!isCollapsed">Pixora <span class="ml-1 align-middle text-xs font-semibold text-slate-400">Admin</span></span>
      </RouterLink>
      
      <div class="flex items-center justify-end px-2">
        <!-- Toggle Button -->
        <button @click="isCollapsed = !isCollapsed" class="hidden lg:flex items-center justify-center w-8 h-8 rounded-lg border border-slate-700 text-slate-400 hover:text-white hover:bg-white/5 transition">
          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
            <rect width="18" height="18" x="3" y="3" rx="2" ry="2"></rect>
            <line x1="9" x2="9" y1="3" y2="21"></line>
          </svg>
        </button>
        <!-- Mobile Menu Button -->
        <button class="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-700 lg:hidden" :aria-expanded="menuOpen" aria-label="Menu" @click="menuOpen = !menuOpen">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path :d="menuOpen ? 'M6 6l12 12M18 6L6 18' : 'M4 7h16M4 12h16M4 17h16'"/></svg>
        </button>
      </div>
    </div>

    <div class="mt-3 hidden flex-col gap-3 lg:mt-0 lg:flex lg:flex-1 lg:gap-5" :class="menuOpen ? '!flex' : ''">
      <div class="flex flex-col gap-1">
        <RouterLink v-for="l in adminLinks" :key="l.to" :to="l.to"
          class="flex items-center justify-between rounded-lg py-3 text-sm font-medium text-slate-300 hover:bg-white/5 transition-all"
          :class="[isActive(l.to, l.exact) ? '!bg-violet-800/60 !text-white' : '', isCollapsed ? 'justify-center px-0' : 'px-3']"
          :title="isCollapsed ? l.label : ''">
          
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" :class="isCollapsed ? '' : 'mr-3'">
            <path :d="l.icon" />
          </svg>
          
          <span v-if="!isCollapsed" class="flex-1">{{ l.label }}</span>
          
          <span v-if="!isCollapsed && l.badge && pending > 0" class="rounded-full bg-brand-600 px-2 py-0.5 text-[11px] font-bold text-white">{{ pending }}</span>
        </RouterLink>
      </div>

      <div class="flex flex-col gap-1 lg:mt-auto">
        <RouterLink to="/profile" class="px-2 py-2 text-sm font-semibold truncate flex items-center" :class="isCollapsed ? 'justify-center' : ''" :title="auth.user?.email ?? ''">
          <span v-if="!isCollapsed">{{ name }}</span>
          <svg v-else width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path><circle cx="12" cy="7" r="4"></circle></svg>
        </RouterLink>
        
        <button class="px-2 py-2 text-sm text-slate-400 hover:text-white flex items-center" :class="isCollapsed ? 'justify-center' : 'text-left'" @click="handleLogout" :title="isCollapsed ? 'Log out' : ''">
          <span v-if="!isCollapsed">Log out</span>
          <svg v-else width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path><polyline points="16 17 21 12 16 7"></polyline><line x1="21" y1="12" x2="9" y2="12"></line></svg>
        </button>
      </div>
    </div>
  </nav>

  <!-- USER: sidebar with toggle -->
  <nav v-else aria-label="Main"
    :class="isCollapsed ? 'lg:w-20' : 'lg:w-60'"
    class="sticky top-0 z-30 flex flex-col border-b border-slate-800 bg-slate-900/90 p-4 backdrop-blur transition-all duration-300 lg:h-screen lg:shrink-0 lg:gap-5 lg:overflow-y-auto lg:border-b-0 lg:border-r">
    
    <!-- Header -->
    <div class="flex flex-col gap-3">
      <RouterLink to="/dashboard" class="flex items-center gap-2 px-2 font-display text-2xl font-bold truncate">
        <img :src="logoImage" alt="Pixora Logo" class="h-8 w-8 object-contain" />
        <span v-if="!isCollapsed">Pixora</span>
      </RouterLink>
      
      <div class="flex items-center justify-end px-2">
        <!-- Toggle Button -->
        <button @click="isCollapsed = !isCollapsed" class="hidden lg:flex items-center justify-center w-8 h-8 rounded-lg border border-slate-700 text-slate-400 hover:text-white hover:bg-white/5 transition">
          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
            <rect width="18" height="18" x="3" y="3" rx="2" ry="2"></rect>
            <line x1="9" x2="9" y1="3" y2="21"></line>
          </svg>
        </button>
        <!-- Mobile Menu Button -->
        <button class="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-700 lg:hidden" :aria-expanded="menuOpen" aria-label="Menu" @click="menuOpen = !menuOpen">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path :d="menuOpen ? 'M6 6l12 12M18 6L6 18' : 'M4 7h16M4 12h16M4 17h16'"/></svg>
        </button>
      </div>
    </div>

    <div class="mt-3 hidden flex-col gap-3 lg:mt-0 lg:flex lg:flex-1 lg:gap-5" :class="menuOpen ? '!flex' : ''">
      <RouterLink to="/upload" :class="isCollapsed ? 'px-2' : 'px-4'" class="rounded-xl bg-cta py-3 text-center text-sm font-semibold text-white transition-all flex items-center justify-center">
        <svg v-if="isCollapsed" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg>
        <span v-else>+ Upload image</span>
      </RouterLink>

      <div class="flex flex-col gap-1">
        <RouterLink v-for="l in links" :key="l.to" :to="l.to"
          class="flex items-center justify-between rounded-lg py-3 text-sm font-medium text-slate-300 hover:bg-white/5 transition-all"
          :class="[isActive(l.to, true) ? '!bg-violet-800/60 !text-white' : '', isCollapsed ? 'justify-center px-0' : 'px-3']"
          :title="isCollapsed ? l.label : ''">
          
          <!-- UPDATED: Use the icon from the links array -->
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" :class="isCollapsed ? '' : 'mr-3'">
            <path :d="l.icon" />
          </svg>
          
          <span v-if="!isCollapsed" class="flex-1">{{ l.label }}</span>
        </RouterLink>
      </div>

      <div class="flex flex-col gap-3 lg:mt-auto">
        <RouterLink to="/profile" :class="isCollapsed ? 'px-2 py-2' : 'px-4 py-3'" class="rounded-xl border border-slate-700 bg-slate-900 transition-all flex flex-col items-center justify-center">
          <span v-if="!isCollapsed" class="block text-xs text-slate-400 w-full">Credits</span>
          <span v-if="!isCollapsed" class="font-display text-2xl font-semibold text-amber-300 w-full">{{ auth.user?.credits ?? '…' }}</span>
          <span v-if="!isCollapsed" class="ml-2 text-xs text-slate-300 w-full">Top up</span>
          <span v-else class="text-amber-300 font-bold text-sm">{{ auth.user?.credits ?? '…' }}</span>
        </RouterLink>
        
        <RouterLink to="/profile" class="px-2 py-2 text-sm font-semibold truncate flex items-center" :class="isCollapsed ? 'justify-center' : ''" :title="auth.user?.email ?? ''">
          <span v-if="!isCollapsed">{{ name }}</span>
          <svg v-else width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path><circle cx="12" cy="7" r="4"></circle></svg>
        </RouterLink>
        
        <button class="px-2 py-2 text-sm text-slate-400 hover:text-white flex items-center" :class="isCollapsed ? 'justify-center' : 'text-left'" @click="handleLogout" :title="isCollapsed ? 'Log out' : ''">
          <span v-if="!isCollapsed">Log out</span>
          <svg v-else width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path><polyline points="16 17 21 12 16 7"></polyline><line x1="21" y1="12" x2="9" y2="12"></line></svg>
        </button>
      </div>
    </div>
  </nav>
</template>