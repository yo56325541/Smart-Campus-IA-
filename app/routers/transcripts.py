"""Tâches 10, 11 et 12 : relevés de notes (lecture, correction par le candidat), comparaison matière par matière
avec la formation visée, rapport rattaché à la demande d'équivalence (à examiner, validé, refusé).

- POST /documents/{id}/transcript        lit les matières d'un relevé déposé (candidat propriétaire ou personnel)
- GET  /documents/{id}/transcript        dernière lecture de ce relevé
- GET  /transcripts/{id}                 une lecture
- PUT  /transcripts/{id}/subjects        correction par le candidat (liste complète, validée par Pydantic)
- POST /equivalences/{id}/subject-analysis   comparaison matière par matière, rapport joint à la demande
La décision reste celle d'un responsable (PATCH /equivalences/{id}/review) ; le candidat en est notifié.
"""
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import subject_matching, transcripts
from ..database import get_db
from ..deps import get_current_user
from ..models import (Document, DocumentType, EquivalenceRequest, EquivalenceStatus, Role, TranscriptExtraction,
                      User)
from ..schemas import EquivalenceOut, SubjectAnalysisIn, TranscriptCorrectionIn, TranscriptOut
from ..storage import StorageError, absolute_path, is_within
from .applications import can_access_application, can_review_equivalence

logger = logging.getLogger("smartcampus.transcripts")
router = APIRouter(tags=["Relevés et équivalences matière par matière"])


def _document_for(user: User, document_id: uuid.UUID, db: Session) -> Document:
    doc = db.get(Document, document_id)
    allowed = doc is not None and (doc.user_id == user.id or user.role == Role.admin or (
        doc.application is not None and can_access_application(user, doc.application)))
    if not allowed:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document introuvable")
    return doc


def _transcript_for(user: User, transcript_id: uuid.UUID, db: Session) -> TranscriptExtraction:
    tr = db.get(TranscriptExtraction, transcript_id)
    if tr is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Relevé introuvable")
    _document_for(user, tr.document_id, db)   # mêmes droits que sur le document
    return tr


@router.post("/documents/{document_id}/transcript", response_model=TranscriptOut,
             status_code=status.HTTP_201_CREATED)
def extract_transcript(document_id: uuid.UUID, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    """Lit les matières du relevé déposé. Une nouvelle lecture est créée à chaque appel (version du document)."""
    doc = _document_for(user, document_id, db)
    if doc.document_type != DocumentType.releve_notes:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "Ce document n'est pas un relevé de notes (type « releve_notes » attendu).")
    if not doc.file_path or doc.application_id is None or \
            not is_within(doc.file_path, f"applications/{doc.application_id}"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Aucun fichier déposé pour ce document.")
    try:
        path = absolute_path(doc.file_path)
        data = path.read_bytes()
    except (StorageError, OSError):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fichier introuvable")
    out = transcripts.extract_subjects(data, doc.filename, doc.mime_type)
    tr = TranscriptExtraction(document_id=doc.id, user_id=doc.user_id or user.id, status=out["status"],
                              method=out["method"], text_status=out["text_status"], message=out["message"],
                              subjects=out["subjects"], extracted_subjects=out["subjects"],
                              document_version=doc.current_version)
    db.add(tr)
    db.commit()
    db.refresh(tr)
    logger.info(f"AUDIT: relevé '{doc.id}' lu par '{user.email}' : {len(out['subjects'])} matière(s), "
                f"méthode {out['method']}, statut {out['status']}")
    return tr


@router.get("/documents/{document_id}/transcript", response_model=TranscriptOut)
def latest_transcript(document_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _document_for(user, document_id, db)
    tr = db.scalar(select(TranscriptExtraction).where(TranscriptExtraction.document_id == document_id)
                   .order_by(TranscriptExtraction.created_at.desc()).limit(1))
    if tr is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucune lecture pour ce relevé")
    return tr


@router.get("/transcripts/{transcript_id}", response_model=TranscriptOut)
def get_transcript(transcript_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _transcript_for(user, transcript_id, db)


@router.put("/transcripts/{transcript_id}/subjects", response_model=TranscriptOut)
def correct_transcript(transcript_id: uuid.UUID, body: TranscriptCorrectionIn,
                       user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Le candidat remplace la liste par sa version relue. La lecture automatique d'origine reste conservée."""
    tr = _transcript_for(user, transcript_id, db)
    if tr.user_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Seul le candidat peut corriger son relevé")
    rows = [s.model_dump() for s in body.subjects]
    subjects, rejected = transcripts.clean_subjects(rows, "candidat")
    if rejected or not subjects:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Matière(s) invalide(s) : vérifie les noms.")
    original = {(s["name"], s.get("grade"), s.get("credits"), s.get("hours"), s.get("semester")): s["source"]
                for s in (tr.extracted_subjects or [])}
    for s in subjects:   # une ligne inchangée garde son origine (règles ou modèle)
        s["source"] = original.get((s["name"], s["grade"], s["credits"], s["hours"], s["semester"]), "candidat")
    tr.subjects, tr.status, tr.method = subjects, "corrige", tr.method
    tr.message = f"Liste relue par le candidat : {len(subjects)} matière(s)."
    db.commit()
    db.refresh(tr)
    logger.info(f"AUDIT: relevé '{tr.id}' corrigé par '{user.email}' ({len(subjects)} matière(s))")
    return tr


@router.post("/equivalences/{equivalence_id}/subject-analysis", response_model=EquivalenceOut)
def subject_analysis(equivalence_id: uuid.UUID, body: SubjectAnalysisIn, user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    """Compare le relevé à la formation visée ; le rapport est joint à la demande, qui reste « à examiner »."""
    eq = db.get(EquivalenceRequest, equivalence_id)
    if eq is None or not (eq.user_id == user.id or can_review_equivalence(user, eq)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Demande d'équivalence introuvable")
    if eq.status in (EquivalenceStatus.approved, EquivalenceStatus.rejected):
        raise HTTPException(status.HTTP_409_CONFLICT, "La demande a déjà été tranchée par un responsable")
    tr = _transcript_for(user, body.transcript_id, db)
    if tr.user_id != eq.user_id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Ce relevé n'appartient pas au demandeur")
    if not tr.subjects:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "Le relevé ne contient aucune matière : complète-le avant la comparaison.")
    report = subject_matching.compare(eq.target_program, eq.requested_level, list(tr.subjects))
    if tr.status != "corrige":
        report["warnings"].append("Liste de matières non relue par le candidat (lecture automatique).")
    report["transcript"] = {"id": str(tr.id), "status": tr.status, "method": tr.method,
                            "subjects": len(tr.subjects)}
    eq.transcript_id, eq.subject_report = tr.id, report
    if eq.status == EquivalenceStatus.pending:
        eq.status = EquivalenceStatus.under_review      # à examiner par un responsable
    db.commit()
    db.refresh(eq)
    logger.info(f"AUDIT: comparaison matière par matière de l'équivalence '{eq.id}' par '{user.email}' : "
                f"couverture {report['coverage']['rate']}")
    return eq
