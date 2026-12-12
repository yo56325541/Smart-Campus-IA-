"""Pré-analyse des équivalences académiques (SA-69) — règles et tables de correspondance, sans LLM.

Compare le diplôme d'origine du candidat au programme visé :
1. niveau d'entrée habituel pour ce diplôme (table de correspondance) vs niveau demandé et niveau du programme ;
2. proximité de domaine (mêmes familles de mots que le moteur d'orientation) entre le diplôme et le programme ;
3. pays d'obtention (diplôme étranger : vérifications supplémentaires).
Le résultat est indicatif : la décision appartient toujours à la commission de l'établissement.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from . import llm_nlu as nlu
from .models import Program

DISCLAIMER = ("Pré-analyse automatique et indicative, établie à partir de règles générales : elle ne vaut pas "
              "décision. L'équivalence est accordée ou refusée par la commission de l'établissement, après "
              "examen du dossier complet (relevés de notes, programme suivi).")

# Niveaux comparables : rang croissant
LEVELS = {"L1": 1, "L2": 2, "L3": 3, "M1": 4, "M2": 5, "ING1": 4, "ING2": 5, "ING3": 6, "PREPA1": 1, "PREPA2": 2}
LEVEL_LABELS = {"L1": "1re année de licence", "L2": "2e année de licence", "L3": "3e année de licence",
                "M1": "1re année de master", "M2": "2e année de master", "ING1": "1re année du cycle ingénieur",
                "ING2": "2e année du cycle ingénieur", "ING3": "3e année du cycle ingénieur",
                "PREPA1": "1re année de prépa", "PREPA2": "2e année de prépa"}

# Diplôme d'origine → niveau d'entrée habituellement envisageable (table de correspondance générale)
DIPLOMA_TABLE: List[Tuple[re.Pattern, str, str]] = [
    (re.compile(r"\b(master|mastere|msc|m2)\b"), "M2", "un master"),
    (re.compile(r"\b(m1|maitrise)\b"), "M2", "une maîtrise ou un M1"),
    (re.compile(r"\bingenieur\b|diplome d'?ingenieur"), "M2", "un diplôme d'ingénieur"),
    (re.compile(r"licence|bachelor|\bl3\b|\blmd\b"), "M1", "une licence"),
    (re.compile(r"\b(bts|dut|btp|bts\w*|deug|l2|2e annee|deuxieme annee)\b"), "L3", "un bac+2"),
    (re.compile(r"(cycle )?prepa(ratoire)?|\bcpge\b"), "ING1", "un cycle préparatoire"),
    (re.compile(r"\b(l1|1re annee|premiere annee)\b"), "L2", "un bac+1"),
    (re.compile(r"\bbac(calaureat)?\b"), "L1", "un baccalauréat"),
]


def parse_level(text: str) -> Optional[str]:
    """« 1ère année Cycle Ingénieur » → ING1, « L2 » → L2, « 1re année master » → M1…"""
    n = nlu.normalize(text)
    year = None
    m = re.search(r"\b([1-5])\s*(?:e|er|ere|eme|re|ème|ère)?\b", n) or re.search(r"\b(premiere|deuxieme|troisieme)\b", n)
    if m:
        year = {"premiere": 1, "deuxieme": 2, "troisieme": 3}.get(m.group(1), None) or int(m.group(1))
    direct = re.search(r"\b(l[1-3]|m[12]|ing[1-3])\b", n)
    if direct:
        return direct.group(1).upper()
    if "ingenieur" in n or "ing " in n:
        return f"ING{year or 1}"
    if "master" in n or "mastere" in n:
        return f"M{min(year or 1, 2)}"
    if "prepa" in n:
        return f"PREPA{min(year or 1, 2)}"
    if "licence" in n or year:
        return f"L{min(year or 1, 3)}"
    return None


def _program_level(program: Program) -> str:
    return {"licence": "L1", "prepa": "PREPA1", "ingenierie": "ING1", "master": "M1"}.get(program.level, "L1")


def _domain_tags(text: str) -> Dict[str, List[str]]:
    from .orientation import _tags_in  # mêmes familles de mots que l'orientation
    return _tags_in(text)


def analyze(program: Program, source_diploma: str, source_institution: str, source_country: str,
            requested_level: str) -> Dict[str, Any]:
    reasons: List[str] = []
    checks: List[str] = ["Relevés de notes de toutes les années suivies",
                         "Programme détaillé (matières, volumes horaires, crédits) du diplôme d'origine"]
    score = 50
    norm = nlu.normalize(f"{source_diploma} {source_institution}")

    expected, family = None, None
    for pat, level, label in DIPLOMA_TABLE:
        if pat.search(norm):
            expected, family = level, label
            break
    requested = parse_level(requested_level)
    first = _program_level(program)

    # 1. Niveau
    if requested is None:
        reasons.append(f"Niveau demandé « {requested_level} » non reconnu : à préciser (ex. L2, 1re année ingénieur).")
        score -= 10
    else:
        same_track = requested[:2] == first[:2] or (requested.startswith("L") and first == "L1")
        if not same_track:
            reasons.append(f"Le niveau demandé ({LEVEL_LABELS.get(requested, requested)}) ne correspond pas au "
                           f"programme visé ({program.name}, niveau « {program.level} »).")
            score -= 25
    if expected and requested:
        gap = LEVELS.get(requested, 0) - LEVELS.get(expected, 0)
        if gap <= 0:
            reasons.append(f"Avec {family}, l'entrée en {LEVEL_LABELS.get(requested, requested)} est cohérente "
                           f"(niveau habituellement envisageable : {LEVEL_LABELS.get(expected, expected)}).")
            score += 20
        elif gap == 1:
            reasons.append(f"Le niveau demandé dépasse d'une année le niveau habituel avec {family} "
                           f"({LEVEL_LABELS.get(expected, expected)}) : à justifier par les crédits validés.")
            score -= 10
        else:
            reasons.append(f"Le niveau demandé dépasse nettement le niveau habituel avec {family} "
                           f"({LEVEL_LABELS.get(expected, expected)}).")
            score -= 30
    elif not expected:
        reasons.append("Diplôme d'origine non reconnu dans la table de correspondance : examen manuel nécessaire.")
        score -= 10

    # 2. Domaine
    program_tags = _domain_tags(f"{program.name} {program.description or ''} {program.careers or ''}")
    diploma_tags = _domain_tags(source_diploma)
    common = sorted(set(program_tags) & set(diploma_tags))
    if common:
        from .orientation import TAG_LABELS
        reasons.append("Domaine proche du programme visé : " + ", ".join(TAG_LABELS.get(t, t) for t in common) + ".")
        score += 20
    elif diploma_tags:
        reasons.append("Le domaine du diplôme d'origine semble différent de celui du programme : des matières "
                       "complémentaires pourraient être demandées.")
        score -= 15
    else:
        reasons.append("Domaine du diplôme d'origine non identifié à partir de son intitulé.")

    # 3. Pays
    country = nlu.normalize(source_country or "")
    if country and not re.search(r"tunisi|تونس", country):
        checks.append("Diplôme étranger : attestation d'équivalence ou de reconnaissance (à confirmer auprès "
                      "de l'administration)")
        score -= 5

    score = max(0, min(100, score))
    verdict = "favorable" if score >= 70 else "a_examiner" if score >= 40 else "defavorable"
    return {"verdict": verdict, "score": score, "expected_level": expected, "requested_level": requested,
            "reasons": reasons, "checks": checks, "disclaimer": DISCLAIMER}
