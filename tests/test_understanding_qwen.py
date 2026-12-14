"""Moteur de compréhension Qwen (sortie simulée : aucun appel au modèle) et traçabilité des montants."""
from unittest.mock import patch

import pytest

from app import fee_facts
from app import llm_nlu as nlu
from app import rag_pipeline as rp
from app import understanding as U
from app.config import settings
from app.services_llm import _ReplyPlan, llm_connector, nlu_index


def _out(but, form=(), langue="fr", etab="-", suite=False, fr=""):
    return {"but": but, "langue": langue, "etab": etab, "suite": suite, "fr": fr,
            "form": [{"nom": n, "role": r} for n, r in form]}


def _understand(query, data, history=()):
    with patch.object(U, "call_qwen", return_value=data):
        return U.understand(query, list(history), nlu_index())


# ---------------------------------------------------------------------------
# Validation et liaison des formations
# ---------------------------------------------------------------------------
def test_programme_named_by_qwen_is_linked_and_institution_comes_from_the_sheet():
    u = _understand("Combien coûte la licence Big Data ?", _out("frais", [("Licence Big Data", "cible")]))
    assert u.source == "qwen" and u.intent == "frais"
    assert u.targets == ["licence-big-data-iit"] and u.institution == "IIT"


def test_written_level_selects_the_right_sheet():
    u = _understand("mastere droit des affaires chnowa fih ?",
                    _out("contenu", [("Mastère Droit des Affaires", "cible")], langue="arabizi"))
    assert u.targets == ["mastere-droit-affaires-co-construit-isb"]
    u = _understand("Combien je paie pour le génie industriel ?", _out("frais", [("Licence Génie Industriel", "cible")]))
    assert u.targets == ["ingenierie-genie-industriel-iit"]  # niveau mal écrit : le domaine l'emporte


def test_completed_path_is_context_not_target():
    u = _understand("kamalt prepa, n7eb genie civil",
                    _out("parcours", [("Cycle préparatoire", "fait"), ("Génie Civil", "cible")], langue="arabizi"))
    assert u.completed == ["cycle-preparatoire-iit"] and u.targets == ["ingenierie-genie-civil-iit"]
    a = U.to_analysis(u, "kamalt prepa, n7eb genie civil", [], nlu_index())
    assert a.wanted == ["ingenierie-genie-civil-iit"] and "cycle-preparatoire-iit" not in a.anchors


def test_invented_programme_is_dropped_and_question_stays_vague():
    u = _understand("et les débouchés ?", _out("debouches", [("Mastère Audit Interne", "cible")], suite=True,
                                                fr="débouchés mastère audit interne"))
    assert u.targets == [] and u.intent == "imprecis" and u.query_fr == ""


def test_follow_up_takes_the_programme_of_the_previous_exchange():
    history = [{"role": "user", "content": "parlez-moi de la licence marketing"},
               {"role": "assistant", "content": "D'après [licence-marketing-isb] : marketing digital, CRM…"}]
    u = _understand("w 9adech ?", _out("frais", langue="arabizi", suite=True), history)
    assert u.targets == ["licence-marketing-isb"] and u.intent == "frais"


def test_language_must_match_the_script():
    u = _understand("ahla sba7 el khir", _out("politesse", langue="ar_tn"))
    assert u.language == "arabizi"
    u = _understand("عسلامة", _out("politesse", langue="fr"))
    assert u.language == "ar_tn"


def test_out_of_scope_is_checked_against_the_sheets():
    u = _understand("Is there a law degree at ISB?", _out("hors_offre", langue="en", etab="ISB", fr="licence droit des affaires"))
    assert u.intent != "hors_offre" and u.targets
    u = _understand("Vous formez des pilotes ?", _out("hors_offre", fr="formation pilote de ligne"))
    assert u.intent == "hors_offre" and u.targets == []


def test_rules_take_over_when_qwen_fails():
    u = _understand("9adech frais licence info ?", None)
    assert u.source == "rules" and u.intent == "frais"
    assert u.targets == ["licence-informatique-presentation-generale-iit"]


# ---------------------------------------------------------------------------
# Routage du graphe selon l'intention
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("query,data,route", [
    ("slm", _out("politesse", langue="arabizi"), "smalltalk"),
    ("chnowa t9arriw ?", _out("catalogue", langue="arabizi"), "catalogue"),
    ("fama medecine ?", _out("hors_offre", langue="arabizi", fr="médecine"), "out_of_scope"),
    ("w kifeh ?", _out("imprecis", langue="arabizi"), "clarify"),
    ("frais licence finance ?", _out("frais", [("Licence Finance", "cible")]), "retrieve"),
])
def test_graph_routes_by_intent(monkeypatch, query, data, route):
    monkeypatch.setattr(settings, "nlu_engine", "qwen")
    with patch.object(U, "call_qwen", return_value=data):
        r = rp.run_pipeline(query, [], index=nlu_index())
    assert r.route == route and r.understanding.source == "qwen"
    assert r.trace[0].startswith("understand[qwen")


# ---------------------------------------------------------------------------
# Traçabilité des montants
# ---------------------------------------------------------------------------
def test_fee_facts_link_each_amount_to_programmes_and_source():
    facts = fee_facts.facts(nlu_index())
    seier = next(f for f in facts if f.source_id == "frais-et-conditions-generales-iit" and "567" in f.amounts)
    assert set(seier.programmes) == {"licence-seier-iit", "licence-mecatronique-iit"}
    general = [f for f in facts if not f.programmes]
    assert general and all("800" in f.amounts for f in general)
    for f in facts:  # chaque montant figure dans l'extrait
        assert set(f.amounts) <= nlu.amounts_in(f.excerpt)


def test_amount_of_another_programme_is_detected():
    idx = nlu_index()
    assert fee_facts.check("La licence Génie Logiciel coûte 556 DT / 9 mois.", idx, ["licence-genie-logiciel-iit"]) == ["556"]
    assert fee_facts.check("667 DT / 9 mois, 189 €, droit d'inscription 800 DT.", idx,
                           ["licence-genie-logiciel-iit"]) == []


def _fee_plan(target):
    return _ReplyPlan([{"role": "user", "content": "frais ?"}], [], fact_targets=[target], fact_kinds=["frais"], language="fr")


def test_wrong_amount_triggers_one_regeneration():
    good = "La licence Génie Logiciel coûte 667 DT / 9 mois [frais-et-conditions-generales-iit]."
    with patch.object(llm_connector.client, "chat_completion", return_value={"content": good}) as call:
        out = llm_connector._check_facts("Génie Logiciel : 556 DT / 9 mois.", _fee_plan("licence-genie-logiciel-iit"))
    assert out == good and call.call_count == 1


def test_persisting_error_gives_the_sourced_answer():
    # Frais ISB non publiés sur isb.tn (corpus 2026-12-12) ; Génie Civil a désormais ses frais (page officielle)
    with patch.object(llm_connector.client, "chat_completion", return_value={"content": "Finance : 778 DT."}):
        out = llm_connector._check_facts("Finance : 778 DT / 9 mois.", _fee_plan("licence-finance-isb"))
    assert "778" not in out and "non indiqué" in out


# ---------------------------------------------------------------------------
# Fiabilité de l'appel, validation des entités, exemples choisis selon la question
# ---------------------------------------------------------------------------
def test_output_is_validated_against_the_schema():
    assert U.valid_output(_out("frais", [("Licence Finance", "cible")]))
    assert not U.valid_output({"but": "frais"})
    assert not U.valid_output({**_out("frais"), "but": "prix"})
    assert not U.valid_output({**_out("frais"), "form": [{"nom": "x", "role": "autre"}]})


def test_cold_model_gets_a_long_timeout_and_invalid_json_is_retried(monkeypatch):
    seen = []

    class _Resp:
        def __init__(self, content):
            self._c = content

        def raise_for_status(self):
            pass

        def json(self):
            return {"message": {"content": self._c}}

    class _Client:
        def __init__(self, timeout):
            seen.append(("timeout", timeout))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, json):
            seen.append(("predict", json["options"]["num_predict"]))
            return _Resp('{"but":"frais"' if len([s for s in seen if s[0] == "predict"]) == 1
                         else '{"but":"frais","langue":"fr","etab":"-","form":[],"suite":false,"fr":"frais"}')

    monkeypatch.setattr(U, "_model_loaded", lambda m: False)
    monkeypatch.setattr(U.httpx, "Client", _Client)
    data = U.call_qwen([{"role": "user", "content": "x"}])
    assert data and data["but"] == "frais"
    assert ("timeout", max(settings.nlu_llm_timeout_seconds, 180.0)) in seen  # chargement non interrompu
    assert [s[1] for s in seen if s[0] == "predict"] == [120, 200]           # sortie tronquée : second essai


def test_programme_written_in_the_message_overrides_a_wrong_translation():
    u = _understand("قداش من عام تدوم الهندسة الصناعية ؟",
                    _out("duree", [("Génie des Procédés", "cible")], langue="ar_tn"))
    assert u.targets == ["ingenierie-genie-industriel-iit"]
    u = _understand("What careers are open after the MBA?",
                    _out("debouches", [("Master Management et Marketing", "cible")], langue="en"))
    assert u.targets == ["master-mba-isb"]


def test_generic_engineering_cycle_and_missing_programme():
    u = _understand("Le cycle ingénieur dure combien de temps ?", _out("imprecis"))
    assert u.targets and u.institution == "IIT"
    assert _understand("et les débouchés ?", _out("debouches")).intent == "imprecis"
    assert _understand("What is the registration fee at IIT?", _out("frais", langue="en", etab="IIT")).intent == "frais"


def test_examples_are_chosen_for_the_question_and_never_from_evaluation_sets():
    import json
    bank = {e["q"].strip().lower() for e in U.EXAMPLES}
    for f in ("data/eval_dev_nlu_v2.json", "data/eval_dev_understanding.json", "data/eval_comprehension_heldout.json"):
        with open(f, encoding="utf-8") as fh:
            assert not bank & {c["q"].strip().lower() for c in json.load(fh)["cases"]}
    msgs = U.build_messages("Combien coûte la licence finance ?", [], nlu_index())
    assert msgs[0]["role"] == "system" and len(msgs) == 2 + 2 * U.N_EXAMPLES


# ---------------------------------------------------------------------------
# Erreurs restantes (12/12/2026) : licence → cycle ingénieur, paraphrase sans formation, politesse
# ---------------------------------------------------------------------------
ENG = ["criteres-admission-ingenierie-iit-pdf", "procedure-admission-ingenierie-iit"]


@pytest.mark.parametrize("query,data", [
    ("J'ai une licence en informatique, est-ce que je peux entrer en cycle ingénieur ?",
     _out("admission", [("Licence Informatique", "fait")])),
    ("Titulaire d'une licence SEIER, quelles écoles d'ingénieur me sont ouvertes ?",
     _out("orientation", [("Licence SEIER", "cible")])),
    ("I have a bachelor in embedded systems, can I join the engineering cycle?",
     _out("admission", [("Licence Systèmes Embarqués et IoT", "cible")], langue="en")),
])
def test_licence_to_engineering_cycle_is_a_path_with_the_licence_as_completed(query, data):
    u = _understand(query, data)
    assert u.intent == "parcours" and len(u.completed) == 1 and u.completed[0].startswith("licence-")
    assert u.targets == ENG


def test_licence_to_named_engineering_speciality_keeps_the_speciality():
    u = _understand("Après ma licence mécatronique, comment accéder au génie mécanique ?",
                    _out("parcours", [("Licence Mécatronique", "fait"), ("Génie Mécanique", "cible")]))
    assert u.completed == ["licence-mecatronique-iit"] and u.targets[0] == "ingenierie-genie-mecanique-iit"


def test_comparison_licence_or_engineering_is_not_turned_into_a_path():
    u = _understand("Licence informatique ou cycle ingénieur, que choisir ?",
                    _out("comparaison", [("Licence Informatique", "cible")]))
    assert u.intent == "comparaison"


def test_domain_description_without_programme_is_orientation_not_vague():
    u = _understand("Un métier dans la gestion des entrepôts et des stocks, c'est possible chez vous ?",
                    _out("debouches", fr="métier gestion entrepôts stocks"))
    assert u.intent == "orientation"
    for q in ("et les débouchés ?", "Combien d'années ?", "شنوة الشروط ؟"):
        assert U.domain_words(q, nlu_index()) == [], q


def test_prompt_maps_fee_reduction_to_scholarship():
    assert "réduction ou exonération des frais" in U._SYSTEM and "تخفيض" in U._SYSTEM


@pytest.mark.parametrize("query,lang,hint,start", [
    ("السلام عليكم", "ar_tn", "bonjour", "وعليكم السلام"),
    ("صباح النور", "ar_tn", "bonjour", "أهلا بيك"),
    ("شكرا برشا على المعلومات", "ar_tn", "merci", "بلا جميل"),
    ("بالسلامة، نهارك زين", "ar_tn", "au revoir", "بالسلامة"),
    ("y3aychek, merci", "arabizi", "merci", "Bla jmil"),
    ("Good evening!", "en", "bonsoir", "Hello"),
])
def test_polite_reply_is_fixed_and_in_the_understood_language(query, lang, hint, start):
    from app import smalltalk
    assert smalltalk.polite_reply(query, lang, hint).startswith(start)


def test_smalltalk_route_answers_without_the_model_and_is_labelled_smalltalk(monkeypatch):
    monkeypatch.setattr(settings, "nlu_engine", "qwen")
    with patch.object(U, "call_qwen", return_value=_out("politesse", langue="ar_tn", fr="bonjour")), \
            patch.object(llm_connector.client, "chat_completion") as gen:
        events = list(llm_connector.stream_direct("السلام عليكم", conversation_history=[]))
    done = events[-1]
    assert gen.call_count == 0 and done["route"] == "smalltalk" and done["model"] == "smartcampus-smalltalk"
    assert done["response"].startswith("وعليكم السلام")


def test_what_comes_after_takes_the_previous_programme_as_the_starting_point():
    history = [{"role": "user", "content": "ena fel prepa fel IIT"},
               {"role": "assistant", "content": "7asb [cycle-preparatoire-iit] : 2 ans de prépa intégrée."}]
    u = _understand("w chnowa elli ba3dha ?", _out("orientation", langue="arabizi", suite=True), history)
    assert u.intent == "parcours" and u.completed == ["cycle-preparatoire-iit"] and u.targets == []
    u = _understand("ena fel prepa tawa, ba3d chnowa el ikhtiyarat ?",
                    _out("orientation", [("Cycle préparatoire", "cible")], langue="arabizi"))
    assert u.intent == "parcours" and u.current == ["cycle-preparatoire-iit"] and u.targets == []
    # un master demandé « après la licence » reste une cible
    u = _understand("Après ma licence finance, quel master ?",
                    _out("parcours", [("Licence Finance", "fait")]))
    assert u.completed == ["licence-finance-isb"]
