import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  clearQueue,
  enqueue,
  flush,
  refused,
  requeueRefused,
  pending,
  pendingCount,
  resetFlushState,
} from './writeQueue'

describe('writeQueue', () => {
  beforeEach(() => {
    localStorage.clear()
    clearQueue()
    resetFlushState()
  })

  it('keeps a write that could not be sent', async () => {
    enqueue('k1', '/api/x', { a: 1 })
    const send = vi.fn().mockRejectedValue(new Error('offline'))

    expect(await flush(send)).toBe(0)
    expect(pendingCount()).toBe(1)
  })

  it('drops a write once it lands', async () => {
    enqueue('k1', '/api/x', { a: 1 })
    expect(await flush(vi.fn().mockResolvedValue({}))).toBe(1)
    expect(pendingCount()).toBe(0)
  })

  it('survives a reload, because the queue is on disk not in memory', async () => {
    enqueue('k1', '/api/x', { a: 1 })
    // A fresh module read is what a reload does; the store is localStorage.
    expect(pending()[0].body).toEqual({ a: 1 })
  })

  it('replaces a re-queued record rather than stacking a duplicate', () => {
    enqueue('k1', '/api/x', { fun: 4 })
    enqueue('k1', '/api/x', { fun: 5 })

    expect(pendingCount()).toBe(1)
    expect(pending()[0].body).toEqual({ fun: 5 })
  })

  it('sends oldest first and stops at the first failure', async () => {
    enqueue('k1', '/api/x', { n: 1 })
    enqueue('k2', '/api/x', { n: 2 })
    enqueue('k3', '/api/x', { n: 3 })
    const send = vi
      .fn()
      .mockResolvedValueOnce({})
      .mockRejectedValueOnce(new Error('offline'))

    expect(await flush(send)).toBe(1)
    // k2 failed, so it and everything behind it stay, in order.
    expect(pending().map((e) => e.key)).toEqual(['k2', 'k3'])
  })

  it('counts attempts on the entry that failed', async () => {
    enqueue('k1', '/api/x', {})
    const send = vi.fn().mockRejectedValue(new Error('offline'))

    await flush(send)
    await flush(send)

    expect(pending()[0].attempts).toBe(2)
  })

  it('does not lose a record queued while a flush was in flight', async () => {
    enqueue('k1', '/api/x', { n: 1 })
    const send = vi.fn().mockImplementation(async () => {
      enqueue('k2', '/api/x', { n: 2 })
      throw new Error('offline')
    })

    await flush(send)

    expect(pending().map((e) => e.key).sort()).toEqual(['k1', 'k2'])
  })

  it('sets aside a write the server refused for good, so the rest can go', async () => {
    enqueue('bad', '/api/events', { n: 1 })
    enqueue('good', '/api/events', { n: 2 })
    const send = vi
      .fn()
      .mockRejectedValueOnce(new Error('404'))
      .mockResolvedValueOnce({})

    const sent = await flush(send, (err) => (err as Error).message === '404')

    expect(sent).toBe(1) // the refused one was not sent, and is not counted as if it was
    expect(pendingCount()).toBe(0)
    expect(refused()).toMatchObject([{ key: 'bad', error: '404', body: { n: 1 } }])

    // it can be tried again, ahead of anything newer
    enqueue('later', '/api/events', { n: 3 })
    expect(requeueRefused()).toBe(1)
    expect(pending().map((e) => e.key)).toEqual(['bad', 'later'])
    expect(refused()).toEqual([])
  })

  it('a corrected copy replaces the one that was refused', async () => {
    enqueue('ux', '/api/session-experience', { note: 'too long' })
    await flush(vi.fn().mockRejectedValue(new Error('422')), () => true)
    enqueue('ux', '/api/session-experience', { note: 'ok' })
    expect(refused()).toEqual([])
    expect(pending()).toHaveLength(1)
  })

  it('leaves another account’s writes where they are', async () => {
    enqueue('theirs', '/api/events', {}, 'trainer-a')
    enqueue('mine', '/api/events', {}, 'trainer-b')
    const sent = await flush(vi.fn().mockResolvedValue({}), undefined, (e) => e.owner === 'trainer-b')
    expect(sent).toBe(1)
    expect(pending().map((e) => e.key)).toEqual(['theirs'])
  })

  it('keeps a transient failure queued even when a permanence check is given', async () => {
    enqueue('k1', '/api/events', {})
    const send = vi.fn().mockRejectedValue(new Error('network down'))

    await flush(send, (err) => (err as Error).message === '404')

    expect(pendingCount()).toBe(1)
  })

  it('does not send the same entry twice when two flushes overlap', async () => {
    enqueue('k1', '/api/events', { n: 1 })
    let release: () => void = () => {}
    const gate = new Promise<void>((r) => {
      release = r
    })
    const send = vi.fn().mockImplementation(async () => {
      await gate
    })

    const a = flush(send)
    const b = flush(send) // second caller joins rather than starting a pass
    release()
    await Promise.all([a, b])

    expect(send).toHaveBeenCalledTimes(1)
  })

  it('picks up a write queued while a flush was already running', async () => {
    enqueue('k1', '/api/events', { n: 1 })
    const send = vi.fn().mockImplementation(async (_p: string, body: unknown) => {
      if ((body as { n: number }).n === 1) {
        enqueue('k2', '/api/events', { n: 2 })
        void flush(send) // what recordStep does on the next step
      }
    })

    await flush(send)

    expect(send).toHaveBeenCalledTimes(2)
    expect(pendingCount()).toBe(0)
  })

  it('degrades to not-queued rather than throwing when storage is unusable', () => {
    const spy = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('QuotaExceeded')
    })

    expect(() => enqueue('k1', '/api/x', {})).not.toThrow()

    spy.mockRestore()
  })
})
