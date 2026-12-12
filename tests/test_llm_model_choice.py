"""Choix optionnel entre le modèle Ollama existant et le modèle fine-tuné (pipeline Colab)."""
from unittest.mock import patch

import httpx
import pytest
from pydantic import ValidationError

from app.config import Settings, settings
from app.services_llm import LLMModelNotFoundError, OllamaClient, resolve_active_model_name, strip_think_blocks


@pytest.fixture
def model_settings():
    saved = (settings.llm_model_choice, settings.ollama_finetuned_model, settings.llm_finetuned_fallback_to_default)
    yield settings
    settings.llm_model_choice, settings.ollama_finetuned_model, settings.llm_finetuned_fallback_to_default = saved


def test_default_choice_keeps_current_model(model_settings):
    model_settings.llm_model_choice = "default"
    model_settings.ollama_finetuned_model = "smartcampus-derja-qwen3-8b"
    assert resolve_active_model_name() == settings.ollama_model
    assert OllamaClient().model == settings.ollama_model


def test_finetuned_choice_selects_finetuned_model(model_settings):
    model_settings.llm_model_choice = "finetuned"
    model_settings.ollama_finetuned_model = "smartcampus-derja-qwen3-8b"
    client = OllamaClient()
    assert client.model == "smartcampus-derja-qwen3-8b"
    assert client.default_model == settings.ollama_model


def test_finetuned_choice_without_name_falls_back(model_settings):
    model_settings.llm_model_choice = "finetuned"
    model_settings.ollama_finetuned_model = "  "
    assert resolve_active_model_name() == settings.ollama_model


def test_invalid_choice_rejected():
    with pytest.raises(ValidationError):
        Settings(llm_model_choice="gpt")


def _fake_post_factory(missing_model):
    calls = []

    def fake_post(self, url, json=None, headers=None):
        calls.append(json["model"])
        req = httpx.Request("POST", url)
        if json["model"] == missing_model:
            return httpx.Response(404, json={"error": "model not found"}, request=req)
        return httpx.Response(200, json={"message": {"content": "<think>\n\n</think>\n\nRéponse OK"}}, request=req)

    return fake_post, calls


def test_missing_finetuned_model_falls_back_to_default(model_settings):
    model_settings.llm_model_choice = "finetuned"
    model_settings.ollama_finetuned_model = "smartcampus-derja-qwen3-8b"
    model_settings.llm_finetuned_fallback_to_default = True
    fake_post, calls = _fake_post_factory("smartcampus-derja-qwen3-8b")
    with patch.object(httpx.Client, "post", fake_post):
        res = OllamaClient().chat_completion([{"role": "user", "content": "Bonjour"}])
    assert calls == ["smartcampus-derja-qwen3-8b", settings.ollama_model]
    assert res["model"] == settings.ollama_model
    assert res["fallback_from_model"] == "smartcampus-derja-qwen3-8b"
    assert res["content"] == "Réponse OK"  # bloc <think> retiré


def test_missing_finetuned_model_without_fallback_raises(model_settings):
    model_settings.llm_model_choice = "finetuned"
    model_settings.ollama_finetuned_model = "smartcampus-derja-qwen3-8b"
    model_settings.llm_finetuned_fallback_to_default = False
    fake_post, _ = _fake_post_factory("smartcampus-derja-qwen3-8b")
    with patch.object(httpx.Client, "post", fake_post), pytest.raises(LLMModelNotFoundError):
        OllamaClient().chat_completion([{"role": "user", "content": "Bonjour"}])


def test_missing_default_model_still_raises(model_settings):
    """Le comportement historique (404 sur le modèle par défaut) est inchangé."""
    model_settings.llm_model_choice = "default"
    fake_post, calls = _fake_post_factory(settings.ollama_model)
    with patch.object(httpx.Client, "post", fake_post), pytest.raises(LLMModelNotFoundError):
        OllamaClient().chat_completion([{"role": "user", "content": "Bonjour"}])
    assert calls == [settings.ollama_model]


@pytest.mark.parametrize("failure", ["timeout", "server_error"])
def test_finetuned_errors_fall_back_to_default(model_settings, failure):
    """Timeout ou erreur 5xx (ex. mémoire insuffisante pour le 8B) -> modèle existant."""
    model_settings.llm_model_choice = "finetuned"
    model_settings.ollama_finetuned_model = "smartcampus-derja-qwen3-8b"
    model_settings.llm_finetuned_fallback_to_default = True
    calls = []

    def fake_post(self, url, json=None, headers=None):
        calls.append(json["model"])
        req = httpx.Request("POST", url)
        if json["model"] == "smartcampus-derja-qwen3-8b":
            if failure == "timeout":
                raise httpx.ReadTimeout("trop lent", request=req)
            return httpx.Response(500, json={"error": "model requires more system memory"}, request=req)
        return httpx.Response(200, json={"message": {"content": "Réponse du modèle existant"}}, request=req)

    with patch.object(httpx.Client, "post", fake_post):
        res = OllamaClient().chat_completion([{"role": "user", "content": "Bonjour"}])
    assert calls == ["smartcampus-derja-qwen3-8b", settings.ollama_model]
    assert res["content"] == "Réponse du modèle existant"
    assert res["fallback_from_model"] == "smartcampus-derja-qwen3-8b" and res["fallback_reason"]


def test_default_model_errors_unchanged(model_settings):
    """Sans modèle fine-tuné, un timeout lève toujours LLMTimeoutError (comportement historique)."""
    from app.services_llm import LLMError, LLMTimeoutError

    model_settings.llm_model_choice = "default"

    def fake_timeout(self, url, json=None, headers=None):
        raise httpx.ReadTimeout("trop lent", request=httpx.Request("POST", url))

    with patch.object(httpx.Client, "post", fake_timeout), pytest.raises(LLMTimeoutError):
        OllamaClient().chat_completion([{"role": "user", "content": "Bonjour"}])

    def fake_500(self, url, json=None, headers=None):
        return httpx.Response(500, json={"error": "boom"}, request=httpx.Request("POST", url))

    with patch.object(httpx.Client, "post", fake_500), pytest.raises(LLMError):
        OllamaClient().chat_completion([{"role": "user", "content": "Bonjour"}])


def test_explicit_model_never_falls_back(model_settings):
    model_settings.llm_model_choice = "finetuned"
    model_settings.ollama_finetuned_model = "smartcampus-derja-qwen3-8b"
    fake_post, calls = _fake_post_factory("modele-explicite")
    with patch.object(httpx.Client, "post", fake_post), pytest.raises(LLMModelNotFoundError):
        OllamaClient().chat_completion([{"role": "user", "content": "x"}], model="modele-explicite")
    assert calls == ["modele-explicite"]


def test_strip_think_blocks():
    assert strip_think_blocks("<think>raisonnement</think>\nRéponse") == "Réponse"
    assert strip_think_blocks("Réponse sans balise") == "Réponse sans balise"
    assert strip_think_blocks("") == ""
