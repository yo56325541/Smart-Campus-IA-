"""Reconstruit le dataset de fine-tuning à partir des données existantes du projet.

Usage local (Windows, aucun GPU requis — CPU, quelques secondes) :
    python notebooks/colab_training/build_dataset.py

Usage Colab : appelé par 02_dataset_preparation.ipynb.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from smartcampus_ft.backend_sources import load_backend_prompts  # noqa: E402
from smartcampus_ft.dataset_builder import build_dataset, format_stats_table, write_dataset  # noqa: E402


def find_repo_root(start: Path) -> Path | None:
    for p in [start, *start.parents]:
        if (p / "app" / "services_llm.py").exists() and (p / "data" / "corpus_rag_iit_isb.json").exists():
            return p
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, default=None, help="Racine du dépôt backend (auto-détectée)")
    ap.add_argument("--corpus", type=Path, default=None, help="corpus_rag_iit_isb.json (défaut : <repo>/data/...)")
    ap.add_argument("--sa32", type=Path, default=None, help="eval_questions_sa32.json (défaut : <repo>/data/...)")
    ap.add_argument("--user-dir", type=Path, default=HERE / "data" / "raw_user",
                    help="Dossier de JSONL réels fournis par l'utilisateur (optionnel)")
    ap.add_argument("--out", type=Path, default=HERE / "data" / "processed")
    ap.add_argument("--frozen-dir", type=Path, default=HERE / "data" / "processed",
                    help="Copie figée (backend_prompts.json + sources/) utilisée si le dépôt backend est absent")
    ap.add_argument("--val-ratio", type=float, default=0.10)
    ap.add_argument("--test-ratio", type=float, default=0.10)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)

    repo = args.repo_root or find_repo_root(HERE)
    backend = load_backend_prompts(repo, args.frozen_dir / "backend_prompts.json")
    print("Source des règles backend :", f"{repo}/app/services_llm.py" if repo else "copie figée backend_prompts.json")
    frozen = args.out / "backend_prompts.json"

    src_default = args.frozen_dir / "sources"
    corpus_path = args.corpus or (repo / "data" / "corpus_rag_iit_isb.json" if repo else src_default / "corpus_rag_iit_isb.json")
    sa32_path = args.sa32 or (repo / "data" / "eval_questions_sa32.json" if repo else src_default / "eval_questions_sa32.json")
    corpus = json.loads(Path(corpus_path).read_text(encoding="utf-8"))
    sa32 = json.loads(Path(sa32_path).read_text(encoding="utf-8"))
    user_files = sorted(args.user_dir.glob("*.jsonl")) if args.user_dir.exists() else []

    result = build_dataset(corpus, backend, sa32_queries=[q["query"] for q in sa32["questions"]],
                           user_files=user_files, val_ratio=args.val_ratio, test_ratio=args.test_ratio, seed=args.seed)
    paths = write_dataset(result, args.out)

    # Copies figées pour Colab (le dépôt complet n'y est pas forcément cloné)
    frozen.write_text(json.dumps(backend, ensure_ascii=False, indent=2), encoding="utf-8")
    src_dir = args.out / "sources"
    src_dir.mkdir(exist_ok=True)
    if Path(corpus_path).resolve() != (src_dir / "corpus_rag_iit_isb.json").resolve():
        (src_dir / "corpus_rag_iit_isb.json").write_text(json.dumps(corpus, ensure_ascii=False, indent=2), encoding="utf-8")
    if Path(sa32_path).resolve() != (src_dir / "eval_questions_sa32.json").resolve():
        (src_dir / "eval_questions_sa32.json").write_text(json.dumps(sa32, ensure_ascii=False, indent=2), encoding="utf-8")

    q = result.quality_report["counts"]
    print(format_stats_table(result.stats))
    print(f"\nEntrées : {q['input']} | invalides : {q['invalid']} | doublons : {q['duplicates']} | "
          f"contradictions retirées : {q['contradiction_removed']} | conservés : {q['kept']}")
    print(f"Questions exclues (identiques à SA-32) : {len(result.quality_report['excluded_sa32_overlap'])}")
    print(f"Écart max. des proportions linguistiques entre splits : {result.stats['max_language_share_deviation']}")
    for w in result.quality_report["warnings"]:
        print("AVERTISSEMENT :", w)
    print("Fichiers :", json.dumps(paths, indent=1))
    return result


if __name__ == "__main__":
    main()
