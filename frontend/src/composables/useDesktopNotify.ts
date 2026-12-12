/** Browser notification for a finished job, shown only while the tab is in the background. */

export function askNotifyPermission() {
  if (typeof Notification === 'undefined' || Notification.permission !== 'default') return
  Notification.requestPermission().catch(() => {})
}

export function notifyWhenAway(title: string, body: string, url?: string | null) {
  if (typeof Notification === 'undefined' || Notification.permission !== 'granted') return
  if (!document.hidden) return // they are looking at the page: the in-app toast is enough
  const n = new Notification(title, { body })
  n.onclick = () => {
    window.focus()
    if (url) window.open(url, '_blank', 'noopener')
    n.close()
  }
}
