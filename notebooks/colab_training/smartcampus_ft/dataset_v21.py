"""Dataset v2.1 : corrections linguistiques « sûres » appliquées au texte RÉDIGÉ du dataset v2.

Principe :
- même générateur, mêmes groupes, mêmes splits, mêmes tirages de contexte que v2 (`build_dataset_v2(transform=...)`) ;
- seules les questions utilisateur et des formules d'introduction rédigées sont modifiées ; les extraits
  officiels (puces verbatim, sources, contacts, réserves) ne sont jamais touchés (vérifié par test) ;
- chaque exemple porte `corrections_applied` (identifiants des règles) ; `review_status` reste
  « à_relire_natif » : ces corrections ne remplacent PAS une relecture par un locuteur natif.

Règles retenues = erreurs nettes relevées par l'audit (`audit_v2.LINGUISTIC_RULES`). Les points de registre
(« القبول », « إجراءات ») et les choix de conception (réponses au corps en français) sont laissés à la
relecture native car ils relèvent d'un jugement, pas d'une erreur.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

DATASET_VERSION_V21 = "v2.1"


@dataclass(frozen=True)
class Correction:
    id: str
    audit_code: str
    target: str                    # "question" (tours utilisateur) | "answer" (formules rédigées des réponses)
    languages: Tuple[str, ...]
    pattern: str
    replacement: str
    gender: Optional[str] = None   # "m" = formation masculine uniquement, "f" = féminine uniquement
    justification: str = ""


_AR_LETTER = r"[ء-يٱ-ۓ]"  # lettres arabes uniquement (pas « ؟ » ni « ، »)
AR_WORD = rf"(?<!{_AR_LETTER})"     # début de mot arabe
AR_END = rf"(?!{_AR_LETTER})"       # fin de mot arabe

CORRECTIONS: List[Correction] = [
    # --- Erreurs d'écriture / dialecte (gravité haute) ---
    Correction("C01-YDOUM", "AZ-TODHOM", "question", ("arabizi", "mixed"), r"\btodhom\b", "ydoum", "m",
               "« todhom » n'existe pas ; « يدوم » (masculin : cycle, master)."),
    Correction("C02-TDOUM", "AZ-TODHOM", "question", ("arabizi", "mixed"), r"\btodhom\b", "tdoum", "f",
               "« todhom » n'existe pas ; « تدوم » (féminin : licence, formation)."),
    Correction("C03-HEDHI", "MX-HAD", "answer", ("mixed",), r"Désolé, had el question hors de mon périmètre\.",
               "Désolé, el question hedhi hors de mon périmètre.", None, "« had » n'est pas tunisien."),
    # --- Accords de genre pour les formations masculines ---
    Correction("C04-HOU-AR", "AR-GENRE-HIA", "question", ("ar_tn",), r"(شنو(?:ّ)?[ةا]) هي" + AR_END, r"\1 هو", "m",
               "« هو » pour cycle / master / mastère."),
    Correction("C05-HOUWA", "AZ-GENRE-HIYA", "question", ("arabizi",), r"\b(chno(?:wa|ua)) hiya\b", r"\1 houwa", "m",
               "« houwa » pour cycle / master / mastère."),
    Correction("C06-MTE3OU", "GENRE-SUIVI", "question", ("arabizi", "mixed"), r"\bmte3ha\b", "mte3ou", "m", "accord masculin"),
    Correction("C07-NODKHLOU", "GENRE-SUIVI", "question", ("arabizi", "mixed"), r"\bnodkholha\b", "nodkhlou", "m", "accord masculin"),
    Correction("C08-BA3DOU", "GENRE-SUIVI", "question", ("arabizi", "mixed"), r"\bba3dha\b", "ba3dou", "m", "accord masculin"),
    Correction("C09-FIH", "GENRE-SUIVI", "question", ("arabizi", "mixed"), r"\bfiha\b", "fih", "m", "accord masculin"),
    Correction("C10-AR-MASC", "GENRE-SUIVI", "question", ("ar_tn",), AR_WORD + r"متاعها" + AR_END, "متاعو", "m", "accord masculin"),
    Correction("C11-AR-MASC", "GENRE-SUIVI", "question", ("ar_tn",), AR_WORD + r"ندخلها" + AR_END, "ندخلو", "m", "accord masculin"),
    Correction("C12-AR-MASC", "GENRE-SUIVI", "question", ("ar_tn",), AR_WORD + r"بعدها" + AR_END, "بعدو", "m", "accord masculin"),
    Correction("C13-AR-MASC", "GENRE-SUIVI", "question", ("ar_tn",), AR_WORD + r"فيها" + AR_END, "فيه", "m", "accord masculin"),
    Correction("C14-AR-MASC", "GENRE-SUIVI", "question", ("ar_tn",), AR_WORD + r"تدوم" + AR_END, "يدوم", "m", "accord masculin"),
    # --- Formulations artificielles / calques ---
    Correction("C15-AR-KHEDMA", "AR-LITTERAL", "question", ("ar_tn",), r"^(.+?) وين توصّل في الخدمة؟$",
               r"شنوّة الخدمة اللي نلقاها بعد \1؟", None, "calque du français remplacé par une tournure orale"),
    Correction("C16-MX-KIFECH", "MX-KIFECH-NOM", "question", ("mixed",), r"^svp, kifech (.+?) \?$", r"svp, n7eb nefhem \1",
               None, "« kifech + nom » sans verbe"),
    Correction("C17-MX-REDONDANT", "MX-REDONDANT", "question", ("mixed",), r"^comment faire, kifech \?$",
               "kifech na3mel, svp ?", None, "redondance FR/derja"),
    Correction("C18-AR-FOYER", "AR-FOYER", "question", ("ar_tn",), r"فواييه", "مبيت", None, "transcription inhabituelle"),
    Correction("C19-PROGRAMME", "Q-PROGRAMME", "question", ("mixed",),
               r"^([Ss]alut), (chno(?:wa|ua)) le programme (?:mta3|mtaa) (.+?)(?: \?)?$",
               r"\1, n7eb nefhem \2 \3", None, "« programme » réservé à l'intention modules (y compris variante fautive)"),
    Correction("C20-T9OLLI", "AZ-T9OLI", "question", ("arabizi", "mixed"), r"\bt9oli\b", "t9olli", None, "orthographe (l doublé)"),
    Correction("C21-3AM", "AZ-SNA", "question", ("arabizi",), r"^9adech men sna (.+?) \?$",
               r"9adech men 3am lezem bech nkammel \1 ?", None, "« 3am » plus courant pour une durée d'études"),
    Correction("C22-3AM-MX", "AZ-SNA", "question", ("mixed",), r"9adech men sna \?", "9adech men 3am ?", None,
               "« 3am » plus courant"),
    # --- Registre littéraire dans les formules rédigées des réponses ---
    Correction("C23-ORIENT-AZ", "AZ-REGISTRE", "answer", ("arabizi", "mixed"), r"elli el prérequis mte3hom yodhkor bac",
               "elli fel prérequis mte3hom bac", None, "« yodhkor » = arabe standard"),
    Correction("C24-ORIENT-AR", "AR-REGISTRE", "answer", ("ar_tn",), r"اللي الشروط متاعها تذكر باك",
               "اللي في الشروط متاعها باك", None, "« تذكر » = arabe standard"),
    Correction("C25-OFFTOPIC-AZ", "AZ-REGISTRE", "answer", ("arabizi",), r"Sam7ni, el so2el hedha kharej 3la el ikhtisas mte3i\.",
               "Sam7ni, ma nejjemch njewbek 3la hedhi.", None, "« ikhtisas » = arabe standard"),
    Correction("C26-OFFTOPIC-AR", "AR-REGISTRE", "answer", ("ar_tn",), r"سامحني، السؤال هذا خارج على الاختصاص متاعي\.",
               "سامحني، ما نجّمش نجاوبك على هاذي.", None, "registre littéraire"),
]


def formation_gender(doc: Optional[Dict[str, Any]]) -> Optional[str]:
    """'m' pour cycle / master / mastère (et cycle ingénieur), 'f' pour licence / formation, None sinon."""
    if not doc or not doc.get("formation"):
        return None
    name = doc["formation"].strip().lower()
    if doc.get("niveau") in ("ingenierie", "master") or name.startswith(("cycle", "master", "mastère")):
        return "m"
    return "f"


def _apply(text: str, lang: str, target: str, gender: Optional[str], applied: List[str]) -> str:
    for c in CORRECTIONS:
        if c.target != target or lang not in c.languages or (c.gender and c.gender != gender):
            continue
        new = re.sub(c.pattern, c.replacement, text)
        if new != text:
            applied.append(c.id)
            text = new
    return text


def _apply_answer(answer: str, lang: str, applied: List[str]) -> str:
    """Seules les lignes rédigées (hors puces d'extraits, sources, contacts, réserves) peuvent changer."""
    out = []
    for line in answer.split("\n"):
        protected = line.startswith(("- ", "> ", "**Source", "Contact", "• "))
        out.append(line if protected else _apply(line, lang, "answer", None, applied))
    return "\n".join(out)


def correct_example(ex, docs_by_id: Dict[str, Dict[str, Any]]):
    """Transformation passée à build_dataset_v2 (ne modifie pas l'objet d'origine)."""
    new = copy.copy(ex)
    docs = [docs_by_id.get(d) for d in ex.target_doc_ids]
    genders = {formation_gender(d) for d in docs} - {None}
    gender = genders.pop() if len(genders) == 1 else None   # comparaisons mixtes : pas d'accord forcé
    applied: List[str] = []
    new.turns = [(_apply(q, ex.language, "question", gender, applied), _apply_answer(a, ex.language, applied))
                 for q, a in ex.turns]
    new.corrections = sorted(set(applied))
    return new
