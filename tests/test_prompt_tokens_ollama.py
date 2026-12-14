"""Limite du contexte du prompt compact vérifiée avec le tokenizer réel du modèle.

Le nombre de jetons est celui d'Ollama (prompt_eval_count : tokenizer et gabarit de chat du modèle fine-tuné), pas
une estimation en caractères. Contrôle : jetons du prompt (règles + documents + historique + question enrichie) +
jetons réservés à la réponse + marge ≤ num_ctx (2048).

Ces tests ont besoin d'Ollama avec le modèle fine-tuné ; ils sont ignorés sinon (CI sans GPU).
"""
import pytest

from app.config import settings
from app.services_llm import _estimate_tokens, llm_connector

MODEL = "smartcampus-derja-qwen3-4b"

# Questions aux prompts les plus longs mesurés (fiches complètes, comparaison, frais + débouchés) et langues variées
QUESTIONS = [
    "Quels sont les frais de la licence mécatronique à l'IIT ?",
    "chnowa el far9 bin licence info w cycle ingenieur ?",
    "شنوة الشروط باش ندخل للهندسة الإعلامية ؟",
    "fiha khidma mba3d licence info w chnou tarifs ?",
    "What are the modules of the Master in Science Finance at ISB?",
    "9adech el frais mta3 genie mecanique ?",
]

# Historique long : arabe (≈ 2 caractères par jeton), arabizi et français
LONG_HISTORY = []
for i in range(3):
    LONG_HISTORY += [
        {"role": "user", "content": "نحب نعرف أكثر على الفورماسيون هاذي و الشروط متاعها و المعاليم و الخدمة بعد " * 6},
        {"role": "assistant", "content": "7asb el document officiel, " + "el licence fiha barcha modules w stages. " * 20},
        {"role": "user", "content": f"Et pour la question {i}, quels sont les débouchés et la durée exacte ? " * 5},
        {"role": "assistant", "content": "D'après les documents officiels, " + "la formation dure trois ans. " * 30},
    ]


@pytest.fixture(scope="module")
def real_model():
    saved = (settings.llm_model_choice, settings.ollama_finetuned_model, llm_connector.client.model)
    settings.llm_model_choice, settings.ollama_finetuned_model = "finetuned", MODEL
    llm_connector.client.model = MODEL
    if llm_connector.client.count_prompt_tokens([{"role": "user", "content": "test"}],
                                                num_ctx=settings.llm_compact_num_ctx) is None:
        settings.llm_model_choice, settings.ollama_finetuned_model, llm_connector.client.model = saved
        pytest.skip(f"Ollama ou le modèle {MODEL} indisponible : tokenizer réel non joignable")
    yield llm_connector.client
    settings.llm_model_choice, settings.ollama_finetuned_model, llm_connector.client.model = saved


def _limit() -> int:
    return settings.llm_compact_num_ctx - settings.llm_compact_max_tokens - settings.llm_compact_ctx_margin


def _real_tokens(client, messages) -> int:
    # même num_ctx que la génération (pas de rechargement du modèle) ; un prompt tronqué par Ollama compterait
    # encore plus que la limite (1472 < 2048) : le contrôle reste valable
    n = client.count_prompt_tokens(messages, num_ctx=settings.llm_compact_num_ctx)
    assert n, "comptage Ollama indisponible"
    return n


def test_margin_is_reasonable():
    assert 32 <= settings.llm_compact_ctx_margin <= 256
    assert settings.llm_compact_max_tokens + settings.llm_compact_ctx_margin < settings.llm_compact_num_ctx // 2


@pytest.mark.parametrize("question", QUESTIONS)
def test_compact_prompt_fits_num_ctx_with_real_tokenizer(real_model, question):
    plan = llm_connector._plan(None, question, [], None, True)
    assert plan.num_ctx == settings.llm_compact_num_ctx and plan.max_tokens == settings.llm_compact_max_tokens
    n = _real_tokens(real_model, plan.messages)
    assert n + settings.llm_compact_max_tokens + settings.llm_compact_ctx_margin <= settings.llm_compact_num_ctx, n
    assert plan.docs, "les documents officiels restent dans le contexte"


@pytest.mark.parametrize("question", QUESTIONS[:3])
def test_long_history_is_trimmed_to_fit_with_real_tokenizer(real_model, question):
    plan = llm_connector._plan(None, question, LONG_HISTORY, None, True)
    n = _real_tokens(real_model, plan.messages)
    assert n <= _limit(), n
    assert plan.messages[0]["role"] == "system" and plan.messages[-1]["role"] == "user"
    if len(plan.messages) > 2:
        assert plan.messages[1]["role"] == "user"  # l'historique gardé commence par une question


def test_untrimmed_long_history_would_overflow(real_model):
    """Le cas testé est réel : sans réduction, ce prompt dépasserait la limite."""
    plan = llm_connector._plan(None, QUESTIONS[0], [], None, True)
    full = plan.messages[:1] + LONG_HISTORY + plan.messages[1:]
    assert _real_tokens(real_model, full) > _limit()


@pytest.mark.parametrize("question", QUESTIONS)
def test_fallback_estimate_is_an_upper_bound_of_real_tokens(real_model, question):
    """Sans compte Ollama, l'estimation de repli ne doit jamais sous-estimer le prompt."""
    plan = llm_connector._plan(None, question, LONG_HISTORY[:4], None, True)
    estimate = sum(_estimate_tokens(m["content"]) for m in plan.messages) + 8
    assert estimate >= _real_tokens(real_model, plan.messages)


def test_regeneration_prompt_fits_num_ctx_with_real_tokenizer(real_model):
    """La régénération après une valeur erronée (réponse + correction ajoutées) tient aussi dans num_ctx."""
    plan = llm_connector._plan(None, QUESTIONS[0], [], None, True)
    answer = "Mécatronique : 778 DT / 9 mois. " * 40
    tail = plan.messages[-1:] + [{"role": "assistant", "content": answer},
                                 {"role": "user", "content": "Erreur : 778 ne correspond pas. Réécris ta réponse."}]
    messages = llm_connector._fit_compact(plan.docs, plan.history, tail)[0]
    assert _real_tokens(real_model, messages) <= _limit()
    assert messages[-1]["content"].startswith("Erreur")
