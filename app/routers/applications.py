
"""API pour la gestion des candidatures (SA-13) et des documents / synchronisation (SA-14)."""

import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import (
    get_current_user,
    require_admin,
    require_candidat,
    require_roles,
)
from ..models import (
    AcademicProfile,
    Application,
    ApplicationStatus,
    Course,
    Document,
    DocumentType,
    DocumentVersion,
    EquivalenceRequest,
    EquivalenceStatus,
    Institution,
    InterviewAppointment,
    InterviewSlot,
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
from ..course_matching import compare_courses
from ..interview_slots import (
    InterviewBookingError,
    as_utc,
    interviewer_has_conflict,
    reserve_interview_slot,
)
from ..pre_registration import build_pre_registration_summary
from ..schemas import (
    AcademicProfileIn,
    AcademicProfileOut,
    ApplicationIn,
    ApplicationOut,
    ApplicationStatusUpdate,
    ApplicationUpdate,
    CourseComparisonIn,
    CourseComparisonOut,
    DocumentIn,
    DocumentOut,
    DocumentVersionIn,
    DocumentVersionOut,
    EquivalenceIn,
    EquivalenceOut,
    EquivalenceReviewIn,
    InterviewIn,
    InterviewOut,
    InterviewResultIn,
    InterviewResultOut,
    InterviewSlotBookIn,
    InterviewSlotIn,
    InterviewSlotOut,
    InterviewUpdate,
    PreRegistrationOut,
    SyncLogOut,
    VectorSyncTaskIn,
    VectorSyncTaskOut,
)
from db.seed import seed_database


logger = logging.getLogger("smartcampus.applications")

router = APIRouter(tags=["Candidatures & Documents"])


# =====================================================================
# FONCTIONS DE GESTION DES PERMISSIONS
# =====================================================================

def can_access_application(user: User, app_obj: Application) -> bool:
    """Vérifie si l'utilisateur a le droit de consulter cette candidature."""

    if user.role in (
        Role.admin,
        Role.direction,
        Role.responsable_entretien,
    ):
        return True

    if user.role == Role.responsable_academique_iit:
        return app_obj.program.institution == Institution.IIT

    if user.role == Role.responsable_academique_isb:
        return app_obj.program.institution == Institution.ISB

    return app_obj.user_id == user.id


def can_manage_application_status(user: User, app_obj: Application) -> bool:
    """Vérifie si l'utilisateur a le droit de modifier le statut d'une candidature."""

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
    """Vérifie si l'utilisateur peut statuer sur une demande d'équivalence."""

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


def can_access_equivalence(user: User, eq: EquivalenceRequest) -> bool:
    """Vérifie si l'utilisateur peut consulter une demande d'équivalence."""

    if user.role in (
        Role.admin,
        Role.direction,
        Role.responsable_entretien,
    ):
        return True

    if user.role == Role.responsable_academique_iit:
        return eq.target_program.institution == Institution.IIT

    if user.role == Role.responsable_academique_isb:
        return eq.target_program.institution == Institution.ISB

    # Le candidat consulte uniquement ses propres demandes.
    return eq.user_id == user.id


# =====================================================================
# SA-13 : CANDIDATURES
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
            f"AUDIT: Candidat '{user.email}' a créé la candidature "
            f"'{app_obj.id}' pour le programme '{program.slug}'"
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
    """Liste les candidatures selon les permissions du rôle."""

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

    elif program_id:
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
    """Récupère les détails d'une candidature."""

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
        f"AUDIT: Utilisateur '{user.email}' ({user.role.value}) "
        f"a changé le statut de la candidature '{application_id}' : "
        f"{old_status} -> {body.status.value}"
    )

    return app_obj


@router.post(
    "/applications/{application_id}/submit",
    response_model=ApplicationOut,
)
def submit_application(
    application_id: uuid.UUID,
    user: User = Depends(require_candidat),
    db: Session = Depends(get_db),
):
    """Soumet une candidature préalablement enregistrée au format brouillon."""

    app_obj = db.get(Application, application_id)

    if not app_obj or app_obj.user_id != user.id:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    if app_obj.status != ApplicationStatus.draft:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Seule une candidature au statut draft peut être soumise",
        )

    summary = _pre_registration_summary(db, app_obj)
    if not summary["ready_to_submit"]:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail={
                "message": "Le dossier de préinscription est incomplet",
                "blockers": summary["blockers"],
            },
        )

    app_obj.status = ApplicationStatus.submitted
    app_obj.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(app_obj)

    logger.info(
        f"AUDIT: Candidat '{user.email}' a soumis la candidature '{application_id}'"
    )
    return app_obj


def _pre_registration_summary(db: Session, app_obj: Application) -> dict:
    profile = db.scalar(
        select(AcademicProfile).where(AcademicProfile.user_id == app_obj.user_id)
    )
    documents = db.scalars(
        select(Document)
        .where(Document.application_id == app_obj.id)
        .order_by(Document.created_at.asc())
    ).all()
    return build_pre_registration_summary(app_obj, profile, documents)


@router.get(
    "/applications/{application_id}/pre-registration",
    response_model=PreRegistrationOut,
)
def get_pre_registration(
    application_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retourne la checklist personnalisée avant soumission du dossier."""

    app_obj = db.get(Application, application_id)
    if not app_obj or not can_access_application(user, app_obj):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )
    return _pre_registration_summary(db, app_obj)


# =====================================================================
# SA-14 : DOCUMENTS ET SYNCHRONISATION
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
    """Ajoute un document à un dossier de candidature."""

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
        f"Document '{doc.filename}' ({doc.document_type.value}) "
        f"ajouté à la candidature '{application_id}'"
    )

    return doc


@router.get(
    "/applications/{application_id}/documents",
    response_model=list[DocumentOut],
)
def list_application_documents(
    application_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Liste les documents associés à une candidature."""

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


# =====================================================================
# CORRECTION : VERIFICATION DES DOCUMENTS
# =====================================================================



@router.patch("/documents/{document_id}/verify", response_model=DocumentOut)
def verify_document(
    document_id: uuid.UUID,
    is_verified: bool = Query(True),
    user: User = Depends(
        require_roles(
            Role.admin,
            Role.responsable_academique_iit,
            Role.responsable_academique_isb
        )
    ),
    db: Session = Depends(get_db)
):
    """Validation de conformité d'un document justificatif."""

    doc = db.get(Document, document_id)

    if not doc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Document introuvable"
        )

    # Vérification des permissions pour une candidature
    if doc.application and not can_manage_application_status(
        user, doc.application
    ):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Droits insuffisants pour vérifier ce document"
        )

    # Vérification des permissions pour une équivalence
    if doc.equivalence and not can_review_equivalence(
        user, doc.equivalence
    ):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Droits insuffisants pour vérifier ce document d'équivalence"
        )

    # Vérification de l'association du document
    if not doc.application and not doc.equivalence:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Ce document n'est associé à aucune candidature ou équivalence"
        )

    doc.is_verified = is_verified

    db.commit()
    db.refresh(doc)

    logger.info(
        f"AUDIT: Utilisateur '{user.email}' a marqué le document "
        f"'{doc.id}' is_verified={is_verified}"
    )

    return doc




# =====================================================================
# SA-14 : JOURNAUX DE SYNCHRONISATION
# =====================================================================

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
        f"AUDIT: Admin '{admin.email}' a déclenché "
        f"une synchronisation du catalogue"
    )

    return {
        "message": "Synchronisation du catalogue terminée",
        "details": result,
    }


# =====================================================================
# SA-14 : VERSIONS DE DOCUMENTS ET TRAITEMENTS VECTORIELS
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
    """Ajoute une nouvelle version à un document."""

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

    doc.current_version += 1
    doc.file_path = body.file_path.strip()
    doc.file_size = body.file_size
    doc.is_verified = False

    version_obj = DocumentVersion(
        document_id=doc.id,
        version_number=doc.current_version,
        file_path=body.file_path.strip(),
        file_size=body.file_size,
        change_summary=body.change_summary.strip(),
    )

    db.add(version_obj)
    db.commit()
    db.refresh(version_obj)

    logger.info(
        f"Version {version_obj.version_number} "
        f"ajoutée au document '{document_id}'"
    )

    return version_obj


@router.get(
    "/documents/{document_id}/versions",
    response_model=list[DocumentVersionOut],
)
def list_document_versions(
    document_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Consulte l'historique des versions d'un document."""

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


@router.post(
    "/documents/{document_id}/vector-sync",
    response_model=VectorSyncTaskOut,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_admin)],
)
def schedule_vector_sync(
    document_id: uuid.UUID,
    body: VectorSyncTaskIn,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Enregistre un traitement automatique de vectorisation."""

    doc = db.get(Document, document_id)

    if not doc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Document introuvable",
        )

    task = VectorSyncTask(
        document_id=doc.id,
        action=body.action,
        status=VectorSyncStatus.completed,
        embedding_model=body.embedding_model,
        collection_name=body.collection_name,
        chunk_count=max(1, doc.file_size // 1000) if doc.file_size else 1,
        vector_dimensions=1536,
        processed_at=datetime.now(timezone.utc),
    )

    db.add(task)
    db.commit()
    db.refresh(task)

    logger.info(
        f"AUDIT: Traitement vectoriel enregistré pour le document "
        f"'{document_id}' : {task.chunk_count} chunks indexés"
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
    """Liste les traitements de mise à jour de la base vectorielle."""

    stmt = (
        select(VectorSyncTask)
        .order_by(VectorSyncTask.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    return db.scalars(stmt).all()


# =====================================================================
# SA-13 : PROFIL ACADEMIQUE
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
        for k, v in body.model_dump().items():
            setattr(prof, k, v)

        prof.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(prof)

    return prof


# =====================================================================
# SA-13 : DEMANDES D'EQUIVALENCE
# =====================================================================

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
    """Création d'une demande d'équivalence par un candidat."""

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
        f"Demande d'équivalence '{eq.id}' créée "
        f"par le candidat '{user.email}'"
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
    """Liste les demandes d'équivalence selon le rôle."""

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

    elif user.role in (
        Role.admin,
        Role.direction,
        Role.responsable_entretien,
    ):
        pass

    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès interdit aux demandes d'équivalence",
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
    """Validation d'une demande d'équivalence."""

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
        f"AUDIT: Utilisateur '{reviewer.email}' "
        f"a statué sur l'équivalence '{equivalence_id}' "
        f"-> {body.status.value}"
    )

    return eq


# =====================================================================
# SA-13 : CONSULTATION ET DOCUMENTS DES EQUIVALENCES
# =====================================================================

@router.get(
    "/equivalences/{equivalence_id}",
    response_model=EquivalenceOut,
)
def get_equivalence(
    equivalence_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Consulte une demande d'équivalence spécifique."""

    eq = db.get(EquivalenceRequest, equivalence_id)

    if not eq or not can_access_equivalence(user, eq):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Demande d'équivalence introuvable",
        )

    return eq


@router.get("/equivalences/{equivalence_id}/pre-analysis")
def get_equivalence_pre_analysis(
    equivalence_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Produit une pré-analyse académique exploitable avant décision humaine."""

    eq = db.get(EquivalenceRequest, equivalence_id)

    if not eq or not can_access_equivalence(user, eq):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Demande d'équivalence introuvable",
        )

    profile = db.scalar(
        select(AcademicProfile).where(AcademicProfile.user_id == eq.user_id)
    )
    documents = db.scalars(
        select(Document)
        .where(Document.equivalence_id == eq.id)
        .order_by(Document.created_at.asc())
    ).all()

    verified_documents = sum(1 for document in documents if document.is_verified)
    missing_items = []
    if not profile:
        missing_items.append("Profil académique")
    if not documents:
        missing_items.append("Pièces justificatives")
    if documents and verified_documents != len(documents):
        missing_items.append("Pièces non vérifiées")

    recommendation = "review"
    if eq.status == EquivalenceStatus.approved:
        recommendation = "approved"
    elif eq.status == EquivalenceStatus.rejected:
        recommendation = "rejected"
    elif missing_items:
        recommendation = "complete_file"

    return {
        "equivalence_id": eq.id,
        "candidate_id": eq.user_id,
        "target_program": {
            "id": eq.target_program_id,
            "name": eq.target_program.name,
            "institution": eq.target_program.institution,
        },
        "source": {
            "diploma": eq.source_diploma,
            "institution": eq.source_institution,
            "country": eq.source_country,
            "requested_level": eq.requested_level,
        },
        "academic_profile": profile,
        "status": eq.status,
        "documents": {
            "total": len(documents),
            "verified": verified_documents,
            "items": documents,
        },
        "missing_items": missing_items,
        "recommendation": recommendation,
        "decision_notes": eq.decision_notes,
        "human_decision_required": eq.status in (
            EquivalenceStatus.pending,
            EquivalenceStatus.under_review,
        ),
    }


@router.post(
    "/equivalences/{equivalence_id}/course-comparison",
    response_model=CourseComparisonOut,
)
def compare_equivalence_courses(
    equivalence_id: uuid.UUID,
    body: CourseComparisonIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compare les matières déclarées au cursus du programme cible."""

    equivalence = db.get(EquivalenceRequest, equivalence_id)
    if not equivalence or not can_access_equivalence(user, equivalence):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Demande d'équivalence introuvable",
        )

    target_courses = db.scalars(
        select(Course)
        .where(Course.program_id == equivalence.target_program_id)
        .order_by(Course.semester, Course.code)
    ).all()
    if not target_courses:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Aucune matière n'est configurée pour la formation cible",
        )

    return compare_courses(
        equivalence.id,
        equivalence.target_program_id,
        body,
        target_courses,
    )


@router.post(
    "/equivalences/{equivalence_id}/documents",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
)
def add_equivalence_document(
    equivalence_id: uuid.UUID,
    body: DocumentIn,
    user: User = Depends(require_candidat),
    db: Session = Depends(get_db),
):
    """Ajoute un document justificatif à une demande d'équivalence."""

    eq = db.get(EquivalenceRequest, equivalence_id)

    if not eq or eq.user_id != user.id:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Demande d'équivalence introuvable",
        )

    doc = Document(
        application_id=None,
        equivalence_id=eq.id,
        user_id=eq.user_id,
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
        f"Document '{doc.filename}' ajouté "
        f"à la demande d'équivalence '{eq.id}'"
    )

    return doc


@router.get(
    "/equivalences/{equivalence_id}/documents",
    response_model=list[DocumentOut],
)
def list_equivalence_documents(
    equivalence_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Liste les documents associés à une demande d'équivalence."""

    eq = db.get(EquivalenceRequest, equivalence_id)

    if not eq or not can_access_equivalence(user, eq):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Demande d'équivalence introuvable",
        )

    stmt = (
        select(Document)
        .where(Document.equivalence_id == eq.id)
        .order_by(Document.created_at.asc())
    )

    return db.scalars(stmt).all()


# =====================================================================
# SA-13 : ENTRETIENS
# =====================================================================

@router.post(
    "/interview-slots",
    response_model=InterviewSlotOut,
    status_code=status.HTTP_201_CREATED,
)
def create_interview_slot(
    body: InterviewSlotIn,
    interviewer: User = Depends(
        require_roles(Role.admin, Role.responsable_entretien)
    ),
    db: Session = Depends(get_db),
):
    """Publie un créneau disponible que les candidats pourront réserver."""

    if as_utc(body.scheduled_at) <= datetime.now(timezone.utc):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Un créneau doit être programmé dans le futur",
        )
    if interviewer_has_conflict(
        db,
        interviewer.id,
        body.scheduled_at,
        body.duration_minutes,
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Ce créneau chevauche un autre créneau ou rendez-vous",
        )

    slot = InterviewSlot(
        interviewer_id=interviewer.id,
        scheduled_at=body.scheduled_at,
        duration_minutes=body.duration_minutes,
        interview_type=body.interview_type,
        location_or_link=body.location_or_link.strip(),
        is_active=True,
    )
    db.add(slot)
    try:
        db.commit()
        db.refresh(slot)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Un créneau existe déjà à cette heure",
        )

    logger.info(
        f"AUDIT: '{interviewer.email}' a publié le créneau '{slot.id}' "
        f"le {slot.scheduled_at}"
    )
    return slot


@router.get(
    "/interview-slots/available",
    response_model=list[InterviewSlotOut],
)
def list_available_interview_slots(
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Liste les créneaux futurs encore libres et sans conflit d'agenda."""

    now = datetime.now(timezone.utc)
    candidates = db.scalars(
        select(InterviewSlot)
        .where(
            InterviewSlot.is_active.is_(True),
            InterviewSlot.booked_application_id.is_(None),
            InterviewSlot.scheduled_at > now,
        )
        .order_by(InterviewSlot.scheduled_at.asc())
        .limit(500)
    ).all()
    available = [
        slot
        for slot in candidates
        if not interviewer_has_conflict(
            db,
            slot.interviewer_id,
            slot.scheduled_at,
            slot.duration_minutes,
            exclude_slot_id=slot.id,
        )
    ]
    return available[:limit]


@router.delete(
    "/interview-slots/{slot_id}",
    status_code=status.HTTP_200_OK,
)
def deactivate_interview_slot(
    slot_id: uuid.UUID,
    interviewer: User = Depends(
        require_roles(Role.admin, Role.responsable_entretien)
    ),
    db: Session = Depends(get_db),
):
    """Retire un créneau libre de la liste sans supprimer l'historique."""

    slot = db.get(InterviewSlot, slot_id)
    if not slot:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Créneau introuvable")
    if interviewer.role != Role.admin and slot.interviewer_id != interviewer.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Droits insuffisants")
    if slot.booked_application_id is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Un créneau réservé ne peut pas être retiré",
        )
    slot.is_active = False
    db.commit()
    return {"status": "inactive", "slot_id": slot.id}


@router.post(
    "/applications/{application_id}/interview/book",
    response_model=InterviewOut,
    status_code=status.HTTP_201_CREATED,
)
def book_interview_slot(
    application_id: uuid.UUID,
    body: InterviewSlotBookIn,
    candidate: User = Depends(require_candidat),
    db: Session = Depends(get_db),
):
    """Réserve un créneau disponible pour la candidature du candidat."""

    application = db.get(Application, application_id)
    if not application or application.user_id != candidate.id:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )
    try:
        interview = reserve_interview_slot(
            db,
            candidate,
            application,
            body.slot_id,
        )
    except InterviewBookingError as exc:
        raise HTTPException(exc.status_code, exc.detail) from exc

    logger.info(
        f"AUDIT: Candidat '{candidate.email}' a réservé le créneau "
        f"'{body.slot_id}' pour la candidature '{application_id}'"
    )
    return interview


@router.post(
    "/applications/{application_id}/interview",
    response_model=InterviewOut,
    status_code=status.HTTP_201_CREATED,
)
def schedule_interview(
    application_id: uuid.UUID,
    body: InterviewIn,
    interviewer: User = Depends(
        require_roles(Role.admin, Role.responsable_entretien)
    ),
    db: Session = Depends(get_db),
):
    """Programme un entretien pour une candidature."""

    app_obj = db.get(Application, application_id)

    if not app_obj:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    if as_utc(body.scheduled_at) <= datetime.now(timezone.utc):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Un entretien doit être programmé dans le futur",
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

    if interviewer_has_conflict(
        db,
        interviewer.id,
        body.scheduled_at,
        body.duration_minutes,
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Ce rendez-vous chevauche un autre créneau ou entretien",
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
        f"AUDIT: Entretien programmé pour la candidature "
        f"'{application_id}' par '{interviewer.email}' "
        f"le {body.scheduled_at}"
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


@router.patch(
    "/applications/{application_id}/interview",
    response_model=InterviewOut,
)
def update_interview(
    application_id: uuid.UUID,
    body: InterviewUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Confirme, annule ou reprogramme un entretien."""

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

    staff_roles = (
        Role.admin,
        Role.responsable_entretien,
        Role.direction,
    )

    if body.status is not None:
        if (
            body.status == InterviewStatus.confirme
            and interview.status == InterviewStatus.annule
            and body.scheduled_at is None
        ):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Un entretien annulé doit être reprogrammé avant confirmation",
            )
        if user.role == Role.candidat:
            if body.status not in (
                InterviewStatus.confirme,
                InterviewStatus.annule,
            ):
                raise HTTPException(
                    status.HTTP_403_FORBIDDEN,
                    "Le candidat ne peut que confirmer ou annuler son entretien",
                )
        elif user.role not in staff_roles:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Droits insuffisants pour modifier le statut de l'entretien",
            )
        interview.status = body.status

    if any(
        value is not None
        for value in (
            body.scheduled_at,
            body.duration_minutes,
            body.interview_type,
            body.location_or_link,
            body.notes,
        )
    ):
        if user.role not in staff_roles:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Seul le personnel autorisé peut reprogrammer un entretien",
            )
        if body.scheduled_at is not None:
            if as_utc(body.scheduled_at) <= datetime.now(timezone.utc):
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_ENTITY,
                    "Un entretien doit être reprogrammé dans le futur",
                )
            if interview.interviewer_id and interviewer_has_conflict(
                db,
                interview.interviewer_id,
                body.scheduled_at,
                body.duration_minutes or interview.duration_minutes,
                exclude_slot_id=interview.slot_id,
                exclude_appointment_id=interview.id,
            ):
                raise HTTPException(
                    status.HTTP_409_CONFLICT,
                    "Ce rendez-vous chevauche un autre créneau ou entretien",
                )
            if interview.slot_id:
                previous_slot = db.get(InterviewSlot, interview.slot_id)
                if (
                    previous_slot
                    and previous_slot.booked_application_id == app_obj.id
                ):
                    previous_slot.booked_application_id = None
                interview.slot_id = None
        if body.scheduled_at is not None:
            interview.scheduled_at = body.scheduled_at
        if body.duration_minutes is not None:
            interview.duration_minutes = body.duration_minutes
        if body.interview_type is not None:
            interview.interview_type = body.interview_type
        if body.location_or_link is not None:
            interview.location_or_link = body.location_or_link.strip()
        if body.notes is not None:
            interview.notes = body.notes.strip()

    if body.status == InterviewStatus.annule and interview.slot_id:
        reserved_slot = db.get(InterviewSlot, interview.slot_id)
        if (
            reserved_slot
            and reserved_slot.booked_application_id == app_obj.id
        ):
            reserved_slot.booked_application_id = None

    db.commit()
    db.refresh(interview)
    logger.info(
        f"AUDIT: Entretien '{interview.id}' mis à jour par "
        f"'{user.email}' -> statut {interview.status.value}"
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
        require_roles(Role.admin, Role.responsable_entretien)
    ),
    db: Session = Depends(get_db),
):
    """Enregistre les résultats de l'entretien."""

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
        s
        for s in [
            body.technical_score,
            body.motivation_score,
            body.language_score,
        ]
        if s is not None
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
        f"AUDIT: Résultats d'entretien enregistrés par "
        f"'{interviewer.email}' pour '{application_id}' "
        f"(décision={body.decision.value})"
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
    """Consulte les résultats de l'entretien."""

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


@router.get("/applications/{application_id}/decision-report")
def get_application_decision_report(
    application_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Prépare une synthèse structurée pour une décision humaine finale."""

    app_obj = db.get(Application, application_id)
    if not app_obj or not can_access_application(user, app_obj):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Candidature introuvable",
        )

    profile = db.scalar(
        select(AcademicProfile).where(AcademicProfile.user_id == app_obj.user_id)
    )
    documents = db.scalars(
        select(Document)
        .where(Document.application_id == app_obj.id)
        .order_by(Document.created_at.asc())
    ).all()
    interview = db.scalar(
        select(InterviewAppointment).where(
            InterviewAppointment.application_id == app_obj.id
        )
    )
    interview_result = db.scalar(
        select(InterviewResult).where(
            InterviewResult.application_id == app_obj.id
        )
    )
    equivalences = db.scalars(
        select(EquivalenceRequest).where(
            EquivalenceRequest.user_id == app_obj.user_id,
            EquivalenceRequest.target_program_id == app_obj.program_id,
        )
    ).all()

    verified_documents = sum(1 for document in documents if document.is_verified)
    missing_items = []
    if not profile:
        missing_items.append("Profil académique")
    if not documents:
        missing_items.append("Documents du dossier")
    elif verified_documents != len(documents):
        missing_items.append("Documents non vérifiés")
    if not interview:
        missing_items.append("Entretien non programmé")
    if interview and not interview_result:
        missing_items.append("Résultat du jury")

    return {
        "application": {
            "id": app_obj.id,
            "status": app_obj.status,
            "academic_year": app_obj.academic_year,
            "notes": app_obj.notes,
            "created_at": app_obj.created_at,
            "updated_at": app_obj.updated_at,
        },
        "candidate": {
            "id": app_obj.user.id,
            "email": app_obj.user.email,
            "full_name": app_obj.user.full_name,
        },
        "program": {
            "id": app_obj.program.id,
            "slug": app_obj.program.slug,
            "name": app_obj.program.name,
            "institution": app_obj.program.institution,
            "level": app_obj.program.level,
        },
        "academic_profile": None if not profile else {
            "bac_section": profile.bac_section,
            "bac_year": profile.bac_year,
            "bac_average": profile.bac_average,
            "highest_diploma": profile.highest_diploma,
            "graduation_institution": profile.graduation_institution,
            "graduation_year": profile.graduation_year,
            "notes": profile.notes,
        },
        "documents": {
            "total": len(documents),
            "verified": verified_documents,
            "items": [
                {
                    "id": document.id,
                    "filename": document.filename,
                    "document_type": document.document_type,
                    "is_verified": document.is_verified,
                    "current_version": document.current_version,
                }
                for document in documents
            ],
        },
        "equivalences": [
            {
                "id": equivalence.id,
                "status": equivalence.status,
                "source_diploma": equivalence.source_diploma,
                "decision_notes": equivalence.decision_notes,
            }
            for equivalence in equivalences
        ],
        "interview": None if not interview else {
            "id": interview.id,
            "scheduled_at": interview.scheduled_at,
            "duration_minutes": interview.duration_minutes,
            "interview_type": interview.interview_type,
            "location_or_link": interview.location_or_link,
            "status": interview.status,
            "notes": interview.notes,
        },
        "interview_result": None if not interview_result else {
            "technical_score": interview_result.technical_score,
            "motivation_score": interview_result.motivation_score,
            "language_score": interview_result.language_score,
            "overall_score": interview_result.overall_score,
            "decision": interview_result.decision,
            "jury_feedback": interview_result.jury_feedback,
            "evaluated_at": interview_result.evaluated_at,
        },
        "missing_items": missing_items,
        "human_decision_required": True,
    }


@router.get("/applications/{application_id}/human-decision-report")
def get_human_decision_report_alias(
    application_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Alias explicite pour les outils qui utilisent le nom métier complet."""

    return get_application_decision_report(application_id, user, db)
