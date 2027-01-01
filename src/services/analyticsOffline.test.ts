import { describe, it, expect, vi, beforeEach } from 'vitest'
import { analytics } from './analytics'
import { onLoginExpiry } from './loginExpiry'
import { clearQueue, pending, pendingCount, resetFlushState } from './writeQueue'

/**
 * What happens to a session played through a Wi-Fi outage.
 *
 * This is the case the BUDS sites will actually produce, and the one that used
 * to cost the study its trial data: every analytics call swallowed its failure
 * and the steps were gone.
 */

function jsonResponse(body: unknown, status = 200) {
  return { ok: status >= 200 && status < 300, status, json: async () => body } as unknown as Response
}

const fetchMock = vi.fn()

async function login() {
  fetchMock.mockResolvedValueOnce(
    jsonResponse({ access_token: 'test-token', token_type: 'bearer', created: false, user: {} }),
  )
  await analytics.login('a@b.com', 'secret123')
}

/** Bodies POSTed to a path, oldest first. */
function posted(path: string) {
  return fetchMock.mock.calls
    .filter(([url]) => String(url).endsWith(path))
    .map(([, init]) => JSON.parse((init as RequestInit).body as string))
}

describe('telemetry with no network', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', fetchMock)
    fetchMock.mockReset()
    localStorage.clear()
    clearQueue()
    resetFlushState()
  })

  it('keeps a whole session of steps and replays them when the network returns', async () => {
    await login()
    analytics.setActiveStudent('stu-1')

    // The connection drops for the whole session.
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))

    const sessionId = (await analytics.startSession('museum360'))!
    expect(sessionId).toBeTruthy()
    for (let i = 0; i < 5; i += 1) {
      await analytics.recordStep('museum360', 'answer', { correct: true }, { sessionId, stepIndex: i })
    }
    await analytics.endSession(sessionId, 5)

    // Nothing lost: the session, five steps and the end are all still held.
    expect(pendingCount()).toBe(7)

    // Wi-Fi comes back.
    fetchMock.mockReset()
    fetchMock.mockResolvedValue(jsonResponse({}, 201))
    const sent = await analytics.flushPendingWrites()

    expect(sent).toBe(7)
    expect(pendingCount()).toBe(0)
    expect(posted('/api/events')).toHaveLength(5)
  })

  it('replays the session before the steps that name it', async () => {
    await login()
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))
    const sessionId = (await analytics.startSession('park360'))!
    await analytics.recordStep('park360', 'answer', {}, { sessionId })

    fetchMock.mockReset()
    fetchMock.mockResolvedValue(jsonResponse({}, 201))
    await analytics.flushPendingWrites()

    // Order matters: an event naming a session the server has not seen is
    // rejected, so the opening write has to land first.
    const urls = fetchMock.mock.calls.map(([u]) => String(u))
    expect(urls.indexOf('/api/sessions')).toBeLessThan(urls.indexOf('/api/events'))
    expect(posted('/api/sessions')[0].id).toBe(sessionId)
  })

  it('keeps the steps in the order they were played', async () => {
    await login()
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))
    const sessionId = (await analytics.startSession('football360'))!
    for (const i of [0, 1, 2]) {
      await analytics.recordStep('football360', 'answer', {}, { sessionId, stepIndex: i })
    }

    fetchMock.mockReset()
    fetchMock.mockResolvedValue(jsonResponse({}, 201))
    await analytics.flushPendingWrites()

    expect(posted('/api/events').map((b) => b.step_index)).toEqual([0, 1, 2])
  })

  it('gives every step its own queue entry, so none overwrites another', async () => {
    await login()
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))
    const sessionId = (await analytics.startSession('museum360'))!
    await analytics.recordStep('museum360', 'answer', {}, { sessionId, stepIndex: 0 })
    await analytics.recordStep('museum360', 'answer', {}, { sessionId, stepIndex: 0 })

    // Same game, same step index — still two distinct records.
    expect(pending().filter((e) => e.path === '/api/events')).toHaveLength(2)
  })

  it('drops a step the server refuses for good rather than blocking the queue', async () => {
    await login()
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))
    const sessionId = (await analytics.startSession('museum360'))!
    await analytics.recordStep('museum360', 'answer', {}, { sessionId })
    await analytics.recordStep('museum360', 'answer', {}, { sessionId })

    fetchMock.mockReset()
    // The session is refused (404 — say it overflowed away), then the steps.
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ detail: 'Session not found.' }, 404))
      .mockResolvedValueOnce(jsonResponse({ detail: 'Session not found.' }, 404))
      .mockResolvedValueOnce(jsonResponse({ detail: 'Session not found.' }, 404))

    await analytics.flushPendingWrites()

    // All three are gone rather than one wedging everything behind it.
    expect(pendingCount()).toBe(0)
  })

  it('holds everything when the trainer is signed out, rather than dropping it', async () => {
    await login()
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))
    const sessionId = (await analytics.startSession('museum360'))!
    await analytics.recordStep('museum360', 'answer', {}, { sessionId })

    fetchMock.mockReset()
    fetchMock.mockResolvedValue(jsonResponse({ detail: 'Unauthorized' }, 401))
    await analytics.flushPendingWrites()

    // A 401 is fixable by signing back in; the data has to survive until then.
    expect(pendingCount()).toBe(2)
  })

  it('does not queue anything at all when nobody is logged in', async () => {
    analytics.logout()
    const id = await analytics.startSession('museum360')
    await analytics.recordStep('museum360', 'answer', {})

    expect(id).toBeNull()
    expect(pendingCount()).toBe(0)
  })

  it('keeps a finished level that could not be sent', async () => {
    await login()
    analytics.setActiveStudent('stu-1')
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'))
    await analytics.submitProgress({ game_key: 'park360', level: 'easy', score: 4, total: 5 })
    expect(pending()).toMatchObject([{ path: '/api/progress', body: { student_id: 'stu-1', level: 'easy' } }])
  })

  it('sends each step with an id, so a retry after a lost reply is not a second step', async () => {
    await login()
    fetchMock.mockRejectedValueOnce(new TypeError('reply lost'))
    await analytics.recordStep('park360', 'share', {})
    await vi.waitFor(() => expect(posted('/api/events')).toHaveLength(1))
    fetchMock.mockResolvedValue(jsonResponse({}, 201))
    await vi.waitFor(async () => {
      await analytics.flushPendingWrites()
      expect(pendingCount()).toBe(0)
    })
    const ids = posted('/api/events').map((b) => b.id)
    expect(ids).toHaveLength(2)
    expect(new Set(ids)).toHaveProperty('size', 1)
    expect(ids[0]).toBeTruthy()
  })
})

/** A token whose `sub` claim names the account, as the server's do. */
const tokenFor = (sub: string) => `h.${btoa(JSON.stringify({ sub }))}.s`

describe('a login that runs out in the middle of a game', () => {
  const loginAs = async (sub: string) => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ access_token: tokenFor(sub), token_type: 'bearer', created: false, user: {} }),
    )
    await analytics.login('a@b.com', 'secret123')
  }

  beforeEach(() => {
    vi.stubGlobal('fetch', fetchMock)
    fetchMock.mockReset()
    localStorage.clear()
    clearQueue()
    resetFlushState()
    analytics.logout()
  })

  it('keeps every step and the child, says so once, and sends it all after signing in', async () => {
    const expired = vi.fn()
    const stop = onLoginExpiry(expired)
    await loginAs('trainer-a')
    analytics.setActiveStudent('stu-1')

    fetchMock.mockResolvedValue(jsonResponse({ detail: 'expired' }, 401))
    const sessionId = (await analytics.startSession('museum360'))!
    for (let i = 0; i < 10; i += 1) await analytics.recordStep('museum360', 'answer', {}, { sessionId })
    await analytics.endSession(sessionId, 10)

    expect(expired).toHaveBeenCalledTimes(1)
    expect(analytics.isLoggedIn).toBe(true)
    expect(analytics.activeStudentId).toBe('stu-1')
    expect(pendingCount()).toBe(12)

    fetchMock.mockReset()
    await loginAs('trainer-a')
    fetchMock.mockResolvedValue(jsonResponse({}, 201))
    await analytics.flushPendingWrites()
    expect(pendingCount()).toBe(0)
    expect(posted('/api/events').every((b) => b.student_id === 'stu-1')).toBe(true)
    stop()
  })

  it('carries on by itself when the server accepts the login after all', async () => {
    const heard = vi.fn()
    const stop = onLoginExpiry(heard)
    await loginAs('trainer-a')
    fetchMock.mockResolvedValueOnce(jsonResponse({}, 401))
    await analytics.recordStep('museum360', 'answer', {})
    await vi.waitFor(() => expect(heard).toHaveBeenLastCalledWith(true))

    fetchMock.mockResolvedValue(jsonResponse({ id: 'trainer-a' }))
    await analytics.me()
    expect(heard).toHaveBeenLastCalledWith(false)
    await analytics.flushPendingWrites()
    expect(pendingCount()).toBe(0)
    stop()
  })

  it('never sends one trainer’s steps from another trainer’s account', async () => {
    await loginAs('trainer-a')
    analytics.setActiveStudent('stu-1')
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))
    await analytics.recordStep('museum360', 'answer', {})

    fetchMock.mockReset()
    await loginAs('trainer-b')
    expect(analytics.activeStudentId).toBeNull()
    fetchMock.mockResolvedValue(jsonResponse({}, 201))
    await analytics.flushPendingWrites()
    expect(posted('/api/events')).toHaveLength(0)
    expect(pendingCount()).toBe(1)

    await loginAs('trainer-a')
    await analytics.flushPendingWrites()
    expect(pendingCount()).toBe(0)
  })

  it('a wrong password is not an expired login', async () => {
    const expired = vi.fn()
    const stop = onLoginExpiry(expired)
    await loginAs('trainer-a')
    fetchMock.mockResolvedValueOnce(jsonResponse({ detail: 'Incorrect password' }, 401))
    await expect(analytics.login('a@b.com', 'wrong')).rejects.toThrow()
    expect(expired).not.toHaveBeenCalled()
    stop()
  })
})
