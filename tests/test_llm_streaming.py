"""Affichage progressif (streaming SSE) des réponses du LLM : filtre <think>, flux Ollama, repli et API."""
import json
from contextlib import contextmanager
from unittest.mock import patch

import httpx

from app.config import settings
from app.services_llm import OllamaClient, _ThinkStreamFilter, llm_connector

from .conftest import H


def _feed_all(chunks):
    f = _ThinkStreamFilter()
    out = "".join(f.feed(c) for c in chunks) + f.flush()
    return out


def test_think_filter_handles_split_tags():
    assert _feed_all(["<thi", "nk>\nraisonnement\n</th", "ink>\n\n", "Bonjour", " !"]) == "Bonjour !"
    assert _feed_all(["Réponse ", "directe"]) == "Réponse directe"
    assert _feed_all(["a < b et ", "<", "b>"]) == "a < b et <b>"
    assert _feed_all(["<think>jamais fermé"]) == ""


def _ndjson_stream(lines, status=200):
    @contextmanager
    def fake_stream(self, method, url, json=None, headers=None):
        req = httpx.Request(method, url)
        body = "\n".join(__import__("json").dumps(x) for x in lines).encode()
        yield httpx.Response(status, content=body, request=req)
    return fake_stream


def test_chat_stream_yields_deltas_then_done():
    lines = [{"message": {"content": "<think>\n\n</think>\n\n"}},
             {"message": {"content": "La licence "}},
             {"message": {"content": "dure 3 ans."}},
             {"message": {"content": ""}, "done": True, "eval_count": 7}]
    with patch.object(httpx.Client, "stream", _ndjson_stream(lines)):
        events = list(OllamaClient().chat_stream([{"role": "user", "content": "x"}]))
    assert "".join(e["delta"] for e in events if "delta" in e) == "La licence dure 3 ans."
    assert events[-1]["done"] and events[-1]["eval_count"] == 7 and events[-1]["ttft_ms"] is not None


def test_stream_events_falls_back_when_ollama_down():
    def down(self, *a, **k):
        raise httpx.ConnectError("refused")
    saved = settings.llm_fallback_enabled
    settings.llm_fallback_enabled = True
    try:
        with patch.object(httpx.Client, "stream", down):
            events = list(llm_connector.stream_events([{"role": "user", "content": "x"}], "aslema"))
    finally:
        settings.llm_fallback_enabled = saved
    assert events[-1]["type"] == "done" and events[-1]["fallback_used"] is True
    assert events[0]["type"] == "token" and events[0]["content"] == events[-1]["response"]


def test_stream_events_adds_financial_notice_in_done():
    lines = [{"message": {"content": "La licence coûte 4 500 DT."}}, {"done": True}]
    with patch.object(httpx.Client, "stream", _ndjson_stream(lines)):
        events = list(llm_connector.stream_events([{"role": "user", "content": "x"}], "combien les frais ?"))
    done = events[-1]
    assert done["type"] == "done" and done["fallback_used"] is False
    assert "indicatif" in done["response"].lower()


def _parse_sse(text):
    out = []
    for block in text.strip().split("\n\n"):
        ev, data = None, None
        for line in block.splitlines():
            if line.startswith("event: "):
                ev = line[7:]
            elif line.startswith("data: "):
                data = json.loads(line[6:])
        out.append((ev, data))
    return out


def test_conversation_stream_endpoint_persists_messages(c):
    sess = c.post("/sessions").json()["session_token"]
    conv_id = c.post("/conversations", json={}, headers=H(session=sess)).json()["id"]
    lines = [{"message": {"content": "Bonjour, "}}, {"message": {"content": "voici la réponse."}}, {"done": True}]
    with patch.object(httpx.Client, "stream", _ndjson_stream(lines)):
        r = c.post(f"/conversations/{conv_id}/messages/stream",
                   json={"content": "Quelles licences propose l'IIT ?"}, headers=H(session=sess))
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    events = _parse_sse(r.text)
    kinds = [e for e, _ in events]
    assert kinds[0] == "user_message" and kinds[-1] == "done" and "token" in kinds
    done = events[-1][1]
    # Mode visiteur : réponse du modèle, puis courte invitation à créer un compte
    assert done["response"].startswith("Bonjour, voici la réponse.")
    assert "Crée ton compte" in done["response"]
    assert done["assistant_message"]["content"] == done["response"]
    msgs = c.get(f"/conversations/{conv_id}/messages", headers=H(session=sess)).json()
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    assert msgs[1]["content"] == done["response"]


def test_conversation_stream_rejects_foreign_conversation(c):
    s1 = c.post("/sessions").json()["session_token"]
    s2 = c.post("/sessions").json()["session_token"]
    conv_id = c.post("/conversations", json={}, headers=H(session=s1)).json()["id"]
    r = c.post(f"/conversations/{conv_id}/messages/stream", json={"content": "x"}, headers=H(session=s2))
    assert r.status_code == 404


def test_think_option_sent_and_dropped_if_rejected():
    sent = []

    def fake_post(self, url, json=None, headers=None):
        sent.append(dict(json))
        req = httpx.Request("POST", url)
        if "think" in json:
            return httpx.Response(400, json={"error": "invalid option: think"}, request=req)
        return httpx.Response(200, json={"message": {"content": "OK"}}, request=req)

    client = OllamaClient()
    with patch.object(httpx.Client, "post", fake_post):
        assert client.chat_completion([{"role": "user", "content": "x"}])["content"] == "OK"
        assert sent[0]["think"] is False and "think" not in sent[1]
        client.chat_completion([{"role": "user", "content": "x"}])
    assert "think" not in sent[2]  # mémorisé : plus renvoyé
