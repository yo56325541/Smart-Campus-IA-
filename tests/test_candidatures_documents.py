"""Tests pour les candidatures, la gestion des documents et la synchronisation (SA-13, SA-14, SA-18)."""
import uuid
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from .conftest import ADMIN, H


def _admin(c):
    return c.post("/auth/login", json=ADMIN).json()["access_token"]


def _candidate(c, email: str, session: str | None = None) -> dict:
    r = c.post("/auth/register", json={"email": email, "password": "Password123!"}, headers=H(session=session))
    assert r.status_code == 201, r.text
    return r.json()


def test_applications_flow_and_rbac(c):
    """Test du cycle complet d'une candidature : création, contrôle des droits, changement de statut."""
    adm = _admin(c)

    # 1. Créer une formation
    p_data = {
        "slug": "cycle-genie-logiciel-iit",
        "institution": "IIT",
        "level": "ingenierie",
        "name": "Génie Logiciel",
        "duration_years": 3
    }
    r_prog = c.post("/programs", json=p_data, headers=H(adm))
    assert r_prog.status_code == 201
    prog_id = r_prog.json()["id"]

    # 2. Créer un candidat
    cand1 = _candidate(c, "candidat_app1@test.tn")
    cand1_tok = cand1["access_token"]

    # 3. Un utilisateur non candidat (visiteur anonyme) ne peut pas candidater
    assert c.post("/applications", json={"program_id": prog_id, "academic_year": "2026-2027"}).status_code == 401

    # 4. Le candidat soumet une candidature
    r_app = c.post(
        "/applications",
        json={"program_id": prog_id, "academic_year": "2026-2027", "notes": "Candidat admis avec mention bien"},
        headers=H(cand1_tok)
    )
    assert r_app.status_code == 201
    app_data = r_app.json()
    app_id = app_data["id"]
    assert app_data["status"] == "draft"
    assert app_data["academic_year"] == "2026-2027"

    # 5. Tentative de doubler la candidature pour la même année académique -> 409 Conflit
    r_dup = c.post(
        "/applications",
        json={"program_id": prog_id, "academic_year": "2026-2027"},
        headers=H(cand1_tok)
    )
    assert r_dup.status_code == 409

    # 6. Consultation : le candidat voit sa candidature
    r_list = c.get("/applications", headers=H(cand1_tok))
    assert r_list.status_code == 200
    assert len(r_list.json()) == 1

    # 7. Un autre candidat ne voit pas cette candidature
    cand2 = _candidate(c, "candidat_app2@test.tn")
    r_list2 = c.get("/applications", headers=H(cand2["access_token"]))
    assert len(r_list2.json()) == 0
    assert c.get(f"/applications/{app_id}", headers=H(cand2["access_token"])).status_code == 404

    # 8. L'administrateur peut voir toutes les candidatures et modifier le statut
    r_admin_list = c.get("/applications", headers=H(adm))
    assert len(r_admin_list.json()) >= 1

    r_status = c.patch(
        f"/applications/{app_id}/status",
        json={"status": "under_review"},
        headers=H(adm)
    )
    assert r_status.status_code == 200
    assert r_status.json()["status"] == "under_review"

    # Un candidat ne peut pas modifier son propre statut
    r_cand_patch = c.patch(
        f"/applications/{app_id}/status",
        json={"status": "accepted"},
        headers=H(cand1_tok)
    )
    assert r_cand_patch.status_code == 403


def test_documents_attachment_and_verification(c):
    """Test du dépôt de pièces jointes et validation administrative (SA-14)."""
    adm = _admin(c)
    cand = _candidate(c, "candidat_docs@test.tn")
    cand_tok = cand["access_token"]

    # Créer programme et candidature
    p = c.post("/programs", json={"slug": "prepa-iit", "institution": "IIT", "level": "prepa", "name": "Prépa"}, headers=H(adm)).json()
    app_obj = c.post("/applications", json={"program_id": p["id"], "academic_year": "2026-2027"}, headers=H(cand_tok)).json()
    app_id = app_obj["id"]

    # Candidat dépose son diplôme de baccalauréat
    doc_in = {
        "document_type": "diplome",
        "filename": "bac_scientifique.pdf",
        "file_path": "/uploads/bac_123.pdf",
        "mime_type": "application/pdf",
        "file_size": 1048576
    }
    r_doc = c.post(f"/applications/{app_id}/documents", json=doc_in, headers=H(cand_tok))
    assert r_doc.status_code == 201
    doc_data = r_doc.json()
    doc_id = doc_data["id"]
    assert doc_data["is_verified"] is False
    assert doc_data["document_type"] == "diplome"

    # Lister les documents
    r_docs = c.get(f"/applications/{app_id}/documents", headers=H(cand_tok))
    assert len(r_docs.json()) == 1

    # Validation du document par l'admin
    r_verify = c.patch(f"/documents/{doc_id}/verify", headers=H(adm))
    assert r_verify.status_code == 200
    assert r_verify.json()["is_verified"] is True


def test_sync_catalog_and_logs(c):
    """Test du déclenchement de la synchronisation et de la traçabilité dans sync_logs (SA-14, SA-18)."""
    adm = _admin(c)
    cand = _candidate(c, "user_sync@test.tn")

    # Non-admin ne peut pas déclencher de synchronisation
    assert c.post("/admin/sync-catalog", headers=H(cand["access_token"])).status_code == 403
    assert c.get("/admin/sync-logs", headers=H(cand["access_token"])).status_code == 403

    # Admin déclenche la synchronisation
    r_sync = c.post("/admin/sync-catalog", headers=H(adm))
    assert r_sync.status_code == 200
    assert "Synchronisation du catalogue terminée" in r_sync.json()["message"]

    # Vérification des journaux de synchronisation
    r_logs = c.get("/admin/sync-logs", headers=H(adm))
    assert r_logs.status_code == 200
    logs = r_logs.json()
    assert len(logs) >= 1
    assert logs[0]["entity_type"] == "catalog_demo_seed"
    assert logs[0]["status"] == "success"

def test_document_upload(c, monkeypatch):
    """Test upload PDF, validation et contrôle d'accès."""

    from app.routers import applications as applications_router

    # Éviter de lancer réellement l'indexation pendant ce test
    monkeypatch.setattr(
        applications_router,
        "process_vector_sync_task",
        lambda task_id: None,
    )

    adm = _admin(c)
    cand = _candidate(c, "upload_test@test.tn")

    # Créer programme et candidature
    p = c.post(
        "/programs",
        json={
            "slug": "upload-test-iit",
            "institution": "IIT",
            "level": "prepa",
            "name": "Upload Test",
        },
        headers=H(adm),
    )
    assert p.status_code == 201

    app_obj = c.post(
        "/applications",
        json={
            "program_id": p.json()["id"],
            "academic_year": "2026-2027",
        },
        headers=H(cand["access_token"]),
    )
    assert app_obj.status_code == 201
    app_id = app_obj.json()["id"]

    # 1. Upload PDF valide
    r = c.post(
        f"/applications/{app_id}/documents/upload",
        files={"file": ("test.pdf", b"%PDF-1.4\\nTest PDF content", "application/pdf")},
        data={"document_type": "diplome"},
        headers=H(cand["access_token"]),
    )
    assert r.status_code == 201, r.text
    assert r.json()["filename"] == "test.pdf"
    assert r.json()["document_type"] == "diplome"

    # 2. Refuser une extension non autorisée
    r_bad = c.post(
        f"/applications/{app_id}/documents/upload",
        files={"file": ("test.txt", b"some text", "text/plain")},
        headers=H(cand["access_token"]),
    )
    assert r_bad.status_code == 400

    # 3. Refuser un fichier vide
    r_empty = c.post(
        f"/applications/{app_id}/documents/upload",
        files={"file": ("empty.pdf", b"", "application/pdf")},
        headers=H(cand["access_token"]),
    )
    assert r_empty.status_code == 400

    # 4. Un autre candidat ne peut pas déposer dans cette candidature
    other = _candidate(c, "other_upload@test.tn")
    r_forbidden = c.post(
        f"/applications/{app_id}/documents/upload",
        files={"file": ("other.pdf", b"%PDF-1.4\\nTest", "application/pdf")},
        headers=H(other["access_token"]),
    )
    assert r_forbidden.status_code == 404


def _create_document_for_version_upload(c, suffix: str):
    adm = _admin(c)
    cand = _candidate(c, f"version_upload_{suffix}@test.tn")

    program = c.post(
        "/programs",
        json={
            "slug": f"version-upload-{suffix}",
            "institution": "IIT",
            "level": "prepa",
            "name": f"Version upload {suffix}",
        },
        headers=H(adm),
    )
    assert program.status_code == 201, program.text

    application = c.post(
        "/applications",
        json={
            "program_id": program.json()["id"],
            "academic_year": "2026-2027",
        },
        headers=H(cand["access_token"]),
    )
    assert application.status_code == 201, application.text

    document = c.post(
        f"/applications/{application.json()['id']}/documents",
        json={
            "document_type": "diplome",
            "filename": "diplome.pdf",
            "file_path": "/uploads/original.pdf",
            "mime_type": "application/pdf",
            "file_size": 100,
        },
        headers=H(cand["access_token"]),
    )
    assert document.status_code == 201, document.text
    return cand["access_token"], document.json()["id"]


def test_document_version_upload_success(c, monkeypatch):
    """Un nouvel upload crée une version et planifie son indexation."""
    from pathlib import Path

    from app.database import SessionLocal
    from app.models import Document, DocumentVersion, VectorSyncAction, VectorSyncStatus, VectorSyncTask
    from app.routers import applications as applications_router

    background_calls = []
    monkeypatch.setattr(
        applications_router,
        "process_vector_sync_task",
        lambda task_id: background_calls.append(task_id),
    )
    token, document_id = _create_document_for_version_upload(c, "success")

    response = c.post(
        f"/documents/{document_id}/versions/upload",
        files={"file": ("diplome-v2.pdf", b"%PDF-1.7\nVersion deux", "application/pdf")},
        data={"change_summary": "Correction du diplôme"},
        headers=H(token),
    )

    assert response.status_code == 201, response.text
    version_data = response.json()
    uploaded_path = Path(version_data["file_path"])
    try:
        assert uploaded_path.is_absolute()
        assert uploaded_path.read_bytes() == b"%PDF-1.7\nVersion deux"
        assert version_data["version_number"] == 2
        assert version_data["file_size"] == len(b"%PDF-1.7\nVersion deux")
        assert version_data["change_summary"] == "Correction du diplôme"

        with SessionLocal() as db:
            document = db.get(Document, document_id)
            version = db.get(DocumentVersion, version_data["id"])
            task = db.query(VectorSyncTask).filter_by(document_id=document_id).one()

            assert document.current_version == 2
            assert document.file_path == str(uploaded_path)
            assert document.file_size == version_data["file_size"]
            assert document.is_verified is False
            assert version.version_number == 2
            assert version.file_path == document.file_path
            assert version.file_size == document.file_size
            assert version.change_summary == "Correction du diplôme"
            assert task.action == VectorSyncAction.upsert
            assert task.status == VectorSyncStatus.pending
            assert task.embedding_model == "qwen3-embedding:0.6b"
            assert task.collection_name == "smartcampus_documents"
            assert task.vector_dimensions == 1024
            assert background_calls == [str(task.id)]
    finally:
        uploaded_path.unlink(missing_ok=True)


def test_document_version_upload_success_docx(c, monkeypatch):
    """Un DOCX valide est stocké comme nouvelle version et planifie son indexation."""
    from io import BytesIO
    from pathlib import Path

    from docx import Document as WordDocument

    from app.database import SessionLocal
    from app.models import Document, VectorSyncAction, VectorSyncStatus, VectorSyncTask
    from app.routers import applications as applications_router

    monkeypatch.setattr(
        applications_router,
        "process_vector_sync_task",
        lambda task_id: None,
    )
    token, document_id = _create_document_for_version_upload(c, "docx")

    docx_file = WordDocument()
    docx_file.add_paragraph("Version DOCX valide")
    docx_stream = BytesIO()
    docx_file.save(docx_stream)
    docx_content = docx_stream.getvalue()

    response = c.post(
        f"/documents/{document_id}/versions/upload",
        files={
            "file": (
                "diplome-v2.docx",
                docx_content,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"change_summary": "Nouvelle version DOCX"},
        headers=H(token),
    )

    assert response.status_code == 201, response.text
    version_data = response.json()
    uploaded_path = Path(version_data["file_path"])
    try:
        assert version_data["version_number"] == 2
        assert uploaded_path.is_file()
        assert uploaded_path.read_bytes() == docx_content

        with SessionLocal() as db:
            document = db.get(Document, document_id)
            task = db.query(VectorSyncTask).filter_by(document_id=document_id).one()

            assert document.current_version == 2
            assert task.status == VectorSyncStatus.pending
            assert task.action == VectorSyncAction.upsert
    finally:
        uploaded_path.unlink(missing_ok=True)


def _zip_archive(entries):
    from io import BytesIO
    from zipfile import ZIP_DEFLATED, ZipFile

    archive_stream = BytesIO()
    with ZipFile(archive_stream, "w", compression=ZIP_DEFLATED) as archive:
        for name, contents in entries:
            archive.writestr(name, contents)
    return archive_stream.getvalue()


def _docx_archive_with_entries(extra_entries=()):
    return _zip_archive(
        [
            ("[Content_Types].xml", b"<Types/>"),
            ("word/document.xml", b"<document/>"),
            *extra_entries,
        ]
    )


def _assert_rejected_docx_upload_is_cleaned(c, monkeypatch, token, document_id, content):
    from pathlib import Path

    from app.routers import applications as applications_router

    monkeypatch.setattr(
        applications_router,
        "process_vector_sync_task",
        lambda task_id: None,
    )
    upload_dir = Path(__file__).resolve().parents[1] / "data" / "uploads"
    existing_files = set(upload_dir.glob("*.docx")) if upload_dir.exists() else set()
    response = c.post(
        f"/documents/{document_id}/versions/upload",
        files={
            "file": (
                "rejected.docx",
                content,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"change_summary": "Fichier DOCX invalide"},
        headers=H(token),
    )

    assert response.status_code == 400, response.text
    assert set(upload_dir.glob("*.docx")) == existing_files


def test_document_version_upload_rejects_zip_that_is_not_docx(c, monkeypatch):
    token, document_id = _create_document_for_version_upload(c, "zip-not-docx")
    archive_content = _zip_archive(
        [("readme.txt", b"Archive ZIP sans composants DOCX")]
    )

    _assert_rejected_docx_upload_is_cleaned(
        c, monkeypatch, token, document_id, archive_content
    )


def test_document_version_upload_rejects_invalid_zip(c, monkeypatch):
    token, document_id = _create_document_for_version_upload(c, "invalid-zip")

    _assert_rejected_docx_upload_is_cleaned(
        c,
        monkeypatch,
        token,
        document_id,
        b"PK\x03\x04archive ZIP invalide",
    )


def test_document_version_upload_rejects_docx_with_excessive_compression_ratio(
    c, monkeypatch
):
    token, document_id = _create_document_for_version_upload(c, "zip-ratio")
    archive_content = _docx_archive_with_entries(
        [("word/media/image.bin", b"x" * 100_000)]
    )

    _assert_rejected_docx_upload_is_cleaned(
        c, monkeypatch, token, document_id, archive_content
    )


def test_document_version_upload_rejects_docx_with_too_many_files(c, monkeypatch):
    token, document_id = _create_document_for_version_upload(c, "zip-file-count")
    archive_content = _docx_archive_with_entries(
        (f"extra/file-{index}.bin", b"") for index in range(999)
    )

    _assert_rejected_docx_upload_is_cleaned(
        c, monkeypatch, token, document_id, archive_content
    )


def test_document_version_upload_rejects_docx_with_excessive_uncompressed_size(
    c, monkeypatch
):
    import os

    token, document_id = _create_document_for_version_upload(c, "zip-size")
    mostly_compressible_data = b"\x00" * 900_000 + os.urandom(100_000)
    archive_content = _docx_archive_with_entries(
        (f"word/media/image-{index}.bin", mostly_compressible_data)
        for index in range(106)
    )
    assert len(archive_content) < 15 * 1024 * 1024

    _assert_rejected_docx_upload_is_cleaned(
        c, monkeypatch, token, document_id, archive_content
    )


def test_document_version_upload_rejects_invalid_file(c):
    """L'upload de version rejette extensions et signatures invalides."""
    token, document_id = _create_document_for_version_upload(c, "invalid")

    invalid_extension = c.post(
        f"/documents/{document_id}/versions/upload",
        files={"file": ("document.txt", b"texte", "text/plain")},
        data={"change_summary": "Mauvaise extension"},
        headers=H(token),
    )
    assert invalid_extension.status_code == 400

    invalid_signature = c.post(
        f"/documents/{document_id}/versions/upload",
        files={"file": ("document.pdf", b"pas un PDF", "application/pdf")},
        data={"change_summary": "Signature incorrecte"},
        headers=H(token),
    )
    assert invalid_signature.status_code == 400


def test_document_version_upload_rejects_empty_file(c):
    token, document_id = _create_document_for_version_upload(c, "empty")

    response = c.post(
        f"/documents/{document_id}/versions/upload",
        files={"file": ("empty.pdf", b"", "application/pdf")},
        data={"change_summary": "Fichier vide"},
        headers=H(token),
    )

    assert response.status_code == 400


def test_document_version_upload_rejects_file_over_15_mb(c):
    token, document_id = _create_document_for_version_upload(c, "oversized")
    file_content = b"%PDF-1.7\n" + b"x" * (15 * 1024 * 1024)

    response = c.post(
        f"/documents/{document_id}/versions/upload",
        files={"file": ("large.pdf", file_content, "application/pdf")},
        data={"change_summary": "Fichier trop volumineux"},
        headers=H(token),
    )

    assert response.status_code == 413


def test_document_version_upload_rejects_other_candidate(c):
    owner_token, document_id = _create_document_for_version_upload(c, "owner")
    other = _candidate(c, "version_upload_other@test.tn")

    response = c.post(
        f"/documents/{document_id}/versions/upload",
        files={"file": ("other.pdf", b"%PDF-1.7\nAutre candidat", "application/pdf")},
        data={"change_summary": "Accès interdit"},
        headers=H(other["access_token"]),
    )

    assert owner_token
    assert response.status_code == 404


def _prepare_document_for_deletion(c, suffix, tmp_path=None, create_files=True):
    from pathlib import Path
    from uuid import uuid4

    from app.database import SessionLocal
    from app.models import (
        Document,
        DocumentVersion,
        VectorSyncAction,
        VectorSyncStatus,
        VectorSyncTask,
    )

    token, document_id = _create_document_for_version_upload(c, f"delete-{suffix}")
    upload_dir = Path(__file__).resolve().parents[1] / "data" / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    main_path = upload_dir / f"delete-{uuid4().hex}.pdf"
    version_path = (
        tmp_path / f"external-{uuid4().hex}.pdf"
        if tmp_path
        else upload_dir / f"delete-version-{uuid4().hex}.pdf"
    )

    if create_files:
        main_path.write_bytes(b"current document")
        version_path.parent.mkdir(parents=True, exist_ok=True)
        version_path.write_bytes(b"previous version")

    with SessionLocal() as db:
        document = db.get(Document, document_id)
        document.file_path = str(main_path)
        version = DocumentVersion(
            document_id=document.id,
            version_number=2,
            file_path=str(version_path),
            file_size=16,
            change_summary="Version précédente",
        )
        tasks = [
            VectorSyncTask(
                document_id=document.id,
                action=VectorSyncAction.upsert,
                status=VectorSyncStatus.pending,
            ),
            VectorSyncTask(
                document_id=document.id,
                action=VectorSyncAction.upsert,
                status=VectorSyncStatus.processing,
            ),
        ]
        db.add(version)
        db.add_all(tasks)
        db.commit()
        version_id = version.id
        task_ids = [task.id for task in tasks]

    return token, document_id, version_id, task_ids, main_path, version_path


def _mock_document_sync_locks(monkeypatch, acquire=True):
    from app.routers import applications as applications_router

    acquired_ids = []
    released_ids = []

    def fake_acquire(task_id):
        acquired_ids.append(task_id)
        return acquire, None

    def fake_release(task_id, connection):
        released_ids.append(task_id)

    monkeypatch.setattr(
        applications_router,
        "acquire_vector_sync_task_lock",
        fake_acquire,
    )
    monkeypatch.setattr(
        applications_router,
        "release_vector_sync_task_lock",
        fake_release,
    )
    return acquired_ids, released_ids


def test_document_owner_can_delete_document_and_cascaded_records(c, monkeypatch):
    from app.database import SessionLocal
    from app.models import Document, DocumentVersion, VectorSyncTask
    from app.routers import applications as applications_router

    token, document_id, version_id, task_ids, main_path, version_path = (
        _prepare_document_for_deletion(c, "owner")
    )
    acquired_ids, released_ids = _mock_document_sync_locks(monkeypatch)
    delete_vectors = MagicMock()
    monkeypatch.setattr(
        applications_router.vector_store,
        "delete_document",
        delete_vectors,
    )

    response = c.delete(
        f"/documents/{document_id}",
        headers=H(token),
    )

    assert response.status_code == 204
    assert response.content == b""
    assert main_path.exists() is False
    assert version_path.exists() is False
    delete_vectors.assert_called_once_with(str(document_id))
    assert set(acquired_ids) == {str(task_id) for task_id in task_ids}
    assert set(released_ids) == set(acquired_ids)

    with SessionLocal() as db:
        assert db.get(Document, document_id) is None
        assert db.get(DocumentVersion, version_id) is None
        assert db.query(VectorSyncTask).filter(
            VectorSyncTask.id.in_(task_ids)
        ).count() == 0


def test_admin_can_delete_another_users_document(c, monkeypatch):
    from app.routers import applications as applications_router

    _, document_id, _, _, _, _ = _prepare_document_for_deletion(c, "admin")
    admin_token = _admin(c)
    _mock_document_sync_locks(monkeypatch)
    monkeypatch.setattr(
        applications_router.vector_store,
        "delete_document",
        lambda document_id: None,
    )

    response = c.delete(
        f"/documents/{document_id}",
        headers=H(admin_token),
    )

    assert response.status_code == 204


def test_other_candidate_cannot_delete_document(c, monkeypatch):
    from app.database import SessionLocal
    from app.models import Document
    from app.routers import applications as applications_router

    _, document_id, _, _, main_path, version_path = _prepare_document_for_deletion(
        c, "forbidden"
    )
    other = _candidate(c, "delete_forbidden_other@test.tn")
    delete_vectors = []
    monkeypatch.setattr(
        applications_router.vector_store,
        "delete_document",
        lambda document_id: delete_vectors.append(document_id),
    )

    response = c.delete(
        f"/documents/{document_id}",
        headers=H(other["access_token"]),
    )

    assert response.status_code == 404
    assert delete_vectors == []
    assert main_path.is_file()
    with SessionLocal() as db:
        assert db.get(Document, document_id) is not None
    main_path.unlink(missing_ok=True)
    version_path.unlink(missing_ok=True)


def test_deleting_nonexistent_document_returns_404(c):
    token = _admin(c)
    response = c.delete(
        f"/documents/{uuid.uuid4()}",
        headers=H(token),
    )

    assert response.status_code == 404


def test_chroma_deletion_failure_keeps_database_and_files(c, monkeypatch):
    from app.database import SessionLocal
    from app.models import Document, DocumentVersion, VectorSyncTask
    from app.routers import applications as applications_router

    token, document_id, version_id, task_ids, main_path, version_path = (
        _prepare_document_for_deletion(c, "chroma-failure")
    )
    _mock_document_sync_locks(monkeypatch)
    monkeypatch.setattr(
        applications_router.vector_store,
        "delete_document",
        MagicMock(side_effect=RuntimeError("Chroma unavailable")),
    )

    response = c.delete(
        f"/documents/{document_id}",
        headers=H(token),
    )

    assert response.status_code == 500
    assert main_path.is_file()
    assert version_path.is_file()
    with SessionLocal() as db:
        assert db.get(Document, document_id) is not None
        assert db.get(DocumentVersion, version_id) is not None
        assert db.query(VectorSyncTask).filter(
            VectorSyncTask.id.in_(task_ids)
        ).count() == len(task_ids)
    main_path.unlink(missing_ok=True)
    version_path.unlink(missing_ok=True)


def test_document_delete_does_not_remove_external_file(c, monkeypatch, tmp_path):
    from app.database import SessionLocal
    from app.models import Document
    from app.routers import applications as applications_router

    token, document_id, _, _, main_path, external_path = (
        _prepare_document_for_deletion(c, "external", tmp_path=tmp_path)
    )
    _mock_document_sync_locks(monkeypatch)
    monkeypatch.setattr(
        applications_router.vector_store,
        "delete_document",
        lambda document_id: None,
    )

    response = c.delete(
        f"/documents/{document_id}",
        headers=H(token),
    )

    assert response.status_code == 204
    assert main_path.exists() is False
    assert external_path.is_file()
    with SessionLocal() as db:
        assert db.get(Document, document_id) is None


def test_document_delete_succeeds_when_managed_file_is_already_absent(c, monkeypatch):
    from app.routers import applications as applications_router

    token, document_id, _, _, main_path, version_path = (
        _prepare_document_for_deletion(c, "missing-file", create_files=False)
    )
    _mock_document_sync_locks(monkeypatch)
    monkeypatch.setattr(
        applications_router.vector_store,
        "delete_document",
        lambda document_id: None,
    )

    response = c.delete(
        f"/documents/{document_id}",
        headers=H(token),
    )

    assert response.status_code == 204
    assert main_path.exists() is False
    assert version_path.exists() is False


def test_document_delete_logs_managed_file_cleanup_failure(
    c, monkeypatch, caplog
):
    from pathlib import Path

    from app.database import SessionLocal
    from app.models import Document
    from app.routers import applications as applications_router

    token, document_id, _, _, main_path, version_path = (
        _prepare_document_for_deletion(c, "file-cleanup-error")
    )
    _mock_document_sync_locks(monkeypatch)
    monkeypatch.setattr(
        applications_router.vector_store,
        "delete_document",
        lambda document_id: None,
    )
    original_unlink = Path.unlink

    def fail_for_current_file(path, *args, **kwargs):
        if path == main_path:
            raise PermissionError("File is in use")
        return original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", fail_for_current_file)

    response = c.delete(
        f"/documents/{document_id}",
        headers=H(token),
    )

    assert response.status_code == 204
    assert main_path.is_file()
    assert version_path.exists() is False
    assert str(main_path) in caplog.text
    with SessionLocal() as db:
        assert db.get(Document, document_id) is None

    original_unlink(main_path, missing_ok=True)


def test_delete_waits_for_existing_sync_tasks_and_prevents_late_reindex(
    c, monkeypatch
):
    from app import document_indexing
    from app.database import SessionLocal
    from app.models import Document, VectorSyncTask
    from app.routers import applications as applications_router

    token, document_id, _, task_ids, main_path, version_path = (
        _prepare_document_for_deletion(c, "sync-tasks")
    )
    acquired_ids, released_ids = _mock_document_sync_locks(monkeypatch)
    delete_vectors = MagicMock()
    monkeypatch.setattr(
        applications_router.vector_store,
        "delete_document",
        delete_vectors,
    )

    response = c.delete(
        f"/documents/{document_id}",
        headers=H(token),
    )

    assert response.status_code == 204
    assert set(acquired_ids) == {str(task_id) for task_id in task_ids}
    assert set(released_ids) == set(acquired_ids)
    assert main_path.exists() is False
    assert version_path.exists() is False

    add_chunks = MagicMock()
    monkeypatch.setattr(document_indexing.vector_store, "add_chunks", add_chunks)
    monkeypatch.setattr(
        document_indexing,
        "_try_acquire_task_lock",
        lambda task_id: (True, None),
    )
    monkeypatch.setattr(
        document_indexing,
        "_release_task_lock",
        lambda task_id, connection: None,
    )

    for task_id in task_ids:
        assert document_indexing.process_vector_sync_task(str(task_id)) is False

    add_chunks.assert_not_called()
    delete_vectors.assert_called_once_with(str(document_id))
    with SessionLocal() as db:
        assert db.get(Document, document_id) is None
        assert db.query(VectorSyncTask).filter(
            VectorSyncTask.id.in_(task_ids)
        ).count() == 0


def test_document_delete_returns_conflict_if_sync_task_is_locked(c, monkeypatch):
    from app.database import SessionLocal
    from app.models import Document
    from app.routers import applications as applications_router

    token, document_id, _, _, main_path, version_path = (
        _prepare_document_for_deletion(c, "sync-busy")
    )
    _mock_document_sync_locks(monkeypatch, acquire=False)
    delete_vectors = MagicMock()
    monkeypatch.setattr(
        applications_router.vector_store,
        "delete_document",
        delete_vectors,
    )

    response = c.delete(
        f"/documents/{document_id}",
        headers=H(token),
    )

    assert response.status_code == 409
    delete_vectors.assert_not_called()
    assert main_path.is_file()
    with SessionLocal() as db:
        assert db.get(Document, document_id) is not None
    main_path.unlink(missing_ok=True)
    version_path.unlink(missing_ok=True)


def _override_db_with_session(monkeypatch, db):
    from app.database import get_db
    from app.main import app

    def override_get_db():
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)


def test_document_delete_commit_failure_keeps_database_and_files(
    c, monkeypatch, caplog
):
    from app.database import SessionLocal
    from app.main import app
    from app.models import Document, DocumentVersion, VectorSyncTask
    from app.routers import applications as applications_router

    token, document_id, version_id, task_ids, main_path, version_path = (
        _prepare_document_for_deletion(c, "commit-failure")
    )
    acquired_ids, _ = _mock_document_sync_locks(monkeypatch)
    release_lock = MagicMock()
    monkeypatch.setattr(
        applications_router,
        "release_vector_sync_task_lock",
        release_lock,
    )
    delete_vectors = MagicMock()
    monkeypatch.setattr(
        applications_router.vector_store,
        "delete_document",
        delete_vectors,
    )

    db = SessionLocal()
    failed_commit = MagicMock(side_effect=RuntimeError("PostgreSQL commit failed"))
    monkeypatch.setattr(db, "commit", failed_commit)
    _override_db_with_session(monkeypatch, db)

    response = c.delete(
        f"/documents/{document_id}",
        headers=H(token),
    )

    assert response.status_code == 500
    delete_vectors.assert_called_once_with(str(document_id))
    failed_commit.assert_called_once()
    assert set(acquired_ids) == {str(task_id) for task_id in task_ids}
    assert {call.args[0] for call in release_lock.call_args_list} == set(acquired_ids)
    assert main_path.is_file()
    assert version_path.is_file()
    assert "PostgreSQL deletion failed after vectors were removed" in caplog.text
    assert "PostgreSQL commit failed" in caplog.text

    with SessionLocal() as verify_db:
        assert verify_db.get(Document, document_id) is not None
        assert verify_db.get(DocumentVersion, version_id) is not None
        assert verify_db.query(VectorSyncTask).filter(
            VectorSyncTask.id.in_(task_ids)
        ).count() == len(task_ids)
    main_path.unlink(missing_ok=True)
    version_path.unlink(missing_ok=True)


def test_document_delete_succeeds_when_advisory_lock_release_fails(
    c, monkeypatch, caplog
):
    from app.database import SessionLocal
    from app.models import Document, VectorSyncTask
    from app.routers import applications as applications_router

    token, document_id, _, task_ids, main_path, version_path = (
        _prepare_document_for_deletion(c, "release-failure")
    )
    acquired_ids, _ = _mock_document_sync_locks(monkeypatch)
    monkeypatch.setattr(
        applications_router,
        "release_vector_sync_task_lock",
        MagicMock(side_effect=RuntimeError("Advisory lock release failed")),
    )
    delete_vectors = MagicMock()
    monkeypatch.setattr(
        applications_router.vector_store,
        "delete_document",
        delete_vectors,
    )

    response = c.delete(
        f"/documents/{document_id}",
        headers=H(token),
    )

    assert response.status_code == 204
    assert response.content == b""
    delete_vectors.assert_called_once_with(str(document_id))
    assert set(acquired_ids) == {str(task_id) for task_id in task_ids}
    assert main_path.exists() is False
    assert version_path.exists() is False
    assert "Could not release vector sync lock" in caplog.text
    assert "Advisory lock release failed" in caplog.text

    with SessionLocal() as verify_db:
        assert verify_db.get(Document, document_id) is None
        assert verify_db.query(VectorSyncTask).filter(
            VectorSyncTask.id.in_(task_ids)
        ).count() == 0


def test_document_metadata_update_changes_filename(c):
    from app.database import SessionLocal
    from app.models import Document, DocumentVersion, VectorSyncTask

    token, document_id = _create_document_for_version_upload(c, "metadata-filename")
    with SessionLocal() as db:
        original = db.get(Document, document_id)
        original_file_path = original.file_path
        original_file_size = original.file_size

    response = c.patch(
        f"/documents/{document_id}",
        json={"filename": "diplome-renomme.pdf"},
        headers=H(token),
    )

    assert response.status_code == 200, response.text
    assert response.json()["filename"] == "diplome-renomme.pdf"
    with SessionLocal() as db:
        document = db.get(Document, document_id)
        assert document.filename == "diplome-renomme.pdf"
        assert document.file_path == original_file_path
        assert document.file_size == original_file_size
        assert document.current_version == 1
        assert db.query(DocumentVersion).filter_by(document_id=document_id).count() == 0
        assert db.query(VectorSyncTask).filter_by(document_id=document_id).count() == 0


def test_document_metadata_update_changes_document_type(c):
    from app.database import SessionLocal
    from app.models import Document

    token, document_id = _create_document_for_version_upload(c, "metadata-type")

    response = c.patch(
        f"/documents/{document_id}",
        json={"document_type": "cv"},
        headers=H(token),
    )

    assert response.status_code == 200, response.text
    assert response.json()["document_type"] == "cv"
    with SessionLocal() as db:
        assert db.get(Document, document_id).document_type.value == "cv"


def test_document_metadata_update_accepts_one_field_and_preserves_others(c):
    token, document_id = _create_document_for_version_upload(c, "metadata-partial")

    response = c.patch(
        f"/documents/{document_id}",
        json={"mime_type": "application/x-smartcampus"},
        headers=H(token),
    )

    assert response.status_code == 200, response.text
    assert response.json()["mime_type"] == "application/x-smartcampus"
    assert response.json()["filename"] == "diplome.pdf"
    assert response.json()["document_type"] == "diplome"


def test_document_metadata_update_returns_404_for_missing_document(c):
    token = _admin(c)

    response = c.patch(
        f"/documents/{uuid.uuid4()}",
        json={"filename": "nouveau.pdf"},
        headers=H(token),
    )

    assert response.status_code == 404


def test_document_metadata_update_rejects_another_candidate(c):
    _, document_id = _create_document_for_version_upload(c, "metadata-owner")
    other = _candidate(c, "metadata_update_other@test.tn")

    response = c.patch(
        f"/documents/{document_id}",
        json={"filename": "interdit.pdf"},
        headers=H(other["access_token"]),
    )

    assert response.status_code == 404


def test_admin_can_update_document_metadata(c):
    _, document_id = _create_document_for_version_upload(c, "metadata-admin")
    admin_token = _admin(c)

    response = c.patch(
        f"/documents/{document_id}",
        json={"filename": "admin-renamed.pdf"},
        headers=H(admin_token),
    )

    assert response.status_code == 200, response.text
    assert response.json()["filename"] == "admin-renamed.pdf"


def test_document_metadata_update_rejects_empty_payload(c):
    token, document_id = _create_document_for_version_upload(c, "metadata-empty")

    response = c.patch(
        f"/documents/{document_id}",
        json={},
        headers=H(token),
    )

    assert response.status_code == 422


def test_document_metadata_update_rejects_protected_fields(c):
    from app.database import SessionLocal
    from app.models import Document

    token, document_id = _create_document_for_version_upload(c, "metadata-protected")
    with SessionLocal() as db:
        original = db.get(Document, document_id)
        original_values = {
            "filename": original.filename,
            "file_path": original.file_path,
            "file_size": original.file_size,
            "current_version": original.current_version,
            "is_verified": original.is_verified,
            "application_id": str(original.application_id),
            "user_id": str(original.user_id),
        }

    response = c.patch(
        f"/documents/{document_id}",
        json={
            "filename": "tentative.pdf",
            "file_path": "/outside/forbidden.pdf",
            "file_size": 999999,
            "current_version": 99,
            "is_verified": True,
            "application_id": str(uuid.uuid4()),
            "user_id": str(uuid.uuid4()),
        },
        headers=H(token),
    )

    assert response.status_code == 422
    with SessionLocal() as db:
        document = db.get(Document, document_id)
        assert document.filename == original_values["filename"]
        assert document.file_path == original_values["file_path"]
        assert document.file_size == original_values["file_size"]
        assert document.current_version == original_values["current_version"]
        assert document.is_verified == original_values["is_verified"]
        assert str(document.application_id) == original_values["application_id"]
        assert str(document.user_id) == original_values["user_id"]


def test_document_metadata_update_rejects_invalid_values(c):
    token, document_id = _create_document_for_version_upload(c, "metadata-invalid")
    invalid_payloads = [
        {"filename": ""},
        {"filename": "   "},
        {"filename": "x" * 256},
        {"document_type": "inconnu"},
        {"mime_type": "   "},
        {"mime_type": "x" * 101},
        {"filename": None},
        {"document_type": None},
        {"mime_type": None},
    ]

    for payload in invalid_payloads:
        response = c.patch(
            f"/documents/{document_id}",
            json=payload,
            headers=H(token),
        )
        assert response.status_code == 422, (payload, response.text)


def _create_application_for_checksum_upload(c, suffix):
    admin_token = _admin(c)
    candidate = _candidate(c, f"checksum_{suffix}@test.tn")
    program = c.post(
        "/programs",
        json={
            "slug": f"checksum-{suffix}",
            "institution": "IIT",
            "level": "prepa",
            "name": f"Checksum {suffix}",
        },
        headers=H(admin_token),
    )
    assert program.status_code == 201, program.text
    application = c.post(
        "/applications",
        json={
            "program_id": program.json()["id"],
            "academic_year": "2026-2027",
        },
        headers=H(candidate["access_token"]),
    )
    assert application.status_code == 201, application.text
    return candidate["access_token"], application.json()["id"]


def _upload_initial_document(c, token, application_id, filename, content, mime_type):
    return c.post(
        f"/applications/{application_id}/documents/upload",
        files={"file": (filename, content, mime_type)},
        data={"document_type": "diplome"},
        headers=H(token),
    )


def test_initial_pdf_upload_stores_sha256_checksum(c, monkeypatch):
    import hashlib
    from pathlib import Path

    from app.database import SessionLocal
    from app.models import DocumentVersion
    from app.routers import applications as applications_router

    monkeypatch.setattr(
        applications_router,
        "process_vector_sync_task",
        lambda task_id: None,
    )
    token, application_id = _create_application_for_checksum_upload(c, "initial-pdf")
    content = b"%PDF-1.7\nChecksum PDF content"

    response = _upload_initial_document(
        c, token, application_id, "initial.pdf", content, "application/pdf"
    )

    assert response.status_code == 201, response.text
    file_path = Path(response.json()["file_path"])
    try:
        assert file_path.is_file()
        with SessionLocal() as db:
            version = db.query(DocumentVersion).filter_by(
                document_id=response.json()["id"]
            ).one()
            assert version.sha256_checksum == hashlib.sha256(content).hexdigest()
    finally:
        file_path.unlink(missing_ok=True)


def test_initial_docx_upload_stores_sha256_checksum(c, monkeypatch):
    import hashlib
    from io import BytesIO
    from pathlib import Path

    from docx import Document as WordDocument

    from app.database import SessionLocal
    from app.models import DocumentVersion
    from app.routers import applications as applications_router

    monkeypatch.setattr(
        applications_router,
        "process_vector_sync_task",
        lambda task_id: None,
    )
    token, application_id = _create_application_for_checksum_upload(c, "initial-docx")
    docx = WordDocument()
    docx.add_paragraph("Valid DOCX checksum")
    buffer = BytesIO()
    docx.save(buffer)
    content = buffer.getvalue()

    response = _upload_initial_document(
        c,
        token,
        application_id,
        "initial.docx",
        content,
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )

    assert response.status_code == 201, response.text
    file_path = Path(response.json()["file_path"])
    try:
        assert file_path.is_file()
        with SessionLocal() as db:
            version = db.query(DocumentVersion).filter_by(
                document_id=response.json()["id"]
            ).one()
            assert version.sha256_checksum == hashlib.sha256(content).hexdigest()
    finally:
        file_path.unlink(missing_ok=True)


def test_identical_version_upload_is_ignored_even_if_filename_changes(
    c, monkeypatch
):
    from pathlib import Path

    from app.database import SessionLocal
    from app.models import Document, DocumentVersion, VectorSyncTask
    from app.routers import applications as applications_router

    background_calls = []
    monkeypatch.setattr(
        applications_router,
        "process_vector_sync_task",
        lambda task_id: background_calls.append(task_id),
    )
    token, application_id = _create_application_for_checksum_upload(
        c, "same-content"
    )
    content = b"%PDF-1.7\nunchanged content"
    initial = _upload_initial_document(
        c, token, application_id, "original.pdf", content, "application/pdf"
    )
    assert initial.status_code == 201, initial.text
    original_path = Path(initial.json()["file_path"])
    upload_dir = original_path.parent
    existing_files = set(upload_dir.glob("*"))

    response = c.post(
        f"/documents/{initial.json()['id']}/versions/upload",
        files={"file": ("renamed.pdf", content, "application/pdf")},
        data={"change_summary": "Renommage uniquement"},
        headers=H(token),
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "unchanged"
    assert "identique" in response.json()["message"]
    assert set(upload_dir.glob("*")) == existing_files
    assert len(background_calls) == 1
    with SessionLocal() as db:
        document = db.get(Document, initial.json()["id"])
        assert document.current_version == 1
        assert document.file_path == str(original_path)
        assert document.filename == "original.pdf"
        assert db.query(DocumentVersion).filter_by(
            document_id=document.id
        ).count() == 1
        assert db.query(VectorSyncTask).filter_by(
            document_id=document.id
        ).count() == 1
    original_path.unlink(missing_ok=True)


def test_different_version_upload_stores_checksum_in_version_history(
    c, monkeypatch
):
    import hashlib
    from pathlib import Path

    from app.database import SessionLocal
    from app.models import Document, DocumentVersion
    from app.routers import applications as applications_router

    monkeypatch.setattr(
        applications_router,
        "process_vector_sync_task",
        lambda task_id: None,
    )
    token, application_id = _create_application_for_checksum_upload(
        c, "different-content"
    )
    original_content = b"%PDF-1.7\nfirst content"
    new_content = b"%PDF-1.7\nsecond content"
    initial = _upload_initial_document(
        c, token, application_id, "document.pdf", original_content, "application/pdf"
    )
    assert initial.status_code == 201, initial.text
    original_path = Path(initial.json()["file_path"])

    response = c.post(
        f"/documents/{initial.json()['id']}/versions/upload",
        files={"file": ("document-v2.pdf", new_content, "application/pdf")},
        data={"change_summary": "Contenu modifié"},
        headers=H(token),
    )

    assert response.status_code == 201, response.text
    new_path = Path(response.json()["file_path"])
    try:
        assert response.json()["version_number"] == 2
        assert response.json()["sha256_checksum"] == hashlib.sha256(
            new_content
        ).hexdigest()
        with SessionLocal() as db:
            document = db.get(Document, initial.json()["id"])
            versions = (
                db.query(DocumentVersion)
                .filter_by(document_id=document.id)
                .order_by(DocumentVersion.version_number)
                .all()
            )
            assert document.current_version == 2
            assert [version.sha256_checksum for version in versions] == [
                hashlib.sha256(original_content).hexdigest(),
                hashlib.sha256(new_content).hexdigest(),
            ]
    finally:
        original_path.unlink(missing_ok=True)
        new_path.unlink(missing_ok=True)


def test_same_size_different_content_is_a_new_version(c, monkeypatch):
    import hashlib
    from pathlib import Path

    from app.database import SessionLocal
    from app.models import Document
    from app.routers import applications as applications_router

    monkeypatch.setattr(
        applications_router,
        "process_vector_sync_task",
        lambda task_id: None,
    )
    token, application_id = _create_application_for_checksum_upload(
        c, "same-size-different"
    )
    original_content = b"%PDF-1.7\nalpha"
    new_content = b"%PDF-1.7\nbravo"
    assert len(original_content) == len(new_content)
    initial = _upload_initial_document(
        c, token, application_id, "same-size.pdf", original_content, "application/pdf"
    )
    assert initial.status_code == 201, initial.text
    original_path = Path(initial.json()["file_path"])

    response = c.post(
        f"/documents/{initial.json()['id']}/versions/upload",
        files={"file": ("same-size-v2.pdf", new_content, "application/pdf")},
        data={"change_summary": "Même taille, contenu différent"},
        headers=H(token),
    )

    assert response.status_code == 201, response.text
    new_path = Path(response.json()["file_path"])
    try:
        assert response.json()["version_number"] == 2
        assert response.json()["sha256_checksum"] == hashlib.sha256(
            new_content
        ).hexdigest()
        assert hashlib.sha256(original_content).hexdigest() != response.json()[
            "sha256_checksum"
        ]
        with SessionLocal() as db:
            assert db.get(Document, initial.json()["id"]).current_version == 2
    finally:
        original_path.unlink(missing_ok=True)
        new_path.unlink(missing_ok=True)


def test_legacy_null_checksum_is_compared_using_managed_file(c, monkeypatch):
    from pathlib import Path

    from app.database import SessionLocal
    from app.models import DocumentVersion, VectorSyncTask
    from app.routers import applications as applications_router

    monkeypatch.setattr(
        applications_router,
        "process_vector_sync_task",
        lambda task_id: None,
    )
    token, application_id = _create_application_for_checksum_upload(
        c, "legacy-null-checksum"
    )
    content = b"%PDF-1.7\nlegacy file"
    initial = _upload_initial_document(
        c, token, application_id, "legacy.pdf", content, "application/pdf"
    )
    assert initial.status_code == 201, initial.text
    path = Path(initial.json()["file_path"])
    with SessionLocal() as db:
        version = db.query(DocumentVersion).filter_by(
            document_id=initial.json()["id"]
        ).one()
        version.sha256_checksum = None
        db.commit()

    response = c.post(
        f"/documents/{initial.json()['id']}/versions/upload",
        files={"file": ("legacy-copy.pdf", content, "application/pdf")},
        data={"change_summary": "Comparaison historique"},
        headers=H(token),
    )

    assert response.status_code == 200, response.text
    with SessionLocal() as db:
        assert db.query(DocumentVersion).filter_by(
            document_id=initial.json()["id"]
        ).count() == 1
        assert db.query(VectorSyncTask).filter_by(
            document_id=initial.json()["id"]
        ).count() == 1
    path.unlink(missing_ok=True)


def test_legacy_null_checksum_without_managed_file_is_not_a_false_match(
    c, monkeypatch
):
    import hashlib
    from pathlib import Path

    from app.database import SessionLocal
    from app.models import DocumentVersion
    from app.routers import applications as applications_router

    monkeypatch.setattr(
        applications_router,
        "process_vector_sync_task",
        lambda task_id: None,
    )
    token, application_id = _create_application_for_checksum_upload(
        c, "legacy-missing-file"
    )
    content = b"%PDF-1.7\nsame bytes"
    initial = _upload_initial_document(
        c, token, application_id, "legacy-missing.pdf", content, "application/pdf"
    )
    assert initial.status_code == 201, initial.text
    original_path = Path(initial.json()["file_path"])
    with SessionLocal() as db:
        version = db.query(DocumentVersion).filter_by(
            document_id=initial.json()["id"]
        ).one()
        version.sha256_checksum = None
        version.file_path = str(original_path.parent.parent / "outside.pdf")
        db.commit()

    response = c.post(
        f"/documents/{initial.json()['id']}/versions/upload",
        files={"file": ("same-bytes.pdf", content, "application/pdf")},
        data={"change_summary": "Historique sans checksum accessible"},
        headers=H(token),
    )

    assert response.status_code == 201, response.text
    new_path = Path(response.json()["file_path"])
    try:
        assert response.json()["version_number"] == 2
        assert response.json()["sha256_checksum"] == hashlib.sha256(content).hexdigest()
    finally:
        original_path.unlink(missing_ok=True)
        new_path.unlink(missing_ok=True)


def test_version_upload_commit_failure_rolls_back_and_removes_new_file(
    c, monkeypatch, caplog
):
    from pathlib import Path

    from app.database import SessionLocal
    from app.models import Document, DocumentVersion, VectorSyncTask
    from app.routers import applications as applications_router

    background_calls = []
    monkeypatch.setattr(
        applications_router,
        "process_vector_sync_task",
        lambda task_id: background_calls.append(task_id),
    )
    token, application_id = _create_application_for_checksum_upload(
        c, "version-commit-failure"
    )
    initial = _upload_initial_document(
        c,
        token,
        application_id,
        "before-failure.pdf",
        b"%PDF-1.7\nexisting",
        "application/pdf",
    )
    assert initial.status_code == 201, initial.text
    upload_dir = Path(initial.json()["file_path"]).parent
    existing_files = set(upload_dir.glob("*"))

    db = SessionLocal()
    failed_commit = MagicMock(side_effect=RuntimeError("PostgreSQL commit failed"))
    monkeypatch.setattr(db, "commit", failed_commit)
    _override_db_with_session(monkeypatch, db)

    response = c.post(
        f"/documents/{initial.json()['id']}/versions/upload",
        files={"file": ("after-failure.pdf", b"%PDF-1.7\nnew version", "application/pdf")},
        data={"change_summary": "Commit échoué"},
        headers=H(token),
    )

    assert response.status_code == 500, response.text
    failed_commit.assert_called_once()
    assert set(upload_dir.glob("*")) == existing_files
    assert len(background_calls) == 1
    assert "Failed to save uploaded document version" in caplog.text
    with SessionLocal() as verify_db:
        document = verify_db.get(Document, initial.json()["id"])
        assert document.current_version == 1
        assert document.file_path == initial.json()["file_path"]
        assert verify_db.query(DocumentVersion).filter_by(
            document_id=document.id
        ).count() == 1
        assert verify_db.query(VectorSyncTask).filter_by(
            document_id=document.id
        ).count() == 1


def test_admin_can_upload_document_version_with_checksum(c, monkeypatch):
    import hashlib
    from pathlib import Path

    from app.routers import applications as applications_router

    monkeypatch.setattr(
        applications_router,
        "process_vector_sync_task",
        lambda task_id: None,
    )
    owner_token, application_id = _create_application_for_checksum_upload(
        c, "admin-upload"
    )
    initial = _upload_initial_document(
        c,
        owner_token,
        application_id,
        "admin-original.pdf",
        b"%PDF-1.7\noriginal",
        "application/pdf",
    )
    assert initial.status_code == 201, initial.text
    content = b"%PDF-1.7\nadmin version"
    response = c.post(
        f"/documents/{initial.json()['id']}/versions/upload",
        files={"file": ("admin-v2.pdf", content, "application/pdf")},
        data={"change_summary": "Version administrateur"},
        headers=H(_admin(c)),
    )

    assert response.status_code == 201, response.text
    uploaded_path = Path(response.json()["file_path"])
    assert response.json()["sha256_checksum"] == hashlib.sha256(content).hexdigest()
    initial_path = Path(initial.json()["file_path"])
    initial_path.unlink(missing_ok=True)
    uploaded_path.unlink(missing_ok=True)


def test_legacy_version_endpoint_hashes_only_managed_existing_files(c, tmp_path):
    import hashlib
    from pathlib import Path

    from app.database import SessionLocal
    from app.models import DocumentVersion

    token, document_id = _create_document_for_version_upload(c, "legacy-version-hash")
    upload_dir = Path(__file__).resolve().parents[1] / "data" / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    managed_file = upload_dir / f"legacy-{uuid.uuid4().hex}.pdf"
    content = b"%PDF-1.7\nlegacy endpoint"
    managed_file.write_bytes(content)
    try:
        response = c.post(
            f"/documents/{document_id}/versions",
            json={
                "file_path": str(managed_file),
                "file_size": len(content),
                "change_summary": "Version historique",
            },
            headers=H(token),
        )
        assert response.status_code == 201, response.text
        assert response.json()["sha256_checksum"] == hashlib.sha256(
            content
        ).hexdigest()
        with SessionLocal() as db:
            version = db.query(DocumentVersion).filter_by(
                document_id=document_id
            ).one()
            assert version.sha256_checksum == hashlib.sha256(content).hexdigest()

        external_file = tmp_path / "outside.pdf"
        external_file.write_bytes(content)
        rejected = c.post(
            f"/documents/{document_id}/versions",
            json={
                "file_path": str(external_file),
                "file_size": len(content),
                "change_summary": "Chemin externe",
            },
            headers=H(token),
        )
        assert rejected.status_code == 400
        with SessionLocal() as db:
            assert db.query(DocumentVersion).filter_by(
                document_id=document_id
            ).count() == 1
    finally:
        managed_file.unlink(missing_ok=True)
