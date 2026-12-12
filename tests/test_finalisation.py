"""Finalisation : SA-68 (confirmations, rappels et historique du dossier) et embeddings hybrides."""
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
# Embeddings hybrides
# ---------------------------------------------------------------------------
class _FakeOllama(embeddings.OllamaEmbedder):
    """Remplace Ollama : vecteurs déterministes (dimension 64), sans préfixe de tâche (modèle non nomic)."""

    def __init__(self, model=None):
        super().__init__("fake-embed")

    def embed(self, texts):
        return embeddings.LocalEmbedder(64).embed(texts)


def test_hybrid_embedder_combines_both_similarities():
    with patch.object(embeddings, "OllamaEmbedder", _FakeOllama):
        h = embeddings.HybridEmbedder(weight=0.35)
        a, b = h.embed_documents(["licence informatique réseaux"]), h.embed_queries(["réseaux informatiques"])
    assert a.shape == (1, settings.embedding_dimensions + 64)
    la, lb = embeddings.LocalEmbedder().embed(["licence informatique réseaux"]), embeddings.LocalEmbedder().embed(["réseaux informatiques"])
    oa, ob = embeddings.LocalEmbedder(64).embed(["licence informatique réseaux"]), embeddings.LocalEmbedder(64).embed(["réseaux informatiques"])
    assert np.isclose(float(a[0] @ b[0]), 0.35 * float(la[0] @ lb[0]) + 0.65 * float(oa[0] @ ob[0]), atol=1e-5)


def test_switching_to_hybrid_keeps_a_working_local_index(c, monkeypatch):
    with SessionLocal() as db:
        before = vector_store.search(db, "travailler dans la cybersécurité", k=1)
    assert before and before[0].slug == "licence-reseaux-cybersecurite-iit"
    monkeypatch.setattr(settings, "embedding_backend", "hybrid")
    with patch.object(embeddings, "OllamaEmbedder", _FakeOllama):
        with SessionLocal() as db:
            report = doc_sync.run_sync(db)
            assert report.indexed >= 41 and report.failed == 0  # changement de modèle détecté : réindexation
            models = {m for (m,) in db.query(DocumentChunk.embedding_model).distinct()}
            assert any(m.startswith("hybrid-") for m in models) and embeddings.LocalEmbedder().name in models
            hits = vector_store.search(db, "travailler dans la cybersécurité", k=1)
            assert hits[0].slug == "licence-reseaux-cybersecurite-iit"

    # Ollama indisponible : la recherche bascule sur l'index local au lieu d'échouer
    def down(self, texts):
        raise embeddings.EmbeddingError("Ollama arrêté")
    with patch.object(embeddings.OllamaEmbedder, "embed", down):
        with SessionLocal() as db:
            hits = vector_store.search(db, "travailler dans la cybersécurité", k=1)
    assert hits and hits[0].slug == "licence-reseaux-cybersecurite-iit"
    vector_store.invalidate()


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
