<template>
  <div class="flex gap-2 justify-center">
    <input v-for="(digit, index) in digits" :key="index" ref="inputs" v-model="digits[index]" type="text" maxlength="1" class="w-12 h-14 text-center text-2xl font-bold rounded-lg border border-slate-700 bg-slate-950 text-white focus:border-brand-500 outline-none" @input="handleInput(index, $event)" @keydown.backspace="handleBackspace(index, $event)" @paste="handlePaste($event)" />
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
const props = defineProps<{ modelValue: string }>()
const emit = defineEmits(['update:modelValue', 'complete'])
const digits = ref(['', '', '', '', '', ''])
const inputs = ref<HTMLInputElement[]>([])
watch(() => props.modelValue, (val) => { if (val.length === 6) digits.value = val.split('') })
function handleInput(index: number, event: Event) {
  const input = event.target as HTMLInputElement
  const val = input.value
  if (!/^\d*$/.test(val)) { digits.value[index] = ''; return }
  if (val && index < 5) inputs.value[index + 1]?.focus()
  emitUpdate()
}
function handleBackspace(index: number, event: KeyboardEvent) {
  if (!digits.value[index] && index > 0) { inputs.value[index - 1]?.focus(); digits.value[index - 1] = ''; emitUpdate() }
}
function handlePaste(event: ClipboardEvent) {
  event.preventDefault()
  const paste = event.clipboardData?.getData('text') || ''
  if (/^\d{6}$/.test(paste)) { digits.value = paste.split(''); emitUpdate() }
}
function emitUpdate() {
  const code = digits.value.join('')
  emit('update:modelValue', code)
  if (code.length === 6) emit('complete', code)
}
</script>