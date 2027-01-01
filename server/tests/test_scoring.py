"""Unit tests for the standardised scoring engine (app/scoring.py).

Pure — no database or app settings required, so these always run.
"""
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest

from app import scoring

T0 = datetime(2026, 1, 1, 12, 0, 0)


def ev(game, etype, payload, session="s1", offset=0):
    return SimpleNamespace(
        game_key=game,
        event_type=etype,
        payload=payload,
        session_id=session,
        created_at=T0 + timedelta(minutes=offset),
    )


def answers(game, n_correct, n_total, level="easy", **extra):
    out = []
    for i in range(n_total):
        p = {"correct": i < n_correct, "level": level, **extra}
        out.append(ev(game, "answer", p, offset=i))
    return out


# --- raw export column ordering (A2) ------------------------------------------


def test_ordered_payload_columns_is_stable_and_appends_extras():
    # Two very different event sets must share the same stable known-key prefix,
    # so a saved SPSS import doesn't shift between exports.
    few = [ev("emotionrecognition", "answer", {"correct": True, "level": "easy"})]
    many = [
        ev("museum", "answer", {"correct": True, "firstAttempt": True, "cue": "distal",
                                "visibleCount": 6, "latencyMs": 900}),
        ev("emotionrecognition", "answer", {"correct": False, "level": "hard", "answer": "sad"}),
    ]
    cols_few = scoring.ordered_payload_columns(few)
    cols_many = scoring.ordered_payload_columns(many)

    # Every known key is always present, in the canonical order, regardless of data.
    assert cols_few[: len(scoring.RAW_PAYLOAD_ORDER)] == list(scoring.RAW_PAYLOAD_ORDER)
    assert cols_many[: len(scoring.RAW_PAYLOAD_ORDER)] == list(scoring.RAW_PAYLOAD_ORDER)
    # correct precedes chance precedes the head-scan block, and never reorders.
    assert cols_few.index("correct") < cols_few.index("chance") < cols_few.index("headYawTravelDeg")
    # the dwell-cost block is appended after the head block, so adding it moved
    # no existing column in a saved SPSS/R import
    assert cols_few.index("headToTargetMs") < cols_few.index("dwellProfile")
    assert cols_few.index("dwellProfile") < cols_few.index("dwellArmToConfirmMs")


def test_ordered_payload_columns_appends_unknown_keys_sorted():
    evs = [ev("x", "answer", {"correct": True, "zeta": 1, "alpha": 2})]
    cols = scoring.ordered_payload_columns(evs)
    known = len(scoring.RAW_PAYLOAD_ORDER)
    # unknown keys come after every known column, in sorted order
    assert cols[known:] == ["alpha", "zeta"]
    assert cols.index("alpha") > cols.index("during")  # after the last known key


# --- correction for guessing --------------------------------------------------


def test_emotionrec_corrected_score():
    # 8/10 correct at Easy (chance 0.5): (0.8-0.5)/(1-0.5) = 0.6 -> 60.0
    g = scoring.score_game("emotionrecognition", answers("emotionrecognition", 8, 10, "easy"))
    assert g.raw_accuracy == 0.8
    assert g.score == 60.0
    assert g.n_trials == 10


def test_chance_level_performance_scores_zero():
    # 5/10 at chance 0.5 is exactly chance -> 0, and below-chance clamps to 0.
    g = scoring.score_game("emotionrecognition", answers("emotionrecognition", 5, 10, "easy"))
    assert g.score == 0.0
    below = scoring.score_game("emotionrecognition", answers("emotionrecognition", 2, 10, "easy"))
    assert below.score == 0.0


def test_perfect_scores_100():
    evs = [ev("emotionrecognition360", "answer", {"correct": True, "chance": 0.5}) for _ in range(6)]
    g = scoring.score_game("emotionrecognition360", evs)
    assert g.score == 100.0


def test_payload_chance_game_reads_payload_chance():
    evs = [ev("emotionrecognition360", "answer", {"correct": i < 3, "chance": 0.5}) for i in range(4)]
    g = scoring.score_game("emotionrecognition360", evs)
    # 3/4 = 0.75, chance 0.5 -> (0.25)/(0.5) = 0.5 -> 50.0
    assert g.score == 50.0


# --- first-attempt handling ---------------------------------------------------


def test_clips_first_attempt_only():
    evs = [
        ev("identifyemotions", "answer", {"correct": False, "attempt": 1, "level": "easy"}),
        ev("identifyemotions", "answer", {"correct": True, "attempt": 2, "level": "easy"}),  # retry ignored
        ev("identifyemotions", "answer", {"correct": True, "attempt": 1, "level": "easy"}),
    ]
    g = scoring.score_game("identifyemotions", evs)
    assert g.n_trials == 2  # the attempt==2 retry is excluded
    assert g.raw_accuracy == 0.5


def test_museum_first_attempt_among_completed_rounds():
    evs = [
        ev("museum", "answer", {"correct": False, "cue": "pulse"}),  # a wrong tap (not round-closing)
        ev("museum", "answer", {"correct": True, "firstAttempt": False, "cue": "pulse"}),  # round closed, not first-try
        ev("museum", "answer", {"correct": True, "firstAttempt": True, "cue": "pulse"}),  # first-try success
    ]
    g = scoring.score_game("museum", evs)
    assert g.n_trials == 2  # two completed rounds
    assert g.raw_accuracy == 0.5
    # pulse -> 3 targets -> chance 1/3; (0.5-0.333)/(0.667) = 0.25 -> 25.0
    assert g.score == 25.0


def test_museum_chance_prefers_visible_count_over_cue():
    # New events carry visibleCount (cue fades within a session, so it no
    # longer identifies the pedestal count); legacy events fall back to cue.
    evs = [
        ev("museum", "answer", {"correct": True, "firstAttempt": False, "cue": "gaze", "visibleCount": 6}),
        ev("museum", "answer", {"correct": True, "firstAttempt": True, "cue": "gaze", "visibleCount": 6}),
    ]
    g = scoring.score_game("museum", evs)
    # p=0.5, chance 1/6 -> (0.5-0.1667)/(0.8333) = 0.4 -> 40.0
    assert g.score == 40.0
    legacy = scoring.score_game("museum", [ev("museum", "answer", {"correct": True, "firstAttempt": True, "cue": "hover"})])
    assert legacy.n_trials == 1 and legacy.score == 100.0  # cue-map fallback still works


def test_rollback_partner_chance_from_cue():
    evs = [ev("rollback", "roll_return", {"correct": True, "firstAttempt": True, "cue": "gesture"}) for _ in range(4)]
    g = scoring.score_game("rollback", evs)
    # all first-try correct -> p=1 -> 100 regardless of chance
    assert g.score == 100.0
    assert g.n_trials == 4


def test_blocks_placements_vs_impatient():
    evs = [ev("blocks", "place_block", {}) for _ in range(3)] + [ev("blocks", "impatient_tap", {})]
    g = scoring.score_game("blocks", evs)
    assert g.n_trials == 4
    assert g.raw_accuracy == 0.75
    assert g.score == 75.0  # chance 0 -> score == raw accuracy * 100


def test_blocks_counts_hand_offs_as_successes():
    # The reciprocal half of the exchange: a tap during a hand-off already
    # counted against the child, so the hand-offs they passed correctly have
    # to count for them too, or only the slips are ever visible.
    evs = [
        ev("blocks", "place_block", {"round": 0}),
        ev("blocks", "hand_off", {"round": 0, "to": "peer-1"}),
        ev("blocks", "impatient_tap", {"round": 1, "during": "handoff"}),
        ev("blocks", "hand_off", {"round": 1, "to": "peer-2"}),
    ]
    g = scoring.score_game("blocks", evs)
    assert g.n_trials == 4
    assert g.raw_accuracy == 0.75  # was 1 correct of 2 before hand-offs counted


def test_discovery_spontaneous_shares():
    evs = [
        ev("discovery", "event_ready", {"discovery": "gem", "saliency": "big"}),  # not a trial
        ev("discovery", "nudge", {"kind": "share", "count": 1}),  # not a trial
        ev("discovery", "share", {"correct": True, "spontaneous": True, "nudges": 0, "latencyMs": 2100}),
        ev("discovery", "share", {"correct": False, "spontaneous": False, "nudges": 2, "latencyMs": 9400}),
    ]
    g = scoring.score_game("discovery", evs)
    assert g.skill == "jointattention"
    assert g.n_trials == 2  # only completed shares count
    assert g.raw_accuracy == 0.5
    assert g.score == 50.0  # chance 0 -> score == raw accuracy * 100
    assert g.median_latency_ms == 5750


def test_discovery_timeout_is_a_failed_round():
    # Hard fires no nudges, so a round sat out produces only `no_share`. It
    # used to yield no trial at all — the non-initiating child simply vanished.
    evs = [
        # round 1: sat out, then finally completed -> one failed round
        ev("park360", "event_ready", {"discovery": "bunny"}, offset=0),
        ev("park360", "no_share", {"discovery": "bunny", "timedOutAfterMs": 20000}, offset=1),
        ev("park360", "share", {"correct": True, "spontaneous": True, "nudges": 0, "latencyMs": 38000}, offset=2),
        # round 2: initiated promptly -> one clean round
        ev("park360", "event_ready", {"discovery": "gem"}, offset=3),
        ev("park360", "share", {"correct": True, "spontaneous": True, "nudges": 0, "latencyMs": 1500}, offset=4),
    ]
    g = scoring.score_game("park360", evs)
    assert g.n_trials == 2  # the timed-out round, plus the clean one
    assert g.raw_accuracy == 0.5


def test_discovery_late_completion_does_not_erase_its_timeout():
    # Completing a round after the timeout still counts as sitting it out: on
    # Hard nothing nudges, so `spontaneous` stays true however long it took.
    evs = [
        ev("park360", "no_share", {"discovery": "gem", "timedOutAfterMs": 20000}, offset=0),
        ev("park360", "share", {"correct": True, "spontaneous": True, "nudges": 0, "latencyMs": 41000}, offset=1),
    ]
    g = scoring.score_game("park360", evs)
    assert g.n_trials == 1  # one round played, not two
    assert g.raw_accuracy == 0.0
    assert g.score == 0.0


def test_discovery_timeout_never_completed_still_scores():
    evs = [ev("park360", "no_share", {"discovery": "bird", "timedOutAfterMs": 20000})]
    g = scoring.score_game("park360", evs)
    assert g.n_trials == 1
    assert g.raw_accuracy == 0.0


def test_discovery_pairs_timeouts_within_their_own_session():
    # Two sessions interleaved in the event stream: a timeout in one must not
    # be closed by a share from the other.
    evs = [
        ev("park360", "no_share", {"discovery": "gem"}, session="a", offset=0),
        ev("park360", "share", {"correct": True, "spontaneous": True, "latencyMs": 1200}, session="b", offset=1),
        ev("park360", "share", {"correct": True, "spontaneous": True, "latencyMs": 1300}, session="a", offset=2),
    ]
    g = scoring.score_game("park360", evs)
    assert g.n_trials == 2
    assert g.raw_accuracy == 0.5  # session b clean, session a timed out


# --- VR copies score identically to their flat originals -----------------------


def test_emotionrecognition360_reads_payload_chance():
    # Emotion Room 360 records `chance` on every answer (one per round).
    evs = [ev("emotionrecognition360", "answer", {"correct": i < 3, "chance": 0.5}) for i in range(4)]
    g = scoring.score_game("emotionrecognition360", evs)
    assert g.skill == "emotion"
    assert g.n_trials == 4
    assert g.score == 50.0  # 3/4 at chance 0.5 -> (0.25)/(0.5) -> 50


def test_identifyemotions360_uses_difficulty_key():
    # Emotion Cinema 360 tags the tier as `difficulty` (not `level`) and drops
    # retries (attempt>1), just like flat Emotion Clips.
    evs = [
        ev("identifyemotions360", "answer", {"correct": False, "attempt": 1, "difficulty": "easy"}),
        ev("identifyemotions360", "answer", {"correct": True, "attempt": 2, "difficulty": "easy"}),  # retry
        ev("identifyemotions360", "answer", {"correct": True, "attempt": 1, "difficulty": "easy"}),
    ]
    g = scoring.score_game("identifyemotions360", evs)
    assert g.skill == "emotion"
    assert g.n_trials == 2  # attempt==2 retry excluded
    assert g.raw_accuracy == 0.5
    assert g.score == 0.0  # 1/2 at chance 0.5 (easy = 2 choices) -> chance level


def test_playroom360_scores_like_blocks():
    evs = [ev("playroom360", "place_block", {}) for _ in range(3)] + [ev("playroom360", "impatient_tap", {})]
    g = scoring.score_game("playroom360", evs)
    assert g.skill == "turntaking"
    assert g.n_trials == 4
    assert g.score == 75.0  # chance 0 -> score == raw accuracy * 100


def test_roster_matches_current_games():
    # Retired games are gone; every VR copy trains the same skill as its flat
    # original and every roster game routes to a scorer.
    assert "garden" not in scoring.SKILL_BY_GAME
    for flat, vr in (
        ("emotionrecognition", "emotionrecognition360"),
        ("identifyemotions", "identifyemotions360"),
        ("blocks", "playroom360"),
        ("rollback", "football360"),
        ("museum", "museum360"),
        ("discovery", "park360"),
    ):
        assert scoring.SKILL_BY_GAME[vr] == scoring.SKILL_BY_GAME[flat]


# --- improvement (pre/post) ---------------------------------------------------


def test_improvement_first_vs_latest_session():
    early = [ev("emotionrecognition", "answer", {"correct": i < 5, "level": "easy"}, session="s1", offset=i) for i in range(10)]
    late = [ev("emotionrecognition", "answer", {"correct": True, "level": "easy"}, session="s2", offset=100 + i) for i in range(10)]
    g = scoring.score_game("emotionrecognition", early + late)
    assert g.baseline_score == 0.0  # 5/10 at chance
    assert g.latest_score == 100.0  # 10/10
    assert g.delta == 100.0


def test_delta_flags_a_level_change_between_first_and_last_session():
    # First session on easy, last on hard: the delta compares two different
    # tasks, so it must not read as a like-for-like improvement.
    early = [ev("emotionrecognition", "answer", {"correct": True, "level": "easy"}, session="s1", offset=i) for i in range(6)]
    late = [ev("emotionrecognition", "answer", {"correct": i < 3, "level": "hard"}, session="s2", offset=100 + i) for i in range(6)]
    g = scoring.score_game("emotionrecognition", early + late)
    assert (g.baseline_level, g.latest_level) == ("easy", "hard")
    assert g.delta_same_level is False
    assert g.delta is not None  # still computed; the caller decides what to do with it


def test_delta_is_same_level_when_both_ends_match():
    early = [ev("emotionrecognition", "answer", {"correct": i < 3, "level": "easy"}, session="s1", offset=i) for i in range(6)]
    late = [ev("emotionrecognition", "answer", {"correct": True, "level": "easy"}, session="s2", offset=100 + i) for i in range(6)]
    g = scoring.score_game("emotionrecognition", early + late)
    assert g.delta_same_level is True
    assert g.baseline_level == "easy" and g.latest_level == "easy"


def test_unknown_level_is_not_treated_as_a_match():
    # Games that record no level at all must not claim a like-for-like delta.
    evs = [ev("blocks", "place_block", {}, session="s1", offset=i) for i in range(3)] + [
        ev("blocks", "place_block", {}, session="s2", offset=100 + i) for i in range(3)
    ]
    g = scoring.score_game("blocks", evs)
    assert (g.baseline_level, g.latest_level) == ("", "")
    assert g.delta_same_level is False


def test_session_level_takes_the_mode_when_a_facilitator_switches_midway():
    evs = (
        [ev("emotionrecognition", "answer", {"correct": True, "level": "medium"}, session="s1", offset=i) for i in range(4)]
        + [ev("emotionrecognition", "answer", {"correct": True, "level": "hard"}, session="s1", offset=10 + i) for i in range(2)]
    )
    g = scoring.score_game("emotionrecognition", evs)
    assert g.baseline_level == "medium"  # 4 medium trials outweigh 2 hard


# --- aggregation to skills + composite ---------------------------------------


def test_participant_aggregation():
    evs = (
        answers("emotionrecognition", 8, 10, "easy")  # emotion game -> 60
        # joint-attention game, chance 1/2 from visibleCount -> 100
        + [
            ev("museum", "answer", {"correct": True, "firstAttempt": True, "visibleCount": 2})
            for _ in range(4)
        ]
    )
    ps = scoring.score_participant(evs)
    emo = next(s for s in ps.skills if s.skill == "emotion")
    ja = next(s for s in ps.skills if s.skill == "jointattention")
    ta = next(s for s in ps.skills if s.skill == "turntaking")
    assert emo.score == 60.0
    assert ja.score == 100.0
    assert ta.score is None  # no turn-taking data
    # composite = mean of skills that have data (60, 100) = 80
    assert ps.composite == 80.0


# --- cohort aggregation + demographic bands ----------------------------------


def test_group_aggregate_mean_sd():
    p1 = scoring.score_participant(answers("emotionrecognition", 10, 10, "easy"))  # emotion 100 -> composite 100
    p2 = scoring.score_participant(answers("emotionrecognition", 8, 10, "easy"))  # emotion 60 -> composite 60
    stats = scoring.aggregate_group([p1, p2])
    comp = next(s for s in stats if s.metric == "composite")
    assert comp.mean == 80.0
    assert comp.n == 2
    assert comp.sd is not None and comp.sd > 0


def test_age_and_iq_bands():
    today = date(2026, 1, 1)
    assert scoring.age_band(date(2015, 1, 1), today) == "11-12"
    assert scoring.age_band(date(2016, 6, 1), today) == "8-10"
    assert scoring.age_band(None, today) == "unknown"
    assert scoring.iq_band(65) == "<70"
    assert scoring.iq_band(90) == "85-99"
    assert scoring.iq_band(None) == "unknown"


def test_age_years():
    today = date(2026, 7, 18)
    assert scoring.age_years(date(2015, 1, 1), today) == 11
    assert scoring.age_years(date(2015, 12, 1), today) == 10  # birthday not yet reached
    assert scoring.age_years(None, today) is None


# --- trial-level export -------------------------------------------------------


def test_student_trial_records_indices_and_fields():
    evs = (
        answers("emotionrecognition", 2, 3, "easy", session="s1")  # 3 emotion trials
        + [ev("blocks", "place_block", {}, session="s2", offset=20) for _ in range(2)]
    )
    rows = scoring.student_trial_records(evs)
    assert len(rows) == 5

    emo = [r for r in rows if r.game_key == "emotionrecognition"]
    assert [r.trial_in_game for r in emo] == [1, 2, 3]
    assert [r.trial_in_session for r in emo] == [1, 2, 3]  # all in session s1
    assert [r.first_attempt_correct for r in emo] == [1, 1, 0]  # 2 of 3 correct
    assert all(r.skill == "emotion" and r.session_id == "s1" for r in emo)

    blocks = [r for r in rows if r.game_key == "blocks"]
    assert all(r.skill == "turntaking" for r in blocks)


def test_student_trial_records_ignores_retired_games():
    # garden is off the roster, so its events produce no export rows.
    evs = [ev("garden", "answer", {"correct": True, "firstAttempt": True, "visibleCount": 8})]
    assert scoring.student_trial_records(evs) == []


def test_trial_records_carry_process_and_condition_fields():
    evs = [
        ev(
            "emotionrecognition360",
            "answer",
            {
                "correct": True, "chance": 0.5, "latencyMs": 1800,
                "latencyFromPromptEndMs": 700, "hinted": True, "xrPresenting": True,
                "headYawTravelDeg": 55.5, "headYawRangeDeg": 42.0,
                "headReversals": 2, "headToTargetMs": 900,
            },
        )
    ]
    r = scoring.student_trial_records(evs)[0]
    assert r.xr_presenting == 1
    assert r.hinted == 1
    assert r.latency_from_prompt_end_ms == 700
    assert (r.head_yaw_travel_deg, r.head_reversals, r.head_to_target_ms) == (55.5, 2, 900)
    assert r.construct == "" and r.cue == "" and r.visible_count is None  # not this game


def test_trial_records_carry_the_gaze_confirmation_cost():
    # A gaze trial: the child took 3.4s to answer, but only 1.2s of that was
    # confirming a choice they had already made, across two dwell breaks. Without
    # these two the motor cost sits inside latency and inside the accuracy score.
    evs = [
        ev(
            "museum360",
            "answer",
            {
                "correct": True, "chance": 0.33, "latencyMs": 3400, "xrPresenting": True,
                "inputMethod": "dwell", "dwellProfile": "high-support",
                "dwellConfirmedBy": "child", "dwellArmToConfirmMs": 1200,
                "dwellConfirmBreaks": 2, "dwellDrainedMs": 340, "dwellArmCount": 1,
                "dwellArmedNoConfirm": False,
            },
        )
    ]
    r = scoring.student_trial_records(evs)[0]
    assert r.dwell_arm_to_confirm_ms == 1200
    assert r.dwell_confirm_breaks == 2
    # the setting is a condition on the trial: the dwell time is a floor on
    # response latency, so latency is not comparable without it
    assert r.dwell_profile == "high-support"
    assert r.dwell_confirmed_by == "child"


def test_trial_records_mark_a_trial_the_trainer_finished():
    # The child oriented to the right exhibit and could not close the dwell, so
    # the trainer released their choice from the remote. Accuracy stands — the
    # child picked it — but no confirm interval is recorded, because the one
    # that happened was an adult's reaction time.
    evs = [
        ev(
            "museum360",
            "answer",
            {
                "correct": True, "firstAttempt": True, "chance": 0.33,
                "xrPresenting": True, "inputMethod": "dwell",
                "dwellProfile": "high-support",
                "dwellConfirmedBy": "facilitator", "dwellConfirmBreaks": 6,
            },
        )
    ]
    r = scoring.student_trial_records(evs)[0]
    assert r.dwell_confirmed_by == "facilitator"
    assert r.dwell_arm_to_confirm_ms is None
    assert r.first_attempt_correct == 1
    assert r.dwell_confirm_breaks == 6


def test_trial_records_leave_confirmation_cost_blank_off_gaze():
    # controller trial: no dwell step happened, so a 0 would be a fabricated
    # "perfectly steady" reading rather than system-missing
    r = scoring.student_trial_records(
        [ev("museum360", "answer", {"correct": True, "chance": 0.33, "inputMethod": "controller"})]
    )[0]
    assert r.dwell_arm_to_confirm_ms is None
    assert r.dwell_confirm_breaks is None
    assert r.dwell_profile == ""
    assert r.dwell_confirmed_by == ""


def test_trial_records_map_cue_and_flat_condition():
    r = scoring.student_trial_records(
        [ev("emotionrecognition360", "answer", {"correct": True, "chance": 0.5, "xrPresenting": False})]
    )[0]
    assert r.xr_presenting == 0  # flat-screen condition recorded, not just absent
    m = scoring.student_trial_records(
        [ev("museum", "answer", {"correct": True, "firstAttempt": True, "visibleCount": 4, "cue": "hover"})]
    )[0]
    assert m.visible_count == 4 and m.cue == "hover"


# --- dose (exposure) summary --------------------------------------------------


def test_dose_summary_counts_minutes_span_and_gaps():
    d = scoring.dose_summary(
        [
            (datetime(2026, 1, 1, 10, 0), datetime(2026, 1, 1, 10, 20)),  # 20 min
            (datetime(2026, 1, 4, 10, 0), datetime(2026, 1, 4, 10, 10)),  # 10 min, +3 days
            (datetime(2026, 1, 8, 10, 0), None),  # unclosed, +4 days
        ]
    )
    assert d.n_sessions == 3
    assert d.total_minutes == 30.0  # unclosed session adds no minutes
    assert d.span_days == 7  # Jan 1 -> Jan 8
    assert d.median_gap_days == 4  # gaps [3, 4] -> median 4
    assert d.first_session == datetime(2026, 1, 1, 10, 0)


def test_dose_summary_empty():
    d = scoring.dose_summary([])
    assert d.n_sessions == 0
    assert d.total_minutes is None and d.span_days is None and d.median_gap_days is None


# --- raw export ---------------------------------------------------------------


def test_raw_payload_columns_unions_all_keys_unfiltered():
    evs = [
        ev("emotionrecognition", "answer", {"correct": True, "level": "easy", "latencyMs": 900}),
        ev("garden", "answer", {"correct": False, "visibleCount": 8}),  # retired game still included
        ev("rollback", "cue_ready", {"cue": "gesture", "partner": 2}),
        ev("blocks", "place_block", {}),  # empty payload contributes no keys
    ]
    cols = scoring.raw_payload_columns(evs)
    # sorted union across every event type and game, nothing dropped
    assert cols == ["correct", "cue", "latencyMs", "level", "partner", "visibleCount"]


# --- fixes made before data collection (2027-01) --------------------------------


def _rally(i, correct, first=True, offset=0, **extra):
    return ev("football360", "roll_return",
              {"correct": correct, "firstAttempt": first, "cue": "verbal", "rally": i, **extra}, offset=offset)


def _early(i, offset=0):
    return ev("football360", "premature_roll", {"cue": "verbal", "rally": i}, offset=offset)


def test_football_counts_a_rally_that_was_never_returned():
    # Four good returns, then three slips in the fifth rally. This used to be 100.
    evs = [_rally(i, True, offset=i) for i in range(4)] + [_early(4, offset=4 + i) for i in range(3)]
    g = scoring.score_game("football360", evs)
    assert (g.n_trials, g.score) == (5, 80.0)


def test_football_scores_a_child_who_only_made_errors():
    g = scoring.score_game("football360", [_early(0), _early(0, 1), _early(0, 2)])
    assert (g.n_trials, g.score, g.median_latency_ms) == (1, 0.0, None)


def test_football_counts_a_rally_once_when_it_is_returned_after_slips():
    evs = [_early(0), _rally(0, False, offset=1), _rally(0, True, first=False, offset=2, latencyMs=900)]
    g = scoring.score_game("football360", evs)
    assert (g.n_trials, g.score, g.median_latency_ms) == (1, 0.0, 900)


def test_football_keeps_the_same_rally_of_two_sessions_apart():
    a, b = _early(0), _rally(0, True, offset=5)
    b.session_id = "s2"
    assert scoring.score_game("football360", [a, b]).n_trials == 2


def test_football_cue_with_no_pass_is_not_a_trial():
    evs = [ev("football360", "cue_ready", {"cue": "verbal", "rally": 0})]
    assert scoring.score_game("football360", evs).n_trials == 0


def test_playroom_latency_is_reported_without_changing_the_waiting_score():
    evs = [
        ev("playroom360", "turn_start", {"expects": "place_block"}),
        ev("playroom360", "no_response", {"expects": "place_block"}, offset=1),
        ev("playroom360", "place_block", {"latencyMs": 30000}, offset=2),
        ev("playroom360", "hand_off", {"latencyMs": 2000}, offset=3),
        ev("playroom360", "impatient_tap", {"latencyMs": 5}, offset=4),
    ]
    g = scoring.score_game("playroom360", evs)
    assert (g.n_trials, g.median_latency_ms) == (3, 16000)
    assert g.score == pytest.approx(66.7)


def test_a_zero_is_a_score_and_not_a_blank():
    p = scoring.score_participant([_early(0), _early(0, 1)])
    assert p.composite == 0.0
    assert p.composite_delta == 0.0


def test_time_and_order_come_from_when_it_happened_not_when_it_arrived():
    # The first session was held on the device and uploaded after the second.
    first = answers("emotionrecognition", 0, 3)
    second = answers("emotionrecognition", 3, 3)
    for i, e in enumerate(first):
        e.session_id, e.occurred_at, e.created_at = "held", T0 - timedelta(days=1), T0 + timedelta(days=1)
    for e in second:
        e.session_id = "live"
    g = scoring.score_game("emotionrecognition", second + first)
    assert (g.baseline_score, g.latest_score) == (0.0, 100.0)


def test_step_number_settles_the_order_when_the_clock_cannot():
    share = ev("park360", "share", {"correct": True, "latencyMs": 500})
    timeout = ev("park360", "no_share", {"correct": False})
    share.step_index, timeout.step_index = 2, 1  # same timestamp, timeout first
    g = scoring.score_game("park360", [share, timeout])
    assert (g.n_trials, g.score) == (1, 0.0)
