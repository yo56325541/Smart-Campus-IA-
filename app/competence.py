"""Entretien intelligent de compétences et rapport (SA-77, tâches 16, 17 et 18), mode étudiant connecté.

- Tâche 16 : les questions viennent de la table `competence_questions` (énoncé, options, réponse de référence,
  difficulté 1 à 3, formations concernées), gérée par l'API /competence/questions. Table vide ou illisible : la
  banque intégrée ci-dessous (BANK) sert de secours. Les critères par formation (`competence_criteria` : compétence,
  score minimal, poids) sont fixés par l'établissement.
- Tâche 17 : l'agent choisit les compétences à évaluer d'après les critères des formations demandées par le candidat
  (ses candidatures), sinon d'après son profil d'orientation ; il pose les questions une à une et adapte la
  difficulté (bonne réponse : question plus difficile ; erreur : plus facile). La progression est enregistrée à
  chaque réponse (reprise possible).
- Tâche 18 : le rapport compare les scores aux critères de chaque formation (atteint / non atteint / non évalué),
  donne une synthèse, et signale les réponses qui ne peuvent pas être évaluées de façon fiable (réponse non comprise
  deux fois, réponse ouverte trop courte, compétence évaluée sur une seule question).
Évaluation indicative, sans valeur de sélection. Aucune information universitaire n'est inventée.
"""
from __future__ import annotations

import copy
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from . import llm_nlu as nlu
from .models import (AcademicProfile, Application, ApplicationStatus, CompetenceAssessment, CompetenceCriterion,
                     CompetenceQuestion, Program, User)

COMPETENCE_LABELS = {
    "logique": "Raisonnement logique",
    "maths": "Calcul et mathématiques",
    "informatique": "Bases d'informatique",
    "gestion": "Gestion et économie",
    "langues": "Langues (français / anglais)",
    "motivation": "Motivation et projet",
}

# Banque intégrée (secours si la table est vide) : (id, compétence, énoncé, options, index de la bonne réponse)
BANK: List[Tuple[str, str, str, List[str], int]] = [
    ("log1", "logique", "Quel nombre complète la suite : 2, 6, 12, 20, 30, … ?", ["36", "40", "42", "44"], 2),
    ("log2", "logique", "Tous les étudiants de la classe parlent anglais. Sami est dans la classe. Que peut-on "
                        "affirmer ?", ["Sami parle anglais", "Sami ne parle pas anglais",
                                       "On ne peut rien dire", "Seul Sami parle anglais"], 0),
    ("log3", "logique", "Si aujourd'hui est mardi, quel jour serons-nous dans 10 jours ?",
     ["Jeudi", "Vendredi", "Samedi", "Lundi"], 1),
    ("mat1", "maths", "Un article coûte 80 DT. Il est soldé de 25 %. Quel est son nouveau prix ?",
     ["55 DT", "60 DT", "65 DT", "70 DT"], 1),
    ("mat2", "maths", "Quelle est la solution de l'équation 3x + 5 = 20 ?", ["x = 3", "x = 4", "x = 5", "x = 6"], 2),
    ("inf1", "informatique", "Combien de valeurs différentes peut-on représenter avec 3 bits ?",
     ["3", "6", "8", "9"], 2),
    ("inf2", "informatique", "Dans un programme, une boucle sert à…",
     ["stocker un fichier", "répéter des instructions", "afficher une image", "éteindre l'ordinateur"], 1),
    ("ges1", "gestion", "Une entreprise vend pour 10 000 DT et ses charges sont de 7 500 DT. Quel est son bénéfice ?",
     ["1 500 DT", "2 500 DT", "3 500 DT", "17 500 DT"], 1),
    ("ges2", "gestion", "Quand le prix d'un produit augmente, sans autre changement, la demande pour ce produit…",
     ["augmente en général", "diminue en général", "ne change jamais", "double toujours"], 1),
    ("lan1", "langues", "Choose the correct sentence:",
     ["She don't like math.", "She doesn't likes math.", "She doesn't like math.", "She not like math."], 2),
    ("lan2", "langues", "Quel mot est correctement orthographié ?",
     ["developement", "développement", "dévelopement", "developpemant"], 1),
]
# Difficulté des questions intégrées (mêmes valeurs que la migration 010, modifiables en base)
BANK_DIFFICULTY = {"log1": 3, "log2": 2, "log3": 1, "mat1": 2, "mat2": 1, "inf1": 2, "inf2": 1, "ges1": 1,
                   "ges2": 2, "lan1": 2, "lan2": 1}
MOTIVATION_QUESTION = ("Dernière question, en quelques phrases : pourquoi ces études t'intéressent-elles, et que "
                       "veux-tu faire après ?")
MAX_QCM = 7
START_LEVEL = 2
MIN_OPEN_WORDS = 5          # en dessous : réponse ouverte non évaluable de façon fiable
DEFAULT_MIN_SCORE = 50      # critère par défaut quand l'établissement n'en a pas fixé

INTRO = ("🧠 **Entretien de compétences** — {n} questions courtes, une à la fois : réponds par la lettre (a, b, c ou d), "
         "puis une question ouverte sur ta motivation. Ce test est indicatif et ne compte pas dans la sélection. "
         "Écris « stop » pour l'arrêter.")
_START = re.compile(r"test de competence|entretien de competence|evaluer mes competences|evaluation de competence|"
                    r"tester mes competences|passer le test|commencer le test|ekhtebrni|e5tebrni|nab9a nekhtaber|"
                    r"rapport de competence|اختبرني")
_SHORT_START = re.compile(r"^(le |un |faire le |passer le |commencer le )?(test|quiz|اختبار)( stp| svp)?[ !.]*$")
_STOP = re.compile(r"^(stop|arrete|arreter|annuler|yezzi|bara|خلاص|وقف)\b")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def wants_assessment(text: str) -> bool:
    n = nlu.normalize(text)
    return bool(_START.search(n) or _SHORT_START.match(n))


def active(db: Session, user: User) -> Optional[CompetenceAssessment]:
    return db.scalar(select(CompetenceAssessment).where(CompetenceAssessment.user_id == user.id,
                                                        CompetenceAssessment.status == "in_progress")
                     .order_by(CompetenceAssessment.created_at.desc()))


def latest_report(db: Session, user: User) -> Optional[CompetenceAssessment]:
    return db.scalar(select(CompetenceAssessment).where(CompetenceAssessment.user_id == user.id,
                                                        CompetenceAssessment.status == "completed")
                     .order_by(CompetenceAssessment.completed_at.desc()))


# ---------------------------------------------------------------------------
# Banque de questions (tâche 16)
# ---------------------------------------------------------------------------
def _bank_snapshot(q: Tuple[str, str, str, List[str], int]) -> Dict[str, Any]:
    return {"code": q[0], "competence": q[1], "kind": "qcm", "text": q[2], "options": list(q[3]), "correct": q[4],
            "difficulty": BANK_DIFFICULTY.get(q[0], 2), "keywords": [], "programs": []}


def question_bank(db: Session) -> List[Dict[str, Any]]:
    """Questions actives de la base (instantanés figés dans l'état de l'entretien) ; banque intégrée en secours."""
    try:
        rows = db.scalars(select(CompetenceQuestion).where(CompetenceQuestion.is_active.is_(True))
                          .order_by(CompetenceQuestion.code)).all()
    except Exception:
        db.rollback()
        rows = []
    out = [{"code": q.code, "competence": q.competence, "kind": q.kind, "text": q.text,
            "options": list(q.options or []), "correct": q.correct_index, "difficulty": q.difficulty or 2,
            "keywords": list(q.expected_keywords or []), "programs": list(q.program_slugs or [])}
           for q in rows if q.kind == "ouverte" or (q.options and q.correct_index is not None)]
    return out or [_bank_snapshot(q) for q in BANK]


def _bank_question(code: str) -> Optional[Dict[str, Any]]:
    return next((_bank_snapshot(q) for q in BANK if q[0] == code), None)


# ---------------------------------------------------------------------------
# Choix des compétences et des questions (tâche 17)
# ---------------------------------------------------------------------------
def target_programs(db: Session, user: User) -> List[Program]:
    """Formations demandées par le candidat (candidatures non refusées), les plus récentes d'abord."""
    apps = db.scalars(select(Application).where(Application.user_id == user.id,
                                                Application.status != ApplicationStatus.rejected)
                      .order_by(Application.created_at.desc())).all()
    seen, out = set(), []
    for a in apps:
        if a.program is not None and a.program_id not in seen:
            seen.add(a.program_id)
            out.append(a.program)
    return out


def criteria_for(db: Session, programs: List[Program]) -> Dict[str, List[CompetenceCriterion]]:
    if not programs:
        return {}
    try:
        rows = db.scalars(select(CompetenceCriterion)
                          .where(CompetenceCriterion.program_id.in_([p.id for p in programs]))).all()
    except Exception:
        db.rollback()
        return {}
    by_slug = {p.id: p.slug for p in programs}
    out: Dict[str, List[CompetenceCriterion]] = {}
    for r in rows:
        out.setdefault(by_slug[r.program_id], []).append(r)
    return out


def _families(prof: Optional[AcademicProfile]) -> List[str]:
    """Compétences à évaluer selon les formations recommandées (ou, à défaut, les centres d'intérêt)."""
    recos = list(((prof.orientation_state or {}).get("recommendations") or []) if prof else [])
    text = " ".join(recos) + " " + (prof.favorite_subjects if prof else "") + " " + (prof.career_goals if prof else "")
    n = nlu.normalize(text)
    fams = ["logique"]
    tech = bool(re.search(r"iit|informat|data|logiciel|mecatron|seier|prepa|ingenieur|math|physique", n))
    biz = bool(re.search(r"isb|business|finance|compta|marketing|management|gestion|eco|logisti|rh", n))
    law = bool(re.search(r"droit|juri|avocat", n))
    if tech or not (biz or law):
        fams += ["maths", "informatique"]
    if biz:
        fams += ["maths", "gestion"] if "maths" not in fams else ["gestion"]
    if law and "gestion" not in fams:
        fams += ["gestion"]
    fams.append("langues")
    return list(dict.fromkeys(fams))


def choose_families(db: Session, user: User, prof: Optional[AcademicProfile]) -> Tuple[List[str], str]:
    """Compétences à évaluer : critères des formations demandées (par poids décroissant), sinon profil."""
    programs = target_programs(db, user)
    crit = criteria_for(db, programs)
    weights: Dict[str, int] = {}
    for rows in crit.values():
        for r in rows:
            if r.competence != "motivation":
                weights[r.competence] = max(weights.get(r.competence, 0), r.weight or 1)
    if weights:
        fams = ["logique"] + sorted(weights, key=lambda k: -weights[k])
        return list(dict.fromkeys(fams)), "critères des formations demandées"
    return _families(prof), "profil d'orientation"


def _slots(fams: List[str], bank: List[Dict[str, Any]]) -> List[str]:
    """Compétence de chaque question : 2 en logique, 1 à 2 par autre compétence, 7 au plus, selon les questions
    disponibles (le total annoncé au candidat ne change plus ensuite)."""
    available = {}
    for q in bank:
        if q["kind"] == "qcm":
            available[q["competence"]] = available.get(q["competence"], 0) + 1
    slots: List[str] = []
    for fam in fams:
        quota = 2 if fam == "logique" or len(fams) <= 3 else 1
        slots += [fam] * min(quota, available.get(fam, 0))
    return slots[:MAX_QCM]


def pick_question(bank: List[Dict[str, Any]], competence_name: str, level: int, asked: List[str],
                  targets: List[str]) -> Optional[Dict[str, Any]]:
    """Question non posée de la compétence : réservée aux formations demandées d'abord, puis la difficulté la plus
    proche du niveau courant."""
    pool = [q for q in bank if q["kind"] == "qcm" and q["competence"] == competence_name and q["code"] not in asked
            and (not q["programs"] or set(q["programs"]) & set(targets))]
    if not pool:
        return None
    return min(pool, key=lambda q: (0 if set(q["programs"]) & set(targets) else 1,
                                    abs((q["difficulty"] or 2) - level), q["difficulty"] or 2, q["code"]))


def _open_question(bank: List[Dict[str, Any]]) -> Dict[str, Any]:
    q = next((q for q in bank if q["kind"] == "ouverte" and q["competence"] == "motivation"), None)
    return q or {"code": "motivation", "competence": "motivation", "kind": "ouverte", "text": MOTIVATION_QUESTION,
                 "options": [], "correct": None, "difficulty": 2, "keywords": [], "programs": []}


# ---------------------------------------------------------------------------
# État (v2) et progression
# ---------------------------------------------------------------------------
def _upgrade_state(st: Dict[str, Any]) -> Dict[str, Any]:
    """Entretien commencé avant la tâche 17 (liste fixe de questions) : converti sans perdre les réponses."""
    if st.get("v") == 2:
        return st
    plan, idx = list(st.get("plan") or []), int(st.get("index") or 0)
    current = _bank_question(plan[idx]) if idx < len(plan) else None
    return {"v": 2, "slots": [(_bank_question(c) or {}).get("competence", "logique") for c in plan], "index": idx,
            "current": current, "asked": plan[:idx + (1 if current else 0)], "level": {},
            "results": dict(st.get("results") or {}), "answers": dict(st.get("answers") or {}),
            "competences": {c: (_bank_question(c) or {}).get("competence") for c in plan},
            "non_evaluable": [], "retries": 0, "targets": [], "families_from": "profil d'orientation",
            "open": _open_question([]), **({"motivation": st["motivation"]} if "motivation" in st else {})}


def progress(st: Dict[str, Any]) -> Tuple[int, int]:
    """(numéro de la question en cours, nombre total de questions), question ouverte comprise."""
    st = _upgrade_state(st or {})
    return st["index"] + 1, len(st["slots"]) + 1


def _format_question(idx: int, total: int, q: Optional[Dict[str, Any]], open_q: Dict[str, Any]) -> str:
    if q is None:
        return f"**Question {idx}/{total}** — {open_q['text']}"
    opts = "\n".join(f"- **{'abcd'[i]})** {o}" for i, o in enumerate(q["options"]))
    return f"**Question {idx}/{total}** — {q['text']}\n{opts}"


def _next_question(st: Dict[str, Any], bank: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    while st["index"] < len(st["slots"]):
        comp = st["slots"][st["index"]]
        q = pick_question(bank, comp, st["level"].get(comp, START_LEVEL), st["asked"], st["targets"])
        if q is not None:
            st["asked"].append(q["code"])
            st["competences"][q["code"]] = comp
            return q
        st["slots"].pop(st["index"])     # plus de question pour cette compétence (banque modifiée entre-temps)
    return None


def parse_choice(answer: str, options: List[str]) -> Optional[int]:
    n = nlu.normalize(answer).strip()
    m = re.match(r"^(?:reponse\s*)?\(?([abcd1-4])\)?(?:[\s.)]|$)", n)
    if m:
        c = m.group(1)
        idx = "abcd".index(c) if c in "abcd" else int(c) - 1
        return idx if idx < len(options) else None
    for i, o in enumerate(options):
        if nlu.normalize(o) and nlu.normalize(o) in n:
            return i
    return None


def score_motivation(answer: str, prof: Optional[AcademicProfile],
                     keywords: Optional[List[str]] = None) -> Tuple[Optional[int], List[str], Optional[str]]:
    """Réponse ouverte : (score, remarques, motif de non-évaluation). Score None si la réponse ne peut pas être
    évaluée de façon fiable (trop courte, sans texte)."""
    words = re.findall(r"\w+", answer)
    if len(words) < MIN_OPEN_WORDS:
        return None, [], f"réponse trop courte ({len(words)} mot(s)) pour être évaluée de façon fiable"
    notes: List[str] = []
    score = 20
    if len(words) >= 40:
        score += 35; notes.append("réponse développée")
    elif len(words) >= 15:
        score += 20; notes.append("réponse correcte mais courte")
    else:
        notes.append("réponse très brève")
    n = nlu.normalize(answer)
    if re.search(r"metier|travailler|devenir|projet|objectif|carriere|futur|nkhdem|nwalli|نخدم", n):
        score += 20; notes.append("projet professionnel exprimé")
    if re.search(r"parce que|car |passion|j'?aime|interesse|motive|n7eb|نحب", n):
        score += 15; notes.append("motivation argumentée")
    if prof and prof.career_goals:
        from .orientation import _tags_in
        if set(_tags_in(answer)) & set(_tags_in(f"{prof.career_goals} {prof.favorite_subjects}")):
            score += 10; notes.append("cohérente avec ton profil d'orientation")
    if keywords:
        found = [k for k in keywords if nlu.normalize(k) in n]
        notes.append(f"éléments attendus présents : {len(found)}/{len(keywords)}")
        score = round(score * 0.7 + 30 * len(found) / len(keywords))
    return min(score, 100), notes, None


def _level(pct: int) -> str:
    return "solide" if pct >= 75 else "correct" if pct >= 50 else "à renforcer"


# ---------------------------------------------------------------------------
# Rapport (tâche 18)
# ---------------------------------------------------------------------------
def _criteria_report(db: Session, user: User, scores: Dict[str, int]) -> List[Dict[str, Any]]:
    programs = target_programs(db, user)
    crit = criteria_for(db, programs)
    out = []
    for p in programs:
        rows = crit.get(p.slug)
        default = not rows
        items = [{"competence": r.competence, "min_score": r.min_score, "weight": r.weight or 1} for r in rows] \
            if rows else [{"competence": k, "min_score": DEFAULT_MIN_SCORE, "weight": 1} for k in scores]
        evaluated, met, total_w, met_w = [], 0, 0, 0
        for it in items:
            score = scores.get(it["competence"])
            status = "non_evalue" if score is None else "atteint" if score >= it["min_score"] else "non_atteint"
            evaluated.append({**it, "label": COMPETENCE_LABELS.get(it["competence"], it["competence"]),
                              "score": score, "status": status})
            if score is not None:
                total_w += it["weight"]
                if status == "atteint":
                    met += 1
                    met_w += it["weight"]
        out.append({"program": p.slug, "program_name": p.name, "default_criteria": default, "criteria": evaluated,
                    "met": met, "evaluated": sum(e["status"] != "non_evalue" for e in evaluated),
                    "fit": round(100 * met_w / total_w) if total_w else None})
    return out


def _synthesis(scores: Dict[str, int], overall: int, criteria: List[Dict[str, Any]],
               non_evaluable: List[Dict[str, Any]]) -> str:
    parts = [f"Score global indicatif : {overall}/100."]
    strong = [COMPETENCE_LABELS.get(k, k) for k, v in scores.items() if v >= 75]
    weak = [COMPETENCE_LABELS.get(k, k) for k, v in scores.items() if v < 50]
    if strong:
        parts.append("Points forts : " + ", ".join(strong) + ".")
    if weak:
        parts.append("À renforcer : " + ", ".join(weak) + ".")
    for c in criteria:
        if c["fit"] is None:
            parts.append(f"{c['program_name']} : aucun critère évaluable.")
            continue
        missing = [x["label"] for x in c["criteria"] if x["status"] == "non_atteint"]
        parts.append(f"{c['program_name']} : {c['met']}/{c['evaluated']} critère(s) atteint(s)"
                     + (" (critères par défaut, non fixés par l'établissement)" if c["default_criteria"] else "")
                     + (f" ; non atteint(s) : {', '.join(missing)}" if missing else "") + ".")
    if non_evaluable:
        parts.append(f"{len(non_evaluable)} réponse(s) n'ont pas pu être évaluées de façon fiable : elles ne "
                     f"comptent pas dans les scores.")
    return " ".join(parts)


def build_report(db: Session, user: User, st: Dict[str, Any]) -> Dict[str, Any]:
    st = _upgrade_state(st)
    per: Dict[str, List[int]] = {}
    for code, ok in (st.get("results") or {}).items():
        comp = (st.get("competences") or {}).get(code) or (_bank_question(code) or {}).get("competence")
        if comp:
            per.setdefault(comp, []).append(100 if ok else 0)
    scores = {fam: round(sum(v) / len(v)) for fam, v in per.items()}
    mot = st.get("motivation") or {}
    if mot.get("score") is not None:
        scores["motivation"] = mot["score"]
    overall = round(sum(scores.values()) / len(scores)) if scores else 0
    non_evaluable = list(st.get("non_evaluable") or [])
    reliability = {k: ("limitée (une seule question)" if len(per.get(k, [])) == 1 else "correcte")
                   for k in per}
    if "motivation" in scores:
        reliability["motivation"] = "indicative (critères simples sur le texte)"
    prof = db.scalar(select(AcademicProfile).where(AcademicProfile.user_id == user.id))
    recos = list(((prof.orientation_state or {}).get("recommendations") or []) if prof else [])
    criteria = _criteria_report(db, user, scores)
    return {
        "scores": scores,
        "levels": {k: _level(v) for k, v in scores.items()},
        "overall": overall,
        "strengths": [COMPETENCE_LABELS.get(k, k) for k, v in scores.items() if v >= 75],
        "to_improve": [COMPETENCE_LABELS.get(k, k) for k, v in scores.items() if v < 50],
        "reliability": reliability,
        "non_evaluable": non_evaluable,
        "criteria": criteria,
        "synthesis": _synthesis(scores, overall, criteria, non_evaluable),
        "families_from": st.get("families_from"),
        "difficulty_path": [{"code": c, "competence": (st.get("competences") or {}).get(c),
                             "correct": (st.get("results") or {}).get(c)} for c in st.get("asked") or []],
        "motivation_notes": mot.get("notes", []),
        "recommended_programs": recos,
        "answered": len(st.get("results") or {}) + len([x for x in non_evaluable if x.get("kind") == "qcm"])
                    + (1 if mot else 0),
        "generated_at": _now().isoformat(),
        "disclaimer": "Évaluation automatique et indicative, sans valeur de sélection.",
    }


def report_markdown(report: Dict[str, Any]) -> str:
    lines = ["📋 **Rapport de compétences**", "",
             f"Score global : **{report['overall']}/100**", ""]
    for k, v in report["scores"].items():
        bar = "█" * (v // 20) + "░" * (5 - v // 20)
        lines.append(f"- {COMPETENCE_LABELS.get(k, k)} : {bar} {v}/100 ({report['levels'][k]})")
    lines.append("")
    if report["strengths"]:
        lines.append("**Points forts** : " + ", ".join(report["strengths"]))
    if report["to_improve"]:
        lines.append("**À renforcer** : " + ", ".join(report["to_improve"]))
    if report.get("motivation_notes"):
        lines.append("**Motivation** : " + ", ".join(report["motivation_notes"]))
    for c in report.get("criteria") or []:
        if c.get("fit") is None:
            continue
        lines.append(f"**{c['program_name']}** : {c['met']}/{c['evaluated']} critère(s) atteint(s)"
                     + (" — critères par défaut" if c["default_criteria"] else ""))
    if report.get("non_evaluable"):
        lines.append("**Non évaluable de façon fiable** : "
                     + " ; ".join(f"{x.get('label') or x.get('code')} ({x['reason']})" for x in report["non_evaluable"]))
    if report.get("recommended_programs"):
        lines += ["", "Formations recommandées lors de ton orientation : "
                  + ", ".join(f"`{s}`" for s in report["recommended_programs"])]
    lines += ["", f"> ℹ️ {report['disclaimer']} Retrouve ce rapport dans ton espace (Profil)."]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Déroulé
# ---------------------------------------------------------------------------
def start(db: Session, user: User) -> str:
    current = active(db, user)
    if current is not None:
        st = _upgrade_state(copy.deepcopy(current.state or {}))
        idx, total = progress(st)
        return "On reprend ton entretien de compétences.\n\n" + _format_question(idx, total, st["current"], st["open"])
    prof = db.scalar(select(AcademicProfile).where(AcademicProfile.user_id == user.id))
    bank = question_bank(db)
    fams, origin = choose_families(db, user, prof)
    st: Dict[str, Any] = {"v": 2, "slots": _slots(fams, bank), "index": 0, "current": None, "asked": [],
                          "level": {}, "results": {}, "answers": {}, "competences": {}, "non_evaluable": [],
                          "retries": 0, "targets": [p.slug for p in target_programs(db, user)],
                          "families_from": origin, "open": _open_question(bank)}
    st["current"] = _next_question(st, bank)
    db.add(CompetenceAssessment(user_id=user.id, status="in_progress", state=st))
    db.commit()
    total = len(st["slots"]) + 1
    return INTRO.format(n=total) + "\n\n" + _format_question(1, total, st["current"], st["open"])


def answer(db: Session, user: User, text: str) -> str:
    """Enregistre la réponse à la question en cours ; renvoie la question suivante ou le rapport final."""
    a = active(db, user)
    if a is None:
        return start(db, user)
    st = _upgrade_state(copy.deepcopy(a.state or {}))
    total = len(st["slots"]) + 1
    if _STOP.search(nlu.normalize(text)):
        a.status = "abandoned"
        db.commit()
        return "Entretien de compétences arrêté. Écris « test de compétences » quand tu veux le reprendre depuis le début."
    q = st.get("current")
    if q is not None:
        choice = parse_choice(text, q["options"])
        prefix = "Réponse enregistrée ✅"
        if choice is None:
            if not st.get("retries"):
                st["retries"] = 1
                a.state = st
                flag_modified(a, "state")
                db.commit()
                return ("Réponds par la lettre de ton choix (a, b, c ou d).\n\n"
                        + _format_question(st["index"] + 1, total, q, st["open"]))
            # Deuxième réponse non comprise : question signalée « non évaluable », sans effet sur le score
            st["non_evaluable"] = st["non_evaluable"] + [{
                "code": q["code"], "competence": q["competence"], "kind": "qcm",
                "label": COMPETENCE_LABELS.get(q["competence"], q["competence"]),
                "reason": "réponse non comprise deux fois", "answer": text[:300]}]
            prefix = "Réponse non comprise : question notée « non évaluable » ⚠️"
        else:
            ok = choice == q["correct"]
            st["results"] = {**st["results"], q["code"]: ok}
            st["answers"] = {**st["answers"], q["code"]: "abcd"[choice]}
            comp = q["competence"]
            st["level"] = {**st["level"], comp: max(1, min(3, st["level"].get(comp, START_LEVEL) + (1 if ok else -1)))}
        st["retries"] = 0
        st["index"] += 1
        bank = question_bank(db)
        st["current"] = _next_question(st, bank)
        total = len(st["slots"]) + 1
        a.state = st
        flag_modified(a, "state")
        db.commit()
        return f"{prefix}\n\n" + _format_question(st["index"] + 1, total, st["current"], st["open"])
    prof = db.scalar(select(AcademicProfile).where(AcademicProfile.user_id == user.id))
    score, notes, reason = score_motivation(text, prof, st["open"].get("keywords"))
    st["motivation"] = {"answer": text[:2000], "score": score, "notes": notes}
    if reason:
        st["non_evaluable"] = st["non_evaluable"] + [{"code": st["open"]["code"], "competence": "motivation",
                                                      "kind": "ouverte", "label": COMPETENCE_LABELS["motivation"],
                                                      "reason": reason, "answer": text[:300]}]
    report = build_report(db, user, st)
    a.state, a.report, a.status, a.completed_at = st, report, "completed", _now()
    flag_modified(a, "state")
    db.commit()
    return report_markdown(report)
