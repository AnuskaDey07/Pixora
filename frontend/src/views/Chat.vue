<script setup lang="ts">
import { onMounted, ref, nextTick, watch } from 'vue'
import { useChatStore } from '@/stores/chat'

const chat = useChatStore()
const input = ref('')
const chatContainer = ref<HTMLElement | null>(null)
const file = ref<File | null>(null)

onMounted(() => {
  chat.fetchSessions()
  // auto-resize textarea as user types
  if (chatContainer.value) {
    chatContainer.value.scrollTop = chatContainer.value.scrollHeight
  }
})

// Watch messages to auto-scroll
watch(() => chat.messages.length, () => {
  nextTick(() => {
    if (chatContainer.value) {
      chatContainer.value.scrollTo({ top: chatContainer.value.scrollHeight, behavior: 'smooth' })
    }
  })
})

function pickFile(e: Event) {
  const el = e.target as HTMLInputElement
  file.value = el.files?.[0] ?? null
  el.value = ''
}

async function handleSend() {
  if (!input.value.trim() || chat.isLoading) return
  const text = input.value
  const picked = file.value
  input.value = ''
  file.value = null
  await chat.sendMessage(text, picked)
}

function handleKeydown(e: KeyboardEvent) {
  // Shift+Enter for new line, Enter for send
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    handleSend()
  }
}
</script>

<template>
  <div class="flex h-screen bg-[#09090b] text-slate-200 font-sans overflow-hidden">
    <!-- Sidebar -->
    <aside class="w-64 bg-[#121217] border-r border-white/5 flex flex-col transition-all duration-300">
      <div class="p-4">
        <button @click="chat.createSession()" class="group w-full py-3 px-4 rounded-xl bg-gradient-to-r from-[#c81e7a] to-[#a855f7] text-white font-semibold shadow-lg shadow-brand-500/20 hover:shadow-brand-500/40 hover:scale-[1.02] active:scale-[0.98] transition-all duration-200 flex items-center justify-center gap-2">
          <svg class="w-5 h-5 group-hover:rotate-90 transition-transform duration-300" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
          New Chat
        </button>
      </div>
      
      <div class="flex-1 overflow-y-auto px-3 space-y-1 scrollbar-thin scrollbar-thumb-white/10 scrollbar-track-transparent">
        <div v-for="s in chat.sessions" :key="s.id" 
             @click="chat.loadSession(s.id)"
             class="group relative cursor-pointer px-4 py-3 rounded-xl text-sm truncate transition-all duration-200 flex items-center gap-3 border border-transparent"
             :class="chat.activeSessionId === s.id 
               ? 'bg-white/10 text-white font-medium border-white/10 shadow-sm' 
               : 'text-slate-400 hover:bg-white/5 hover:text-slate-200'">
          
          <svg v-if="chat.activeSessionId === s.id" class="w-4 h-4 text-[#c81e7a]" fill="currentColor" viewBox="0 0 20 20"><path fill-rule="evenodd" d="M18 10c0 3.866-3.582 7-8 7a8.841 8.841 0 01-4.083-.98L2 17l1.338-3.123C2.493 12.767 2 11.434 2 10c0-3.866 3.582-7 8-7s8 3.134 8 7zM7 9H5v2h2V9zm8 0h-2v2h2V9zM9 9h2v2H9V9z" clip-rule="evenodd"/></svg>
          <svg v-else class="w-4 h-4 text-slate-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z"/></svg>
          
          <span class="truncate">{{ s.title || 'New Conversation' }}</span>
        </div>
        <div v-if="chat.sessions.length === 0" class="text-center text-slate-500 text-sm mt-10">
          No previous chats.
        </div>
      </div>

      <div class="p-4 border-t border-white/5">
        <div class="text-xs text-slate-500 text-center">Pixora AI &copy; 2026</div>
      </div>
    </aside>

    <!-- Main Chat Area -->
    <main class="flex-1 flex flex-col relative bg-[#09090b]">
      <!-- Decorative Background Blob -->
      <div class="absolute top-0 left-1/2 -translate-x-1/2 w-[800px] h-[400px] bg-[#c81e7a]/10 blur-[120px] rounded-full pointer-events-none"></div>

      <!-- Messages -->
      <div ref="chatContainer" class="flex-1 overflow-y-auto p-6 space-y-8 relative z-10 scrollbar-thin scrollbar-thumb-white/10 scrollbar-track-transparent">
        
        <!-- Empty State -->
        <div v-if="chat.messages.length === 0" class="h-full flex flex-col items-center justify-center text-slate-500 animate-in fade-in duration-500">
          <div class="w-20 h-20 bg-gradient-to-tr from-[#c81e7a] to-[#a855f7] rounded-2xl flex items-center justify-center mb-6 shadow-xl shadow-brand-500/20 rotate-3 hover:rotate-0 transition-transform duration-300">
            <svg class="w-10 h-10 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 3v4M3 5h4M6 17v4m-2-2h4m5-16l2.286 6.857L21 12l-5.714 2.143L13 21l-2.286-6.857L5 12l5.714-2.143L13 3z"/></svg>
          </div>
          <h1 class="text-4xl font-display font-bold text-white mb-3 tracking-tight">Pixora Agent</h1>
          <p class="text-lg text-slate-400 max-w-md text-center">How can I help you edit or generate an image today?</p>
          
          <!-- Suggestion Chips -->
          <div class="flex flex-wrap gap-3 mt-8 justify-center">
            <button @click="input = 'Generate a beautiful sunset over the mountains'; handleSend()" class="px-4 py-2 rounded-full border border-white/10 bg-white/5 hover:bg-white/10 hover:border-[#c81e7a]/50 transition text-sm">Generate a sunset</button>
            <button @click="input = 'Remove the background from this image'; handleSend()" class="px-4 py-2 rounded-full border border-white/10 bg-white/5 hover:bg-white/10 hover:border-[#c81e7a]/50 transition text-sm">Remove background</button>
            <button @click="input = 'Make this image look like a watercolor painting'; handleSend()" class="px-4 py-2 rounded-full border border-white/10 bg-white/5 hover:bg-white/10 hover:border-[#c81e7a]/50 transition text-sm">Watercolor style</button>
          </div>
        </div>
        
        <!-- Message Bubbles -->
        <div v-for="(msg, i) in chat.messages" :key="i" 
             class="flex gap-4 animate-in slide-in-from-bottom-4 fade-in duration-300" 
             :class="msg.role === 'user' ? 'justify-end' : 'justify-start'">
          
          <!-- Assistant Avatar -->
          <div v-if="msg.role === 'assistant'" class="w-10 h-10 rounded-xl bg-gradient-to-br from-[#c81e7a] to-[#a855f7] flex-shrink-0 flex items-center justify-center shadow-lg shadow-brand-500/20 mt-1">
            <svg class="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z"/></svg>
          </div>
          
          <!-- Message Content -->
          <div class="max-w-[75%] rounded-2xl px-5 py-4 text-[15px] leading-relaxed shadow-sm" 
               :class="msg.role === 'user' 
                 ? 'bg-gradient-to-r from-[#c81e7a] to-[#a855f7] text-white rounded-tr-sm' 
                 : 'bg-[#16161a] border border-white/10 text-slate-200 rounded-tl-sm'">
            {{ msg.content }}
            
            <!-- Generated Image Display -->
            <div v-if="msg.image_url" class="mt-4">
               <img :src="msg.image_url" class="rounded-xl shadow-2xl max-w-full border border-white/20" />
               <a v-if="msg.role === 'assistant' && msg.download_url" :href="msg.download_url" class="inline-block mt-3 px-4 py-2 rounded-lg border border-white/10 bg-white/5 hover:bg-white/10 text-sm">Download image</a>
            </div>
          </div>

          <!-- User Avatar -->
          <div v-if="msg.role === 'user'" class="w-10 h-10 rounded-xl bg-slate-800 flex-shrink-0 flex items-center justify-center text-sm font-bold shadow-md mt-1">
            You
          </div>
        </div>
        
        <!-- Loading Indicator -->
        <div v-if="chat.isLoading" class="flex gap-4 justify-start animate-in fade-in">
          <div class="w-10 h-10 rounded-xl bg-gradient-to-br from-[#c81e7a] to-[#a855f7] flex-shrink-0 flex items-center justify-center shadow-lg shadow-brand-500/20">
            <svg class="w-6 h-6 text-white animate-pulse" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z"/></svg>
          </div>
          <div class="bg-[#16161a] border border-white/10 rounded-2xl rounded-tl-sm px-5 py-4 text-sm text-slate-400 flex items-center gap-2">
            <span class="flex gap-1">
              <span class="w-1.5 h-1.5 bg-[#c81e7a] rounded-full animate-bounce [animation-delay:-0.3s]"></span>
              <span class="w-1.5 h-1.5 bg-[#c81e7a] rounded-full animate-bounce [animation-delay:-0.15s]"></span>
              <span class="w-1.5 h-1.5 bg-[#c81e7a] rounded-full animate-bounce"></span>
            </span>
            {{ chat.status }}
          </div>
        </div>
      </div>

      <!-- Input Area -->
      <div class="p-6 bg-gradient-to-t from-[#09090b] via-[#09090b]/90 to-transparent relative z-10">
        <div class="max-w-4xl mx-auto relative group">
          <div class="absolute -inset-0.5 bg-gradient-to-r from-[#c81e7a] to-[#a855f7] rounded-2xl blur opacity-20 group-hover:opacity-40 transition duration-500"></div>
          
          <div class="relative flex items-end bg-[#121217] border border-white/10 rounded-2xl p-2 shadow-2xl focus-within:border-[#c81e7a]/50 transition-colors">
            <label class="m-1 px-3 h-10 flex items-center rounded-xl border border-white/10 cursor-pointer text-sm text-slate-400 max-w-[10rem]">
              <span class="truncate">{{ file ? file.name : '+ Image' }}</span>
              <input type="file" accept="image/png,image/jpeg,image/webp" class="hidden" @change="pickFile" />
            </label>
            <textarea 
              v-model="input" 
              @keydown="handleKeydown"
              rows="1"
              placeholder="Describe what you want to do..." 
              class="w-full bg-transparent border-none text-white outline-none resize-none px-4 py-3 placeholder-slate-500 max-h-32 scrollbar-thin"
            ></textarea>
            
            <button 
              @click="handleSend"
              :disabled="!input.trim() || chat.isLoading"
              class="m-1 flex items-center justify-center w-10 h-10 bg-gradient-to-r from-[#c81e7a] to-[#a855f7] rounded-xl text-white shadow-lg hover:brightness-110 disabled:opacity-50 disabled:cursor-not-allowed transition-all active:scale-95"
            >
              <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 10l7-7m0 0l7 7m-7-7v18"/></svg>
            </button>
          </div>
        </div>
        <p class="text-center text-xs text-slate-600 mt-3">Pixora AI can make mistakes. Please verify the generated images.</p>
      </div>
    </main>
  </div>
</template>

<style scoped>
/* Custom Scrollbar for a polished look */
::-webkit-scrollbar {
  width: 6px;
}
::-webkit-scrollbar-track {
  background: transparent;
}
::-webkit-scrollbar-thumb {
  background: rgba(255, 255, 255, 0.1);
  border-radius: 10px;
}
::-webkit-scrollbar-thumb:hover {
  background: rgba(255, 255, 255, 0.2);
}

/* Simple entry animations for a dynamic feel */
@keyframes slideInFromBottom {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}
.animate-in {
  animation: slideInFromBottom 0.3s ease-out forwards;
}
</style>