/** Dictation with the browser's speech recognition, where it exists. */
import { onBeforeUnmount, ref } from 'vue'
import { notify } from './useToast'

export function useVoice(onText: (text: string) => void) {
  const Recognition = (window as any).SpeechRecognition ?? (window as any).webkitSpeechRecognition
  const listening = ref(false)
  let session: any = null

  function toggle() {
    if (listening.value) return session?.stop()
    session = new Recognition()
    session.lang = navigator.language || 'en-IN'
    session.interimResults = false
    session.onresult = (e: any) => onText(Array.from(e.results as any[]).map((r: any) => r[0].transcript).join(' ').trim())
    session.onend = () => { listening.value = false }
    session.onerror = (e: any) => {
      listening.value = false
      if (e.error !== 'aborted' && e.error !== 'no-speech') notify("Voice input didn't work. Check microphone access.", { kind: 'error' })
    }
    listening.value = true
    session.start()
  }

  onBeforeUnmount(() => session?.abort())
  return { supported: !!Recognition, listening, toggle }
}
