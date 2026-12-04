<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { RouterView, useRoute } from 'vue-router'
import Nav from '@/components/Nav.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const sidebar = computed(() => !route.meta.public && !auth.isAdmin)

onMounted(() => {
  auth.bootstrap()

  // Prevent the browser from opening dropped files when the user
  // misses the drop zone.
  const stop = (e: DragEvent) => { e.preventDefault() }
  window.addEventListener('dragover', stop)
  window.addEventListener('drop', stop)
})
</script>

<template>
  <div class="min-h-screen text-slate-100" :class="{ 'lg:flex': sidebar }">
    <Nav v-if="!route.meta.public" />
    <div class="min-w-0 flex-1">
      <RouterView />
    </div>
  </div>
</template>
