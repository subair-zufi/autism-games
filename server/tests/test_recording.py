"""What the server keeps of a session: timing, retries, quits and removals.

Requires PostgreSQL via TEST_DATABASE_URL (see test_flow.py).
"""
import csv
import io
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from tests.test_session_experience import client, participant, pytestmark, trainer  # noqa: F401


@pytest.fixture
def child(participant):  # noqa: F811
    return participant


def _iso(minutes_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat()


def _export(client, name):  # noqa: F811
    token = client.post(
        "/api/admin/login", json={"email": "admin@example.com", "password": "admin-pass-123"}
    ).json()["access_token"]
    text = client.get(
        f"/api/admin/export/{name}.csv", headers={"Authorization": f"Bearer {token}"}
    ).text
    return list(csv.DictReader(io.StringIO(text)))


def _start(client, h, student_id, minutes_ago, game="park360"):  # noqa: F811
    sid = str(uuid.uuid4())
    r = client.post(
        "/api/sessions",
        headers=h,
        json={"id": sid, "game_key": game, "student_id": student_id,
              "started_at": _iso(minutes_ago), "sent_at": _iso(0)},
    )
    assert r.status_code in (200, 201), r.text
    return sid


def _step(client, h, student_id, sid, kind, minutes_ago, **extra):  # noqa: F811
    body = {"id": str(uuid.uuid4()), "game_key": "park360", "event_type": kind, "student_id": student_id,
            "session_id": sid, "payload": {}, "client_timestamp": _iso(minutes_ago), "sent_at": _iso(0), **extra}
    r = client.post("/api/events", headers=h, json=body)
    assert r.status_code == 201, r.text
    return body


def _session_row(client, sid):  # noqa: F811
    return next(r for r in _export(client, "sessions") if r["session_id"] == sid)


def test_a_session_uploaded_late_keeps_its_real_minutes(client, child):  # noqa: F811
    h, student_id = child
    sid = _start(client, h, student_id, 60)
    _step(client, h, student_id, sid, "game_over", 48)
    client.post(f"/api/sessions/{sid}/end", headers=h,
                json={"final_score": 9, "ended_at": _iso(48), "sent_at": _iso(0)})
    row = _session_row(client, sid)
    assert abs(int(row["duration_s"]) - 12 * 60) <= 2
    assert (row["outcome"], row["end_source"]) == ("completed", "recorded")


def test_a_session_that_never_closed_still_counts_its_minutes(client, child):  # noqa: F811
    h, student_id = child
    sid = _start(client, h, student_id, 30)
    _step(client, h, student_id, sid, "share", 20)
    row = _session_row(client, sid)
    assert abs(int(row["duration_s"]) - 10 * 60) <= 2
    assert (row["outcome"], row["end_source"], row["ended_at"]) == ("open", "last_event", "")
    dose = [r for r in _export(client, "dose") if r["game_key"] == "park360" and float(r["total_minutes"]) == 10.0]
    assert dose


def test_a_quit_session_is_marked(client, child):  # noqa: F811
    h, student_id = child
    sid = _start(client, h, student_id, 5)
    _step(client, h, student_id, sid, "game_quit", 2)
    assert _session_row(client, sid)["outcome"] == "quit"


def test_a_step_sent_twice_is_stored_once(client, child):  # noqa: F811
    h, student_id = child
    sid = _start(client, h, student_id, 5)
    body = _step(client, h, student_id, sid, "share", 4)
    assert client.post("/api/events", headers=h, json=body).status_code == 201
    batch = client.post("/api/events/batch", headers=h, json={"events": [body, body]})
    assert batch.status_code in (200, 201), batch.text
    assert _session_row(client, sid)["n_events"] == "1"


def test_a_login_can_be_renewed(client, child):  # noqa: F811
    h, _ = child
    fresh = client.post("/api/auth/refresh", headers=h)
    assert fresh.status_code == 200
    renewed = {"Authorization": f"Bearer {fresh.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=renewed).status_code == 200
    assert client.post("/api/auth/refresh").status_code in (401, 403)


def test_removing_a_child_with_data_archives_them(client, child):  # noqa: F811
    h, student_id = child
    sid = _start(client, h, student_id, 5)
    _step(client, h, student_id, sid, "share", 4)
    client.post("/api/session-experience", headers=h,
                json={"student_id": student_id, "visit_date": "2027-01-05", "child_fun": 4})

    assert client.delete(f"/api/students/{student_id}", headers=h).status_code == 204
    assert student_id not in [s["id"] for s in client.get("/api/students", headers=h).json()]

    assert _session_row(client, sid)["student_id"] == student_id
    assert any(r["student_id"] == student_id for r in _export(client, "session_ux"))
    back = client.patch(f"/api/students/{student_id}", json={"is_active": True}, headers=h)
    assert back.status_code == 200
    assert student_id in [s["id"] for s in client.get("/api/students", headers=h).json()]


def _ux(client, h, student_id, **answers):  # noqa: F811
    r = client.post("/api/session-experience", headers=h,
                    json={"student_id": student_id, "visit_date": "2027-01-06", **answers})
    assert r.status_code in (200, 201), r.text
    return r.json()


def test_a_second_form_the_same_day_does_not_replace_the_first(client, child):  # noqa: F811
    h, student_id = child
    a, b = str(uuid.uuid4()), str(uuid.uuid4())
    _ux(client, h, student_id, id=a, child_fun=5, went_well="morning")
    second = _ux(client, h, student_id, id=b, child_fun=1, went_well="afternoon")
    assert second["session_ordinal"] == 2
    # correcting the morning's leaves the afternoon's alone, and keeps its number
    assert _ux(client, h, student_id, id=a, child_fun=4)["session_ordinal"] == 1
    rows = [r for r in _export(client, "session_ux") if r["student_id"] == student_id]
    assert sorted((r["session_ordinal"], r["child_fun"]) for r in rows) == [("1", "4"), ("2", "1")]


def test_moving_a_record_to_a_day_that_has_one_keeps_both(client, child):  # noqa: F811
    h, student_id = child
    a, b = str(uuid.uuid4()), str(uuid.uuid4())
    _ux(client, h, student_id, id=a)
    _ux(client, h, student_id, id=b, visit_date="2027-01-07")
    moved = _ux(client, h, student_id, id=b)
    assert (moved["visit_date"], moved["session_ordinal"]) == ("2027-01-06", 2)


def test_a_nameless_second_rating_does_not_land_on_the_trainers(client, child):  # noqa: F811
    h, student_id = child
    mine = _ux(client, h, student_id, id=str(uuid.uuid4()), rated_comfort=5)
    other = _ux(client, h, student_id, id=str(uuid.uuid4()), rated_comfort=3,
                is_second_rating=True, rater_id=" ")
    assert other["id"] != mine["id"]
    assert (other["session_ordinal"], bool(other["rater_id"])) == (1, True)


def test_a_record_id_cannot_be_reused_for_another_child(client, child, trainer):  # noqa: F811
    h, student_id = child
    rid = _ux(client, h, student_id, id=str(uuid.uuid4()))["id"]
    r = client.post("/api/session-experience", headers=h,
                    json={"id": rid, "student_id": trainer[1], "visit_date": "2027-01-06"})
    assert r.status_code == 404
