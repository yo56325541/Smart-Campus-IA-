"""Finalisation : SA-68 (confirmations, rappels et historique du dossier) et base vectorielle dense (pgvector)."""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import numpy as np

from app import doc_sync, embeddings, notifications, vector_store
from app.config import settings
from app.database import SessionLocal
from app.models import DocumentChunk, Notification

from .conftest import ADMIN, H


def _admin(c):
    return c.post("/auth/login", json=ADMIN).json()["access_token"]


def _candidate(c, email):
    r = c.post("/auth/register", json={"email": email, "password": "Password123!", "full_name": "Rim Test"})
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


def _submitted(c, adm, tok, slug):
    prog = c.post("/programs", headers=H(adm), json={"slug": slug, "institution": "IIT", "level": "licence",
                                                    "name": f"Licence {slug}", "duration_years": 3}).json()
    app_id = c.post("/applications", json={"program_id": prog["id"], "academic_year": "2027-2028"},
                    headers=H(tok)).json()["id"]
    assert c.post(f"/applications/{app_id}/submit", headers=H(tok)).status_code == 200
    return app_id


# ---------------------------------------------------------------------------
# SA-68
# ---------------------------------------------------------------------------
def test_booking_sends_confirmation_schedules_reminder_and_cancel_notifies(c):
    adm = _admin(c)
    tok = _candidate(c, "sa68.rdv@test.tn")
    app_id = _submitted(c, adm, tok, "licence-sa68-rdv")
    start = (datetime.now(timezone.utc) + timedelta(days=3)).replace(hour=9, minute=0, second=0, microsecond=0)
    slot = c.post("/interview-slots", headers=H(adm), json={"slots": [
        {"starts_at": start.isoformat(), "location_or_link": "https://meet.example/sa68"}]}).json()[0]
    assert c.post(f"/applications/{app_id}/interview/book", json={"slot_id": slot["id"]},
                  headers=H(tok)).status_code == 201

    inbox = c.get("/users/me/notifications", headers=H(tok)).json()
    confirmation = next(n for n in inbox if n["kind"] == "confirmation_rdv")
    assert confirmation["status"] == "envoye" and confirmation["channel"] == "demo"
    # 09:00 UTC = 10:00 à Tunis (UTC+1) : le fuseau est indiqué et appliqué
    assert "à 10:00 (heure de Tunis)" in confirmation["body"] and "https://meet.example/sa68" in confirmation["body"]
    assert "pièce d'identité" in confirmation["body"]
    log = c.get("/admin/notifications", headers=H(adm)).json()
    reminder = next(n for n in log if n["kind"] == "rappel_rdv" and n["application_id"] == app_id)
    assert reminder["status"] == "en_attente"
    expected = start - timedelta(hours=settings.interview_reminder_hours)
    assert abs(datetime.fromisoformat(reminder["scheduled_for"]) - expected) < timedelta(seconds=1)
    assert all(n["kind"] != "rappel_rdv" for n in inbox)  # pas encore envoyé : invisible pour le candidat

    # Échéance atteinte : le rappel est envoyé
    with SessionLocal() as db:
        db.get(Notification, reminder["id"]).scheduled_for = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    assert c.post("/admin/notifications/dispatch", headers=H(adm)).json()["sent"] >= 1
    inbox = c.get("/users/me/notifications", headers=H(tok)).json()
    assert any(n["kind"] == "rappel_rdv" and n["status"] == "envoye" for n in inbox)

    # Nouvelle réservation puis annulation : le rappel programmé est annulé, l'annulation est notifiée
    c.post(f"/applications/{app_id}/interview/cancel", headers=H(tok))
    slot2 = c.post("/interview-slots", headers=H(adm), json={"slots": [
        {"starts_at": (start + timedelta(days=1)).isoformat()}]}).json()[0]
    c.post(f"/applications/{app_id}/interview/book", json={"slot_id": slot2["id"]}, headers=H(tok))
    c.post(f"/applications/{app_id}/interview/cancel", headers=H(tok))
    log = [n for n in c.get("/admin/notifications", headers=H(adm)).json() if n["application_id"] == app_id]
    assert [n["status"] for n in log if n["kind"] == "rappel_rdv" and n["status"] != "envoye"] == ["annule"]
    assert sum(n["kind"] == "annulation_rdv" for n in log) == 2


def test_status_history_and_status_notification(c):
    adm = _admin(c)
    tok = _candidate(c, "sa68.statut@test.tn")
    other = _candidate(c, "sa68.autre@test.tn")
    app_id = _submitted(c, adm, tok, "licence-sa68-statut")
    r = c.patch(f"/applications/{app_id}/status", json={"status": "under_review"}, headers=H(adm))
    assert r.status_code == 200
    history = c.get(f"/applications/{app_id}/history", headers=H(tok)).json()
    assert [(h["old_status"], h["new_status"]) for h in history] == [
        (None, "draft"), ("draft", "submitted"), ("submitted", "under_review")]
    assert c.get(f"/applications/{app_id}/history", headers=H(other)).status_code == 404
    inbox = c.get("/users/me/notifications", headers=H(tok)).json()
    assert any(n["kind"] == "statut" and "en cours d'examen" in n["subject"] for n in inbox)
    # Le journal d'envoi est réservé au personnel des entretiens
    assert c.get("/admin/notifications", headers=H(tok)).status_code == 403
    assert c.post("/admin/notifications/dispatch", headers=H(tok)).status_code == 403


def test_agent_shows_tunis_time():
    from app.agent import fr_date
    assert fr_date(datetime(2026, 12, 4, 9, 0, tzinfo=timezone.utc)) == "vendredi 4 décembre 2026 à 10:00 (heure de Tunis)"


# ---------------------------------------------------------------------------
# Base vectorielle dense : embeddings stockés avec pgvector, recherche par similarité cosinus
# ---------------------------------------------------------------------------
def test_production_embedder_is_the_dense_multilingual_model():
    from app.config import Settings
    s = Settings()
    assert Settings.model_fields["embedding_backend"].default == "ollama"
    assert Settings.model_fields["ollama_embed_model"].default == "qwen3-embedding:0.6b"
    with patch.object(settings, "embedding_backend", "ollama"):
        assert isinstance(embeddings.get_embedder(), embeddings.OllamaEmbedder)
    assert s is not None


def test_chunks_are_stored_as_pgvector_and_searched_by_cosine_similarity(c):
    from sqlalchemy import text
    with SessionLocal() as db:
        assert db.execute(text("SELECT pg_typeof(embedding)::text FROM document_chunks LIMIT 1")).scalar() == "vector"
        assert db.execute(text("SELECT count(*) FROM pg_indexes WHERE tablename = 'document_chunks' "
                               "AND indexdef ILIKE '%hnsw%vector_cosine_ops%'")).scalar() >= 1
        hits = vector_store.search(db, "travailler dans la cybersécurité", k=3)
        assert hits[0].slug == "licence-reseaux-cybersecurite-iit"
        assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)
        only = vector_store.search(db, "travailler dans la cybersécurité", k=5, slugs=["licence-big-data-iit"],
                                   min_score=-1.0)
        assert only and {h.slug for h in only} == {"licence-big-data-iit"}
        assert all(h.institution == "ISB" for h in vector_store.search(db, "frais", k=5, institution="ISB"))


def test_embedding_service_down_gives_no_results_and_no_lexical_fallback(c):
    def down(self, texts):
        raise embeddings.EmbeddingError("Ollama arrêté")
    with patch.object(embeddings.LocalEmbedder, "embed", down):
        with SessionLocal() as db:
            assert vector_store.search(db, "travailler dans la cybersécurité", k=1) == []


def test_cleanup_script_removes_only_test_accounts(c):
    """Le script de nettoyage, exécuté sur la base de TEST : simulation sans effet, puis suppression limitée aux
    comptes @test.tn / @test.local (un compte réel @gmail.com et l'administrateur restent intacts)."""
    import os
    import subprocess
    import sys

    from app.models import User
    real = c.post("/auth/register", json={"email": "vrai.candidat.nettoyage@gmail.com", "password": "Password123!"})
    assert real.status_code == 201
    _candidate(c, "jetable.nettoyage@test.tn")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    run = lambda *a: subprocess.run([sys.executable, "-X", "utf8", "scripts/cleanup_test_data.py", *a], cwd=root,
                                    capture_output=True, text=True, env=os.environ.copy(), timeout=120)
    dry = run()
    assert dry.returncode == 0 and "SIMULATION" in dry.stdout and "jetable.nettoyage@test.tn" in dry.stdout
    with SessionLocal() as db:
        assert db.query(User).filter(User.email == "jetable.nettoyage@test.tn").count() == 1
    applied = run("--apply")
    assert applied.returncode == 0, applied.stderr
    with SessionLocal() as db:
        assert db.query(User).filter(User.email.like("%@test.tn")).count() == 0
        assert db.query(User).filter(User.email == "vrai.candidat.nettoyage@gmail.com").count() == 1
        assert db.query(User).filter(User.email == ADMIN["email"]).count() == 1
