"""Tests du dataset (bibliothèque standard uniquement)."""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PIPE = HERE.parent
REPO = PIPE.parent.parent
sys.path.insert(0, str(PIPE))

from smartcampus_ft.backend_sources import extract_backend_prompts  # noqa: E402
from smartcampus_ft.dataset_builder import (OFFICIAL_CONTACTS, build_dataset, check_leakage,  # noqa: E402
                                            deduplicate_and_check, validate_messages)
from smartcampus_ft.text_utils import detect_language, normalize_for_key, numbers_in, rouge_l_f1  # noqa: E402


@pytest.fixture(scope="module")
def sources():
    corpus = json.loads((REPO / "data" / "corpus_rag_iit_isb.json").read_text(encoding="utf-8"))
    sa32 = json.loads((REPO / "data" / "eval_questions_sa32.json").read_text(encoding="utf-8"))
    backend = extract_backend_prompts(REPO / "app" / "services_llm.py")
    return corpus, sa32, backend


@pytest.fixture(scope="module")
def built(sources):
    corpus, sa32, backend = sources
    return build_dataset(corpus, backend, sa32_queries=[q["query"] for q in sa32["questions"]])


def test_backend_extraction(sources):
    _, _, backend = sources
    assert "{academic_context}" in backend["system_prompt_template"]
    assert backend["greeting_reply"].startswith("Marhba bik")
    assert len(backend["ambiguous_patterns"]) >= 4
    assert "iit" in backend["keywords"] and "isb" in backend["keywords"]


def test_frozen_backend_prompts_up_to_date(sources):
    """La copie figée utilisée sur Colab doit correspondre au backend actuel."""
    _, _, backend = sources
    frozen = json.loads((PIPE / "data" / "processed" / "backend_prompts.json").read_text(encoding="utf-8"))
    assert frozen == backend, "Relancer : python notebooks/colab_training/build_dataset.py"


def test_no_leakage_and_all_splits_present(built):
    leak = built.quality_report["leakage"]
    assert not leak["group_overlap"] and not leak["prompt_overlap"] and not leak["test_doc_in_train_context"]
    for split in ("train", "validation", "test"):
        assert built.splits[split], split


def test_language_proportions_preserved(built):
    assert built.stats["max_language_share_deviation"] <= 0.05
    for split in ("train", "validation", "test"):
        assert set(built.stats["splits"][split]["by_language"]) == {"fr", "ar_tn", "arabizi", "mixed"}


def test_answers_never_invent_numbers(built):
    """Chaque nombre d'une réponse de référence figure dans ce que voit le modèle (prompt système, contexte, question)."""
    for split in built.splits.values():
        for ex in split:
            prompt = " ".join(m["content"] for m in ex["messages"][:-1])
            extra = numbers_in(ex["messages"][-1]["content"]) - numbers_in(prompt)
            assert not extra, (ex["id"], extra)


def test_official_contacts_in_training_prompt():
    from smartcampus_ft.dataset_builder import TRAIN_SYSTEM_PROMPT

    for contact in OFFICIAL_CONTACTS.values():
        assert contact in TRAIN_SYSTEM_PROMPT


def test_grounded_answers_cite_their_document(built):
    for split in built.splits.values():
        for ex in split:
            if ex["task"] == "qa_grounded":
                ans = ex["messages"][-1]["content"]
                assert all(f"[{d}]" in ans for d in ex["target_doc_ids"]), ex["id"]
                assert all(d in ex["context_doc_ids"] for d in ex["target_doc_ids"]), ex["id"]
                if ex["intent"] in ("frais", "frais_general"):
                    assert "indicatifs" in ans


def test_sa32_questions_reserved_for_evaluation(built, sources):
    _, sa32, _ = sources
    reserved = {normalize_for_key(q["query"]) for q in sa32["questions"]}
    for split in built.splits.values():
        for ex in split:
            assert normalize_for_key(ex["messages"][-2]["content"]) not in reserved


def test_validation_detects_invalid_examples():
    assert validate_messages([{"role": "user", "content": "x"}])  # trop court
    assert validate_messages([{"role": "user", "content": "q"}, {"role": "assistant", "content": "  "}])
    assert validate_messages([{"role": "user", "content": "q {fb}"}, {"role": "assistant", "content": "r"}])
    assert validate_messages([{"role": "user", "content": "q"}, {"role": "assistant", "content": "<think>x</think>r"}])
    assert not validate_messages([{"role": "system", "content": "s"}, {"role": "user", "content": "q"},
                                  {"role": "assistant", "content": "r"}])


def test_dedup_and_contradictions():
    base = [{"role": "user", "content": "Combien ?"}]
    exs = [
        {"id": "a", "messages": base + [{"role": "assistant", "content": "100 DT"}]},
        {"id": "b", "messages": base + [{"role": "assistant", "content": "100 dt"}]},   # doublon normalisé
        {"id": "c", "messages": [{"role": "user", "content": "Durée ?"}, {"role": "assistant", "content": "3 ans"}]},
        {"id": "d", "messages": [{"role": "user", "content": "durée ?"}, {"role": "assistant", "content": "5 ans"}]},
        {"id": "e", "messages": [{"role": "user", "content": ""}, {"role": "assistant", "content": "x"}]},
    ]
    clean, rep = deduplicate_and_check(exs)
    assert [e["id"] for e in clean] == ["a"]
    assert rep["counts"] == {"input": 5, "invalid": 1, "duplicates": 1, "contradiction_removed": 2, "kept": 1}


def test_check_leakage_detects_overlap():
    ex = {"group_id": "g", "messages": [{"role": "user", "content": "q"}, {"role": "assistant", "content": "r"}],
          "target_doc_ids": ["d1"], "context_doc_ids": ["d1"]}
    leak = check_leakage({"train": [ex], "validation": [], "test": [ex]})
    assert leak["group_overlap"] == ["g"] and leak["test_doc_in_train_context"] == ["d1"]


@pytest.mark.parametrize("text,expected", [
    ("Quelles sont les conditions d'admission en licence ?", "fr"),
    ("قدّاش الفلوس متاع الليسانس؟", "ar_tn"),
    ("9adech el flous mta3 el licence ?", "arabizi"),
    ("chnowa les prérequis mta3 la licence informatique ?", "mixed"),
])
def test_detect_language(text, expected):
    assert detect_language(text) == expected


def test_text_metrics():
    assert numbers_in("Frais : 567 DT, 9adech ? 1ère année, 5 103") == {"567", "5", "103"}
    assert rouge_l_f1("les frais sont de 567 DT", "les frais sont de 567 DT") == 1.0
    assert rouge_l_f1("abc", "") == 0.0
    assert normalize_for_key("Équivalence  DÉFINITIVE !") == "equivalence definitive"
