"""Tests du dataset v2.1 (corrections linguistiques sûres)."""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PIPE = HERE.parent
REPO = PIPE.parent.parent
V2 = PIPE / "data" / "processed_v2"
V21 = PIPE / "data" / "processed_v2_1"
sys.path.insert(0, str(PIPE))

from smartcampus_ft.audit_v2 import run_audit  # noqa: E402
from smartcampus_ft.backend_sources import extract_backend_prompts  # noqa: E402
from smartcampus_ft.dataset_v2 import build_dataset_v2  # noqa: E402
from smartcampus_ft.dataset_v21 import CORRECTIONS, DATASET_VERSION_V21, correct_example, formation_gender  # noqa: E402
from smartcampus_ft.text_utils import normalize_for_key  # noqa: E402

SPLITS = ("train", "validation", "test")
PROTECTED_PREFIXES = ("- ", "> ", "**Source", "Contact", "• ")


def load(d):
    return {s: [json.loads(l) for l in (d / f"{s}.jsonl").read_text(encoding="utf-8").splitlines()] for s in SPLITS}


@pytest.fixture(scope="module")
def v2():
    return load(V2)


@pytest.fixture(scope="module")
def v21():
    return load(V21)


@pytest.fixture(scope="module")
def sources():
    corpus = json.loads((REPO / "data" / "corpus_rag_iit_isb.json").read_text(encoding="utf-8"))
    sa32 = json.loads((REPO / "data" / "eval_questions_sa32.json").read_text(encoding="utf-8"))["questions"]
    return corpus, sa32, extract_backend_prompts(REPO / "app" / "services_llm.py")


def test_committed_v21_matches_build(sources, v21):
    corpus, sa32, backend = sources
    res = build_dataset_v2(corpus, backend, sa32_queries=[q["query"] for q in sa32], version=DATASET_VERSION_V21,
                           transform=correct_example)
    for s in SPLITS:
        assert [e["id"] for e in res.splits[s]] == [e["id"] for e in v21[s]], "Relancer build_dataset_v21.py"
        assert [e["messages"] for e in res.splits[s]] == [e["messages"] for e in v21[s]]


def test_same_examples_and_splits_as_v2(v2, v21):
    for s in SPLITS:
        assert [e["id"] for e in v2[s]] == [e["id"] for e in v21[s]]
    assert all(e["dataset_version"] == "v2.1" for s in SPLITS for e in v21[s])
    assert all("corrections_applied" not in e for s in SPLITS for e in v2[s])  # v2 inchangé


def test_official_content_untouched(v2, v21):
    """Contexte, sources, extraits verbatim, réserves et contacts identiques à v2 pour chaque exemple."""
    changed = 0
    for s in SPLITS:
        for a, b in zip(v2[s], v21[s]):
            assert a["messages"][0] == b["messages"][0]
            assert a["source_refs"] == b["source_refs"] and a["context_doc_ids"] == b["context_doc_ids"]
            assert b["review_status"] == a["review_status"]
            for ma, mb in zip(a["messages"], b["messages"]):
                if ma["role"] != "assistant":
                    continue
                pa = [l for l in ma["content"].split("\n") if l.startswith(PROTECTED_PREFIXES)]
                pb = [l for l in mb["content"].split("\n") if l.startswith(PROTECTED_PREFIXES)]
                assert pa == pb, b["id"]
            if a["messages"] != b["messages"]:
                changed += 1
                assert b["corrections_applied"], b["id"]
            else:
                assert not b["corrections_applied"], b["id"]
    assert changed >= 400


def test_french_examples_unchanged(v2, v21):
    for s in SPLITS:
        for a, b in zip(v2[s], v21[s]):
            if a["language"] == "fr":
                assert a["messages"] == b["messages"]


def test_known_errors_removed(v21):
    for s in SPLITS:
        for e in v21[s]:
            text = " ".join(m["content"] for m in e["messages"] if m["role"] in ("user", "assistant"))
            assert "todhom" not in text and "had el question" not in text and "yodhkor" not in text
            assert "فواييه" not in text and "وين توصّل في الخدمة" not in text and "t9oli " not in text
            masculine_doc = len(e["target_doc_ids"]) == 1 and e["target_doc_ids"][0].startswith(
                ("ingenierie", "master", "mastere", "cycle"))
            if masculine_doc:
                users = " ".join(m["content"] for m in e["messages"] if m["role"] == "user")
                assert "chnowa hiya" not in users and "شنوّة هي" not in users and " mte3ha" not in users


def test_audit_v21_has_no_high_severity_and_no_leakage():
    corpus = json.loads((PIPE / "data" / "processed" / "sources" / "corpus_rag_iit_isb.json").read_text(encoding="utf-8"))
    audit = run_audit(V21, corpus, [])
    assert "haute" not in audit["severity_counts"]
    lk = audit["leakage"]
    assert not lk["groupes_partages"] and not lk["conversations_identiques"] and not lk["docs_eval_dans_contexte_train"]
    assert audit["exact_duplicates"] == 0


def test_sa32_still_reserved(v21, sources):
    _, sa32, _ = sources
    reserved = {normalize_for_key(q["query"]) for q in sa32}
    for s in SPLITS:
        for e in v21[s]:
            assert not any(normalize_for_key(m["content"]) in reserved for m in e["messages"] if m["role"] == "user")
    ev = (V21 / "evaluation.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(ev) == 19


def test_formation_gender_and_rule_ids():
    assert formation_gender({"formation": "Génie Civil", "niveau": "ingenierie"}) == "m"
    assert formation_gender({"formation": "Mastère Audit Interne", "niveau": "master"}) == "m"
    assert formation_gender({"formation": "Cycle préparatoire aux grandes écoles d'ingénieurs", "niveau": "prepa"}) == "m"
    assert formation_gender({"formation": "Finance", "niveau": "licence"}) == "f"
    assert formation_gender({"document_id": "bourses-iit"}) is None
    assert len({c.id for c in CORRECTIONS}) == len(CORRECTIONS)
