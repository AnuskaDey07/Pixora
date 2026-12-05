<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { answerConfirm, dismissToast, holdToast, releaseToast, useToastState } from '@/composables/useToast'

const state = useToastState()
const cancelBtn = ref<HTMLButtonElement | null>(null)

watch(() => state.confirm, async (c) => {
  if (c) { await nextTick(); cancelBtn.value?.focus() }
})

function act(id: number, fn?: () => void) {
  dismissToast(id)
  fn?.()
}

const accent = { success: 'bg-[#5FE0A8]', error: 'bg-[#FF8FA3]', info: 'bg-[#67E8F9]' } as const
</script>

<template>
  <!-- toasts: bottom right -->
  <div aria-live="polite" class="pointer-events-none fixed bottom-4 right-4 z-[100] flex w-[calc(100vw-2rem)] max-w-sm flex-col items-end gap-2.5 sm:bottom-6 sm:right-6">
    <TransitionGroup name="toast">
      <div v-for="t in state.toasts" :key="t.id" role="status"
        class="pointer-events-auto flex w-full items-center gap-3 overflow-hidden rounded-2xl border border-[#4C3A8C] bg-[#241A55]/95 py-3 pl-4 pr-3 text-sm text-[#F2F3F8] shadow-2xl backdrop-blur"
        @mouseenter="holdToast(t.id)" @mouseleave="releaseToast(t.id)">
        <span aria-hidden="true" class="h-8 w-1 shrink-0 rounded-full" :class="accent[t.kind]"></span>
        <span class="min-w-0 flex-1 leading-snug">{{ t.message }}</span>
        <button v-if="t.actionLabel" class="shrink-0 rounded-lg px-3 py-2 text-[13px] font-semibold text-[#FF8FD0] hover:bg-white/10" @click="act(t.id, t.onAction)">{{ t.actionLabel }}</button>
        <button aria-label="Dismiss" class="shrink-0 rounded-lg p-2 text-slate-400 hover:text-white" @click="dismissToast(t.id)">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>
        </button>
      </div>
    </TransitionGroup>
  </div>

  <!-- confirm dialog for critical choices -->
  <Transition name="fade">
    <div v-if="state.confirm" class="fixed inset-0 z-[110] flex items-center justify-center bg-[#0C0820]/80 p-4 backdrop-blur-sm" @keydown.esc="answerConfirm(false)" @click.self="answerConfirm(false)">
      <div role="alertdialog" aria-modal="true" aria-labelledby="cf-title" aria-describedby="cf-msg" class="w-full max-w-md rounded-[20px] border border-[#4C3A8C] bg-[#18113A] p-6 shadow-2xl">
        <div class="flex items-start gap-4">
          <span aria-hidden="true" class="flex h-11 w-11 shrink-0 items-center justify-center rounded-full" :class="state.confirm.danger ? 'bg-[#FF8FA3]/15 text-[#FF8FA3]' : 'bg-[#6D3BEB]/20 text-[#C4B5FD]'">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 9v4M12 17h.01M10.3 3.9L2.4 17.5A2 2 0 0 0 4.1 20.5h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/></svg>
          </span>
          <div class="min-w-0">
            <h2 id="cf-title" class="font-display text-xl font-semibold text-white">{{ state.confirm.title }}</h2>
            <p id="cf-msg" class="mt-1.5 text-sm leading-relaxed text-[#BFB8E0]">{{ state.confirm.message }}</p>
          </div>
        </div>
        <div class="mt-6 flex flex-wrap justify-end gap-2.5">
          <button ref="cancelBtn" class="h-12 rounded-xl border border-[#4C3A8C] px-5 text-sm font-semibold text-[#F2F3F8] hover:bg-white/5" @click="answerConfirm(false)">{{ state.confirm.cancelLabel }}</button>
          <button class="h-12 rounded-xl px-5 text-sm font-semibold text-white" :class="state.confirm.danger ? 'bg-[#E0446A] hover:bg-[#EF5C80]' : 'bg-cta'" @click="answerConfirm(true)">{{ state.confirm.confirmLabel }}</button>
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.toast-enter-active, .toast-leave-active { transition: opacity 0.35s ease, transform 0.35s ease; }
.toast-enter-from { opacity: 0; transform: translateY(16px) scale(0.98); }
.toast-leave-to { opacity: 0; transform: translateX(24px); }
.toast-leave-active { position: absolute; right: 0; width: 100%; }
.fade-enter-active, .fade-leave-active { transition: opacity 0.2s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
