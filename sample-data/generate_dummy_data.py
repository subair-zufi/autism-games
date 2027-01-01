"""Generate a dummy research dataset for the current study design:

  * the six VR (360) games only, two per trained skill;
  * one user-experience record per visit (the trainer-console form);
  * two pre/post measures: ATEC and the VR Programme Generalisation Schedule
    (VR-PGS), both parent-reported, at T0 and T1.

Telemetry sheets mirror the app's export columns and reuse app.scoring. ATEC and
VR-PGS are entered outside the app, so their layouts are defined here.

ALL VALUES ARE SYNTHETIC / FAKE. Improvement is built into them, so no result
from this file says anything about the intervention.

Run from the repo root (needs openpyxl):
    PYTHONPATH=server python sample-data/generate_dummy_data.py

Outputs the workbook + one CSV per sheet next to this script.
"""
import csv
import os
import random
import uuid
from datetime import date, datetime, timedelta
from types import SimpleNamespace

from app import scoring
from app.scoring import age_band, age_years, iq_band

random.seed(20260718)

OUT = os.path.dirname(os.path.abspath(__file__))

# --- participants -------------------------------------------------------------
# (code, gender, dob, autism_level, iq, profile)
PARTICIPANTS = [
    ("P-001", "M", date(2016, 3, 12), "Level 1", 96, "completer"),
    ("P-002", "F", date(2013, 8, 2), "Level 1", 104, "completer"),
    ("P-003", "M", date(2017, 1, 25), "Level 2", 78, "partial"),
    ("P-004", "M", date(2011, 11, 9), "Level 2", 86, "completer"),
    ("P-005", "F", date(2018, 6, 30), "Level 3", 61, "dropout"),
    ("P-006", "M", date(2015, 4, 18), "Level 2", 89, "completer"),
    ("P-007", "F", date(2012, 9, 5), "Level 1", 109, "completer"),
    ("P-008", "M", date(2016, 12, 1), "Level 3", 70, "partial"),
]

# --- design -------------------------------------------------------------------
PAIRS = {  # one game per skill per visit, alternating within the pair
    "emotion": ("emotionrecognition360", "identifyemotions360"),
    "turntaking": ("playroom360", "football360"),
    "jointattention": ("museum360", "park360"),
}
GAMES = [g for pair in PAIRS.values() for g in pair]
HEAD_YAW_GAMES = {"museum360", "park360"}
# 8 weeks x Mon/Wed/Fri = 24 slots
VISIT_DATES = [date(2026, 6, 1) + timedelta(weeks=w, days=d) for w in range(8) for d in (0, 2, 4)]
VISITS = {"completer": (20, 24), "partial": (12, 15), "dropout": (5, 5)}
LEVELS = ["easy", "medium", "hard"]
# How the headset is answered, set at intake: code -> (inputMethod, dwellProfile)
INPUT = {"P-003": ("dwell", "extended"), "P-005": ("dwell", "high-support"),
         "P-008": ("dwell", "standard")}
EMOTIONS = ["happy", "sad", "angry", "surprised", "scared", "disgust"]
EXHIBITS = ["elephant", "lion", "peacock", "boat", "drum"]


def clamp(x, lo=0.02, hi=0.99):
    return max(lo, min(hi, x))


def ability_of(iq):
    return clamp(0.45 + (iq - 60) / 100.0, 0.4, 0.82)


def head_block(bearing):
    """A plausible VR head-scan summary for one trial."""
    return {
        "headSamples": random.randint(20, 70),
        "headStartYawDeg": round(random.uniform(-15, 15), 1),
        "headEndYawDeg": round(bearing + random.uniform(-6, 6), 1),
        "headYawTravelDeg": round(abs(bearing) + random.uniform(10, 60), 1),
        "headYawRangeDeg": round(abs(bearing) + random.uniform(5, 25), 1),
        "headReversals": random.randint(0, 4),
        "headMaxPitchDeg": round(random.uniform(2, 18), 1),
        "headMinPitchDeg": round(random.uniform(-18, -2), 1),
        "headToTargetMs": random.randint(350, 2200),
    }


class Ev(SimpleNamespace):
    pass


def make_events(game, level, sess_id, student_id, user_id, code, t0, acc, lat):
    """Events for one game session, with the payload fields the 360 games record.
    Returns (events, final_score, first_attempt_accuracy)."""
    evs, t = [], [0]
    method, profile = INPUT.get(code, ("controller", None))

    def add(etype, payload=None, ev_score=None, gap=1500):
        t[0] += gap + random.randint(0, 1200)
        base = {"difficulty": level, "xrPresenting": True, "inputMethod": method,
                "headYawContaminated": game in HEAD_YAW_GAMES,
                "pageHiddenMs": 0, "pageHideCount": 0, "pageWasHidden": False}
        if method == "dwell":
            base.update({"dwellProfile": profile, "dwellConfirmedBy": "child",
                         "dwellArmCount": random.randint(1, 3),
                         "dwellConfirmBreaks": random.randint(0, 2),
                         "dwellDrainedMs": random.randint(0, 400),
                         "dwellArmToConfirmMs": random.randint(900, 2600),
                         "dwellArmedNoConfirm": False})
        base.update(payload or {})
        evs.append(Ev(
            id=uuid.uuid4(), student_id=student_id, user_id=user_id, session_id=sess_id,
            game_key=game, event_type=etype, step_index=len(evs), score=ev_score,
            payload=base, client_timestamp=None,
            created_at=t0 + timedelta(milliseconds=t[0]),
        ))

    def ms(mean, sd=350, floor=500):
        return max(floor, int(random.gauss(mean, sd)))

    i = LEVELS.index(level)
    p_ok = clamp(acc - 0.07 * i)
    score, hits, n = 0, 0, 0

    if game == "emotionrecognition360":
        boards, n = (2, 3, 3)[i], (6, 8, 10)[i]
        for k in range(n):
            target, b = random.choice(EMOTIONS), random.choice([-60, -30, 30, 60])
            add("event_ready", {"target": target, "boardCount": boards, "targetBearingDeg": b})
            ok = random.random() < p_ok
            hits += ok
            score += ok
            slot = random.randrange(boards)
            add("answer", {"correct": ok, "target": target, "answer": target,
                           "picked": target if ok else random.choice([e for e in EMOTIONS if e != target]),
                           "pickedIndex": slot if ok else (slot + 1) % boards, "answerIndex": slot,
                           "boardCount": boards, "targetBearingDeg": b, "chance": round(1 / boards, 4),
                           "latencyMs": ms(lat), "latencyFromPromptEndMs": ms(lat - 700, 300, 250),
                           "hinted": level != "hard" and random.random() < 0.25,
                           "mode": "practice", **head_block(b)}, ev_score=score)
        add("level_result", {"difficulty": level, "correct": hits, "total": n,
                             "accuracy": round(hits / n, 4), "chance": round(1 / boards, 4), "score": score})

    elif game == "identifyemotions360":
        choices, n = (2, 3, 4)[i], (6, 8, 10)[i]
        for k in range(n):
            ans = random.choice(EMOTIONS)
            wrong = random.choice([e for e in EMOTIONS if e != ans])
            base = {"clip": f"clip{random.randint(1, 12)}", "difficulty": level,
                    "answer": ans, "freezeKind": "peak"}
            ok = random.random() < p_ok
            if not ok:
                add("answer", {**base, "correct": False, "picked": wrong, "attempt": 1,
                               "latencyMs": ms(lat), "latencyFromPromptEndMs": ms(lat - 600, 300, 250),
                               **head_block(random.choice([-30, 30]))}, gap=4000)
            hits += ok
            score += 10 if ok else 5
            add("answer", {**base, "correct": True, "picked": ans, "attempt": 1 if ok else 2,
                           "score": score, "latencyMs": ms(lat), "latencyFromPromptEndMs": ms(lat - 600, 300, 250),
                           **head_block(random.choice([-30, 30]))}, ev_score=score, gap=4000)
        add("level_result", {"difficulty": level, "firstTryCorrect": hits, "total": n,
                             "accuracy": round(hits / n, 4), "chance": round(1 / choices, 4), "score": score})

    elif game == "playroom360":
        rounds = (5, 7, 10)[i]
        slips = 0
        for k in range(rounds):
            if random.random() > p_ok:
                slips += 1
                add("impatient_tap", {"round": k + 1, "activePlayer": "peer1", "source": "tap"})
            score += 1
            add("place_block", {"round": k + 1, "slot": 0, "method": "tap",
                                **head_block(random.choice([-25, 0, 25]))}, ev_score=score)
            if k < rounds - 1:
                b = random.choice([-60, -30, 30, 60])
                add("hand_off", {"round": k + 1, "to": "peer1", "targetBearingDeg": b, **head_block(b)})
        n = rounds
        hits = max(0, rounds - slips)

    elif game == "football360":
        partners, n, cue = (1, 2, 3)[i], (5, 7, 10)[i], ("verbal", "gesture", "orient")[i]
        for k in range(n):
            to = f"p{random.randint(1, partners)}"
            b = random.choice([-80, -50, 50, 80])
            add("cue_ready", {"rally": k + 1, "to": to, "cue": cue, "initiate": True, "targetBearingDeg": b})
            base = {"rally": k + 1, "cue": cue, "initiate": True}
            if random.random() < 0.12:
                add("premature_roll", {**base, "picked": to, "during": "incoming"})
            ok = random.random() < p_ok
            if not ok and partners > 1:
                add("roll_return", {**base, "correct": False, "result": "wrong-partner", "target": to,
                                    "picked": "p0", "latencyMs": ms(lat),
                                    "latencyFromPromptEndMs": ms(lat - 700, 300, 250), **head_block(b)})
            hits += ok
            score += 1
            add("roll_return", {**base, "correct": True, "target": to, "picked": to, "firstAttempt": ok,
                                "latencyMs": ms(lat), "latencyFromPromptEndMs": ms(lat - 700, 300, 250),
                                "targetBearingDeg": b, **head_block(b)}, ev_score=score)

    elif game == "museum360":
        visible, n = (3, 4, 5)[i], (5, 7, 10)[i]
        for k in range(n):
            target = random.choice(EXHIBITS[:visible])
            other = random.choice([e for e in EXHIBITS[:visible] if e != target])
            kind = "gaze" if k and random.random() < (0.3, 0.4, 0.5)[i] else "gesture"
            cue = ("pulse", "hover", "distal")[i]
            b = random.choice([-45, -20, 20, 45])
            base = {"target": target, "cue": cue, "cueKind": kind, "targetBearingDeg": b}
            add("cue_ready", base)
            ok = random.random() < p_ok
            if not ok:
                add("answer", {**base, "correct": False, "picked": other, "visibleCount": visible,
                               "latencyMs": ms(lat, 400, 600), "errorType": "adjacent", **head_block(b)})
            hits += ok
            score += 10 if ok else 5
            add("answer", {**base, "correct": True, "picked": target, "visibleCount": visible,
                           "firstAttempt": ok, "latencyMs": ms(lat, 400), "points": 10 if ok else 5,
                           "score": score, "found": k + 1, **head_block(b)}, ev_score=score)

    elif game == "park360":
        saliency, nudge_after, n = ("big", "medium", "subtle")[i], (4000, 8000, None)[i], (5, 6, 8)[i]
        for k in range(n):
            disc = random.choice(["butterfly", "rainbow", "puppy", "kite"])
            b = random.choice([-54, -41, -28, 28, 41, 54])
            base = {"discovery": disc, "spot": f"s{b}", "targetBearingDeg": b}
            add("event_ready", {**base, "saliency": saliency, "nudgeAfterMs": nudge_after})
            ok = random.random() < p_ok
            hits += ok
            nudges = 0
            if not ok and nudge_after:
                nudges = random.randint(1, 2)
                for c in range(nudges):
                    add("nudge", {"kind": "share", "count": c + 1}, gap=nudge_after)
            elif not ok:
                add("no_share", {**base, "timedOutAfterMs": 20000, "foundOnly": False,
                                 "calledOnly": False, **head_block(b)}, gap=20000)
            wait = ms(lat + 400, 600, 800)
            add("find", {"discovery": disc, "latencyMs": wait - 300, "order": "find-first"})
            score += 10 if ok else 5
            add("share", {**base, "correct": nudges == 0, "spontaneous": nudges == 0, "nudges": nudges,
                          "latencyMs": wait, "order": "find-first", **head_block(b)}, ev_score=score)

    add("game_over", {}, ev_score=score)
    return evs, score, hits / n


# --- what the app records around the play -------------------------------------
# A second random stream, so that changing this part does not move the outcome scores.
extra = random.Random(2027)
CONTEXT = {"language": "ml", "voiceOn": True, "soundOn": True, "volume": 0.8, "appBuild": "dummy"}


def as_recorded(evs, game, start, ending):
    """Add game_start, turn prompts, the settings context and both event clocks.

    ``ending`` is "completed" (reached the results screen), "quit" (left part-way)
    or "open" (headset switched off, so no ending was recorded)."""
    def like(template, etype, payload, when):
        keep = {k: v for k, v in template.payload.items()
                if k in ("difficulty", "xrPresenting", "inputMethod", "headYawContaminated",
                         "pageHiddenMs", "pageHideCount", "pageWasHidden", "dwellProfile")}
        return Ev(**{**vars(template), "id": uuid.uuid4(), "event_type": etype, "score": None,
                     "payload": {**keep, **payload}, "created_at": when})

    if ending != "completed":
        cut = evs[:max(1, int((len(evs) - 1) * extra.uniform(0.3, 0.7)))]
        if ending == "quit":
            cut.append(like(cut[-1], "game_quit", {"reason": "left_game"},
                            cut[-1].created_at + timedelta(seconds=2)))
        evs = cut
    out = [like(evs[0], "game_start", {}, start)]
    for e in evs:
        if game == "playroom360" and e.event_type in ("place_block", "hand_off"):
            prompt = {"expects": e.event_type, "round": e.payload["round"]}
            out.append(like(e, "turn_start", prompt, e.created_at - timedelta(milliseconds=900)))
        out.append(e)
    for i, e in enumerate(out):
        e.step_index = i
        e.payload = {**e.payload, **CONTEXT}
        # occurred_at is when it happened; created_at is when it reached the server
        e.occurred_at = e.created_at
        e.client_timestamp = e.created_at
        e.created_at = e.occurred_at + timedelta(milliseconds=extra.randint(80, 600))
    return out


# --- build the study ----------------------------------------------------------
all_events, sessions, visits, events_by_student, roster = [], [], [], {}, []
trainer_id = uuid.uuid4()

for code, gender, dob, level, iq, profile in PARTICIPANTS:
    sid = uuid.uuid4()
    roster.append(dict(code=code, sid=sid, gender=gender, dob=dob, level=level,
                       iq=iq, profile=profile))
    events_by_student[sid] = []
    ability = ability_of(iq)
    k = random.randint(*VISITS[profile])
    dates = VISIT_DATES[:k] if profile == "dropout" else sorted(random.sample(VISIT_DATES, k))
    tier = {g: 0 for g in GAMES}
    played = {g: 0 for g in GAMES}

    for vi, day in enumerate(dates):
        stopped = vi < 4 and random.random() < (0.3 if level == "Level 3" else 0.05)
        todays = [pair[vi % 2] for pair in PAIRS.values()]
        if stopped:
            todays = todays[:1]
        start = datetime(day.year, day.month, day.day, 10, 0) + timedelta(minutes=random.randint(0, 180))
        clock = start
        for game in todays:
            n = played[game]
            acc = clamp(ability - 0.08 + 0.028 * n + random.uniform(-0.08, 0.08))
            lat = int(max(900, random.gauss(2800 - 80 * n - (iq - 85) * 6, 250)))
            lv = LEVELS[tier[game]]
            sess_id = f"{code}-{game}-{n + 1:02d}"
            evs, final, got = make_events(game, lv, sess_id, sid, trainer_id, code, clock, acc, lat)
            end = evs[-1].created_at + timedelta(seconds=random.randint(20, 60))
            ending = "quit" if stopped else "completed"
            if code == "P-003" and game == "museum360" and n == 2:
                ending = "open"  # one example of a headset switched off mid-game
            evs = as_recorded(evs, game, clock, ending)
            if code == "P-006" and game == "football360" and n == 2:
                for e in evs:  # one example of a Wi-Fi drop: steps arrive 12 minutes late
                    e.created_at += timedelta(minutes=12)
            if ending == "open":
                end = None
            elif ending == "quit":
                end = evs[-1].occurred_at
            last_step = evs[-1].occurred_at
            if ending != "completed":
                final = None
            all_events.extend(evs)
            events_by_student[sid].extend(evs)
            sessions.append(SimpleNamespace(
                session_id=sess_id, student_id=sid, user_id=trainer_id, game_key=game,
                started_at=clock, ended_at=end, final_score=final, n_events=len(evs),
                level=lv, accuracy=got, outcome=ending, last_step=last_step,
            ))
            played[game] += 1
            if ending == "completed" and got >= 0.8 and tier[game] < 2:
                tier[game] += 1
            clock = (end or last_step) + timedelta(seconds=random.randint(60, 180))
        visits.append(SimpleNamespace(
            code=code, sid=sid, day=day, index=vi + 1, games=todays, stopped=stopped,
            minutes=max(1, round((clock - start).total_seconds() / 60)), recorded=clock,
        ))

# --- sheet: participants ------------------------------------------------------
today = date(2026, 8, 1)
participants_rows = [[
    r["code"], str(r["sid"]), r["gender"], age_years(r["dob"], today),
    age_band(r["dob"], today), r["dob"].isoformat(), r["level"], r["iq"],
    iq_band(r["iq"]), "BUDS (dummy)", 1, datetime(2026, 5, 25, 9, 0).isoformat(),
] for r in roster]
PARTICIPANT_COLS = ["participant_code", "student_id", "gender", "age_years", "age_band",
                    "date_of_birth", "autism_level", "iq_score", "iq_band",
                    "rehabilitation_centre", "is_active", "created_at"]

# --- sheet: raw_events (matches /export/events_raw.csv) -----------------------
RAW_FIXED = ["event_id", "participant_code", "student_id", "user_id", "session_id",
             "game_key", "event_type", "step_index", "event_score", "client_timestamp",
             "created_at", "occurred_at", "gender", "date_of_birth", "autism_level",
             "iq_score"]
code_by_sid = {r["sid"]: r["code"] for r in roster}
demo_by_sid = {r["sid"]: r for r in roster}
payload_cols = scoring.ordered_payload_columns(all_events)  # stable column order
RAW_COLS = RAW_FIXED + payload_cols


def raw_cell(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return int(v)  # 1/0 is friendlier for SPSS than True/False
    return v


all_events.sort(key=lambda e: (code_by_sid[e.student_id], e.occurred_at))
raw_rows = []
for e in all_events:
    r = demo_by_sid[e.student_id]
    p = e.payload
    raw_rows.append(
        [str(e.id), r["code"], str(e.student_id), str(e.user_id), e.session_id, e.game_key,
         e.event_type, e.step_index, "" if e.score is None else e.score,
         e.client_timestamp.isoformat(), e.created_at.isoformat(), e.occurred_at.isoformat(),
         r["gender"], r["dob"].isoformat(), r["level"], r["iq"]]
        + [raw_cell(p.get(k)) for k in payload_cols]
    )

# --- sheet: trials (matches /export/trials.csv via student_trial_records) -----
TRIAL_COLS = ["participant_code", "student_id", "gender", "age_years", "age_band",
              "autism_level", "iq_score", "iq_band", "skill", "game_key", "xr_presenting",
              "session_id", "trial_in_game", "trial_in_session", "first_attempt_correct",
              "chance", "level", "latency_ms", "latency_from_prompt_end_ms", "hinted", "construct",
              "cue", "visible_count", "head_yaw_travel_deg", "head_yaw_range_deg",
              "head_reversals", "head_to_target_ms", "dwell_profile", "dwell_confirmed_by",
              "dwell_arm_to_confirm_ms", "dwell_confirm_breaks", "timestamp"]
trial_rows = []
for r in roster:
    demo = [r["code"], str(r["sid"]), r["gender"], age_years(r["dob"], today),
            age_band(r["dob"], today), r["level"], r["iq"], iq_band(r["iq"])]
    for tr in scoring.student_trial_records(events_by_student[r["sid"]]):
        trial_rows.append(demo + [
            tr.skill, tr.game_key, "" if tr.xr_presenting is None else tr.xr_presenting,
            tr.session_id or "", tr.trial_in_game, tr.trial_in_session,
            tr.first_attempt_correct, tr.chance, tr.level,
            "" if tr.latency_ms is None else tr.latency_ms,
            "" if tr.latency_from_prompt_end_ms is None else tr.latency_from_prompt_end_ms,
            "" if tr.hinted is None else tr.hinted, tr.construct, tr.cue,
            "" if tr.visible_count is None else tr.visible_count,
            "" if tr.head_yaw_travel_deg is None else tr.head_yaw_travel_deg,
            "" if tr.head_yaw_range_deg is None else tr.head_yaw_range_deg,
            "" if tr.head_reversals is None else tr.head_reversals,
            "" if tr.head_to_target_ms is None else tr.head_to_target_ms,
            tr.dwell_profile, tr.dwell_confirmed_by,
            "" if tr.dwell_arm_to_confirm_ms is None else tr.dwell_arm_to_confirm_ms,
            "" if tr.dwell_confirm_breaks is None else tr.dwell_confirm_breaks,
            tr.ts.isoformat(),
        ])

# --- sheet: dose (matches /export/dose.csv via dose_summary) ------------------
DOSE_COLS = ["participant_code", "student_id", "gender", "age_years", "age_band",
             "autism_level", "iq_score", "iq_band", "skill", "game_key", "n_sessions",
             "n_scored_trials", "total_minutes", "first_session", "last_session",
             "span_days", "median_gap_days"]
dose_rows = []
for r in roster:
    demo = [r["code"], str(r["sid"]), r["gender"], age_years(r["dob"], today),
            age_band(r["dob"], today), r["level"], r["iq"], iq_band(r["iq"])]
    trials_by_game = {}
    for tr in scoring.student_trial_records(events_by_student[r["sid"]]):
        trials_by_game[tr.game_key] = trials_by_game.get(tr.game_key, 0) + 1
    spans_by_game = {}
    for s in sessions:
        if s.student_id == r["sid"] and s.game_key in scoring.SKILL_BY_GAME:
            spans_by_game.setdefault(s.game_key, []).append((s.started_at, s.ended_at or s.last_step))
    for game in sorted(set(trials_by_game) | set(spans_by_game)):
        d = scoring.dose_summary(spans_by_game.get(game, []))
        dose_rows.append(demo + [
            scoring.SKILL_BY_GAME.get(game, ""), game, d.n_sessions,
            trials_by_game.get(game, 0), "" if d.total_minutes is None else d.total_minutes,
            d.first_session.date().isoformat() if d.first_session else "",
            d.last_session.date().isoformat() if d.last_session else "",
            "" if d.span_days is None else d.span_days,
            "" if d.median_gap_days is None else d.median_gap_days,
        ])

# --- sheet: sessions (matches /export/sessions.csv) ---------------------------
# Raw, one row per play session — the session-level companion to raw_events
# (join on session_id). Un-banded participant attributes, like the raw dump.
SESSION_COLS = ["session_id", "participant_code", "student_id", "user_id", "game_key",
                "started_at", "ended_at", "duration_s", "final_score", "n_events",
                "gender", "date_of_birth", "autism_level", "iq_score", "outcome", "end_source"]
session_rows = []
for s in sorted(sessions, key=lambda s: (code_by_sid[s.student_id], s.started_at)):
    r = demo_by_sid[s.student_id]
    duration = round(((s.ended_at or s.last_step) - s.started_at).total_seconds())
    session_rows.append([
        s.session_id, r["code"], str(s.student_id), str(s.user_id), s.game_key,
        s.started_at.isoformat(), s.ended_at.isoformat() if s.ended_at else "",
        duration, "" if s.final_score is None else s.final_score, s.n_events,
        r["gender"], r["dob"].isoformat(), r["level"], r["iq"],
        s.outcome, "recorded" if s.ended_at else "last_event",
    ])

# --- sheet: level_progress (matches /export/level_progress.csv) ---------------
# Saved progression state per (participant × game × level) for the level-based
# games. easy is always attempted; medium/hard unlock only once the prior level
# is passed (best_accuracy ≥ 70%), mirroring the server's unlock rule. mastered
# is best_accuracy ≥ 80%. Booleans export as 1/0.
LEVEL_BASED_GAMES = GAMES
LEVEL_PROGRESS_COLS = ["participant_code", "student_id", "user_id", "game_key", "level",
                       "attempts", "best_score", "best_accuracy", "unlocked", "passed",
                       "mastered", "created_at", "updated_at", "gender", "date_of_birth",
                       "autism_level", "iq_score"]
# (sid, game) -> its sessions, for realistic created/updated stamps + the owning user.
sess_by_sid_game = {}
for s in sessions:
    sess_by_sid_game.setdefault((s.student_id, s.game_key), []).append(s)

level_progress_rows = []
for r in roster:
    sid, code = r["sid"], r["code"]
    for game in LEVEL_BASED_GAMES:
        gsess = sorted(sess_by_sid_game.get((sid, game), []), key=lambda s: s.started_at)
        for level in LEVELS:
            at = [s for s in gsess if s.level == level and s.outcome == "completed"]
            if not at:
                continue
            best = max(at, key=lambda s: s.accuracy)
            level_progress_rows.append([
                code, str(sid), str(at[0].user_id), game, level, len(at),
                best.final_score, round(best.accuracy, 4), 1,
                int(best.accuracy >= 0.7), int(best.accuracy >= 0.8),
                at[0].started_at.isoformat(), at[-1].ended_at.isoformat(),
                r["gender"], r["dob"].isoformat(), r["level"], r["iq"],
            ])

# --- sheet: session_ux (matches /export/session_ux.csv) -----------------------
UX_COLS = ["participant_code", "student_id", "visit_date", "visit_index", "session_ordinal",
           "rater_id", "is_second_rating", "games_played", "minutes", "child_fun",
           "child_feeling", "child_play_again", "play_again_num", "rated_engagement",
           "rated_independence", "rated_comfort", "rated_enjoyment", "rated_willingness",
           "stopped_early", "stop_reason", "went_well", "was_difficult", "different_from_last",
           "recorded_at", "updated_at", "gender", "date_of_birth", "autism_level", "iq_score"]
WELL = ["Stayed with the task until the end", "Smiled and pointed at the screen",
        "Waited for the turn without a reminder", "Put the headset on without help", ""]
HARD = ["Headset strap needed adjusting", "Looked away during the instructions",
        "Wanted to skip the waiting", "Needed the prompt repeated", ""]
DIFF = ["More relaxed than last time", "Asked for the football game", "Tired today",
        "Needed fewer prompts", "No clear difference"]


def rating(base):
    return int(max(1, min(5, round(random.gauss(base, 0.6)))))


ux_rows = []
for v in visits:
    r = demo_by_sid[v.sid]
    grow = min(v.index, 16) / 16  # ratings settle and rise over the first weeks
    low = {"Level 1": 0.0, "Level 2": 0.3, "Level 3": 0.8}[r["level"]]
    again = "no" if v.stopped else random.choices(["yes", "maybe", "no"], [8, 2, 0.4])[0]
    rated = [rating(3.2 + 1.2 * grow - low),   # engagement
             rating(2.6 + 1.6 * grow - low),   # independence
             rating(3.4 + 1.1 * grow - low),   # comfort
             rating(3.7 + 0.6 * grow - low),   # enjoyment
             rating(3.6 + 0.8 * grow - low)]   # willingness
    if v.stopped:
        rated = [min(x, 2) for x in rated]
    child = [None, None] if v.stopped else [rating(4.4 - low / 2), rating(3.6 + 0.8 * grow - low / 2)]
    notes = [random.choice(WELL), random.choice(HARD), "" if v.index == 1 else random.choice(DIFF)]

    def ux_row(rater, second, ch, play, rt, txt):
        stamp = v.recorded.isoformat()
        return [v.code, str(v.sid), v.day.isoformat(), v.index, 1, rater, second, " ".join(v.games),
                v.minutes, ch[0] or "", ch[1] or "", play,
                {"no": 0, "maybe": 1, "yes": 2}.get(play, ""), *rt, int(v.stopped),
                "Child asked to remove the headset" if v.stopped else "", *txt, stamp, stamp,
                r["gender"], r["dob"].isoformat(), r["level"], r["iq"]]

    ux_rows.append(ux_row("", 0, child, again, rated, notes))
    if v.index % 4 == 0:  # independent second rating of Part B only
        second = [max(1, min(5, x + random.choice([0, 0, 0, -1, 1]))) for x in rated]
        ux_rows.append(ux_row("R2", 1, [None, None], "", second, ["", "", ""]))

# --- sheet: atec (parent report, T0 / T1) -------------------------------------
# Stored values are SCORED points (higher = more difficulty), standard ATEC key:
#   I and III: Not true=2, Somewhat=1, Very true=0
#   II:        Not descriptive=0, Somewhat=1, Very=2
#   IV:        Not a problem=0, Minor=1, Moderate=2, Serious=3
ATEC = [  # (prefix, label, max points per item, mean change T0->T1 per item, items)
    ("slc", "Speech/Language/Communication", 2, -0.07, [
        "Knows own name", "Responds to 'No' or 'Stop'", "Can follow some commands",
        "Can use one word at a time", "Can use 2 words at a time", "Can use 3 words at a time",
        "Knows 10 or more words", "Can use sentences with 4+ words", "Explains what he/she wants",
        "Asks meaningful questions", "Speech is meaningful/relevant", "Uses successive sentences",
        "Carries on good conversation", "Normal ability for age"]),
    ("soc", "Sociability", 2, -0.22, [
        "Seems to be in a shell", "Ignores other people", "Pays little attention when addressed",
        "Uncooperative and resistant", "No eye contact", "Prefers to be left alone",
        "Shows no affection", "Fails to greet parents", "Avoids contact with others",
        "Does not imitate", "Dislikes being held/cuddled", "Does not share or show",
        "Does not wave 'bye bye'", "Disagreeable/not compliant", "Temper tantrums",
        "Lacks friends/companions", "Rarely smiles", "Insensitive to other's feelings",
        "Indifferent to being liked", "Indifferent if parent(s) leave"]),
    ("sca", "Sensory/Cognitive Awareness", 2, -0.15, [
        "Responds to own name", "Responds to praise", "Looks at people and animals",
        "Looks at pictures/TV", "Does drawing, coloring, art", "Plays with toys appropriately",
        "Appropriate facial expression", "Understands stories on TV", "Understands explanations",
        "Aware of environment", "Aware of danger", "Shows imagination", "Initiates activities",
        "Dresses self", "Curious, interested", "Venturesome - explores",
        "\"Tuned in\" - not spacey", "Looks where others look"]),
    ("hpb", "Health/Physical/Behavior", 3, -0.04, [
        "Bed-wetting", "Wets pants/diapers", "Soils pants/diapers", "Diarrhea", "Constipation",
        "Sleep problems", "Eats too much/too little", "Extremely limited diet", "Hyperactive",
        "Lethargic", "Hits or injures self", "Hits or injures others", "Destructive",
        "Sound-sensitive", "Anxious/fearful", "Unhappy/crying", "Seizures", "Obsessive speech",
        "Rigid routines", "Shouts or screams", "Demands sameness", "Often agitated",
        "Not sensitive to pain", "Fixated on objects/topics", "Repetitive movements"]),
]
assert [len(a[4]) for a in ATEC] == [14, 20, 18, 25]

# --- sheet: vrpgs (parent report, T0 / T1) ------------------------------------
VRPGS = [  # (column, domain key, behaviour)
    ("E1", "emotion", "Says/shows that someone at home is happy or sad"),
    ("E2", "emotion", "Picks out who is upset when several people are together"),
    ("E3", "emotion", "Notices you are getting irritated before you say anything"),
    ("E4", "emotion", "Changes what they are doing when someone's face changes"),
    ("E5", "emotion", "Explains why someone feels the way they do"),
    ("E6", "emotion", "Notices when someone is pleased about something"),
    ("T1", "turntaking", "Waits without grabbing while others take their turn"),
    ("T2", "turntaking", "Takes their turn at the right moment without being told"),
    ("T3", "turntaking", "Carries on without getting upset when the order changes"),
    ("T4", "turntaking", "Passes things on to the next person"),
    ("T5", "turntaking", "Starts a game or an exchange themselves"),
    ("T6", "turntaking", "Keeps a back-and-forth going for several turns"),
    ("J1", "jointattention", "Looks where you point, without being told what to look at"),
    ("J2", "jointattention", "Looks where you are looking, with no pointing and no words"),
    ("J3", "jointattention", "Brings you to see something, or shows you, unprompted"),
    ("J4", "jointattention", "Shows you ordinary, everyday things"),
    ("J5", "jointattention", "Looks back at your face after showing you something"),
    ("J6", "jointattention", "Points at something just to share it"),
    ("J7", "jointattention", "Hands the thing to the person asking, not whoever is nearest"),
    ("G1", "generalisation", "Does these with people outside the immediate family"),
    ("G2", "generalisation", "Does these in places away from home"),
    ("G3", "generalisation", "Does these without being reminded first"),
]
DOMAINS = ["emotion", "turntaking", "jointattention", "generalisation"]
T_DATE = {"T0": date(2026, 5, 28), "T1": date(2026, 7, 28)}

ADMIN_COLS = ["participant_code", "timepoint", "assessed_on", "respondent"]
ATEC_COLS = ADMIN_COLS + [f"atec_{p}_{n:02d}" for p, _, _, _, items in ATEC
                          for n in range(1, len(items) + 1)]
ATEC_COLS += [f"atec_{a[0]}_total" for a in ATEC] + ["atec_total"]
VRPGS_COLS = ADMIN_COLS + ["observation_from", "observation_to", "same_respondent_as_t0",
                           "language", "second_informant"] + [i[0] for i in VRPGS]
for d in DOMAINS:
    VRPGS_COLS += [f"vrpgs_{d}_mean", f"vrpgs_{d}_n_scored"]

atec_rows, vrpgs_rows, scores = [], [], {}
for r in roster:
    severity = 1 - ability_of(r["iq"])  # more difficulty at lower ability
    respondent = random.choices(["Mother", "Father"], [4, 1])[0]
    base_atec = {p: [max(0.0, min(m, random.gauss(severity * m * (0.5 if p == "hpb" else 1.2), m * 0.3)))
                     for _ in items] for p, _, m, _, items in ATEC}
    base_pgs = {i[0]: max(0.0, min(4.0, random.gauss(0.6 + 2.6 * ability_of(r["iq"]) - 0.6, 0.7)))
                for i in VRPGS}
    for tp in ["T0"] + ([] if r["profile"] == "dropout" else ["T1"]):
        dose = 0 if tp == "T0" else (0.6 if r["profile"] == "partial" else 1.0)
        day = T_DATE[tp]
        rec = scores.setdefault((r["code"], tp), {})
        cells, totals = [], []
        for p, _, m, change, items in ATEC:
            vals = [int(max(0, min(m, round(x + change * dose + random.gauss(0, 0.2)))))
                    for x in base_atec[p]]
            cells += vals
            totals.append(sum(vals))
            rec[f"atec_{p}_total"] = sum(vals)
        rec["atec_total"] = sum(totals)
        atec_rows.append([r["code"], tp, day.isoformat(), respondent, *cells, *totals, sum(totals)])

        answers = {}
        for item, dom, _ in VRPGS:
            gain = (0.35 if dom == "generalisation" else 0.6) * dose
            answers[item] = ("NO" if random.random() < 0.04 else
                             int(max(0, min(4, round(base_pgs[item] + gain + random.gauss(0, 0.35))))))
        means = []
        for d in DOMAINS:
            got = [answers[i] for i, dom, _ in VRPGS if dom == d and answers[i] != "NO"]
            mean = round(sum(got) / len(got), 2) if got else ""
            rec[f"vrpgs_{d}_mean"] = mean
            means += [mean, len(got)]
        vrpgs_rows.append([r["code"], tp, day.isoformat(), respondent,
                           (day - timedelta(days=14)).isoformat(), day.isoformat(),
                           "" if tp == "T0" else "Yes", "Malayalam", "No",
                           *[answers[i[0]] for i in VRPGS], *means])

# --- sheet: summary (ONE row per participant) ---------------------------------
SKILL_ORDER = ["emotion", "turntaking", "jointattention"]
UX_ITEMS = ["child_fun", "child_feeling", "play_again_num", "rated_engagement",
            "rated_independence", "rated_comfort", "rated_enjoyment", "rated_willingness"]
OUTCOMES = [f"atec_{a[0]}_total" for a in ATEC] + ["atec_total"]
OUTCOMES += [f"vrpgs_{d}_mean" for d in DOMAINS]  # VR-PGS has no global score, by design

SUMMARY_COLS = ["participant_code", "student_id", "gender", "age_years", "age_band",
                "autism_level", "iq_score", "iq_band", "profile_note"]
for sk in SKILL_ORDER:
    SUMMARY_COLS += [f"{sk}_game_first", f"{sk}_game_last", f"{sk}_game_delta"]
SUMMARY_COLS += ["n_visits", "n_visits_stopped_early", "total_sessions", "total_scored_trials",
                 "total_minutes", "n_games_played", "has_t1"]
SUMMARY_COLS += [f"ux_{i}_mean" for i in UX_ITEMS]
for o in OUTCOMES:
    stem = o.replace("_total", "").replace("_mean", "") if o != "atec_total" else "atec_total"
    SUMMARY_COLS += [f"{stem}_t0", f"{stem}_t1", f"{stem}_change"]


def mean_nn(vals):
    vals = [v for v in vals if v not in (None, "")]
    return round(sum(vals) / len(vals), 2) if vals else ""


summary_rows = []
for r in roster:
    sid, code = r["sid"], r["code"]
    ps = scoring.score_participant(events_by_student[sid])
    skill_by = {s.skill: s for s in ps.skills}
    my_sessions = [s for s in sessions if s.student_id == sid]
    my_visits = [v for v in visits if v.sid == sid]
    row = [code, str(sid), r["gender"], age_years(r["dob"], today), age_band(r["dob"], today),
           r["level"], r["iq"], iq_band(r["iq"]), r["profile"]]
    for sk in SKILL_ORDER:
        s = skill_by.get(sk)
        scored = [g for g in s.games if g.score is not None]
        row += [mean_nn([g.baseline_score for g in scored]),
                mean_nn([g.latest_score for g in scored]),
                "" if s.delta is None else s.delta]
    row += [len(my_visits), sum(v.stopped for v in my_visits), len(my_sessions),
            len(scoring.student_trial_records(events_by_student[sid])),
            round(sum(((s.ended_at or s.last_step) - s.started_at).total_seconds()
                    for s in my_sessions) / 60, 1),
            len({s.game_key for s in my_sessions}), int((code, "T1") in scores)]
    mine = [dict(zip(UX_COLS, u)) for u in ux_rows if u[0] == code and u[6] == 0]
    row += [mean_nn([u[i] for u in mine]) for i in UX_ITEMS]
    for o in OUTCOMES:
        t0 = scores.get((code, "T0"), {}).get(o, "")
        t1 = scores.get((code, "T1"), {}).get(o, "")
        row += [t0, t1, round(t1 - t0, 2) if t0 != "" and t1 != "" else ""]
    summary_rows.append(row)

# --- sheet: assessments (matches /assessments.csv) -----------------------------
ASSESSMENT_COLS = ["participant_code", "timepoint", "instrument", "form", "raw_score",
                   "n_options", "max_score", "rater_id", "is_double_coded", "assessed_on", "notes"]
INSTRUMENTS = [  # (instrument, score key, max)
    ("ATEC_TOTAL", "atec_total", 179), ("ATEC_SPEECH", "atec_slc_total", 28),
    ("ATEC_SOCIABILITY", "atec_soc_total", 40), ("ATEC_SENSORY", "atec_sca_total", 36),
    ("ATEC_HEALTH", "atec_hpb_total", 75),
] + [(f"VRPGS_{d.upper()}", f"vrpgs_{d}_mean", 4) for d in DOMAINS]
assessed = {(a[0], a[1]): a[2] for a in atec_rows}
assessment_rows = [
    [code, {"T0": "pre", "T1": "post"}[tp], name, "", scores[(code, tp)][key], "", top, "",
     "false", assessed[(code, tp)], ""]
    for code, tp in sorted(assessed)
    for name, key, top in INSTRUMENTS
    if scores[(code, tp)].get(key, "") != ""
]

# --- sheet: codebook (the new instruments) ------------------------------------
CODEBOOK_COLS = ["variable", "sheet", "scale_or_section", "values", "label"]
codebook_rows = []
for p, name, m, _, items in ATEC:
    key = {"slc": "0=Very true, 1=Somewhat, 2=Not true", "sca": "0=Very, 1=Somewhat, 2=Not descriptive",
           "soc": "0=Not descriptive, 1=Somewhat, 2=Very",
           "hpb": "0=Not a problem, 1=Minor, 2=Moderate, 3=Serious"}[p]
    codebook_rows += [[f"atec_{p}_{n:02d}", "atec", name, key, t] for n, t in enumerate(items, 1)]
PGS_KEY = "0=Never, 1=Rarely, 2=Sometimes, 3=Often, 4=Almost always, NO=No opportunity"
codebook_rows += [[i, "vrpgs", d, PGS_KEY, label] for i, d, label in VRPGS]
for var, values, label in [
    ("child_fun", "1-5", "Child: how much fun"), ("child_feeling", "1-5", "Child: how they feel"),
    ("child_play_again", "yes/maybe/no", "Child: play again"),
    ("rated_engagement", "1-5", "Trainer: engagement"),
    ("rated_independence", "1-5", "Trainer: independence"),
    ("rated_comfort", "1-5 (5 = most comfortable)", "Trainer: comfort"),
    ("rated_enjoyment", "1-5", "Trainer: enjoyment"),
    ("rated_willingness", "1-5", "Trainer: willingness"),
    ("went_well", "text", "Trainer note"), ("was_difficult", "text", "Trainer note"),
    ("different_from_last", "text", "Trainer note")]:
    codebook_rows.append([var, "session_ux", "User experience", values, label])

# --- write CSVs + XLSX --------------------------------------------------------
SHEETS = [
    ("participants", PARTICIPANT_COLS, participants_rows),
    ("summary", SUMMARY_COLS, summary_rows),
    ("atec", ATEC_COLS, atec_rows),
    ("vrpgs", VRPGS_COLS, vrpgs_rows),
    ("assessments", ASSESSMENT_COLS, assessment_rows),
    ("session_ux", UX_COLS, ux_rows),
    ("trials", TRIAL_COLS, trial_rows),
    ("dose", DOSE_COLS, dose_rows),
    ("sessions", SESSION_COLS, session_rows),
    ("level_progress", LEVEL_PROGRESS_COLS, level_progress_rows),
    ("raw_events", RAW_COLS, raw_rows),
    ("codebook", CODEBOOK_COLS, codebook_rows),
]
for name, cols, rows in SHEETS:
    assert all(len(r) == len(cols) for r in rows), name
    with open(os.path.join(OUT, f"{name}.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

wb = Workbook()
readme = wb.active
readme.title = "README"
readme_lines = [
    "Autism Games - DUMMY research dataset (synthetic, for format preview only)",
    f"{len(roster)} participants, {len(visits)} visits, {len(sessions)} game sessions, {len(all_events)} events",
    "",
    "summary: one row per child (in-game skill scores, dose, user-experience means, ATEC and VR-PGS T0/T1/change)",
    "atec: ATEC item points, subscales and total, per child per timepoint. LOWER = fewer difficulties, so a negative change is improvement",
    "vrpgs: 22 items and 4 domain means (0-4), per child per timepoint. HIGHER = more often. No total score",
    "session_ux: one row per visit; rows with is_second_rating=1 are a second trainer's Part B ratings",
    "assessments: the entered scores as the app exports them (pre = T0, post = T1)",
    "trials / dose / sessions / level_progress / raw_events: telemetry from the six 360 games",
    "sessions.outcome: completed, quit or open (cut off). raw_events.occurred_at: use this for timing",
    "codebook: item wording and value coding for ATEC, VR-PGS and user experience",
    "",
    "P-005 drops out: 5 visits and no T1. P-003 and P-008 attend fewer visits.",
    "All values are FAKE and improvement is built in. Do not report any result from this file.",
]
for i, txt in enumerate(readme_lines, start=1):
    readme.cell(row=i, column=1, value=txt).font = Font(bold=i == 1, size=13 if i == 1 else 11)
readme.column_dimensions["A"].width = 130

HEAD_FILL = PatternFill("solid", fgColor="1E293B")
HEAD_FONT = Font(bold=True, color="E2E8F0")
for name, cols, rows in SHEETS:
    ws = wb.create_sheet(name)
    ws.append(cols)
    for r in rows:
        ws.append(r)
    for ci, col in enumerate(cols, start=1):
        cell = ws.cell(row=1, column=ci)
        cell.fill, cell.font, cell.alignment = HEAD_FILL, HEAD_FONT, Alignment(horizontal="left")
        longest = max([len(col)] + [len(str(r[ci - 1])) for r in rows[:200]])
        ws.column_dimensions[get_column_letter(ci)].width = min(40, max(11, longest + 2))
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(rows) + 1}"
wb.save(os.path.join(OUT, "dummy_research_data.xlsx"))

for name, cols, rows in SHEETS:
    print(f"{name:15s} {len(rows):6d} rows  {len(cols):3d} cols")
