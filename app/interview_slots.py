"""Interview slot validation and candidate booking operations."""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import (
    Application,
    ApplicationStatus,
    InterviewAppointment,
    InterviewSlot,
    InterviewStatus,
    User,
)


class InterviewBookingError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def overlaps(
    start_a: datetime,
    duration_a: int,
    start_b: datetime,
    duration_b: int,
) -> bool:
    start_a = as_utc(start_a)
    start_b = as_utc(start_b)
    return (
        start_a < start_b + timedelta(minutes=duration_b)
        and start_b < start_a + timedelta(minutes=duration_a)
    )


def interviewer_has_conflict(
    db: Session,
    interviewer_id: uuid.UUID,
    scheduled_at: datetime,
    duration_minutes: int,
    exclude_slot_id: uuid.UUID | None = None,
    exclude_appointment_id: uuid.UUID | None = None,
) -> bool:
    scheduled_at = as_utc(scheduled_at)
    window_start = scheduled_at - timedelta(minutes=180)
    window_end = scheduled_at + timedelta(minutes=duration_minutes)

    slots_stmt = select(InterviewSlot).where(
        InterviewSlot.interviewer_id == interviewer_id,
        InterviewSlot.is_active.is_(True),
        InterviewSlot.scheduled_at >= window_start,
        InterviewSlot.scheduled_at < window_end,
    )
    if exclude_slot_id:
        slots_stmt = slots_stmt.where(InterviewSlot.id != exclude_slot_id)
    for slot in db.scalars(slots_stmt).all():
        if overlaps(scheduled_at, duration_minutes, slot.scheduled_at, slot.duration_minutes):
            return True

    appointment_stmt = select(InterviewAppointment).where(
            InterviewAppointment.interviewer_id == interviewer_id,
            InterviewAppointment.status != InterviewStatus.annule,
            InterviewAppointment.scheduled_at >= window_start,
            InterviewAppointment.scheduled_at < window_end,
        )
    if exclude_appointment_id:
        appointment_stmt = appointment_stmt.where(
            InterviewAppointment.id != exclude_appointment_id
        )
    appointments = db.scalars(appointment_stmt).all()
    return any(
        overlaps(
            scheduled_at,
            duration_minutes,
            appointment.scheduled_at,
            appointment.duration_minutes,
        )
        for appointment in appointments
    )


def reserve_interview_slot(
    db: Session,
    user: User,
    application: Application,
    slot_id: uuid.UUID,
) -> InterviewAppointment:
    if application.user_id != user.id:
        raise InterviewBookingError(404, "Candidature introuvable")

    if application.status not in (
        ApplicationStatus.submitted,
        ApplicationStatus.under_review,
    ):
        raise InterviewBookingError(
            409,
            "La candidature doit être soumise avant la réservation d'un entretien",
        )

    slot = db.scalar(
        select(InterviewSlot)
        .where(InterviewSlot.id == slot_id)
        .with_for_update()
    )
    if (
        not slot
        or not slot.is_active
        or slot.booked_application_id is not None
        or as_utc(slot.scheduled_at) <= datetime.now(timezone.utc)
    ):
        raise InterviewBookingError(409, "Ce créneau n'est plus disponible")

    if interviewer_has_conflict(
        db,
        slot.interviewer_id,
        slot.scheduled_at,
        slot.duration_minutes,
        exclude_slot_id=slot.id,
    ):
        raise InterviewBookingError(
            409,
            "Le créneau entre en conflit avec un autre rendez-vous",
        )

    existing = db.scalar(
        select(InterviewAppointment).where(
            InterviewAppointment.application_id == application.id
        )
    )
    if existing and existing.status != InterviewStatus.annule:
        raise InterviewBookingError(
            409,
            "Un entretien actif existe déjà pour cette candidature",
        )

    slot.booked_application_id = application.id
    if existing:
        existing.slot_id = slot.id
        existing.scheduled_at = slot.scheduled_at
        existing.duration_minutes = slot.duration_minutes
        existing.interview_type = slot.interview_type
        existing.location_or_link = slot.location_or_link
        existing.status = InterviewStatus.confirme
        existing.interviewer_id = slot.interviewer_id
        interview = existing
    else:
        interview = InterviewAppointment(
            application_id=application.id,
            slot_id=slot.id,
            scheduled_at=slot.scheduled_at,
            duration_minutes=slot.duration_minutes,
            interview_type=slot.interview_type,
            location_or_link=slot.location_or_link,
            status=InterviewStatus.confirme,
            interviewer_id=slot.interviewer_id,
        )
        db.add(interview)

    try:
        db.commit()
        db.refresh(interview)
    except IntegrityError as exc:
        db.rollback()
        raise InterviewBookingError(
            409,
            "Ce créneau ou cette candidature vient d'être réservé par un autre utilisateur",
        ) from exc

    return interview
