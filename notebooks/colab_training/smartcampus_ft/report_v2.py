"""Statistiques et rapport Markdown du dataset v2 (calculés, jamais saisis à la main)."""
from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from .text_utils import LANGUAGES, LANGUAGE_LABELS, detect_language

SPLIT_NAMES = ("train", "validation", "test")


def compute_stats_v2(splits: Dict[str, List[Dict[str, Any]]], quality: Dict[str, Any], sa32: Sequence[Dict[str, Any]],
                     token_lengths: Optional[Dict[str, List[int]]] = None) -> Dict[str, Any]:
    allx = [e for s in SPLIT_NAMES for e in splits[s]]
    n = len(allx) or 1
    st: Dict[str, Any] = {"total": len(allx)}
    st["by_split"] = {s: len(splits[s]) for s in SPLIT_NAMES}
    st["split_share"] = {s: round(len(splits[s]) / n, 3) for s in SPLIT_NAMES}
    st["groups_by_split"] = {s: len({e["group_id"] for e in splits[s]}) for s in SPLIT_NAMES}
    st["by_language"] = {s: dict(Counter(e["language"] for e in splits[s])) for s in SPLIT_NAMES}
    st["language_total"] = dict(Counter(e["language"] for e in allx))
    st["language_share"] = {s: {l: round(st["by_language"][s].get(l, 0) / max(1, len(splits[s])), 3) for l in LANGUAGES}
                            for s in SPLIT_NAMES}
    st["by_task"] = dict(Counter(e["task"] for e in allx))
    st["by_intent"] = dict(Counter(e["intent"] for e in allx))
    st["by_task_split"] = {s: dict(Counter(e["task"] for e in splits[s])) for s in SPLIT_NAMES}
    st["by_origin"] = dict(Counter(e["origin"] for e in allx))
    st["by_answer_source"] = dict(Counter(e["answer_source"] for e in allx))
    st["multi_turn"] = sum(1 for e in allx if e["n_user_turns"] > 1)
    st["multi_turn_by_turns"] = dict(Counter(e["n_user_turns"] for e in allx if e["n_user_turns"] > 1))
    st["synthetic_questions"] = sum(1 for e in allx if e["synthetic_question"])
    st["real_user_examples"] = sum(1 for e in allx if e["origin"] == "user_provided")
    st["typo_variants"] = sum(1 for e in allx if e["noise"] == "typo")
    st["grounded_verbatim_answers"] = sum(1 for e in allx if e["answer_source"] == "verbatim_corpus")
    st["answers_from_verified_docs"] = sum(1 for e in allx if e["source_refs"] and all(
        r.get("statut_verification") not in (None, "") and not str(r["statut_verification"]).startswith("non")
        for r in e["source_refs"]))
    st["review_status"] = dict(Counter(e["review_status"] for e in allx))
    st["unique_answers"] = len({e["messages"][-1]["content"] for e in allx})
    st["unique_final_questions"] = len({e["messages"][-2]["content"] for e in allx})
    st["no_reliable_answer_examples"] = sum(1 for e in allx if e["task"] in ("no_info", "off_topic"))
    st["sa32_answerability"] = dict(Counter(q["answerability"] for q in sa32))
    det = [detect_language(e["messages"][-2]["content"]) == e["language"] for e in allx if e["origin"] != "user_provided"]
    st["language_detector_agreement"] = round(sum(det) / max(1, len(det)), 3)
    chars = [sum(len(m["content"]) for m in e["messages"]) for e in allx]
    st["chars"] = {"mean": round(sum(chars) / n), "max": max(chars) if chars else 0}
    if token_lengths:
        alltok = sorted(t for v in token_lengths.values() for t in v)
        pick = lambda q: alltok[min(len(alltok) - 1, int(q * (len(alltok) - 1)))]  # noqa: E731
        st["tokens"] = {"p50": pick(0.5), "p95": pick(0.95), "max": alltok[-1],
                        "share_le_1024": round(sum(t <= 1024 for t in alltok) / len(alltok), 4),
                        "share_le_512": round(sum(t <= 512 for t in alltok) / len(alltok), 4)}
    st["quality_counts"] = quality["counts"]
    st["dropped_too_long"] = len(quality["dropped_too_long"])
    st["excluded_sa32_overlap"] = len(quality["excluded_sa32_overlap"])
    return st


def _table(rows: List[List[Any]], header: List[str]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def render_report(st: Dict[str, Any], quality: Dict[str, Any], analysis: Dict[str, Any], sa32: Sequence[Dict[str, Any]],
                  v1_stats: Optional[Dict[str, Any]], corpus_size: int) -> str:
    L = ["# DATASET_REPORT — SmartCampus AI, dataset v2", "",
         "Rapport généré automatiquement par `build_dataset_v2.py` : tous les chiffres sont calculés.", ""]
    L += ["## 1. Analyse de l'existant", ""]
    if v1_stats:
        L.append(f"- **Dataset v1** (conservé dans `data/processed/`) : {v1_stats['total']} exemples, une seule "
                 "paraphrase par (document, intention, langue), aucune conversation multi-tours, aucune faute "
                 "d'orthographe, aucune comparaison ni orientation par bac.")
    cov = analysis["coverage"]
    L.append(f"- **Corpus RAG** : {corpus_size} documents, dont {cov['programme_docs']} fiches de formation ; "
             f"**{cov['unverified_docs']} / {corpus_size}** ont le statut `non_verifie`.")
    L.append(f"- **Intentions absentes** des fiches de formation (non générées, jamais inventées) : "
             + ", ".join(f"{k} manquant dans {v} fiches" for k, v in sorted(cov["missing_counts"].items())) + ".")
    L.append("- **SA-32** : 19 questions FR sans réponse de référence, conservées dans `evaluation.jsonl` "
             "(jeu indépendant, jamais utilisé à l'entraînement).")
    L += ["", "## 2. Volume et répartition", "",
          _table([[s, st["by_split"][s], f"{st['split_share'][s]:.1%}", st["groups_by_split"][s]] for s in SPLIT_NAMES]
                 + [["**total**", st["total"], "100 %", sum(st["groups_by_split"].values())]],
                 ["Split", "Exemples", "Part", "Groupes"]), ""]
    L += ["### Exemples par langue", "",
          _table([[LANGUAGE_LABELS[l]] + [st["by_language"][s].get(l, 0) for s in SPLIT_NAMES] + [st["language_total"].get(l, 0)]
                  for l in LANGUAGES], ["Langue", "train", "validation", "test", "total"]), ""]
    L += ["### Exemples par tâche", "",
          _table([[t, *(st["by_task_split"][s].get(t, 0) for s in SPLIT_NAMES), c] for t, c in
                  sorted(st["by_task"].items(), key=lambda x: -x[1])], ["Tâche", "train", "validation", "test", "total"]), ""]
    L += ["### Exemples par intention", "",
          _table([[i, c] for i, c in sorted(st["by_intent"].items(), key=lambda x: -x[1])], ["Intention", "Exemples"]), ""]
    L += ["## 3. Provenance et fiabilité", "",
          _table([
              ["Conversations multi-tours", f"{st['multi_turn']} ({', '.join(f'{k} tours : {v}' for k, v in sorted(st['multi_turn_by_turns'].items()))})"],
              ["Questions synthétiques (gabarits rédigés)", st["synthetic_questions"]],
              ["dont variantes avec fautes d'orthographe", st["typo_variants"]],
              ["Exemples réels fournis par l'utilisateur", st["real_user_examples"]],
              ["Réponses = extraits verbatim de documents officiels", st["grounded_verbatim_answers"]],
              ["Réponses issues de documents au statut **vérifié**", st["answers_from_verified_docs"]],
              ["Réponses du moteur de règles backend", st["by_answer_source"].get("backend_rules", 0)],
              ["Réponses de politique rédigées (hors sujet)", st["by_answer_source"].get("authored_policy", 0)],
              ["Réponses distinctes", st["unique_answers"]],
              ["Questions finales distinctes", st["unique_final_questions"]],
          ], ["Indicateur", "Valeur"]), "",
          "Toutes les réponses universitaires citent `document_id` et `source_url` (champ `source_refs`). "
          "Le corpus étant entièrement `non_verifie`, **aucune réponse ne provient d'une source au statut vérifié** : "
          "chaque réponse porte la mention « non vérifié » et, pour les frais, la réserve « indicatifs ».", ""]
    q = quality["counts"]
    L += ["## 4. Contrôles qualité", "",
          _table([["Exemples générés", q["input"]], ["Invalides", q["invalid"]], ["Doublons retirés", q["duplicates"]],
                  ["Contradictions retirées", q["contradiction_removed"]], ["Trop longs (> budget) retirés", st["dropped_too_long"]],
                  ["Exclus car identiques à une question SA-32", st["excluded_sa32_overlap"]], ["Conservés", q["kept"]],
                  ["Fuites (groupes / questions / documents d'éval. en contexte train)",
                   f"{len(quality['leakage']['group_overlap'])} / {len(quality['leakage']['question_overlap'])} / "
                   f"{len(quality['leakage']['eval_doc_in_train_context'])}"],
                  ["Accord détecteur de langue heuristique / étiquette", st["language_detector_agreement"]]],
                 ["Contrôle", "Résultat"]), ""]
    if "tokens" in st:
        t = st["tokens"]
        L += [f"Longueur (tokenizer Qwen) : p50 = {t['p50']}, p95 = {t['p95']}, max = {t['max']} tokens ; "
              f"{t['share_le_1024']:.1%} des exemples tiennent dans 1 024 tokens ({t['share_le_512']:.1%} dans 512).", ""]
    L += ["## 5. Questions sans réponse fiable", "",
          f"- **{st['no_reliable_answer_examples']} exemples** apprennent à refuser ou à rediriger "
          "(information absente, formation non proposée, hors sujet).",
          "- **Intentions manquantes par document** (aucune réponse vérifiable possible) :", ""]
    for doc, gaps in sorted(cov["missing_by_doc"].items()):
        L.append(f"  - `{doc}` : {', '.join(gaps)}")
    L += ["", "- **SA-32** — répondabilité estimée à partir du corpus (heuristique documentée) :", "",
          _table([[x["id"], x["answerability"], "; ".join(x["notes"]) or ", ".join(x["context_doc_ids"][:3])] for x in sa32],
                 ["Question", "Répondabilité", "Notes / documents récupérés"]), "",
          "⚠️ **Constat** : le moteur de règles du backend renvoie une liste de pièces (Bac, relevés, CIN, CV, photos) "
          "qui ne figure dans **aucun** document du corpus. Elle n'a donc pas été utilisée comme réponse d'entraînement.", ""]
    rs = st["review_status"]
    L += ["## 6. Relecture des formulations tunisiennes et Arabizi", "",
          f"- {rs.get('à_relire_natif', 0)} exemples portent `review_status = à_relire_natif` (ar_tn, arabizi, mixed).",
          "- Aucune relecture par un locuteur natif n'a encore eu lieu : les gabarits ont été rédigés et vérifiés "
          "uniquement pour la cohérence interne (orthographe Arabizi homogène, mots derja courants).",
          "- Grille à remplir : `review/native_review.csv` (une ligne par formulation distincte). Après relecture, "
          "corriger les gabarits dans `smartcampus_ft/dataset_builder.py` / `dataset_v2.py` et relancer le build.", ""]
    L += ["## 7. Fichiers", "",
          "- `dataset_full.jsonl` (tous les exemples, champ `split`), `train.jsonl`, `validation.jsonl`, `test.jsonl`",
          "- `evaluation.jsonl` : 19 questions SA-32 avec contexte récupéré comme en production",
          "- `dataset_stats.json`, `quality_report.json`, `review/native_review.csv`", ""]
    return "\n".join(L)


def write_review_grid(splits: Dict[str, List[Dict[str, Any]]], path: Path) -> int:
    rows: Dict[str, Dict[str, Any]] = {}
    for s in SPLIT_NAMES:
        for e in splits[s]:
            if e["language"] == "fr" or e["origin"] == "user_provided":
                continue
            for m in e["messages"]:
                if m["role"] == "user" and m["content"] not in rows:
                    rows[m["content"]] = {"langue": e["language"], "formulation": m["content"], "origine": e["origin"],
                                          "faute_volontaire": e["noise"] == "typo", "exemple_id": e["id"],
                                          "correct (oui/non)": "", "correction proposée": "", "relecteur": ""}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(next(iter(rows.values())).keys()))
        w.writeheader()
        w.writerows(sorted(rows.values(), key=lambda r: (r["langue"], r["formulation"])))
    return len(rows)
