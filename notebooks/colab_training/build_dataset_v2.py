"""Construit le dataset v2 (≥ 2 000 exemples) SANS toucher au dataset v1 (data/processed/).

Local (Windows, CPU, quelques secondes) :
    python notebooks/colab_training/build_dataset_v2.py
Mesure optionnelle des longueurs en tokens (nécessite transformers) :
    python notebooks/colab_training/build_dataset_v2.py --tokenizer <dossier ou id d'un tokenizer Qwen>
Colab : appelé par 02_dataset_preparation.ipynb.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_dataset import find_repo_root  # noqa: E402
from smartcampus_ft.backend_sources import load_backend_prompts  # noqa: E402
from smartcampus_ft.dataset_v2 import build_dataset_v2, build_sa32_eval  # noqa: E402
from smartcampus_ft.report_v2 import compute_stats_v2, render_report, write_review_grid  # noqa: E402

SPLITS = ("train", "validation", "test")


def _write_jsonl(path: Path, rows) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, default=None)
    ap.add_argument("--frozen-dir", type=Path, default=HERE / "data" / "processed",
                    help="Copie figée backend_prompts.json + sources/ (dataset v1, jamais modifié ici)")
    ap.add_argument("--user-dir", type=Path, default=HERE / "data" / "raw_user")
    ap.add_argument("--out", type=Path, default=HERE / "data" / "processed_v2")
    ap.add_argument("--tokenizer", default=None, help="Tokenizer Qwen pour mesurer les longueurs (optionnel)")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)

    repo = args.repo_root or find_repo_root(HERE)
    backend = load_backend_prompts(repo, args.frozen_dir / "backend_prompts.json")
    src = args.frozen_dir / "sources"
    corpus_path = repo / "data" / "corpus_rag_iit_isb.json" if repo else src / "corpus_rag_iit_isb.json"
    sa32_path = repo / "data" / "eval_questions_sa32.json" if repo else src / "eval_questions_sa32.json"
    corpus = json.loads(corpus_path.read_text(encoding="utf-8"))
    sa32_q = json.loads(sa32_path.read_text(encoding="utf-8"))["questions"]
    user_files = sorted(args.user_dir.glob("*.jsonl")) if args.user_dir.exists() else []

    res = build_dataset_v2(corpus, backend, sa32_queries=[q["query"] for q in sa32_q], user_files=user_files,
                           seed=args.seed)
    sa32_eval = build_sa32_eval(sa32_q, corpus, backend["keywords"])

    token_lengths = None
    if args.tokenizer:
        from transformers import AutoTokenizer

        from smartcampus_ft.chat_format import token_lengths as tl

        tok = AutoTokenizer.from_pretrained(args.tokenizer)
        token_lengths = {s: tl(tok, res.splits[s]) for s in SPLITS}

    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    for s in SPLITS:
        _write_jsonl(out / f"{s}.jsonl", res.splits[s])
    _write_jsonl(out / "dataset_full.jsonl", [e for s in SPLITS for e in res.splits[s]])
    _write_jsonl(out / "evaluation.jsonl", sa32_eval)

    stats = compute_stats_v2(res.splits, res.quality, sa32_eval, token_lengths)
    v1_path = args.frozen_dir / "dataset_stats.json"
    v1 = json.loads(v1_path.read_text(encoding="utf-8")) if v1_path.exists() else None
    (out / "dataset_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "quality_report.json").write_text(json.dumps({**res.quality, "analysis": res.analysis}, ensure_ascii=False,
                                                        indent=2), encoding="utf-8")
    n_review = write_review_grid(res.splits, out / "review" / "native_review.csv")
    report = render_report(stats, res.quality, res.analysis, sa32_eval, v1, len(corpus))
    (out / "DATASET_REPORT.md").write_text(report, encoding="utf-8")

    print(f"Total : {stats['total']} | train/val/test : {stats['by_split']} ({stats['split_share']})")
    print("Langues :", stats["language_total"])
    print("Tâches :", stats["by_task"])
    print(f"Multi-tours : {stats['multi_turn']} | fautes : {stats['typo_variants']} | "
          f"doublons retirés : {res.quality['counts']['duplicates']} | trop longs : {stats['dropped_too_long']}")
    if "tokens" in stats:
        print("Tokens :", stats["tokens"])
    print(f"Formulations à relire : {n_review} | SA-32 : {stats['sa32_answerability']}")
    for w in res.quality["warnings"]:
        print("AVERTISSEMENT :", w)
    return res


if __name__ == "__main__":
    main()
