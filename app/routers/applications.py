
"""API pour la gestion des candidatures (SA-13) et des documents / synchronisation (SA-14)."""

import hashlib
import logging
import os
import struct
import uuid
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..document_indexing import (
    acquire_vector_sync_task_lock,
    process_vector_sync_task,
    release_vector_sync_task_lock,
)
from ..deps import get_current_user, require_admin, require_candidat, require_roles
from ..models import (
    AcademicProfile,
    Application,
    ApplicationStatus,
    Document,
    DocumentType,
    DocumentVersion,
    EquivalenceRequest,
    EquivalenceStatus,
    Institution,
    InterviewAppointment,
    InterviewResult,
    InterviewStatus,
    Program,
    Role,
    SyncLog,
    User,
    VectorSyncAction,
    VectorSyncStatus,
    VectorSyncTask,
)
from ..schemas import (
    AcademicProfileIn,
    AcademicProfileOut,
    ApplicationIn,
    ApplicationOut,
    ApplicationStatusUpdate,
    ApplicationUpdate,
    DocumentIn,
    DocumentOut,
    DocumentUpdate,
    DocumentVersionUnchangedOut,
    DocumentVersionIn,
    DocumentVersionOut,
    EquivalenceIn,
    EquivalenceOut,
    EquivalenceReviewIn,
    InterviewIn,
    InterviewOut,
    InterviewResultIn,
    InterviewResultOut,
    InterviewStatusUpdate,
    SyncLogOut,
    VectorSyncTaskIn,
    VectorSyncTaskOut,
)
from ..vector_store import vector_store
from db.seed import seed_database

logger = logging.getLogger("smartcampus.applications")

router = APIRouter(tags=["Candidatures & Documents"])


def _managed_upload_paths(file_paths: list[str | None]) -> list[Path]:
    upload_root = (Path(__file__).resolve().parents[2] / "data" / "uploads").resolve()
    managed_paths = []
    seen_paths = set()

    for file_path in file_paths:
        if not file_path:
            continue

        try:
            candidate = Path(file_path)
            if not candidate.is_absolute():
                candidate = Path.cwd() / candidate
            candidate = Path(os.path.abspath(candidate))
            resolved_candidate = candidate.resolve()
            candidate.relative_to(upload_root)
            resolved_candidate.relative_to(upload_root)
        except (OSError, RuntimeError, ValueError):
            logger.warning(
                "Skipping document file outside the managed upload directory: %s",
                file_path,
            )
            continue

        if candidate == upload_root or candidate in seen_paths:
            continue

        seen_paths.add(candidate)
        managed_paths.append(candidate)

    return managed_paths


def _managed_upload_file(file_path: str | None) -> Path | None:
    managed_paths = _managed_upload_paths([file_path])
    if not managed_paths or not managed_paths[0].is_file():
        return None
    return managed_paths[0]


def _sha256_file(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def can_access_application(user: User, app_obj: Application) -> bool:
    """Vérifie si l'utilisateur a le droit de consulter cette candidature."""
    if user.role in (Role.admin, Role.direction, Role.responsable_entretien):
        return True

    if user.role == Role.responsable_academique_iit:
        return app_obj.program.institution == Institution.IIT

    if user.role == Role.responsable_academique_isb:
        return app_obj.program.institution == Institution.ISB

    return app_obj.user_id == user.id


def can_manage_application_status(user: User, app_obj: Application) -> bool:
    """Vérifie si l'utilisateur a le droit de modifier le statut de cette candidature."""
    if user.role in (Role.admin, Role.direction):
        return True

    if (
        user.role == Role.responsable_academique_iit
        and app_obj.program.institution == Institution.IIT
    ):
        return True

    if (
        user.role == Role.responsable_academique_isb
        and app_obj.program.institution == Institution.ISB
    ):
        return True

    return False


def can_review_equivalence(user: User, eq: EquivalenceRequest) -> bool:
    """Vérifie si l'utilisateur peut statuer sur l'équivalence."""
    if user.role == Role.admin:
        return True

    if (
        user.role == Role.responsable_academique_iit
        and eq.target_program.institution == Institution.IIT
    ):
        return True

    if (
        user.role == Role.responsable_academique_isb
        and eq.target_program.institution == Institution.ISB
    ):
        return True

    return False


# =====================================================================
# SA-13 : Candidatures
# =====================================================================

@router.post(
    "/applications",
    response_model=ApplicationOut,
    status_code=status.HTTP_201_CREATED,
)
def create_application(
    body: ApplicationIn,
    user: User = Depends(require_candidat),
    db: Session = Depends(get_db),
):
    """Création d'un dossier de candidature par un candidat connecté."""

    program = db.get(Program, body.program_id)

    if not program or not program.is_active:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Formation inexistante ou inactive",
        )

    existing = db.scalar(
        select(Application).where(
            Application.user_id == user.id,
            Application.program_id == body.program_id,
            Application.academic_year == body.academic_year,
        )
    )

    if existing:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Une candidature existe déjà pour cette formation et l'année {body.academic_year}",
        )

    app_obj = Application(
        user_id=user.id,
        program_id=body.program_id,
        academic_year=body.academic_year,
        status=ApplicationStatus.draft,
        notes=body.notes,
    )

    db.add(app_obj)

    try:
        db.commit()
        db.refresh(app_obj)

        logger.info(
            "AUDIT: Candidat '%s' a créé la candidature '%s' pour le programme '%s'",
            user.email,
            app_obj.id,
            program.slug,
        )

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Candidature déjà existante pour ce programme et cette année",
        )

    return app_obj


@router.get(
    "/applications",
    response_model=list[ApplicationOut],
)
def list_applications(
    program_id: Optional[uuid.UUID] = None,
    academic_year: Optional[str] = None,
    status_filter: Optional[ApplicationStatus] = Query(
        default=None,
        alias="status",
    ),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Liste les candidatures avec filtrage automatique selon le rôle."""

    stmt = select(Application).join(Application.program)

    if user.role == Role.candidat:
        stmt = stmt.where(Application.user_id == user.id)

    elif user.role == Role.responsable_academique_iit:
        stmt = stmt.where(Program.institution == Institution.IIT)

        if program_id:
            stmt = stmt.where(Application.program_id == program_id)

    elif user.role == Role.responsable_academique_isb:
        stmt = stmt.where(Program.institution == Institution.ISB)

        if program_id:
            stmt = stmt.where(Application.program_id == program_id)

    else:
        if program_id:
            stmt = stmt.where(Application.program_id == program_id)

    if academic_year:
        stmt = stmt.where(
            Application.academic_year == academic_year.strip()
        )

    if status_filter:
        stmt = stmt.where(Application.status == status_filter)

    stmt = (
        stmt.order_by(Application.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    return db.scalars(stmt).all()


@router.get(
    "/applications/{application_id}",
    response_model=ApplicationOut,
)
def get_application(
    application_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Récupère les détails d'une candidature spécifique."""

    app_obj = db.get(Application, application_id)

    if not app_obj or not can_access_application(user, app_obj):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    return app_obj


@router.patch(
    "/applications/{application_id}",
    response_model=ApplicationOut,
)
def update_application(
    application_id: uuid.UUID,
    body: ApplicationUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Mise à jour des notes ou informations d'une candidature."""

    app_obj = db.get(Application, application_id)

    if not app_obj:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    if not can_access_application(user, app_obj):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    if body.notes is not None:
        app_obj.notes = body.notes

    app_obj.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(app_obj)

    return app_obj


@router.patch(
    "/applications/{application_id}/status",
    response_model=ApplicationOut,
)
def update_application_status(
    application_id: uuid.UUID,
    body: ApplicationStatusUpdate,
    user: User = Depends(
        require_roles(
            Role.admin,
            Role.direction,
            Role.responsable_academique_iit,
            Role.responsable_academique_isb,
        )
    ),
    db: Session = Depends(get_db),
):
    """Mise à jour du statut d'une candidature."""

    app_obj = db.get(Application, application_id)

    if not app_obj:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    if not can_manage_application_status(user, app_obj):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Droits insuffisants pour statuer sur cette candidature",
        )

    old_status = app_obj.status.value

    app_obj.status = body.status
    app_obj.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(app_obj)

    logger.info(
        "AUDIT: Utilisateur '%s' (%s) a changé le statut de la candidature '%s' : %s -> %s",
        user.email,
        user.role.value,
        application_id,
        old_status,
        body.status.value,
    )

    return app_obj


# =====================================================================
# SA-14 : Documents et Synchronisation
# =====================================================================

@router.post(
    "/applications/{application_id}/documents",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
)
def add_application_document(
    application_id: uuid.UUID,
    body: DocumentIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Dépôt ou association d'une pièce jointe au dossier de candidature."""

    app_obj = db.get(Application, application_id)

    if not app_obj:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    if not can_access_application(user, app_obj):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    doc = Document(
        application_id=app_obj.id,
        user_id=app_obj.user_id,
        document_type=body.document_type,
        filename=body.filename.strip(),
        file_path=body.file_path.strip(),
        mime_type=body.mime_type.strip(),
        file_size=body.file_size,
        is_verified=False,
    )

    db.add(doc)
    db.commit()
    db.refresh(doc)

    logger.info(
        "Document '%s' (%s) ajouté à la candidature '%s'",
        doc.filename,
        doc.document_type.value,
        application_id,
    )

    return doc


@router.post(
    "/applications/{application_id}/documents/upload",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
)
def upload_application_document(
    application_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    document_type: DocumentType = Form(DocumentType.autre),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload and index a PDF/DOCX; later external file edits are not monitored."""

    app_obj = db.get(Application, application_id)

    if not app_obj or not can_access_application(user, app_obj):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    original_name = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    extension = Path(original_name).suffix.lower()

    allowed_extensions = {
        ".pdf": ("application/pdf", b"%PDF-"),
        ".docx": (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            b"PK",
        ),
    }

    if extension not in allowed_extensions:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Seuls les fichiers PDF et DOCX sont acceptés.",
        )

    max_size = 15 * 1024 * 1024
    upload_dir = Path(__file__).resolve().parents[2] / "data" / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}{extension}"
    destination = upload_dir / stored_name
    total_size = 0
    first_chunk = True
    digest = hashlib.sha256()
    committed = False
    try:
        with destination.open("wb") as output:
            while True:
                chunk = file.file.read(1024 * 1024)

                if not chunk:
                    break

                if first_chunk:
                    expected_signature = allowed_extensions[extension][1]
                    if not chunk.startswith(expected_signature):
                        raise HTTPException(
                            status.HTTP_400_BAD_REQUEST,
                            "Le contenu du fichier ne correspond pas à son extension.",
                        )
                    first_chunk = False

                total_size += len(chunk)

                if total_size > max_size:
                    raise HTTPException(
                        status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        "La taille maximale autorisée est 15 MB.",
                    )

                digest.update(chunk)
                output.write(chunk)

        if total_size == 0:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Le fichier est vide.",
            )

        mime_type = allowed_extensions[extension][0]
        relative_path = str(destination.resolve())

        doc = Document(
            application_id=app_obj.id,
            user_id=app_obj.user_id,
            document_type=document_type,
            filename=original_name[:255],
            file_path=relative_path,
            mime_type=mime_type,
            file_size=total_size,
            current_version=1,
            is_verified=False,
        )

        db.add(doc)
        db.flush()

        initial_version = DocumentVersion(
            document_id=doc.id,
            version_number=1,
            file_path=relative_path,
            file_size=total_size,
            change_summary="Dépôt initial",
            sha256_checksum=digest.hexdigest(),
        )
        db.add(initial_version)

        task = VectorSyncTask(
            document_id=doc.id,
            action=VectorSyncAction.upsert,
            status=VectorSyncStatus.pending,
            embedding_model="qwen3-embedding:0.6b",
            collection_name="smartcampus_documents",
            chunk_count=0,
            vector_dimensions=1024,
        )
        db.add(task)

        db.commit()
        committed = True
        db.refresh(doc)

        background_tasks.add_task(
            process_vector_sync_task,
            str(task.id),
        )

        logger.info(
            "Document '%s' uploaded by user '%s'",
            doc.filename,
            user.id,
        )

        return doc

    except Exception:
        if not committed:
            db.rollback()
            destination.unlink(missing_ok=True)
        raise

    finally:
        file.file.close()

@router.get(
    "/applications/{application_id}/documents",
    response_model=list[DocumentOut],
)
def list_application_documents(
    application_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Liste les documents associés à un dossier de candidature."""

    app_obj = db.get(Application, application_id)

    if not app_obj:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    if not can_access_application(user, app_obj):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    stmt = (
        select(Document)
        .where(Document.application_id == app_obj.id)
        .order_by(Document.created_at.asc())
    )

    return db.scalars(stmt).all()


@router.patch(
    "/documents/{document_id}/verify",
    response_model=DocumentOut,
)
def verify_document(
    document_id: uuid.UUID,
    is_verified: bool = Query(True),
    user: User = Depends(
        require_roles(
            Role.admin,
            Role.responsable_academique_iit,
            Role.responsable_academique_isb,
        )
    ),
    db: Session = Depends(get_db),
):
    """Validation de conformité d'un document justificatif."""

    doc = db.get(Document, document_id)

    if not doc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Document introuvable",
        )

    if doc.application and not can_manage_application_status(
        user,
        doc.application,
    ):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Droits insuffisants pour vérifier ce document",
        )

    doc.is_verified = is_verified

    db.commit()
    db.refresh(doc)

    logger.info(
        "AUDIT: Utilisateur '%s' a marqué le document '%s' is_verified=%s",
        user.email,
        doc.id,
        is_verified,
    )

    return doc


@router.get(
    "/admin/sync-logs",
    response_model=list[SyncLogOut],
    dependencies=[Depends(require_admin)],
)
def list_sync_logs(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Consultation du journal de synchronisation."""

    stmt = (
        select(SyncLog)
        .order_by(SyncLog.started_at.desc())
        .limit(limit)
        .offset(offset)
    )

    return db.scalars(stmt).all()


@router.post(
    "/admin/sync-catalog",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin)],
)
def trigger_catalog_sync(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Déclenche la synchronisation du catalogue académique."""

    result = seed_database(db)

    logger.info(
        "AUDIT: Admin '%s' a déclenché une synchronisation du catalogue",
        admin.email,
    )

    return {
        "message": "Synchronisation du catalogue terminée",
        "details": result,
    }


# =====================================================================
# SA-14 : Versions de documents et Traitements vectoriels
# =====================================================================

@router.post(
    "/documents/{document_id}/versions",
    response_model=DocumentVersionOut,
    status_code=status.HTTP_201_CREATED,
)
def add_document_version(
    document_id: uuid.UUID,
    body: DocumentVersionIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ajoute une version depuis data/uploads en calculant son checksum."""

    doc = db.get(Document, document_id)

    if not doc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Document introuvable",
        )

    if user.role != Role.admin and doc.user_id != user.id:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Document introuvable",
        )

    managed_file = _managed_upload_file(body.file_path.strip())
    if managed_file is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Le fichier référencé doit exister dans le répertoire data/uploads.",
        )

    try:
        checksum = _sha256_file(managed_file)
        absolute_path = str(managed_file.resolve(strict=True))
    except OSError as exc:
        logger.exception("Impossible de calculer le checksum du fichier référencé")
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Le fichier référencé est inaccessible.",
        ) from exc

    doc.current_version += 1
    doc.file_path = absolute_path
    doc.file_size = body.file_size
    doc.is_verified = False

    version_obj = DocumentVersion(
        document_id=doc.id,
        version_number=doc.current_version,
        file_path=absolute_path,
        file_size=body.file_size,
        change_summary=body.change_summary.strip(),
        sha256_checksum=checksum,
    )

    db.add(version_obj)
    db.commit()
    db.refresh(version_obj)

    logger.info(
        "Version %s ajoutée au document '%s'",
        version_obj.version_number,
        document_id,
    )

    return version_obj


@router.post(
    "/documents/{document_id}/versions/upload",
    response_model=DocumentVersionOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_200_OK: {
            "model": DocumentVersionUnchangedOut,
            "description": "Le contenu est identique à la dernière version.",
        }
    },
)
def upload_document_version(
    document_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    change_summary: str = Form("Nouvelle version", max_length=255),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload/indexe une version.

    Les changements externes ultérieurs du fichier ne sont pas surveillés.
    """

    destination: Optional[Path] = None
    committed = False

    try:
        doc = db.scalar(
            select(Document)
            .where(Document.id == document_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        if not doc:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND,
                "Document introuvable",
            )

        if user.role != Role.admin and doc.user_id != user.id:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND,
                "Document introuvable",
            )

        original_name = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
        extension = Path(original_name).suffix.lower()
        allowed_extensions = {
            ".pdf": ("application/pdf", b"%PDF-"),
            ".docx": (
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                b"PK\x03\x04",
            ),
        }

        if extension not in allowed_extensions:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Seuls les fichiers PDF et DOCX sont acceptés.",
            )

        upload_dir = Path(__file__).resolve().parents[2] / "data" / "uploads"
        upload_dir.mkdir(parents=True, exist_ok=True)
        destination = upload_dir / f"{uuid.uuid4().hex}{extension}"

        max_size = 15 * 1024 * 1024
        total_size = 0
        first_chunk = True
        digest = hashlib.sha256()

        with destination.open("wb") as output:
            while True:
                chunk = file.file.read(1024 * 1024)
                if not chunk:
                    break

                if first_chunk:
                    signature = allowed_extensions[extension][1]
                    if not chunk.startswith(signature):
                        raise HTTPException(
                            status.HTTP_400_BAD_REQUEST,
                            "Le contenu du fichier ne correspond pas à son extension.",
                        )
                    first_chunk = False

                total_size += len(chunk)
                if total_size > max_size:
                    raise HTTPException(
                        status.HTTP_413_CONTENT_TOO_LARGE,
                        "La taille maximale autorisée est 15 MB.",
                    )

                digest.update(chunk)
                output.write(chunk)

        if total_size == 0:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Le fichier est vide.",
            )

        if extension == ".docx":
            max_archive_files = 1000
            max_uncompressed_size = 100 * 1024 * 1024
            max_compression_ratio = 100

            try:
                with zipfile.ZipFile(destination) as archive:
                    entries = archive.infolist()
                    if len(entries) > max_archive_files:
                        raise HTTPException(
                            status.HTTP_400_BAD_REQUEST,
                            "L'archive DOCX contient trop de fichiers.",
                        )

                    if sum(entry.file_size for entry in entries) > max_uncompressed_size:
                        raise HTTPException(
                            status.HTTP_400_BAD_REQUEST,
                            "Le contenu décompressé de l'archive DOCX est trop volumineux.",
                        )

                    for entry in entries:
                        if entry.file_size and (
                            entry.compress_size == 0
                            or entry.file_size > entry.compress_size * max_compression_ratio
                        ):
                            raise HTTPException(
                                status.HTTP_400_BAD_REQUEST,
                                "Le taux de compression de l'archive DOCX est excessif.",
                            )

                    names = {entry.filename for entry in entries}
                    if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                        raise HTTPException(
                            status.HTTP_400_BAD_REQUEST,
                            "Le fichier ZIP ne contient pas la structure d'un document DOCX.",
                        )

                    corrupted_entry = archive.testzip()
                    if corrupted_entry is not None:
                        raise HTTPException(
                            status.HTTP_400_BAD_REQUEST,
                            "L'archive DOCX est corrompue.",
                        )
            except HTTPException:
                raise
            except (
                zipfile.BadZipFile,
                zipfile.LargeZipFile,
                OSError,
                RuntimeError,
                EOFError,
                struct.error,
                zlib.error,
                NotImplementedError,
            ) as exc:
                raise HTTPException(
                    status.HTTP_400_BAD_REQUEST,
                    "L'archive DOCX est invalide ou endommagée.",
                ) from exc

        checksum = digest.hexdigest()
        latest_version = db.scalar(
            select(DocumentVersion)
            .where(DocumentVersion.document_id == doc.id)
            .order_by(DocumentVersion.version_number.desc())
            .limit(1)
        )
        latest_version_number = latest_version.version_number if latest_version else 0
        new_version_number = max(doc.current_version, latest_version_number) + 1

        previous_checksum = (
            latest_version.sha256_checksum if latest_version is not None else None
        )
        if previous_checksum is None and latest_version is not None:
            previous_file = _managed_upload_file(latest_version.file_path)
            if previous_file is not None:
                try:
                    previous_checksum = _sha256_file(previous_file)
                except OSError:
                    logger.warning(
                        "Could not compare upload with historical document version %s",
                        latest_version.id,
                        exc_info=True,
                    )

        if previous_checksum is not None and previous_checksum.lower() == checksum:
            db.rollback()
            destination.unlink(missing_ok=True)
            logger.info(
                "Identical content upload ignored for document '%s'",
                doc.id,
            )
            return JSONResponse(
                status_code=status.HTTP_200_OK,
                content={
                    "status": "unchanged",
                    "message": "Le contenu est identique à la dernière version.",
                },
            )

        absolute_path = str(destination.resolve())

        doc.current_version = new_version_number
        doc.file_path = absolute_path
        doc.file_size = total_size
        doc.is_verified = False

        version_obj = DocumentVersion(
            document_id=doc.id,
            version_number=new_version_number,
            file_path=absolute_path,
            file_size=total_size,
            change_summary=change_summary.strip(),
            sha256_checksum=checksum,
        )
        task = VectorSyncTask(
            document_id=doc.id,
            action=VectorSyncAction.upsert,
            status=VectorSyncStatus.pending,
            embedding_model="qwen3-embedding:0.6b",
            collection_name="smartcampus_documents",
            chunk_count=0,
            vector_dimensions=1024,
        )
        db.add_all([version_obj, task])
        db.commit()
        committed = True

        background_tasks.add_task(process_vector_sync_task, str(task.id))

        logger.info(
            "Version %s ajoutée au document '%s' par l'utilisateur '%s'",
            version_obj.version_number,
            doc.id,
            user.id,
        )
        return version_obj

    except HTTPException:
        if not committed:
            db.rollback()
            if destination is not None:
                destination.unlink(missing_ok=True)
        raise

    except Exception as exc:
        if not committed:
            db.rollback()
            if destination is not None:
                destination.unlink(missing_ok=True)
        logger.exception("Failed to save uploaded document version")
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Impossible d'enregistrer la nouvelle version du document.",
        ) from exc

    finally:
        file.file.close()


@router.get(
    "/documents/{document_id}/versions",
    response_model=list[DocumentVersionOut],
)
def list_document_versions(
    document_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Consulte l'historique des différentes versions d'un document."""

    doc = db.get(Document, document_id)

    if not doc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Document introuvable",
        )

    if user.role != Role.admin and doc.user_id != user.id:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Document introuvable",
        )

    stmt = (
        select(DocumentVersion)
        .where(DocumentVersion.document_id == doc.id)
        .order_by(DocumentVersion.version_number.desc())
    )

    return db.scalars(stmt).all()


@router.patch(
    "/documents/{document_id}",
    response_model=DocumentOut,
)
def update_document(
    document_id: uuid.UUID,
    body: DocumentUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Met à jour les métadonnées d'un document sans modifier son fichier."""

    doc = db.get(Document, document_id)

    if doc is None or (user.role != Role.admin and doc.user_id != user.id):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Document introuvable",
        )

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(doc, field, value)

    db.commit()
    db.refresh(doc)

    logger.info(
        "Métadonnées du document '%s' mises à jour par l'utilisateur '%s'",
        doc.id,
        user.id,
    )
    return doc


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_document(
    document_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Supprime un document, ses vecteurs, ses versions et ses fichiers gérés."""

    committed = False
    vectors_deleted = False
    acquired_task_locks: list[tuple[str, object]] = []

    try:
        doc = db.scalar(
            select(Document)
            .where(Document.id == document_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        if doc is None or (user.role != Role.admin and doc.user_id != user.id):
            raise HTTPException(
                status.HTTP_404_NOT_FOUND,
                "Document introuvable",
            )

        versions = db.scalars(
            select(DocumentVersion).where(
                DocumentVersion.document_id == doc.id
            )
        ).all()
        managed_paths = _managed_upload_paths(
            [doc.file_path, *(version.file_path for version in versions)]
        )

        task_ids = db.scalars(
            select(VectorSyncTask.id).where(
                VectorSyncTask.document_id == doc.id
            )
        ).all()
        for task_id in task_ids:
            task_id_str = str(task_id)
            acquired, connection = acquire_vector_sync_task_lock(task_id_str)
            if not acquired:
                raise HTTPException(
                    status.HTTP_409_CONFLICT,
                    "Une synchronisation vectorielle est en cours pour ce document.",
                )
            acquired_task_locks.append((task_id_str, connection))

        try:
            vector_store.delete_document(str(doc.id))
            vectors_deleted = True
        except Exception as exc:
            logger.exception(
                "ChromaDB vector deletion failed for document '%s'",
                doc.id,
            )
            raise HTTPException(
                status.HTTP_500_INTERNAL_SERVER_ERROR,
                "La suppression des vecteurs du document a échoué.",
            ) from exc

        db.delete(doc)
        db.commit()
        committed = True

        for path in managed_paths:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                logger.exception(
                    "Document '%s' was deleted, but managed file '%s' could not be removed",
                    document_id,
                    path,
                )

        logger.info(
            "Document '%s' deleted by user '%s'",
            document_id,
            user.id,
        )
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except HTTPException:
        if not committed:
            db.rollback()
        raise
    except Exception as exc:
        if not committed:
            db.rollback()
        if vectors_deleted:
            logger.exception(
                "PostgreSQL deletion failed after vectors were removed for document '%s'; "
                "the database record and files remain",
                document_id,
            )
        else:
            logger.exception("Could not delete document '%s'", document_id)
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "La suppression du document a échoué.",
        ) from exc
    finally:
        for task_id, connection in reversed(acquired_task_locks):
            try:
                release_vector_sync_task_lock(task_id, connection)
            except Exception:
                logger.exception(
                    "Could not release vector sync lock for task '%s'",
                    task_id,
                )
        db.close()


@router.post(
    "/documents/{document_id}/vector-sync",
    response_model=VectorSyncTaskOut,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_admin)],
)
def schedule_vector_sync(
    document_id: uuid.UUID,
    body: VectorSyncTaskIn,
    background_tasks: BackgroundTasks,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Déclenche l'indexation réelle du document en arrière-plan."""

    doc = db.get(Document, document_id)

    if not doc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Document introuvable",
        )

    task = VectorSyncTask(
        document_id=doc.id,
        action=body.action,
        status=VectorSyncStatus.pending,
        embedding_model=body.embedding_model,
        collection_name=body.collection_name,
        chunk_count=0,
        vector_dimensions=1024,
    )

    db.add(task)
    db.commit()
    db.refresh(task)

    background_tasks.add_task(
        process_vector_sync_task,
        str(task.id),
    )

    logger.info(
        "AUDIT: Traitement vectoriel planifié pour le document '%s' par '%s'",
        document_id,
        admin.email,
    )

    return task


@router.get(
    "/admin/vector-sync-tasks",
    response_model=list[VectorSyncTaskOut],
    dependencies=[Depends(require_admin)],
)
def list_vector_sync_tasks(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Liste les traitements automatiques de mise à jour de la base vectorielle."""

    stmt = (
        select(VectorSyncTask)
        .order_by(VectorSyncTask.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    return db.scalars(stmt).all()


# =====================================================================
# SA-13 : Profil académique, Équivalences & Entretiens
# =====================================================================

@router.get(
    "/users/me/academic-profile",
    response_model=AcademicProfileOut,
)
def get_my_academic_profile(
    user: User = Depends(require_candidat),
    db: Session = Depends(get_db),
):
    """Consulte le profil académique du candidat connecté."""

    prof = db.scalar(
        select(AcademicProfile).where(
            AcademicProfile.user_id == user.id
        )
    )

    if not prof:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Profil académique non encore renseigné",
        )

    return prof


@router.post(
    "/users/me/academic-profile",
    response_model=AcademicProfileOut,
)
def upsert_my_academic_profile(
    body: AcademicProfileIn,
    user: User = Depends(require_candidat),
    db: Session = Depends(get_db),
):
    """Crée ou met à jour le profil académique du candidat."""

    prof = db.scalar(
        select(AcademicProfile).where(
            AcademicProfile.user_id == user.id
        )
    )

    if not prof:
        prof = AcademicProfile(
            user_id=user.id,
            **body.model_dump(),
        )
        db.add(prof)

    else:
        for key, value in body.model_dump().items():
            setattr(prof, key, value)

        prof.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(prof)

    return prof


@router.post(
    "/equivalences",
    response_model=EquivalenceOut,
    status_code=status.HTTP_201_CREATED,
)
def create_equivalence_request(
    body: EquivalenceIn,
    user: User = Depends(require_candidat),
    db: Session = Depends(get_db),
):
    """Dépôt d'une demande d'équivalence de diplôme par un candidat."""

    prog = db.get(Program, body.target_program_id)

    if not prog or not prog.is_active:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Programme cible introuvable ou inactif",
        )

    eq = EquivalenceRequest(
        user_id=user.id,
        target_program_id=body.target_program_id,
        source_diploma=body.source_diploma.strip(),
        source_institution=body.source_institution.strip(),
        source_country=body.source_country.strip(),
        requested_level=body.requested_level.strip(),
        status=EquivalenceStatus.pending,
    )

    db.add(eq)
    db.commit()
    db.refresh(eq)

    logger.info(
        "Demande d'équivalence '%s' créée par le candidat '%s'",
        eq.id,
        user.email,
    )

    return eq


@router.get(
    "/equivalences",
    response_model=list[EquivalenceOut],
)
def list_equivalences(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Liste les demandes d'équivalences filtrées selon le rôle."""

    stmt = select(EquivalenceRequest).join(
        EquivalenceRequest.target_program
    )

    if user.role == Role.candidat:
        stmt = stmt.where(
            EquivalenceRequest.user_id == user.id
        )

    elif user.role == Role.responsable_academique_iit:
        stmt = stmt.where(
            Program.institution == Institution.IIT
        )

    elif user.role == Role.responsable_academique_isb:
        stmt = stmt.where(
            Program.institution == Institution.ISB
        )

    stmt = stmt.order_by(
        EquivalenceRequest.created_at.desc()
    )

    return db.scalars(stmt).all()


@router.patch(
    "/equivalences/{equivalence_id}/review",
    response_model=EquivalenceOut,
)
def review_equivalence(
    equivalence_id: uuid.UUID,
    body: EquivalenceReviewIn,
    reviewer: User = Depends(
        require_roles(
            Role.admin,
            Role.responsable_academique_iit,
            Role.responsable_academique_isb,
        )
    ),
    db: Session = Depends(get_db),
):
    """Traitement et validation d'une demande d'équivalence."""

    eq = db.get(EquivalenceRequest, equivalence_id)

    if not eq:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Demande d'équivalence introuvable",
        )

    if not can_review_equivalence(reviewer, eq):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Droits insuffisants pour valider cette équivalence",
        )

    eq.status = body.status
    eq.decision_notes = body.decision_notes.strip()
    eq.reviewed_by = reviewer.id
    eq.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(eq)

    logger.info(
        "AUDIT: Utilisateur '%s' a statué sur l'équivalence '%s' -> %s",
        reviewer.email,
        equivalence_id,
        body.status.value,
    )

    return eq


@router.post(
    "/applications/{application_id}/interview",
    response_model=InterviewOut,
    status_code=status.HTTP_201_CREATED,
)
def schedule_interview(
    application_id: uuid.UUID,
    body: InterviewIn,
    interviewer: User = Depends(
        require_roles(
            Role.admin,
            Role.responsable_entretien,
        )
    ),
    db: Session = Depends(get_db),
):
    """Programmation d'un rendez-vous d'entretien pour une candidature."""

    app_obj = db.get(Application, application_id)

    if not app_obj:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    existing = db.scalar(
        select(InterviewAppointment).where(
            InterviewAppointment.application_id == app_obj.id
        )
    )

    if existing:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Un entretien est déjà programmé pour cette candidature",
        )

    interview = InterviewAppointment(
        application_id=app_obj.id,
        scheduled_at=body.scheduled_at,
        duration_minutes=body.duration_minutes,
        interview_type=body.interview_type,
        location_or_link=body.location_or_link.strip(),
        status=InterviewStatus.programme,
        interviewer_id=interviewer.id,
        notes=body.notes,
    )

    db.add(interview)
    db.commit()
    db.refresh(interview)

    logger.info(
        "AUDIT: Entretien programmé pour la candidature '%s' par '%s' le %s",
        application_id,
        interviewer.email,
        body.scheduled_at,
    )

    return interview


@router.get(
    "/applications/{application_id}/interview",
    response_model=InterviewOut,
)
def get_interview(
    application_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Consulte le rendez-vous d'entretien d'une candidature."""

    app_obj = db.get(Application, application_id)

    if not app_obj or not can_access_application(user, app_obj):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    interview = db.scalar(
        select(InterviewAppointment).where(
            InterviewAppointment.application_id == app_obj.id
        )
    )

    if not interview:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Aucun entretien programmé",
        )

    return interview


@router.post(
    "/applications/{application_id}/interview/result",
    response_model=InterviewResultOut,
    status_code=status.HTTP_201_CREATED,
)
def record_interview_result(
    application_id: uuid.UUID,
    body: InterviewResultIn,
    interviewer: User = Depends(
        require_roles(
            Role.admin,
            Role.responsable_entretien,
        )
    ),
    db: Session = Depends(get_db),
):
    """Enregistre l'évaluation et les résultats du jury après entretien."""

    app_obj = db.get(Application, application_id)

    if not app_obj:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    interview = db.scalar(
        select(InterviewAppointment).where(
            InterviewAppointment.application_id == app_obj.id
        )
    )

    if not interview:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Aucun entretien préalable trouvé pour cette candidature",
        )

    existing_res = db.scalar(
        select(InterviewResult).where(
            InterviewResult.application_id == app_obj.id
        )
    )

    if existing_res:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Les résultats de cet entretien sont déjà saisis",
        )

    scores = [
        score
        for score in [
            body.technical_score,
            body.motivation_score,
            body.language_score,
        ]
        if score is not None
    ]

    overall = sum(scores) / len(scores) if scores else None

    res = InterviewResult(
        interview_id=interview.id,
        application_id=app_obj.id,
        technical_score=body.technical_score,
        motivation_score=body.motivation_score,
        language_score=body.language_score,
        overall_score=overall,
        decision=body.decision,
        jury_feedback=body.jury_feedback.strip(),
    )

    interview.status = InterviewStatus.effectue

    db.add(res)
    db.commit()
    db.refresh(res)

    logger.info(
        "AUDIT: Résultats d'entretien enregistrés par '%s' pour '%s' (décision=%s)",
        interviewer.email,
        application_id,
        body.decision.value,
    )

    return res


@router.get(
    "/applications/{application_id}/interview/result",
    response_model=InterviewResultOut,
)
def get_interview_result(
    application_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Consulte les résultats et l'avis du jury pour une candidature."""

    app_obj = db.get(Application, application_id)

    if not app_obj or not can_access_application(user, app_obj):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    res = db.scalar(
        select(InterviewResult).where(
            InterviewResult.application_id == app_obj.id
        )
    )

    if not res:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Résultats d'entretien non disponibles",
        )

    return res
