"""Table des faits sourcés : frais, durée, prérequis et débouchés, reliés à leur formation et à leur source officielle.

Construite à partir des documents officiels publiés (recalculée dès que l'index du corpus est reconstruit, donc dès
qu'un document change). Un fait est une phrase (« clause ») d'un document officiel :
- frais : la clause contient un montant (DT, €) ; elle concerne la fiche qui la porte, ou, dans un document général
  des frais, les formations nommées par son étiquette (« Licences SEIER et Mécatronique : 567 DT… ») ; sans formation
  nommée (« Droit d'inscription : 800 DT »), c'est une condition générale de l'établissement ;
- prérequis / débouchés : clause étiquetée « Prérequis : » / « Débouchés : » d'une fiche de formation ;
- durée : clause d'une fiche qui donne une durée d'études (« Cursus de 6 ans ») — la période de paiement (« 9 mois »)
  n'est pas une durée d'études.
Une fiche qui présente des parcours (« Licence en Informatique déclinée en 4 parcours : … ») transmet ses frais et
ses prérequis aux fiches de ces parcours : le fait reste attribué à sa source réelle.

Aucun fait n'est produit par le modèle ; la valeur d'un fait est un extrait exact du document. Le statut de
vérification du document (« non_verifie »…) est conservé avec le fait.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from . import llm_nlu as nlu

KINDS = ("frais", "duree", "prerequis", "debouches")

# Intention de la compréhension → type de fait
INTENT_KINDS = {"frais": "frais", "duree": "duree", "admission": "prerequis", "prerequis": "prerequis",
                "debouches": "debouches"}


@dataclass(frozen=True)
class Fact:
    kind: str
    programmes: Tuple[str, ...]      # fiches concernées ; vide = condition générale de l'établissement
    institution: Optional[str]
    value: str                       # partie utile de l'extrait (après l'étiquette)
    amounts: Tuple[str, ...]         # montants présents dans l'extrait (frais)
    label: str
    excerpt: str                     # extrait exact du document officiel
    source_id: str
    source_url: str
    status: str
    inherited_from: Optional[str] = None   # fiche « parent » dont le fait est hérité


_CLAUSES = re.compile(r"(?<=[)\w€])\.\s+(?=[A-ZÉÈÀ])")
_LABEL = re.compile(r"^\s*([A-ZÉÈÀ][\wéèàçêô' ]{2,30}?)\s*:\s*(.+)$", re.S)
_YEARS = re.compile(r"\b(\d+|un|une|deux|trois|quatre|cinq|six|sept)\s*(ans|années|année|semestres?)\b", re.I)
_PREREQ = {"prérequis", "prerequis", "conditions d'accès", "conditions d'admission", "admission"}
_CAREERS = {"débouchés", "debouches", "métiers"}
_ACCESS = re.compile(r"\baccessible\b|\bouverte? aux\b|à partir d'un (?:bac|dipl)", re.I)
_PARCOURS = re.compile(r"\b(?:\d+|deux|trois|quatre|cinq)\s+parcours\s*:", re.I)


def _clauses(content: str) -> List[str]:
    return [c.strip().rstrip(".") for c in _CLAUSES.split(content or "") if c.strip()]


def _general_fee_docs() -> set:
    return set(nlu._GENERAL_DOCS.get("frais", {}).values())


def _is_programme(d: dict) -> bool:
    return bool(d.get("formation")) or (d.get("type") or "").startswith("programme")


def _children(index: nlu.CorpusIndex, doc_id: str) -> Tuple[str, ...]:
    """Fiches des parcours présentés par une fiche « parent » (première phrase : « … déclinée en 4 parcours : … »)."""
    d = index.docs[doc_id]
    first = (d.get("content") or "").split(". ")[0]
    if not _PARCOURS.search(first):
        return ()
    inst, level = d.get("etablissement"), doc_id.split("-")[0]
    kids = [a for a in index.find_anchors(index.correct_typos(first))
            if a != doc_id and index.docs.get(a, {}).get("etablissement") == inst and a.split("-")[0] == level]
    return tuple(kids) if len(kids) >= 2 else ()


def build(index: nlu.CorpusIndex) -> List[Fact]:
    general_fee = _general_fee_docs()
    out: List[Fact] = []
    for doc_id, d in index.docs.items():
        if "-demo-" in doc_id:
            continue
        inst, url, status = d.get("etablissement"), d.get("source_url") or "", d.get("statut_verification") or ""
        programme = _is_programme(d) and doc_id not in general_fee
        for clause in _clauses(d.get("content", "")):
            m = _LABEL.match(clause)
            label, rest = (m.group(1).strip(), m.group(2).strip()) if m else ("", clause)
            amounts = tuple(sorted(nlu.amounts_in(clause)))
            if amounts:
                parts = [p.strip() for p in clause.split(" : ")]
                first = next((i for i, p in enumerate(parts) if nlu.amounts_in(p)), len(parts) - 1)
                flabel = parts[first - 1] if first > 0 else ""
                if doc_id in general_fee:
                    progs = tuple(index.find_anchors(index.correct_typos(flabel))) if flabel else ()
                else:
                    progs = (doc_id,)
                out.append(Fact("frais", progs, inst, " : ".join(parts[first:]), amounts, flabel, clause, doc_id,
                                url, status))
                continue
            if not programme:
                continue
            low = label.lower()
            if low in _PREREQ:
                out.append(Fact("prerequis", (doc_id,), inst, rest, (), label, clause, doc_id, url, status))
            elif not label and _ACCESS.search(clause):
                out.append(Fact("prerequis", (doc_id,), inst, clause, (), "", clause, doc_id, url, status))
            elif low in _CAREERS:
                out.append(Fact("debouches", (doc_id,), inst, rest, (), label, clause, doc_id, url, status))
            elif _YEARS.search(clause):
                out.append(Fact("duree", (doc_id,), inst, _YEARS.search(clause).group(0), (), label, clause, doc_id,
                                url, status))
    # Héritage parent → parcours (frais et prérequis), la source reste la fiche parent
    inherited: List[Fact] = []
    for doc_id in index.docs:
        kids = _children(index, doc_id)
        if not kids:
            continue
        for f in out:
            if f.source_id == doc_id and f.kind in ("frais", "prerequis") and f.programmes == (doc_id,):
                inherited.append(Fact(f.kind, kids, f.institution, f.value, f.amounts, f.label, f.excerpt,
                                      f.source_id, f.source_url, f.status, inherited_from=doc_id))
    return out + inherited


_CACHE: Dict[int, List[Fact]] = {}


def facts(index: nlu.CorpusIndex) -> List[Fact]:
    key = id(index)
    if key not in _CACHE:
        _CACHE.clear()  # un seul index vivant : reconstruit quand le corpus change
        _CACHE[key] = build(index)
    return _CACHE[key]


def own(index: nlu.CorpusIndex, programme: str, kind: str) -> List[Fact]:
    """Faits d'un type pour une formation (fiche, document général, fiche parent)."""
    return [f for f in facts(index) if f.kind == kind and programme in f.programmes]


def general(index: nlu.CorpusIndex, institutions: Iterable[Optional[str]], kind: str = "frais") -> List[Fact]:
    insts = set(institutions)
    return [f for f in facts(index) if f.kind == kind and not f.programmes and f.institution in insts]


def kinds_for(intents: Sequence[str]) -> List[str]:
    seen: List[str] = []
    for i in intents:
        k = INTENT_KINDS.get(i)
        if k and k not in seen:
            seen.append(k)
    return seen


def name(index: nlu.CorpusIndex, doc_id: str) -> str:
    d = index.docs.get(doc_id) or {}
    return f"{d.get('formation') or doc_id} ({d.get('etablissement')})"


_KIND_FR = {"frais": "frais", "duree": "durée des études", "prerequis": "prérequis", "debouches": "débouchés"}


def context_lines(index: nlu.CorpusIndex, targets: Sequence[str], kinds: Sequence[str]) -> str:
    """Faits sourcés à donner au modèle ; un fait absent est dit explicitement (« aucun … dans les documents »)."""
    lines = []
    for t in targets:
        for k in kinds:
            fs = own(index, t, k)
            if fs:
                lines += [f"- {name(index, t)} — {_KIND_FR[k]} : {f.excerpt} [{f.source_id}]" for f in fs]
            else:
                # pas de consigne dans la ligne elle-même : le modèle la recopiait (« écris-le tel quel… ») ; la
                # consigne est dans l'en-tête des faits (services_llm)
                lines.append(f"- {name(index, t)} — {_KIND_FR[k]} : non indiqué dans les documents officiels")
    if "frais" in kinds:
        insts = {index.docs[t].get("etablissement") for t in targets if t in index.docs}
        lines += [f"- Conditions générales {f.institution} : {f.excerpt} [{f.source_id}]" for f in general(index, insts)]
    return "\n".join(lines)


def missing(index: nlu.CorpusIndex, targets: Sequence[str], kinds: Sequence[str]) -> List[Tuple[str, str]]:
    return [(t, k) for t in targets for k in kinds if not own(index, t, k)]


# ---------------------------------------------------------------------------
# Vérification après génération
# ---------------------------------------------------------------------------
def _years(text: str) -> set:
    words = {"un": "1", "une": "1", "deux": "2", "trois": "3", "quatre": "4", "cinq": "5", "six": "6", "sept": "7"}
    return {words.get(m.group(1).lower(), m.group(1)) for m in _YEARS.finditer(text or "")}


_CORPUS_AMOUNTS: Dict[int, set] = {}


def invented_amounts(text: str, index: nlu.CorpusIndex) -> List[str]:
    """Montants de la réponse qui ne figurent dans aucun document officiel du corpus."""
    known = _CORPUS_AMOUNTS.get(id(index))
    if known is None:
        known = set()
        for d in index.docs.values():
            known |= nlu.amounts_in(d.get("content") or "")
        _CORPUS_AMOUNTS[id(index)] = known
    return sorted(a for a in nlu.amounts_in(text or "") if a not in known)


def check(text: str, index: nlu.CorpusIndex, targets: Sequence[str], kinds: Sequence[str]) -> List[str]:
    """Valeurs de la réponse contredites par la table des faits :
    - montant qui appartient à une AUTRE formation (montant officiel mal attribué) ;
    - durée d'études absente des faits de la formation visée (y compris quand la fiche n'en donne aucune)."""
    if not targets:
        return []
    errors: List[str] = []
    if "frais" in kinds:
        insts = {index.docs[t].get("etablissement") for t in targets if t in index.docs}
        allowed = {a for t in targets for f in own(index, t, "frais") for a in f.amounts}
        allowed |= {a for f in general(index, insts) for a in f.amounts}
        known = {a for f in facts(index) if f.kind == "frais" for a in f.amounts}
        errors += sorted(a for a in nlu.amounts_in(text or "") if a not in allowed and a in known)
        # montant présent dans AUCUN document officiel (« 1200 DT par mois » pour une fiche sans frais) : inventé
        errors += sorted(a for a in invented_amounts(text, index) if a not in errors)
    if "duree" in kinds:
        allowed_years = {y for t in targets for f in own(index, t, "duree") for y in _years(f.excerpt)}
        errors += sorted(f"{y} ans" for y in _years(text) if y not in allowed_years)
    return errors


_HEAD = {"fr": "Voici ce qu'indiquent les documents officiels :",
         "arabizi": "Hedha elli mawjoud fel documents officiels :",
         "ar_tn": "هذا اللي موجود في الوثائق الرسمية :",
         "en": "Here is what the official documents state:"}
_NONE = {"fr": "non indiqué dans les documents officiels",
         "arabizi": "ma mawjoudech fel documents officiels",
         "ar_tn": "موش مذكور في الوثائق الرسمية",
         "en": "not stated in the official documents"}
_TAIL = {"fr": "Informations indicatives, à confirmer auprès de l'établissement avant tout engagement.",
         "arabizi": "Ma3loumet indicatives : lazem tet2aked m3a l'établissement 9bal ay engagement.",
         "ar_tn": "معلومات تقريبية : لازم تتأكد مع المؤسسة قبل أي التزام.",
         "en": "Indicative information, to be confirmed with the institution before any commitment."}
_KIND_LABEL = {"fr": _KIND_FR,
               "arabizi": {"frais": "frais", "duree": "modda", "prerequis": "chourout", "debouches": "débouchés"},
               "ar_tn": {"frais": "المعاليم", "duree": "المدة", "prerequis": "الشروط", "debouches": "الآفاق المهنية"},
               "en": {"frais": "fees", "duree": "duration", "prerequis": "prerequisites", "debouches": "careers"}}


def missing_lines(index: nlu.CorpusIndex, targets: Sequence[str], kinds: Sequence[str], lang: str) -> List[str]:
    """Phrases « <fait> : non indiqué dans les documents officiels » pour les faits demandés absents des fiches."""
    lang = lang if lang in _NONE else "fr"
    return [f"- **{name(index, t)}** — {_KIND_LABEL[lang][k]} : {_NONE[lang]}." for t, k in missing(index, targets, kinds)]


def sourced_answer(index: nlu.CorpusIndex, targets: Sequence[str], kinds: Sequence[str], lang: str) -> str:
    """Réponse construite uniquement à partir des faits sourcés (dernier recours si le modèle se trompe deux fois)."""
    lang = lang if lang in _HEAD else "fr"
    labels = _KIND_LABEL[lang]
    lines = [_HEAD[lang], ""]
    for t in targets:
        lines.append(f"**{name(index, t)}**")
        for k in kinds:
            fs = own(index, t, k)
            if fs:
                lines += [f"- {labels[k]} : {f.value} — `[{f.source_id}]`" for f in fs]
            else:
                lines.append(f"- {labels[k]} : {_NONE[lang]}.")
    if "frais" in kinds:
        insts = {index.docs[t].get("etablissement") for t in targets if t in index.docs}
        lines += [f"- {f.excerpt} — `[{f.source_id}]`" for f in general(index, insts)]
    lines += ["", f"> ⚠️ {_TAIL[lang]}"]
    return "\n".join(lines)
