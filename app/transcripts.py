"""Tâche 10 : lecture des matières d'un relevé de notes déposé, puis correction par le candidat.

1. Le texte du fichier est extrait par `text_extraction` (PDF texte, DOCX, HTML, TXT). Une image ou un PDF scanné
   ne contient pas de texte : aucune reconnaissance de caractères n'est installée, le candidat saisit alors ses
   matières (statut « a_completer »).
2. Les lignes du relevé sont lues par des règles : en-tête de tableau (matière, note, crédits, heures, semestre)
   quand il existe, sinon nombres repérés par leur unité (« h », « ECTS », « cr ») et leur plage de valeurs.
3. Si les règles ne trouvent presque rien et que le moteur Qwen est actif, le modèle local lit le texte avec une
   sortie JSON contrainte (schéma Pydantic) ; Python valide chaque valeur (note 0–20, crédits, heures).
4. Le candidat relit la liste (PUT) : la version corrigée remplace la lecture automatique, qui reste conservée.
Aucune valeur n'est inventée : un champ non lu reste vide (None).
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
from pydantic import BaseModel, Field, ValidationError, field_validator

from . import llm_nlu as nlu
from .config import settings
from .text_extraction import extract_text

logger = logging.getLogger("smartcampus.transcripts")

MAX_SUBJECTS = 80


class Subject(BaseModel):
    """Une matière du relevé (validée par Python, qu'elle vienne des règles, du modèle ou du candidat)."""
    name: str = Field(min_length=2, max_length=200)
    grade: Optional[float] = Field(default=None, ge=0, le=20)        # note sur 20
    credits: Optional[float] = Field(default=None, ge=0, le=60)      # crédits (ECTS ou équivalent)
    hours: Optional[float] = Field(default=None, ge=0, le=600)       # volume horaire total
    semester: Optional[str] = Field(default=None, max_length=20)
    source: str = Field(default="candidat", max_length=20)           # regles | qwen | candidat

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = re.sub(r"\s+", " ", v).strip(" -:;|.\t")
        if len(v) < 2 or not re.search(r"[A-Za-zÀ-ÿ؀-ۿ]{2}", v):
            raise ValueError("Nom de matière invalide")
        return v


# ---------------------------------------------------------------------------
# Lecture par règles
# ---------------------------------------------------------------------------
_NUM = r"(\d{1,3}(?:[.,]\d{1,2})?)"
_HEADER_KEYS = {
    "name": r"mati[eè]re|module|unit[eé]|enseignement|intitul[eé]|course|subject|cours\b",
    "grade": r"\bnote\b|moyenne|\bmoy\b|grade|r[eé]sultat|score",
    "credits": r"cr[eé]dit|ects|\bcr\b",
    "hours": r"heure|volume|\bvh\b|\bh\b|hours",
    "semester": r"semestre|\bsem\b|semester|p[eé]riode",
    "coef": r"\bcoef|coefficient",
}
_SKIP_LINE = re.compile(r"moyenne g[eé]n[eé]rale|total|r[eé]sultat final|d[eé]cision|mention|rang\b|signature|"
                        r"date de naissance|n[eé]\(?e?\)? le|cin\b|matricule|ann[eé]e universitaire|page \d",
                        re.IGNORECASE)
_SEMESTER = re.compile(r"\b(?:semestre|sem\.?|semester)\s*([1-9])\b|\bS([1-9])\b", re.IGNORECASE)


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def _cells(line: str) -> List[str]:
    if "|" in line:
        parts = [p.strip() for p in line.strip().strip("|").split("|")]
    elif "\t" in line or ";" in line:
        parts = [p.strip() for p in re.split(r"[\t;]", line)]
    else:
        parts = [p.strip() for p in re.split(r"\s{2,}", line)]
    return [p for p in parts if p != ""]


def _header_columns(line: str) -> Optional[Dict[str, int]]:
    cells = _cells(line)
    if len(cells) < 2:
        return None
    cols: Dict[str, int] = {}
    for i, cell in enumerate(cells):
        for key, pat in _HEADER_KEYS.items():
            if key not in cols and re.search(pat, cell, re.IGNORECASE):
                cols[key] = i
                break
    if "name" in cols and len(cols) >= 2:
        return cols
    return None


def _from_columns(cells: List[str], cols: Dict[str, int], semester: Optional[str]) -> Optional[Dict[str, Any]]:
    def cell(key: str) -> Optional[str]:
        i = cols.get(key)
        return cells[i] if i is not None and i < len(cells) else None

    name = cell("name")
    if not name or not re.search(r"[A-Za-zÀ-ÿ؀-ۿ]{3}", name):
        return None
    row: Dict[str, Any] = {"name": name, "semester": cell("semester") or semester}
    for key in ("grade", "credits", "hours"):
        raw = cell(key)
        m = re.search(_NUM, raw or "")
        row[key] = _num(m.group(1)) if m else None
    return row


def _from_free_line(line: str, semester: Optional[str]) -> Optional[Dict[str, Any]]:
    """Ligne sans en-tête : « Algorithmique 14,5 6 ECTS 42h ». Le nom est le texte avant le premier nombre."""
    line = re.sub(r"^\s*(?:[A-Z]{2,5}[-_ ]?\d{2,4}[A-Z]?|\d+[.)-])\s+", "", line)   # code ou numéro de ligne
    m = re.search(r"\d", line)
    if not m:
        return None
    name = line[:m.start()].strip(" -:;|.\t")
    if len(re.findall(r"[A-Za-zÀ-ÿ؀-ۿ]", name)) < 4:
        return None
    rest = line[m.start():]
    row: Dict[str, Any] = {"name": name, "grade": None, "credits": None, "hours": None, "semester": semester}
    untagged: List[float] = []
    for num, unit in re.findall(_NUM + r"\s*(h\b|heures?|hrs?|ects|cr[eé]dits?|cr\b|/\s*20)?", rest, re.IGNORECASE):
        value, unit = _num(num), (unit or "").lower()
        if unit.startswith("h"):
            row["hours"] = value
        elif unit.startswith(("ects", "cr")):
            row["credits"] = value
        elif "20" in unit:
            row["grade"] = value
        else:
            untagged.append(value)
    for value in untagged:   # sans unité : la note d'abord (≤ 20), puis les crédits (entier ≤ 12)
        if row["grade"] is None and value <= 20:
            row["grade"] = value
        elif row["credits"] is None and value <= 12 and float(value).is_integer():
            row["credits"] = value
        elif row["hours"] is None and value > 12:
            row["hours"] = value
    if row["grade"] is None and row["credits"] is None and row["hours"] is None:
        return None
    return row


def parse_rules(text: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    cols: Optional[Dict[str, int]] = None
    semester: Optional[str] = None
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        sem = _SEMESTER.search(line)
        if sem and len(line) < 40:            # titre de section « Semestre 1 »
            semester = f"S{sem.group(1) or sem.group(2)}"
            continue
        header = _header_columns(line)
        if header is not None and not re.search(r"\d{1,2}[.,]\d", line):
            cols = header
            continue
        if _SKIP_LINE.search(line):
            continue
        row = None
        if cols is not None:
            cells = _cells(line)
            if len(cells) >= 2:
                row = _from_columns(cells, cols, semester)
        if row is None:
            row = _from_free_line(line, semester)
        if row is not None:
            rows.append(row)
    return rows


# ---------------------------------------------------------------------------
# Lecture par le modèle local (secours)
# ---------------------------------------------------------------------------
class _QwenSubjects(BaseModel):
    subjects: List[Dict[str, Any]] = Field(default_factory=list)


_QWEN_SCHEMA = {
    "type": "object",
    "properties": {"subjects": {"type": "array", "items": {
        "type": "object",
        "properties": {"name": {"type": "string"}, "grade": {"type": ["number", "null"]},
                       "credits": {"type": ["number", "null"]}, "hours": {"type": ["number", "null"]},
                       "semester": {"type": ["string", "null"]}},
        "required": ["name", "grade", "credits", "hours", "semester"]}}},
    "required": ["subjects"],
}
_QWEN_SYSTEM = ("Tu lis le texte d'un relevé de notes universitaire. Liste chaque matière (unité d'enseignement) "
                "avec sa note sur 20, ses crédits, son volume horaire et son semestre, tels qu'ils sont écrits. "
                "Mets null pour toute valeur absente : n'invente jamais de matière ni de valeur. Ignore les "
                "moyennes générales, totaux et décisions du jury. Réponds uniquement en JSON.")


def parse_qwen(text: str) -> Optional[List[Dict[str, Any]]]:
    from .services_llm import resolve_active_model_name
    model = settings.nlu_llm_model or resolve_active_model_name()
    payload = {"model": model, "stream": False, "format": _QWEN_SCHEMA, "think": False,
               "messages": [{"role": "system", "content": _QWEN_SYSTEM},
                            {"role": "user", "content": text[:3500]}],
               "options": {"temperature": 0, "num_predict": 700, "num_ctx": settings.llm_compact_num_ctx},
               **({"keep_alive": settings.ollama_keep_alive} if settings.ollama_keep_alive else {})}
    try:
        with httpx.Client(timeout=120.0) as client:
            r = client.post(f"{settings.ollama_base_url.rstrip('/')}/api/chat", json=payload)
            r.raise_for_status()
            content = (r.json().get("message") or {}).get("content") or ""
        return _QwenSubjects.model_validate(json.loads(content)).subjects
    except (httpx.HTTPError, ValueError, ValidationError) as exc:
        logger.warning(f"Lecture du relevé par le modèle indisponible : {type(exc).__name__}: {str(exc)[:160]}")
        return None


# ---------------------------------------------------------------------------
# Validation et fusion
# ---------------------------------------------------------------------------
def clean_subjects(rows: List[Dict[str, Any]], source: str) -> Tuple[List[Dict[str, Any]], int]:
    """Valide chaque ligne (Pydantic) ; écarte les doublons et les valeurs hors plage. Renvoie (matières, rejets)."""
    out: List[Dict[str, Any]] = []
    seen = set()
    rejected = 0
    for row in rows[:MAX_SUBJECTS * 2]:
        try:
            s = Subject.model_validate({**row, "source": source})
        except ValidationError:
            rejected += 1
            continue
        key = (nlu.normalize(s.name), s.semester)
        if key in seen:
            continue
        seen.add(key)
        out.append(s.model_dump())
    return out[:MAX_SUBJECTS], rejected


def extract_subjects(data: bytes, filename: str, mime_type: str) -> Dict[str, Any]:
    """Texte du fichier puis matières. Renvoie {status, method, text_status, message, subjects}."""
    ext = extract_text(data, filename, mime_type)
    if ext.status != "ok":
        msg = {"format_non_supporte": "Ce format ne permet pas de lire le texte (image ou fichier scanné ?).",
               "vide": "Aucun texte lisible dans ce fichier (document scanné ?).",
               "echec": "Le fichier n'a pas pu être lu."}.get(ext.status, "Texte illisible.")
        return {"status": "a_completer", "method": "aucune", "text_status": ext.status, "subjects": [],
                "message": msg + " Saisis tes matières (nom, note, crédits, heures) pour continuer."}
    subjects, rejected = clean_subjects(parse_rules(ext.text), "regles")
    method = "regles"
    if len(subjects) < 2 and (settings.nlu_engine or "").lower() == "qwen":
        rows = parse_qwen(ext.text)
        if rows:
            q_subjects, rejected_q = clean_subjects(rows, "qwen")
            if len(q_subjects) > len(subjects):
                subjects, rejected, method = q_subjects, rejected_q, "qwen"
    if not subjects:
        return {"status": "a_completer", "method": method, "text_status": "ok", "subjects": [],
                "message": "Aucune matière n'a pu être lue dans ce relevé. Saisis tes matières pour continuer."}
    missing = sum(1 for s in subjects if s["grade"] is None and s["credits"] is None and s["hours"] is None)
    msg = (f"{len(subjects)} matière(s) lue(s) automatiquement. Vérifie chaque ligne (nom, note, crédits, heures) "
           f"et corrige-la si besoin avant la comparaison avec la formation visée.")
    if rejected:
        msg += f" {rejected} ligne(s) écartée(s) (valeurs hors plage)."
    if missing:
        msg += f" {missing} matière(s) sans note ni volume : à compléter."
    return {"status": "extrait", "method": method, "text_status": "ok", "subjects": subjects, "message": msg}
