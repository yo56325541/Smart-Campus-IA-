"""Business rules for candidate pre-registration readiness."""

from .models import AcademicProfile, Application, Document, DocumentType

REQUIRED_DOCUMENT_TYPES = {
    DocumentType.diplome: "Diplôme ou baccalauréat",
    DocumentType.releve_notes: "Relevé de notes",
    DocumentType.cin: "Pièce d'identité",
    DocumentType.cv: "Curriculum vitæ",
}


def build_pre_registration_summary(
    application: Application,
    profile: AcademicProfile | None,
    documents: list[Document],
) -> dict:
    """Build the checklist used before a draft can be submitted."""

    profile_complete = bool(
        profile
        and (profile.highest_diploma.strip() or profile.bac_section.strip())
    )
    uploaded_types = {document.document_type for document in documents}
    checklist = [
        {
            "code": "academic_profile",
            "label": "Profil académique",
            "complete": profile_complete,
        }
    ]
    checklist.extend(
        {
            "code": document_type.value,
            "label": label,
            "complete": document_type in uploaded_types,
        }
        for document_type, label in REQUIRED_DOCUMENT_TYPES.items()
    )
    blockers = [item["label"] for item in checklist if not item["complete"]]

    return {
        "application_id": application.id,
        "status": application.status,
        "program_name": application.program.name,
        "academic_year": application.academic_year,
        "checklist": checklist,
        "uploaded_documents": len(documents),
        "unverified_documents": sum(
            1 for document in documents if not document.is_verified
        ),
        "ready_to_submit": not blockers,
        "blockers": blockers,
    }
