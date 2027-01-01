import { useCallback, useEffect, useRef } from 'react'
import { analytics } from '../services/analytics'
import { useSettings } from '../state/settings'
import { visibilityMetrics } from '../services/visibility'
import { confirmMetrics } from './confirmTracking'
import { GAME_LIST, type GameId } from '../types'

/**
 * The two joint attention games measure the child's head yaw as the outcome —
 * where they looked, and how long it took them to get there. Both controller-free
 * input methods aim with the head, which makes looking *instrumental*: the child
 * turns toward a target in order to select it, not only to share attention. Steps
 * from these games are flagged so the analysis can exclude or adjust them rather
 * than silently pooling contaminated yaw with the rest.
 */
const HEAD_YAW_OUTCOME_GAMES = new Set<GameId>(
  GAME_LIST.filter((g) => g.skill === 'jointattention' && g.mode === 'vr').map((g) => g.id),
)

/** Minimal shape of an `@react-three/xr` store — enough to tell whether an
 *  immersive session is currently presenting. Passed by the 360 games so every
 *  recorded step is tagged with the display mode it came from (review item M2);
 *  the flat games omit it and the flag is simply always false. */
interface XrStoreLike {
  getState: () => { session?: unknown }
}

/** One play session, from Play to the results screen (or to being left). */
interface OpenSession {
  id: Promise<string | null>
  /** Who it is being recorded for. */
  studentId: string | null
  /** Steps recorded so far, which numbers them: a gap or a repeat in
   *  `step_index` is then visible in the exported data. */
  steps: number
}

/** Why a session ended without reaching its results screen. */
type QuitReason = 'left_game' | 'restarted' | 'participant_changed'

export function useGameAnalytics(gameKey: GameId, xrStore?: XrStoreLike) {
  const session = useRef<OpenSession | null>(null)
  /**
   * Whether the game this hook belongs to is still on screen.
   *
   * A stray timer that outlives its game must not keep writing to the study.
   * Park 360 had one: a celebration timeout the unmount cleanup did not know
   * about restarted the round loop on an unmounted component, and because a
   * step happily opens a session when there isn't one, every nudge it then fired
   * landed in a BRAND-NEW park360 session that no child was playing — nudges, no
   * shares, which is exactly the recorded signature of a non-initiating child.
   * The timer itself is fixed where it was created; this is the backstop, so no
   * future game can reintroduce the same corruption.
   */
  const mounted = useRef(true)

  const openSession = useCallback((): OpenSession => {
    const opened: OpenSession = {
      id: analytics.startSession(gameKey),
      studentId: analytics.activeStudentId,
      steps: 0,
    }
    session.current = opened
    // A session that failed to start must not be kept — otherwise every later
    // step in this game silently no-ops instead of trying again.
    void opened.id.then((id) => {
      if (!id && session.current === opened) session.current = null
    })
    return opened
  }, [gameKey])

  // Whether the child is in an immersive VR session right now. The same game
  // yields data from two very different display/input conditions (headset vs
  // flat screen); without this flag they are indistinguishable in the dataset.
  const xrPresenting = useCallback(() => (xrStore ? !!xrStore.getState().session : false), [xrStore])

  // Gaze and controller produce very different response latencies — a dwell
  // answer cannot arrive faster than DWELL_MS — so they must never be pooled. Read
  // from the store rather than subscribed to: the value only matters at the
  // moment a step is written, and it does not change mid-session.
  const inputContext = useCallback(() => {
    const presenting = xrPresenting()
    const { inputMethod, language, voiceOn, soundOn, volume } = useSettings.getState()
    return {
      xrPresenting: presenting,
      inputMethod,
      // What the child could hear, and in which language. The trainer can change
      // all of it mid-session from their phone, so it is taken step by step.
      language,
      voiceOn,
      soundOn,
      volume,
      // Which build produced this step, so a fix shipped during the study can be
      // dated in the data.
      appBuild: __BUILD_STAMP__,
      // only meaningful in a headset — on a flat screen the mouse selects and
      // head yaw is drag-to-look, which the child is not steering to answer
      headYawContaminated: presenting && HEAD_YAW_OUTCOME_GAMES.has(gameKey),
      // How much of this trial the child could not see. Timers and
      // performance.now() run on wall clock while the page is hidden, so a
      // trial spanning a headset break otherwise looks like a very slow
      // response. Recorded on every step so such trials can be excluded.
      ...visibilityMetrics(),
      // What the gaze confirm step cost the child (games/confirmTracking.ts),
      // and only where gaze dwell is what answered. Absent elsewhere on
      // purpose: a recorded 0 then always means "the child armed nothing",
      // never "this game has no dwell step" — the difference between a finding
      // and an artefact of which games are in the roster.
      // …and how forgiving the dwell was set to be for this child. Response
      // latency is bounded below by the dwell time, so trials played at
      // different settings cannot be pooled without it.
      ...(presenting && inputMethod === 'dwell'
        ? { dwellProfile: useSettings.getState().dwellProfile, ...confirmMetrics() }
        : {}),
    }
  }, [xrPresenting, gameKey])

  /** Write one step into `target`. The step's number and context are taken now;
   *  only the write waits for the session id. */
  const writeStep = useCallback(
    (
      target: OpenSession,
      eventType: string,
      payload?: Record<string, unknown>,
      opts?: { stepIndex?: number; score?: number },
    ) => {
      // The tier this step was played at. Added here so that no game can forget
      // it: a step without one is scored and exported as "easy". A payload that
      // names its own difficulty keeps it.
      const difficulty = useSettings.getState().difficulty[gameKey]
      const enriched = { difficulty, ...(payload ?? {}), ...inputContext() }
      const stepIndex = opts?.stepIndex ?? target.steps
      target.steps += 1
      void target.id.then((id) =>
        analytics.recordStep(gameKey, eventType, enriched, {
          ...opts,
          stepIndex,
          sessionId: id ?? undefined,
          studentId: target.studentId,
        }),
      )
    },
    [gameKey, inputContext],
  )

  /**
   * Close the session in hand with its last step.
   *
   * It is let go of here and now, before anything touches the network. It used
   * to be let go of only once the upload had finished, so a child who pressed
   * Play again on slow Wi-Fi had their new game's session wiped from under them
   * and the game split across two.
   */
  const closeSession = useCallback(
    (lastStep: string, payload?: Record<string, unknown>, finalScore?: number) => {
      const ending = session.current
      if (!ending) return
      session.current = null
      writeStep(ending, lastStep, payload, { score: finalScore })
      void ending.id.then((id) => {
        if (id) void analytics.endSession(id, finalScore)
      })
    },
    [writeStep],
  )

  const quit = useCallback(
    (reason: QuitReason) => closeSession('game_quit', { reason }),
    [closeSession],
  )

  /** The session to record into, opening one when there is none. */
  const currentSession = useCallback((): OpenSession => {
    // The trainer switched participant in the middle of a game. What follows is
    // the new child's, and must not be filed inside the previous child's session.
    if (session.current && session.current.studentId !== analytics.activeStudentId) {
      quit('participant_changed')
    }
    return session.current ?? openSession()
  }, [openSession, quit])

  // Leaving a game part-way closes its session, so the minutes the child did play
  // count and the game reads as unfinished rather than as still open.
  const quitRef = useRef(quit)
  quitRef.current = quit
  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
      quitRef.current('left_game')
    }
  }, [])

  const recordStep = useCallback(
    (eventType: string, payload?: Record<string, unknown>, opts?: { stepIndex?: number; score?: number }) => {
      if (!mounted.current) return
      writeStep(currentSession(), eventType, payload, opts)
    },
    [currentSession, writeStep],
  )

  const finishGame = useCallback(
    (finalScore: number) => {
      currentSession()
      closeSession('game_over', undefined, finalScore)
    },
    [currentSession, closeSession],
  )

  /**
   * Begin a fresh session. Every game calls this the moment play starts.
   *
   * The session is opened here rather than at the child's first action, so a
   * child who sits through a whole game without doing anything leaves a record of
   * exactly that, and the minutes count from when play began.
   */
  const resetSession = useCallback(() => {
    quit('restarted')
    openSession()
    recordStep('game_start')
  }, [quit, openSession, recordStep])

  return { recordStep, finishGame, resetSession }
}
