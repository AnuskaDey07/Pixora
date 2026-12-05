<template>
  <div class="space-y-4">
    <header class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 class="font-display text-3xl font-bold tracking-tight text-white">Users</h1>
        <p class="text-sm text-white/60">{{ filtered.length }} of {{ users.length }} accounts</p>
      </div>
      <div class="flex gap-2">
        <input v-model="q" type="search" placeholder="Search email…"
          class="w-64 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-sm text-white placeholder-white/30 focus:border-brand-400/50 focus:outline-none" />
        <button class="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-sm text-emerald-300 hover:bg-emerald-500/20"
          @click="downloadCsv" :disabled="!filtered.length">Export CSV</button>
      </div>
    </header>

    <section class="rounded-2xl border border-white/10 bg-surface-900/70 backdrop-blur">
      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead class="text-left text-xs uppercase tracking-wide text-white/40">
            <tr>
              <th class="px-5 py-3">Email</th>
              <th class="px-5 py-3">Role</th>
              <th class="px-5 py-3">Status</th>
              <th class="px-5 py-3">Created</th>
              <th class="px-5 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-white/5">
            <tr v-for="u in filtered" :key="u.id" class="hover:bg-white/5">
              <td class="px-5 py-3 text-white/80">{{ u.email }}</td>
              <td class="px-5 py-3">
                <span class="rounded-full px-2 py-0.5 text-xs"
                  :class="u.role === 'admin' ? 'bg-brand-500/20 text-brand-300' : 'bg-white/10 text-white/60'">
                  {{ u.role }}
                </span>
              </td>
              <td class="px-5 py-3">
                <span class="text-xs" :class="u.is_active ? 'text-emerald-300' : 'text-red-300'">
                  {{ u.is_active ? 'active' : 'disabled' }}
                </span>
              </td>
              <td class="px-5 py-3 text-white/50">{{ formatDate(u.created_at) }}</td>
              <td class="px-5 py-3 text-right">
                <button class="rounded border border-white/10 px-2 py-1 text-xs hover:bg-white/10"
                  :class="u.is_active ? 'text-red-300' : 'text-emerald-300'"
                  :disabled="busyId === u.id || u.role === 'admin'" :title="u.role === 'admin' ? 'Cannot disable an admin' : ''"
                  @click="toggleActive(u)">
                  {{ u.is_active ? 'Disable' : 'Enable' }}
                </button>
              </td>
            </tr>
            <tr v-if="!filtered.length">
              <td colspan="5" class="px-5 py-6 text-center text-white/40">No matching users.</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '@/api/client'

interface AdminUser { id: string; email: string; role: 'user' | 'admin'; is_active: boolean; created_at: string | null }
const users = ref<AdminUser[]>([])
const busyId = ref<string | null>(null)
const q = ref('')

const filtered = computed(() => {
  const needle = q.value.trim().toLowerCase()
  return needle ? users.value.filter((u) => u.email.toLowerCase().includes(needle)) : users.value
})

async function load() {
  const res = await api.get<{ users: AdminUser[]; count: number }>('/admin/users')
  users.value = res.data.users ?? []
}

async function toggleActive(u: AdminUser) {
  busyId.value = u.id
  try {
    await api.patch(`/admin/users/${u.id}`, { is_active: !u.is_active })
    await load()
  } finally { busyId.value = null }
}

function downloadCsv() {
  const rows = [['id', 'email', 'role', 'is_active', 'created_at']]
  for (const u of filtered.value) rows.push([u.id, u.email, u.role, String(u.is_active), u.created_at ?? ''])
  const csv = rows.map((r) => r.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(',')).join('\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }))
  a.download = `pixora-users-${new Date().toISOString().slice(0, 10)}.csv`
  a.click()
}

function formatDate(iso: string | null) { return iso ? new Date(iso).toLocaleString() : '—' }
onMounted(load)
</script>