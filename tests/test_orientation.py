"""Deux modes du chatbot : visiteur (réponse + invitation à créer un compte, aucune question de profil) et
étudiant connecté (entretien d'orientation, une question à la fois, profil enregistré, 2 à 3 licences
recommandées). Les appels à Ollama sont simulés."""
from contextlib import contextmanager
from unittest.mock import patch

import httpx

from app import llm_nlu as nlu
from app import orientation as o

from .conftest import H

MODEL_ANSWER = "La licence en Informatique coûte 667 DT / 9 mois [licence-informatique-presentation-generale-iit]."


class FakeOllama:
    """Remplace httpx.Client.post / stream et compte les appels au modèle."""

    def __init__(self, answer: str = MODEL_ANSWER):
        self.answer = answer
        self.calls = 0

    @contextmanager
    def active(self):
        fake = self

        def post(_self, url, json=None, headers=None):
            fake.calls += 1
            return httpx.Response(200, json={"message": {"content": fake.answer}}, request=httpx.Request("POST", url))

        @contextmanager
        def stream(_self, method, url, json=None, headers=None):
            fake.calls += 1
            import json as _json
            body = "\n".join(_json.dumps(x) for x in [{"message": {"content": fake.answer}}, {"done": True}])
            yield httpx.Response(200, content=body.encode(), request=httpx.Request(method, url))

        with patch.object(httpx.Client, "post", post), patch.object(httpx.Client, "stream", stream):
            yield self


def _register(c, email, session=None, name="Sami Ben Ali"):
    r = c.post("/auth/register", json={"email": email, "password": "Password123!", "full_name": name},
               headers=H(session=session))
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


def _send(c, conv_id, text, token=None, session=None):
    r = c.post(f"/conversations/{conv_id}/messages", json={"content": text}, headers=H(token=token, session=session))
    assert r.status_code == 201, r.text
    return r.json()["assistant_message"]["content"]


def _messages(c, conv_id, token=None, session=None):
    return c.get(f"/conversations/{conv_id}/messages", headers=H(token=token, session=session)).json()


# ---------------------------------------------------------------------------
# Analyse des réponses
# ---------------------------------------------------------------------------
def test_parsers_understand_french_arabizi_and_arabic():
    n = nlu.normalize
    assert o.parse_section(n("bac math")) == "Mathématiques"
    assert o.parse_section(n("sc exp")) == "Sciences expérimentales"
    assert o.parse_section(n("éco-gestion")) == "Économie et gestion"
    assert o.parse_section(n("آداب")) == "Lettres"
    assert str(o.parse_average(n("14,5"))) == "14.50"
    assert o.parse_average(n("2024")) is None and o.parse_average(n("25")) is None
    assert o.parse_year(n("khdito fi 2023")) == 2023
    assert "en cours" in o.parse_bac_type(n("mazelt fi terminale"))
    assert "obtenu" in o.parse_bac_type(n("ey 3andi el bac tounsi")) and "tunisien" in o.parse_bac_type(n("ey tounsi"))
    assert o.parse_bac_type(n("slm")) is None
    assert o.is_question("chnou les frais ?") and o.is_question("9adech el licence info")
    assert not o.is_question("maths et informatique")


def test_profile_questions_removed_and_appendix_stripped():
    text = "La licence coûte 667 DT. Quelle est ta moyenne au bac ? Je reste disponible.\nChnoua section mte3ek?"
    cleaned = o.remove_profile_questions(text)
    assert "moyenne" not in cleaned and "section" not in cleaned and "667 DT" in cleaned
    reply = o.visitor_reply("Réponse.", "chnou les frais")
    assert "compte" in reply.lower() and o.strip_appendix(reply) == "Réponse."


# ---------------------------------------------------------------------------
# Mode visiteur
# ---------------------------------------------------------------------------
def test_visitor_gets_answer_and_signup_prompt_without_profile_questions(c):
    sess = c.post("/sessions").json()["session_token"]
    conv_id = c.post("/conversations", json={}, headers=H(session=sess)).json()["id"]
    assert _messages(c, conv_id, session=sess) == []  # pas d'entretien pour un visiteur
    r = c.post(f"/conversations/{conv_id}/orientation/start", headers=H(session=sess))
    assert r.status_code == 200 and r.json() == {"mode": "visitor", "message": None, "status": None}

    asking = MODEL_ANSWER + " Quelle est ta moyenne au bac ?"
    with FakeOllama(asking).active() as llm:
        reply = _send(c, conv_id, "Quels sont les frais de la licence informatique ?", session=sess)
        reply2 = _send(c, conv_id, "w ba3d chnou el modules ?", session=sess)
    assert llm.calls == 2
    assert MODEL_ANSWER in reply
    assert "Crée ton compte" in reply and "moyenne" not in reply.lower()
    assert "A3mel compte" in reply2  # invitation dans la langue du visiteur (Arabizi)
    # L'invitation n'est pas renvoyée au modèle comme mémoire
    from app.services_llm import get_conversation_memory
    from app.database import SessionLocal
    with SessionLocal() as db:
        memory = get_conversation_memory(db, conv_id)
    assert all("compte" not in m["content"].lower() for m in memory if m["role"] == "assistant")


def test_visitor_stream_gets_signup_prompt(c):
    sess = c.post("/sessions").json()["session_token"]
    conv_id = c.post("/conversations", json={}, headers=H(session=sess)).json()["id"]
    with FakeOllama().active():
        r = c.post(f"/conversations/{conv_id}/messages/stream", json={"content": "Frais licence info ?"},
                   headers=H(session=sess))
    assert r.status_code == 200
    assert "Crée ton compte" in r.text and "event: done" in r.text


# ---------------------------------------------------------------------------
# Mode étudiant connecté : parcours complet
# ---------------------------------------------------------------------------
def test_student_interview_end_to_end(c):
    sess = c.post("/sessions").json()["session_token"]
    token = _register(c, "orientation.e2e@test.tn", session=sess)
    conv = c.post("/conversations", json={}, headers=H(token=token, session=sess)).json()
    msgs = _messages(c, conv["id"], token=token)
    assert len(msgs) == 1 and msgs[0]["role"] == "assistant"
    assert "Bienvenue Sami" in msgs[0]["content"] and o.QUESTIONS["bac_type"]["fr"] in msgs[0]["content"]

    with FakeOllama().active() as llm:
        assert o.QUESTIONS["bac_section"]["fr"] in _send(c, conv["id"], "oui, bac tunisien", token=token)
        # Une vraie question pendant l'entretien : le modèle répond (RAG), puis la question en attente est rappelée
        mid = _send(c, conv["id"], "Quels sont les frais de la licence informatique ?", token=token)
        assert MODEL_ANSWER in mid and o.QUESTIONS["bac_section"]["fr"] in mid and "Crée ton compte" not in mid
        calls_after_question = llm.calls
        assert o.QUESTIONS["bac_year"]["fr"] in _send(c, conv["id"], "math", token=token)
        assert o.QUESTIONS["bac_average"]["fr"] in _send(c, conv["id"], "2024", token=token)
        # Réponse non comprise : la même question est reposée avec un exemple
        retry = _send(c, conv["id"], "bien", token=token)
        assert "13,5" in retry and o.QUESTIONS["bac_average"]["fr"] in retry
        assert o.QUESTIONS["previous_studies"]["fr"] in _send(c, conv["id"], "14,5", token=token)
        assert o.QUESTIONS["favorite_subjects"]["fr"] in _send(c, conv["id"], "non", token=token)
        assert o.QUESTIONS["career_goals"]["fr"] in _send(c, conv["id"], "maths et informatique", token=token)
        final = _send(c, conv["id"], "data scientist dans l'IA", token=token)
        # Les réponses de l'entretien n'appellent pas le modèle
        assert llm.calls == calls_after_question == 1

    assert 2 <= final.count("### ") <= 3
    assert "Licence en Informatique" in final and "[licence-informatique-presentation-generale-iit]" in final
    assert "667 DT" in final and "non encore vérifiés" in final
    assert "Mathématiques" in final

    # Chaque question n'a été posée qu'une fois (hors rappel/reformulation)
    history = [m["content"] for m in _messages(c, conv["id"], token=token) if m["role"] == "assistant"]
    for step in ("bac_type", "bac_year", "previous_studies", "favorite_subjects", "career_goals"):
        assert sum(o.QUESTIONS[step]["fr"] in h for h in history) == 1, step

    prof = c.get("/users/me/academic-profile", headers=H(token=token)).json()
    assert prof["bac_type"].startswith("Bac tunisien") and prof["bac_section"] == "Mathématiques"
    assert prof["bac_year"] == 2024 and float(prof["bac_average"]) == 14.5
    assert prof["highest_diploma"].startswith("Aucune") and prof["favorite_subjects"] == "maths et informatique"
    assert prof["career_goals"] == "data scientist dans l'IA" and prof["orientation_completed_at"]
    status = c.get("/users/me/orientation", headers=H(token=token)).json()
    assert status["completed"] and status["answered"] == status["total"] == 7
    assert "iit-licence-informatique" in status["recommendations"]

    # Profil complet : une nouvelle conversation ne repose aucune question, le chatbot répond normalement
    conv2 = c.post("/conversations", json={}, headers=H(token=token, session=sess)).json()
    assert _messages(c, conv2["id"], token=token) == []
    with FakeOllama().active() as llm:
        normal = _send(c, conv2["id"], "Quels sont les frais de la licence informatique ?", token=token)
        again = _send(c, conv2["id"], "Quelle licence me recommandes-tu ?", token=token)
    assert MODEL_ANSWER in normal and "↩️" not in normal and "compte" not in normal and llm.calls == 1
    assert "### 1." in again


def test_student_combined_answer_is_not_asked_again(c):
    token = _register(c, "orientation.combo@test.tn")
    conv = c.post("/conversations", json={},
                  headers=H(token=token, session=c.post("/sessions").json()["session_token"])).json()
    reply = _send(c, conv["id"], "oui bac math 2023 avec une moyenne de 13,75", token=token)
    # Section, année et moyenne déjà données : on passe directement aux études après le bac
    assert o.QUESTIONS["previous_studies"]["fr"] in reply
    prof = c.get("/users/me/academic-profile", headers=H(token=token)).json()
    assert prof["bac_section"] == "Mathématiques" and prof["bac_year"] == 2023 and float(prof["bac_average"]) == 13.75


def test_student_with_bac_in_progress_skips_year_and_previous_studies(c):
    token = _register(c, "orientation.terminale@test.tn")
    conv = c.post("/conversations", json={},
                  headers=H(token=token, session=c.post("/sessions").json()["session_token"])).json()
    assert o.QUESTIONS["bac_section"]["arabizi"] in _send(c, conv["id"], "mazelt, bech n3addih el 3am hedha",
                                                             token=token)
    assert o.QUESTIONS["bac_average_ongoing"]["arabizi"] in _send(c, conv["id"], "sciences exp", token=token)
    # Bac en cours : année de session et « pas d'études après le bac » déduites, entretien gardé en Arabizi
    assert o.QUESTIONS["favorite_subjects"]["arabizi"] in _send(c, conv["id"], "12", token=token)
    prof = c.get("/users/me/academic-profile", headers=H(token=token)).json()
    assert prof["bac_year"] == o._bac_session_year() and "terminale" in prof["highest_diploma"]


def test_visitor_conversation_linked_at_signup_starts_interview(c):
    sess = c.post("/sessions").json()["session_token"]
    conv_id = c.post("/conversations", json={}, headers=H(session=sess)).json()["id"]
    with FakeOllama().active():
        _send(c, conv_id, "Frais licence info ?", session=sess)
    token = _register(c, "orientation.linked@test.tn", session=sess)  # la conversation est rattachée au compte
    r = c.post(f"/conversations/{conv_id}/orientation/start", headers=H(token=token, session=sess))
    body = r.json()
    assert r.status_code == 200 and body["mode"] == "student"
    assert o.QUESTIONS["bac_type"]["fr"] in body["message"]["content"]
    assert body["status"]["answered"] == 0 and body["status"]["pending_step"] == "bac_type"
    # Idempotent : la question n'est pas reposée
    assert c.post(f"/conversations/{conv_id}/orientation/start",
                  headers=H(token=token, session=sess)).json()["message"] is None
    with FakeOllama().active():
        r = c.post(f"/conversations/{conv_id}/messages/stream", json={"content": "oui bac tunisien"},
                   headers=H(token=token, session=sess))
    assert '"model": "smartcampus-orientation"' in r.text and "Quelle est ta section" in r.text


def test_concurrent_orientation_start_creates_one_question(c):
    """Juste après l'inscription, la page peut appeler /orientation/start deux fois en même temps : aucune erreur
    (le profil n'est créé qu'une fois) et la question n'est posée qu'une fois."""
    import threading

    from fastapi.testclient import TestClient

    from app.main import app
    from .conftest import IS_SQLITE

    if IS_SQLITE:
        return
    sess = c.post("/sessions").json()["session_token"]
    conv_id = c.post("/conversations", json={}, headers=H(session=sess)).json()["id"]
    token = _register(c, "orientation.race@test.tn", session=sess)
    codes = []
    barrier = threading.Barrier(2)

    def start():
        with TestClient(app, raise_server_exceptions=False) as client:
            barrier.wait()
            codes.append(client.post(f"/conversations/{conv_id}/orientation/start",
                                     headers=H(token=token, session=sess)).status_code)

    threads = [threading.Thread(target=start) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert codes == [200, 200]
    openings = [m for m in _messages(c, conv_id, token=token) if o.QUESTIONS["bac_type"]["fr"] in m["content"]]
    assert len(openings) == 1


def test_social_networks_do_not_point_to_cybersecurity():
    """« réseaux sociaux » (marketing) ne doit pas être pris pour « réseau » (cybersécurité)."""
    tags = o._tags_in("je veux travailler dans le marketing digital et les réseaux sociaux")
    assert "marketing" in tags and "cyber" not in tags
    assert "cyber" in o._tags_in("administrateur réseau")


def test_bac_section_is_read_right_after_bac():
    n = nlu.normalize
    assert o.bac_section_in(n("ena bac science w n7eb physique et math")) == "Sciences expérimentales"
    assert o.bac_section_in(n("j ai un bac math et j aime l informatique")) == "Mathématiques"
    assert o.parse_section(n("sciences de l'informatique")) == "Sciences de l'informatique"


def test_visitor_profile_description_gets_suggestions_with_prepa(c):
    """« ena bac science w n7eb physique et math » : le visiteur décrit son profil. Il reçoit 2 à 3 formations
    (dont le cycle préparatoire) tirées des fiches, sans question sur son parcours ni appel au modèle."""
    sess = c.post("/sessions").json()["session_token"]
    conv_id = c.post("/conversations", json={}, headers=H(session=sess)).json()["id"]
    with FakeOllama().active() as llm:
        reply = _send(c, conv_id, "ena bac science w n7eb physique et math", session=sess)
        normal = _send(c, conv_id, "chnou les frais mta3 licence informatique ?", session=sess)
    assert llm.calls == 1  # seule la question précise passe par le modèle
    assert "Sciences expérimentales" in reply and "[cycle-preparatoire-iit]" in reply
    assert 2 <= reply.count("**1.") + reply.count("**2.") + reply.count("**3.") <= 3
    assert "556 DT" in reply and "A3mel compte" in reply
    assert "moyenne" not in reply.lower()
    assert MODEL_ANSWER in normal


def test_student_recommendations_mention_prepa_for_science_profile(c):
    from decimal import Decimal

    from app.database import SessionLocal
    from app.models import AcademicProfile

    with SessionLocal() as db:
        prof = AcademicProfile(bac_section="Mathématiques", favorite_subjects="maths et physique",
                               career_goals="ingénieur", bac_average=Decimal("15"))
        assert o.prepa_note(db, prof) and "[cycle-preparatoire-iit]" in o.prepa_note(db, prof)
        lettres = AcademicProfile(bac_section="Lettres", favorite_subjects="droit", career_goals="avocat")
        assert o.prepa_note(db, lettres) is None
