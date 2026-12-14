"""Table des faits sourcés (frais, durée, prérequis, débouchés), contrôle des valeurs et branche refus."""
from unittest.mock import patch

from app import facts as F
from app import llm_nlu as nlu
from app.services_llm import _ReplyPlan, llm_connector, nlu_index


def test_every_fact_is_an_exact_excerpt_with_its_source():
    idx = nlu_index()
    fs = F.facts(idx)
    assert {f.kind for f in fs} == set(F.KINDS)
    for f in fs:
        doc = idx.docs[f.source_id]
        assert f.excerpt.rstrip(".") in doc["content"]
        assert set(f.amounts) <= nlu.amounts_in(f.excerpt)
        assert f.status == (doc.get("statut_verification") or "")


def test_facts_are_linked_to_their_programme():
    idx = nlu_index()
    assert any("Bac scientifique" in f.value for f in F.own(idx, "licence-seier-iit", "prerequis"))
    assert any("Social Media Manager" in f.value for f in F.own(idx, "mastere-marketing-digital-fr-isb", "debouches"))
    assert [f.value for f in F.own(idx, "architecture-iit", "duree")] == ["6 ans"]
    assert F.own(idx, "cycle-preparatoire-iit", "prerequis")  # « accessible à partir d'un baccalauréat… »
    # la période de paiement (« 9 mois ») n'est pas une durée d'études
    assert not F.own(idx, "licence-seier-iit", "duree")


def test_parcours_inherit_from_their_parent_sheet_without_changing_the_source():
    idx = nlu_index()
    fees = F.own(idx, "licence-big-data-iit", "frais")
    # frais hérités (fiche parent, document général) + frais de la fiche Big Data elle-même (page officielle)
    assert {f.source_id for f in fees} == {"frais-et-conditions-generales-iit",
                                           "licence-informatique-presentation-generale-iit", "licence-big-data-iit"}
    for source in ("licence-informatique-presentation-generale-iit", "frais-et-conditions-generales-iit",
                   "licence-big-data-iit"):
        assert any("667" in f.amounts for f in fees if f.source_id == source), source
    # une fiche qui n'annonce pas « N parcours : » ne transmet rien (mécatronique ≠ parent de génie industriel)
    assert all(f.source_id != "licence-mecatronique-iit" for f in F.own(idx, "ingenierie-genie-industriel-iit", "frais"))


def test_missing_fact_is_announced_to_the_model():
    lines = F.context_lines(nlu_index(), ["licence-big-data-iit"], ["duree"])
    assert "non indiqué dans les documents officiels" in lines


def test_check_detects_wrong_amount_and_invented_duration():
    idx = nlu_index()
    assert F.check("La licence dure 3 ans et coûte 556 DT.", idx, ["licence-big-data-iit"], ["frais", "duree"]) \
        == ["556", "3 ans"]
    assert F.check("Cursus de 6 ans, 776 DT / 9 mois, inscription 800 DT.", idx, ["architecture-iit"],
                   ["frais", "duree"]) == []


def _plan(target, kinds, lang="fr"):
    return _ReplyPlan([{"role": "user", "content": "?"}], [], fact_targets=[target], fact_kinds=kinds, language=lang)


def test_invented_duration_is_regenerated_then_replaced_by_sourced_answer():
    with patch.object(llm_connector.client, "chat_completion", return_value={"content": "Elle dure 3 ans."}) as call:
        out = llm_connector._check_facts("La licence Big Data dure 3 ans.", _plan("licence-big-data-iit", ["duree"]))
    assert call.call_count == 1 and "3 ans" not in out and "non indiqué" in out


def test_refusal_branch_offers_a_human_contact():
    plan = _plan("licence-management-isb", ["frais"], "arabizi")
    out = llm_connector._offer_escalation("El fiche ma fihech les frais.", plan)
    assert plan.next_action == "escalate_human" and "conseiller" in out
    plan = _plan("licence-seier-iit", ["frais"])
    assert llm_connector._offer_escalation("567 DT / 9 mois.", plan) == "567 DT / 9 mois." and plan.next_action is None
