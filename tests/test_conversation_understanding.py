"""Compréhension en conversation réelle (problèmes relevés en testant le chatbot) : politesse, catalogue, mémoire
de la formation visée, suites (« mes options »), comparaison, bac → cycle ingénieur, entretien d'orientation."""
from app import llm_nlu as nlu
from app import orientation as o
from app import rag_pipeline as rp
from app import smalltalk
from app.services_llm import llm_connector, nlu_index

from .conftest import H
from .test_orientation import FakeOllama, _register, _send

PREPA_TO_ENG = "ena kamalt prepa w n7eb na3mil cycle ingenieur"
ENG_ADMISSION = set(nlu.ENGINEERING_ADMISSION_DOCS)


def _visitor_conv(c):
    sess = c.post("/sessions").json()["session_token"]
    return sess, c.post("/conversations", json={}, headers=H(session=sess)).json()["id"]


# ---------------------------------------------------------------------------
# Politesse : réponse immédiate, sans recherche ni modèle
# ---------------------------------------------------------------------------
def test_smalltalk_detection():
    for text, kind in [("slm", "greeting"), ("salam 3likom", "greeting"), ("عسلامة", "greeting"),
                       ("merci", "thanks"), ("merci barcha", "thanks"), ("يعطيك الصحة", "thanks"),
                       ("bslema", "bye"), ("ok", "ok")]:
        assert smalltalk.kind_of(text) == kind, text
    for text in ("aslema chnowa t9arriw ?", "merci pour les infos sur la licence", "ok 9adech ?", "kamalt prepa"):
        assert smalltalk.kind_of(text) is None, text


def test_greeting_and_thanks_do_not_call_the_model(c):
    sess, conv = _visitor_conv(c)
    with FakeOllama().active() as llm:
        hello = _send(c, conv, "slm", session=sess)
        thanks = _send(c, conv, "merci", session=sess)
    assert llm.calls == 0
    assert "SmartCampus AI" in hello and "mech mawjouda" not in hello
    assert thanks.startswith("Avec plaisir") or thanks.startswith("Bla jmil")


# ---------------------------------------------------------------------------
# Catalogue : le refus du modèle est remplacé par la liste exacte des fiches
# ---------------------------------------------------------------------------
def test_catalogue_refusal_is_replaced_by_the_official_list(c):
    sess, conv = _visitor_conv(c)
    with FakeOllama("Ma3lesh, el ma3loumet hedhi mech mawjouda fel sources officielles.").active():
        reply = _send(c, conv, "chnowa t9arriw ?", session=sess)
    assert "mech mawjouda" not in reply
    assert "Cycle ingénieur" in reply and "Génie Civil" in reply and "MBA" in reply
    assert "-demo-" not in reply


def test_catalogue_reply_lists_programmes_by_level():
    text = rp.catalogue_reply(nlu_index(), "ISB", "fr")
    assert "**ISB**" in text and "**IIT**" not in text and "Licences" in text and "Masters" in text


# ---------------------------------------------------------------------------
# Mémoire : la suite porte sur la formation visée, pas sur le parcours terminé
# ---------------------------------------------------------------------------
def test_follow_up_after_completed_path_targets_the_wanted_programme():
    history = [{"role": "user", "content": PREPA_TO_ENG},
               {"role": "assistant", "content": "D'après [criteres-admission-ingenierie-iit-pdf] …"}]
    for q in ("9adech el frais ?", "chnowa el options mte3i ?"):
        a = nlu.analyze(q, nlu_index(), history)
        assert a.resolved_from_history, q
        assert a.history_anchors[0] in ENG_ADMISSION and "cycle-preparatoire-iit" not in a.history_anchors
    plan = llm_connector._plan(None, "9adech el frais ?", history)
    ids = [d["document_id"] for d in plan.docs]
    assert "cycle-preparatoire-iit" not in ids and "frais-et-conditions-generales-iit" in ids


# ---------------------------------------------------------------------------
# Comparaison et accès au cycle ingénieur après le bac
# ---------------------------------------------------------------------------
def test_comparison_keeps_both_programmes_and_asks_for_differences():
    r = rp.run_pipeline("chnowa el far9 bin licence info w cycle ingenieur ?", [], index=nlu_index())
    ids = [d["document_id"] for d in r.docs]
    assert {"ingenierie-genie-informatique-iit", "licence-informatique-presentation-generale-iit"} <= set(ids)
    assert "compare" in nlu.multi_programme_note(r.analysis, nlu_index())


def test_bac_student_asking_for_engineering_gets_admission_and_prepa():
    q = "bac math moyenne 11, najem nod5el ingenieur ?"
    assert o.describe_profile(q) is None  # question d'accès : pas de suggestions de licences
    ids = [d["document_id"] for d in rp.run_pipeline(q, [], index=nlu_index()).docs]
    assert ids[0] in ENG_ADMISSION and "cycle-preparatoire-iit" in ids


# ---------------------------------------------------------------------------
# Entretien d'orientation : parcours après le bac compris, vraies questions laissées au modèle
# ---------------------------------------------------------------------------
def test_interview_understands_a_post_bac_path_and_answers_the_request(c):
    token = _register(c, "parcours.prepa@test.tn")
    sess = c.post("/sessions").json()["session_token"]
    conv = c.post("/conversations", json={}, headers=H(token=token, session=sess)).json()["id"]
    c.post(f"/conversations/{conv}/orientation/start", headers=H(token=token, session=sess))
    with FakeOllama("Pour le cycle ingénieur, il faut un diplôme de prépa (MP/PC/PT) "
                    "[criteres-admission-ingenierie-iit-pdf].").active() as llm:
        reply = _send(c, conv, PREPA_TO_ENG, token=token, session=sess)
    assert llm.calls == 1  # la demande est traitée par le modèle…
    assert "Ma fhemtekch" not in reply and "cycle ingénieur" in reply
    status = c.get("/users/me/orientation", headers=H(token=token)).json()
    # … et le bac est compris comme obtenu, le parcours enregistré : l'entretien passe à la section du bac
    assert status["answered"] == 2 and status["pending_step"] == "bac_section"


def test_interview_answers_are_still_answers():
    assert not o.topical("n7eb informatique w math", strict=True)
    assert o.topical(PREPA_TO_ENG, strict=True)
    assert o.post_bac_studies(PREPA_TO_ENG) and not o.post_bac_studies("bac math 2024")


def test_refusal_phrasings_are_detected():
    from app.services_llm import _REFUSAL
    for text in ("Sam7ni, ma nejjemch njewbek 3la hedhi.", "el ma3loumet hedhi mech mawjouda fel sources",
                 "Je ne peux pas vous répondre", "Cette information n'est pas précisée dans le corpus"):
        assert _REFUSAL.search(text), text
    assert not _REFUSAL.search("La licence coûte 667 DT / 9 mois.")


def test_identity_question_presents_the_assistant():
    for q in ("chkoun enti ?", "Qui es-tu ?", "شكون انت ؟"):
        assert "SmartCampus AI" in (smalltalk.reply(q) or ""), q
    assert smalltalk.reply("chkoun el directeur ?") is None


def test_fees_absent_from_documents_are_flagged_not_borrowed():
    idx = nlu_index()
    # Frais ISB non publiés sur isb.tn (corpus 2026-12-12) ; Génie Civil a désormais ses frais (page officielle)
    a = nlu.analyze("9adech el frais mta3 licence finance isb ?", idx, [])
    assert "Finance" in nlu.missing_fees_note(a, idx)
    for q in ("9adech frais licence info ?", "frais genie informatique ?", "frais genie industriel ?",
              "9adech el frais mta3 cycle ingenieur genie civil ?"):
        assert nlu.missing_fees_note(nlu.analyze(q, idx, []), idx) == "", q
