/**
 * Analytics client for the Autism Games app.
 *
 * Copy this into `src/services/analytics.ts`.
 *
 * Behaviour (matches the product requirements):
 *  - Sign-up and login are optional. The JWT is persisted in localStorage.
 *  - Sign-up *is* login: a successful sign-up stores the token and signs the player in.
 *    Calling `signup` again with the same email + password just logs back in.
 *  - Steps are recorded ONLY when a player is logged in. If not logged in,
 *    `recordStep` / `startSession` etc. resolve to no-ops, so you can call them
 *    unconditionally from game code.
 *  - The logged-in account is a *mentor*. A mentor manages one or more
 *    *students* (add/edit on the home page) and switches the active student
 *    during play. Whichever student is active is attached automatically to
 *    every session and step (`student_id`), so the admin dashboard can break
 *    analytics down per student. The active student is persisted so it
 *    survives reloads.
 *
 * Configure the server URL with the Vite env var `VITE_ANALYTICS_API`
 * (e.g. VITE_ANALYTICS_API=http://localhost:8000). Defaults to same-origin "".
 */

import { newId } from "./ids";
import { announceLoginExpiry } from "./loginExpiry";
import { enqueue, flush, pending, pendingCount, refused, requeueRefused } from "./writeQueue";

/** An error carrying the HTTP status, so the write queue can tell a server
 *  that refused a record for good from one that is merely unreachable. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/**
 * Whether a failed write should be set aside rather than retried forever.
 *
 * A 4xx means the server understood and refused: a step naming a session that
 * overflowed out of the queue, a participant since deleted. Retrying cannot
 * help, and the entry would sit at the head of the queue holding up every
 * record behind it. 401 is excluded — a signed-out trainer signing back in
 * fixes that, and their data must survive until they do. So are 408 and 429,
 * which are explicitly "try again".
 */
function isPermanentFailure(err: unknown): boolean {
  const status = err instanceof ApiError ? err.status : 0;
  if (status === 401 || status === 408 || status === 429) return false;
  return status >= 400 && status < 500;
}


const API_BASE: string =
  (import.meta as any).env?.VITE_ANALYTICS_API ?? "";

/** Where this build points by default. The trainer remote can be re-pointed at
 *  another server at runtime (a laptop on the room's Wi-Fi when there is no
 *  internet), so it needs to know what "default" means — see remote/client.ts. */
export const DEFAULT_API_BASE = API_BASE;
/** The account a token belongs to (its `sub` claim), or undefined when it cannot
 *  be read. Used only to keep one trainer's queued records from being sent under
 *  another's login; the server is what actually checks the token. */
function tokenOwner(token: string | null): string | undefined {
  try {
    const part = token!.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    const sub = JSON.parse(atob(part)).sub;
    return typeof sub === "string" ? sub : undefined;
  } catch {
    return undefined;
  }
}

/** How long one queued write may take before it is abandoned and retried. On
 *  failing Wi-Fi a request can hang for minutes with everything recorded since
 *  waiting behind it. Safe to retry: every write carries its own id. */
const SEND_TIMEOUT_MS = 30_000;

/** How often a device that is simply left open renews its login. */
const RENEW_EVERY_MS = 24 * 60 * 60 * 1000;

const TOKEN_KEY = "ag_player_token";
const STUDENT_KEY = "ag_active_student";

export interface SignupInput {
  email: string;
  password: string;
  full_name?: string;
  designation?: string;
  organisation?: string;
  mobile_number?: string;
  avatar?: string;
  address_line1?: string;
  address_line2?: string;
  city?: string;
  state?: string;
  postal_code?: string;
  country?: string;
  education_level?: string;
  institution?: string;
  field_of_study?: string;
}

/** One completed session user-experience record. Every rating runs 1 (low) to
 *  5 (high), comfort included, so no scale is inverted against another. */
export interface SessionExperienceInput {
  /** Identifies this record. The same id again is a correction; a new id on a day
   *  that already has a record is that day's next session, never an overwrite. */
  id?: string;
  student_id: string;
  /** The visit, as YYYY-MM-DD. Records join to telemetry on child + day. */
  visit_date: string;
  session_ordinal?: number;
  /** "" is the session's own trainer; a name marks an independent second
   *  rating for the inter-rater reliability subsample. */
  rater_id?: string;
  is_second_rating?: boolean;

  games_played?: string[] | null;
  minutes?: number | null;

  child_fun?: number | null;
  child_feeling?: number | null;
  child_play_again?: "yes" | "maybe" | "no" | null;

  rated_engagement?: number | null;
  rated_independence?: number | null;
  rated_comfort?: number | null;
  rated_enjoyment?: number | null;
  rated_willingness?: number | null;

  went_well?: string | null;
  was_difficult?: string | null;
  different_from_last?: string | null;

  stopped_early?: boolean;
  stop_reason?: string | null;
}

export interface SessionExperience extends SessionExperienceInput {
  id: string;
  session_ordinal: number;
  rater_id: string;
  is_second_rating: boolean;
  stopped_early: boolean;
  created_at: string;
  updated_at: string;
}

/** What became of a submitted record. */
export type SubmitResult =
  | { status: "saved" | "queued" | "signed-out" }
  | { status: "refused"; error: string };

/** Editable mentor-profile fields (Complete Your Profile / Profile screens). */
export interface ProfileInput {
  full_name?: string | null;
  designation?: string | null;
  organisation?: string | null;
  mobile_number?: string | null;
  avatar?: string | null;
}

export interface PlayerUser {
  id: string;
  email: string;
  full_name: string | null;
  designation: string | null;
  organisation: string | null;
  mobile_number: string | null;
  avatar: string | null;
  city: string | null;
  education_level: string | null;
  [key: string]: unknown;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  created: boolean;
  user: PlayerUser;
}

export interface Student {
  id: string;
  mentor_id: string;
  full_name: string;
  date_of_birth: string | null;
  notes: string | null;
  avatar: string | null;
  gender: string | null;
  parent_guardian_name: string | null;
  parent_contact: string | null;
  autism_level: string | null;
  iq_score: number | null;
  rehabilitation_centre: string | null;
  participant_code: string | null;
  is_active: boolean;
  created_at: string;
}

export interface StudentInput {
  full_name: string;
  date_of_birth?: string | null;
  notes?: string | null;
  avatar?: string | null;
  gender?: string | null;
  parent_guardian_name?: string | null;
  parent_contact?: string | null;
  autism_level?: string | null;
  iq_score?: number | null;
  rehabilitation_centre?: string | null;
}

/** Composite progress report for one student (Progress dashboard). */
export interface StudentReport {
  student_id: string;
  summary: {
    completion_pct: number;
    games_done: number;
    total_games: number;
    sessions: number;
  };
  timeseries: { label: string; value: number }[];
  by_game: { game_key: string; activities: number }[];
  recent: { game_key: string; label: string; when: string; score: number | null }[];
}

/** Per-emotion first-attempt performance (Emotion Recognition + Emotion Clips). */
export interface EmotionStat {
  emotion: string;
  total: number;
  correct: number;
  accuracy: number; // 0..1
  median_latency_ms: number | null;
}

/** Per-student emotion identification profile: `confusion[shown][picked]`
 *  counts first attempts — the diagonal is correct, off-diagonal cells show
 *  which emotion the child confused the shown one with. */
export interface EmotionReport {
  student_id: string;
  emotions: string[];
  confusion: Record<string, Record<string, number>>;
  stats: EmotionStat[];
}

/** Standardised 0–100 score for one game (chance-corrected first-attempt
 *  accuracy) plus secondary metrics and pre/post improvement. See the server's
 *  `app/scoring.py` for the exact definition. */
export interface GameScore {
  game_key: string;
  skill: string;
  score: number | null; // 0–100, chance-corrected
  raw_accuracy: number | null; // 0–1, uncorrected
  n_trials: number;
  n_sessions: number;
  median_latency_ms: number | null;
  baseline_score: number | null; // first session (pre)
  latest_score: number | null; // most recent session (post)
  delta: number | null; // latest − baseline (improvement)
  /** Difficulty tier at each end of `delta`. Levels are freely selectable, so
   *  the two ends need not match — and when they don't the delta compares two
   *  different tasks, since chance-correction handles the option count but not
   *  the subtler cues and faded hints a harder tier adds. */
  baseline_level: string;
  latest_level: string;
  /** True when both ends sat at the same tier, i.e. the delta is like-for-like.
   *  False (or an unknown tier) hides the improvement chip. */
  delta_same_level: boolean;
}

/** Mean 0–100 score across the games that train one target skill. */
export interface SkillScore {
  skill: string;
  label: string;
  score: number | null;
  delta: number | null;
  n_games: number;
  games: GameScore[];
}

/** Per-participant standardised profile: composite social-emotional score, the
 *  three skill scores, per-game scores, and improvement at every level. */
export interface ParticipantSkillReport {
  student_id: string;
  composite: number | null;
  composite_delta: number | null;
  n_sessions: number;
  n_trials: number;
  skills: SkillScore[];
}

/** Mean / SD / mean-improvement of one metric across a cohort. */
export interface GroupStat {
  metric: string; // "composite" or a skill id
  label: string;
  mean: number | null;
  sd: number | null;
  mean_delta: number | null;
  n: number;
}

export interface GroupBreakdown {
  group: string; // demographic bucket, or "all"
  n_participants: number;
  stats: GroupStat[];
}

/** Cohort-level scores, optionally split by a demographic dimension. */
export interface GroupReport {
  group_by: string; // overall | gender | autism_level | age_band | iq_band
  total_participants: number;
  breakdowns: GroupBreakdown[];
}

/** How a group report may be sliced. */
export type GroupBy = "overall" | "gender" | "autism_level" | "age_band" | "iq_band";

/** A learner's saved progress on one level of a level-based game. */
export interface LevelProgress {
  id: string;
  student_id: string | null;
  game_key: string;
  level: string;
  attempts: number;
  best_score: number;
  best_accuracy: number;
  unlocked: boolean;
  passed: boolean;
  mastered: boolean;
  updated_at: string;
}

export interface ProgressSubmit {
  game_key: string;
  level: string;
  score: number;
  total: number;
}

class AnalyticsClient {
  private token: string | null =
    typeof localStorage !== "undefined" ? localStorage.getItem(TOKEN_KEY) : null;
  /** The server has stopped accepting the token. It is kept all the same: while
   *  it is there, steps go on being queued for this account. */
  private expired = false;
  private renewedAt = 0;
  private studentId: string | null =
    typeof localStorage !== "undefined" ? localStorage.getItem(STUDENT_KEY) : null;

  get isLoggedIn(): boolean {
    return !!this.token;
  }

  /** The mentor's bearer token, for the remote-control client — which talks to
   *  a configurable relay URL and so cannot go through `request()`. */
  get authToken(): string | null {
    return this.token;
  }

  private setToken(token: string) {
    const before = tokenOwner(this.token);
    const now = tokenOwner(token);
    // A different trainer: the last one's participant is not theirs to record for.
    if (before && now && before !== now) this.setActiveStudent(null);
    this.expired = false;
    this.token = token;
    localStorage.setItem(TOKEN_KEY, token);
  }

  logout() {
    this.token = null;
    this.expired = false;
    localStorage.removeItem(TOKEN_KEY);
    this.setActiveStudent(null);
  }

  // --- Students -------------------------------------------------------------

  /** The id of the student currently being played for, if any. */
  get activeStudentId(): string | null {
    return this.studentId;
  }

  /** Switch the active student (call from the switch-student control). */
  setActiveStudent(studentId: string | null) {
    this.studentId = studentId;
    if (studentId) localStorage.setItem(STUDENT_KEY, studentId);
    else localStorage.removeItem(STUDENT_KEY);
  }

  /** List the mentor's students (for the home page + switch-student picker). */
  async listStudents(includeInactive = false): Promise<Student[]> {
    if (!this.token) return [];
    return this.request<Student[]>(
      `/api/students?include_inactive=${includeInactive}`,
    );
  }

  /** Add a student under the logged-in mentor. */
  async createStudent(input: StudentInput): Promise<Student> {
    return this.request<Student>("/api/students", {
      method: "POST",
      body: JSON.stringify(input),
    });
  }

  /** Edit a student (partial fields, plus optional activate/deactivate). */
  async updateStudent(
    studentId: string,
    input: Partial<StudentInput> & { is_active?: boolean },
  ): Promise<Student> {
    return this.request<Student>(`/api/students/${studentId}`, {
      method: "PATCH",
      body: JSON.stringify(input),
    });
  }

  /** Take a student off the list. The server deletes one that has nothing
   *  recorded and otherwise only archives them, so no research data goes. */
  async deleteStudent(studentId: string): Promise<void> {
    await this.request(`/api/students/${studentId}`, { method: "DELETE" });
    if (this.studentId === studentId) this.setActiveStudent(null);
  }

  // --- Level progress -------------------------------------------------------

  /**
   * Load the active student's saved level progress for a game. Returns [] when
   * logged out (progression then lives only in memory for the session).
   */
  async getProgress(gameKey: string): Promise<LevelProgress[]> {
    if (!this.token) return [];
    const q = new URLSearchParams({ game_key: gameKey });
    if (this.studentId) q.set("student_id", this.studentId);
    try {
      return await this.request<LevelProgress[]>(`/api/progress?${q.toString()}`);
    } catch {
      return [];
    }
  }

  /**
   * Report a finished level attempt. The server updates best score/accuracy,
   * attempt count and unlock state, and returns the refreshed rows. Returns []
   * when logged out.
   */
  async submitProgress(input: ProgressSubmit): Promise<LevelProgress[]> {
    if (!this.token) return [];
    const body = { ...input, student_id: this.studentId };
    try {
      return await this.request<LevelProgress[]>("/api/progress", {
        method: "POST",
        body: JSON.stringify(body),
      });
    } catch (err) {
      console.warn("[analytics] failed to save progress:", err);
      // Sent straight away because the picker shows the answer; kept for later
      // when it could not be.
      if (!isPermanentFailure(err)) this.queue(`progress:${newId()}`, "/api/progress", body);
      return [];
    }
  }

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...(init.headers as Record<string, string>),
    };
    if (this.token) headers["Authorization"] = `Bearer ${this.token}`;

    const sentWith = this.token;
    const res = await fetch(API_BASE + path, { ...init, headers });
    // A wrong password is also a 401, but says nothing about the current login.
    const signingIn = path === "/api/auth/login" || path === "/api/auth/signup";
    if (res.status === 401 && !signingIn) {
      // Deliberately not a logout: that used to drop the token and the child in
      // the middle of a game, and every later step vanished without a word.
      if (sentWith && sentWith === this.token && !this.expired) {
        this.expired = true;
        announceLoginExpiry(true);
      }
      throw new ApiError("Unauthorized", 401);
    }
    if (!res.ok) {
      let detail = `Request failed (${res.status})`;
      try {
        const said = (await res.json()).detail;
        // A validation error (422) is a list of problems, not a sentence.
        if (Array.isArray(said)) {
          detail = said.map((p) => `${p?.loc?.at?.(-1) ?? "record"}: ${p?.msg}`).join("; ");
        } else if (said) detail = said;
      } catch {
        /* ignore */
      }
      throw new ApiError(detail, res.status);
    }
    // Accepted after all: one stray 401 (a server restarting, say) must not hold
    // the queue back for good.
    if (this.expired && sentWith && sentWith === this.token && !signingIn) {
      this.expired = false;
      announceLoginExpiry(false);
    }
    return (res.status === 204 ? null : await res.json()) as T;
  }

  /** Sign up (also logs in). Idempotent for the same email + password. */
  async signup(input: SignupInput): Promise<AuthResponse> {
    const data = await this.request<AuthResponse>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify(input),
    });
    this.setToken(data.access_token);
    return data;
  }

  /** Explicit email + password login. */
  async login(email: string, password: string): Promise<AuthResponse> {
    const data = await this.request<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    this.setToken(data.access_token);
    return data;
  }

  /** The signed-in account, or null when the server no longer accepts the login.
   *  Throws when the server cannot be reached, which is not the same thing. */
  async me(): Promise<PlayerUser | null> {
    if (!this.token) return null;
    try {
      return await this.request<PlayerUser>("/api/auth/me");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) return null;
      throw err;
    }
  }

  /**
   * Exchange the login for a fresh one, so a device in regular use never reaches
   * the end of its login during a session. At most once a day; a failure is
   * ignored because the current login still stands.
   */
  async renewLogin(): Promise<void> {
    if (!this.token || this.expired || Date.now() - this.renewedAt < RENEW_EVERY_MS) return;
    this.renewedAt = Date.now();
    const sentWith = this.token;
    try {
      const data = await this.request<AuthResponse>("/api/auth/refresh", { method: "POST" });
      // Signed out, or someone else signed in, while this was on its way.
      if (this.token === sentWith) this.setToken(data.access_token);
    } catch {
      this.renewedAt = 0;
    }
  }

  /** Update the mentor's own profile (Complete Your Profile / Profile). */
  async updateMe(input: ProfileInput): Promise<PlayerUser> {
    return this.request<PlayerUser>("/api/auth/me", {
      method: "PATCH",
      body: JSON.stringify(input),
    });
  }

  /** Load the composite progress report for a student (Progress dashboard). */
  async getStudentReport(studentId: string): Promise<StudentReport> {
    return this.request<StudentReport>(`/api/reports/student/${studentId}`);
  }

  /** Load the per-emotion confusion/latency profile (Progress dashboard). */
  async getEmotionReport(studentId: string): Promise<EmotionReport> {
    return this.request<EmotionReport>(
      `/api/reports/student/${studentId}/emotions`,
    );
  }

  /** Standardised per-participant skill profile: composite social-emotional
   *  score, the three skill scores, per-game scores and pre/post improvement. */
  async getSkillReport(studentId: string): Promise<ParticipantSkillReport> {
    return this.request<ParticipantSkillReport>(
      `/api/reports/student/${studentId}/skills`,
    );
  }

  /** Cohort scores across the mentor's students, optionally split by a
   *  demographic dimension (gender / autism level / age band / IQ band). */
  async getGroupReport(
    groupBy: GroupBy = "overall",
    filters: { gender?: string; autism_level?: string } = {},
  ): Promise<GroupReport> {
    const q = new URLSearchParams({ group_by: groupBy });
    if (filters.gender) q.set("gender", filters.gender);
    if (filters.autism_level) q.set("autism_level", filters.autism_level);
    return this.request<GroupReport>(`/api/reports/groups?${q.toString()}`);
  }

  /**
   * Start a play session. Returns the session id, or null if not logged in.
   * The active student (if any) is attached automatically.
   *
   * The id is minted here rather than by the server, because a device with no
   * network still has to group the steps it is about to record: without an id
   * of its own, every step played through a Wi-Fi outage would arrive
   * unattached to any session, and session-level dose would be lost for exactly
   * the visits hardest to repeat. The server takes the id as given and treats a
   * replay of it as the same session.
   */
  async startSession(gameKey: string): Promise<string | null> {
    if (!this.token) return null;
    const id = newId();
    this.queue(`session:${id}`, "/api/sessions", {
      id,
      game_key: gameKey,
      student_id: this.studentId,
      // When play began, not when the record reached the server.
      started_at: new Date().toISOString(),
    });
    void this.drainQueue();
    return id;
  }

  async endSession(sessionId: string, finalScore?: number): Promise<void> {
    if (!this.token) return;
    this.queue(`session-end:${sessionId}`, `/api/sessions/${sessionId}/end`, {
      final_score: finalScore ?? null,
      ended_at: new Date().toISOString(),
    });
    await this.drainQueue();
  }

  /**
   * Record a single game step. No-op (resolves silently) if the player is not
   * logged in, so this is safe to call from anywhere in game code.
   *
   * Queued before it is sent, and never awaited on the network: a step is the
   * unit the primary endpoint is built from, so losing a run of them to a
   * dropped connection costs trial data and dose that cannot be collected
   * again. Queuing keeps the old promise — this still never blocks or breaks a
   * game — while giving the steps somewhere to wait.
   */
  async recordStep(
    gameKey: string,
    eventType: string,
    payload?: Record<string, unknown>,
    opts: {
      stepIndex?: number;
      score?: number;
      sessionId?: string;
      /** Whose step it is, when that is not simply whoever is selected now. */
      studentId?: string | null;
    } = {},
  ): Promise<void> {
    if (!this.token) return;
    // The id travels with the step, so a retry after a lost reply is recognised
    // as the same step instead of being stored twice.
    const id = newId();
    this.queue(`event:${id}`, "/api/events", {
      id,
      game_key: gameKey,
      event_type: eventType,
      step_index: opts.stepIndex,
      score: opts.score,
      student_id: opts.studentId === undefined ? this.studentId : opts.studentId,
      session_id: opts.sessionId,
      payload: payload ?? null,
      client_timestamp: new Date().toISOString(),
    });
    await this.drainQueue();
  }

  /**
   * Save the session's user-experience record.
   *
   * Queued to localStorage first and sent afterwards, so a dropped connection
   * does not cost the study a session it can never re-create. The result says
   * what actually became of it:
   *
   *  - `saved`: the server has it
   *  - `queued`: it is on this device and will be sent later
   *  - `refused`: the server turned it down, and why
   *  - `signed-out`: nobody is signed in, so nothing was kept
   */
  async submitSessionExperience(
    input: SessionExperienceInput,
  ): Promise<SubmitResult> {
    if (!this.token) return { status: "signed-out" };
    const record = { ...input, id: input.id ?? newId() };
    const key = `session-experience:${record.id}`;

    this.queue(key, "/api/session-experience", record);
    await this.drainQueue();
    // Asked of this record, not of the flush: a flush that got other writes
    // through says nothing about whether this one was accepted.
    if (pending().some((e) => e.key === key)) return { status: "queued" };
    const turnedDown = refused().find((e) => e.key === key);
    if (turnedDown) return { status: "refused", error: turnedDown.error };
    return { status: "saved" };
  }

  /** Every record held for one child, oldest first. The console shows the last
   *  one so "anything different from the last session?" can be answered. */
  async listSessionExperience(studentId: string): Promise<SessionExperience[]> {
    if (!this.token) return [];
    try {
      return await this.request<SessionExperience[]>(
        `/api/session-experience?student_id=${encodeURIComponent(studentId)}`,
      );
    } catch {
      return [];
    }
  }

  /** Retry anything the queue is still holding. Returns how many got through. */
  async flushPendingWrites(): Promise<number> {
    return this.drainQueue();
  }

  /** Hold a write on the device, marked with the account that made it. */
  private queue(key: string, path: string, body: object): void {
    enqueue(key, path, body, tokenOwner(this.token));
  }

  /** Send queued writes, in the order they were made. */
  private drainQueue(): Promise<number> {
    // With an expired login every attempt would fail; they wait for a sign-in.
    if (!this.token || this.expired) return Promise.resolve(0);
    return flush(
      (path, body) =>
        this.request(path, {
          method: "POST",
          // `sent_at` is this device's clock at the moment of sending. Against its
          // own, the server can work out how long ago a step really happened,
          // whatever the headset's clock is set to.
          body: JSON.stringify({ ...(body as object), sent_at: new Date().toISOString() }),
          signal: AbortSignal.timeout?.(SEND_TIMEOUT_MS),
        }),
      isPermanentFailure,
      (entry) => !entry.owner || entry.owner === (tokenOwner(this.token) ?? entry.owner),
    );
  }

  /** Put records the server refused back in the queue and try them again. */
  async retryRefusedWrites(): Promise<number> {
    requeueRefused();
    return this.drainQueue();
  }

  /** How many records the server has refused and this device is still keeping. */
  refusedWriteCount(): number {
    return refused().length;
  }

  /** How many records are waiting for a connection. */
  pendingWriteCount(): number {
    return pendingCount();
  }
}

export const analytics = new AnalyticsClient();
