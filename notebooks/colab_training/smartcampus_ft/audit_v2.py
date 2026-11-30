"""Audit du dataset v2 : cohérence, fuites, sources, similarité et contrôle linguistique AUTOMATIQUE.

Le contrôle linguistique combine :
- des règles explicites (`LINGUISTIC_RULES`) issues d'une relecture critique des gabarits par l'auteur du
  pipeline — ce n'est PAS une validation par un locuteur natif tunisien ;
- le détecteur de langue heuristique (désaccords signalés, pas corrigés).
Rien n'est modifié dans le dataset : l'audit produit des rapports et des listes à valider.
"""
from __future__ import annotations

import csv
import html
import json
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .text_utils import LANGUAGE_LABELS, LANGUAGES, detect_language, normalize_for_key, numbers_in

SPLITS = ("train", "validation", "test")
REQUIRED_FIELDS = ("id", "dataset_version", "split", "group_id", "stratum", "task", "intent", "language", "origin",
                   "answer_source", "synthetic_question", "noise", "review_status", "n_user_turns", "target_doc_ids",
                   "context_doc_ids", "source_refs", "messages")
MASCULINE_HINT = re.compile(r"\b(cycle|master|mastère)\b", re.IGNORECASE)
VERIFIED_CLAIM = re.compile(r"(officiellement (vérifié|confirmé)|information (vérifiée|confirmée)|"
                            r"données vérifiées|source vérifiée)", re.IGNORECASE)

INTENT_EXPECTATIONS = {
    "frais": r"(\bDT\b|€)", "frais_general": r"(\bDT\b|€)", "comparaison_frais": r"(\bDT\b|€)",
    "prerequis": r"(prérequis|\bbac|admission|prépa|licence|accessible)",
    "comparaison_prerequis": r"(prérequis|\bbac|prépa|licence)",
    "debouches": r"débouchés", "comparaison_debouches": r"débouchés", "modules": r"(modules|matières)",
    "duree": r"(durée|\b\d+\s*ans\b)", "bourses": r"bourse", "admission": r"(admission|admis|inscription)",
    "orientation_bac": r"\bbac", "ambiguous": r"\?", "hors_sujet": r"périmètre",
    "no_info": r"(pas précisée|contact)", "date_limite": r"date limite", "not_offered": r"pas proposée",
    **{f"{i}_absent": r"ne précise pas" for i in ("frais", "prerequis", "modules", "duree", "debouches")},
}


@dataclass
class LingRule:
    code: str
    pattern: str
    languages: Tuple[str, ...]
    severity: str          # haute | moyenne | basse
    category: str
    explanation: str
    suggestion: str
    where: str = "user"    # user | assistant | any
    needs_masculine: bool = False
    only_intents: Tuple[str, ...] = ()


LINGUISTIC_RULES: List[LingRule] = [
    LingRule("FR-CONTRACTION", r"\b(de|à) (le|les)\b", ("fr", "mixed"), "moyenne", "grammaire française",
             "Article non contracté issu des gabarits (« de le cycle », « à le cycle »).",
             "du / au / des / aux (« les frais du cycle ingénieur », « l'accès au cycle »)"),
    LingRule("AZ-TODHOM", r"\btodhom\b", ("arabizi", "mixed"), "haute", "erreur d'écriture Arabizi",
             "« تدوم » (durer) ne s'écrit pas « todhom » : ce mot n'existe pas en Arabizi.", "w 9adech men 3am tdoum ?"),
    LingRule("MX-HAD", r"\bhad\b", ("mixed", "arabizi"), "haute", "dialecte non tunisien",
             "« had » est marocain/algérien ; en tunisien : « hedha / hedhi ».", "Désolé, el question hedhi hors de mon périmètre.",
             where="any"),
    LingRule("AR-GENRE-HIA", r"(شنو(ّ)?[ةا] هي)", ("ar_tn",), "moyenne", "accord de genre",
             "« هي » (féminin) avec une formation masculine (cycle, master, mastère).", "شنوّة هو {fb} …؟",
             needs_masculine=True),
    LingRule("AZ-GENRE-HIYA", r"\bchnowa hiya\b", ("arabizi",), "moyenne", "accord de genre",
             "« hiya » (féminin) avec une formation masculine.", "chnowa houwa {fb} … ?", needs_masculine=True),
    LingRule("GENRE-SUIVI", r"(\bfiha\b|\bmte3ha\b|\bnodkholha\b|\bba3dha\b|متاعها|ندخلها|بعدها|فيها)",
             ("ar_tn", "arabizi", "mixed"), "moyenne", "accord de genre",
             "Pronom féminin (« -ha ») pour une formation masculine : acceptable si l'on pense « el formation », "
             "maladroit avec « cycle » / « master ».", "-ou / -h (mte3ou, fih, ba3dou) pour cycle / master",
             needs_masculine=True),
    LingRule("AR-REGISTRE", r"(إجراءات|المسبق|تذكر|اتّصل|مباشرة|القبول)", ("ar_tn",), "moyenne",
             "registre littéraire (arabe standard)", "Tournure d'arabe standard, peu naturelle à l'oral tunisien.",
             "ex. « كيفاش يصير الادميسيون » ; « كلّم الإدارة »", where="any"),
    LingRule("AZ-REGISTRE", r"\b(yodhkor|ikhtisas|so2el)\b", ("arabizi", "mixed"), "moyenne",
             "registre littéraire transcrit", "Mot d'arabe standard transcrit en latin, peu naturel en Arabizi.",
             "« elli fih bac … » ; « mech men ikhtisasi » -> « ma na3rafch nja3wbek 3la hedha »", where="any"),
    LingRule("AZ-T9OLI", r"\bt9oli\b", ("arabizi", "mixed"), "basse", "orthographe Arabizi",
             "« تقلّي » s'écrit plutôt « t9olli » (l doublé).", "t9olli"),
    LingRule("MX-KIFECH-NOM", r"\bkifech (les|la|le|l')\b", ("mixed",), "moyenne", "question incomplète / artificielle",
             "« kifech les bourses ? » = « comment les bourses ? » : la question n'a pas de verbe.",
             "« kifech nekhou bourse ? » / « chnouma les bourses ? »"),
    LingRule("MX-REDONDANT", r"comment faire, kifech", ("mixed",), "basse", "formulation artificielle",
             "Redondance français/derja traduite mot à mot.", "« kifech na3mel ? »"),
    LingRule("AR-FOYER", r"فواييه", ("ar_tn",), "moyenne", "transcription inhabituelle",
             "Transcription peu courante de « foyer ».", "« فمّا مبيت ؟ » / « فمّا فوايي ؟ »"),
    LingRule("AR-LITTERAL", r"وين توصّل في الخدمة", ("ar_tn",), "moyenne", "traduction littérale",
             "Calque du français, sens flou (« où arrive-t-elle dans le travail ? »).", "« شنوّة الخدمة اللي فيها بعد {fb}؟ »"),
    LingRule("AZ-SNA", r"\bmen sna\b", ("arabizi", "mixed"), "basse", "variante lexicale",
             "« sna » existe, mais « 3am » est plus courant pour une durée d'études.", "9adech men 3am …"),
    LingRule("Q-PROGRAMME", r"\bprogramme\b", ("mixed", "arabizi", "fr"), "moyenne", "réponse décalée",
             "Question sur « le programme » associée à la réponse « présentation » (pas aux modules) : "
             "le modèle peut apprendre une réponse partielle.", "Réserver « programme » à l'intention modules.",
             only_intents=("presentation",)),
]


def load_v2(out_dir: Path) -> Dict[str, List[Dict[str, Any]]]:
    out = {}
    for s in SPLITS:
        with (out_dir / f"{s}.jsonl").open(encoding="utf-8") as fh:
            out[s] = [json.loads(l) for l in fh if l.strip()]
    return out


def _user_turns(ex):
    return [m["content"] for m in ex["messages"] if m["role"] == "user"]


def _shingles(text: str, n: int = 3) -> set:
    t = f" {normalize_for_key(text)} "
    return {t[i:i + n] for i in range(max(1, len(t) - n + 1))}


def _jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def check_example(ex: Dict[str, Any], corpus_by_id: Dict[str, Dict[str, Any]]) -> List[Tuple[str, str, str]]:
    """Retourne [(code, gravité, message)]."""
    issues: List[Tuple[str, str, str]] = []
    missing = [f for f in REQUIRED_FIELDS if f not in ex]
    if missing:
        issues.append(("SCHEMA", "haute", f"champs manquants : {missing}"))
        return issues
    msgs = ex["messages"]
    roles = [m["role"] for m in msgs]
    if roles[0] != "system" or roles[1:] != ["user", "assistant"] * ((len(roles) - 1) // 2) or len(roles) % 2 == 0:
        issues.append(("ROLES", "haute", f"séquence de rôles invalide : {roles}"))
    if ex["n_user_turns"] != roles.count("user"):
        issues.append(("TURNS", "haute", "n_user_turns incohérent"))
    if any(not m["content"].strip() for m in msgs):
        issues.append(("VIDE", "haute", "message vide"))
    if ex["language"] not in LANGUAGES:
        issues.append(("LANGUE", "haute", f"langue inconnue {ex['language']}"))
    answer = msgs[-1]["content"]
    prompt = " ".join(m["content"] for m in msgs[:-1])
    invented = numbers_in(answer) - numbers_in(prompt)
    if invented:
        issues.append(("NOMBRE", "haute", f"nombres absents du prompt : {sorted(invented)}"))
    claim_text = answer.replace("obtenir une information vérifiée", "")  # invitation à vérifier, pas une affirmation
    if VERIFIED_CLAIM.search(claim_text) and "non vérifié" not in answer:
        issues.append(("VERIFIE", "haute", "la réponse présente une information comme vérifiée"))
    # Sources
    if ex["answer_source"] == "verbatim_corpus":
        if not ex["source_refs"]:
            issues.append(("SOURCE", "haute", "source_refs vide pour une réponse ancrée"))
        for ref in ex["source_refs"]:
            doc = corpus_by_id.get(ref.get("document_id"))
            if not doc:
                issues.append(("SOURCE", "haute", f"document inconnu {ref.get('document_id')}"))
                continue
            if ref.get("source_url") != doc.get("source_url"):
                issues.append(("SOURCE", "haute", f"URL différente du corpus pour {doc['document_id']}"))
            if ref.get("statut_verification") != doc.get("statut_verification"):
                issues.append(("SOURCE", "haute", f"statut différent du corpus pour {doc['document_id']}"))
            if f"[{doc['document_id']}]" not in answer:
                issues.append(("SOURCE", "moyenne", f"{doc['document_id']} non cité dans la réponse"))
            if doc["document_id"] not in ex["context_doc_ids"]:
                issues.append(("SOURCE", "haute", f"{doc['document_id']} absent du contexte"))
        if "non vérifié" not in answer:
            issues.append(("STATUT", "moyenne", "réponse ancrée sans mention « non vérifié »"))
        bullets = [l[2:] for l in answer.splitlines() if l.startswith("- ") and not l.startswith("- `[")]
        if bullets and max(len(b) for b in bullets) < 35:
            issues.append(("COURT", "basse", "réponse très courte (extrait < 35 caractères)"))
    pat = INTENT_EXPECTATIONS.get(ex["intent"])
    if pat and not re.search(pat, answer, re.IGNORECASE):
        issues.append(("INTENT", "moyenne", f"réponse sans marqueur attendu pour l'intention {ex['intent']}"))
    if ex["task"] == "comparison" and len(ex["target_doc_ids"]) != 2:
        issues.append(("COMPARAISON", "haute", "comparaison sans deux documents"))
    # Langue
    if ex["origin"] != "user_provided" and detect_language(_user_turns(ex)[-1]) != ex["language"]:
        issues.append(("DETECT", "info", f"détecteur heuristique : {detect_language(_user_turns(ex)[-1])}"))
    issues += [(f"LING:{c}", sev, msg) for c, sev, msg, _ in linguistic_flags(ex)]
    return issues


def linguistic_flags(ex: Dict[str, Any]) -> List[Tuple[str, str, str, str]]:
    out = []
    users = " || ".join(_user_turns(ex))
    assistant_openers = " || ".join(m["content"].split("\n", 1)[0] for m in ex["messages"] if m["role"] == "assistant")
    masculine = bool(MASCULINE_HINT.search(users)) or any(
        MASCULINE_HINT.search(d) for d in ex.get("target_doc_ids", []) if d.startswith(("ingenierie", "master", "mastere")))
    for r in LINGUISTIC_RULES:
        if ex["language"] not in r.languages:
            continue
        if r.needs_masculine and not masculine:
            continue
        if r.only_intents and ex.get("intent") not in r.only_intents:
            continue
        text = users if r.where == "user" else (assistant_openers if r.where == "assistant" else f"{users} || {assistant_openers}")
        m = re.search(r.pattern, text, re.IGNORECASE)
        if m:
            out.append((r.code, r.severity, f"{r.category} : {r.explanation}", m.group(0)))
    return out


def near_duplicates(splits: Dict[str, List[Dict[str, Any]]], threshold: float = 0.9):
    """Paires de conversations très similaires ENTRE splits (risque de fuite) et DANS un split entre groupes."""
    items = []
    for s in SPLITS:
        for ex in splits[s]:
            q = " || ".join(_user_turns(ex))
            items.append((s, ex["group_id"], ex["id"], q, _shingles(q)))
    cross, within = [], 0
    by_split = defaultdict(list)
    for it in items:
        by_split[it[0]].append(it)
    for a, b in (("train", "validation"), ("train", "test"), ("validation", "test")):
        for x in by_split[a]:
            for y in by_split[b]:
                if abs(len(x[4]) - len(y[4])) > 0.25 * max(len(x[4]), len(y[4])):
                    continue
                j = _jaccard(x[4], y[4])
                if j >= threshold:
                    cross.append({"split_a": a, "id_a": x[2], "split_b": b, "id_b": y[2], "jaccard": round(j, 3),
                                  "question_a": x[3], "question_b": y[3]})
    return sorted(cross, key=lambda r: -r["jaccard"])


def stratified_samples(splits, n_per_lang: int = 30, seed: int = 7) -> Dict[str, List[Dict[str, Any]]]:
    rng = random.Random(seed)
    allx = [e for s in SPLITS for e in splits[s]]
    out = {}
    for lang in LANGUAGES:
        buckets = defaultdict(list)
        for e in sorted((e for e in allx if e["language"] == lang), key=lambda e: e["id"]):
            buckets[(e["task"], e["noise"])].append(e)
        for b in buckets.values():
            rng.shuffle(b)
        picked: List[Dict[str, Any]] = []
        keys = sorted(buckets, key=str)
        while len(picked) < n_per_lang and any(buckets[k] for k in keys):
            for k in keys:
                if buckets[k] and len(picked) < n_per_lang:
                    picked.append(buckets[k].pop())
        out[lang] = picked
    return out


def run_audit(out_dir: Path, corpus: List[Dict[str, Any]], sa32_ids: Sequence[str]) -> Dict[str, Any]:
    splits = load_v2(out_dir)
    corpus_by_id = {d["document_id"]: d for d in corpus}
    allx = [e for s in SPLITS for e in splits[s]]
    per_ex = {e["id"]: check_example(e, corpus_by_id) for e in allx}

    ids = [e["id"] for e in allx]
    exact_dupes = [k for k, v in Counter(normalize_for_key(" || ".join(f"{m['role']}:{m['content']}" for m in e["messages"]))
                                         for e in allx).items() if v > 1]
    groups = {s: {e["group_id"] for e in splits[s]} for s in SPLITS}
    convs = {s: {normalize_for_key(" || ".join(_user_turns(e))) for e in splits[s]} for s in SPLITS}
    ctx_train = {d for e in splits["train"] for d in e["context_doc_ids"]}
    eval_docs = {d for s in ("validation", "test") for e in splits[s] for d in e["target_doc_ids"] + e["context_doc_ids"]}
    leakage = {
        "groupes_partages": sorted({g for a, b in (("train", "validation"), ("train", "test"), ("validation", "test"))
                                    for g in groups[a] & groups[b]}),
        "conversations_identiques": sum(len(convs[a] & convs[b]) for a, b in (("train", "validation"), ("train", "test"),
                                                                            ("validation", "test"))),
        "docs_eval_dans_contexte_train": sorted(eval_docs & ctx_train),
        "sa32_dans_train": sorted(set(sa32_ids) & set(ids)),
    }
    cross = near_duplicates(splits)
    answer_reuse = Counter(e["messages"][-1]["content"] for e in allx)
    lang_split = {s: Counter(e["language"] for e in splits[s]) for s in SPLITS}
    sev = Counter(sv for iss in per_ex.values() for _, sv, _ in iss)
    codes = Counter(c for iss in per_ex.values() for c, _, _ in iss)
    return {
        "splits": splits, "per_example": per_ex, "leakage": leakage, "near_duplicates_cross_split": cross,
        "exact_duplicates": len(exact_dupes), "unique_ids": len(set(ids)) == len(ids),
        "answer_reuse_max": max(answer_reuse.values()), "unique_answers": len(answer_reuse),
        "lang_split": lang_split, "severity_counts": dict(sev), "issue_codes": dict(codes),
        "total": len(allx), "corpus_size": len(corpus),
        "corpus_unverified": sum(1 for d in corpus if str(d.get("statut_verification", "")).startswith("non")),
    }


# ---------------------------------------------------------------------------
# Écriture des livrables
# ---------------------------------------------------------------------------
def write_qc_csv(audit: Dict[str, Any], path: Path) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "split", "langue", "tâche", "intention", "origine", "faute_volontaire", "tours",
                    "nb_sources", "gravité_max", "problèmes", "question_finale"])
        order = {"haute": 3, "moyenne": 2, "basse": 1, "info": 0}
        for s in SPLITS:
            for e in audit["splits"][s]:
                iss = audit["per_example"][e["id"]]
                worst = max((i[1] for i in iss), key=lambda x: order[x], default="")
                w.writerow([e["id"], s, e["language"], e["task"], e["intent"], e["origin"], e["noise"] == "typo",
                            e["n_user_turns"], len(e["source_refs"]), worst,
                            " | ".join(f"{c}: {m}" for c, _, m in iss), _user_turns(e)[-1]])


def write_human_validation(audit: Dict[str, Any], path: Path) -> int:
    """Une ligne par formulation distincte (ar_tn / arabizi / mixed), priorisée."""
    rows: Dict[str, Dict[str, Any]] = {}
    prio = {"haute": 1, "moyenne": 2, "basse": 3}
    for s in SPLITS:
        for e in audit["splits"][s]:
            if e["language"] == "fr" or e["origin"] == "user_provided":
                continue
            flags = linguistic_flags(e)
            for q in _user_turns(e):
                key = (e["language"], q)
                row = rows.setdefault(str(key), {
                    "priorité": 4, "langue": e["language"], "formulation": q, "règles_déclenchées": set(),
                    "nb_exemples": 0, "exemple_id": e["id"], "faute_volontaire": e["noise"] == "typo",
                    "verdict_natif (ok / à corriger / à supprimer)": "", "correction": "", "relecteur": ""})
                row["nb_exemples"] += 1
                for code, sev, _, match in flags:
                    if match.lower() in q.lower() or code.startswith("GENRE"):
                        row["règles_déclenchées"].add(code)
                        row["priorité"] = min(row["priorité"], prio[sev])
    out = sorted(rows.values(), key=lambda r: (r["priorité"], -r["nb_exemples"], r["langue"], r["formulation"]))
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0].keys()))
        w.writeheader()
        for r in out:
            r = dict(r, **{"règles_déclenchées": ", ".join(sorted(r["règles_déclenchées"]))})
            w.writerow(r)
    return len(out)


def write_samples(samples: Dict[str, List[Dict[str, Any]]], md_path: Path, jsonl_path: Path) -> None:
    with jsonl_path.open("w", encoding="utf-8") as fh:
        for lang in LANGUAGES:
            for e in samples[lang]:
                fh.write(json.dumps({k: e[k] for k in ("id", "split", "language", "task", "intent", "noise",
                                                        "source_refs", "messages")}, ensure_ascii=False) + "\n")
    L = ["# Échantillon de contrôle — 30 exemples par langue", "",
         "Tirage stratifié par tâche et par présence de fautes (graine 7). Le prompt système (règles + contexte) "
         "est omis pour la lisibilité. Les sources sont toutes au statut `non_verifie`.", ""]
    for lang in LANGUAGES:
        L += [f"## {LANGUAGE_LABELS[lang]} ({len(samples[lang])} exemples)", ""]
        for i, e in enumerate(samples[lang], 1):
            L.append(f"### {i}. `{e['id']}` — {e['task']} / {e['intent']} ({e['split']}"
                     f"{', faute volontaire' if e['noise'] == 'typo' else ''})")
            for m in e["messages"][1:]:
                who = "**Q :**" if m["role"] == "user" else "**R :**"
                L.append(f"{who} " + m["content"].replace("\n", "  \n"))
                L.append("")
            if e["source_refs"]:
                L.append("Sources : " + ", ".join(f"`{r['document_id']}` ({r['statut_verification']})" for r in e["source_refs"]))
            L.append("")
    md_path.write_text("\n".join(L), encoding="utf-8")


def verdict(audit: Dict[str, Any], n_human: int) -> Tuple[str, List[str]]:
    reasons = []
    sev = audit["severity_counts"]
    lk = audit["leakage"]
    if sev.get("haute", 0):
        reasons.append(f"{sev['haute']} problèmes de gravité haute")
    if lk["groupes_partages"] or lk["conversations_identiques"] or lk["docs_eval_dans_contexte_train"] or lk["sa32_dans_train"]:
        reasons.append("fuite entre splits")
    if audit["exact_duplicates"]:
        reasons.append(f"{audit['exact_duplicates']} doublons exacts")
    if n_human:
        reasons.append(f"{n_human} formulations derja/Arabizi/mixtes jamais relues par un locuteur natif")
    status = "À CORRIGER AVANT ENTRAÎNEMENT" if any("haute" in r or "fuite" in r or "doublons" in r for r in reasons) \
        else ("VALIDÉ TECHNIQUEMENT — VALIDATION LINGUISTIQUE HUMAINE REQUISE" if n_human else "VALIDÉ")
    return status, reasons


def render_markdown(audit: Dict[str, Any], stats: Dict[str, Any], n_human: int, ling_summary: List[Dict[str, Any]]) -> str:
    status, reasons = verdict(audit, n_human)
    lk = audit["leakage"]
    L = ["# Audit du dataset v2 — SmartCampus AI", "",
         "Audit automatique (`tools/audit_dataset_v2.py`). Aucune donnée n'est modifiée. "
         f"Les {audit['corpus_size']} documents du corpus ont tous le statut `non_verifie` : aucune réponse "
         "n'est présentée comme officiellement vérifiée.", "",
         f"## Verdict : **{status}**", ""]
    L += [f"- {r}" for r in reasons] + [""]
    L += ["## 1. Cohérence et répartition", "",
          f"- Exemples : **{audit['total']}** ; identifiants uniques : {'oui' if audit['unique_ids'] else 'NON'} ; "
          f"doublons exacts : {audit['exact_duplicates']}.",
          f"- Répartition : " + ", ".join(f"{s} {len(audit['splits'][s])} ({len(audit['splits'][s]) / audit['total']:.1%})"
                                         for s in SPLITS) + " — cible 80/10/10, écart dû aux groupes indivisibles.",
          f"- Réponses distinctes : {audit['unique_answers']} ; une même réponse est réutilisée au plus "
          f"{audit['answer_reuse_max']} fois (paraphrases × fautes) → risque de sur-apprentissage, d'où 1 époque recommandée.", "",
          "| Langue | train | validation | test |", "|---|---|---|---|"]
    for lang in LANGUAGES:
        L.append(f"| {LANGUAGE_LABELS[lang]} | " + " | ".join(str(audit["lang_split"][s].get(lang, 0)) for s in SPLITS) + " |")
    L += ["", "## 2. Fuites entre splits", "",
          f"- Groupes partagés : {len(lk['groupes_partages'])} ; conversations identiques : {lk['conversations_identiques']} ; "
          f"documents d'évaluation dans un contexte d'entraînement : {len(lk['docs_eval_dans_contexte_train'])} ; "
          f"SA-32 dans l'entraînement : {len(lk['sa32_dans_train'])}.",
          f"- Paires de conversations très similaires (Jaccard trigrammes ≥ 0,9) entre splits : "
          f"**{len(audit['near_duplicates_cross_split'])}**. Elles partagent un même gabarit mais portent sur des "
          "documents différents (réponses différentes) : ce n'est pas une fuite de contenu, mais le modèle verra en test "
          "des tournures connues. À interpréter comme un test de *généralisation à de nouveaux documents*, "
          "pas à de nouvelles formulations.", ""]
    for r in audit["near_duplicates_cross_split"][:8]:
        L.append(f"  - {r['jaccard']} : « {r['question_a'][:70]} » ({r['split_a']}) ↔ « {r['question_b'][:70]} » ({r['split_b']})")
    L += ["", "## 3. Contrôles par exemple", "",
          "| Gravité | Occurrences |", "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(audit["severity_counts"].items())]
    L += ["", "| Code | Occurrences |", "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(audit["issue_codes"].items(), key=lambda x: -x[1])]
    L += ["", "Codes : NOMBRE = nombre absent du prompt ; SOURCE = référence invalide ; STATUT = mention « non vérifié » "
          "absente ; INTENT = réponse sans marqueur de l'intention ; DETECT = désaccord du détecteur heuristique "
          "(informatif) ; LING:* = règle linguistique (§4).", ""]
    L += ["## 4. Contrôle linguistique (automatique — pas une validation native)", "",
          "| Règle | Gravité | Catégorie | Exemples touchés | Formulation repérée | Suggestion |", "|---|---|---|---|---|---|"]
    for r in ling_summary:
        L.append(f"| {r['code']} | {r['severity']} | {r['category']} | {r['count']} | {r['example']} | {r['suggestion']} |")
    L += ["", f"- **{n_human} formulations distinctes** en graphie arabe, Arabizi ou mixte nécessitent une validation "
          "humaine : `human_validation_required.csv` (triées par priorité).",
          "- Choix de conception à faire valider : les réponses ar_tn / arabizi / mixed ont une **phrase d'introduction en "
          "derja** mais un **corps en français** (extraits officiels non traduits, pour ne pas introduire d'erreur de "
          "traduction). Le modèle apprendra donc à répondre surtout en français aux questions en derja.",
          "- Le détecteur de langue est une heuristique : ses désaccords (code DETECT) ne sont pas des erreurs d'étiquette.", ""]
    if stats.get("tokens"):
        t = stats["tokens"]
        L += ["## 5. Longueurs", "", f"p50 = {t['p50']}, p95 = {t['p95']}, max = {t['max']} tokens ; "
              f"{t['share_le_1024']:.1%} ≤ 1 024 tokens.", ""]
    L += ["## Livrables de l'audit", "",
          "- `audit_report.html` : rapport consultable avec exemples",
          "- `qc_examples.csv` : une ligne par exemple, problèmes et gravité",
          "- `samples_30_per_language.md` / `.jsonl` : 120 exemples lisibles",
          "- `human_validation_required.csv` : formulations à faire valider par un locuteur natif",
          "- `linguistic_rules.csv` : règles appliquées et explications", ""]
    return "\n".join(L)


def linguistic_summary(audit: Dict[str, Any]) -> List[Dict[str, Any]]:
    counts: Counter = Counter()
    examples: Dict[str, str] = {}
    for s in SPLITS:
        for e in audit["splits"][s]:
            for code, _, _, match in linguistic_flags(e):
                counts[code] += 1
                examples.setdefault(code, match)
    by_code = {r.code: r for r in LINGUISTIC_RULES}
    return [{"code": c, "severity": by_code[c].severity, "category": by_code[c].category, "count": n,
             "example": examples[c], "suggestion": by_code[c].suggestion, "explanation": by_code[c].explanation}
            for c, n in sorted(counts.items(), key=lambda x: ({"haute": 0, "moyenne": 1, "basse": 2}[by_code[x[0]].severity], -x[1]))]


def write_rules_csv(path: Path) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["code", "langues", "gravité", "catégorie", "motif", "explication", "suggestion"])
        for r in LINGUISTIC_RULES:
            w.writerow([r.code, ",".join(r.languages), r.severity, r.category, r.pattern, r.explanation, r.suggestion])


_CSS = """
:root{--bg:#fafaf8;--fg:#1d1d1b;--muted:#66655f;--card:#fff;--line:#e3e1da;--accent:#2a5bd7;--bad:#b42318;--warn:#a15c07;--ok:#17703b}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--fg:#ecebe6;--muted:#a3a29b;--card:#1f1f1d;--line:#34332f;--accent:#7aa2ff;--bad:#ff8a80;--warn:#ffc46b;--ok:#6fd49a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:1100px;margin:0 auto;padding:24px 16px 64px}h1{font-size:26px}h2{margin-top:36px;border-bottom:1px solid var(--line);padding-bottom:6px}
table{border-collapse:collapse;width:100%;margin:12px 0;font-size:14px;display:block;overflow-x:auto}th,td{border:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
th{background:var(--card)}.verdict{padding:12px 16px;border-radius:8px;background:var(--card);border:1px solid var(--line);font-weight:600}
.tag{display:inline-block;padding:1px 7px;border-radius:10px;font-size:12px;border:1px solid var(--line);margin-right:4px}
.haute{color:var(--bad)}.moyenne{color:var(--warn)}.basse,.info{color:var(--muted)}
details{background:var(--card);border:1px solid var(--line);border-radius:8px;margin:8px 0;padding:8px 12px}summary{cursor:pointer}
.q{margin:8px 0 2px;font-weight:600}.a{white-space:pre-wrap;margin:0 0 8px;padding:8px;border-left:3px solid var(--accent);background:var(--bg)}
[dir=auto]{unicode-bidi:plaintext}.muted{color:var(--muted)}nav a{margin-right:12px;color:var(--accent)}
"""


def render_html(audit: Dict[str, Any], samples: Dict[str, List[Dict[str, Any]]], ling_summary, n_human: int) -> str:
    esc = lambda s: html.escape(str(s))  # noqa: E731
    status, reasons = verdict(audit, n_human)
    lk = audit["leakage"]
    P = [f"<!doctype html><html lang='fr'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
         f"<title>Audit dataset v2</title><style>{_CSS}</style></head><body><main>",
         "<h1>Audit du dataset v2 — SmartCampus AI</h1>",
         f"<p class='muted'>{audit['total']} exemples. Corpus : {audit['corpus_unverified']}/{audit['corpus_size']} documents "
         "au statut <code>non_verifie</code> — aucune réponse n'est officiellement vérifiée. Contrôle linguistique automatique : "
         "aucune validation par un locuteur natif n'a été réalisée.</p>",
         f"<div class='verdict'>Verdict : {esc(status)}<ul>" + "".join(f"<li>{esc(r)}</li>" for r in reasons) + "</ul></div>",
         "<nav><a href='#rep'>Répartition</a><a href='#fuites'>Fuites</a><a href='#ling'>Linguistique</a>"
         + "".join(f"<a href='#{l}'>{esc(LANGUAGE_LABELS[l])}</a>" for l in LANGUAGES) + "</nav>",
         "<h2 id='rep'>Répartition</h2><table><tr><th>Langue</th>" + "".join(f"<th>{s}</th>" for s in SPLITS) + "</tr>"]
    for lang in LANGUAGES:
        P.append(f"<tr><td>{esc(LANGUAGE_LABELS[lang])}</td>" + "".join(f"<td>{audit['lang_split'][s].get(lang, 0)}</td>" for s in SPLITS) + "</tr>")
    P.append("</table><table><tr><th>Gravité</th><th>Occurrences</th></tr>" +
             "".join(f"<tr><td class='{k}'>{k}</td><td>{v}</td></tr>" for k, v in sorted(audit["severity_counts"].items())) + "</table>")
    P.append(f"<h2 id='fuites'>Fuites</h2><p>Groupes partagés : {len(lk['groupes_partages'])} · conversations identiques : "
             f"{lk['conversations_identiques']} · documents d'évaluation en contexte train : {len(lk['docs_eval_dans_contexte_train'])} · "
             f"SA-32 en train : {len(lk['sa32_dans_train'])} · paires très similaires entre splits (même gabarit, autre document) : "
             f"{len(audit['near_duplicates_cross_split'])}</p>")
    P.append("<h2 id='ling'>Contrôle linguistique</h2><table><tr><th>Règle</th><th>Gravité</th><th>Catégorie</th><th>Exemples</th>"
             "<th>Repéré</th><th>Explication</th><th>Suggestion</th></tr>")
    for r in ling_summary:
        P.append(f"<tr><td>{esc(r['code'])}</td><td class='{r['severity']}'>{esc(r['severity'])}</td><td>{esc(r['category'])}</td>"
                 f"<td>{r['count']}</td><td dir='auto'>{esc(r['example'])}</td><td>{esc(r['explanation'])}</td><td dir='auto'>{esc(r['suggestion'])}</td></tr>")
    P.append(f"</table><p>{n_human} formulations à valider par un locuteur natif : <code>human_validation_required.csv</code>.</p>")
    for lang in LANGUAGES:
        P.append(f"<h2 id='{lang}'>{esc(LANGUAGE_LABELS[lang])} — {len(samples[lang])} exemples</h2>")
        for e in samples[lang]:
            iss = audit["per_example"][e["id"]]
            tags = "".join(f"<span class='tag {sv}'>{esc(c)}</span>" for c, sv, _ in iss if sv != "info")
            P.append(f"<details><summary><b>{esc(e['task'])}</b> · {esc(e['intent'])} · {esc(e['split'])}"
                     f"{' · faute volontaire' if e['noise'] == 'typo' else ''} {tags}<br><span class='muted' dir='auto'>"
                     f"{esc(_user_turns(e)[-1])}</span></summary>")
            for m in e["messages"][1:]:
                cls = "q" if m["role"] == "user" else "a"
                P.append(f"<div class='{cls}' dir='auto'>{'Q : ' if cls == 'q' else ''}{esc(m['content'])}</div>")
            if e["source_refs"]:
                P.append("<p class='muted'>Sources : " + ", ".join(
                    f"<a href='{esc(r['source_url'])}'>{esc(r['document_id'])}</a> ({esc(r['statut_verification'])})"
                    for r in e["source_refs"]) + "</p>")
            if iss:
                P.append("<ul>" + "".join(f"<li class='{sv}'>{esc(c)} — {esc(m)}</li>" for c, sv, m in iss) + "</ul>")
            P.append("</details>")
    P.append("</main></body></html>")
    return "\n".join(P)
