/**
 * A durable queue for writes that must not be lost when the network is.
 *
 * The analytics client swallows every failed request so a dropped connection
 * can never interrupt a child mid-game. That is right for a step event, where
 * the next one is a few seconds behind — but wrong for a research record a
 * trainer has just spent three minutes filling in. BUDS sites have unreliable
 * Wi-Fi, and a session's user-experience record cannot be re-created after the
 * fact: the child has gone home.
 *
 * So writes routed through here are persisted first and sent afterwards. A
 * failure leaves the entry on disk to be retried when the connection returns,
 * on the next flush, or on the next app start.
 *
 * Entries are keyed, and a key is held at most once: re-queuing the same record
 * replaces the pending copy rather than stacking a second one. Combined with
 * endpoints that are idempotent for their scope, that makes a retry safe even
 * when the first attempt actually reached the server and only the reply was
 * lost.
 */

const QUEUE_KEY = 'ag_write_queue'
/**
 * Writes the server refused for good. They leave the queue so they cannot block
 * what was recorded after them, but they are research records, so they are set
 * aside here rather than thrown away: the console can say that it happened, and
 * they can be sent again once the cause is fixed.
 */
const REFUSED_KEY = 'ag_write_refused'
/**
 * Enough for a long gap on site; beyond this the oldest entries are dropped
 * rather than letting a broken flush fill the device's storage.
 *
 * Sized for telemetry, not for the session records: a 20-minute game session
 * produces on the order of a hundred steps, so this holds roughly a full day of
 * play with no network at all. Overflow drops the oldest first, which can
 * orphan the steps of a session whose opening write has gone — those then fail
 * permanently on replay and are dropped in turn, rather than wedging the queue.
 */
const MAX_ENTRIES = 2000

export interface QueuedWrite {
  /** Identity of the record, not of the attempt — re-queuing replaces. */
  key: string
  path: string
  body: unknown
  queuedAt: string
  attempts: number
  /** The account that recorded it. Another trainer signing in on the same device
   *  must not send it: the server would answer "not your participant", which
   *  reads as a permanent refusal. Absent on entries from older builds. */
  owner?: string
}

export interface RefusedWrite extends QueuedWrite {
  /** What the server said. */
  error: string
}

/** Sends one entry. Resolves on success; rejects to leave it queued. */
export type SendFn = (path: string, body: unknown) => Promise<unknown>

/**
 * Says whether a rejection means "this will never work" rather than "not right
 * now".
 *
 * Without it one entry the server refuses — a step naming a session that was
 * dropped on overflow, say — is retried forever at the head of the queue and
 * every later record waits behind it. A permanent failure is dropped so the
 * rest can go; a transient one keeps its place.
 */
export type IsPermanent = (err: unknown) => boolean

/** Whether the account signed in now may send this entry. */
export type Accepts = (entry: QueuedWrite) => boolean

function readList<T>(storageKey: string): T[] {
  try {
    const raw = localStorage.getItem(storageKey)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? (parsed as T[]) : []
  } catch {
    // Unreadable storage (private window, quota, corrupt JSON) must not stop
    // the caller writing — it degrades to "not queued", never to a crash.
    return []
  }
}

function read(): QueuedWrite[] {
  return readList<QueuedWrite>(QUEUE_KEY)
}

function writeList(storageKey: string, entries: QueuedWrite[]): void {
  try {
    localStorage.setItem(storageKey, JSON.stringify(entries.slice(-MAX_ENTRIES)))
  } catch {
    /* storage unavailable or full — nothing useful to do here */
  }
}

function write(entries: QueuedWrite[]): void {
  writeList(QUEUE_KEY, entries)
}

/** Everything still waiting to be sent, oldest first. */
export function pending(): QueuedWrite[] {
  return read()
}

export function pendingCount(): number {
  return read().length
}

/** Queue a write, replacing any pending entry with the same key. */
export function enqueue(key: string, path: string, body: unknown, owner?: string): void {
  const entries = read().filter((e) => e.key !== key)
  entries.push({ key, path, body, queuedAt: new Date().toISOString(), attempts: 0, owner })
  write(entries)
  // A corrected copy supersedes the one the server turned down.
  const turnedDown = refused()
  if (turnedDown.some((e) => e.key === key)) {
    writeList(REFUSED_KEY, turnedDown.filter((e) => e.key !== key))
  }
}

/** Everything the server refused for good, oldest first. */
export function refused(): RefusedWrite[] {
  return readList<RefusedWrite>(REFUSED_KEY)
}

/** Put the refused writes back in the queue, ahead of anything newer. */
export function requeueRefused(): number {
  const back = refused()
  if (!back.length) return 0
  const keys = new Set(back.map((e) => e.key))
  write([
    ...back.map(({ error: _error, ...entry }) => ({ ...entry, attempts: 0 })),
    ...read().filter((e) => !keys.has(e.key)),
  ])
  writeList(REFUSED_KEY, [])
  return back.length
}

export function clearQueue(): void {
  write([])
  writeList(REFUSED_KEY, [])
}

/** Test seam: forget any in-progress flush. */
export function resetFlushState(): void {
  inFlight = null
  queuedDuringFlush = false
}

/** One pass over the queue. `blocked` means it stopped on a transient failure. */
async function drain(
  send: SendFn,
  isPermanent?: IsPermanent,
  accepts?: Accepts,
): Promise<{ sent: number; blocked: boolean }> {
  let sent = 0
  for (;;) {
    const entry = read().find((e) => !accepts || accepts(e))
    if (!entry) return { sent, blocked: false }

    try {
      await send(entry.path, entry.body)
    } catch (err) {
      if (!isPermanent?.(err)) {
        // Re-read rather than reusing `entries`: a write queued while this was
        // in flight would otherwise be overwritten by the stale copy.
        const current = read()
        const idx = current.findIndex((e) => e.key === entry.key)
        if (idx >= 0) {
          current[idx] = { ...current[idx], attempts: current[idx].attempts + 1 }
          write(current)
        }
        return { sent, blocked: true }
      }
      // Permanently refused: set it aside and keep going, so it cannot hold up
      // everything recorded after it. Not counted as sent — it was not.
      console.warn('[writeQueue] the server refused a write:', entry.path, err)
      const error = err instanceof Error ? err.message : String(err)
      writeList(REFUSED_KEY, [...refused().filter((e) => e.key !== entry.key), { ...entry, error } as RefusedWrite])
      write(read().filter((e) => e.key !== entry.key))
      continue
    }

    write(read().filter((e) => e.key !== entry.key))
    sent += 1
  }
}

/** A flush already running. Telemetry calls flush after every step, and two
 *  passes over one queue would send every entry twice. */
let inFlight: Promise<number> | null = null
/** Something was queued while a flush was running; go round again so it does
 *  not sit there until the next call. */
let queuedDuringFlush = false

/**
 * Try to send everything queued, oldest first.
 *
 * Stops at the first transient failure and leaves that entry (and everything
 * behind it) queued: if the network is down the next attempt will fail too, and
 * the order records were made in is worth keeping. Entries `isPermanent` marks
 * as refused for good are set aside instead, so they cannot block the queue.
 *
 * Concurrent calls join the flush already in progress rather than starting a
 * second pass over the same entries. Returns how many got through.
 */
export function flush(send: SendFn, isPermanent?: IsPermanent, accepts?: Accepts): Promise<number> {
  if (inFlight) {
    queuedDuringFlush = true
    return inFlight
  }

  const run = async (): Promise<number> => {
    let total = 0
    for (;;) {
      queuedDuringFlush = false
      const { sent, blocked } = await drain(send, isPermanent, accepts)
      total += sent
      if (blocked || !queuedDuringFlush) return total
    }
  }

  // The work is deferred by a microtask so `inFlight` is set before any `send`
  // can run. An async function body would instead run synchronously as far as
  // its first await — which is the send itself — so a flush triggered from
  // inside that send (recordStep queues and flushes on every step) would find
  // `inFlight` still null and start a second pass over the same entries,
  // posting them twice.
  const started = Promise.resolve().then(run)
  inFlight = started
  return started.finally(() => {
    inFlight = null
  })
}
