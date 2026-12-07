"""Gestion et publication des documents officiels du RAG (SA-40 / SA-41 / SA-42 / SA-44) et pilotage de la base
vectorielle (SA-46 à SA-50).

Toute modification met une tâche d'indexation en file, traitée en arrière-plan ; le chatbot relit le corpus publié.
"""
import logging
import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import (APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile,
                     status)
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import doc_sync, vector_store
from ..database import get_db
from ..deps import get_optional_user, require_admin, verify_llm_access
from ..models import DocumentChunk, OfficialDocument, Role, User
from ..schemas import (DocumentChunkOut, OfficialDocumentIn, OfficialDocumentOut, OfficialDocumentUpdate,
                       SemanticHitOut, VectorSyncRunOut, VectorSyncStatusOut)
from ..storage import (SAFE_FILE_HEADERS, StorageError, UploadTooLarge, absolute_path, read_upload,
                       save_upload)
from ..text_extraction import extract_text

logger = logging.getLogger("smartcampus.official_documents")
router = APIRouter(tags=["Documents officiels & base vectorielle"])

_STAFF = (Role.admin, Role.direction, Role.responsable_academique_iit, Role.responsable_academique_isb)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _get(db: Session, slug: str, include_deleted: bool = False) -> OfficialDocument:
    doc = db.scalar(select(OfficialDocument).where(OfficialDocument.slug == slug))
    if not doc or (doc.deleted_at is not None and not include_deleted):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document officiel introuvable")
    return doc


def _changed(db: Session, doc: OfficialDocument, background: BackgroundTasks) -> None:
    """Après toute modification : empreinte recalculée, tâche d'indexation en file, traitement en arrière-plan."""
    doc.content_hash = doc_sync.doc_hash(doc)
    action = doc_sync.needed_action(doc, "")
    if action is not None:
        doc_sync.enqueue(db, doc, action)
    db.commit()
    doc_sync.notify_corpus_changed()
    background.add_task(doc_sync.run_sync_in_new_session)


# ---------------------------------------------------------------------------
# Consultation
# ---------------------------------------------------------------------------
@router.get("/official-documents", response_model=list[OfficialDocumentOut])
def list_official_documents(
    institution: Optional[str] = Query(None, max_length=20),
    q: Optional[str] = Query(None, max_length=200, description="Recherche dans le titre, l'identifiant ou le texte"),
    include_unpublished: bool = Query(False, description="Personnel uniquement : brouillons et documents retirés"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Documents officiels publiés (le personnel peut aussi voir les brouillons et documents retirés)."""
    stmt = select(OfficialDocument)
    if not (include_unpublished and user and user.role in _STAFF):
        stmt = stmt.where(OfficialDocument.is_published.is_(True), OfficialDocument.deleted_at.is_(None))
    if institution:
        stmt = stmt.where(func.upper(OfficialDocument.institution) == institution.upper())
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(OfficialDocument.title.ilike(like), OfficialDocument.slug.ilike(like),
                              OfficialDocument.content.ilike(like)))
    stmt = stmt.order_by(OfficialDocument.position, OfficialDocument.created_at).limit(limit).offset(offset)
    return db.scalars(stmt).all()


@router.get("/official-documents/{slug}", response_model=OfficialDocumentOut)
def get_official_document(slug: str, user: Optional[User] = Depends(get_optional_user), db: Session = Depends(get_db)):
    doc = _get(db, slug, include_deleted=bool(user and user.role in _STAFF))
    if not doc.is_published and not (user and user.role in _STAFF):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document officiel introuvable")
    return doc


@router.get("/official-documents/{slug}/chunks", response_model=list[DocumentChunkOut],
            dependencies=[Depends(require_admin)])
def get_document_chunks(slug: str, db: Session = Depends(get_db)):
    """Extraits indexés dans la base vectorielle pour ce document."""
    doc = _get(db, slug, include_deleted=True)
    return db.scalars(select(DocumentChunk).where(DocumentChunk.official_document_id == doc.id)
                      .order_by(DocumentChunk.chunk_index)).all()


@router.get("/official-documents/{slug}/file", dependencies=[Depends(require_admin)])
def download_official_file(slug: str, db: Session = Depends(get_db)):
    doc = _get(db, slug, include_deleted=True)
    if not doc.file_path:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucun fichier source pour ce document")
    try:
        path = absolute_path(doc.file_path)
    except StorageError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fichier introuvable")
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fichier introuvable")
    # Fichier source servi en téléchargement, jamais exécuté par le navigateur (HTML déposé, etc.)
    return FileResponse(path, media_type=doc.mime_type or "application/octet-stream",
                        filename=doc.original_filename or path.name, headers=SAFE_FILE_HEADERS,
                        content_disposition_type="attachment")


# ---------------------------------------------------------------------------
# Gestion (administrateur)
# ---------------------------------------------------------------------------
@router.post("/official-documents", response_model=OfficialDocumentOut, status_code=status.HTTP_201_CREATED)
def create_official_document(body: OfficialDocumentIn, background: BackgroundTasks,
                             admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Ajoute un document officiel à partir de son texte (publié ou en brouillon)."""
    if db.scalar(select(OfficialDocument).where(OfficialDocument.slug == body.slug)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Un document porte déjà cet identifiant")
    position = (db.scalar(select(func.max(OfficialDocument.position))) or 0) + 1
    doc = OfficialDocument(**body.model_dump(), extraction_status="saisie", position=position)
    db.add(doc)
    db.flush()
    _changed(db, doc, background)
    db.refresh(doc)
    logger.info(f"AUDIT: document officiel '{doc.slug}' créé par '{admin.email}'")
    return doc


@router.post("/official-documents/upload", response_model=OfficialDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_official_document(
    background: BackgroundTasks,
    file: UploadFile = File(..., description="PDF, DOCX, HTML, TXT ou Markdown"),
    slug: str = Form(...),
    title: str = Form(...),
    institution: str = Form(""),
    doc_type: str = Form("programme"),
    source_url: str = Form(""),
    verification_status: str = Form("non_verifie"),
    is_published: bool = Form(True),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Dépose un fichier : enregistrement (SA-42), extraction du texte (SA-44), puis indexation (SA-45/46).
    Un identifiant existant crée une nouvelle version du document."""
    if not re.match(r"^[a-z0-9][a-z0-9-]{1,148}[a-z0-9]$", slug):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Identifiant invalide (minuscules, chiffres, tirets)")
    if verification_status not in ("non_verifie", "verifie"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Statut de vérification invalide")
    try:
        data = await read_upload(file)
        stored = save_upload(data, file.filename or "document", folder=f"official/{slug}")
    except UploadTooLarge as exc:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, str(exc))
    except StorageError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc))
    extraction = extract_text(data, stored.filename, stored.mime_type)
    if extraction.status != "ok":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            f"Texte non extrait ({extraction.status}) : {extraction.error}. Le document n'a pas été publié.")
    doc = db.scalar(select(OfficialDocument).where(OfficialDocument.slug == slug))
    if doc is None:
        position = (db.scalar(select(func.max(OfficialDocument.position))) or 0) + 1
        doc = OfficialDocument(slug=slug, position=position, version=1)
        db.add(doc)
    else:
        doc.version = (doc.version or 1) + 1
        doc.deleted_at = None
    doc.title, doc.institution, doc.doc_type = title.strip(), institution.strip().upper(), doc_type.strip()
    doc.source_url, doc.verification_status, doc.is_published = source_url.strip(), verification_status, is_published
    doc.content, doc.extraction_status = extraction.text, f"ok ({extraction.method})"
    doc.original_filename, doc.file_path = stored.filename, stored.path
    doc.mime_type, doc.file_size = stored.mime_type, stored.size
    doc.collected_at = _now().date().isoformat()
    db.flush()
    _changed(db, doc, background)
    db.refresh(doc)
    logger.info(f"AUDIT: fichier '{stored.filename}' déposé pour '{slug}' (v{doc.version}) par '{admin.email}'")
    return doc


@router.patch("/official-documents/{slug}", response_model=OfficialDocumentOut)
def update_official_document(slug: str, body: OfficialDocumentUpdate, background: BackgroundTasks,
                             admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    doc = _get(db, slug)
    changes = body.model_dump(exclude_unset=True)
    old_hash = doc.content_hash
    for k, v in changes.items():
        setattr(doc, k, v)
    if doc_sync.doc_hash(doc) != old_hash:
        doc.version = (doc.version or 1) + 1
    _changed(db, doc, background)
    db.refresh(doc)
    logger.info(f"AUDIT: document officiel '{slug}' modifié par '{admin.email}' ({', '.join(changes) or 'aucun champ'})")
    return doc


@router.post("/official-documents/{slug}/publish", response_model=OfficialDocumentOut)
def publish_official_document(slug: str, background: BackgroundTasks,
                              admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    doc = _get(db, slug)
    doc.is_published = True
    _changed(db, doc, background)
    db.refresh(doc)
    return doc


@router.post("/official-documents/{slug}/unpublish", response_model=OfficialDocumentOut)
def unpublish_official_document(slug: str, background: BackgroundTasks,
                                admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Retire le document du chatbot et de la base vectorielle (il reste consultable par le personnel)."""
    doc = _get(db, slug)
    doc.is_published = False
    _changed(db, doc, background)
    db.refresh(doc)
    return doc


@router.delete("/official-documents/{slug}", status_code=status.HTTP_204_NO_CONTENT)
def delete_official_document(slug: str, background: BackgroundTasks,
                             admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Suppression (traçable) : le document disparaît du chatbot et ses extraits de la base vectorielle."""
    doc = _get(db, slug)
    doc.deleted_at = _now()
    doc.is_published = False
    _changed(db, doc, background)
    logger.info(f"AUDIT: document officiel '{slug}' supprimé par '{admin.email}'")


# ---------------------------------------------------------------------------
# Base vectorielle
# ---------------------------------------------------------------------------
@router.get("/rag/search", response_model=list[SemanticHitOut], dependencies=[Depends(verify_llm_access)])
def semantic_search(q: str = Query(..., min_length=2, max_length=500), k: int = Query(5, ge=1, le=20),
                    institution: Optional[str] = Query(None, max_length=20), db: Session = Depends(get_db)):
    """Recherche sémantique dans les extraits des documents officiels publiés."""
    return [h.__dict__ for h in vector_store.search(db, q, k=k, institution=institution)]


@router.get("/admin/vector-sync/status", response_model=VectorSyncStatusOut, dependencies=[Depends(require_admin)])
def vector_sync_status(db: Session = Depends(get_db)):
    """État de l'index : documents indexés, changements détectés en attente, tâches par statut."""
    return doc_sync.status(db)


@router.post("/admin/vector-sync/run", response_model=VectorSyncRunOut, dependencies=[Depends(require_admin)])
def vector_sync_run(db: Session = Depends(get_db)):
    """Détecte les changements, relance les échecs et traite toute la file maintenant."""
    return doc_sync.run_sync(db).as_dict()
