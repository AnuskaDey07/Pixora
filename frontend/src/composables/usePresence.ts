import { onBeforeUnmount, onMounted } from 'vue'
import { sendPresence } from '@/api/presence'

const PING_EVERY_MS = 60_000
const ACTIVITY_EVENTS = ['pointerdown', 'pointermove', 'keydown', 'scroll', 'touchstart'] as const

/**
 * Lets the server know while the user is really active (not just has a tab open).
 * When they go quiet, log out or close the tab, finished jobs are emailed to them instead.
 */
export function usePresence() {
  let lastPing = 0

  function activity() {
    if (document.hidden) return
    const now = Date.now()
    if (now - lastPing < PING_EVERY_MS) return
    lastPing = now
    sendPresence('ping')
  }

  function onPageHide() {
    lastPing = 0
    sendPresence('offline')
  }

  onMounted(() => {
    ACTIVITY_EVENTS.forEach((e) => window.addEventListener(e, activity, { passive: true }))
    document.addEventListener('visibilitychange', activity)
    window.addEventListener('pagehide', onPageHide)
    activity()
  })

  onBeforeUnmount(() => {
    ACTIVITY_EVENTS.forEach((e) => window.removeEventListener(e, activity))
    document.removeEventListener('visibilitychange', activity)
    window.removeEventListener('pagehide', onPageHide)
  })
}
