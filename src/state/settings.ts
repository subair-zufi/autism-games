import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { Difficulty, DwellProfile, GameId, InputMethod, PlayMode } from '../types'
import type { Lang } from '../i18n/strings'

/**
 * The settings that belong to the child rather than to the headset.
 *
 * All of these were per device, so the second child of the day inherited the
 * first one's level, gaze tuning and volume, and never got the practice round,
 * because somebody else had already done it. Language, voice and sounds stay with
 * the device: those are the site's choice and are the same for everyone there.
 */
export interface ChildSettings {
  difficulty: Record<GameId, Difficulty>
  inputMethod: InputMethod
  dwellProfile: DwellProfile
  vrPracticeDone: boolean
  volume: number
}

/** Key in `childSettings` for play with no participant selected. */
const NOBODY = ''

interface SettingsState {
  /** Everyone's settings but the current child's, which are the live ones below. */
  childSettings: Record<string, ChildSettings>
  /** Whose settings the live ones are. Undefined on a device that has not picked
   *  anyone since this was introduced. */
  settingsFor: string | undefined
  voiceOn: boolean
  soundOn: boolean
  /**
   * Master level for everything the child hears, 0..1 — the chimes, the praise
   * clips, the spoken prompts, and the video clips in the two Emotion Clips
   * games.
   *
   * `voiceOn`/`soundOn` are booleans, so until this existed the only lever a
   * trainer had for a sound-sensitive child was off — which also removes the
   * task's spoken instruction. Worse, the clips' own audio was outside even
   * that: nothing ever set `muted` or `volume` on the <video>, so muting the
   * app left the loudest thing in it playing at full level (review C2).
   *
   * Set at intake and changeable live from the trainer's phone, like
   * `dwellProfile` — the point is to reach a child who is already wearing the
   * headset.
   */
  volume: number
  // The single language every prompt, option and spoken line is shown in
  // (English or Malayalam), chosen in Profile → Language. Prompts used to show
  // both languages at once; now only this one is rendered and spoken.
  language: Lang
  difficulty: Record<GameId, Difficulty>
  // Which build of each skill's games Home shows — flipped from the
  // persistent header toggle so the choice survives navigation and reloads.
  playMode: PlayMode
  // How the child selects inside the 360 games — resting their gaze on the
  // target, or the controller ray. Set once per child at intake, and also
  // switchable in-world (the headset hides this page).
  inputMethod: InputMethod
  // How forgiving that gaze dwell is for this child — set at intake from how
  // steadily they can hold a look, and changeable from the trainer's remote
  // when a session shows the setting was wrong. Recorded on every gaze step.
  dwellProfile: DwellProfile
  // Whether the child has completed the one-time shared VR/360 practice
  // scene (look-around + tap gesture) — every 360 game checks this before its
  // very first real session so headset novelty isn't confounded with the
  // skill being measured (review U2). Kept per child, once done.
  vrPracticeDone: boolean
  setVoiceOn: (v: boolean) => void
  setSoundOn: (v: boolean) => void
  setVolume: (v: number) => void
  setLanguage: (lang: Lang) => void
  setDifficulty: (game: GameId, d: Difficulty) => void
  setPlayMode: (mode: PlayMode) => void
  setInputMethod: (m: InputMethod) => void
  setDwellProfile: (p: DwellProfile) => void
  setVrPracticeDone: (v: boolean) => void
  /** Put the current child's settings away and bring out this one's. */
  switchChild: (studentId: string | null) => void
}

/** Keep a level in range, and treat junk (NaN, a string from an older console)
 *  as "leave it alone" rather than silencing the child's session. */
export function clampVolume(v: unknown, fallback = 1): number {
  const n = typeof v === 'number' ? v : Number.NaN
  if (!Number.isFinite(n)) return fallback
  return Math.min(1, Math.max(0, n))
}

/**
 * The levels the trainer's remote steps through, loudest first.
 *
 * Their console has chips, not sliders — it gets pressed with one thumb while
 * watching a child who has just flinched — so the control steps DOWN and wraps
 * back to full at the bottom, because down is the direction someone reaching
 * for it is almost always going.
 */
export const VOLUME_STEPS: readonly number[] = [1, 0.75, 0.5, 0.25, 0]

/** The next level down from `current`, wrapping to full below the quietest. */
export function nextVolumeStep(current: number | undefined): number {
  const now = clampVolume(current)
  return VOLUME_STEPS.find((v) => v < now - 0.01) ?? 1
}

const DWELL_PROFILE_IDS: ReadonlySet<string> = new Set<DwellProfile>([
  'standard',
  'extended',
  'high-support',
])

const EASY_EVERYWHERE: Record<GameId, Difficulty> = { emotionrecognition: 'easy', emotionrecognition360: 'easy', blocks: 'easy', playroom360: 'easy', rollback: 'easy', football360: 'easy', museum: 'easy', museum360: 'easy', identifyemotions: 'easy', identifyemotions360: 'easy', calmcrew: 'easy', discovery: 'easy', park360: 'easy' }

/** Where every child starts. */
const NEW_CHILD: ChildSettings = {
  difficulty: EASY_EVERYWHERE,
  // gaze by default: nothing to hold, which is the point of the whole feature
  inputMethod: 'dwell',
  // the tuning every child played before the profile existed, so an
  // unchanged setup keeps behaving exactly as it did
  dwellProfile: 'standard',
  vrPracticeDone: false,
  // full, which is how every session before this setting existed played
  volume: 1,
}

/** Saved settings, made safe for this build. A headset can be carrying values an
 *  older or newer one wrote. */
function cleanChild(p: Partial<ChildSettings> | undefined, fallback: ChildSettings): ChildSettings {
  return {
    // Deep-merge so saved state from an older version (missing newer game
    // keys) still gets defaults for every game — otherwise a stale store
    // would leave e.g. difficulty.museum undefined and crash that game.
    difficulty: { ...fallback.difficulty, ...(p?.difficulty ?? {}) },
    // 'poke' (bare-hand poke of an in-reach pad) was removed after Quest
    // testing. Devices that ran that build still have it persisted, and
    // it would otherwise leave them with no working selection at all.
    inputMethod:
      p?.inputMethod === 'dwell' || p?.inputMethod === 'controller' ? p.inputMethod : fallback.inputMethod,
    // a headset carrying a value this build doesn't know would otherwise
    // index DWELL_PROFILES to undefined and leave the child unable to
    // select at all
    dwellProfile: DWELL_PROFILE_IDS.has(p?.dwellProfile as string)
      ? (p!.dwellProfile as DwellProfile)
      : fallback.dwellProfile,
    vrPracticeDone: p?.vrPracticeDone ?? fallback.vrPracticeDone,
    // a headset carrying a junk level would otherwise multiply every
    // gain by NaN and leave the child with no sound at all
    volume: clampVolume(p?.volume, fallback.volume),
  }
}

export const useSettings = create<SettingsState>()(
  persist(
    (set) => ({
      ...NEW_CHILD,
      childSettings: {},
      settingsFor: undefined,
      voiceOn: true,
      soundOn: true,
      language: 'en',
      playMode: 'desktop',
      setVoiceOn: (voiceOn) => set({ voiceOn }),
      setSoundOn: (soundOn) => set({ soundOn }),
      setVolume: (v) => set({ volume: clampVolume(v) }),
      setLanguage: (language) => set({ language }),
      setDifficulty: (game, d) =>
        set((s) => ({ difficulty: { ...s.difficulty, [game]: d } })),
      setPlayMode: (playMode) => set({ playMode }),
      setInputMethod: (inputMethod) => set({ inputMethod }),
      setDwellProfile: (dwellProfile) => set({ dwellProfile }),
      setVrPracticeDone: (vrPracticeDone) => set({ vrPracticeDone }),
      switchChild: (studentId) =>
        set((s) => {
          const key = studentId ?? NOBODY
          if (key === s.settingsFor) return s
          // First run since settings became per child: what the device holds was
          // set up for whoever is selected on it right now.
          if (s.settingsFor === undefined) return { settingsFor: key }
          const { difficulty, inputMethod, dwellProfile, vrPracticeDone, volume } = s
          return {
            settingsFor: key,
            childSettings: {
              ...s.childSettings,
              [s.settingsFor]: { difficulty, inputMethod, dwellProfile, vrPracticeDone, volume },
            },
            ...cleanChild(s.childSettings[key], NEW_CHILD),
          }
        }),
    }),
    {
      name: 'autism-settings',
      merge: (persisted, current) => {
        const p = (persisted ?? {}) as Partial<SettingsState>
        return { ...current, ...p, ...cleanChild(p, current) }
      },
    },
  ),
)
