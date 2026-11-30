"""Construit le dataset v2.1 (corrections linguistiques sûres) SANS toucher à v1 ni à v2.

    python notebooks/colab_training/build_dataset_v21.py [--tokenizer <tokenizer Qwen>]

Sortie : data/processed_v2_1/ (mêmes fichiers que v2 + CHANGELOG_v2.1.md + corrections.csv).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_dataset import find_repo_root  # noqa: E402
from smartcampus_ft.backend_sources import load_backend_prompts  # noqa: E402
from smartcampus_ft.dataset_v2 import build_dataset_v2, build_sa32_eval  # noqa: E402
from smartcampus_ft.dataset_v21 import CORRECTIONS, DATASET_VERSION_V21, correct_example  # noqa: E402
from smartcampus_ft.report_v2 import compute_stats_v2, render_report, write_review_grid  # noqa: E402

SPLITS = ("train", "validation", "test")


def _write_jsonl(path: Path, rows) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def write_changelog(path: Path, stats, counts, allx) -> None:
    examples = {}
    for e in allx:
        for c in e["corrections_applied"]:
            examples.setdefault(c, e["id"])
    L = ["# Dataset v2.1 — journal des corrections", "",
         "Généré par `build_dataset_v21.py`. Le dataset v2 (`processed_v2/`) et le v1 (`processed/`) sont inchangés.", "",
         "## Ce qui change", "",
         f"- **{stats['corrections']['examples_corrected']} exemples sur {stats['total']}** ont au moins une correction "
         "(champ `corrections_applied`).",
         "- Seuls des **énoncés rédigés** changent : questions utilisateur, formules d'introduction des réponses "
         "d'orientation et des réponses hors sujet. Les extraits officiels (puces verbatim), les sources, les contacts "
         "et les réserves ne changent pas (vérifié par test).",
         "- Mêmes groupes, mêmes splits et mêmes contextes que v2 : les deux versions sont comparables exemple par exemple.",
         "- `review_status` reste `à_relire_natif` : **ces corrections ne remplacent pas une relecture par un "
         "locuteur tunisien.**", "",
         "## Règles appliquées", "", "| Règle | Code d'audit | Genre | Exemples | Justification | Exemple corrigé |",
         "|---|---|---|---|---|---|"]
    for c in CORRECTIONS:
        L.append(f"| {c.id} | {c.audit_code} | {c.gender or '—'} | {counts.get(c.id, 0)} | {c.justification} | "
                 f"`{examples.get(c.id, '—')}` |")
    L += ["", "Genre : `m` = appliqué aux formations masculines uniquement (cycle, cycle ingénieur, master, mastère) ; "
          "`f` = féminines (licence, formation).", "",
          "## Volontairement non corrigé (à trancher en relecture native)", "",
          "- Registre : « القبول », « إجراءات القبول », « شروط القبول » dans les intitulés de sujets (10 exemples restants "
          "signalés AR-REGISTRE) : courant à l'écrit, à confirmer à l'oral.",
          "- Réponses en derja ou Arabizi dont le corps reste en français (choix de conception : pas de traduction des "
          "extraits officiels).",
          "- Les 1 700 formulations distinctes listées dans `audit/human_validation_required.csv`.", ""]
    path.write_text("\n".join(L), encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, default=None)
    ap.add_argument("--frozen-dir", type=Path, default=HERE / "data" / "processed")
    ap.add_argument("--user-dir", type=Path, default=HERE / "data" / "raw_user")
    ap.add_argument("--out", type=Path, default=HERE / "data" / "processed_v2_1")
    ap.add_argument("--tokenizer", default=None)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)

    repo = args.repo_root or find_repo_root(HERE)
    backend = load_backend_prompts(repo, args.frozen_dir / "backend_prompts.json")
    src = args.frozen_dir / "sources"
    corpus = json.loads(((repo / "data") if repo else src).joinpath("corpus_rag_iit_isb.json").read_text(encoding="utf-8"))
    sa32_q = json.loads(((repo / "data") if repo else src).joinpath("eval_questions_sa32.json").read_text(encoding="utf-8"))["questions"]
    user_files = sorted(args.user_dir.glob("*.jsonl")) if args.user_dir.exists() else []

    res = build_dataset_v2(corpus, backend, sa32_queries=[q["query"] for q in sa32_q], user_files=user_files,
                           seed=args.seed, version=DATASET_VERSION_V21, transform=correct_example)
    sa32_eval = build_sa32_eval(sa32_q, corpus, backend["keywords"])
    for q in sa32_eval:
        q["dataset_version"] = DATASET_VERSION_V21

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
    allx = [e for s in SPLITS for e in res.splits[s]]
    _write_jsonl(out / "dataset_full.jsonl", allx)
    _write_jsonl(out / "evaluation.jsonl", sa32_eval)
    stats = compute_stats_v2(res.splits, res.quality, sa32_eval, token_lengths)
    counts = Counter(c for e in allx for c in e["corrections_applied"])
    stats["corrections"] = {"examples_corrected": sum(1 for e in allx if e["corrections_applied"]),
                            "by_rule": dict(sorted(counts.items()))}
    v1 = json.loads((args.frozen_dir / "dataset_stats.json").read_text(encoding="utf-8"))
    (out / "dataset_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "quality_report.json").write_text(json.dumps({**res.quality, "analysis": res.analysis}, ensure_ascii=False,
                                                        indent=2), encoding="utf-8")
    n_review = write_review_grid(res.splits, out / "review" / "native_review.csv")
    report = render_report(stats, res.quality, res.analysis, sa32_eval, v1, len(corpus))
    report = report.replace("# DATASET_REPORT — SmartCampus AI, dataset v2",
                            "# DATASET_REPORT — SmartCampus AI, dataset v2.1 (corrections linguistiques sûres)")
    (out / "DATASET_REPORT.md").write_text(report, encoding="utf-8")

    with (out / "corrections.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["règle", "code_audit", "cible", "langues", "genre", "exemples_corrigés", "justification", "motif", "remplacement"])
        for c in CORRECTIONS:
            w.writerow([c.id, c.audit_code, c.target, ",".join(c.languages), c.gender or "", counts.get(c.id, 0),
                        c.justification, c.pattern, c.replacement])
    write_changelog(out / "CHANGELOG_v2.1.md", stats, counts, allx)
    print(f"Total : {stats['total']} | splits : {stats['by_split']} | exemples corrigés : "
          f"{stats['corrections']['examples_corrected']}")
    print("Corrections par règle :", stats["corrections"]["by_rule"])
    print(f"Doublons retirés : {res.quality['counts']['duplicates']} | trop longs : {stats['dropped_too_long']} | "
          f"formulations à relire : {n_review}")
    if "tokens" in stats:
        print("Tokens :", stats["tokens"])
    return res, stats


if __name__ == "__main__":
    main()
