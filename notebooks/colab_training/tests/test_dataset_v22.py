"""Tests du dataset v2.2 (couverture corrigée, sans information inventée)."""
import json
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PIPE = HERE.parent
V21 = PIPE / "data" / "processed_v2_1"
V22 = PIPE / "data" / "processed_v2_2"
sys.path.insert(0, str(PIPE))

from smartcampus_ft.audit_v2 import _jaccard, _shingles, run_audit  # noqa: E402
from smartcampus_ft.dataset_v22 import CROSS_DOC  # noqa: E402
from smartcampus_ft.readiness import coverage_matrix, programme_doc_gaps  # noqa: E402
from smartcampus_ft.text_utils import numbers_in  # noqa: E402

SPLITS = ("train", "validation", "test")


def load(d):
    return {s: [json.loads(l) for l in (d / f"{s}.jsonl").read_text(encoding="utf-8").splitlines()] for s in SPLITS}


@pytest.fixture(scope="module")
def v22():
    return load(V22)


@pytest.fixture(scope="module")
def corpus():
    return json.loads((PIPE / "data" / "processed" / "sources" / "corpus_rag_iit_isb.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def sa32():
    return json.loads((PIPE / "data" / "processed" / "sources" / "eval_questions_sa32.json").read_text(encoding="utf-8"))["questions"]


def allx(splits):
    return [e for s in SPLITS for e in splits[s]]


def test_committed_v22_matches_build(v22):
    import build_dataset_v22 as B

    res, *_ = B.build()
    for s in SPLITS:
        assert [e["id"] for e in res.splits[s]] == [e["id"] for e in v22[s]], "Relancer build_dataset_v22.py"
        assert [e["messages"] for e in res.splits[s]] == [e["messages"] for e in v22[s]]


def test_v21_examples_kept_except_sa32_paraphrases(v22):
    v21_ids = {e["id"] for e in allx(load(V21))}
    v22_ids = {e["id"] for e in allx(v22)}
    excluded = set(json.loads((V22 / "quality_report.json").read_text(encoding="utf-8"))["excluded_sa32_overlap"])
    assert v21_ids - v22_ids <= excluded
    # splits inchangés pour les exemples communs
    split21 = {e["id"]: e["split"] for e in allx(load(V21))}
    assert all(split21[e["id"]] == e["split"] for e in allx(v22) if e["id"] in split21)


def test_absence_examples_are_true_absences(v22, corpus):
    gaps = programme_doc_gaps(corpus)
    by_id = {d["document_id"]: d for d in corpus}
    absences = [e for e in allx(v22) if e["task"] == "absence_in_doc"]
    assert len(absences) >= 300
    for e in absences:
        intent = e["intent"].replace("_absent", "")
        doc_id = e["target_doc_ids"][0]
        assert doc_id in gaps[intent], (e["id"], "l'information existe dans la fiche")
        assert e["context_doc_ids"] == [doc_id], (e["id"], "un distracteur pourrait contenir l'information")
        ans = e["messages"][-1]["content"]
        assert "ne précise pas" in ans and f"[{doc_id}]" in ans
        if intent == "frais":
            assert not re.search(r"\bDT\b|€", by_id[doc_id]["content"])
        if intent == "duree":
            assert not re.search(r"\b\d+\s*ans\b", by_id[doc_id]["content"])


def test_no_invented_numbers_and_crossdoc_verbatim(v22, corpus):
    by_id = {d["document_id"]: d for d in corpus}
    for e in allx(v22):
        prompt = " ".join(m["content"] for m in e["messages"][:-1])
        assert not numbers_in(e["messages"][-1]["content"]) - numbers_in(prompt), e["id"]
        if e["origin"] == "crossdoc_corpus":
            src = e["target_doc_ids"][1]
            assert (e["target_doc_ids"][0], e["intent"]) in CROSS_DOC
            bullet = next(l[2:] for l in e["messages"][-1]["content"].splitlines() if l.startswith("- ") and "`[" not in l)
            assert bullet in by_id[src]["content"] and src in e["context_doc_ids"]
            assert e["split"] in SPLITS


def test_sa32_independence_strengthened(v22, sa32):
    sa_sh = [_shingles(q["query"]) for q in sa32]
    for e in allx(v22):
        for m in e["messages"]:
            if m["role"] == "user":
                assert max(_jaccard(_shingles(m["content"]), s) for s in sa_sh) < 0.6, (e["id"], m["content"])
    ev = (V22 / "evaluation.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(l)["id"] for l in ev] == [q["id"] for q in sa32]


def test_french_contractions_fixed(v22):
    for e in allx(v22):
        if e["language"] in ("fr", "mixed"):
            for m in e["messages"]:
                if m["role"] == "user":
                    assert not re.search(r"\b(de|à) (le|les)\b", m["content"], re.I), (e["id"], m["content"])


def test_audit_and_coverage(v22, corpus):
    audit = run_audit(V22, corpus, [])
    assert "haute" not in audit["severity_counts"] and audit["exact_duplicates"] == 0
    lk = audit["leakage"]
    assert not lk["groupes_partages"] and not lk["conversations_identiques"] and not lk["docs_eval_dans_contexte_train"]
    rows = {r["cle"]: r for r in coverage_matrix(v22, corpus)}
    assert rows["documents"]["exemples"] > 0
    assert not any(r["risque_invention"].startswith("ÉLEVÉ") for r in rows.values())
    assert sum(r["exemples"] for k, r in rows.items() if k != "typo") == len(allx(v22))
