import { TOKEN_KEY } from './client'

/**
 * Tell the server whether this user is active ('ping') or gone ('offline').
 * Plain fetch with keepalive so it still goes out while the tab is closing, and so a
 * failure never triggers the token-refresh or sign-out logic in the axios client.
 */
export function sendPresence(kind: 'ping' | 'offline') {
  const token = localStorage.getItem(TOKEN_KEY)
  if (!token) return
  fetch(`/api/presence/${kind}`, {
    method: 'POST',
    keepalive: true,
    headers: { Authorization: `Bearer ${token}` },
  }).catch(() => {})
}
