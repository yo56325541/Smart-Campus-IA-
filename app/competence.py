"""Entretien intelligent de compétences et rapport (SA-77), mode étudiant connecté.

- Questions adaptées au profil : familles de compétences choisies d'après les formations recommandées par
  l'entretien d'orientation (informatique / technique, gestion / économie, droit) ; une question à la fois.
- Questions d'aptitude générale à réponse connue (QCM) + une question ouverte de motivation. Aucune information
  universitaire n'est inventée : les formations citées dans le rapport viennent des recommandations déjà sourcées.
- Correction automatique, puis rapport : score par compétence, points forts, points à renforcer, lien avec les
  formations recommandées. Évaluation indicative, sans valeur de sélection.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import llm_nlu as nlu
from .models import AcademicProfile, CompetenceAssessment, User

COMPETENCE_LABELS = {
    "logique": "Raisonnement logique",
    "maths": "Calcul et mathématiques",
    "informatique": "Bases d'informatique",
    "gestion": "Gestion et économie",
    "langues": "Langues (français / anglais)",
    "motivation": "Motivation et projet",
}

# (id, compétence, énoncé, options, index de la bonne réponse)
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
MOTIVATION_QUESTION = ("Dernière question, en quelques phrases : pourquoi ces études t'intéressent-elles, et que "
                       "veux-tu faire après ?")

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


def _plan(fams: List[str]) -> List[str]:
    """Liste ordonnée des questions : 2 en logique, 1 à 2 par autre famille, 7 QCM au plus."""
    chosen: List[str] = []
    per = {"logique": 2}
    for fam in fams:
        qs = [q[0] for q in BANK if q[1] == fam][:per.get(fam, 2 if len(fams) <= 3 else 1)]
        chosen += qs
    return chosen[:7]


def _question(qid: str) -> Tuple[str, str, List[str], int]:
    for q in BANK:
        if q[0] == qid:
            return q[1], q[2], q[3], q[4]
    raise KeyError(qid)


def _format_question(idx: int, total: int, qid: Optional[str]) -> str:
    if qid is None:
        return f"**Question {idx}/{total}** — {MOTIVATION_QUESTION}"
    _, text, options, _ = _question(qid)
    opts = "\n".join(f"- **{'abcd'[i]})** {o}" for i, o in enumerate(options))
    return f"**Question {idx}/{total}** — {text}\n{opts}"


def parse_choice(answer: str, options: List[str]) -> Optional[int]:
    n = nlu.normalize(answer).strip()
    m = re.match(r"^(?:reponse\s*)?\(?([abcd1-4])\)?(?:[\s.)]|$)", n)
    if m:
        c = m.group(1)
        return "abcd".index(c) if c in "abcd" else int(c) - 1
    for i, o in enumerate(options):
        if nlu.normalize(o) and nlu.normalize(o) in n:
            return i
    return None


def score_motivation(answer: str, prof: Optional[AcademicProfile]) -> Tuple[int, List[str]]:
    """Évaluation indicative d'une réponse ouverte : développement, projet, lien avec les formations visées."""
    words = re.findall(r"\w+", answer)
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
    return min(score, 100), notes


def _level(pct: int) -> str:
    return "solide" if pct >= 75 else "correct" if pct >= 50 else "à renforcer"


def build_report(db: Session, user: User, st: Dict[str, Any]) -> Dict[str, Any]:
    per: Dict[str, List[int]] = {}
    for qid, ok in st.get("results", {}).items():
        fam = _question(qid)[0]
        per.setdefault(fam, []).append(100 if ok else 0)
    scores = {fam: round(sum(v) / len(v)) for fam, v in per.items()}
    if "motivation" in st:
        scores["motivation"] = st["motivation"]["score"]
    overall = round(sum(scores.values()) / len(scores)) if scores else 0
    prof = db.scalar(select(AcademicProfile).where(AcademicProfile.user_id == user.id))
    recos = list(((prof.orientation_state or {}).get("recommendations") or []) if prof else [])
    return {
        "scores": scores,
        "levels": {k: _level(v) for k, v in scores.items()},
        "overall": overall,
        "strengths": [COMPETENCE_LABELS[k] for k, v in scores.items() if v >= 75],
        "to_improve": [COMPETENCE_LABELS[k] for k, v in scores.items() if v < 50],
        "motivation_notes": st.get("motivation", {}).get("notes", []),
        "recommended_programs": recos,
        "answered": len(st.get("results", {})) + (1 if "motivation" in st else 0),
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
    if report["motivation_notes"]:
        lines.append("**Motivation** : " + ", ".join(report["motivation_notes"]))
    if report["recommended_programs"]:
        lines += ["", "Formations recommandées lors de ton orientation : "
                  + ", ".join(f"`{s}`" for s in report["recommended_programs"])]
    lines += ["", f"> ℹ️ {report['disclaimer']} Retrouve ce rapport dans ton espace (Profil)."]
    return "\n".join(lines)


def start(db: Session, user: User) -> str:
    current = active(db, user)
    if current is not None:
        st = current.state or {}
        return "On reprend ton entretien de compétences.\n\n" + _format_question(
            st["index"] + 1, len(st["plan"]) + 1, st["plan"][st["index"]] if st["index"] < len(st["plan"]) else None)
    prof = db.scalar(select(AcademicProfile).where(AcademicProfile.user_id == user.id))
    plan = _plan(_families(prof))
    st = {"plan": plan, "index": 0, "results": {}, "answers": {}}
    db.add(CompetenceAssessment(user_id=user.id, status="in_progress", state=st))
    db.commit()
    total = len(plan) + 1
    return INTRO.format(n=total) + "\n\n" + _format_question(1, total, plan[0])


def answer(db: Session, user: User, text: str) -> str:
    """Enregistre la réponse à la question en cours ; renvoie la question suivante ou le rapport final."""
    a = active(db, user)
    if a is None:
        return start(db, user)
    st = dict(a.state or {})
    plan, idx = st["plan"], st["index"]
    total = len(plan) + 1
    if _STOP.search(nlu.normalize(text)):
        a.status = "abandoned"
        db.commit()
        return "Entretien de compétences arrêté. Écris « test de compétences » quand tu veux le reprendre depuis le début."
    if idx < len(plan):
        qid = plan[idx]
        _, _, options, correct = _question(qid)
        choice = parse_choice(text, options)
        if choice is None:
            return "Réponds par la lettre de ton choix (a, b, c ou d).\n\n" + _format_question(idx + 1, total, qid)
        st["results"] = {**st.get("results", {}), qid: choice == correct}
        st["answers"] = {**st.get("answers", {}), qid: "abcd"[choice]}
        st["index"] = idx + 1
        a.state = st
        db.commit()
        nxt = plan[idx + 1] if idx + 1 < len(plan) else None
        return "Réponse enregistrée ✅\n\n" + _format_question(idx + 2, total, nxt)
    prof = db.scalar(select(AcademicProfile).where(AcademicProfile.user_id == user.id))
    score, notes = score_motivation(text, prof)
    st["motivation"] = {"answer": text[:2000], "score": score, "notes": notes}
    report = build_report(db, user, st)
    a.state, a.report, a.status, a.completed_at = st, report, "completed", _now()
    db.commit()
    return report_markdown(report)
