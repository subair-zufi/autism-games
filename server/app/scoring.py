"""Standardised, cross-game scoring for the research battery.

The games emit very different raw numbers (chance-corrected accuracy for
the emotion/social quizzes, point tallies with lives for the joint-attention
and turn-taking scenes, latencies everywhere). To compare a child over time, to
compare the three target skills, and to compare cohorts, every game has to reduce
to *one* comparable quantity.

The common currency is a **0-100 Skill Score** defined identically for every
game as chance-corrected, first-attempt accuracy::

    score = 100 * max(0, (p - c) / (1 - c))

where ``p`` is the proportion of trials answered correctly on the first attempt
(independent responses only) and ``c`` is the game's guessing baseline. This is
the standard correction-for-guessing: 0 means chance-level performance, 100
means ceiling, and a 2-, 3- or 4-alternative task becomes directly comparable to
a "tap the pointed-at object" task.

Everything here is pure (no DB, no I/O) so it is unit-testable and is the single
source of truth for scoring. It reads the *existing* event stream, so no
gameplay change is needed and historical data still scores.

Aggregation is equal-weighted on purpose:
  * a **Skill Score** is the mean of the (<=3) game scores in that skill, so one
    game cannot dominate a skill;
  * the **Composite Social-Emotional Score** is the mean of the available skill
    scores, so each skill contributes equally regardless of how many games or
    trials it has.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Iterable, Protocol

# --- Skill taxonomy (keep in sync with src/types.ts GAME_LIST `skill`) --------

SKILLS = ("emotion", "turntaking", "jointattention")

SKILL_LABELS = {
    "emotion": "Emotional Identification",
    "turntaking": "Turn-Taking",
    "jointattention": "Joint Attention",
}

# The current game roster (keep in sync with src/types.ts GAME_LIST). Each VR
# copy trains the same skill as its flat original and is listed right after it.
SKILL_BY_GAME = {
    "emotionrecognition": "emotion",
    "emotionrecognition360": "emotion",
    "identifyemotions": "emotion",
    "identifyemotions360": "emotion",
    "blocks": "turntaking",
    "playroom360": "turntaking",
    "rollback": "turntaking",
    "football360": "turntaking",
    "museum": "jointattention",
    "museum360": "jointattention",
    "discovery": "jointattention",
    "park360": "jointattention",
}

GAMES = tuple(SKILL_BY_GAME.keys())

# Games kept in the codebase but pulled off the Home page (the `hidden` flag in
# src/types.ts GAME_LIST). They still score for research/composite; they're just
# not part of the player-facing line-up or the admin per-game breakdown. None
# at present — the social-norms games that used to sit here were removed.
HIDDEN_GAMES: tuple[str, ...] = ()

# The player-facing line-up: everything on the Home page.
VISIBLE_GAMES = tuple(g for g in GAMES if g not in HIDDEN_GAMES)

# --- Per-game guessing baselines (chance level c) ----------------------------
# Emotion Recognition answer events do not carry a per-item chance, so it is
# derived from the level (Easy = 2 choices, Moderate/Hard = 3). Emotion Clips
# matches CHOICE_COUNT exactly. Emotion Room 360 records `chance` on every
# answer, so that one is read straight from the payload.
EMOTIONREC_CHANCE = {"easy": 1 / 2, "medium": 1 / 3, "hard": 1 / 3}
CLIPS_CHANCE = {"easy": 1 / 2, "medium": 1 / 3, "hard": 1 / 4}

# Joint attention: Museum answers record ``visibleCount`` (pedestals on
# screen), so chance is read as 1/n directly. The cue map below is a legacy
# fallback for events recorded before within-session cue fading (July 2026),
# when the cue still identified the difficulty (and thus the pedestal count).
# Garden always shows all 8 objects regardless of cue.
MUSEUM_CUE_CHANCE = {"pulse": 1 / 3, "hover": 1 / 4, "distal": 1 / 6}
GARDEN_CHANCE = 1 / 8


def _museum_chance(p: dict) -> float:
    n = p.get("visibleCount")
    if isinstance(n, (int, float)) and n >= 2:
        return 1 / int(n)
    return MUSEUM_CUE_CHANCE.get(str(p.get("cue")), 1 / 3)

# Roll-Back: the cue identifies difficulty, which sets the number of partners the
# child must pick the ready one from. With a single partner the "who is ready"
# choice is trivial (chance handled as 0 — the skill there is timing, not
# selection).
ROLLBACK_CUE_PARTNERS = {"verbal": 1, "gesture": 2, "orient": 3}


class EventLike(Protocol):
    """Duck-typed subset of models.GameEvent used by the scorer."""

    event_type: str
    payload: dict | None
    session_id: object
    created_at: datetime


@dataclass
class Trial:
    """One scored opportunity, normalised across games."""

    correct: bool
    chance: float
    latency_ms: int | None
    session_id: str | None
    ts: datetime
    # The source event's payload, kept so a trial-level export can surface the
    # process/condition fields recorded alongside the answer (prompt-end latency,
    # hint use, VR-vs-flat flag, construct/cue tags, head-scan telemetry). Scoring
    # itself ignores it.
    payload: dict = field(default_factory=dict)


def _p(e: EventLike) -> dict:
    return e.payload or {}


def _sid(e: EventLike) -> str | None:
    return str(e.session_id) if e.session_id is not None else None


def _when(e: EventLike) -> datetime:
    """When the step happened, which for one that waited on the device for a
    connection is not when it arrived (``created_at``)."""
    return getattr(e, "occurred_at", None) or e.created_at


def _in_order(events: Iterable[EventLike]) -> list[EventLike]:
    """Events session by session, in the order they were played. The step number
    decides where there is one; the clock only for older rows without it."""

    def key(e: EventLike) -> tuple:
        step = getattr(e, "step_index", None)
        return (str(_sid(e)), -1 if step is None else step, _when(e))

    return sorted(events, key=key)


def _is_true(v: object) -> bool:
    return v is True


def _level(p: dict) -> str:
    """Difficulty key, tolerating both ``level`` (flat games) and ``difficulty``
    (the 360 copies record the same easy/medium/hard tier under that name), so a
    VR build reads the same chance table as its flat original."""
    return str(p.get("level", p.get("difficulty", "easy")))


#: Every event type a trial can come from. A query that pre-filters events must
#: use this list, or it scores differently from one that does not.
SCORING_EVENT_TYPES = (
    "answer",
    "roll_return",
    "premature_roll",
    "place_block",
    "hand_off",
    "impatient_tap",
    "share",
    "no_share",
)


# --- Per-game trial extraction ------------------------------------------------
# Each returns a flat list of Trials. "First attempt only" is enforced per game
# so that retries (which some games allow as a scaffold) never inflate accuracy.


def _quiz_trials(events: Iterable[EventLike], chance_by_level: dict[str, float]) -> list[Trial]:
    """Emotion Recognition: one attempt per item, chance derived from level."""
    out: list[Trial] = []
    for e in events:
        if e.event_type != "answer":
            continue
        p = _p(e)
        if "correct" not in p:
            continue
        level = _level(p)
        out.append(
            Trial(
                correct=_is_true(p["correct"]),
                chance=chance_by_level.get(level, 1 / 3),
                latency_ms=_int_or_none(p.get("latencyMs")),
                session_id=_sid(e),
                ts=_when(e),
                payload=p,
            )
        )
    return out


def _clips_trials(events: Iterable[EventLike]) -> list[Trial]:
    """Emotion Clips: retries allowed, so keep first attempts (attempt in {None,1})."""
    out: list[Trial] = []
    for e in events:
        if e.event_type != "answer":
            continue
        p = _p(e)
        if "correct" not in p or p.get("attempt") not in (None, 1):
            continue
        level = _level(p)
        out.append(
            Trial(
                correct=_is_true(p["correct"]),
                chance=CLIPS_CHANCE.get(level, 1 / 3),
                latency_ms=_int_or_none(p.get("latencyMs")),
                session_id=_sid(e),
                ts=_when(e),
                payload=p,
            )
        )
    return out


def _payload_chance_trials(events: Iterable[EventLike]) -> list[Trial]:
    """Games that record the guessing baseline `chance` on every answer."""
    out: list[Trial] = []
    for e in events:
        if e.event_type != "answer":
            continue
        p = _p(e)
        if "correct" not in p:
            continue
        out.append(
            Trial(
                correct=_is_true(p["correct"]),
                chance=_float_or(p.get("chance"), 0.5),
                latency_ms=_int_or_none(p.get("latencyMs")),
                session_id=_sid(e),
                ts=_when(e),
                payload=p,
            )
        )
    return out


def _pointing_trials(events: Iterable[EventLike], chance_of) -> list[Trial]:
    """Museum / Garden: each completed round ends on a correct tap. A round is a
    first-attempt success iff that correct tap carries ``firstAttempt``; a round
    whose correct tap does not is a first-attempt miss. (Rounds abandoned when
    lives run out are rare and simply not counted — this is first-attempt
    accuracy among completed rounds.)"""
    out: list[Trial] = []
    for e in events:
        if e.event_type != "answer":
            continue
        p = _p(e)
        if not _is_true(p.get("correct")):
            continue  # only the round-closing correct tap defines the round
        out.append(
            Trial(
                correct=_is_true(p.get("firstAttempt")),
                chance=chance_of(p),
                latency_ms=_int_or_none(p.get("latencyMs")),
                session_id=_sid(e),
                ts=_when(e),
                payload=p,
            )
        )
    return out


def _rollback_trials(events: Iterable[EventLike]) -> list[Trial]:
    """Roll-Back: one trial per rally, a success iff the ball was returned to the
    right partner with no slip before it (``firstAttempt``). Chance is 1/partners
    (from the cue).

    A rally normally ends on a correct return, and that event is the trial. One
    that had a slip — a pass before the partner was ready, or to the wrong one —
    and was never returned is a first-attempt miss too. Those used to be dropped,
    so the children who struggled most looked best: four good returns and then
    three errors in the fifth rally scored 100%, and a child who only ever made
    errors had no score at all. A rally with a cue and no pass at all is still not
    a trial: nothing was attempted.
    """
    out: list[Trial] = []
    slips: dict[tuple, EventLike] = {}  # (session, rally) -> its first slip

    def _trial(e: EventLike, correct: bool, latency_ms: int | None) -> Trial:
        partners = ROLLBACK_CUE_PARTNERS.get(str(_p(e).get("cue")), 1)
        return Trial(
            correct=correct,
            chance=(1 / partners) if partners > 1 else 0.0,
            latency_ms=latency_ms,
            session_id=_sid(e),
            ts=_when(e),
            payload=_p(e),
        )

    for e in _in_order(events):
        p = _p(e)
        rally = (_sid(e), p.get("rally"))
        if e.event_type == "roll_return" and _is_true(p.get("correct")):
            slips.pop(rally, None)
            out.append(_trial(e, _is_true(p.get("firstAttempt")), _int_or_none(p.get("latencyMs"))))
        elif e.event_type in ("roll_return", "premature_roll"):
            slips.setdefault(rally, e)
    # never returned, so there is no response latency to speak of
    out.extend(_trial(e, False, None) for e in slips.values())
    return sorted(out, key=lambda t: t.ts)


def _discovery_trials(events: Iterable[EventLike]) -> list[Trial]:
    """Look What I Found (initiating JA): each round ends on a completed share
    (the child tapped both the surprise and the friend). A share is a success
    iff it was ``spontaneous`` — completed before any helper nudge fired.
    Initiation has no guessing baseline, so chance is 0 (like Blocks), and
    ``latencyMs`` is surprise-onset -> friend-tap (the initiation latency).

    Hard fires no nudges at all, so on that tier ``spontaneous`` is true for
    ANY completion however long it took — a child who initiated after 45s
    scored identically to one who initiated in two. The client marks that case
    with a one-off ``no_share`` timeout event (NO_SHARE_TIMEOUT_MS), which this
    used to ignore entirely: a child who never initiated produced no trial at
    all, and the round they eventually completed counted as a clean success.
    Both directions flattered exactly the non-initiating child the game exists
    to identify.

    A timeout now opens a failed round. If the child completes it afterwards
    the completion is folded into that same round rather than adding a second
    trial, so the round count still matches the rounds actually played and the
    late initiation cannot score as spontaneous. A timeout never followed by a
    share (session abandoned) stands on its own as the failure it was.

    Sorted here rather than trusting the caller: pairing a timeout with the
    share that closes it depends on the order.
    """
    out: list[Trial] = []
    pending: dict[str | None, EventLike] = {}  # session -> unclosed timeout

    def _fail(e: EventLike) -> Trial:
        return Trial(
            correct=False,
            chance=0.0,
            latency_ms=None,  # a round that timed out has no initiation latency
            session_id=_sid(e),
            ts=_when(e),
            payload=_p(e),
        )

    for e in _in_order(events):
        if e.event_type == "no_share":
            sid = _sid(e)
            # A round only advances by being completed, so a session can never
            # hold two open timeouts at once. If one somehow arrives, close the
            # older out as the failure it already was rather than letting a
            # later share pair with the wrong round.
            stale = pending.get(sid)
            if stale is not None:
                out.append(_fail(stale))
            pending[sid] = e
            continue
        if e.event_type != "share":
            continue
        p = _p(e)
        if "correct" not in p:
            continue
        timed_out = pending.pop(_sid(e), None)
        if timed_out is not None:
            # completed, but only after the round had already been sat out
            out.append(_fail(timed_out))
            continue
        out.append(
            Trial(
                correct=_is_true(p.get("correct")),
                chance=0.0,
                latency_ms=_int_or_none(p.get("latencyMs")),
                session_id=_sid(e),
                ts=_when(e),
                payload=p,
            )
        )
    # timeouts still open at the end were never completed at all
    out.extend(_fail(e) for e in pending.values())
    return sorted(out, key=lambda t: t.ts)


def _blocks_trials(events: Iterable[EventLike]) -> list[Trial]:
    """Block Buddies: waiting for one's turn has no guessing baseline. Each block
    placed is a success, each completed hand-off is a success, and each
    out-of-turn (impatient) tap is a failure.

    Hand-offs used to be dropped, which scored the exchange one-sidedly: a tap
    on the block *during* a hand-off is an ``impatient_tap`` and counted
    against the child, but the hand-offs they passed correctly counted for
    nothing. Only the slips were visible, so a child who handed off cleanly
    twenty times and fumbled twice scored the two fumbles and none of the
    twenty. Both games emit ``hand_off``, so this reads the same on the flat
    original and on Playroom 360 — and it is the reciprocal half of the
    exchange Playroom 360 was built to add.

    ``turn_start`` and ``no_response`` (Playroom 360) are deliberately not trials:
    this score is about waiting, and a child who is slow to act did wait. They are
    in the raw export for anyone measuring initiation.
    """
    out: list[Trial] = []
    for e in events:
        if e.event_type in ("place_block", "hand_off"):
            correct = True
        elif e.event_type == "impatient_tap":
            correct = False
        else:
            continue
        out.append(
            Trial(
                correct=correct,
                chance=0.0,
                # How long the child took once it was theirs to act. Only a turn
                # taken has one: an impatient tap is early, not fast.
                latency_ms=_int_or_none(_p(e).get("latencyMs")) if correct else None,
                session_id=_sid(e),
                ts=_when(e),
                payload=_p(e),
            )
        )
    return out


def trials_for_game(game_key: str, events: Iterable[EventLike]) -> list[Trial]:
    """Normalise one game's events into comparable trials."""
    evs = list(events)
    if game_key == "emotionrecognition":
        return _quiz_trials(evs, EMOTIONREC_CHANCE)
    if game_key == "emotionrecognition360":
        # Emotion Room 360 is the immersive copy of Emotion Recognition. It
        # records the guessing baseline (`chance`) directly on every answer (one
        # answer per round), so it scores like the payload-chance games; the flat
        # original derives chance from the level instead.
        return _payload_chance_trials(evs)
    if game_key in ("identifyemotions", "identifyemotions360"):
        # Emotion Cinema 360 is the immersive copy of Emotion Clips — same
        # first-attempt answer payloads (chance from the level's choice count),
        # so the same clips scoring applies.
        return _clips_trials(evs)
    if game_key in ("museum", "museum360"):
        # Museum 360 is the immersive copy of Museum Look — same answer
        # payloads, so the same 1/visibleCount guessing baseline applies.
        return _pointing_trials(evs, _museum_chance)
    if game_key == "garden":
        return _pointing_trials(evs, lambda p: GARDEN_CHANCE)
    if game_key in ("rollback", "football360"):
        # Football 360 is the immersive copy of Roll-Back Buddy — same
        # roll_return payloads, so the same 1/partners guessing baseline applies.
        return _rollback_trials(evs)
    if game_key in ("blocks", "playroom360"):
        # Playroom 360 is the immersive copy of Block Buddies — same place_block /
        # impatient_tap turn events, so the same waiting score applies.
        return _blocks_trials(evs)
    if game_key in ("discovery", "park360"):
        # Park 360 is the immersive copy of Look What I Found! — same share
        # payloads, so the same spontaneous-initiation scoring applies.
        return _discovery_trials(evs)
    return []


# --- Scoring primitives -------------------------------------------------------


def corrected_score(trials: list[Trial]) -> float | None:
    """0-100 chance-corrected first-attempt accuracy over a pool of trials."""
    if not trials:
        return None
    p = sum(1 for t in trials if t.correct) / len(trials)
    c = sum(t.chance for t in trials) / len(trials)
    if c >= 1:
        return 0.0
    return round(100 * max(0.0, (p - c) / (1 - c)), 1)


def _raw_accuracy(trials: list[Trial]) -> float | None:
    if not trials:
        return None
    return round(sum(1 for t in trials if t.correct) / len(trials), 4)


def _median(values: list[int]) -> int | None:
    if not values:
        return None
    values = sorted(values)
    mid = len(values) // 2
    if len(values) % 2 == 1:
        return values[mid]
    return round((values[mid - 1] + values[mid]) / 2)


def _sessions_ordered(trials: list[Trial]) -> list[list[Trial]]:
    """Group trials by session, oldest session first (by earliest trial)."""
    buckets: dict[str | None, list[Trial]] = {}
    for t in trials:
        buckets.setdefault(t.session_id, []).append(t)
    return sorted(buckets.values(), key=lambda ts: min(t.ts for t in ts))


# --- Public score objects -----------------------------------------------------


@dataclass
class GameScore:
    game_key: str
    skill: str
    score: float | None  # 0-100 chance-corrected first-attempt accuracy
    raw_accuracy: float | None  # 0-1, uncorrected
    n_trials: int
    n_sessions: int
    median_latency_ms: int | None
    baseline_score: float | None  # first session's score (pre)
    latest_score: float | None  # most recent session's score (post)
    delta: float | None  # latest - baseline (improvement)
    # The difficulty tier each of those two sessions was mostly played at. The
    # levels are freely selectable, so the two ends of `delta` need not match —
    # and when they don't, the delta compares two different tasks. `chance`
    # corrects for the option count but not for the subtler cues, faded hints
    # and more confusable distractors a harder tier adds, so a child who
    # progressed can show a flat or negative delta while genuinely improving.
    baseline_level: str  # "" when unknown
    latest_level: str  # "" when unknown
    # True when the two ends are the same tier, i.e. the delta is a like-for-like
    # comparison. False means read it with the level change in mind (the UI
    # suppresses its improvement chip; analysis should model level instead).
    delta_same_level: bool

    def as_dict(self) -> dict:
        return {
            "game_key": self.game_key,
            "skill": self.skill,
            "score": self.score,
            "raw_accuracy": self.raw_accuracy,
            "n_trials": self.n_trials,
            "n_sessions": self.n_sessions,
            "median_latency_ms": self.median_latency_ms,
            "baseline_score": self.baseline_score,
            "latest_score": self.latest_score,
            "delta": self.delta,
            "baseline_level": self.baseline_level,
            "latest_level": self.latest_level,
            "delta_same_level": self.delta_same_level,
        }


@dataclass
class SkillScore:
    skill: str
    label: str
    score: float | None
    delta: float | None
    n_games: int  # games in this skill with any data
    games: list[GameScore] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "skill": self.skill,
            "label": self.label,
            "score": self.score,
            "delta": self.delta,
            "n_games": self.n_games,
            "games": [g.as_dict() for g in self.games],
        }


@dataclass
class ParticipantScores:
    composite: float | None  # 0-100 Social-Emotional composite
    composite_delta: float | None
    skills: list[SkillScore]
    n_sessions: int
    n_trials: int

    def as_dict(self) -> dict:
        return {
            "composite": self.composite,
            "composite_delta": self.composite_delta,
            "n_sessions": self.n_sessions,
            "n_trials": self.n_trials,
            "skills": [s.as_dict() for s in self.skills],
        }


def _mean(values: list[float]) -> float | None:
    vals = [v for v in values if v is not None]
    return round(sum(vals) / len(vals), 1) if vals else None


def _session_level(trials: list[Trial]) -> str:
    """The difficulty tier a session was played at — the modal `level`/`difficulty`
    across its trials, or "" if none recorded. A session normally sits at one
    tier; the mode covers a facilitator switching part-way through."""
    levels = [_level(t.payload) for t in trials if t.payload.get("level") or t.payload.get("difficulty")]
    if not levels:
        return ""
    return max(set(levels), key=levels.count)


def score_game(game_key: str, events: Iterable[EventLike]) -> GameScore:
    trials = trials_for_game(game_key, events)
    sessions = _sessions_ordered(trials)
    latencies = [t.latency_ms for t in trials if t.latency_ms is not None]
    baseline = corrected_score(sessions[0]) if sessions else None
    latest = corrected_score(sessions[-1]) if sessions else None
    delta = round(latest - baseline, 1) if baseline is not None and latest is not None else None
    baseline_level = _session_level(sessions[0]) if sessions else ""
    latest_level = _session_level(sessions[-1]) if sessions else ""
    # Unknown tiers are not evidence of a like-for-like comparison, so an empty
    # level on either end counts as "not comparable" rather than "same".
    same_level = bool(baseline_level) and baseline_level == latest_level
    return GameScore(
        game_key=game_key,
        skill=SKILL_BY_GAME.get(game_key, ""),
        score=corrected_score(trials),
        raw_accuracy=_raw_accuracy(trials),
        n_trials=len(trials),
        n_sessions=len(sessions),
        median_latency_ms=_median([int(x) for x in latencies]),
        baseline_score=baseline,
        latest_score=latest,
        delta=delta,
        baseline_level=baseline_level,
        latest_level=latest_level,
        delta_same_level=same_level,
    )


def score_participant(events: Iterable[EventLike]) -> ParticipantScores:
    """Compute the full participant profile from one student's event stream.

    ``events`` may contain any/all games; each is bucketed by ``game_key``.
    """
    by_game: dict[str, list[EventLike]] = {g: [] for g in GAMES}
    session_ids: set[str] = set()
    for e in events:
        if e.game_key in by_game:  # type: ignore[attr-defined]
            by_game[e.game_key].append(e)  # type: ignore[attr-defined]
            if e.session_id is not None:
                session_ids.add(str(e.session_id))

    game_scores = {g: score_game(g, by_game[g]) for g in GAMES}

    skills: list[SkillScore] = []
    for skill in SKILLS:
        gs = [game_scores[g] for g in GAMES if SKILL_BY_GAME[g] == skill]
        scored = [g for g in gs if g.score is not None]
        skills.append(
            SkillScore(
                skill=skill,
                label=SKILL_LABELS[skill],
                score=_mean([g.score for g in scored]) if scored else None,
                delta=_mean([g.delta for g in scored if g.delta is not None]),
                n_games=len(scored),
                games=gs,
            )
        )

    composite = _mean([s.score for s in skills if s.score is not None])
    composite_delta = _mean([s.delta for s in skills if s.delta is not None])
    n_trials = sum(g.n_trials for g in game_scores.values())
    return ParticipantScores(
        composite=composite,
        composite_delta=composite_delta,
        skills=skills,
        n_sessions=len(session_ids),
        n_trials=n_trials,
    )


# --- Raw export --------------------------------------------------------------


def raw_payload_columns(events: Iterable[EventLike]) -> list[str]:
    """Sorted union of every key seen across the events' payloads — the dynamic
    column set for a raw (unprocessed) event dump. No scoring or filtering: keys
    from every event type and every game are included exactly as recorded."""
    keys: set[str] = set()
    for e in events:
        p = e.payload
        if isinstance(p, dict):
            keys.update(p.keys())
    return sorted(keys)


# Canonical column order for the raw event export's flattened payload. Pinned so
# the exported layout is STABLE across exports — a saved SPSS/R import (fixed
# column positions/variable maps) keeps working, instead of silently shifting as
# the sorted union of whatever payload keys happen to be present grows. Every
# known key is emitted every export (empty = system-missing) so the prefix never
# moves; any key not listed here is appended after it in sorted order, so a new
# field only ever adds trailing columns, never reorders existing ones. Grouped by
# role; keep in sync with the codebook (routers/admin.py `_CODEBOOK`).
RAW_PAYLOAD_ORDER = (
    # outcome / accuracy
    "correct", "firstAttempt", "attempt", "chance", "visibleCount", "boardCount",
    # latency / process
    "latencyMs", "latencyFromPromptEndMs", "hinted",
    # condition / construct
    "level", "difficulty", "construct", "cue", "cueKind", "answer", "picked",
    "spontaneous", "nudges", "saliency", "discovery", "found",
    # display / input condition
    "xrPresenting", "inputMethod", "headYawContaminated",
    "pageHiddenMs", "pageHideCount", "pageWasHidden",
    # VR head-scan telemetry
    "targetBearingDeg", "headStartYawDeg", "headEndYawDeg", "headYawTravelDeg",
    "headYawRangeDeg", "headReversals", "headSamples", "headMinPitchDeg",
    "headMaxPitchDeg", "headToTargetMs",
    # gaze-dwell condition + confirmation cost (VR dwell trials only)
    "dwellProfile", "dwellConfirmedBy",
    "dwellArmToConfirmMs", "dwellConfirmBreaks", "dwellDrainedMs", "dwellArmCount",
    "dwellArmedNoConfirm",
    # bookkeeping
    "round", "slot", "count", "target", "method", "source", "kind", "clip",
    "freezeKind", "errorType", "during",
    # added 2027-01, after the columns above were already in use
    "language", "voiceOn", "soundOn", "volume", "appBuild",
    "expects", "reason", "rally", "initiate", "result",
)


def ordered_payload_columns(events: Iterable[EventLike]) -> list[str]:
    """Stable payload column order for the raw dump: every known key from
    :data:`RAW_PAYLOAD_ORDER` first (always, so the layout doesn't move between
    exports), then any other key present in the data, sorted, appended after."""
    known = set(RAW_PAYLOAD_ORDER)
    extra = [k for k in raw_payload_columns(events) if k not in known]
    return list(RAW_PAYLOAD_ORDER) + extra


# --- Trial-level export ------------------------------------------------------


def _bool_int(v: object) -> int | None:
    """1/0 for a real bool, else None (field absent for that game/trial)."""
    if v is True:
        return 1
    if v is False:
        return 0
    return None


def _num_or_none(v: object) -> float | int | None:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


@dataclass
class TrialRecord:
    """One scored trial flattened for row-wise (CSV) export — the same unit
    :func:`score_game` aggregates, so an external analysis reproduces the
    standardised scores exactly. ``first_attempt_correct`` is the scored
    outcome: 1 if the child got it right on the first attempt (games that allow
    retries keep only the first), else 0.

    Beyond the scored outcome it carries the process/condition fields recorded on
    the same event, for mechanism and VR-vs-flat analyses. Fields a given game
    doesn't record are left None (e.g. head-scan telemetry is VR-only and
    ``cue`` is joint-attention only).
    """

    skill: str
    game_key: str
    xr_presenting: int | None  # 1 = played in immersive VR, 0 = flat screen
    session_id: str | None
    trial_in_game: int  # 1-based index within this game, oldest first
    trial_in_session: int  # 1-based index within this session
    first_attempt_correct: int  # 0/1
    chance: float
    # Difficulty tier the trial was played at. Essential for the learning-curve
    # analysis: `chance` only captures the change in option count, not the
    # subtler cues, faded hints and extra distractors a harder tier adds, so a
    # child who progressed mid-study looks worse than they are unless level is
    # controlled for (analysis-guide Q2).
    level: str
    latency_ms: int | None  # answer latency (may include spoken-prompt time)
    latency_from_prompt_end_ms: int | None  # cleaner RT: measured from prompt end
    hinted: int | None  # 1 if a hint had fired before the answer
    construct: str  # kept for export-schema stability; no current game records it
    cue: str  # joint-attention cue (verbal/gesture/orient, pulse/hover/…), else ""
    visible_count: int | None  # options on screen (pointing games) → chance = 1/n
    head_yaw_travel_deg: float | None  # VR scan-path length
    head_yaw_range_deg: float | None  # VR widest span visited
    head_reversals: int | None  # VR back-and-forth (hesitation)
    head_to_target_ms: int | None  # VR time until head first pointed at the target
    # Gaze-dwell confirmation cost, separated from the attention measure above.
    # A child who found the target and could not hold their head steady enough
    # to confirm it scores the same as one who never found it, which puts a
    # motor difference inside the joint-attention outcome. These two carry it
    # out again: the confirm interval with target-finding removed, and how often
    # an unsteady head broke the dwell (a head-steadiness index measured during
    # ordinary play). Blank for controller trials and flat-screen play.
    # Which steadiness setting the dwell ran at (types.ts DwellProfile). A
    # condition variable, not an outcome: the dwell time is a floor on response
    # latency, so trials played at different settings must not be pooled
    # without it. Blank for controller trials and flat-screen play.
    dwell_profile: str
    # Who released the answer: "child", or "facilitator" when the trainer
    # pressed Confirm from their remote for a child who could orient to their
    # choice but not hold still long enough to finish the dwell. The child still
    # picked the target, so accuracy stands; nothing about their motor control
    # does, which is why dwell_arm_to_confirm_ms is blank on those trials.
    dwell_confirmed_by: str
    dwell_arm_to_confirm_ms: int | None
    dwell_confirm_breaks: int | None
    ts: datetime


def student_trial_records(
    events: Iterable[EventLike], games: Iterable[str] = GAMES
) -> list[TrialRecord]:
    """Flatten one student's event stream into ordered trial rows for export.

    Buckets events by game (mirroring :func:`score_participant`) and expands each
    game's normalised trials into rows carrying skill, game, session, both trial
    indices, and the process/condition fields from the source event's payload.
    Only roster ``games`` are emitted; events from retired games are ignored so
    the export matches the current instrument set.
    """
    game_set = list(games)
    by_game: dict[str, list[EventLike]] = {g: [] for g in game_set}
    for e in events:
        if e.game_key in by_game:  # type: ignore[attr-defined]
            by_game[e.game_key].append(e)  # type: ignore[attr-defined]

    rows: list[TrialRecord] = []
    for game in game_set:
        per_session: dict[str | None, int] = {}
        for i, t in enumerate(trials_for_game(game, by_game[game]), start=1):
            per_session[t.session_id] = per_session.get(t.session_id, 0) + 1
            p = t.payload
            rows.append(
                TrialRecord(
                    skill=SKILL_BY_GAME.get(game, ""),
                    game_key=game,
                    xr_presenting=_bool_int(p.get("xrPresenting")),
                    session_id=t.session_id,
                    trial_in_game=i,
                    trial_in_session=per_session[t.session_id],
                    first_attempt_correct=int(t.correct),
                    chance=round(t.chance, 4),
                    level=_level(p),
                    latency_ms=t.latency_ms,
                    latency_from_prompt_end_ms=_int_or_none(p.get("latencyFromPromptEndMs")),
                    hinted=_bool_int(p.get("hinted")),
                    construct=str(p.get("construct")) if p.get("construct") else "",
                    cue=str(p.get("cue")) if p.get("cue") else "",
                    visible_count=_int_or_none(p.get("visibleCount")),
                    head_yaw_travel_deg=_num_or_none(p.get("headYawTravelDeg")),
                    head_yaw_range_deg=_num_or_none(p.get("headYawRangeDeg")),
                    head_reversals=_int_or_none(p.get("headReversals")),
                    head_to_target_ms=_int_or_none(p.get("headToTargetMs")),
                    dwell_profile=str(p.get("dwellProfile")) if p.get("dwellProfile") else "",
                    dwell_confirmed_by=str(p.get("dwellConfirmedBy")) if p.get("dwellConfirmedBy") else "",
                    dwell_arm_to_confirm_ms=_int_or_none(p.get("dwellArmToConfirmMs")),
                    dwell_confirm_breaks=_int_or_none(p.get("dwellConfirmBreaks")),
                    ts=t.ts,
                )
            )
    return rows


# --- Dose (exposure) summary -------------------------------------------------


@dataclass
class DoseSummary:
    """Exposure metrics for one participant × game, for dose-response analysis."""

    n_sessions: int
    total_minutes: float | None  # summed play time over sessions with an end time
    first_session: datetime | None
    last_session: datetime | None
    span_days: int | None  # calendar days from first to last session
    median_gap_days: int | None  # typical spacing between consecutive sessions


def dose_summary(spans: Iterable[tuple[datetime, datetime | None]]) -> DoseSummary:
    """Reduce a participant's ``(started_at, ended_at)`` session spans for one
    game to dose metrics. ``ended_at`` may be None (never closed, and nothing
    recorded to infer an end from); those sessions still count toward ``n_sessions`` but contribute no minutes."""
    spans = list(spans)
    starts = sorted(s for s, _ in spans)
    total_secs = sum((e - s).total_seconds() for s, e in spans if e is not None)
    gaps = [(starts[i] - starts[i - 1]).days for i in range(1, len(starts))]
    return DoseSummary(
        n_sessions=len(spans),
        total_minutes=round(total_secs / 60.0, 1) if total_secs else (0.0 if spans else None),
        first_session=starts[0] if starts else None,
        last_session=starts[-1] if starts else None,
        span_days=(starts[-1] - starts[0]).days if len(starts) >= 2 else (0 if starts else None),
        median_gap_days=_median(gaps) if gaps else None,
    )


# --- Cohort / demographic aggregation ----------------------------------------


def _stddev(values: list[float]) -> float | None:
    if len(values) < 2:
        return 0.0 if values else None
    m = sum(values) / len(values)
    var = sum((v - m) ** 2 for v in values) / (len(values) - 1)
    return round(var**0.5, 1)


@dataclass
class GroupStat:
    """Mean/SD/n of one metric across a cohort (a group of participants)."""

    metric: str  # "composite" or a skill id
    label: str
    mean: float | None
    sd: float | None
    mean_delta: float | None  # mean improvement across participants
    n: int  # participants contributing a score

    def as_dict(self) -> dict:
        return {
            "metric": self.metric,
            "label": self.label,
            "mean": self.mean,
            "sd": self.sd,
            "mean_delta": self.mean_delta,
            "n": self.n,
        }


def aggregate_group(participants: list[ParticipantScores]) -> list[GroupStat]:
    """Composite + per-skill mean/SD/mean-delta across a set of participants."""
    stats: list[GroupStat] = []

    comp = [p.composite for p in participants if p.composite is not None]
    comp_d = [p.composite_delta for p in participants if p.composite_delta is not None]
    stats.append(
        GroupStat(
            metric="composite",
            label="Social-Emotional Composite",
            mean=_mean(comp),
            sd=_stddev(comp),
            mean_delta=_mean(comp_d),
            n=len(comp),
        )
    )

    for skill in SKILLS:
        vals = []
        deltas = []
        for p in participants:
            s = next((s for s in p.skills if s.skill == skill), None)
            if s and s.score is not None:
                vals.append(s.score)
            if s and s.delta is not None:
                deltas.append(s.delta)
        stats.append(
            GroupStat(
                metric=skill,
                label=SKILL_LABELS[skill],
                mean=_mean(vals),
                sd=_stddev(vals),
                mean_delta=_mean(deltas),
                n=len(vals),
            )
        )
    return stats


def age_years(dob: object, today: object) -> int | None:
    """Whole years between two dates, or None if either isn't a date."""
    from datetime import date

    if not isinstance(dob, date) or not isinstance(today, date):
        return None
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def age_band(dob: object, today: object) -> str:
    """Coarse age bands for demographic grouping (8-15 target range)."""
    years = age_years(dob, today)
    if years is None:
        return "unknown"
    if years < 8:
        return "under 8"
    if years <= 10:
        return "8-10"
    if years <= 12:
        return "11-12"
    if years <= 15:
        return "13-15"
    return "16+"


def iq_band(iq: object) -> str:
    """Coarse IQ bands for demographic grouping."""
    if not isinstance(iq, (int, float)):
        return "unknown"
    if iq < 70:
        return "<70"
    if iq < 85:
        return "70-84"
    if iq < 100:
        return "85-99"
    return "100+"


def _int_or_none(v: object) -> int | None:
    return int(v) if isinstance(v, (int, float)) else None


def _float_or(v: object, default: float) -> float:
    return float(v) if isinstance(v, (int, float)) else default
