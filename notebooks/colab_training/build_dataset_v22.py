"""Construit le dataset v2.2 (couverture corrigée) SANS toucher à v1, v2 ni v2.1.

    python notebooks/colab_training/build_dataset_v22.py [--tokenizer <tokenizer Qwen>]

Sortie : data/processed_v2_2/ (mêmes fichiers que v2.1 + CHANGELOG_v2.2.md + coverage_additions.json).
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
from smartcampus_ft.dataset_v21 import CORRECTIONS  # noqa: E402
from smartcampus_ft.dataset_v22 import (DATASET_VERSION_V22, SA32_SIMILARITY_THRESHOLD, V22_CORRECTIONS,  # noqa: E402
                                        correct_example_v22, extra_builder_v22)
from smartcampus_ft.report_v2 import compute_stats_v2, render_report, write_review_grid  # noqa: E402

SPLITS = ("train", "validation", "test")


def _write_jsonl(path: Path, rows) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def build(repo_root=None, frozen_dir=HERE / "data" / "processed", user_dir=HERE / "data" / "raw_user", seed=42):
    repo = repo_root or find_repo_root(HERE)
    backend = load_backend_prompts(repo, Path(frozen_dir) / "backend_prompts.json")
    base = (repo / "data") if repo else Path(frozen_dir) / "sources"
    corpus = json.loads((base / "corpus_rag_iit_isb.json").read_text(encoding="utf-8"))
    sa32_q = json.loads((base / "eval_questions_sa32.json").read_text(encoding="utf-8"))["questions"]
    user_files = sorted(Path(user_dir).glob("*.jsonl")) if Path(user_dir).exists() else []
    res = build_dataset_v2(corpus, backend, sa32_queries=[q["query"] for q in sa32_q], user_files=user_files, seed=seed,
                           version=DATASET_VERSION_V22, transform=correct_example_v22, extra_builder=extra_builder_v22,
                           sa32_similarity_threshold=SA32_SIMILARITY_THRESHOLD)
    return res, corpus, sa32_q, backend, extra_builder_v22.last_log


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, default=None)
    ap.add_argument("--frozen-dir", type=Path, default=HERE / "data" / "processed")
    ap.add_argument("--user-dir", type=Path, default=HERE / "data" / "raw_user")
    ap.add_argument("--out", type=Path, default=HERE / "data" / "processed_v2_2")
    ap.add_argument("--tokenizer", default=None)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)

    res, corpus, sa32_q, backend, log = build(args.repo_root, args.frozen_dir, args.user_dir, args.seed)
    sa32_eval = build_sa32_eval(sa32_q, corpus, backend["keywords"])
    for q in sa32_eval:
        q["dataset_version"] = DATASET_VERSION_V22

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
    added = Counter(e["origin"] for e in allx if e["id"].startswith("v22::"))
    stats["v22_additions"] = {"by_origin": dict(added), "total": sum(added.values()),
                              "absence_by_intent": dict(Counter(e["intent"] for e in allx if e["task"] == "absence_in_doc"))}
    (out / "coverage_additions.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    v1 = json.loads((args.frozen_dir / "dataset_stats.json").read_text(encoding="utf-8"))
    (out / "dataset_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "quality_report.json").write_text(json.dumps({**res.quality, "analysis": res.analysis}, ensure_ascii=False,
                                                        indent=2), encoding="utf-8")
    n_review = write_review_grid(res.splits, out / "review" / "native_review.csv")
    report = render_report(stats, res.quality, res.analysis, sa32_eval, v1, len(corpus)).replace(
        "# DATASET_REPORT — SmartCampus AI, dataset v2", "# DATASET_REPORT — SmartCampus AI, dataset v2.2 (couverture corrigée)")
    (out / "DATASET_REPORT.md").write_text(report, encoding="utf-8")
    with (out / "corrections.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["règle", "code_audit", "langues", "genre", "exemples_corrigés", "justification"])
        for c in list(CORRECTIONS) + V22_CORRECTIONS:
            w.writerow([c.id, c.audit_code, ",".join(c.languages), c.gender or "", counts.get(c.id, 0), c.justification])
    write_changelog(out / "CHANGELOG_v2.2.md", stats, log, res.quality)

    print(f"Total : {stats['total']} | splits : {stats['by_split']} ({stats['split_share']})")
    print("Ajouts v2.2 :", stats["v22_additions"])
    print("Langues :", stats["language_total"])
    print(f"Exclus SA-32 (identiques + paraphrases) : {len(res.quality['excluded_sa32_overlap'])} | doublons : "
          f"{res.quality['counts']['duplicates']} | trop longs : {stats['dropped_too_long']} | à relire : {n_review}")
    if "tokens" in stats:
        print("Tokens :", stats["tokens"])
    for w_ in res.quality["warnings"]:
        print("AVERTISSEMENT :", w_)
    return res, stats


def write_changelog(path: Path, stats, log, quality) -> None:
    add = stats["v22_additions"]
    L = ["# Dataset v2.2 — journal des changements", "",
         "Généré par `build_dataset_v22.py`. Les datasets v1, v2 et v2.1 sont inchangés. **Aucune information universitaire "
         "n'a été créée** : les ajouts sont soit des extraits verbatim d'un document du corpus, soit des réponses "
         "d'absence (« la fiche ne précise pas… » + contacts), soit des réponses du moteur de règles / de politique.", "",
         "## 1. Absence ciblée par fiche (`task = absence_in_doc`)", "",
         "Pour chaque fiche de formation et chaque intention (frais, prérequis, modules, durée, débouchés), l'absence est "
         "vérifiée dans **tout le corpus**, pas seulement dans la fiche.", "",
         "| Intention | Fiches avec refus ciblé | Exemples |", "|---|---|---|"]
    for intent, docs in sorted(log["absence"].items()):
        L.append(f"| {intent} | {len(docs)} | {add['absence_by_intent'].get(intent + '_absent', 0)} |")
    L += ["", "Modules et durée : 2 langues par fiche (rotation) pour ne pas sur-représenter le refus ; les 4 langues restent "
          "équilibrées sur l'ensemble.", "",
          "## 2. Cas où l'information existe AILLEURS (pas de refus)", "",
          "| Cas | Fiches | Traitement |", "|---|---|---|"]
    for intent, docs in sorted(log["crossdoc"].items()):
        L.append(f"| {intent} — autre document officiel | {', '.join(docs)} | réponse inter-documents (2 sources citées) |")
    for intent, docs in sorted(log["same_doc_alternative"].items()):
        L.append(f"| {intent} — autre formulation dans la fiche | {', '.join(docs)} | réponse ancrée verbatim |")
    for k, why in sorted(log["skipped"].items()):
        L.append(f"| {k} | — | non généré : {why} |")
    too_long = sorted({i.split("::")[1] + ":" + i.split("::")[2] for i in quality["dropped_too_long"] if "crossdoc" in i})
    for k in too_long:
        L.append(f"| {k} | — | retiré : dépasse 1 024 tokens (contexte = fiche + long document général des frais) |")
    L += ["", "## 3. Autres ajouts", "",
          f"- Pièces du dossier (aucune source) : {add['by_origin'].get('absence_corpus', 0) - sum(add['absence_by_intent'].values())} "
          "exemples d'information absente, en entraînement uniquement (l'évaluation passe par les 4 questions SA-32).",
          "- Clarifications et hors-sujet supplémentaires (réponses du moteur de règles / de politique).", "",
          "## 4. Corrections de texte", "",
          f"- {stats['corrections']['examples_corrected']} exemples corrigés : règles v2.1 + contractions françaises "
          "(« de le » → « du », « à le » → « au »).",
          f"- Exclusion des questions identiques **ou proches (similarité ≥ 0,6)** des 19 questions SA-32 : "
          f"{len(quality['excluded_sa32_overlap'])} exemples retirés.", "",
          "## 5. Constat backend (non modifié)", "",
          "- Le moteur de règles annonce des frais pour Génie Mécanique et Génie Civil (611 DT) : ce montant **ne figure "
          "pas** dans le corpus (le document général ne cite que Procédés et Industriel).",
          "- Il annonce « Architecture (5 ans) » alors que la fiche du corpus indique « Cursus de 6 ans ».",
          "- Il renvoie une liste de pièces du dossier absente du corpus.", "",
          "Relecture native toujours requise : `review/native_review.csv` et l'audit.", ""]
    path.write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main()
