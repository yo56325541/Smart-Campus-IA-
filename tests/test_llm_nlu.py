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
from app.services_llm import (CLARIFICATION_MODEL_LABEL, OllamaClient, get_rag_corpus, llm_connector,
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
    docs = [d["document_id"] for d in nlu.retrieve(nlu_index(), _a("les frais du génie civil ?"))]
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
    fake_llm["reply"] = "La licence Mécatronique coûte 567 DT / 9 mois, et 9999 DT pour l'option robotique."
    out = llm_connector.ask_direct("Quels sont les frais de la licence mécatronique à l'IIT ?")["response"]
    assert "Vérification automatique" in out and "9999" in out.split("Vérification automatique")[1]
    assert "567" not in out.split("Vérification automatique")[1]
    fake_llm["reply"] = "La licence Mécatronique : 567 DT / 9 mois (5103 DT) + 800 DT inscription."
    ok = llm_connector.ask_direct("Quels sont les frais de la licence mécatronique à l'IIT ?")["response"]
    assert "Vérification automatique" not in ok


def test_stream_done_event_carries_checked_text(fake_llm):
    fake_llm["reply"] = "IIT = Indian Institute of Technology, frais 4242 DT."
    done = list(llm_connector.stream_direct("Quels sont les frais de la licence mécatronique à l'IIT ?"))[-1]
    assert done["type"] == "done" and "Institut International de Technologie" in done["response"]
    assert "Vérification automatique" in done["response"]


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
    assert len(system) < 2500 and "[licence-mecatronique-iit]" in system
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
