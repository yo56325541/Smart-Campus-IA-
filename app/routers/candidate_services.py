"""Services candidat : créneaux et réservation d'entretien (SA-73), dépôt réel des pièces (SA-42),
pré-analyse des équivalences (SA-69), entretien de compétences et rapport (SA-77)."""
import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import competence, notifications, scheduling
from ..database import get_db
from ..deps import get_current_user, require_candidat, require_roles
from ..equivalence_analysis import analyze
from ..models import (Application, ApplicationStatusHistory, Document, DocumentType, DocumentVersion,
                      InterviewSlot, Notification, Program, Role, User)
from ..schemas import (CompetenceAnswerIn, CompetenceTurnOut, DocumentOut, DocumentVersionOut,
                       EquivalencePreAnalysisIn, EquivalencePreAnalysisOut, InterviewBookingIn, InterviewOut,
                       InterviewSlotBatchIn, InterviewSlotIn, InterviewSlotOut, NotificationOut,
                       StatusHistoryOut)
from ..storage import (INLINE_TYPES, SAFE_FILE_HEADERS, StorageError, UploadTooLarge, absolute_path,
                       is_within, read_upload, save_upload)
from .applications import can_access_application

logger = logging.getLogger("smartcampus.candidate_services")
router = APIRouter(tags=["Services candidat"])
require_interview_staff = require_roles(Role.admin, Role.responsable_entretien)


# ---------------------------------------------------------------------------
# SA-73 : créneaux d'entretien
# ---------------------------------------------------------------------------
@router.post("/interview-slots", response_model=list[InterviewSlotOut], status_code=status.HTTP_201_CREATED)
def create_interview_slots(body: InterviewSlotBatchIn, staff: User = Depends(require_interview_staff),
                           db: Session = Depends(get_db)):
    """Ouvre un ou plusieurs créneaux réservables par les candidats."""
    created = []
    for s in body.slots:
        slot = InterviewSlot(starts_at=s.starts_at, duration_minutes=s.duration_minutes,
                             interview_type=s.interview_type, location_or_link=s.location_or_link.strip(),
                             institution=s.institution.value if s.institution else None, created_by=staff.id)
        db.add(slot)
        created.append(slot)
    db.commit()
    for slot in created:
        db.refresh(slot)
    logger.info(f"AUDIT: {len(created)} créneau(x) d'entretien ouverts par '{staff.email}'")
    return created


@router.get("/interview-slots", response_model=list[InterviewSlotOut])
def list_interview_slots(institution: Optional[str] = Query(None, max_length=20),
                         include_booked: bool = Query(False), user: User = Depends(get_current_user),
                         db: Session = Depends(get_db)):
    """Candidat : créneaux libres à venir. Personnel : tous les créneaux (réservés compris si demandé)."""
    if user.role in (Role.admin, Role.responsable_entretien) and include_booked:
        return db.scalars(select(InterviewSlot).order_by(InterviewSlot.starts_at)).all()
    slots = scheduling.available_slots(db, institution)
    if user.role == Role.candidat:
        # Pas d'identifiant de candidature d'autrui dans la réponse
        return [InterviewSlotOut.model_validate(s).model_copy(update={"booked_application_id": None}) for s in slots]
    return slots


@router.delete("/interview-slots/{slot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_interview_slot(slot_id: uuid.UUID, staff: User = Depends(require_interview_staff),
                          db: Session = Depends(get_db)):
    slot = db.get(InterviewSlot, slot_id)
    if not slot:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Créneau introuvable")
    if slot.booked_application_id is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Créneau déjà réservé : annulez d'abord le rendez-vous")
    db.delete(slot)
    db.commit()


@router.post("/applications/{application_id}/interview/book", response_model=InterviewOut,
             status_code=status.HTTP_201_CREATED)
def book_interview(application_id: uuid.UUID, body: InterviewBookingIn, user: User = Depends(require_candidat),
                   db: Session = Depends(get_db)):
    """Le candidat réserve lui-même un créneau libre pour sa candidature soumise."""
    app_obj = db.get(Application, application_id)
    if not app_obj:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Candidature introuvable")
    try:
        interview = scheduling.book(db, user, app_obj, body.slot_id)
    except scheduling.BookingError as exc:
        db.rollback()
        raise HTTPException(exc.status_code, exc.message)
    logger.info(f"AUDIT: créneau réservé par '{user.email}' pour la candidature '{application_id}'")
    return interview


@router.post("/applications/{application_id}/interview/cancel", response_model=InterviewOut)
def cancel_interview(application_id: uuid.UUID, user: User = Depends(require_candidat), db: Session = Depends(get_db)):
    """Annulation par le candidat (au plus tard 24 h avant) : le créneau redevient libre."""
    app_obj = db.get(Application, application_id)
    if not app_obj:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Candidature introuvable")
    try:
        return scheduling.cancel(db, user, app_obj)
    except scheduling.BookingError as exc:
        db.rollback()
        raise HTTPException(exc.status_code, exc.message)


# ---------------------------------------------------------------------------
# SA-42 : dépôt réel des pièces de candidature
# ---------------------------------------------------------------------------
@router.post("/applications/{application_id}/documents/upload", response_model=DocumentOut,
             status_code=status.HTTP_201_CREATED)
async def upload_application_document(application_id: uuid.UUID, file: UploadFile = File(...),
                                      document_type: DocumentType = Form(DocumentType.autre),
                                      user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Dépose le fichier (PDF, image, DOCX…) : contrôlé, enregistré, et rattaché au dossier."""
    app_obj = db.get(Application, application_id)
    if not app_obj or not can_access_application(user, app_obj):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Candidature introuvable")
    try:
        data = await read_upload(file)
        stored = save_upload(data, file.filename or "piece", folder=f"applications/{application_id}")
    except UploadTooLarge as exc:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, str(exc))
    except StorageError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc))
    doc = Document(application_id=app_obj.id, user_id=app_obj.user_id, document_type=document_type,
                   filename=stored.filename, file_path=stored.path, mime_type=stored.mime_type,
                   file_size=stored.size, is_verified=False)
    db.add(doc)
    db.flush()
    db.add(DocumentVersion(document_id=doc.id, version_number=1, file_path=stored.path, file_size=stored.size,
                           change_summary="Dépôt initial"))
    db.commit()
    db.refresh(doc)
    logger.info(f"Fichier '{stored.filename}' ({stored.size} o, sha256 {stored.sha256[:12]}…) déposé pour '{application_id}'")
    return doc


@router.post("/documents/{document_id}/versions/upload", response_model=DocumentVersionOut,
             status_code=status.HTTP_201_CREATED)
async def upload_document_version(document_id: uuid.UUID, file: UploadFile = File(...),
                                  change_summary: str = Form("Nouvelle version", max_length=255),
                                  user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = db.get(Document, document_id)
    if not doc or (user.role != Role.admin and doc.user_id != user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document introuvable")
    try:
        data = await read_upload(file)
        stored = save_upload(data, file.filename or doc.filename, folder=f"applications/{doc.application_id}")
    except UploadTooLarge as exc:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, str(exc))
    except StorageError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc))
    doc.current_version += 1
    doc.file_path, doc.file_size, doc.mime_type = stored.path, stored.size, stored.mime_type
    doc.is_verified = False
    version = DocumentVersion(document_id=doc.id, version_number=doc.current_version, file_path=stored.path,
                              file_size=stored.size, change_summary=change_summary.strip())
    db.add(version)
    db.commit()
    db.refresh(version)
    return version


@router.get("/documents/{document_id}/file")
def download_document_file(document_id: uuid.UUID, user: User = Depends(get_current_user),
                           db: Session = Depends(get_db)):
    doc = db.get(Document, document_id)
    if not doc or not doc.file_path:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document introuvable")
    allowed = doc.user_id == user.id or user.role == Role.admin or (
        doc.application is not None and can_access_application(user, doc.application))
    # Seuls les fichiers réellement déposés dans le dossier de CETTE candidature sont servis : un chemin saisi à la
    # main (ancienne API JSON) ne peut pas désigner le fichier d'un autre candidat.
    if not allowed or doc.application_id is None or not is_within(doc.file_path, f"applications/{doc.application_id}"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document introuvable")
    try:
        path = absolute_path(doc.file_path)
    except StorageError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fichier introuvable")
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fichier introuvable (dépôt sans fichier)")
    return FileResponse(path, media_type=doc.mime_type, filename=doc.filename, headers=SAFE_FILE_HEADERS,
                        content_disposition_type="inline" if doc.mime_type in INLINE_TYPES else "attachment")


# ---------------------------------------------------------------------------
# SA-69 : pré-analyse des équivalences
# ---------------------------------------------------------------------------
@router.post("/equivalences/pre-analysis", response_model=EquivalencePreAnalysisOut)
def preview_equivalence(body: EquivalencePreAnalysisIn, user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    """Pré-analyse indicative avant le dépôt de la demande (rien n'est enregistré)."""
    prog = db.get(Program, body.target_program_id)
    if not prog or not prog.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Programme cible introuvable ou inactif")
    return analyze(prog, body.source_diploma, body.source_institution, body.source_country, body.requested_level)


# ---------------------------------------------------------------------------
# SA-77 : entretien de compétences et rapport
# ---------------------------------------------------------------------------
@router.post("/users/me/competence-assessment/start", response_model=CompetenceTurnOut)
def start_competence(user: User = Depends(require_candidat), db: Session = Depends(get_db)):
    message = competence.start(db, user)
    idx, total = competence.progress(competence.active(db, user).state or {})
    return CompetenceTurnOut(status="in_progress", message=message, question_index=idx, total_questions=total)


@router.post("/users/me/competence-assessment/answer", response_model=CompetenceTurnOut)
def answer_competence(body: CompetenceAnswerIn, user: User = Depends(require_candidat), db: Session = Depends(get_db)):
    if competence.active(db, user) is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Aucun entretien de compétences en cours")
    message = competence.answer(db, user, body.answer)
    current = competence.active(db, user)
    if current is None:
        last = competence.latest_report(db, user)
        return CompetenceTurnOut(status="completed" if last else "abandoned", message=message,
                                 report=last.report if last else None)
    idx, total = competence.progress(current.state or {})
    return CompetenceTurnOut(status="in_progress", message=message, question_index=idx, total_questions=total)


@router.get("/users/me/competence-assessment", response_model=CompetenceTurnOut)
def competence_progress(user: User = Depends(require_candidat), db: Session = Depends(get_db)):
    """Progression de l'entretien en cours (tâche 17) : question posée, numéro et total."""
    current = competence.active(db, user)
    if current is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucun entretien de compétences en cours")
    idx, total = competence.progress(current.state or {})
    return CompetenceTurnOut(status="in_progress", message=competence.start(db, user), question_index=idx,
                             total_questions=total)


@router.get("/users/me/competence-report", response_model=CompetenceTurnOut)
def get_competence_report(user: User = Depends(require_candidat), db: Session = Depends(get_db)):
    last = competence.latest_report(db, user)
    if last is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucun rapport de compétences : passe d'abord l'entretien")
    return CompetenceTurnOut(status="completed", message=competence.report_markdown(last.report), report=last.report)


# ---------------------------------------------------------------------------
# SA-68 : confirmations, rappels et historique du dossier
# ---------------------------------------------------------------------------
@router.get("/users/me/notifications", response_model=list[NotificationOut])
def my_notifications(user: User = Depends(require_candidat), db: Session = Depends(get_db)):
    """Messages reçus par le candidat (confirmation, rappel, annulation d'entretien, statut du dossier)."""
    notifications.dispatch_due(db)
    return db.scalars(select(Notification).where(Notification.user_id == user.id,
                                                 Notification.status.in_(("envoye", "echec")))
                      .order_by(Notification.created_at.desc()).limit(100)).all()


@router.get("/applications/{application_id}/history", response_model=list[StatusHistoryOut])
def application_history(application_id: uuid.UUID, user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    """Historique des changements de statut de la candidature (candidat propriétaire ou personnel autorisé)."""
    app_obj = db.get(Application, application_id)
    if not app_obj or not can_access_application(user, app_obj):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Candidature introuvable")
    return db.scalars(select(ApplicationStatusHistory).where(ApplicationStatusHistory.application_id == app_obj.id)
                      .order_by(ApplicationStatusHistory.created_at)).all()


@router.get("/admin/notifications", response_model=list[NotificationOut])
def notification_log(status_filter: Optional[str] = Query(None, alias="status", max_length=20),
                     limit: int = Query(100, ge=1, le=500), staff: User = Depends(require_interview_staff),
                     db: Session = Depends(get_db)):
    """Journal d'envoi (US-034) : tous les messages, y compris les rappels programmés."""
    stmt = select(Notification).order_by(Notification.created_at.desc()).limit(limit)
    if status_filter:
        stmt = stmt.where(Notification.status == status_filter)
    return db.scalars(stmt).all()


@router.post("/admin/notifications/dispatch")
def dispatch_notifications(admin: User = Depends(require_roles(Role.admin)), db: Session = Depends(get_db)):
    """Envoie maintenant les rappels arrivés à échéance (aussi fait automatiquement en arrière-plan)."""
    return {"sent": notifications.dispatch_due(db)}
