"""Créneaux d'entretien et réservation par le candidat (SA-73)."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import notifications
from .models import (Application, ApplicationStatus, InterviewAppointment, InterviewSlot, InterviewStatus, User)

BOOKABLE_STATUSES = (ApplicationStatus.submitted, ApplicationStatus.under_review)
CANCEL_NOTICE = timedelta(hours=24)


class BookingError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def available_slots(db: Session, institution: Optional[str] = None) -> List[InterviewSlot]:
    stmt = (select(InterviewSlot).where(InterviewSlot.booked_application_id.is_(None),
                                        InterviewSlot.starts_at > _now())
            .order_by(InterviewSlot.starts_at))
    slots = db.scalars(stmt).all()
    if institution:
        slots = [s for s in slots if not s.institution or s.institution.upper() == institution.upper()]
    return slots


def book(db: Session, user: User, app_obj: Application, slot_id: uuid.UUID) -> InterviewAppointment:
    if app_obj.user_id != user.id:
        raise BookingError(404, "Candidature introuvable")
    if app_obj.status not in BOOKABLE_STATUSES:
        raise BookingError(409, "Soumettez d'abord votre candidature : la réservation est ouverte aux dossiers "
                                "soumis ou en cours d'examen.")
    stmt = select(InterviewSlot).where(InterviewSlot.id == slot_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    slot = db.scalar(stmt)
    if slot is None:
        raise BookingError(404, "Créneau introuvable")
    if slot.booked_application_id is not None:
        raise BookingError(409, "Ce créneau vient d'être réservé : choisissez-en un autre.")
    if _aware(slot.starts_at) <= _now():
        raise BookingError(409, "Ce créneau est passé.")
    inst = app_obj.program.institution.value if app_obj.program is not None else None
    if slot.institution and inst and slot.institution.upper() != inst:
        raise BookingError(409, f"Ce créneau est réservé aux candidatures {slot.institution}.")
    existing = db.scalar(select(InterviewAppointment).where(InterviewAppointment.application_id == app_obj.id))
    if existing is not None and existing.status != InterviewStatus.annule:
        raise BookingError(409, "Un entretien est déjà programmé pour cette candidature.")
    interview = existing or InterviewAppointment(application_id=app_obj.id)
    interview.scheduled_at = slot.starts_at
    interview.duration_minutes = slot.duration_minutes
    interview.interview_type = slot.interview_type
    interview.location_or_link = slot.location_or_link
    interview.status = InterviewStatus.programme
    interview.interviewer_id = slot.created_by
    interview.notes = "Créneau réservé par le candidat."
    if existing is None:
        db.add(interview)
    slot.booked_application_id = app_obj.id
    slot.booked_at = _now()
    notifications.interview_booked(db, app_obj, interview)  # SA-68 : confirmation + rappel
    db.commit()
    db.refresh(interview)
    return interview


def cancel(db: Session, user: User, app_obj: Application) -> InterviewAppointment:
    if app_obj.user_id != user.id:
        raise BookingError(404, "Candidature introuvable")
    interview = db.scalar(select(InterviewAppointment).where(InterviewAppointment.application_id == app_obj.id))
    if interview is None or interview.status == InterviewStatus.annule:
        raise BookingError(404, "Aucun entretien à annuler")
    if _aware(interview.scheduled_at) - _now() < CANCEL_NOTICE:
        raise BookingError(409, "Annulation impossible moins de 24 h avant l'entretien : contactez l'administration.")
    slot = db.scalar(select(InterviewSlot).where(InterviewSlot.booked_application_id == app_obj.id))
    if slot is not None:
        slot.booked_application_id = None
        slot.booked_at = None
    interview.status = InterviewStatus.annule
    notifications.interview_cancelled(db, app_obj, interview)  # SA-68
    db.commit()
    db.refresh(interview)
    return interview
