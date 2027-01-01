/**
 * Tells the app when the server stops accepting this device's login, or takes it
 * again.
 *
 * The analytics client finds out (a 401), the auth store has to show it, and the
 * store already imports the client — so the news travels through here instead of
 * a circular import.
 *
 * An expired login is not a logout. The trainer may be in the middle of a game
 * with a child, so nothing is cleared and nothing is navigated: steps go on being
 * queued on the device and are sent when the trainer signs in again.
 */
type Listener = (expired: boolean) => void

const listeners = new Set<Listener>()

export function onLoginExpiry(fn: Listener): () => void {
  listeners.add(fn)
  return () => listeners.delete(fn)
}

export function announceLoginExpiry(expired: boolean): void {
  for (const fn of listeners) fn(expired)
}
