import { useEffect, useState, useSyncExternalStore } from 'react'
import { analytics } from '../services/analytics'
import { useAuth } from './auth'

function subscribeOnline(fn: () => void): () => void {
  window.addEventListener('online', fn)
  window.addEventListener('offline', fn)
  return () => {
    window.removeEventListener('online', fn)
    window.removeEventListener('offline', fn)
  }
}

/** Whether the device has a network. The app is online-only, so a new game is
 *  not started without one — but one already running is never interrupted. */
export function useOnline(): boolean {
  return useSyncExternalStore(subscribeOnline, () => navigator.onLine !== false, () => true)
}

/** Records still on this device, and records the server turned down. Polled: the
 *  queue lives in localStorage and has nothing to subscribe to. */
export function useHeldRecords(): { waiting: number; refused: number; recount: () => void } {
  const [held, setHeld] = useState(count)
  useEffect(() => {
    const id = setInterval(() => setHeld(count()), POLL_MS)
    return () => clearInterval(id)
  }, [])
  return { ...held, recount: () => setHeld(count()) }
}

const POLL_MS = 3000

function count(): { waiting: number; refused: number } {
  return { waiting: analytics.pendingWriteCount(), refused: analytics.refusedWriteCount() }
}

const RETRY_MS = 30_000

/**
 * Keep the device's records moving and its login alive, for as long as the app
 * is open. Mounted once at the root, so it runs on the headset as well.
 *
 * Steps are sent as they happen, and each one also pushes out whatever is waiting
 * ahead of it. What this covers is the gap after the last one: a game finished
 * during a Wi-Fi drop would otherwise sit on the headset until somebody played
 * again.
 */
export function startRecordKeeping(): () => void {
  const tick = () => {
    const { isLoggedIn, loginExpired, user, hydrate } = useAuth.getState()
    // Ask again whether the login is really refused. If not, this clears it and the
    // next tick sends what has been waiting.
    if (loginExpired) {
      void analytics.me().catch(() => {})
      return
    }
    // The server could not be reached at start-up, so the account and its
    // participants have not been loaded yet.
    if (isLoggedIn && !user) void hydrate()
    else void analytics.renewLogin()
    if (analytics.pendingWriteCount() > 0) void analytics.flushPendingWrites()
  }
  void useAuth.getState().hydrate()
  void analytics.flushPendingWrites()
  window.addEventListener('online', tick)
  const id = setInterval(tick, RETRY_MS)
  return () => {
    window.removeEventListener('online', tick)
    clearInterval(id)
  }
}
