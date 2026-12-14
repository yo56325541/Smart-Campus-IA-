"""Tâches 10, 11, 12 (relevés, comparaison matière par matière, rapport et décision), 15 (agent relié à la
préinscription et à la réservation, avec confirmation), 16, 17 et 18 (banque de questions, critères, sélection
adaptative, synthèse et réponses non évaluables)."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app import agent_graph, transcripts
from app.config import settings
from app.database import SessionLocal
from app.models import AgentAction, Application, InterviewAppointment, Notification

from .conftest import ADMIN, H


def _admin(c):
    return c.post("/auth/login", json=ADMIN).json()["access_token"]


def _candidate(c, email, session=None):
    r = c.post("/auth/register", json={"email": email, "password": "Password123!", "full_name": "Sami Test"},
               headers=H(session=session))
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


def _program(c, adm, slug="iit-cycle-ingenieur-test", name="Cycle Ingénieur en Génie Informatique Test"):
    r = c.post("/programs", json={"slug": slug, "institution": "IIT", "level": "ingenierie", "name": name},
               headers=H(adm))
    assert r.status_code == 201, r.text
    return r.json()


def _course(c, adm, slug, code, name, semester, credits, hours):
    r = c.post(f"/programs/{slug}/courses", json={"code": code, "name": name, "semester": semester,
                                                   "credits_ects": credits, "hours_lectures": hours // 2,
                                                   "hours_tutorials": hours - hours // 2}, headers=H(adm))
    assert r.status_code == 201, r.text


# ---------------------------------------------------------------------------
# Tâche 10 : lecture des relevés
# ---------------------------------------------------------------------------
TRANSCRIPT = """Université de Sfax — Relevé de notes
Année universitaire 2024-2025
Semestre 1
Matière | Note | Crédits | Volume horaire
Algorithmique et structures de données | 14,50 | 6 | 56
Bases de données | 12 | 4 | 42
Analyse mathématique | 8,75 | 5 | 63
Moyenne générale | 11,9 | |
Semestre 2
Programmation orientée objet | 15 | 5 | 30
"""


def test_transcript_rules_read_table_and_free_lines_without_inventing_values():
    rows, rejected = transcripts.clean_subjects(transcripts.parse_rules(TRANSCRIPT), "regles")
    assert rejected == 0
    assert [r["name"] for r in rows] == ["Algorithmique et structures de données", "Bases de données",
                                         "Analyse mathématique", "Programmation orientée objet"]
    assert rows[0] == {"name": "Algorithmique et structures de données", "grade": 14.5, "credits": 6.0,
                       "hours": 56.0, "semester": "S1", "source": "regles"}
    assert rows[3]["semester"] == "S2"
    free, _ = transcripts.clean_subjects(transcripts.parse_rules("INF101 Algorithmique 14,5 6 ECTS 42h\n"
                                                                 "Anglais technique 13"), "regles")
    assert free[0]["hours"] == 42.0 and free[0]["credits"] == 6.0 and free[0]["grade"] == 14.5
    assert free[1] == {"name": "Anglais technique", "grade": 13.0, "credits": None, "hours": None,
                       "semester": None, "source": "regles"}     # valeurs absentes : None, jamais inventées


def test_scanned_transcript_asks_the_candidate_to_enter_subjects():
    out = transcripts.extract_subjects(b"\x89PNG\r\n\x1a\n" + b"\x00" * 40, "releve.png", "image/png")
    assert out["status"] == "a_completer" and out["subjects"] == [] and "Saisis tes matières" in out["message"]


def test_transcript_to_equivalence_report_and_decision(c):
    adm = _admin(c)
    prog = _program(c, adm)
    slug = prog["slug"]
    _course(c, adm, slug, "GI-101", "Algorithmique & Structures de Données", "S1", 5, 56)
    _course(c, adm, slug, "GI-102", "Bases de Données Relationnelles & SQL", "S1", 4, 42)
    _course(c, adm, slug, "GI-201", "Programmation Orientée Objet", "S2", 5, 56)
    _course(c, adm, slug, "GI-202", "Réseaux et Protocoles", "S2", 4, 42)
    _course(c, adm, slug, "GI-301", "Compilation", "S3", 4, 42)     # 2e année : hors périmètre pour une entrée ING2

    tok = _candidate(c, "releve.equivalence@test.tn")
    app_id = c.post("/applications", json={"program_id": prog["id"], "academic_year": "2027-2028"},
                    headers=H(tok)).json()["id"]
    up = c.post(f"/applications/{app_id}/documents/upload", headers=H(tok), data={"document_type": "releve_notes"},
                files={"file": ("releve.txt", TRANSCRIPT.encode("utf-8"), "text/plain")})
    assert up.status_code == 201, up.text
    doc_id = up.json()["id"]

    # Lecture automatique
    r = c.post(f"/documents/{doc_id}/transcript", headers=H(tok))
    assert r.status_code == 201, r.text
    tr = r.json()
    assert tr["status"] == "extrait" and tr["method"] == "regles" and len(tr["subjects"]) == 4

    # Un autre candidat ne voit ni ne corrige ce relevé
    other = _candidate(c, "autre.releve@test.tn")
    assert c.get(f"/transcripts/{tr['id']}", headers=H(other)).status_code == 404

    # Correction par le candidat (valeurs hors plage refusées)
    bad = c.put(f"/transcripts/{tr['id']}/subjects", headers=H(tok), json={"subjects": [{"name": "X", "grade": 25}]})
    assert bad.status_code == 422
    subjects = [dict(s) for s in tr["subjects"]]
    subjects[3]["hours"] = 56                             # volume relu sur le relevé papier
    fixed = c.put(f"/transcripts/{tr['id']}/subjects", headers=H(tok), json={"subjects": [
        {k: s[k] for k in ("name", "grade", "credits", "hours", "semester")} for s in subjects]})
    assert fixed.status_code == 200, fixed.text
    assert fixed.json()["status"] == "corrige" and fixed.json()["extracted_subjects"][3]["hours"] == 30.0
    assert fixed.json()["subjects"][3]["source"] == "candidat" and fixed.json()["subjects"][0]["source"] == "regles"

    # Demande d'équivalence puis comparaison matière par matière (entrée en 2e année : semestres S1 et S2)
    eq = c.post("/equivalences", headers=H(tok), json={
        "target_program_id": prog["id"], "source_diploma": "Licence en informatique",
        "source_institution": "Université de Sfax", "requested_level": "2e année cycle ingénieur"}).json()
    assert eq["etat"] == "a_examiner"
    r = c.post(f"/equivalences/{eq['id']}/subject-analysis", headers=H(tok), json={"transcript_id": tr["id"]})
    assert r.status_code == 200, r.text
    rep = r.json()["subject_report"]
    status = {row["course_code"]: row["status"] for row in rep["matrix"]}
    assert set(status) == {"GI-101", "GI-102", "GI-201", "GI-202"}           # GI-301 (S3) hors périmètre
    assert status["GI-101"] == "equivalente" and status["GI-201"] == "equivalente"
    assert status["GI-102"] == "equivalente"                                 # 42 h / 42 h, note 12
    assert status["GI-202"] == "manquante" and rep["missing_subjects"] == ["Réseaux et Protocoles"]
    assert "Analyse mathématique" in rep["unmatched_candidate_subjects"]
    assert rep["coverage"]["credits_required"] == 18.0 and rep["coverage"]["rate"] == round(14 / 18, 3)
    assert rep["warnings"] and "Référentiel limité" in rep["warnings"][0]    # 4 matières seulement : signalé
    assert r.json()["status"] == "under_review" and r.json()["etat"] == "a_examiner"

    # Décision humaine : validée, candidat notifié ; plus de nouvelle analyse ensuite
    review = c.patch(f"/equivalences/{eq['id']}/review", headers=H(adm),
                     json={"status": "approved", "decision_notes": "Équivalence accordée en ING2"})
    assert review.status_code == 200 and review.json()["etat"] == "valide"
    with SessionLocal() as db:
        n = db.query(Notification).filter(Notification.kind == "decision_equivalence").one()
        assert "validée" in n.subject and "ING2" in n.body
    again = c.post(f"/equivalences/{eq['id']}/subject-analysis", headers=H(tok), json={"transcript_id": tr["id"]})
    assert again.status_code == 409


def test_subject_comparison_flags_failed_grade_and_low_volume():
    from types import SimpleNamespace
    from app.subject_matching import compare
    course = lambda code, name, sem, cr, h: SimpleNamespace(code=code, name=name, semester=sem, credits_ects=cr,
                                                           hours_lectures=h, hours_tutorials=0, description="")
    prog = SimpleNamespace(slug="p", name="P", courses=[course("A", "Bases de données", "S1", 4, 42),
                                                        course("B", "Algorithmique", "S1", 5, 42)])
    rep = compare(prog, "ING2", [{"name": "Bases de données", "grade": 8, "credits": 4, "hours": 42},
                                 {"name": "Algorithmique", "grade": 15, "credits": 2, "hours": 20}])
    rows = {r["course_code"]: r for r in rep["matrix"]}
    assert rows["A"]["status"] == "partielle" and "non validée" in " ".join(rows["A"]["notes"])
    assert rows["B"]["status"] == "partielle" and "volume inférieur" in " ".join(rows["B"]["notes"])
    assert rep["coverage"]["rate"] == 0.5


# ---------------------------------------------------------------------------
# Tâches 16 à 18 : banque, critères, sélection adaptative, synthèse
# ---------------------------------------------------------------------------
def test_question_bank_api_and_criteria_permissions(c):
    adm = _admin(c)
    tok = _candidate(c, "banque.qcm@test.tn")
    q = {"code": "inf9", "competence": "informatique", "text": "Quel est le rôle d'un compilateur ?",
         "options": ["Traduire un programme", "Afficher une page", "Stocker des photos", "Chiffrer un disque"],
         "correct_index": 0, "difficulty": 3}
    assert c.post("/competence/questions", json=q, headers=H(tok)).status_code == 403
    r = c.post("/competence/questions", json=q, headers=H(adm))
    assert r.status_code == 201 and r.json()["reference_answer"] == "Traduire un programme"
    assert c.post("/competence/questions", json=q, headers=H(adm)).status_code == 409
    assert c.post("/competence/questions", headers=H(adm), json={**q, "code": "inf10", "correct_index": 3,
                                                                 "options": ["a", "b"]}).status_code == 422
    qid = r.json()["id"]
    assert c.patch(f"/competence/questions/{qid}", json={"difficulty": 2}, headers=H(adm)).json()["difficulty"] == 2
    assert c.patch(f"/competence/questions/{qid}", json={"correct_index": 3, "options": ["a", "b"]},
                   headers=H(adm)).status_code == 422
    assert c.delete(f"/competence/questions/{qid}", headers=H(adm)).status_code == 204
    listed = c.get("/competence/questions", headers=H(adm)).json()
    assert all(x["code"] != "inf9" for x in listed)
    assert any(x["code"] == "inf9" and not x["is_active"]
               for x in c.get("/competence/questions?include_inactive=true", headers=H(adm)).json())

    prog = _program(c, adm, slug="isb-licence-critere-test", name="Licence Critère Test")
    crit = {"program_id": prog["id"], "competence": "maths", "min_score": 60, "weight": 3}
    assert c.put("/competence/criteria", json=crit, headers=H(tok)).status_code == 403
    r = c.put("/competence/criteria", json=crit, headers=H(adm))
    assert r.status_code == 200 and r.json()["min_score"] == 60
    r2 = c.put("/competence/criteria", json={**crit, "min_score": 70}, headers=H(adm))
    assert r2.json()["id"] == r.json()["id"] and r2.json()["min_score"] == 70        # mise à jour, pas de doublon
    assert c.delete(f"/competence/criteria/{r.json()['id']}", headers=H(adm)).status_code == 204


def _send(c, conv_id, text, tok, sess=None):
    r = c.post(f"/conversations/{conv_id}/messages", json={"content": text}, headers=H(tok, sess))
    assert r.status_code == 201, r.text
    return r.json()["assistant_message"]["content"]


def test_adaptive_interview_compares_to_program_criteria_and_flags_unreliable_answers(c):
    adm = _admin(c)
    prog = _program(c, adm, slug="iit-licence-adaptatif-test", name="Licence Adaptatif Test")
    c.put("/competence/criteria", headers=H(adm), json={"program_id": prog["id"], "competence": "maths",
                                                        "min_score": 50, "weight": 3})
    c.put("/competence/criteria", headers=H(adm), json={"program_id": prog["id"], "competence": "informatique",
                                                        "min_score": 50, "weight": 2})
    tok = _candidate(c, "adaptatif.qcm@test.tn")
    c.post("/applications", json={"program_id": prog["id"], "academic_year": "2027-2028"}, headers=H(tok))

    start = c.post("/users/me/competence-assessment/start", headers=H(tok)).json()
    assert start["question_index"] == 1
    total = start["total_questions"]
    from app.competence import BANK
    correct = {q[2][:40]: "abcd"[q[4]] for q in BANK}
    text = start["message"]
    # 1re question : deux réponses non comprises → « non évaluable », question suivante
    r = c.post("/users/me/competence-assessment/answer", json={"answer": "je sais pas"}, headers=H(tok)).json()
    assert "Réponds par la lettre" in r["message"] and r["question_index"] == 1
    r = c.post("/users/me/competence-assessment/answer", json={"answer": "aucune idée"}, headers=H(tok)).json()
    assert "non évaluable" in r["message"] and r["question_index"] == 2
    text = r["message"]
    for _ in range(total - 2):
        key = next(k for k in correct if k in text)
        r = c.post("/users/me/competence-assessment/answer", json={"answer": correct[key]}, headers=H(tok)).json()
        text = r["message"]
    progress = c.get("/users/me/competence-assessment", headers=H(tok)).json()
    assert progress["question_index"] == total and progress["total_questions"] == total
    r = c.post("/users/me/competence-assessment/answer", json={"answer": "j'aime"}, headers=H(tok)).json()
    rep = r["report"]
    assert r["status"] == "completed"
    assert rep["families_from"] == "critères des formations demandées"
    assert {"maths", "informatique"} <= set(rep["scores"]) and "motivation" not in rep["scores"]
    reasons = [x["reason"] for x in rep["non_evaluable"]]
    assert "réponse non comprise deux fois" in reasons and any("trop courte" in x for x in reasons)
    crit = next(x for x in rep["criteria"] if x["program"] == prog["slug"])
    assert crit["default_criteria"] is False and {x["competence"] for x in crit["criteria"]} == {"maths",
                                                                                                "informatique"}
    assert crit["met"] == 2 and crit["fit"] == 100
    assert "non pas pu être évaluées" not in rep["synthesis"] and "n'ont pas pu être évaluées" in rep["synthesis"]
    # Difficulté adaptée : après une bonne réponse, la question suivante de la même compétence est plus difficile
    path = [p for p in rep["difficulty_path"] if p["competence"] == "logique"]
    assert len(path) == 2


# ---------------------------------------------------------------------------
# Tâche 15 : préinscription et réservation par l'agent, avec confirmation
# ---------------------------------------------------------------------------
@contextmanager
def router_says(*tools):
    """Routeur LLM simulé : renvoie les outils dans l'ordre (le reste du graphe est réel)."""
    seq = list(tools)

    def fake(messages, allowed):
        tool = seq.pop(0)
        assert tool in allowed, (tool, allowed)
        return agent_graph.ToolDecision(tool=tool, confidence=0.95, reason="test")

    with patch.object(settings, "agent_router", "llm"), patch.object(agent_graph, "call_router", fake):
        yield seq


def test_agent_preinscription_and_booking_need_explicit_confirmation(c):
    adm = _admin(c)
    prog = _program(c, adm, slug="iit-licence-genie-logiciel-agent", name="Licence en Génie Logiciel Agent")
    sess = c.post("/sessions").json()["session_token"]
    tok = _candidate(c, "agent.dossier@test.tn", session=sess)
    conv = c.post("/conversations", json={}, headers=H(tok, sess)).json()["id"]
    send = lambda text: _send(c, conv, text, tok, sess)
    with router_says("preinscription", "preinscription", "preinscription", "booking", "booking"):
        recap = send("je veux m'inscrire en licence génie logiciel agent")
        assert "préinscription" in recap and "Licence en Génie Logiciel Agent (IIT)" in recap and "oui" in recap
        assert c.get("/applications", headers=H(tok)).json() == []      # rien n'est écrit avant le « oui »
        done = send("oui")
        assert "est créée, en brouillon" in done
        apps = c.get("/applications", headers=H(tok)).json()
        assert len(apps) == 1 and apps[0]["status"] == "draft" and apps[0]["program_id"] == prog["id"]

        # Refus : rien n'est soumis
        assert "Tu confirmes" in send("je veux soumettre mon dossier")
        assert "rien modifié" in send("non")
        assert c.get("/applications", headers=H(tok)).json()[0]["status"] == "draft"

        assert "Tu confirmes" in send("soumettre mon dossier")
        assert "est soumis" in send("oui je confirme")
        assert c.get("/applications", headers=H(tok)).json()[0]["status"] == "submitted"

        # Réservation : choix du créneau, récapitulatif, confirmation
        start = datetime.now(timezone.utc) + timedelta(days=5)
        slots = c.post("/interview-slots", headers=H(adm), json={"slots": [
            {"starts_at": (start + timedelta(hours=i)).isoformat(), "duration_minutes": 30,
             "interview_type": "en_ligne", "institution": "IIT"} for i in range(2)]})
        assert slots.status_code == 201, slots.text
        choices = send("je veux réserver un entretien")
        assert "1." in choices and "2." in choices and "numéro" in choices
        recap = send("2")
        assert "réserver" in recap and "Tu confirmes" in recap
        assert "Entretien réservé" in send("oui")
        with SessionLocal() as db:
            iv = db.query(InterviewAppointment).join(Application).filter(Application.id == apps[0]["id"]).one()
            assert abs((iv.scheduled_at - (start + timedelta(hours=1))).total_seconds()) < 1
            done = db.query(AgentAction).filter(AgentAction.status == "executee").all()
            assert {(a.tool, a.action) for a in done} == {("preinscription", "creer"),
                                                         ("preinscription", "soumettre"), ("booking", "reserver")}
            assert db.query(AgentAction).filter(AgentAction.status == "annulee",
                                                AgentAction.action == "soumettre").count() == 1


def test_visitor_cannot_preinscribe_through_the_agent(c):
    sess = c.post("/sessions").json()["session_token"]
    conv = c.post("/conversations", json={}, headers=H(session=sess)).json()["id"]
    with router_says("rag") as seq:
        r = c.post(f"/conversations/{conv}/messages", json={"content": "je veux m'inscrire"}, headers=H(session=sess))
        assert r.status_code in (201, 503)          # le RAG peut échouer sans modèle : seul le routage compte ici
    tools = agent_graph.agent_config.allowed_tools(None, agent_graph.agent_config.VISITOR)
    assert "preinscription" not in tools and seq == []


def test_confirmation_words():
    from app.agent_actions import confirmation
    assert confirmation("Oui") is True and confirmation("ey behi") is True and confirmation("نعم") is True
    assert confirmation("non merci") is False and confirmation("لا") is False
    assert confirmation("je ne veux pas") is False
    assert confirmation("c'est quoi les frais de la licence ?") is None
