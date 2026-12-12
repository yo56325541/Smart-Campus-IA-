"""Matrice de couverture des questions, contrôle SA-32 et indicateurs de préparation (calculés depuis les fichiers)."""
from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Sequence

from .audit_v2 import _jaccard, _shingles
from .text_utils import LANGUAGES, normalize_for_key, split_sentences

SPLITS = ("train", "validation", "test")
ENROLLMENT_DOCS = {"procedure-admission-ingenierie-iit", "admission-et-preinscription-isb"}
CRITERIA_DOCS = {"criteres-admission-ingenierie-iit-pdf"}

# (clé, libellé) dans l'ordre demandé, puis catégories supplémentaires présentes dans le projet
CATEGORIES = [
    ("presentation", "Présentation des formations"),
    ("modules", "Programme et modules"),
    ("admission", "Conditions d'admission"),
    ("frais", "Frais de formation"),
    ("duree", "Durée des formations"),
    ("debouches", "Débouchés professionnels"),
    ("orientation", "Orientation selon le bac"),
    ("comparison", "Comparaison des formations"),
    ("inscription", "Inscription et candidature"),
    ("documents", "Documents nécessaires"),
    ("ambiguous", "Questions ambiguës"),
    ("no_info", "Informations absentes"),
    ("off_topic", "Questions hors sujet"),
    ("multi_turn", "Questions multi-tours"),
    ("absence_doc", "Absence ciblée par fiche (v2.2+)"),
    ("bourses", "Bourses (supplémentaire)"),
    ("greeting", "Salutations (supplémentaire)"),
    ("typo", "Variantes orthographiques (transversal)"),
]
FACTUAL = {"presentation", "modules", "admission", "frais", "duree", "debouches", "bourses", "inscription"}
FINAL_INTENT_TO_CAT = {"presentation": "presentation", "modules": "modules", "prerequis": "admission",
                       "frais": "frais", "frais_general": "frais", "duree": "duree", "debouches": "debouches",
                       "bourses": "bourses"}


def category_of(ex: Dict[str, Any]) -> str:
    """Catégorie principale (exclusive) d'un exemple. Les variantes fautives restent dans leur catégorie."""
    task, intent = ex["task"], ex["intent"]
    if task == "multi_turn":
        return "multi_turn"
    if task == "comparison":
        return "comparison"
    if task == "orientation":
        return "orientation"
    if task == "clarification":
        return "ambiguous"
    if task == "no_info":
        return "documents" if ex.get("group_id") == "noinfo::pieces-dossier" else "no_info"
    if task == "off_topic":
        return "off_topic"
    if task == "greeting":
        return "greeting"
    if task == "absence_in_doc":
        return "absence_doc"
    if intent == "admission":
        doc = (ex.get("target_doc_ids") or [""])[0]
        return "inscription" if doc in ENROLLMENT_DOCS else "admission"
    return FINAL_INTENT_TO_CAT.get(intent, intent)


def programme_doc_gaps(corpus: Sequence[Dict[str, Any]]) -> Dict[str, List[str]]:
    """Pour chaque intention factuelle : fiches de formation où l'information est ABSENTE du corpus."""
    from .dataset_builder import _INTENT_KEYWORDS

    gaps: Dict[str, List[str]] = defaultdict(list)
    for d in corpus:
        if d.get("type") != "programme" or not d.get("formation"):
            continue
        sents = split_sentences(d.get("content", ""))
        for intent, kws in _INTENT_KEYWORDS.items():
            if not any(any(w in f" {s.lower()}" for w in kws) for s in sents):
                gaps[intent].append(d["document_id"])
        if not d.get("duree"):
            gaps["duree"].append(d["document_id"])
    return dict(gaps)


def coverage_matrix(splits: Dict[str, List[Dict[str, Any]]], corpus: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    allx = [e for s in SPLITS for e in splits[s]]
    n_prog = sum(1 for d in corpus if d.get("type") == "programme" and d.get("formation"))
    gaps = programme_doc_gaps(corpus)
    by_cat: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for e in allx:
        by_cat[category_of(e)].append(e)
    by_cat["typo"] = [e for e in allx if e["noise"] == "typo"]
    split_of_doc = {e["target_doc_ids"][0]: e["split"] for e in allx if e["stratum"] == "doc" and e["target_doc_ids"]}
    multi_final = Counter(FINAL_INTENT_TO_CAT.get(e["intent"], e["intent"]) for e in allx if e["task"] == "multi_turn")
    rows = []
    for key, label in CATEGORIES:
        exs = by_cat.get(key, [])
        n = len(exs)
        langs = Counter(e["language"] for e in exs)
        split_c = Counter(e["split"] for e in exs)
        docs = {d for e in exs for d in e.get("target_doc_ids", [])}
        uniq_q = len({normalize_for_key(" || ".join(m["content"] for m in e["messages"] if m["role"] == "user")) for e in exs})
        uniq_a = len({e["messages"][-1]["content"] for e in exs})
        missing_langs = [l for l in LANGUAGES if not langs.get(l)]
        gap_key = {"frais": "frais", "admission": "prerequis", "debouches": "debouches", "modules": "modules",
                   "duree": "duree"}.get(key)
        n_gap = len(gaps.get(gap_key, [])) if gap_key else None
        # État
        if n == 0:
            state = "ABSENT"
        elif n < 40 or missing_langs:
            state = "INSUFFISANT"
        elif n < 150 or not split_c.get("test"):
            state = "ACCEPTABLE"
        else:
            state = "SUFFISANT"
        actions, risk = [], ""
        if key in FACTUAL and key != "inscription":
            gap_docs = set(gaps.get(gap_key, [])) if gap_key else set()
            covered = {d for e in allx for d in e.get("target_doc_ids", [])
                       if (e["task"] == "absence_in_doc" and e["intent"] == f"{gap_key}_absent")
                       or (e["task"] == "qa_grounded" and FINAL_INTENT_TO_CAT.get(e["intent"]) == key)}
            uncovered_train = sorted(d for d in gap_docs - covered if split_of_doc.get(d) == "train")
            if n_gap and uncovered_train:
                risk = (f"ÉLEVÉ : information absente dans {n_gap}/{n_prog} fiches ; {len(uncovered_train)} fiche(s) "
                        "d'entraînement sans exemple de refus ciblé ni réponse inter-documents → le modèle peut inventer")
                actions.append(f"ajouter des refus ciblés pour : {', '.join(uncovered_train[:6])}")
            elif n_gap:
                risk = (f"MOYEN : information absente dans {n_gap}/{n_prog} fiches, toutes couvertes par un refus ciblé ou "
                        "une réponse inter-documents en entraînement ; à confirmer à l'évaluation (absence_recognized)")
            else:
                risk = "faible : réponses = extraits verbatim avec source"
        elif key == "documents" and n == 0:
            risk = ("ÉLEVÉ : aucun document du corpus ne liste les pièces ; le moteur de règles backend renvoie une liste "
                    "non sourcée ; 4 questions SA-32 portent dessus")
            actions.append("ajouter un scénario « information absente » sur les pièces du dossier (réponse : non précisé + "
                           "contacts), sans reprendre les formulations SA-32")
        elif key == "documents":
            risk = ("MOYEN : le modèle apprend à dire que la liste n'est pas précisée (aucune source) ; attention, le moteur "
                    "de règles du backend renvoie toujours une liste non sourcée")
            actions.append("évaluation via les 4 questions SA-32 (ADM-002, REF-001 à REF-003) ; obtenir la liste officielle "
                           "auprès de l'IIT / ISB pour l'ajouter au corpus")
        elif key == "inscription":
            risk = "moyen : procédure partielle (préinscription ISB, admission cycle ingénieur) ; pas de date limite"
        elif key == "absence_doc":
            risk = "MOYEN : risque de sur-refus si trop représenté (à surveiller : cites_source / absence_recognized)"
        elif key in ("no_info", "ambiguous", "off_topic"):
            risk = "faible : réponses du moteur de règles ou de politique, sans fait universitaire"
        elif key == "orientation":
            risk = "moyen : correspondance littérale bac ↔ prérequis ; liste limitée aux extraits fournis"
        elif key == "comparison":
            risk = "faible : extraits verbatim des deux fiches"
        if key == "orientation" and not split_c.get("test"):
            actions.append("absente de validation/test : évaluer via SA-32 ORI-* et orientation_probes.json")
        if key == "comparison" and split_c.get("test", 0) < 10:
            actions.append(f"seulement {split_c.get('test', 0)} comparaisons en test : évaluation peu fiable")
        if n and n < 40:
            actions.append("enrichir (paraphrases réelles d'étudiants) après relecture native")
        if missing_langs:
            actions.append(f"langues manquantes : {', '.join(missing_langs)}")
        if key == "multi_turn":
            actions.append("seule la dernière réponse est supervisée ; ajouter des suivis plus variés (« w l'ISB ? »)")
        rows.append({
            "categorie": label, "cle": key, "exemples": n,
            "train": split_c.get("train", 0), "validation": split_c.get("validation", 0), "test": split_c.get("test", 0),
            **{f"lang_{l}": langs.get(l, 0) for l in LANGUAGES},
            "langues_disponibles": ", ".join(l for l in LANGUAGES if langs.get(l)) or "—",
            "questions_distinctes": uniq_q, "reponses_distinctes": uniq_a, "documents_couverts": len(docs),
            "fiches_sans_information": n_gap if n_gap is not None else "",
            "dont_multi_tours_intention_finale": multi_final.get(key, 0) if key in FACTUAL else "",
            "etat": state, "risque_invention": risk, "actions": " ; ".join(actions) or "—",
        })
    return rows


def write_coverage_csv(rows: List[Dict[str, Any]], path: Path) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def sa32_check(eval_path: Path, splits: Dict[str, List[Dict[str, Any]]], sa32_src: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    ev = [json.loads(l) for l in eval_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    train_q = [(e["id"], m["content"]) for e in splits["train"] for m in e["messages"] if m["role"] == "user"]
    train_sh = [(i, q, _shingles(q)) for i, q in train_q]
    exact = {normalize_for_key(q) for _, q in train_q}
    rows = []
    # Relecture critique des classements heuristiques (on ne modifie PAS evaluation.jsonl)
    reviewer_notes = {
        "REF-005": "« frais à prévoir » sans formation : une clarification serait aussi acceptable",
        "ORI-003": "« comparer les formations disponibles » : une demande de profil serait aussi acceptable",
        "ORI-004": "« je ne sais pas quoi choisir » : une demande de profil est plus adaptée que la citation d'un document",
        "AMB-004": "classé clarification (formation non précisée)",
    }
    for q in ev:
        query = q["messages"][-1]["content"]
        sh = _shingles(query)
        best = max(((_jaccard(sh, s), i, t) for i, t, s in train_sh), default=(0, None, None))
        rows.append({"id": q["id"], "categorie": q["task"], "repondabilite": q["answerability"],
                     "dans_train_exact": normalize_for_key(query) in exact, "similarite_max_train": round(best[0], 3),
                     "question_train_la_plus_proche": best[2], "documents_contexte": ", ".join(q["context_doc_ids"]),
                     "note_relecture": reviewer_notes.get(q["id"], "")})
    src_ids = [x["id"] for x in sa32_src]
    return {"rows": rows, "count": len(ev), "ids_match_source": [r["id"] for r in rows] == src_ids,
            "answerability": dict(Counter(r["repondabilite"] for r in rows)),
            "any_in_train": any(r["dans_train_exact"] for r in rows),
            "max_similarity": max(r["similarite_max_train"] for r in rows)}
