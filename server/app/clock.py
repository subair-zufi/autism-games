"""Working out when something happened on a device whose clock we cannot trust."""
from datetime import datetime, timedelta, timezone

#: A device whose clock is within this of ours is believed outright. Correcting it
#: would only add the time the request spent on the network, which differs from one
#: step to the next and could put two quick steps in the wrong order.
CLOCK_TOLERANCE = timedelta(minutes=2)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def server_time_of(
    stamp: datetime | None, sent_at: datetime | None, now: datetime | None = None
) -> datetime | None:
    """The moment ``stamp`` refers to, on this server's clock.

    A record can sit on the device until the Wi-Fi returns, so its arrival is not
    when it happened; and a headset's clock can be wrong, so its own stamp is not
    always either. But the device also says what its clock read when it sent the
    record. If that agrees with ours the stamp is good as it stands; if not, the
    gap between the two stamps is still how long ago it happened, however wrong
    the clock is.

    Without ``sent_at`` (an app build that predates it) the stamp is taken as it
    is. Never returns a time in the future.
    """
    if stamp is None:
        return None
    now = now or datetime.now(timezone.utc)
    stamp = _aware(stamp)
    if sent_at is not None and abs(now - _aware(sent_at)) > CLOCK_TOLERANCE:
        stamp = now - (_aware(sent_at) - stamp)
    return min(stamp, now)
