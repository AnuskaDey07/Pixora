<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import hero from '@/assets/hero.jpg'
import { hasToken } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { DEFAULT_PACKS, fetchPacks, formatInr, type CreditPack } from '@/api/payments'

const auth = useAuthStore()
const signedIn = computed(() => hasToken())
const appTo = computed(() => (auth.isAdmin ? '/admin' : '/dashboard'))
const appLabel = computed(() => (auth.isAdmin ? 'Open admin console' : 'Open my dashboard'))
const packTo = computed(() => (signedIn.value ? '/profile' : '/register'))

const tools = [
  { title: 'Create', items: ['Text to image', 'Restyle an image', 'Sketch-guided generation'], bg: 'from-[#b5176b] to-[#6d28d9]' },
  { title: 'Edit', items: ['Erase or replace', 'Remove background', 'Dehaze', 'Resize and convert'], bg: 'from-[#075985] to-[#4338ca]' },
  { title: 'Analyze', items: ['Find objects', 'AI-made check', 'Safety check'], bg: 'from-[#047857] to-[#0e7490]' },
  { title: 'Search', items: ['Find by description', 'Find similar images'], bg: 'from-[#b45309] to-[#be185d]' },
]
const steps = [
  { title: '1. Upload', text: 'Drop in a PNG, JPEG or WebP up to 50 MB.', line: 'border-brand-400' },
  { title: '2. Pick a tool', text: 'Adjust a few settings and run it.', line: 'border-brand-400' },
  { title: '3. Download', text: 'Compare with the original and save the result.', line: 'border-emerald-300' },
]
const packs = ref<CreditPack[]>(DEFAULT_PACKS)
onMounted(async () => {
  try { packs.value = await fetchPacks() } catch { /* the built-in list stays */ }
})
</script>

<template>
  <div class="mx-auto max-w-6xl px-6">
    <header class="flex flex-wrap items-center justify-between gap-3 py-5">
      <span class="font-display text-2xl font-bold">Pixora</span>
      <nav class="flex flex-wrap items-center gap-1 text-sm">
        <a href="#tools" class="p-3 text-slate-300 hover:text-white">Tools</a>
        <a href="#pricing" class="p-3 text-slate-300 hover:text-white">Credits</a>
        <RouterLink v-if="signedIn" :to="appTo" class="rounded-xl bg-cta px-5 py-3 font-semibold text-white">{{ appLabel }}</RouterLink>
        <template v-else>
          <RouterLink to="/login" class="p-3">Sign in</RouterLink>
          <RouterLink to="/register" class="rounded-xl bg-cta px-5 py-3 font-semibold text-white">Get started</RouterLink>
        </template>
      </nav>
    </header>

    <section class="flex flex-col items-center gap-12 py-12 lg:flex-row">
      <div class="flex-1 space-y-6">
        <h1 class="font-display text-5xl font-bold leading-[1.05] lg:text-6xl">
          Create, edit and understand
          <span class="bg-gradient-to-r from-brand-400 via-brand-400 to-emerald-300 bg-clip-text text-transparent">any image.</span>
        </h1>
        <p class="max-w-md text-lg leading-relaxed text-slate-300">
          Pixora puts generation, editing, detection and search in one studio, so you can stop switching between tools.
        </p>
        <div class="flex flex-wrap gap-3">
          <RouterLink v-if="signedIn" :to="appTo" class="rounded-2xl bg-cta px-7 py-4 font-semibold text-white">{{ appLabel }}</RouterLink>
          <template v-else>
            <RouterLink to="/register" class="rounded-2xl bg-cta px-7 py-4 font-semibold text-white">Start creating</RouterLink>
            <RouterLink to="/login" class="rounded-2xl border border-slate-700 px-7 py-4 font-semibold">Sign in</RouterLink>
          </template>
        </div>
      </div>
      <img :src="hero" alt="Painting of Lord Krishna with a peacock feather crown, holding a golden flute among flowers"
        class="aspect-[1280/853] w-full rounded-3xl border border-slate-800 object-cover shadow-hero lg:w-[58%]" />
    </section>

    <section id="tools" class="space-y-6 py-10">
      <h2 class="font-display text-3xl font-bold">Every tool in one place</h2>
      <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div v-for="t in tools" :key="t.title" class="rounded-2xl bg-gradient-to-br p-6" :class="t.bg">
          <h3 class="mb-3 text-xl font-semibold">{{ t.title }}</h3>
          <p v-for="i in t.items" :key="i" class="leading-8">{{ i }}</p>
        </div>
      </div>
    </section>

    <section class="space-y-6 py-10">
      <h2 class="font-display text-3xl font-bold">How it works</h2>
      <ol class="grid gap-4 md:grid-cols-3">
        <li v-for="s in steps" :key="s.title" class="border-t-4 pt-4" :class="s.line">
          <strong>{{ s.title }}</strong>
          <p class="mt-2 text-slate-300">{{ s.text }}</p>
        </li>
      </ol>
    </section>

    <section id="pricing" class="space-y-6 py-10">
      <h2 class="font-display text-3xl font-bold">Credit packs</h2>
      <div class="grid gap-4 sm:grid-cols-3">
        <RouterLink v-for="p in packs" :key="p.credits" :to="packTo"
          class="rounded-2xl border border-slate-800 bg-slate-900 p-6 hover:border-brand-500">
          <span class="block font-display text-3xl">{{ p.credits }} credits</span>
          <span class="mt-2 block text-amber-300">{{ formatInr(p.price_inr) }}</span>
        </RouterLink>
      </div>
    </section>

    <footer class="border-t border-slate-800 py-8 text-sm text-slate-400">
      Pixora · AI-powered image creation and editing
    </footer>
  </div>
</template>
