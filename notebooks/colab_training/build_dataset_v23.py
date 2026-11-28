"""Construit le dataset v2.3 (v2.2 + clarifications et hors-sujet) SANS toucher à v1, v2, v2.1 ni v2.2.

    python -X utf8 notebooks/colab_training/build_dataset_v23.py

Sortie : data/processed_v2_3/ (train/validation/test, dataset_full, evaluation, stats, review/native_review.csv,
CHANGELOG_v2.3.md). Vérifie que validation et test sont identiques à v2.2 (hors champ dataset_version).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_dataset import find_repo_root  # noqa: E402
from smartcampus_ft.backend_sources import load_backend_prompts  # noqa: E402
from smartcampus_ft.dataset_v2 import build_dataset_v2, build_sa32_eval  # noqa: E402
from smartcampus_ft.dataset_v22 import SA32_SIMILARITY_THRESHOLD, correct_example_v22  # noqa: E402
from smartcampus_ft.dataset_v23 import DATASET_VERSION_V23, extra_builder_v23  # noqa: E402
from smartcampus_ft.report_v2 import compute_stats_v2, render_report, write_review_grid  # noqa: E402

SPLITS = ("train", "validation", "test")


def _write_jsonl(path: Path, rows) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def _read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build(repo_root=None, frozen_dir=HERE / "data" / "processed", user_dir=HERE / "data" / "raw_user", seed=42):
    repo = repo_root or find_repo_root(HERE)
    backend = load_backend_prompts(repo, Path(frozen_dir) / "backend_prompts.json")
    base = (repo / "data") if repo else Path(frozen_dir) / "sources"
    corpus = json.loads((base / "corpus_rag_iit_isb.json").read_text(encoding="utf-8"))
    sa32_q = json.loads((base / "eval_questions_sa32.json").read_text(encoding="utf-8"))["questions"]
    user_files = sorted(Path(user_dir).glob("*.jsonl")) if Path(user_dir).exists() else []
    res = build_dataset_v2(corpus, backend, sa32_queries=[q["query"] for q in sa32_q], user_files=user_files, seed=seed,
                           version=DATASET_VERSION_V23, transform=correct_example_v22, extra_builder=extra_builder_v23,
                           sa32_similarity_threshold=SA32_SIMILARITY_THRESHOLD)
    return res, corpus, sa32_q, backend


def compare_with_v22(splits, v22_dir: Path):
    """Validation et test doivent être identiques à v2.2 ; train v2.2 doit être inclus dans train v2.3."""
    strip = lambda r: {k: v for k, v in r.items() if k != "dataset_version"}  # noqa: E731
    out = {}
    for s in SPLITS:
        old = {r["id"]: strip(r) for r in _read_jsonl(v22_dir / f"{s}.jsonl")}
        new = {r["id"]: strip(r) for r in splits[s]}
        out[s] = {"v22": len(old), "v23": len(new), "removed": sorted(set(old) - set(new)),
                  "added": sorted(set(new) - set(old)),
                  "changed": sorted(i for i in set(old) & set(new) if old[i] != new[i])}
    bad = [s for s in ("validation", "test") if out[s]["removed"] or out[s]["added"] or out[s]["changed"]]
    bad += ["train"] if out["train"]["removed"] or out["train"]["changed"] else []
    if bad:
        raise AssertionError(f"v2.3 modifie des exemples v2.2 ({bad}) : {json.dumps(out, ensure_ascii=False)[:2000]}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, default=None)
    ap.add_argument("--frozen-dir", type=Path, default=HERE / "data" / "processed")
    ap.add_argument("--user-dir", type=Path, default=HERE / "data" / "raw_user")
    ap.add_argument("--v22-dir", type=Path, default=HERE / "data" / "processed_v2_2")
    ap.add_argument("--out", type=Path, default=HERE / "data" / "processed_v2_3")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)

    res, corpus, sa32_q, backend = build(args.repo_root, args.frozen_dir, args.user_dir, args.seed)
    diff = compare_with_v22(res.splits, args.v22_dir)
    sa32_eval = build_sa32_eval(sa32_q, corpus, backend["keywords"])
    for q in sa32_eval:
        q["dataset_version"] = DATASET_VERSION_V23

    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    for s in SPLITS:
        _write_jsonl(out / f"{s}.jsonl", res.splits[s])
    allx = [e for s in SPLITS for e in res.splits[s]]
    _write_jsonl(out / "dataset_full.jsonl", allx)
    _write_jsonl(out / "evaluation.jsonl", sa32_eval)
    stats = compute_stats_v2(res.splits, res.quality, sa32_eval, None)
    added = [e for e in allx if e["id"].startswith("v23::")]
    excluded_v23 = [i for i in res.quality["excluded_sa32_overlap"] if i.startswith("v23::")]
    stats["v23_additions"] = {
        "total": len(added),
        "by_task": dict(Counter(e["task"] for e in added)),
        "by_language": dict(Counter(e["language"] for e in added)),
        "excluded_sa32_similarity": excluded_v23,
        "comparison_with_v22": {s: {k: (v if isinstance(v, int) else len(v)) for k, v in d.items()} for s, d in diff.items()},
        "train_task_counts_v22_to_v23": {
            t: [sum(1 for e in _read_jsonl(args.v22_dir / "train.jsonl") if e["task"] == t),
                sum(1 for e in res.splits["train"] if e["task"] == t)] for t in ("clarification", "off_topic")},
    }
    (out / "dataset_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "quality_report.json").write_text(json.dumps({**res.quality, "analysis": res.analysis}, ensure_ascii=False,
                                                        indent=2), encoding="utf-8")
    n_review = write_review_grid({s: [e for e in res.splits[s] if e["id"].startswith("v23::")] for s in SPLITS},
                                 out / "review" / "native_review_v23.csv")
    write_changelog(out / "CHANGELOG_v2.3.md", stats["v23_additions"], n_review)
    v1 = json.loads((args.frozen_dir / "dataset_stats.json").read_text(encoding="utf-8"))
    report = render_report(stats, res.quality, res.analysis, sa32_eval, v1, len(corpus)).replace(
        "# DATASET_REPORT — SmartCampus AI, dataset v2",
        "# DATASET_REPORT — SmartCampus AI, dataset v2.3 (v2.2 + clarifications et hors-sujet)")
    (out / "DATASET_REPORT.md").write_text(report, encoding="utf-8")
    print(f"Total : {stats['total']} | splits : {stats['by_split']}")
    print("Ajouts v2.3 :", json.dumps(stats["v23_additions"], ensure_ascii=False))
    print(f"À relire (ajouts v2.3) : {n_review}")
    return res, stats


def write_changelog(path: Path, add, n_review) -> None:
    tc = add["train_task_counts_v22_to_v23"]
    L = ["# Dataset v2.3 — journal des changements", "",
         "Généré par `build_dataset_v23.py`. Les datasets v1, v2, v2.1 et v2.2 sont inchangés.", "",
         "## Pourquoi", "",
         "Benchmark du 2026-11-28 (`reports/benchmark_smartcampus_v1`) : le modèle fine-tuné sur v2.2 ne demande une "
         "précision que pour 23 % des questions ambiguës (souvent remplacée par le gabarit « information absente ») et "
         "refuse 62 % des questions hors sujet. Le train v2.2 ne contenait que 2 motifs ambigus.", "",
         "## Ajouts (entraînement uniquement)", "",
         f"- {add['total']} exemples : {add['by_task']} ; langues {add['by_language']}.",
         f"- Clarification en train : {tc['clarification'][0]} → {tc['clarification'][1]} ; "
         f"hors sujet : {tc['off_topic'][0]} → {tc['off_topic'][1]}.",
         "- Variantes des 2 motifs backend déjà en entraînement ; 5 nouveaux motifs ambigus (durée, débouchés, "
         "programme, concours, demande d'informations générale) ; 6 nouveaux sujets hors périmètre.",
         "- **Aucune information universitaire créée** : les réponses sont des demandes de précision (sans fait) "
         "ou la réponse de politique hors sujet existante.",
         f"- Retirés car trop proches d'une question SA-32 : {len(add['excluded_sa32_similarity'])}.", "",
         "## Garanties", "",
         "- Validation et test **identiques** à v2.2 (vérifié exemple par exemple) : les résultats du benchmark restent "
         "comparables.",
         "- Aucun ajout dans les motifs ambigus de validation/test (« c'est combien », « comment faire »).",
         f"- {n_review} exemples à relire par un locuteur natif : `review/native_review_v23.csv`.", ""]
    path.write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main()
