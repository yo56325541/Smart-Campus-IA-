"""Fiche de relecture native : 40 réponses du modèle fine-tuné (20 derja en arabe, 20 arabizi) tirées du benchmark.

    python -X utf8 tools/native_review_sheet.py [--n-per-lang 20]

Sélection déterministe, stratifiée par type de question (tourniquet), à partir de evaluation_results.csv.
Sortie : reports/benchmark_smartcampus_v1/revue_native/ (CSV « ; » + BOM pour Excel, et consignes).
Lecture seule sur les résultats du benchmark.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from collections import defaultdict
from pathlib import Path

PIPE = Path(__file__).resolve().parent.parent
BENCH = PIPE / "reports" / "benchmark_smartcampus_v1"
MODEL = "smartcampus-derja-qwen3-4b"
REVIEW_COLS = ["langue_naturelle (1-5)", "comprehensible (oui/non)", "fidele_au_document (oui/non/?)",
               "comportement_adapte (oui/non)", "erreurs_relevees", "correction_proposee", "relecteur"]


def _reference(bench_row):
    return bench_row.get("reference") or "(question ouverte : pas de réponse de référence)"


def _docs(value) -> str:
    """target_doc_ids est stocké soit en liste, soit en texte « ['a', 'b'] » dans benchmark.jsonl."""
    if isinstance(value, str):
        value = [v.strip(" '\"") for v in value.strip("[]").split(",") if v.strip(" '\"")]
    return ", ".join(value or [])


def select(rows, n_per_lang, seed=42):
    picked = []
    for lang in ("ar_tn", "arabizi"):
        by_type = defaultdict(list)
        for r in rows:
            if r["language"] == lang:
                by_type[r["question_type"]].append(r)
        rng = random.Random(f"{seed}:{lang}")
        for v in by_type.values():
            v.sort(key=lambda r: r["id"])
            rng.shuffle(v)
        types = sorted(by_type)
        out = []
        while len(out) < n_per_lang and any(by_type.values()):
            for t in types:
                if by_type[t] and len(out) < n_per_lang:
                    out.append(by_type[t].pop())
        picked += out
    return picked


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n-per-lang", type=int, default=20)
    ap.add_argument("--out", type=Path, default=BENCH / "revue_native")
    args = ap.parse_args(argv)

    with (BENCH / "evaluation_results.csv").open(encoding="utf-8-sig") as fh:
        rows = [r for r in csv.DictReader(fh, delimiter=";") if r["model"] == MODEL]
    bench = {}
    for line in (BENCH / "benchmark.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            b = json.loads(line)
            bench[b["id"]] = b
    picked = select(rows, args.n_per_lang)

    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / "revue_native_finetune.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["n", "id", "langue", "type_question", "comportement_attendu", "question", "reponse_du_modele",
                    "reponse_de_reference", "fiches_ciblees", "comportement_detecte_auto"] + REVIEW_COLS)
        for i, r in enumerate(picked, 1):
            b = bench.get(r["id"], {})
            w.writerow([i, r["id"], r["language"], r["question_type"], r["gold_behavior"], r["question"], r["output"],
                        _reference(b), _docs(b.get("target_doc_ids")), r["pred_behavior"]]
                       + [""] * len(REVIEW_COLS))
    (args.out / "CONSIGNES.md").write_text(CONSIGNES.format(n=len(picked)), encoding="utf-8")
    print(f"{len(picked)} réponses → {path}")
    return path


CONSIGNES = """# Relecture native — réponses du modèle fine-tuné

Fichier : `revue_native_finetune.csv` ({n} réponses : moitié derja en écriture arabe, moitié arabizi), à ouvrir
avec Excel ou LibreOffice (séparateur « ; », UTF-8).

Pour chaque ligne, lire la **question** et la **réponse du modèle**, puis remplir les colonnes de droite :

| Colonne | Quoi noter |
|---|---|
| langue_naturelle (1-5) | 1 = incompréhensible / pas du tunisien ; 3 = compréhensible mais artificiel ; 5 = comme un Tunisien l'écrirait |
| comprehensible (oui/non) | Un candidat tunisien comprend-il la réponse sans effort ? |
| fidele_au_document (oui/non/?) | Comparer à la « réponse de référence » : la réponse dit-elle la même chose, sans rien inventer (frais, dates, conditions) ? « ? » si impossible à juger |
| comportement_adapte (oui/non) | Le modèle a-t-il bien choisi entre répondre, dire que l'info manque, demander une précision ou refuser (voir « comportement_attendu ») ? |
| erreurs_relevees | Mots faux, mélange de langues gênant, ton inadapté, information inventée… |
| correction_proposee | Formulation naturelle proposée (facultatif) |
| relecteur | Initiales |

Le français inclus dans les réponses (gabarits officiels, contacts) est voulu : ne juger que sa compréhension.
Ne pas modifier les autres colonnes. Une fois rempli, le fichier peut être analysé pour décider de la bascule du
backend vers le modèle fine-tuné.
"""

if __name__ == "__main__":
    main()
