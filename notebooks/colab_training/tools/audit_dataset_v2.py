"""Audit du dataset v2 (lecture seule). Écrit les livrables dans data/processed_v2/audit/.

    python notebooks/colab_training/tools/audit_dataset_v2.py [--data processed_v2_1]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PIPE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPE))

from smartcampus_ft.audit_v2 import (linguistic_summary, render_html, render_markdown, run_audit,  # noqa: E402
                                     stratified_samples, verdict, write_human_validation, write_qc_csv,
                                     write_rules_csv, write_samples)


def main(argv=None):
    import argparse

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", default="processed_v2", help="Dossier sous data/ : processed_v2 ou processed_v2_1")
    args = ap.parse_args(argv)
    data = PIPE / "data" / args.data
    src = PIPE / "data" / "processed" / "sources"
    corpus = json.loads((src / "corpus_rag_iit_isb.json").read_text(encoding="utf-8"))
    sa32_ids = [q["id"] for q in json.loads((src / "eval_questions_sa32.json").read_text(encoding="utf-8"))["questions"]]
    stats = json.loads((data / "dataset_stats.json").read_text(encoding="utf-8"))
    out = data / "audit"
    out.mkdir(exist_ok=True)

    audit = run_audit(data, corpus, sa32_ids)
    write_qc_csv(audit, out / "qc_examples.csv")
    n_human = write_human_validation(audit, out / "human_validation_required.csv")
    write_rules_csv(out / "linguistic_rules.csv")
    samples = stratified_samples(audit["splits"], 30)
    write_samples(samples, out / "samples_30_per_language.md", out / "samples_30_per_language.jsonl")
    ling = linguistic_summary(audit)
    label = "v2.1" if args.data.endswith("v2_1") else "v2"
    md = render_markdown(audit, stats, n_human, ling).replace("dataset v2 —", f"dataset {label} —", 1)
    if label == "v2.1" and "corrections" in stats:
        c = stats["corrections"]
        md = md.replace("## 1. Cohérence", f"Corrections v2.1 appliquées : **{c['examples_corrected']} exemples** "
                        f"({len(c['by_rule'])} règles, détail dans `../corrections.csv` et `../CHANGELOG_v2.1.md`).\n\n"
                        "## 1. Cohérence", 1)
    (out / "AUDIT_REPORT.md").write_text(md, encoding="utf-8")
    (out / "audit_report.html").write_text(
        render_html(audit, samples, ling, n_human).replace("dataset v2 —", f"dataset {label} —"), encoding="utf-8")
    summary = {k: audit[k] for k in ("total", "exact_duplicates", "unique_ids", "unique_answers", "answer_reuse_max",
                                     "severity_counts", "issue_codes", "leakage")}
    summary["near_duplicates_cross_split"] = len(audit["near_duplicates_cross_split"])
    summary["human_validation_formulations"] = n_human
    summary["linguistic_rules"] = ling
    summary["verdict"] = verdict(audit, n_human)
    (out / "audit_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "linguistic_rules"}, ensure_ascii=False, indent=1))
    for r in ling:
        print(f"{r['code']:16s} {r['severity']:8s} {r['count']:5d}  {r['example']}")
    return audit


if __name__ == "__main__":
    main()
