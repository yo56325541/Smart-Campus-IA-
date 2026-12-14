"""Tâche 11 : comparaison matière par matière entre le relevé du candidat et le programme visé.

Référentiel : les matières de la formation dans la table `courses` (code, semestre, crédits ECTS, heures de cours et
de TD). Les matières exigées sont celles des semestres qui précèdent le niveau demandé (entrée en 2e année : S1 et
S2). Pour une entrée en 1re année, ou un niveau non reconnu, toutes les matières servent de référence (indiqué).

Pour chaque matière exigée, la meilleure matière du relevé (appariement un à un) est cherchée :
- similarité des intitulés : embeddings du RAG (qwen3-embedding) quand ils sont disponibles, sinon recouvrement
  des mots ; seuils mesurés sur des paires d'intitulés (voir SEMANTIC_*) ;
- volume : rapport heures du candidat / heures du programme, ou crédits / crédits ;
- note : une matière non validée (note < 10) ne couvre pas la matière exigée.

Statut : « equivalente » (intitulé très proche, volume suffisant, note ≥ 10), « partielle » (intitulé proche, ou
volume insuffisant ou inconnu, ou note < 10), « manquante ». Taux de couverture = crédits couverts (1 pour une
équivalente, 0,5 pour une partielle) / crédits exigés. Le résultat est une aide à la décision de la commission.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import llm_nlu as nlu
from .config import settings
from .equivalence_analysis import parse_level
from .models import Course, Program

logger = logging.getLogger("smartcampus.subject_matching")

# Seuils sur la similarité cosinus qwen3-embedding (mesurés sur 14 paires d'intitulés : même matière 0,87–0,97 ;
# matière proche 0,79–0,85 ; sans rapport 0,46–0,68)
SEMANTIC_SAME, SEMANTIC_CLOSE = 0.85, 0.75
# Seuils sur le recouvrement des mots (secours sans embeddings)
LEXICAL_SAME, LEXICAL_CLOSE = 0.6, 0.34
VOLUME_MIN_RATIO = 0.8
PASS_GRADE = 10.0

DISCLAIMER = ("Comparaison automatique et indicative : elle aide la commission mais ne vaut pas décision. "
              "L'équivalence est accordée ou refusée par un responsable de l'établissement.")
_STOP = {"de", "des", "du", "la", "le", "les", "et", "en", "a", "au", "aux", "d", "l", "pour", "the", "of", "and",
         "to", "in", "introduction", "initiation", "fondamentaux", "bases", "base", "notions", "cours", "module"}


def _year_of(semester: str) -> Optional[int]:
    m = re.search(r"(\d+)", semester or "")
    return (int(m.group(1)) + 1) // 2 if m else None


def _requested_year(requested_level: str) -> Optional[int]:
    level = parse_level(requested_level or "")
    m = re.search(r"(\d)$", level or "")
    return int(m.group(1)) if m else None


def required_courses(program: Program, requested_level: str) -> Tuple[List[Course], str]:
    courses = sorted(program.courses, key=lambda c: (c.semester or "", c.code or ""))
    year = _requested_year(requested_level)
    if year and year > 1:
        before = [c for c in courses if (_year_of(c.semester) or 99) < year]
        if before:
            return before, f"matières des années 1 à {year - 1} (semestres {', '.join(sorted({c.semester for c in before}))})"
    return courses, "toutes les matières de la formation (niveau d'entrée en 1re année ou non reconnu)"


def _tokens(text: str) -> set:
    words = re.findall(r"[a-z0-9]+", nlu.normalize(text))
    return {w[:-1] if len(w) > 4 and w.endswith("s") else w for w in words if w not in _STOP and len(w) > 1}


def lexical_similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / min(len(ta), len(tb)) if min(len(ta), len(tb)) <= 2 else len(ta & tb) / len(ta | tb)


def _semantic_matrix(left: Sequence[str], right: Sequence[str]):
    """Cosinus entre intitulés (embeddings du RAG). None si le service d'embeddings n'est pas Ollama ou échoue."""
    if (settings.embedding_backend or "").lower() != "ollama" or not left or not right:
        return None
    try:
        import numpy as np
        from .embeddings import get_embedder
        emb = get_embedder()
        a = np.asarray(emb.embed_documents(list(left)), dtype=float)
        b = np.asarray(emb.embed_documents(list(right)), dtype=float)
        a /= np.linalg.norm(a, axis=1, keepdims=True) + 1e-9
        b /= np.linalg.norm(b, axis=1, keepdims=True) + 1e-9
        return a @ b.T
    except Exception as exc:
        logger.warning(f"Embeddings indisponibles pour la comparaison des matières ({exc}) : recouvrement des mots.")
        return None


def _level(sim_sem: Optional[float], sim_lex: float) -> str:
    """« same », « close » ou « none », en prenant le meilleur des deux signaux."""
    rank = {"none": 0, "close": 1, "same": 2}
    lex = "same" if sim_lex >= LEXICAL_SAME else "close" if sim_lex >= LEXICAL_CLOSE else "none"
    if sim_sem is None:
        return lex
    sem = "same" if sim_sem >= SEMANTIC_SAME else "close" if sim_sem >= SEMANTIC_CLOSE else "none"
    return max(sem, lex, key=lambda x: rank[x])


def _ratio(candidate: Optional[float], reference: Optional[float]) -> Optional[float]:
    if candidate is None or not reference:
        return None
    return round(float(candidate) / float(reference), 2)


def compare(program: Program, requested_level: str, subjects: List[Dict[str, Any]]) -> Dict[str, Any]:
    courses, scope = required_courses(program, requested_level)
    subjects = [s for s in subjects if s.get("name")]
    names = [s["name"] for s in subjects]
    labels = [f"{c.name}. {c.description or ''}".strip() for c in courses]
    sem = _semantic_matrix([c.name for c in courses], names)
    method = "embeddings qwen3-embedding + recouvrement des mots" if sem is not None else "recouvrement des mots"

    # Toutes les paires candidates, puis appariement un à un (meilleure similarité d'abord)
    pairs = []
    for i, c in enumerate(courses):
        for j, s in enumerate(subjects):
            lex = max(lexical_similarity(c.name, s["name"]), lexical_similarity(labels[i], s["name"]) * 0.9)
            ss = float(sem[i, j]) if sem is not None else None
            level = _level(ss, lex)
            if level != "none":
                pairs.append((2 if level == "same" else 1, ss if ss is not None else lex, i, j, ss, lex, level))
    pairs.sort(key=lambda p: (p[0], p[1]), reverse=True)
    used_c, used_s, best = set(), set(), {}
    for _, _, i, j, ss, lex, level in pairs:
        if i in used_c or j in used_s:
            continue
        used_c.add(i)
        used_s.add(j)
        best[i] = (j, ss, lex, level)

    matrix, credits_required, credits_covered = [], 0.0, 0.0
    for i, c in enumerate(courses):
        course_hours = (c.hours_lectures or 0) + (c.hours_tutorials or 0)
        course_credits = float(c.credits_ects or 0)
        credits_required += course_credits
        row = {"course_code": c.code, "course_name": c.name, "semester": c.semester, "course_credits": course_credits,
               "course_hours": course_hours, "status": "manquante", "candidate_subject": None, "similarity": None,
               "hours_ratio": None, "credits_ratio": None, "grade": None, "notes": []}
        if i in best:
            j, ss, lex, level = best[i]
            s = subjects[j]
            hours_ratio, credits_ratio = _ratio(s.get("hours"), course_hours), _ratio(s.get("credits"), course_credits)
            ratios = [r for r in (hours_ratio, credits_ratio) if r is not None]
            volume_ok = (max(ratios) >= VOLUME_MIN_RATIO) if ratios else None
            grade = s.get("grade")
            notes = []
            if level != "same":
                notes.append("intitulé proche mais différent : contenu à vérifier")
            if volume_ok is None:
                notes.append("volume horaire et crédits non renseignés")
            elif not volume_ok:
                notes.append(f"volume inférieur à {int(VOLUME_MIN_RATIO * 100)} % de celui du programme")
            if grade is not None and grade < PASS_GRADE:
                notes.append(f"matière non validée (note {grade:g}/20)")
            status = "equivalente" if (level == "same" and volume_ok and (grade is None or grade >= PASS_GRADE)) \
                else "partielle"
            if grade is None and status == "equivalente":
                notes.append("note non renseignée")
            row.update(status=status, candidate_subject=s["name"],
                       similarity=round(ss if ss is not None else lex, 3), hours_ratio=hours_ratio,
                       credits_ratio=credits_ratio, grade=grade, notes=notes)
            credits_covered += course_credits * (1.0 if status == "equivalente" else 0.5)
        matrix.append(row)

    reference = {"program": program.slug, "program_name": program.name, "courses_in_catalog": len(program.courses),
                 "courses_compared": len(courses), "scope": scope,
                 "source": "matières de la formation enregistrées dans le catalogue (table courses) ; aucun "
                           "document officiel n'y est rattaché"}
    warnings = []
    if len(courses) < 6:
        warnings.append(f"Référentiel limité : le catalogue ne compte que {len(courses)} matière(s) pour ce "
                        f"périmètre ; la comparaison ne couvre pas tout le programme officiel.")
    if not subjects:
        warnings.append("Aucune matière dans le relevé : comparaison impossible.")
    rate = round(credits_covered / credits_required, 3) if credits_required else None
    return {
        "reference": reference,
        "requested_level": requested_level,
        "method": method,
        "thresholds": {"semantic_same": SEMANTIC_SAME, "semantic_close": SEMANTIC_CLOSE,
                       "lexical_same": LEXICAL_SAME, "lexical_close": LEXICAL_CLOSE,
                       "volume_min_ratio": VOLUME_MIN_RATIO, "pass_grade": PASS_GRADE},
        "matrix": matrix,
        "summary": {"equivalentes": sum(r["status"] == "equivalente" for r in matrix),
                    "partielles": sum(r["status"] == "partielle" for r in matrix),
                    "manquantes": sum(r["status"] == "manquante" for r in matrix)},
        "coverage": {"credits_required": round(credits_required, 1), "credits_covered": round(credits_covered, 1),
                     "rate": rate},
        "missing_subjects": [r["course_name"] for r in matrix if r["status"] == "manquante"],
        "partial_subjects": [r["course_name"] for r in matrix if r["status"] == "partielle"],
        "unmatched_candidate_subjects": [s["name"] for j, s in enumerate(subjects) if j not in used_s],
        "warnings": warnings,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "disclaimer": DISCLAIMER,
    }
