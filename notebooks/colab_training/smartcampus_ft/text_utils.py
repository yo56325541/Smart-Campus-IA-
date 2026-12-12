"""Normalisation, détection de langue (FR / Derja arabe / Arabizi / mixte) et métriques textuelles.

Règle d'or : la normalisation ne sert QU'À calculer des clés (déduplication, comparaison).
Le texte original des exemples n'est jamais réécrit.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from typing import Dict, List, Set

LANGUAGES = ("fr", "ar_tn", "arabizi", "mixed")
LANGUAGE_LABELS = {
    "fr": "Français",
    "ar_tn": "Arabe tunisien (graphie arabe)",
    "arabizi": "Arabizi (derja en lettres latines)",
    "mixed": "Mélange français / tunisien",
}

_AR_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭ]")
_AR_TATWEEL = "ـ"
_AR_CHAR = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿ]")
_LATIN_CHAR = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]")
_WORD = re.compile(r"[\w']+", re.UNICODE)
# Chiffres utilisés comme lettres en Arabizi (3=ع, 7=ح, 9=ق, 5=خ, 2=ء, 8=غ) collés à des lettres
_ARABIZI_DIGIT_WORD = re.compile(r"\b(?=\w*[a-z])(?=\w*[235789])[a-z235789]{2,}\b", re.IGNORECASE)

DERJA_LATIN_LEXICON: Set[str] = {
    "chnowa", "chnouwa", "chnoua", "chnouma", "chnoma", "n7eb", "n7ebb", "nheb", "9adech", "9adeh",
    "b9adech", "b9adeh", "bkoddech", "kadech", "mta3", "mte3", "bech", "besh", "nejjem", "najem", "kifech",
    "kifeh", "winou", "wini", "barcha", "behi", "3la", "fel", "fil", "ama", "amma", "lezem", "lezmou",
    "lezmni", "nodkhol", "nokhol", "na9ra", "nakra", "aslema", "ahla", "marhba", "chkoun", "wa9tech",
    "tawa", "taw", "famma", "fama", "mafamech", "7aja", "khater", "ena", "enti", "inti", "ya5i", "yezzi",
    "chouf", "9oli", "9olli", "a3tini", "nekhdem", "ba3d", "akther", "na3ref", "ne3ref", "el", "elli",
    "hiya", "houwa", "chourout", "flous", "fih", "fiha", "fihom", "kol", "3am", "nheb", "ynasebni", "yjib",
    "chniya", "mte3ha", "mte3ou", "w", "wela", "walla", "sa7a", "ye5i", "bel", "m3a", "3andi", "3andek",
}
FRENCH_LEXICON: Set[str] = {
    "le", "la", "les", "des", "de", "du", "un", "une", "est", "sont", "et", "ou", "pour", "avec", "dans",
    "sur", "je", "vous", "nous", "il", "elle", "quel", "quelle", "quels", "quelles", "combien", "comment",
    "pourquoi", "quoi", "qui", "que", "qu'est", "c'est", "frais", "formation", "conditions", "admission",
    "svp", "merci", "bonjour", "salut", "voudrais", "veux", "peux", "faut", "après", "avant", "mon", "ma",
    "mes", "ton", "ta", "votre", "vos", "pas", "ne", "plus", "aussi", "très", "bien", "inscription",
    "prérequis", "débouchés", "matières", "programme", "licence", "master", "études", "étudier", "cette",
    "ce", "ces", "au", "aux", "en", "par", "être", "avoir", "infos", "informations", "durée", "métiers",
}


def strip_latin_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def normalize_arabic(text: str) -> str:
    text = _AR_DIACRITICS.sub("", text).replace(_AR_TATWEEL, "")
    text = re.sub("[إأآٱ]", "ا", text)
    return text.replace("ى", "ي").replace("ة", "ه")


def normalize_for_key(text: str) -> str:
    """Clé de comparaison robuste (casse, accents, diacritiques arabes, ponctuation, espaces)."""
    if not isinstance(text, str):
        return ""
    t = unicodedata.normalize("NFKC", text)
    t = normalize_arabic(t)
    t = strip_latin_accents(t).lower()
    t = re.sub(r"[^\w\s]", " ", t, flags=re.UNICODE)
    return re.sub(r"\s+", " ", t).strip()


def tokens(text: str) -> List[str]:
    return normalize_for_key(text).split()


def script_ratios(text: str) -> Dict[str, float]:
    ar = len(_AR_CHAR.findall(text))
    la = len(_LATIN_CHAR.findall(text))
    total = ar + la
    if total == 0:
        return {"arabic": 0.0, "latin": 0.0}
    return {"arabic": ar / total, "latin": la / total}


def detect_language(text: str) -> str:
    """Heuristique documentée (pas un classifieur appris) : fr | ar_tn | arabizi | mixed.

    - majorité de caractères arabes            -> ar_tn (on suppose le contexte tunisien)
    - arabe minoritaire + mots français         -> mixed
    - latin : marqueurs derja/arabizi + >= 2 mots français -> mixed ; marqueurs seuls -> arabizi
    - sinon                                     -> fr
    """
    ratios = script_ratios(text)
    words = [strip_latin_accents(w.lower()) for w in _WORD.findall(text)]
    fr_lex = {strip_latin_accents(w) for w in FRENCH_LEXICON}
    fr_hits = sum(1 for w in words if w in fr_lex)
    if ratios["arabic"] >= 0.5:
        return "mixed" if ratios["arabic"] < 0.8 and fr_hits >= 2 else "ar_tn"
    if ratios["arabic"] > 0.15 and fr_hits >= 1:
        return "mixed"
    derja_hits = sum(1 for w in words if w in DERJA_LATIN_LEXICON and w not in fr_lex)
    derja_hits += len(_ARABIZI_DIGIT_WORD.findall(text))
    if derja_hits == 0:
        return "fr"
    if fr_hits >= 2:
        return "mixed"
    return "arabizi"


_NUMBER = re.compile(r"(?<![^\W\d_])\d+(?:[.,]\d+)*(?![^\W\d_])")


def numbers_in(text: str) -> Set[str]:
    """Nombres « autonomes » (montants, durées, téléphones). Ignore les chiffres Arabizi collés aux lettres."""
    out = set()
    for m in _NUMBER.findall(text or ""):
        out.add(m.replace(",", ".").lstrip("0") or "0")
    return out


def rouge_l_f1(prediction: str, reference: str) -> float:
    """ROUGE-L (F1) sur tokens normalisés. Indicateur de recouvrement, pas de qualité absolue."""
    p, r = tokens(prediction), tokens(reference)
    if not p or not r:
        return 0.0
    prev = [0] * (len(r) + 1)
    for i in range(1, len(p) + 1):
        cur = [0] * (len(r) + 1)
        for j in range(1, len(r) + 1):
            cur[j] = prev[j - 1] + 1 if p[i - 1] == r[j - 1] else max(prev[j], cur[j - 1])
        prev = cur
    lcs = prev[-1]
    if lcs == 0:
        return 0.0
    prec, rec = lcs / len(p), lcs / len(r)
    return 2 * prec * rec / (prec + rec)


def chrf(prediction: str, reference: str, max_n: int = 6, beta: float = 2.0) -> float:
    """chrF (Popović 2015) : F-score sur n-grammes de caractères (1..6), robuste à l'orthographe variable
    de l'Arabizi et de la graphie arabe. Valeur entre 0 et 1."""
    p = re.sub(r"\s+", " ", normalize_arabic(prediction or "").lower()).strip()
    r = re.sub(r"\s+", " ", normalize_arabic(reference or "").lower()).strip()
    if not p or not r:
        return 0.0
    precs, recs = [], []
    for n in range(1, max_n + 1):
        pc = Counter(p[i:i + n] for i in range(len(p) - n + 1))
        rc = Counter(r[i:i + n] for i in range(len(r) - n + 1))
        if not pc or not rc:
            continue
        overlap = sum((pc & rc).values())
        precs.append(overlap / sum(pc.values()))
        recs.append(overlap / sum(rc.values()))
    if not precs:
        return 0.0
    P, R = sum(precs) / len(precs), sum(recs) / len(recs)
    if P + R == 0:
        return 0.0
    return (1 + beta ** 2) * P * R / (beta ** 2 * P + R)


def split_sentences(text: str) -> List[str]:
    """Découpe en phrases sans casser les montants (« 5.5 »), ni les abréviations simples."""
    parts = re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ0-9(«\"])", text.strip())
    return [p.strip() for p in parts if p.strip()]
