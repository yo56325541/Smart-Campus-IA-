"""Confirmations, rappels et suivi du dossier (SA-68).

D'après le backlog (US-026, US-032, US-034) : le candidat reçoit une confirmation et un rappel de son entretien
(date/heure dans le fuseau affiché, modalité, lieu ou lien, consigne), chaque envoi est journalisé, le rappel est
configurable, et chaque changement de statut de sa candidature est historisé.

Canal « demo » (par défaut) : le message est enregistré dans la table notifications et visible dans l'espace du
candidat ; aucun e-mail réel n'est envoyé (pas de serveur SMTP configuré dans le projet).
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .config import settings
from .models import (Application, ApplicationStatusHistory, InterviewAppointment, Notification, User)

logger = logging.getLogger("smartcampus.notifications")

_MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
           "novembre", "décembre"]
_DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
STATUS_LABELS = {"draft": "brouillon", "submitted": "soumise", "under_review": "en cours d'examen",
                 "accepted": "acceptée", "rejected": "refusée"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def display_tz() -> tzinfo:
    """Fuseau d'affichage ; la Tunisie est à UTC+1 sans heure d'été si la base tz est absente (image slim)."""
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(settings.display_timezone)
    except Exception:
        return timezone(timedelta(hours=1), "UTC+1")


def format_local(dt: datetime) -> str:
    dt = (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(display_tz())
    zone = "heure de Tunis" if settings.display_timezone == "Africa/Tunis" else settings.display_timezone
    return f"{_DAYS[dt.weekday()]} {dt.day} {_MONTHS[dt.month - 1]} {dt.year} à {dt:%H:%M} ({zone})"


# ---------------------------------------------------------------------------
# Historique des statuts (US-026)
# ---------------------------------------------------------------------------
def record_status(db: Session, app_obj: Application, old: Optional[str], new: str, by: Optional[User],
                  comment: str = "", notify: bool = True) -> None:
    db.add(ApplicationStatusHistory(application_id=app_obj.id, old_status=old, new_status=new,
                                    changed_by=by.id if by else None, comment=comment[:2000]))
    if notify and old is not None and old != new and by is not None and by.id != app_obj.user_id:
        name = app_obj.program.name if app_obj.program else "votre formation"
        _queue(db, app_obj.user_id, app_obj.id, "statut",
               f"Votre candidature est {STATUS_LABELS.get(new, new)}",
               f"Le statut de votre candidature ({name}) est passé de « {STATUS_LABELS.get(old, old)} » à "
               f"« {STATUS_LABELS.get(new, new)} »." + (f"\n\nCommentaire : {comment}" if comment else ""),
               send_now=True)


# ---------------------------------------------------------------------------
# Confirmation / rappel / annulation d'entretien (US-034)
# ---------------------------------------------------------------------------
def _details(interview: InterviewAppointment) -> str:
    mode = "en ligne" if interview.interview_type.value == "en_ligne" else "sur place"
    lines = [f"Date : {format_local(interview.scheduled_at)}", f"Durée : {interview.duration_minutes} minutes",
             f"Modalité : {mode}"]
    if interview.location_or_link:
        lines.append(f"{'Lien' if mode == 'en ligne' else 'Lieu'} : {interview.location_or_link}")
    lines.append("Consigne : munissez-vous d'une pièce d'identité et présentez-vous (ou connectez-vous) "
                 "5 minutes avant l'heure prévue.")
    return "\n".join(lines)


def _queue(db: Session, user_id, application_id, kind: str, subject: str, body: str,
           scheduled_for: Optional[datetime] = None, send_now: bool = False) -> Notification:
    user = db.get(User, user_id)
    n = Notification(user_id=user_id, application_id=application_id, kind=kind,
                     channel=settings.notification_channel, recipient=user.email if user else "",
                     subject=subject[:255], body=body, scheduled_for=scheduled_for or _now(), status="en_attente")
    db.add(n)
    if send_now:
        _deliver(n)
    return n


def _deliver(n: Notification) -> None:
    """Canal démonstration : le message est considéré envoyé dès qu'il est journalisé."""
    if n.channel != "demo":
        n.status, n.error = "echec", f"Canal « {n.channel} » non configuré (aucun serveur d'envoi)."
        return
    n.status, n.sent_at = "envoye", _now()
    logger.info(f"NOTIFICATION [{n.kind}] → {n.recipient} : {n.subject}")


def interview_booked(db: Session, app_obj: Application, interview: InterviewAppointment) -> None:
    """Confirmation immédiate + rappel programmé N heures avant (le rappel précédent éventuel est annulé)."""
    cancel_pending_reminders(db, app_obj.id)
    name = app_obj.program.name if app_obj.program else "votre formation"
    details = _details(interview)
    _queue(db, app_obj.user_id, app_obj.id, "confirmation_rdv", f"Confirmation de votre entretien — {name}",
           f"Votre entretien d'admission est confirmé.\n\n{details}", send_now=True)
    starts = interview.scheduled_at if interview.scheduled_at.tzinfo else \
        interview.scheduled_at.replace(tzinfo=timezone.utc)
    remind_at = starts - timedelta(hours=settings.interview_reminder_hours)
    if remind_at > _now():
        _queue(db, app_obj.user_id, app_obj.id, "rappel_rdv", f"Rappel : votre entretien — {name}",
               f"Rappel : votre entretien d'admission a lieu dans {settings.interview_reminder_hours} h.\n\n{details}",
               scheduled_for=remind_at)


def interview_cancelled(db: Session, app_obj: Application, interview: InterviewAppointment) -> None:
    cancel_pending_reminders(db, app_obj.id)
    name = app_obj.program.name if app_obj.program else "votre formation"
    _queue(db, app_obj.user_id, app_obj.id, "annulation_rdv", f"Annulation de votre entretien — {name}",
           f"Votre entretien du {format_local(interview.scheduled_at)} est annulé. Vous pouvez réserver un "
           f"autre créneau depuis la page de votre candidature.", send_now=True)


def cancel_pending_reminders(db: Session, application_id) -> None:
    db.execute(update(Notification).where(Notification.application_id == application_id,
                                          Notification.kind == "rappel_rdv",
                                          Notification.status == "en_attente").values(status="annule"))


def dispatch_due(db: Session) -> int:
    """Envoie les rappels arrivés à échéance."""
    stmt = select(Notification).where(Notification.status == "en_attente", Notification.scheduled_for <= _now())
    if db.get_bind().dialect.name == "postgresql":
        stmt = stmt.with_for_update(skip_locked=True)  # plusieurs workers : chaque rappel n'est envoyé qu'une fois
    due = db.scalars(stmt).all()
    for n in due:
        _deliver(n)
    if due:
        db.commit()
    return len(due)


# ---------------------------------------------------------------------------
# Envoi périodique des rappels
# ---------------------------------------------------------------------------
_stop = threading.Event()


def start_dispatcher() -> Optional[threading.Thread]:
    if settings.notification_dispatch_seconds <= 0:
        return None
    from .database import SessionLocal

    def loop():
        while not _stop.wait(settings.notification_dispatch_seconds):
            try:
                with SessionLocal() as db:
                    dispatch_due(db)
            except Exception as exc:
                logger.error(f"Envoi des rappels impossible : {exc}")

    _stop.clear()
    t = threading.Thread(target=loop, name="notifications", daemon=True)
    t.start()
    return t


def stop_dispatcher() -> None:
    _stop.set()
