"""Tâche 4 : l'API renvoie la réponse de l'agent avec les références des documents transmis au modèle, et une
réponse explicite (sans appel au modèle) quand la recherche ne retrouve aucun passage fiable.
Aucun appel à Ollama : le client est remplacé par un faux qui enregistre ce qu'il reçoit."""
import json
from contextlib import contextmanager
from unittest.mock import patch

import httpx
import pytest

from app import rag_pipeline
from app.services_llm import NO_PASSAGE_MODEL_LABEL, llm_connector, no_passage_reply, source_refs

from .conftest import H

BIG_DATA = "Quels sont les frais de la licence big data à l'IIT ?"
NO_DOC_QUESTION = "Est-ce qu'il y a une piscine sur le campus ?"


@pytest.fixture
def fake_llm():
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


@pytest.fixture
def no_passage():
    """Recherche vectorielle qui ne retrouve rien (aucun extrait au-dessus du seuil de pertinence)."""
    empty = lambda *a, **k: []  # noqa: E731
    with patch.object(rag_pipeline, "db_semantic_search", lambda db: empty), \
            patch.object(rag_pipeline, "memory_semantic_search", lambda idx: empty), \
            patch("app.services_llm.semantic_documents", lambda *a, **k: []):
        yield


def _parse_sse(text):
    events = []
    for block in text.strip().split("\n\n"):
        name = data = None
        for line in block.splitlines():
            if line.startswith("event:"):
                name = line[6:].strip()
            elif line.startswith("data:"):
                data = json.loads(line[5:].strip())
        if name:
            events.append((name, data))
    return events


def _conv(c):
    sess = c.post("/sessions").json()["session_token"]
    return sess, c.post("/conversations", json={}, headers=H(session=sess)).json()["id"]


def test_source_refs_one_entry_per_document_with_official_metadata():
    docs = [{"document_id": "licence-big-data-iit", "formation": "Licence Big Data", "etablissement": "IIT",
             "source_url": "https://iit.tn/x", "statut_verification": "verifie", "similarity": 0.61234},
            {"document_id": "licence-big-data-iit", "content": "doublon"},
            {"document_id": "frais-iit", "etablissement": "IIT", "source_url": "https://iit.tn/frais"}]
    refs = source_refs(docs, "Les frais sont indiqués dans `[licence-big-data-iit]`.")
    assert [r["document_id"] for r in refs] == ["licence-big-data-iit", "frais-iit"]
    assert refs[0] == {"document_id": "licence-big-data-iit", "title": "Licence Big Data", "institution": "IIT",
                       "source_url": "https://iit.tn/x", "verification_status": "verifie", "similarity": 0.6123,
                       "cited": True}
    assert refs[1]["title"] == "frais-iit" and refs[1]["cited"] is False and refs[1]["similarity"] is None
    assert source_refs([], "x") == [] and source_refs(None) == []


def test_message_api_returns_the_documents_given_to_the_model(c, fake_llm):
    sess, conv_id = _conv(c)
    fake_llm["reply"] = "Les frais figurent dans la fiche `[licence-big-data-iit]`."
    r = c.post(f"/conversations/{conv_id}/messages", json={"content": BIG_DATA}, headers=H(session=sess))
    assert r.status_code == 201, r.text
    body = r.json()
    ids = [s["document_id"] for s in body["sources"]]
    assert "licence-big-data-iit" in ids and len(ids) == len(set(ids))
    # chaque référence correspond à un document réellement présent dans le contexte envoyé au modèle
    system = next(m["content"] for m in fake_llm["calls"][-1]["messages"] if m["role"] == "system")
    for s in body["sources"]:
        assert f"[{s['document_id']}]" in system
        assert s["source_url"] and s["source_url"].startswith("http")
    assert next(s for s in body["sources"] if s["document_id"] == "licence-big-data-iit")["cited"] is True


def test_stream_api_done_event_carries_the_sources(c, fake_llm):
    sess, conv_id = _conv(c)
    fake_llm["reply"] = "Voir `[licence-big-data-iit]`."
    r = c.post(f"/conversations/{conv_id}/messages/stream", json={"content": BIG_DATA}, headers=H(session=sess))
    done = _parse_sse(r.text)[-1]
    assert done[0] == "done"
    assert "licence-big-data-iit" in [s["document_id"] for s in done[1]["sources"]]


def test_tool_replies_have_an_empty_source_list(c, fake_llm):
    sess, conv_id = _conv(c)
    r = c.post(f"/conversations/{conv_id}/messages", json={"content": "Je veux réserver un rendez-vous"},
               headers=H(session=sess))
    assert r.status_code == 201 and r.json()["sources"] == []
    r = c.post(f"/conversations/{conv_id}/messages/stream", json={"content": "Je veux réserver un rendez-vous"},
               headers=H(session=sess))
    assert _parse_sse(r.text)[-1][1]["sources"] == []


def test_no_reliable_passage_gives_an_explicit_answer_without_calling_the_model(c, fake_llm, no_passage):
    sess, conv_id = _conv(c)
    r = c.post(f"/conversations/{conv_id}/messages", json={"content": NO_DOC_QUESTION}, headers=H(session=sess))
    assert r.status_code == 201, r.text
    body = r.json()
    text = body["assistant_message"]["content"]
    assert "aucun passage fiable" in text and "conseiller" in text
    assert body["sources"] == [] and body["next_action"] == "escalate_human"
    assert not any("messages" in (call or {}) for call in fake_llm["calls"])  # aucun appel au modèle de réponse


def test_no_reliable_passage_in_stream_and_llm_api(c, fake_llm, no_passage):
    sess, conv_id = _conv(c)
    r = c.post(f"/conversations/{conv_id}/messages/stream", json={"content": NO_DOC_QUESTION},
               headers=H(session=sess))
    done = _parse_sse(r.text)[-1][1]
    assert done["model"] == NO_PASSAGE_MODEL_LABEL and done["next_action"] == "escalate_human"
    assert "aucun passage fiable" in done["response"] and done["sources"] == []
    res = llm_connector.ask_direct(NO_DOC_QUESTION)
    assert res["model"] == NO_PASSAGE_MODEL_LABEL and res["sources"] == [] and res["next_action"] == "escalate_human"


def test_no_reliable_passage_answer_follows_the_language(fake_llm, no_passage):
    res = llm_connector.ask_direct("famma piscine fel campus ?")
    assert res["model"] == NO_PASSAGE_MODEL_LABEL and res["response"].startswith("Ma l9itech 7atta passage fiable")
    # langues reconnues par Qwen (l'analyse par règles des tests répond en français à l'anglais)
    assert no_passage_reply("en").startswith("I could not find any reliable passage")
    assert no_passage_reply("ar_tn").startswith("ما لقيتش")
    for lang in ("fr", "arabizi", "ar_tn", "en"):
        assert "ameni.trigui@iit.ens.tn" in no_passage_reply(lang) and "contact@isb.ens.tn" in no_passage_reply(lang)


def test_documented_facts_still_answer_when_search_finds_nothing(fake_llm, no_passage):
    """Formation identifiée : la table des faits officiels (fiche) reste transmise au modèle, pas de refus."""
    fake_llm["reply"] = "Les frais sont indiqués dans la fiche."
    res = llm_connector.ask_direct(BIG_DATA)
    assert res["model"] != NO_PASSAGE_MODEL_LABEL
    assert any("messages" in (call or {}) for call in fake_llm["calls"])
