"""Améliorations sans réentraînement : ambiguïté + historique, sigles IIT/ISB, grounding, derja/Arabizi, prompt.
Aucun appel à Ollama : le client est remplacé par un faux qui enregistre ce qu'il reçoit."""
import json
import sys
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

from app import llm_nlu as nlu
from app.config import settings
from app.services_llm import (CLARIFICATION_MODEL_LABEL, OllamaClient, _estimate_tokens, get_rag_corpus, llm_connector,
                              nlu_index)

from .conftest import H

MECA = [{"role": "user", "content": "Parle-moi de la licence mécatronique à l'IIT"},
        {"role": "assistant", "content": "La licence Mécatronique `[licence-mecatronique-iit]` forme des techniciens."}]


@pytest.fixture
def fake_llm():
    """Remplace l'appel Ollama ; `reply` = texte renvoyé, `calls` = messages reçus."""
    state = {"reply": "Réponse du modèle.", "calls": []}

    def fake_post(self, url, json=None, headers=None):
        state["calls"].append(json)
        return httpx.Response(200, json={"message": {"content": state["reply"]}}, request=httpx.Request("POST", url))

    @contextmanager
    def fake_stream(self, method, url, json=None, headers=None):
        state["calls"].append(json)
        body = "\n".join(__import__("json").dumps(x) for x in
                         [{"message": {"content": state["reply"]}}, {"done": True}]).encode()
        yield httpx.Response(200, content=body, request=httpx.Request(method, url))

    with patch.object(httpx.Client, "post", fake_post), patch.object(httpx.Client, "stream", fake_stream):
        yield state


def _a(text, history=None):
    return nlu.analyze(text, nlu_index(), history)


# ---------------------------------------------------------------------------
# 1. Questions ambiguës et historique
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("q,lang", [("C'est combien ?", "fr"), ("9adech ?", "arabizi"), ("kifeh ?", "arabizi"),
                                    ("قدّاش؟", "ar_tn"), ("Je veux m'inscrire", "fr"), ("kifeh netsajel ?", "arabizi"),
                                    ("Est-ce que je peux y accéder ?", "fr"), ("Quelle est la meilleure formation ?", "fr"),
                                    ("9adech men 3am tdoum el 9raya ?", "arabizi")])
def test_vague_questions_need_clarification(q, lang):
    a = _a(q)
    assert a.needs_clarification and a.language == lang


@pytest.mark.parametrize("q", ["Quelles sont les conditions d'admission ?", "Quelles formations proposez-vous ?",
                               "Quels sont les frais de la licence en informatique à l'IIT ?",
                               "chkoun reb7 el match lbare7 ?", "les frais de licence ?",
                               "Quelle est la date limite d'inscription à l'ISB ?", "Comment fonctionne l'inscription ?"])
def test_answerable_questions_are_not_vague(q):
    assert not _a(q).needs_clarification


def test_clarification_is_immediate_and_in_user_language(fake_llm):
    r = llm_connector.ask_direct("9adech ?")
    assert fake_llm["calls"] == []  # aucun appel au modèle
    assert r["model"] == CLARIFICATION_MODEL_LABEL and r["fallback_used"] is False
    assert "formation" in r["response"] and "9olli" in r["response"] and "?" in r["response"]
    r_ar = llm_connector.ask_direct("قدّاش؟")
    assert "قلّي" in r_ar["response"] and "préciser" in r_ar["response"]
    events = list(llm_connector.stream_direct("kifeh ?"))
    assert [e["type"] for e in events] == ["token", "done"] and fake_llm["calls"] == []


def test_follow_up_is_resolved_from_history(fake_llm):
    a = _a("9adech ?", MECA)
    assert a.resolved_from_history and not a.needs_clarification
    assert [d["document_id"] for d in nlu.retrieve(nlu_index(), a)] == ["licence-mecatronique-iit"]
    llm_connector.ask_direct("9adech ?", conversation_history=MECA)
    msgs = fake_llm["calls"][-1]["messages"]
    assert msgs[-1]["role"] == "user" and msgs[-1]["content"].startswith("9adech ?")
    assert "frais de scolarité" in msgs[-1]["content"] and "Mécatronique" in msgs[-1]["content"]
    assert "567 DT" in msgs[0]["content"]  # la fiche (avec ses frais) est dans le contexte
    assert msgs[1:3] == MECA  # l'historique est transmis


def test_conversation_endpoint_clarifies_then_resolves(c, fake_llm):
    sess = c.post("/sessions").json()["session_token"]
    conv_id = c.post("/conversations", json={}, headers=H(session=sess)).json()["id"]
    r1 = c.post(f"/conversations/{conv_id}/messages", json={"content": "9adech ?"}, headers=H(session=sess))
    assert r1.status_code == 201 and "9olli" in r1.json()["assistant_message"]["content"]
    assert fake_llm["calls"] == []
    c.post(f"/conversations/{conv_id}/messages", json={"content": "el licence mécatronique fel IIT"},
           headers=H(session=sess))
    r3 = c.post(f"/conversations/{conv_id}/messages/stream", json={"content": "w 9adech ?"}, headers=H(session=sess))
    assert r3.status_code == 200
    last = fake_llm["calls"][-1]["messages"][-1]["content"]
    assert "Mécatronique" in last  # « w 9adech ? » résolu grâce au message précédent de la conversation


# ---------------------------------------------------------------------------
# 2. Derja / Arabizi : normalisation et recherche
# ---------------------------------------------------------------------------
def test_derja_arabic_and_arabizi_understanding():
    a = _a("قدّاش الفلوس متاع الليسانس ميكاترونيك في IIT؟")
    assert a.language == "ar_tn" and "frais" in a.intents and a.anchors[0] == "licence-mecatronique-iit"
    b = _a("chnowa el chourout bech nodkhol l génie civil fel IIT ?")
    assert b.language == "arabizi" and "admission" in b.intents and b.anchors[0] == "ingenierie-genie-civil-iit"
    assert nlu.normalize("Génie Mécanique") == "genie mecanique"
    assert nlu.normalize("قدّاش") == "قداش"


def test_retrieval_completes_missing_fees_with_general_document():
    # Fiche sans montant (cas de l'ancienne fiche Génie Civil ; depuis le corpus 2026-12-12, toutes les fiches IIT
    # donnent leurs frais) : le document général des frais complète la fiche
    corpus = [dict(d) for d in get_rag_corpus()]
    gc = next(d for d in corpus if d["document_id"] == "ingenierie-genie-civil-iit")
    gc["content"] = "Cycle ingénieur en Génie Civil. Prérequis : Préparatoire ou Licence admise."
    idx = nlu.CorpusIndex(corpus)
    docs = [d["document_id"] for d in nlu.retrieve(idx, nlu.analyze("les frais du génie civil ?", idx, []))]
    assert docs[0] == "ingenierie-genie-civil-iit" and "frais-et-conditions-generales-iit" in docs


def test_full_documents_are_given_to_the_model(fake_llm):
    """Les extraits n'étaient que de 300 caractères : les frais de la licence informatique (après le 300e
    caractère du document général) étaient coupés."""
    llm_connector.ask_direct("Quels sont les frais de la licence informatique à l'IIT ?")
    system = fake_llm["calls"][-1]["messages"][0]["content"]
    assert "667 DT" in system


def test_institution_only_question_gets_catalogue():
    docs = nlu.select_documents(nlu_index(), _a("chnowa ISB ?"))
    assert len(docs) == 1 and "International School of Business" in docs[0]["content"]
    assert "licence-finance-isb" in docs[0]["content"] and "iit" not in docs[0]["document_id"]


# ---------------------------------------------------------------------------
# 3. Sigles IIT / ISB et grounding des montants
# ---------------------------------------------------------------------------
def test_wrong_acronym_expansions_are_corrected(fake_llm):
    fake_llm["reply"] = "L'IIT (Istituto Italiano di Tecnologia) et l'ISB (International School of Beirut)."
    out = llm_connector.ask_direct("Parle-moi de l'IIT et de l'ISB")["response"]
    assert "Institut International de Technologie" in out and "International School of Business" in out
    assert "Italiano" not in out and "Beirut" not in out
    assert nlu.fix_acronyms("IIT (Institut International de Technologie)")[1] == []


def test_unsupported_amounts_are_flagged(fake_llm):
    # Formation identifiée : un montant absent de tous les documents officiels est retiré (nouvelle génération,
    # puis réponse construite à partir des faits sourcés)
    fake_llm["reply"] = "La licence Mécatronique coûte 567 DT / 9 mois, et 9999 DT pour l'option robotique."
    out = llm_connector.ask_direct("Quels sont les frais de la licence mécatronique à l'IIT ?")["response"]
    assert "9999" not in out and "567" in out
    # Aucune formation identifiée : le montant reste signalé par la vérification automatique
    fake_llm["reply"] = "Les frais à l'IIT sont de 9999 DT par an."
    out = llm_connector.ask_direct("Combien ça coûte d'étudier à l'IIT ?")["response"]
    assert "Vérification automatique" in out and "9999" in out.split("Vérification automatique")[1]
    fake_llm["reply"] = "La licence Mécatronique : 567 DT / 9 mois (5103 DT) + 800 DT inscription."
    ok = llm_connector.ask_direct("Quels sont les frais de la licence mécatronique à l'IIT ?")["response"]
    assert "Vérification automatique" not in ok


def test_stream_done_event_carries_checked_text(fake_llm):
    fake_llm["reply"] = "IIT = Indian Institute of Technology, frais 4242 DT."
    done = list(llm_connector.stream_direct("Quels sont les frais de la licence mécatronique à l'IIT ?"))[-1]
    assert done["type"] == "done" and "Indian Institute" not in done["response"]
    assert "4242" not in done["response"] and "567" in done["response"]  # montant inventé remplacé par les faits


# ---------------------------------------------------------------------------
# 4. Prompt compact (modèle fine-tuné) et options de génération
# ---------------------------------------------------------------------------
@pytest.fixture
def finetuned_active():
    saved = (settings.llm_model_choice, settings.ollama_finetuned_model, llm_connector.client.model)
    settings.llm_model_choice, settings.ollama_finetuned_model = "finetuned", "smartcampus-derja-qwen3-4b"
    llm_connector.client.model = "smartcampus-derja-qwen3-4b"
    yield
    settings.llm_model_choice, settings.ollama_finetuned_model, llm_connector.client.model = saved


def test_finetuned_model_gets_training_prompt_and_token_cap(fake_llm, finetuned_active):
    llm_connector.ask_direct("Quels sont les frais de la licence mécatronique à l'IIT ?")
    call = fake_llm["calls"][-1]
    system = call["messages"][0]["content"]
    assert system.startswith(nlu.COMPACT_SYSTEM_PROMPT) and "DIRECTIVES FONDAMENTALES" not in system
    assert "[licence-mecatronique-iit]" in system
    # taille du prompt vérifiée en jetons, pas en caractères (repli : borne haute ; tokenizer réel : voir
    # tests/test_prompt_tokens_ollama.py)
    estimate = sum(_estimate_tokens(m["content"]) for m in call["messages"]) + 8
    assert estimate + settings.llm_compact_max_tokens + settings.llm_compact_ctx_margin <= settings.llm_compact_num_ctx
    assert call["options"]["num_predict"] == settings.llm_compact_max_tokens
    assert call["think"] is False and call["keep_alive"] == settings.ollama_keep_alive


def test_default_model_keeps_production_prompt(fake_llm):
    llm_connector.ask_direct("Quels sont les frais de la licence mécatronique à l'IIT ?")
    system = fake_llm["calls"][-1]["messages"][0]["content"]
    assert "DIRECTIVES FONDAMENTALES" in system and "[licence-mecatronique-iit]" in system


def test_compact_prompt_matches_training_prompt():
    """Le prompt compact doit rester identique à celui des données d'entraînement (pipeline Colab)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "notebooks" / "colab_training"))
    try:
        from smartcampus_ft.dataset_builder import TRAIN_SYSTEM_PROMPT
    except Exception:  # pipeline absent de ce déploiement
        pytest.skip("pipeline d'entraînement absent")
    assert nlu.COMPACT_SYSTEM_PROMPT == TRAIN_SYSTEM_PROMPT


def test_training_pipeline_extraction_unchanged():
    """Le pipeline Colab extrait le prompt, le lexique et les règles de services_llm.py : rien n'a changé."""
    root = Path(__file__).resolve().parent.parent
    frozen = root / "notebooks" / "colab_training" / "data" / "processed" / "backend_prompts.json"
    if not frozen.exists():
        pytest.skip("pipeline d'entraînement absent")
    sys.path.insert(0, str(root / "notebooks" / "colab_training"))
    from smartcampus_ft.backend_sources import extract_backend_prompts
    new = extract_backend_prompts(root / "app" / "services_llm.py")
    old = json.loads(frozen.read_text(encoding="utf-8"))
    for k in ("system_prompt_template", "keywords", "ambiguous_patterns", "greeting_reply", "no_info_reply",
              "clarification_prefix"):
        assert new[k] == old[k], k


def test_corpus_index_covers_all_documents():
    idx = nlu.CorpusIndex(get_rag_corpus())
    assert len(idx.docs) == len(get_rag_corpus()) and all(idx.aliases[d] for d in idx.docs
                                                          if idx.docs[d].get("formation"))


# ---------------------------------------------------------------------------
# 5. Conversation réelle signalée (2026-11-29) : fautes, suivi sans formation, intentions multiples
# ---------------------------------------------------------------------------
INFO_TURN = [{"role": "user", "content": "je veux choisir icence info"},
             {"role": "assistant", "content": "7asb el document officiel `[licence-informatique-presentation-generale-iit]` "
                                              "(IIT) : Prérequis : Bac Math, Sciences, Info, Économie & Gestion, Technique."}]


def test_typos_on_programme_names_are_corrected():
    idx = nlu_index()
    assert idx.correct_typos("icence info") == "licence info"
    assert idx.correct_typos("infomatique") == "informatique"
    assert idx.correct_typos("je veux des informations") == "je veux des informations"  # mot courant protégé


def test_two_programmes_named_in_one_message_are_both_kept():
    assert _a("prepa ? je veux icence info").anchors == ["licence-informatique-presentation-generale-iit",
                                                        "cycle-preparatoire-iit"]
    assert nlu_index().find_anchors("cycle ingenieur informatique") == ["ingenierie-genie-informatique-iit"]


def test_follow_up_with_intents_uses_programme_from_history():
    a = _a("fiha khidma mba3d w chnou tarifs", INFO_TURN)
    assert set(a.intents) == {"frais", "debouches"} and a.resolved_from_history
    assert a.history_anchors == ["licence-informatique-presentation-generale-iit"]  # pas « Business Economics »
    docs = [d["document_id"] for d in nlu.select_documents(nlu_index(), a)]
    assert docs[0] == "licence-informatique-presentation-generale-iit"
    assert "licence-big-data-iit" in docs and not any("isb" in d for d in docs)  # débouchés dans les parcours


def test_off_topic_follow_up_is_not_attached_to_history():
    assert not _a("chkoun reb7 el match lbare7 ?", INFO_TURN).resolved_from_history


def test_missing_intent_is_completed_from_official_documents(fake_llm):
    fake_llm["reply"] = "Frais : 667 DT / 9 mois (soit 6003 DT de scolarité) + 800 DT droit d'inscription."
    out = llm_connector.ask_direct("fiha khidma mba3d w chnou tarifs", conversation_history=INFO_TURN)["response"]
    assert "Débouchés (extraits des fiches officielles)" in out and "Data Scientist" in out
    assert "[licence-big-data-iit]" in out and "Vérification automatique" not in out


def test_compact_prompt_uses_small_context_and_trims_history(fake_llm, finetuned_active):
    long_history = []
    for i in range(6):
        long_history += [{"role": "user", "content": f"question {i} sur la licence informatique"},
                         {"role": "assistant", "content": "x" * 3000}]
    llm_connector.ask_direct("Quels sont les frais de la licence mécatronique à l'IIT ?", conversation_history=long_history)
    call = fake_llm["calls"][-1]
    assert call["options"]["num_ctx"] == settings.llm_compact_num_ctx
    # Ollama simulé ne compte pas les jetons : l'estimation de repli (borne haute mesurée avec le tokenizer du
    # modèle) doit tenir avec la réponse et la marge ; avec le vrai tokenizer : tests/test_prompt_tokens_ollama.py
    estimate = sum(_estimate_tokens(m["content"]) for m in call["messages"]) + 8
    assert estimate + settings.llm_compact_max_tokens + settings.llm_compact_ctx_margin <= settings.llm_compact_num_ctx
    assert call["messages"][1]["role"] == "user"  # l'historique gardé commence par l'utilisateur


def test_wanted_programme_comes_first_and_drives_follow_up(fake_llm):
    a = _a("prepa ? je veux icence info")
    assert a.anchors[0] == "licence-informatique-presentation-generale-iit" and a.wanted == [a.anchors[0]]
    llm_connector.ask_direct("prepa ? je veux icence info")
    assert "formation souhaitée par l'utilisateur : Licence en Informatique" in fake_llm["calls"][-1]["messages"][-1]["content"]
    # Le bot a répondu sur la prépa : la question suivante porte quand même sur ce que l'utilisateur veut
    hist = [{"role": "user", "content": "prepa ? je veux icence info"},
            {"role": "assistant", "content": "7asb el document officiel `[cycle-preparatoire-iit]` (IIT) ..."}]
    assert _a("fiha khidma mba3d w chnou tarifs", hist).history_anchors == ["licence-informatique-presentation-generale-iit"]


def test_requested_point_missing_from_documents_is_stated(fake_llm):
    fake_llm["reply"] = "Frais : 556 DT / 9 mois (national), 234 € / 9 mois (international)."
    hist = [{"role": "user", "content": "parle-moi de la prepa"}]
    out = llm_connector.ask_direct("fiha khidma mba3d w chnou tarifs", conversation_history=hist)["response"]
    assert "**Débouchés** : non précisés dans les documents officiels" in out


def test_citation_of_unprovided_document_is_flagged(fake_llm):
    fake_llm["reply"] = ("Licence `[licence-informatique-presentation-generale-iit]` : Prérequis : Bac Math.\n"
                         "Cycle prépa `[cycle-preparatoire-iit]` : Prérequis : Bac Math, Économie & Gestion.")
    out = llm_connector.ask_direct("je veux choisir icence info")["response"]
    assert "ne proviennent pas des documents officiels fournis" in out
    assert "`[cycle-preparatoire-iit]`" in out.split("Vérification automatique")[1]
    assert "licence-informatique" not in out.split("Vérification automatique")[1]


def test_compact_history_keeps_only_topic_of_previous_answers(fake_llm, finetuned_active):
    hist = [{"role": "user", "content": "prepa ?"},
            {"role": "assistant", "content": "7asb el document officiel `[cycle-preparatoire-iit]` (IIT) 3la **Prépa** :\n\n"
                                             "- Prérequis : bac scientifique.\n\nContact : ..."}]
    llm_connector.ask_direct("je veux choisir icence info", conversation_history=hist)
    sent = fake_llm["calls"][-1]["messages"]
    assert sent[2]["role"] == "assistant" and "Prérequis" not in sent[2]["content"]
    assert sent[2]["content"].startswith("7asb el document officiel `[cycle-preparatoire-iit]`")


def test_euro_amounts_are_checked():
    """« 1500 €/an » : le symbole € suivi d'un « / » échappait au contrôle des montants."""
    assert nlu.amounts_in("Frais : 1500 €/an") == {"1500"}
    assert nlu.amounts_in("234 € / 9 mois") == {"234"}
    text, unsupported = nlu.check_amounts("Frais de scolarité indicatifs : 1500 €/an.", "Aucun montant ici.")
    assert unsupported == ["1500"] and "1500" in text.split("\n\n", 1)[1]


def test_invented_urls_are_replaced():
    """Un document sans adresse : le modèle avait inventé « https://iit.tn/test/procedure-et-frais-dinscription/ »."""
    grounding = "Doc [licence-x-iit] (https://iit.tn/licences/) : Frais 600 DT."
    text = ("Source : https://iit.tn/test/procedure-et-frais-dinscription/ — voir aussi https://iit.tn/licences/. "
            "Contact : https://isb.tn/ ou https://exemple-invente.com/page.")
    out, invented = nlu.check_urls(text, grounding)
    assert "https://iit.tn/test" not in out and "Source : https://iit.tn/ —" in out
    assert "https://iit.tn/licences/." in out and "https://isb.tn/" in out
    assert "(lien non disponible)." in out and len(invented) == 2


@pytest.mark.parametrize("q, target", [
    ("ena kamalt prepa w n7eb na3mil cycle ingenieur", "criteres-admission-ingenierie-iit-pdf"),
    ("j'ai fini la prépa, je veux faire le cycle ingénieur génie civil", "ingenierie-genie-civil-iit"),
    ("كملت البريبا و نحب نقرا مهندس", "criteres-admission-ingenierie-iit-pdf"),
])
def test_completed_programme_is_background_not_the_subject(q, target):
    """« J'ai terminé la prépa et je veux le cycle ingénieur » : la réponse porte sur le cycle ingénieur."""
    a = _a(q)
    assert a.anchors[0] == target
    assert "cycle-preparatoire-iit" in a.completed and "cycle-preparatoire-iit" not in a.anchors
    docs = [d["document_id"] for d in nlu.retrieve(nlu_index(), a)]
    assert target in docs and "cycle-preparatoire-iit" not in docs
    note = nlu.multi_programme_note(a, nlu_index())
    assert "déjà terminé" in note and "Ne décris pas" in note


def test_programme_questions_without_completion_are_unchanged():
    assert _a("chnowa el frais mta3 prepa").anchors == ["cycle-preparatoire-iit"]
    a = _a("prepa ? je veux licence info")
    assert a.anchors[0] == "licence-informatique-presentation-generale-iit" and not a.completed


# --- Étape 2 : alias multilingues, règle de niveau, hors offre, calendrier --------------------------------------------
@pytest.mark.parametrize("q, doc", [
    ("قداش معاليم الهندسة الميكانيكية ؟", "ingenierie-genie-mecanique-iit"),
    ("شنوة الشروط باش ندخل للهندسة الإعلامية ؟", "ingenierie-genie-informatique-iit"),
    ("شنوة نقراو في ليسانس الاعلامية", "licence-informatique-presentation-generale-iit"),
    ("شكون ينجم يدخل للماستير متاع المحاسبة ؟", "mastere-comptabilite-isb"),
])
def test_arabic_aliases_and_level_rule(q, doc):
    assert _a(q).anchors[:1] == [doc]


@pytest.mark.parametrize("q, intent", [
    ("What is the registration fee at IIT?", "frais"),
    ("How long is the MBA?", "duree"),
    ("what are the requirements for SEIER", "admission"),
    ("قداش يدوم الماستر MBA ؟", "duree"),
])
def test_english_and_derja_intent_keywords(q, intent):
    assert intent in _a(q).intents


def test_out_of_offer_disciplines_are_detected_not_confused_with_offered_programmes():
    assert nlu.out_of_offer("عندكم طب الأسنان ؟") == "médecine dentaire"
    assert nlu.out_of_offer("3andkom formation fel tamridh ?") == "soins infirmiers"
    assert _a("licence génie informatique").out_of_offer is None


def test_calendar_questions_are_recognised_and_absent_from_corpus():
    assert nlu.asks_calendar("وقتاش تبدا القراية ؟") and nlu.asks_calendar("when do classes start?")
    assert not nlu.asks_calendar("Quand puis-je m'inscrire ?")
    idx = nlu_index()
    # Les fiches ISB publient rentrée et date limite (pages officielles) ; aucune date du calendrier côté IIT
    # (« taux de change au 1er octobre » n'en est pas une) : le contrôle porte sur les documents transmis
    assert nlu.docs_have_calendar([idx.docs["master-mba-isb"]])
    assert not nlu.docs_have_calendar([d for k, d in idx.docs.items() if k.endswith("-iit")])


def test_invented_amounts_and_ranges_are_detected():
    from app import facts
    assert nlu.amounts_in("frais indicatifs de 1500 à 2500 euros par an") == {"1500", "2500"}
    assert facts.check("1200 DT par mois (10800 DT par an)", nlu_index(), ["licence-droit-des-affaires-isb"],
                       ["frais"]) == ["10800", "1200"]
    assert facts.check("776 DT / 9 mois (6984 DT) + 800 DT", nlu_index(), ["architecture-iit"], ["frais"]) == []


@pytest.mark.parametrize("prev, q, doc", [
    ("How much is the mechatronics degree?", "and SEIER?", "licence-seier-iit"),
    ("9adech licence comptabilité ?", "w el master MBA ?", "master-mba-isb"),
    ("Combien coûte la licence big data ?", "Et pour la licence en droit des affaires ?", "licence-droit-des-affaires-isb"),
])
def test_elliptic_follow_up_keeps_the_previous_question(prev, q, doc):
    a = _a(q, [{"role": "user", "content": prev}])
    assert a.anchors[:1] == [doc] and a.intents == ["frais"]
