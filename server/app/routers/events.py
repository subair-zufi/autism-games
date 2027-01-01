"""Analytics event recording. Every step is stored — but only for logged-in players."""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..clock import server_time_of
from ..database import get_db
from ..deps import get_current_user
from ..models import GameEvent, GameSession, User
from ..schemas import (
    EventBatchCreate,
    EventCreate,
    EventPublic,
    SessionEndRequest,
    SessionPublic,
    SessionStartRequest,
)
from .students import resolve_owned_student

router = APIRouter(prefix="/api", tags=["events"])


def _existing_event(db: Session, user: User, event_id: uuid.UUID | None) -> GameEvent | None:
    """The event already stored under a client-minted id, if this is a re-send."""
    if event_id is None:
        return None
    event = db.get(GameEvent, event_id)
    if event is not None and event.user_id != user.id:
        # Reported as absent, as for sessions: ids must not be probeable.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    return event


def _persist_event(db: Session, user: User, data: EventCreate) -> GameEvent:
    existing = _existing_event(db, user, data.id)
    if existing is not None:
        return existing
    if data.session_id is not None:
        session = db.get(GameSession, data.session_id)
        if session is None or session.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Session not found."
            )
    if data.student_id is not None:
        # Ensure the student belongs to this mentor (raises 404 otherwise).
        resolve_owned_student(db, user, data.student_id)
    event = GameEvent(
        user_id=user.id,
        student_id=data.student_id,
        session_id=data.session_id,
        game_key=data.game_key,
        event_type=data.event_type,
        step_index=data.step_index,
        score=data.score,
        payload=data.payload,
        client_timestamp=data.client_timestamp,
        occurred_at=server_time_of(data.client_timestamp, data.sent_at),
    )
    if data.id is not None:
        event.id = data.id
    db.add(event)
    return event


@router.post("/sessions", response_model=SessionPublic, status_code=status.HTTP_201_CREATED)
def start_session(
    data: SessionStartRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SessionPublic:
    """Open a play session so a run of steps can be grouped together (optional).

    Idempotent when the client supplies ``id``: replaying a session that was
    queued on a device with no network returns the existing row instead of
    failing, so the retry that follows a lost reply cannot strand the steps
    recorded under that id.
    """
    if data.student_id is not None:
        resolve_owned_student(db, user, data.student_id)

    if data.id is not None:
        existing = db.get(GameSession, data.id)
        if existing is not None:
            # Someone else's id is reported as absent rather than taken: a
            # client must not be able to probe for sessions it cannot see.
            if existing.user_id != user.id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Session not found."
                )
            return SessionPublic.model_validate(existing)

    session = GameSession(user_id=user.id, student_id=data.student_id, game_key=data.game_key)
    # Only set it when the client sent one, so the column default still applies
    # for every caller that does not (rather than relying on how the ORM treats
    # an explicit None).
    if data.id is not None:
        session.id = data.id
    started_at = server_time_of(data.started_at, data.sent_at)
    if started_at is not None:
        session.started_at = started_at
    db.add(session)
    db.commit()
    db.refresh(session)
    return SessionPublic.model_validate(session)


@router.post("/sessions/{session_id}/end", response_model=SessionPublic)
def end_session(
    session_id: str,
    data: SessionEndRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SessionPublic:
    session = db.get(GameSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    # When play stopped, not when the news arrived.
    session.ended_at = server_time_of(data.ended_at, data.sent_at) or datetime.now(timezone.utc)
    if data.final_score is not None:
        session.final_score = data.final_score
    db.commit()
    db.refresh(session)
    return SessionPublic.model_validate(session)


@router.post("/events", response_model=EventPublic, status_code=status.HTTP_201_CREATED)
def record_event(
    data: EventCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> EventPublic:
    """Record a single game step. Requires a valid player token."""
    event = _persist_event(db, user, data)
    try:
        db.commit()
    except IntegrityError:
        # The same step twice at the same moment: the other copy got in first.
        db.rollback()
        event = _existing_event(db, user, data.id)
        if event is None:
            raise
    db.refresh(event)
    return EventPublic.model_validate(event)


@router.post("/events/batch", status_code=status.HTTP_201_CREATED)
def record_events_batch(
    data: EventBatchCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, int]:
    """Record many steps at once (useful for buffered/offline play)."""
    seen: set[uuid.UUID] = set()
    for item in data.events:
        if item.id is not None:
            if item.id in seen:
                continue
            seen.add(item.id)
        _persist_event(db, user, item)
    db.commit()
    return {"recorded": len(data.events)}
