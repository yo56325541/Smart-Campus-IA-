"""Socle technique SA-40 à SA-77 : documents officiels (API, dépôt, extraction), découpage et embeddings, base
vectorielle et synchronisation, pré-analyse des équivalences, créneaux d'entretien, entretien de compétences et
orchestration de l'agent. Ollama est simulé ; les embeddings utilisent le backend local (hors ligne)."""
import io
import json
import zipfile
import zlib
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import httpx
import numpy as np

from app import doc_sync, embeddings, vector_store
from app.database import SessionLocal
from app.equivalence_analysis import analyze, parse_level
from app.models import OfficialDocument, Program, VectorSyncStatus, VectorSyncTask
from app.text_extraction import extract_text

from .conftest import ADMIN, H

ANSWER = "Réponse du modèle [licence-informatique-presentation-generale-iit]."


@contextmanager
def fake_ollama(answer=ANSWER):
    calls = {"n": 0}

    def post(_self, url, json=None, headers=None):
        calls["n"] += 1
        return httpx.Response(200, json={"message": {"content": answer}}, request=httpx.Request("POST", url))

    @contextmanager
    def stream(_self, method, url, json=None, headers=None):
        calls["n"] += 1
        import json as _json
        body = "\n".join(_json.dumps(x) for x in [{"message": {"content": answer}}, {"done": True}])
        yield httpx.Response(200, content=body.encode(), request=httpx.Request(method, url))

    with patch.object(httpx.Client, "post", post), patch.object(httpx.Client, "stream", stream):
        yield calls


def _admin(c):
    return c.post("/auth/login", json=ADMIN).json()["access_token"]


def _candidate(c, email, session=None):
    r = c.post("/auth/register", json={"email": email, "password": "Password123!", "full_name": "Lina Test"},
               headers=H(session=session))
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


def _simple_pdf(text: str) -> bytes:
    """PDF minimal valide (police standard, chaîne littérale) pour tester l'extraction."""
    content = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    stream = zlib.compress(content)
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> "
            b"/Contents 4 0 R >>",
            b"<< /Length " + str(len(stream)).encode() + b" /Filter /FlateDecode >>\nstream\n" + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out = b"%PDF-1.4\n"
    for i, o in enumerate(objs, 1):
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    return out + b"trailer << /Root 1 0 R >>\n%%EOF"


def _docx(text: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", f'<w:document><w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p>'
                                        f'<w:p><w:r><w:t>Deuxième paragraphe.</w:t></w:r></w:p></w:body></w:document>')
    return buf.getvalue()


# ---------------------------------------------------------------------------
# SA-44 Extraction
# ---------------------------------------------------------------------------
def test_text_extraction_formats():
    pdf = extract_text(_simple_pdf("Frais de la licence : 667 DT par mois, inscription 800 DT."), "fiche.pdf")
    assert pdf.status == "ok" and "667 DT" in pdf.text
    docx = extract_text(_docx("Licence en droit privé, admission sur dossier."), "fiche.docx")
    assert docx.status == "ok" and "droit privé" in docx.text and "Deuxième" in docx.text
    page = extract_text(b"<html><head><script>x()</script></head><body><h1>Marketing</h1>"
                        b"<p>Debouches : CRM Manager &amp; Social Media Manager.</p></body></html>", "page.html")
    assert page.status == "ok" and "CRM Manager & Social" in page.text and "x()" not in page.text
    assert extract_text("Texte accentué : réseaux et sécurité informatique.".encode("cp1252"), "a.txt").status == "ok"
    assert extract_text(b"abc", "image.xyz").status == "format_non_supporte"
    assert extract_text(b"%PDF-1.4 corrompu", "x.pdf").status in ("vide", "echec")


# ---------------------------------------------------------------------------
# SA-45 Découpage et embeddings
# ---------------------------------------------------------------------------
def test_chunking_and_local_embeddings():
    text = " ".join(f"Phrase numéro {i} sur la formation en informatique et ses modules." for i in range(40))
    chunks = embeddings.chunk_text(text, title="Licence Informatique", max_chars=300, overlap=60)
    assert len(chunks) > 3 and all(c.startswith("Licence Informatique — ") for c in chunks)
    assert all(len(c) <= 300 + len("Licence Informatique — ") for c in chunks)
    assert embeddings.chunk_text("   ") == []
    emb = embeddings.LocalEmbedder(256)
    v = emb.embed(["frais de la licence informatique", "frais de la licence informatique",
                   "les frais de licence en informatique", "droit pénal et magistrature"])
    assert v.shape == (4, 256) and np.allclose(np.linalg.norm(v, axis=1), 1, atol=1e-5)
    assert np.allclose(v[0], v[1])  # déterministe
    assert v[0] @ v[2] > v[0] @ v[3]  # sens proche > sens éloigné


def test_database_corpus_is_identical_to_historic_json(c):
    with SessionLocal() as db:
        corpus = doc_sync.corpus_dicts(db)
    with open(doc_sync.CORPUS_JSON, encoding="utf-8") as f:
        assert corpus == json.load(f)


# ---------------------------------------------------------------------------
# SA-41 / 42 / 46 / 47 / 48 / 49 / 50 Documents officiels et base vectorielle
# ---------------------------------------------------------------------------
def test_official_document_lifecycle_is_indexed_and_used_by_the_chatbot(c):
    adm = _admin(c)
    body = {"slug": "licence-test-robotique-iit", "title": "Licence test robotique", "institution": "IIT",
            "content": "Licence de test en robotique sous-marine et drones autonomes. Frais : 999 DT par an. "
                       "Débouchés : pilote de drones sous-marins, technicien robotique marine."}
    assert c.post("/official-documents", json=body).status_code == 401
    r = c.post("/official-documents", json=body, headers=H(adm))
    assert r.status_code == 201, r.text
    assert r.json()["version"] == 1
    # Indexé en arrière-plan juste après la réponse
    assert c.get(f"/official-documents/{body['slug']}").json()["is_indexed"] is True
    chunks = c.get(f"/official-documents/{body['slug']}/chunks", headers=H(adm)).json()
    assert chunks and "sous-marine" in chunks[0]["text"] and chunks[0]["embedding_model"].startswith("local-hashing")
    # Le chatbot (corpus RAG) et la recherche sémantique voient le nouveau document
    from app.services_llm import get_rag_corpus
    assert any(d["document_id"] == body["slug"] for d in get_rag_corpus())
    hits = c.get("/rag/search", params={"q": "drones sous-marins"}).json()
    assert hits[0]["slug"] == body["slug"]

    # Modification : nouvelle version, réindexée
    r = c.patch(f"/official-documents/{body['slug']}", headers=H(adm),
                json={"content": body["content"].replace("999 DT", "1 111 DT")})
    assert r.json()["version"] == 2
    assert c.get(f"/official-documents/{body['slug']}").json()["is_indexed"] is True
    chunks = c.get(f"/official-documents/{body['slug']}/chunks", headers=H(adm)).json()
    assert "1 111 DT" in chunks[0]["text"] and "999 DT" not in chunks[0]["text"]

    # Dépublication : retiré du chatbot et de la base vectorielle
    c.post(f"/official-documents/{body['slug']}/unpublish", headers=H(adm))
    assert c.get(f"/official-documents/{body['slug']}/chunks", headers=H(adm)).json() == []
    assert not any(d["document_id"] == body["slug"] for d in get_rag_corpus())
    assert all(h["slug"] != body["slug"] for h in c.get("/rag/search", params={"q": "drones sous-marins"}).json())
    assert c.get(f"/official-documents/{body['slug']}").status_code == 404  # invisible pour le public
    c.post(f"/official-documents/{body['slug']}/publish", headers=H(adm))
    assert c.get(f"/official-documents/{body['slug']}/chunks", headers=H(adm)).json()

    # Suppression traçable
    assert c.delete(f"/official-documents/{body['slug']}", headers=H(adm)).status_code == 204
    assert c.get(f"/official-documents/{body['slug']}").status_code == 404
    status = c.get("/admin/vector-sync/status", headers=H(adm)).json()
    assert status["pending_changes"] == [] and status["indexed"] >= 41


def test_upload_extracts_text_stores_file_and_rejects_bad_files(c):
    adm = _admin(c)
    pdf = _simple_pdf("Licence test energie marine : frais 432 DT par mois, inscription 800 DT.")
    form = {"slug": "licence-test-energie-iit", "title": "Licence test énergie marine", "institution": "iit"}
    r = c.post("/official-documents/upload", headers=H(adm), data=form,
               files={"file": ("fiche énergie.pdf", pdf, "application/pdf")})
    assert r.status_code == 201, r.text
    doc = r.json()
    assert "432 DT" in doc["content"] and doc["extraction_status"] == "ok (pdf)" and doc["institution"] == "IIT"
    assert doc["original_filename"] == "fiche_energie.pdf" and doc["file_size"] == len(pdf)
    assert c.get(f"/official-documents/{form['slug']}").json()["is_indexed"] is True
    file = c.get(f"/official-documents/{form['slug']}/file", headers=H(adm))
    assert file.status_code == 200 and file.content == pdf
    # Nouveau dépôt sur le même identifiant = nouvelle version
    r = c.post("/official-documents/upload", headers=H(adm), data=form,
               files={"file": ("fiche.txt", "Licence test énergie marine : frais 500 DT par mois.".encode(), "text/plain")})
    assert r.json()["version"] == 2 and "500 DT" in r.json()["content"]
    # Fichiers refusés
    bad = c.post("/official-documents/upload", headers=H(adm), data=form,
                 files={"file": ("virus.exe", b"MZ....", "application/octet-stream")})
    assert bad.status_code == 422
    fake = c.post("/official-documents/upload", headers=H(adm), data=form,
                  files={"file": ("faux.pdf", b"pas un pdf", "application/pdf")})
    assert fake.status_code == 422
    c.delete(f"/official-documents/{form['slug']}", headers=H(adm))


def test_sync_errors_are_recorded_retried_and_superseded_versions_skipped(c):
    adm = _admin(c)
    slug = "licence-test-erreurs-isb"
    with SessionLocal() as db:
        doc = OfficialDocument(slug=slug, title="Licence test erreurs", institution="ISB",
                               content="Licence test pour la gestion des erreurs d'indexation vectorielle.", position=999)
        doc.content_hash = doc_sync.doc_hash(doc)
        db.add(doc)
        db.commit()

    class Broken:
        name = "local-hashing-v2-512"

        def embed_documents(self, texts):
            raise embeddings.EmbeddingError("service d'embeddings indisponible")

    with patch("app.doc_sync.get_embedder", return_value=Broken()):
        r = c.post("/admin/vector-sync/run", headers=H(adm)).json()
    assert r["failed"] == 1 and "indisponible" in r["errors"][0]
    with SessionLocal() as db:
        doc = db.query(OfficialDocument).filter_by(slug=slug).one()
        task = db.query(VectorSyncTask).filter_by(official_document_id=doc.id).one()
        assert task.status == VectorSyncStatus.failed and "indisponible" in task.error_message and task.attempts == 1
        assert doc.indexed_hash is None
    # Service rétabli : la tâche en échec est relancée et réussit
    r = c.post("/admin/vector-sync/run", headers=H(adm)).json()
    assert r["indexed"] == 1 and r["failed"] == 0
    with SessionLocal() as db:
        doc = db.query(OfficialDocument).filter_by(slug=slug).one()
        assert doc.indexed_hash == doc.content_hash
        # Tâche dépassée : le contenu a changé depuis sa création → ignorée, la nouvelle version est indexée
        stale = VectorSyncTask(official_document_id=doc.id, status=VectorSyncStatus.pending, content_hash="ancien")
        db.add(stale)
        db.commit()
        rep = doc_sync.process_pending(db)
        assert rep.skipped == 1
        db.refresh(stale)
        assert "plus récente" in stale.error_message
        db.delete(doc)
        db.commit()
    vector_store.invalidate()


def test_semantic_fallback_finds_documents_for_paraphrases():
    from app.services_llm import nlu_index, semantic_documents
    with SessionLocal() as db:
        docs = semantic_documents(db, "je veux travailler dans la cybersécurité", nlu_index())
    assert docs and docs[0]["document_id"] == "licence-reseaux-cybersecurite-iit"


# ---------------------------------------------------------------------------
# SA-69 Pré-analyse des équivalences
# ---------------------------------------------------------------------------
def test_equivalence_rules():
    assert parse_level("1ère année Cycle Ingénieur") == "ING1" and parse_level("L2") == "L2"
    assert parse_level("2e année licence") == "L2" and parse_level("1re année master") == "M1"
    master = Program(slug="m", name="Master Business Analytics", level="master", description="data et analyse",
                     careers="Data Analyst")
    good = analyze(master, "Licence en informatique de gestion (data)", "ISG Tunis", "Tunisie", "M1")
    assert good["verdict"] == "favorable" and good["score"] >= 70
    licence = Program(slug="l", name="Licence en Droit Privé", level="licence", description="droit civil", careers="")
    bad = analyze(licence, "Baccalauréat sciences", "Lycée", "France", "3e année licence")
    assert bad["verdict"] == "defavorable" and any("étranger" in x for x in bad["checks"])
    assert "commission" in bad["disclaimer"]


def test_equivalence_request_stores_pre_analysis(c):
    adm = _admin(c)
    prog = c.post("/programs", headers=H(adm), json={"slug": "master-test-eq", "institution": "ISB", "level": "master",
                                                    "name": "Master test finance", "duration_years": 2}).json()
    tok = _candidate(c, "equivalence.socle@test.tn")
    body = {"target_program_id": prog["id"], "source_diploma": "Licence en finance", "source_institution": "IHEC",
            "source_country": "Tunisie", "requested_level": "1re année master"}
    preview = c.post("/equivalences/pre-analysis", json=body, headers=H(tok)).json()
    assert preview["verdict"] == "favorable"
    eq = c.post("/equivalences", json=body, headers=H(tok)).json()
    assert eq["pre_analysis"]["verdict"] == "favorable" and eq["pre_analysis"]["reasons"]


# ---------------------------------------------------------------------------
# SA-73 Créneaux et réservation
# ---------------------------------------------------------------------------
def _submitted_application(c, adm, tok, slug):
    prog = c.post("/programs", headers=H(adm), json={"slug": slug, "institution": "IIT", "level": "licence",
                                                    "name": f"Licence {slug}", "duration_years": 3}).json()
    app_id = c.post("/applications", json={"program_id": prog["id"], "academic_year": "2027-2028"},
                    headers=H(tok)).json()["id"]
    return app_id


def test_candidate_books_and_cancels_an_interview_slot(c):
    adm = _admin(c)
    tok = _candidate(c, "slots.a@test.tn")
    tok_b = _candidate(c, "slots.b@test.tn")
    start = datetime.now(timezone.utc) + timedelta(days=5)
    assert c.post("/interview-slots", json={"slots": [{"starts_at": start.isoformat()}]},
                  headers=H(tok)).status_code == 403
    slots = c.post("/interview-slots", headers=H(adm), json={"slots": [
        {"starts_at": start.isoformat(), "location_or_link": "https://meet.example/a", "institution": "IIT"},
        {"starts_at": (start + timedelta(hours=1)).isoformat(), "interview_type": "presentiel"}]}).json()
    assert len(slots) == 2
    app_a = _submitted_application(c, adm, tok, "licence-slot-a")
    app_b = _submitted_application(c, adm, tok_b, "licence-slot-b")
    # Brouillon : réservation refusée
    r = c.post(f"/applications/{app_a}/interview/book", json={"slot_id": slots[0]["id"]}, headers=H(tok))
    assert r.status_code == 409 and "Soumettez" in r.json()["detail"]
    c.post(f"/applications/{app_a}/submit", headers=H(tok))
    c.post(f"/applications/{app_b}/submit", headers=H(tok_b))
    free = c.get("/interview-slots", headers=H(tok)).json()
    assert {s["id"] for s in slots} <= {s["id"] for s in free}
    r = c.post(f"/applications/{app_a}/interview/book", json={"slot_id": slots[0]["id"]}, headers=H(tok))
    assert r.status_code == 201 and r.json()["location_or_link"] == "https://meet.example/a"
    # Créneau pris : invisible et non réservable par un autre candidat ; pas de seconde réservation
    assert slots[0]["id"] not in {s["id"] for s in c.get("/interview-slots", headers=H(tok_b)).json()}
    assert c.post(f"/applications/{app_b}/interview/book", json={"slot_id": slots[0]["id"]},
                  headers=H(tok_b)).status_code == 409
    assert c.post(f"/applications/{app_a}/interview/book", json={"slot_id": slots[1]["id"]},
                  headers=H(tok)).status_code == 409
    # Le candidat B ne peut pas réserver pour le dossier de A
    assert c.post(f"/applications/{app_a}/interview/book", json={"slot_id": slots[1]["id"]},
                  headers=H(tok_b)).status_code == 404
    assert c.delete(f"/interview-slots/{slots[0]['id']}", headers=H(adm)).status_code == 409
    # Annulation : le créneau redevient libre, puis nouvelle réservation possible
    r = c.post(f"/applications/{app_a}/interview/cancel", headers=H(tok))
    assert r.status_code == 200 and r.json()["status"] == "annule"
    assert slots[0]["id"] in {s["id"] for s in c.get("/interview-slots", headers=H(tok_b)).json()}
    r = c.post(f"/applications/{app_a}/interview/book", json={"slot_id": slots[1]["id"]}, headers=H(tok))
    assert r.status_code == 201 and r.json()["interview_type"] == "presentiel"


def test_application_file_upload_and_download(c):
    adm = _admin(c)
    tok = _candidate(c, "upload.piece@test.tn")
    app_id = _submitted_application(c, adm, tok, "licence-upload-piece")
    pdf = _simple_pdf("Releve de notes du candidat.")
    r = c.post(f"/applications/{app_id}/documents/upload", headers=H(tok), data={"document_type": "releve_notes"},
               files={"file": ("relevé notes.pdf", pdf, "application/pdf")})
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["file_size"] == len(pdf) and doc["mime_type"] == "application/pdf" and doc["file_path"]
    assert c.get(f"/documents/{doc['id']}/file", headers=H(tok)).content == pdf
    assert c.get(f"/documents/{doc['id']}/file", headers=H(_candidate(c, "intrus@test.tn"))).status_code == 404
    v2 = c.post(f"/documents/{doc['id']}/versions/upload", headers=H(tok),
                files={"file": ("releve_v2.pdf", _simple_pdf("Version corrigee."), "application/pdf")})
    assert v2.status_code == 201 and v2.json()["version_number"] == 2


# ---------------------------------------------------------------------------
# SA-77 Entretien de compétences + SA-60 orchestration
# ---------------------------------------------------------------------------
def _send(c, conv_id, text, tok=None, sess=None):
    r = c.post(f"/conversations/{conv_id}/messages", json={"content": text}, headers=H(tok, sess))
    assert r.status_code == 201, r.text
    return r.json()["assistant_message"]["content"]


def test_competence_interview_in_chat_produces_a_report(c):
    from app.competence import BANK
    sess = c.post("/sessions").json()["session_token"]
    tok = _candidate(c, "competence.chat@test.tn", session=sess)
    conv = c.post("/conversations", json={}, headers=H(tok, sess)).json()["id"]
    with fake_ollama() as llm:
        first = _send(c, conv, "je veux passer le test de compétences", tok, sess)
        assert "Entretien de compétences" in first and "Question 1/" in first
        total = int(first.split("Question 1/")[1].split("*")[0])
        assert "Réponds par la lettre" in _send(c, conv, "je ne sais pas", tok, sess)  # réponse non comprise
        correct = {q[2][:40]: "abcd"[q[4]] for q in BANK}
        text = first
        for i in range(total - 1):
            key = next(k for k in correct if k in text)
            text = _send(c, conv, correct[key] if i % 2 == 0 else "a", tok, sess)
        assert f"Question {total}/{total}" in text and "pourquoi ces études" in text
        report_text = _send(c, conv, "J'aime l'informatique parce que je veux devenir développeur et travailler "
                                      "sur des projets utiles ; je suis motivé et curieux depuis le lycée.", tok, sess)
        assert llm["n"] == 0  # entretien entièrement sans appel au modèle
    assert "Rapport de compétences" in report_text and "Raisonnement logique" in report_text
    report = c.get("/users/me/competence-report", headers=H(tok)).json()
    assert report["status"] == "completed" and 0 <= report["report"]["overall"] <= 100
    assert "motivation" in report["report"]["scores"] and report["report"]["answered"] == total


def test_agent_routes_booking_and_equivalence_questions(c):
    adm = _admin(c)
    sess = c.post("/sessions").json()["session_token"]
    conv = c.post("/conversations", json={}, headers=H(session=sess)).json()["id"]
    with fake_ollama() as llm:
        visitor = _send(c, conv, "comment réserver un rendez-vous pour l'entretien ?", sess=sess)
        r = c.post(f"/conversations/{conv}/messages/stream",
                   json={"content": "Quels sont les frais de la licence informatique ?"},
                   headers=H(session=sess))
    assert "espace candidat" in visitor and "Crée ton compte" in visitor and llm["n"] == 1
    assert '"tool": "rag"' in r.text and '"trace"' in r.text

    tok = _candidate(c, "agent.dossier@test.tn")
    app_id = _submitted_application(c, adm, tok, "licence-agent-rdv")
    c.post(f"/applications/{app_id}/submit", headers=H(tok))
    c.post("/interview-slots", headers=H(adm), json={"slots": [
        {"starts_at": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()}]})
    conv2 = c.post("/conversations", json={}, headers=H(tok, c.post("/sessions").json()["session_token"])).json()["id"]
    with fake_ollama() as llm:
        booking = _send(c, conv2, "je veux réserver un rendez-vous", tok)
        eq = _send(c, conv2, "comment demander une équivalence ?", tok)
    assert llm["n"] == 0
    assert "Licence licence-agent-rdv" in booking and "créneau" in booking
    assert "pré-analyse" in eq.lower()
