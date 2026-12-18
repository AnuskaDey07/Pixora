/** Dictation with the browser's speech recognition, where it exists. */
import { onBeforeUnmount, ref } from 'vue'
import { notify } from './useToast'

const PROBLEMS: Record<string, string> = {
  'not-allowed': 'Microphone access is blocked. Allow it in the address bar, then try again.',
  'service-not-allowed': 'Microphone access is blocked. Allow it in the address bar, then try again.',
  'audio-capture': 'No microphone was found. Plug one in or pick one in your system sound settings.',
  network: 'Voice typing needs an internet connection (the browser sends speech to its speech service).',
  'language-not-supported': "This browser can't recognise that language.",
}

/** `read` gives the current text, `write` replaces it. Spoken words are added after what is already typed. */
export function useVoice(read: () => string, write: (text: string) => void) {
  const Recognition = (window as any).SpeechRecognition ?? (window as any).webkitSpeechRecognition
  const listening = ref(false)
  let session: any = null

  async function hasMicrophone() {
    try {
      const devices = await navigator.mediaDevices.enumerateDevices()
      return devices.some((d) => d.kind === 'audioinput')
    } catch {
      return true // cannot tell, so let the browser decide
    }
  }

  async function toggle() {
    if (listening.value) return session?.stop()
    if (!window.isSecureContext) {
      notify('Voice typing only works on https or localhost.', { kind: 'error' })
      return
    }
    if (!(await hasMicrophone())) {
      notify(PROBLEMS['audio-capture'], { kind: 'error' })
      return
    }

    const before = read().trim()
    let heard = false
    session = new Recognition()
    session.lang = navigator.language || 'en-IN'
    session.continuous = true // keep listening through pauses until the button is pressed again
    session.interimResults = true // show words as they are recognised
    session.onresult = (e: any) => {
      heard = true
      const said = Array.from(e.results as any[]).map((r: any) => r[0].transcript).join(' ').trim()
      write(`${before} ${said}`.trim())
    }
    session.onend = () => {
      listening.value = false
      if (!heard) notify("Didn't hear anything. Check that the right microphone is selected and not muted.", { kind: 'info' })
    }
    session.onerror = (e: any) => {
      listening.value = false
      heard = true // the error already explains it
      if (e.error === 'aborted') return
      notify(PROBLEMS[e.error] ?? "Didn't hear anything. Check that the right microphone is selected and not muted.", { kind: 'error' })
    }
    try {
      session.start()
      listening.value = true
    } catch {
      notify("Voice typing couldn't start. Try again.", { kind: 'error' })
    }
  }

  onBeforeUnmount(() => session?.abort())
  return { supported: !!Recognition, listening, toggle }
}
