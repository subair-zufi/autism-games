"""When a step happened, from a device whose clock may be wrong (app/clock.py)."""
from datetime import datetime, timedelta, timezone

from app.clock import server_time_of

NOW = datetime(2027, 1, 4, 10, 0, tzinfo=timezone.utc)


def at(minutes: float) -> datetime:
    return NOW + timedelta(minutes=minutes)


def test_a_good_clock_is_believed_even_when_the_upload_was_late():
    assert server_time_of(at(-40), at(0), now=NOW) == at(-40)


def test_network_time_does_not_reorder_steps():
    # The first step took 20 s to upload, the second was instant.
    first = server_time_of(at(-1), at(-20 / 60), now=NOW)
    second = server_time_of(at(-0.9), at(0), now=NOW)
    assert first < second


def test_a_wrong_clock_is_corrected_by_how_long_ago_it_was():
    for wrong_by in (timedelta(days=-400), timedelta(hours=5.5)):
        assert server_time_of(at(-40) + wrong_by, at(0) + wrong_by, now=NOW) == at(-40)


def test_never_in_the_future():
    assert server_time_of(at(1), at(1), now=NOW) == NOW
    assert server_time_of(at(90), None, now=NOW) == NOW


def test_missing_and_naive_stamps():
    assert server_time_of(None, at(0), now=NOW) is None
    assert server_time_of(at(-5).replace(tzinfo=None), None, now=NOW) == at(-5)
