import { describe, it, expect, vi, beforeEach } from 'vitest'
import { renderHook, act } from '@testing-library/react'

vi.mock('../services/analytics', () => ({
  analytics: {
    startSession: vi.fn(async () => 'sess-1'),
    endSession: vi.fn(async () => {}),
    recordStep: vi.fn(async () => {}),
  },
}))

import { useGameAnalytics } from './useGameAnalytics'
import { beginHeadWindow } from './headTracking'
import { notePageHidden, notePageVisible, resetVisibilityForTest } from '../services/visibility'
import { noteAim, resetConfirmForTest } from './confirmTracking'
import { analytics } from '../services/analytics'
import { useSettings } from '../state/settings'

describe('useGameAnalytics', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    useSettings.getState().setInputMethod('dwell')
    resetVisibilityForTest()
    resetConfirmForTest()
  })

  it('starts a session lazily on the first recordStep, then reuses it', async () => {
    const { result } = renderHook(() => useGameAnalytics('emotionrecognition'))
    await act(async () => { result.current.recordStep('answer', { correct: true }) })
    await act(async () => { result.current.recordStep('answer', { correct: false }) })
    expect(analytics.startSession).toHaveBeenCalledTimes(1)
    expect(analytics.recordStep).toHaveBeenCalledTimes(2)
    expect((analytics.recordStep as any).mock.calls[1][3]).toMatchObject({ sessionId: 'sess-1' })
  })

  it('tags every step with xrPresenting=false when no xrStore is passed (flat game)', async () => {
    const { result } = renderHook(() => useGameAnalytics('emotionrecognition'))
    await act(async () => { result.current.recordStep('answer', { correct: true }) })
    expect((analytics.recordStep as any).mock.calls[0][2]).toMatchObject({ correct: true, xrPresenting: false })
  })

  it('tags steps with xrPresenting=true while an immersive session is active', async () => {
    const xrStore = { getState: () => ({ session: {} }) }
    const { result } = renderHook(() => useGameAnalytics('museum360', xrStore))
    await act(async () => { result.current.recordStep('answer', { correct: true }) })
    expect((analytics.recordStep as any).mock.calls[0][2]).toMatchObject({ xrPresenting: true })
  })

  it('finishGame records game_over and ends the session', async () => {
    const { result } = renderHook(() => useGameAnalytics('blocks'))
    await act(async () => { result.current.finishGame(7) })
    expect(analytics.recordStep).toHaveBeenCalledWith(
      'blocks',
      'game_over',
      // objectContaining, not an exact match: this is the shared context every
      // step carries, and it grows (visibility metrics, and whatever comes
      // next). Pinning the whole shape here just breaks on every addition.
      expect.objectContaining({ xrPresenting: false, inputMethod: 'dwell', headYawContaminated: false }),
      expect.objectContaining({ score: 7 }),
    )
    expect(analytics.endSession).toHaveBeenCalledWith('sess-1', 7)
  })

  it('tags every step with the selection method, so gaze and controller latencies are separable', async () => {
    const { result } = renderHook(() => useGameAnalytics('emotionrecognition'))
    await act(async () => { result.current.recordStep('answer', { correct: true }) })
    expect((analytics.recordStep as any).mock.calls[0][2]).toMatchObject({ inputMethod: 'dwell' })

    useSettings.getState().setInputMethod('controller')
    await act(async () => { result.current.recordStep('answer', { correct: true }) })
    expect((analytics.recordStep as any).mock.calls[1][2]).toMatchObject({ inputMethod: 'controller' })
  })

  it('flags head yaw as selection-contaminated only for the JA games in a headset', async () => {
    const inXr = { getState: () => ({ session: {} }) }
    const flat = { getState: () => ({ session: undefined }) }

    // joint attention game, in a headset: the child steers their head to answer
    const ja = renderHook(() => useGameAnalytics('museum360', inXr))
    await act(async () => { ja.result.current.recordStep('answer') })
    expect((analytics.recordStep as any).mock.calls[0][2]).toMatchObject({ headYawContaminated: true })

    // same game on a flat screen: the mouse selects, yaw is only drag-to-look
    const jaFlat = renderHook(() => useGameAnalytics('park360', flat))
    await act(async () => { jaFlat.result.current.recordStep('answer') })
    expect((analytics.recordStep as any).mock.calls[1][2]).toMatchObject({ headYawContaminated: false })

    // a headset game whose outcome is not head yaw
    const other = renderHook(() => useGameAnalytics('football360', inXr))
    await act(async () => { other.result.current.recordStep('answer') })
    expect((analytics.recordStep as any).mock.calls[2][2]).toMatchObject({ headYawContaminated: false })
  })

  it('tags every step with how much of the trial the page was hidden', async () => {
    const { result } = renderHook(() => useGameAnalytics('museum360'))

    beginHeadWindow(0) // trial opens (this also opens the visibility window)
    await act(async () => { result.current.recordStep('answer') })
    expect((analytics.recordStep as any).mock.calls[0][2]).toMatchObject({
      pageWasHidden: false,
      pageHideCount: 0,
    })

    // the child takes the headset off mid-trial and comes back
    beginHeadWindow(1000)
    notePageHidden(1500)
    notePageVisible(4000)
    await act(async () => { result.current.recordStep('answer') })
    const p = (analytics.recordStep as any).mock.calls[1][2]
    expect(p.pageWasHidden).toBe(true)
    expect(p.pageHideCount).toBe(1)
    expect(p.pageHiddenMs).toBeGreaterThanOrEqual(2500)
  })

  it('tags a gaze trial with what the confirm step cost the child', async () => {
    const inXr = { getState: () => ({ session: {} }) }
    const { result } = renderHook(() => useGameAnalytics('museum360', inXr))

    beginHeadWindow(0)
    // found the exhibit, then fought an unsteady head to confirm it
    noteAim({ armedNew: true, drainedMs: 0, brokeOff: false, fire: false }, 2000)
    noteAim({ armedNew: false, drainedMs: 120, brokeOff: true, fire: false }, 2600)
    noteAim({ armedNew: false, drainedMs: 0, brokeOff: false, fire: true }, 4200)

    await act(async () => { result.current.recordStep('answer') })
    expect((analytics.recordStep as any).mock.calls[0][2]).toMatchObject({
      dwellArmToConfirmMs: 2200,
      dwellConfirmBreaks: 1,
      dwellDrainedMs: 120,
      dwellArmedNoConfirm: false,
    })
  })

  it('leaves the confirm fields off a step gaze dwell did not answer', async () => {
    const inXr = { getState: () => ({ session: {} }) }
    const flat = { getState: () => ({ session: undefined }) }
    beginHeadWindow(0)
    noteAim({ armedNew: true, drainedMs: 0, brokeOff: false, fire: false }, 0)

    // a controller answered this one: a 0 here would read as "armed nothing"
    useSettings.getState().setInputMethod('controller')
    const byController = renderHook(() => useGameAnalytics('museum360', inXr))
    await act(async () => { byController.result.current.recordStep('answer') })
    expect((analytics.recordStep as any).mock.calls[0][2]).not.toHaveProperty('dwellArmCount')

    // and a flat-screen game has no confirm step at all
    useSettings.getState().setInputMethod('dwell')
    const onScreen = renderHook(() => useGameAnalytics('museum360', flat))
    await act(async () => { onScreen.result.current.recordStep('answer') })
    expect((analytics.recordStep as any).mock.calls[1][2]).not.toHaveProperty('dwellArmCount')
  })

  it('tags every step with the difficulty the game is set to', async () => {
    useSettings.getState().setDifficulty('football360', 'hard')
    const { result } = renderHook(() => useGameAnalytics('football360'))
    await act(async () => { result.current.recordStep('roll_return', { correct: true }) })
    expect((analytics.recordStep as any).mock.calls[0][2]).toMatchObject({ difficulty: 'hard' })
    useSettings.getState().setDifficulty('football360', 'easy')
  })

  describe('where a session begins and ends', () => {
    const steps = () =>
      (analytics.recordStep as any).mock.calls.map((c: any[]) => [c[1], c[3].sessionId, c[3].stepIndex])

    beforeEach(() => {
      let n = 0
      ;(analytics.startSession as any).mockImplementation(async () => `s${++n}`)
      ;(analytics as any).activeStudentId = 'ada'
    })

    it('opens the session when play starts, before the child does anything', async () => {
      const { result } = renderHook(() => useGameAnalytics('park360'))
      await act(async () => { result.current.resetSession() })
      expect(steps()).toEqual([['game_start', 's1', 0]])
    })

    it('does not split the next game when Play again is pressed during a slow upload', async () => {
      let finishUpload: () => void = () => {}
      ;(analytics.endSession as any).mockImplementationOnce(
        () => new Promise<void>((r) => { finishUpload = r }),
      )
      const { result } = renderHook(() => useGameAnalytics('park360'))
      await act(async () => { result.current.resetSession() })
      await act(async () => { result.current.finishGame(3) })
      await act(async () => { result.current.resetSession() })
      await act(async () => { result.current.recordStep('share') })
      await act(async () => { finishUpload() })
      await act(async () => { result.current.recordStep('share') })
      expect(steps()).toEqual([
        ['game_start', 's1', 0], ['game_over', 's1', 1],
        ['game_start', 's2', 0], ['share', 's2', 1], ['share', 's2', 2],
      ])
      expect(analytics.startSession).toHaveBeenCalledTimes(2)
    })

    it('closes a game that is left part-way, and marks it as quit', async () => {
      const { result, unmount } = renderHook(() => useGameAnalytics('park360'))
      await act(async () => { result.current.resetSession() })
      await act(async () => { unmount() })
      expect((analytics.recordStep as any).mock.calls[1].slice(1, 3)).toMatchObject(['game_quit', { reason: 'left_game' }])
      expect(analytics.endSession).toHaveBeenCalledWith('s1', undefined)
    })

    it('does not quit a game that already finished', async () => {
      const { result, unmount } = renderHook(() => useGameAnalytics('park360'))
      await act(async () => { result.current.resetSession() })
      await act(async () => { result.current.finishGame(3) })
      await act(async () => { unmount() })
      expect(steps().map((s: any[]) => s[0])).toEqual(['game_start', 'game_over'])
      expect(analytics.endSession).toHaveBeenCalledTimes(1)
    })

    it('never files one child’s steps in another child’s session', async () => {
      const { result } = renderHook(() => useGameAnalytics('park360'))
      await act(async () => { result.current.resetSession() })
      ;(analytics as any).activeStudentId = 'bea'
      await act(async () => { result.current.recordStep('share') })
      const calls = (analytics.recordStep as any).mock.calls.map((c: any[]) => [c[1], c[3].sessionId, c[3].studentId])
      expect(calls).toEqual([
        ['game_start', 's1', 'ada'], ['game_quit', 's1', 'ada'], ['share', 's2', 'bea'],
      ])
    })

    it('tags steps with the level, language, sound and build', async () => {
      const { result } = renderHook(() => useGameAnalytics('park360'))
      await act(async () => { result.current.finishGame(3) })
      expect((analytics.recordStep as any).mock.calls[0][2]).toMatchObject({
        difficulty: 'easy', language: 'en', voiceOn: true, soundOn: true, volume: 1, appBuild: expect.any(String),
      })
    })
  })
})
