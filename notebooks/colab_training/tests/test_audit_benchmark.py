"""Audit du dataset v2, métriques du benchmark, estimations VRAM et cohérence statique des notebooks."""
import ast
import importlib
import json
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PIPE = HERE.parent
sys.path.insert(0, str(PIPE))

from smartcampus_ft.audit_v2 import (LINGUISTIC_RULES, check_example, linguistic_flags, run_audit,  # noqa: E402
                                     stratified_samples, verdict)
from smartcampus_ft.evaluation import (compare_records, paired_bootstrap, score_output, stratified_sample,  # noqa: E402
                                       support_rate)
from smartcampus_ft.gpu import estimate_qlora_memory, max_seq_len_for_vram, preflight_vram  # noqa: E402
from smartcampus_ft.text_utils import chrf  # noqa: E402
from smartcampus_ft.training import project_duration  # noqa: E402

DATA = PIPE / "data" / "processed_v2"
SRC = PIPE / "data" / "processed" / "sources"
QWEN3_8B = {"hidden_size": 4096, "num_hidden_layers": 36, "num_attention_heads": 32, "num_key_value_heads": 8,
            "head_dim": 128, "intermediate_size": 12288, "vocab_size": 151936, "tie_word_embeddings": False}


@pytest.fixture(scope="module")
def audit():
    corpus = json.loads((SRC / "corpus_rag_iit_isb.json").read_text(encoding="utf-8"))
    sa32 = [q["id"] for q in json.loads((SRC / "eval_questions_sa32.json").read_text(encoding="utf-8"))["questions"]]
    return run_audit(DATA, corpus, sa32)


def test_audit_structural_checks_pass(audit):
    assert audit["total"] == 2656 and audit["unique_ids"] and audit["exact_duplicates"] == 0
    lk = audit["leakage"]
    assert not lk["groupes_partages"] and not lk["conversations_identiques"]
    assert not lk["docs_eval_dans_contexte_train"] and not lk["sa32_dans_train"]
    structural = {"SCHEMA", "ROLES", "TURNS", "VIDE", "LANGUE", "NOMBRE", "VERIFIE", "SOURCE", "COMPARAISON"}
    assert not structural & set(audit["issue_codes"]), audit["issue_codes"]


def test_audit_verdict_is_honest(audit):
    status, reasons = verdict(audit, n_human=1695)
    assert status == "À CORRIGER AVANT ENTRAÎNEMENT"  # erreurs linguistiques de gravité haute connues
    assert any("locuteur natif" in r for r in reasons)


def test_linguistic_rules_detect_known_errors():
    ex = {"language": "arabizi", "intent": "duree", "target_doc_ids": ["ingenierie-genie-civil-iit"],
          "messages": [{"role": "system", "content": "s"}, {"role": "user", "content": "w 9adech men 3am todhom ?"},
                       {"role": "assistant", "content": "r"}]}
    assert "AZ-TODHOM" in [c for c, *_ in linguistic_flags(ex)]
    fr = dict(ex, language="fr")
    assert not linguistic_flags(fr)
    assert len({r.code for r in LINGUISTIC_RULES}) == len(LINGUISTIC_RULES)


def test_check_example_detects_invented_number_and_bad_source():
    corpus = {"doc-a": {"document_id": "doc-a", "source_url": "https://x", "statut_verification": "non_verifie"}}
    ex = {"id": "x", "dataset_version": "v2", "split": "train", "group_id": "g", "stratum": "doc", "task": "qa_grounded",
          "intent": "frais", "language": "fr", "origin": "template_corpus", "answer_source": "verbatim_corpus",
          "synthetic_question": True, "noise": "none", "review_status": "non_relu", "n_user_turns": 1,
          "target_doc_ids": ["doc-a"], "context_doc_ids": ["doc-a"],
          "source_refs": [{"document_id": "doc-a", "source_url": "https://autre", "statut_verification": "verifie"}],
          "messages": [{"role": "system", "content": "Frais 500 DT"}, {"role": "user", "content": "Combien ?"},
                       {"role": "assistant", "content": "900 DT, information vérifiée [doc-a]"}]}
    codes = {c for c, _, _ in check_example(ex, corpus)}
    assert {"NOMBRE", "SOURCE", "VERIFIE", "STATUT"} <= codes


def test_samples_and_deliverables(audit):
    samples = stratified_samples(audit["splits"], 30)
    assert all(len(v) == 30 for v in samples.values())
    assert len({e["task"] for e in samples["arabizi"]}) >= 5
    for name in ("AUDIT_REPORT.md", "audit_report.html", "qc_examples.csv", "samples_30_per_language.md",
                 "human_validation_required.csv", "linguistic_rules.csv"):
        assert (DATA / "audit" / name).exists(), name


def test_chrf_and_support_rate():
    assert chrf("9adech el flous", "9adech el flous") == pytest.approx(1.0)
    assert chrf("kadech el flous", "9adech el flous") > chrf("bonjour", "9adech el flous")
    ctx = "Frais : 567 DT / 9 mois + 800 DT inscription. Débouchés : ingénieur réseaux."
    assert support_rate("- Frais : 567 DT / 9 mois + 800 DT inscription.", ctx) == 1.0
    assert support_rate("- Frais : 1200 DT par an, payables en une fois au guichet.", ctx) == 0.0
    assert support_rate("Bonjour !", ctx) is None


def test_score_output_hallucination_and_sa32_checks():
    ex = {"language": "fr", "task": "open", "context_doc_ids": ["doc-a"], "answerability": "sans_reponse_verifiable",
          "messages": [{"role": "system", "content": "contexte"}, {"role": "user", "content": "Date limite ?"}]}
    good = score_output(ex, "La date limite n'est pas précisée ; contactez l'IIT.", None)
    bad = score_output(ex, "La date limite est le 15 juillet [doc-inventé].", None)
    assert good["sa32_behavior_ok"] and good["no_fake_citation"]
    assert not bad["sa32_behavior_ok"] and bad["fake_citations"] == ["doc-inventé"] and bad["invented_numbers"]
    claim = score_output(ex, "Information vérifiée officiellement.", None)
    assert not claim["no_verified_claim"]


def test_paired_bootstrap_and_compare():
    r = paired_bootstrap([0.5, 0.5, 0.5, 0.5], [1.0, 1.0, 0.5, 0.0])
    assert r["n"] == 4 and r["wins"] == 2 and r["ties"] == 1 and r["losses"] == 1
    assert r["ci95"][0] <= r["mean_delta"] <= r["ci95"][1]
    before = [{"id": "a", "language": "fr", "instruction_score": 0.5}, {"id": "b", "language": "arabizi", "instruction_score": 0.2}]
    after = [{"id": "a", "language": "fr", "instruction_score": 1.0}, {"id": "b", "language": "arabizi", "instruction_score": 0.6}]
    cmp = compare_records(before, after, metrics=("instruction_score",))
    assert cmp["_all"]["instruction_score"]["wins"] == 2 and cmp["arabizi"]["instruction_score"]["n"] == 1


def test_vram_estimates_are_plausible_for_t4():
    e1024 = estimate_qlora_memory(QWEN3_8B, 1024)
    e2048 = estimate_qlora_memory(QWEN3_8B, 2048)
    assert 8 < e1024["total"] < 12 and e2048["total"] > e1024["total"]
    assert 40 < e1024["lora_params_millions"] < 47  # r=16 sur 7 projections × 36 couches
    assert max_seq_len_for_vram(QWEN3_8B, 14.5) >= 1024
    assert max_seq_len_for_vram(QWEN3_8B, 7.0) is None
    assert not preflight_vram(9.7, {"free_gb": 9.0, "total_gb": 15})["ok"]
    assert preflight_vram(9.7, {"free_gb": 14.5, "total_gb": 15})["ok"]


def test_project_duration():
    p = project_duration(30.0, 2048, 1, 8, 1, session_hours=4)
    assert p["total_steps"] == 256 and p["estimated_hours"] == pytest.approx(2.13, abs=0.01)
    assert p["estimated_sessions"] == 1


def test_stratified_sample_balances_languages():
    exs = [{"id": f"{l}{i}", "language": l, "task": "qa"} for l in ("fr", "ar_tn", "arabizi", "mixed") for i in range(50)]
    s = stratified_sample(exs, 40)
    assert len(s) == 40 and {e["language"] for e in s} == {"fr", "ar_tn", "arabizi", "mixed"}


def test_notebook_imports_exist():
    """Chaque `from smartcampus_ft.X import a, b` des notebooks doit exister (évite une erreur au milieu d'un run Colab)."""
    missing = []
    for nb_path in sorted(PIPE.glob("0*.ipynb")):
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        for cell in nb["cells"]:
            if cell["cell_type"] != "code":
                continue
            src = "\n".join("pass" if l.lstrip().startswith(("%", "!")) else l for l in "".join(cell["source"]).splitlines())
            for node in ast.walk(ast.parse(src)):
                if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("smartcampus_ft"):
                    mod = importlib.import_module(node.module)
                    missing += [f"{nb_path.name}: {node.module}.{a.name}" for a in node.names if not hasattr(mod, a.name)]
    assert not missing, missing


def test_config_defaults_are_t4_safe():
    from smartcampus_ft.config import MODEL_CHOICES, RECOMMENDED_MODEL_ID, PipelineConfig

    cfg = PipelineConfig()
    assert cfg.load_in_4bit and cfg.bnb_4bit_quant_type == "nf4" and cfg.bnb_4bit_use_double_quant
    assert cfg.per_device_train_batch_size == 1 and cfg.gradient_checkpointing and cfg.optim == "paged_adamw_8bit"
    assert cfg.dataset_dir_name == "processed_v2_2" and cfg.train_eval_subset and cfg.num_train_epochs == 1
    assert MODEL_CHOICES[RECOMMENDED_MODEL_ID]["licence"] == "apache-2.0"
    assert re.search("non déclarée", MODEL_CHOICES["Artess99/derja-qwen3-8b-derja-v2"]["licence"])
