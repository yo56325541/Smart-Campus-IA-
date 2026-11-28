"""Tests du dataset v2 (bibliothèque standard uniquement, + tokenizer optionnel)."""
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PIPE = HERE.parent
REPO = PIPE.parent.parent
OUT = PIPE / "data" / "processed_v2"
sys.path.insert(0, str(PIPE))

from smartcampus_ft.backend_sources import extract_backend_prompts  # noqa: E402
from smartcampus_ft.dataset_v2 import BAC_PROFILES, apply_typos, build_dataset_v2  # noqa: E402
from smartcampus_ft.text_utils import normalize_for_key, numbers_in  # noqa: E402

SPLITS = ("train", "validation", "test")


@pytest.fixture(scope="module")
def sa32():
    return json.loads((REPO / "data" / "eval_questions_sa32.json").read_text(encoding="utf-8"))["questions"]


@pytest.fixture(scope="module")
def built(sa32):
    corpus = json.loads((REPO / "data" / "corpus_rag_iit_isb.json").read_text(encoding="utf-8"))
    backend = extract_backend_prompts(REPO / "app" / "services_llm.py")
    return build_dataset_v2(corpus, backend, sa32_queries=[q["query"] for q in sa32])


def all_examples(built):
    return [e for s in SPLITS for e in built.splits[s]]


def test_volume_reached_without_fabrication(built):
    assert len(all_examples(built)) >= 2000


def test_committed_files_match_build(built):
    for s in SPLITS:
        ids = [json.loads(l)["id"] for l in (OUT / f"{s}.jsonl").read_text(encoding="utf-8").splitlines()]
        assert ids == [e["id"] for e in built.splits[s]], "Relancer build_dataset_v2.py"
    full = (OUT / "dataset_full.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(full) == len(all_examples(built))


def test_v1_dataset_untouched():
    for s in SPLITS:
        assert (PIPE / "data" / "processed" / f"{s}.jsonl").exists()
    stats = json.loads((PIPE / "data" / "processed" / "dataset_stats.json").read_text(encoding="utf-8"))
    assert stats["total"] == 457


def test_no_leakage_including_paraphrases(built):
    leak = built.quality["leakage"]
    assert not leak["group_overlap"] and not leak["question_overlap"] and not leak["eval_doc_in_train_context"]
    # toutes les paraphrases / fautes / conversations d'un document restent dans le même split
    split_of = {}
    for s in SPLITS:
        for e in built.splits[s]:
            for d in e["target_doc_ids"]:
                if e["stratum"] == "doc":
                    assert split_of.setdefault(d, s) == s


def test_split_ratios_and_language_balance(built):
    n = len(all_examples(built))
    share = {s: len(built.splits[s]) / n for s in SPLITS}
    assert 0.74 <= share["train"] <= 0.86 and 0.07 <= share["validation"] <= 0.14 and 0.07 <= share["test"] <= 0.14
    overall = Counter(e["language"] for e in all_examples(built))
    for s in SPLITS:
        c = Counter(e["language"] for e in built.splits[s])
        for lang, v in overall.items():
            assert abs(c[lang] / len(built.splits[s]) - v / n) <= 0.05, (s, lang)


def test_answers_never_invent_numbers(built):
    for e in all_examples(built):
        prompt = " ".join(m["content"] for m in e["messages"][:-1])
        assert not numbers_in(e["messages"][-1]["content"]) - numbers_in(prompt), e["id"]


def test_grounded_answers_cite_sources_present_in_context(built):
    for e in all_examples(built):
        if e["answer_source"] != "verbatim_corpus":
            continue
        ans = e["messages"][-1]["content"]
        assert e["source_refs"] and all(r["source_url"] for r in e["source_refs"])
        for d in e["target_doc_ids"]:
            assert f"[{d}]" in ans and d in e["context_doc_ids"], e["id"]


def test_verbatim_bullets_come_from_context(built):
    """Chaque puce d'une réponse ancrée est une phrase présente telle quelle dans le contexte."""
    for e in all_examples(built):
        if e["answer_source"] != "verbatim_corpus":
            continue
        ctx = e["messages"][0]["content"]
        for line in e["messages"][-1]["content"].splitlines():
            if line.startswith("- ") and not line.startswith("- `["):
                text = line[2:].split(") — ", 1)[-1] if line.startswith("- **") else line[2:]
                if text.startswith("Durée indiquée"):
                    continue
                assert text in ctx, (e["id"], text[:80])


def test_orientation_matches_are_literal(built):
    for e in all_examples(built):
        if e["task"] != "orientation":
            continue
        bac = e["id"].split("::")[2]
        for line in e["messages"][-1]["content"].splitlines():
            if line.startswith("- **"):
                sentence = line.split(") — ", 1)[1]
                assert any(re.search(p, sentence, re.I) for p in BAC_PROFILES[bac]["patterns"]), (e["id"], sentence)


def test_sa32_reserved_and_evaluation_file(built, sa32):
    reserved = {normalize_for_key(q["query"]) for q in sa32}
    for e in all_examples(built):
        for m in e["messages"]:
            if m["role"] == "user":
                assert normalize_for_key(m["content"]) not in reserved
    ev = [json.loads(l) for l in (OUT / "evaluation.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [x["id"] for x in ev] == [q["id"] for q in sa32]
    assert all(x["messages"][-1]["role"] == "user" for x in ev)
    assert {x["answerability"] for x in ev} <= {"sans_reponse_verifiable", "clarification_attendue",
                                                "partielle_via_rag", "aucun_document_recupere"}


def test_flags_and_multiturn(built):
    exs = all_examples(built)
    assert all(e["synthetic_question"] for e in exs if e["origin"] != "user_provided")
    assert all(e["review_status"] == "à_relire_natif" for e in exs if e["language"] != "fr")
    multi = [e for e in exs if e["n_user_turns"] > 1]
    assert len(multi) >= 200 and any(e["n_user_turns"] == 3 for e in multi)
    for e in multi:  # alternance stricte user/assistant après le system
        roles = [m["role"] for m in e["messages"][1:]]
        assert roles == ["user", "assistant"] * (len(roles) // 2)
    assert {e["task"] for e in exs} >= {"qa_grounded", "multi_turn", "comparison", "orientation", "no_info",
                                         "clarification", "off_topic"}


def test_typos_change_text_but_keep_answer(built):
    assert apply_typos("Combien coûte la licence Finance ?", "fr") == "conbien coûte la licence Finance"
    assert apply_typos("9adech el flous mta3 licence Finance ?", "arabizi").startswith("kadech")
    assert apply_typos("قدّاش الفلوس متاع licence Finance؟", "ar_tn") == "قداه الفلوس متع licence Finance"
    exs = {e["id"]: e for e in all_examples(built)}
    for i, e in exs.items():
        if i.endswith("::typo"):
            base = exs.get(i[: -len("typo")] + "p0")
            if base:
                assert base["messages"][-1]["content"] == e["messages"][-1]["content"]
                assert base["messages"][-2]["content"] != e["messages"][-2]["content"]


@pytest.mark.skipif(not os.environ.get("SC_TEST_TOKENIZER"), reason="SC_TEST_TOKENIZER non défini")
def test_token_lengths_fit_t4_budget(built):
    pytest.importorskip("transformers")
    from transformers import AutoTokenizer

    from smartcampus_ft.chat_format import encode_example, token_lengths

    tok = AutoTokenizer.from_pretrained(os.environ["SC_TEST_TOKENIZER"])
    lengths = token_lengths(tok, all_examples(built))
    assert sum(l <= 1024 for l in lengths) / len(lengths) >= 0.98
    multi = next(e for e in all_examples(built) if e["n_user_turns"] == 3)
    enc = encode_example(tok, multi["messages"], 2048)
    supervised = tok.decode([t for t, l in zip(enc["input_ids"], enc["labels"]) if l != -100])
    assert supervised.startswith(multi["messages"][-1]["content"][:30])  # seule la dernière réponse est supervisée
    first_bullet = next(l for l in multi["messages"][2]["content"].splitlines() if l.startswith("- "))
    assert first_bullet not in multi["messages"][-1]["content"]  # phrase propre au 1er tour
    assert first_bullet not in supervised  # l'historique n'est pas supervisé
