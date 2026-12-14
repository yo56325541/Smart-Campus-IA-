"""Outils de l'agent IA (SA-60) et décision de secours.

L'orchestration est faite par le graphe LangGraph de `app/agent_graph.py` (le LLM choisit l'outil parmi les outils
autorisés, voir `app/agent_config.py`). `plan_turn` l'appelle ; `plan_turn_rules` garde la décision par règles
historique, utilisée seulement en secours (LLM indisponible, sortie invalide, routeur configuré en « rules »).

Décision par règles (secours), selon le statut réel de l'utilisateur et le contenu du message :

    étudiant connecté                      visiteur
    ───────────────────────────────────    ───────────────────────────────────
    1. entretien de compétences (SA-77)    1. rendez-vous / équivalence : procédure + invitation
    2. entretien d'orientation (SA-64)     2. description de profil : formations adaptées (SA-64)
    3. rendez-vous (SA-73) / équivalence   3. RAG + modèle fine-tuné (SA-52) + invitation à créer un compte
       (SA-69) : réponse à partir des
       données de son dossier
    4. RAG + modèle fine-tuné (SA-52),
       question d'orientation rappelée

Les outils 1 à 3 répondent sans appel au modèle (données en base, règles, fiches officielles). La trace des
décisions est journalisée et renvoyée dans l'événement final du flux (« tool », « trace »).
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import competence, llm_nlu as nlu, orientation, scheduling, smalltalk
from .config import settings
from .models import Application, ApplicationStatus, Conversation, EquivalenceRequest, InterviewAppointment, User

logger = logging.getLogger("smartcampus.agent")

_BOOKING = re.compile(r"rendez[- ]?vous|\brdv\b|creneau|reserver (un|mon|l)|reservation|date de (mon |l'?)?entretien|"
                      r"entretien d'?admission|passer (mon |l'?)?entretien|maw3ed|maw3id|موعد")
_EQUIVALENCE = re.compile(r"equivalence|mo3adla|m3adla|معادلة|reconnaissance (de|du) (mon )?diplome")

_MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
           "novembre", "décembre"]
_DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def fr_date(dt: datetime) -> str:
    """Date dans le fuseau affiché aux candidats (heure de Tunis par défaut, SA-68 / US-032)."""
    from .notifications import format_local
    return format_local(dt)


@dataclass
class Plan:
    tool: str
    reply: Optional[str] = None                       # réponse complète, sans appel au modèle
    finish: Callable[[str], str] = lambda text: text  # post-traitement de la réponse du modèle
    trace: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Outils « dossier » : rendez-vous et équivalences
# ---------------------------------------------------------------------------
def booking_reply(db: Session, user: Optional[User]) -> str:
    if user is None:
        return ("La réservation d'un entretien d'admission se fait dans l'espace candidat : crée ton compte, "
                "dépose et soumets ta candidature, puis choisis un créneau libre sur la page de ta candidature.")
    apps = db.scalars(select(Application).where(Application.user_id == user.id)
                      .order_by(Application.created_at.desc())).all()
    if not apps:
        return ("Tu n'as pas encore de candidature. Crée-la dans **Candidatures**, soumets-la, puis tu pourras "
                "réserver un créneau d'entretien depuis sa page.")
    lines = []
    for a in apps:
        name = a.program.name if a.program else "Candidature"
        interview = db.scalar(select(InterviewAppointment).where(InterviewAppointment.application_id == a.id))
        if interview is not None and interview.status.value != "annule":
            lines.append(f"- **{name}** : entretien prévu le {fr_date(interview.scheduled_at)} "
                         f"({'en ligne' if interview.interview_type.value == 'en_ligne' else 'sur place'})"
                         + (f" — {interview.location_or_link}" if interview.location_or_link else ""))
        elif a.status in scheduling.BOOKABLE_STATUSES:
            inst = a.program.institution.value if a.program else None
            slots = scheduling.available_slots(db, inst)[:5]
            if slots:
                lines.append(f"- **{name}** : {len(slots)} créneau(x) libre(s), par exemple :")
                lines += [f"  - {fr_date(s.starts_at)} ({s.duration_minutes} min, "
                          f"{'en ligne' if s.interview_type.value == 'en_ligne' else 'sur place'})" for s in slots[:3]]
                lines.append("  Réserve depuis la page de cette candidature (bouton « Réserver »).")
            else:
                lines.append(f"- **{name}** : aucun créneau libre pour le moment ; de nouveaux créneaux seront "
                             "ouverts par le responsable des entretiens.")
        elif a.status == ApplicationStatus.draft:
            lines.append(f"- **{name}** : encore en brouillon — soumets-la pour pouvoir réserver un entretien.")
        else:
            lines.append(f"- **{name}** : statut « {a.status.value} », pas de réservation possible.")
    return "Voici où en sont tes entretiens :\n\n" + "\n".join(lines)


def equivalence_reply(db: Session, user: Optional[User]) -> str:
    base = ("Une demande d'équivalence se dépose depuis ton espace (**Profil → Équivalences**) : diplôme "
            "d'origine, établissement, pays, formation et niveau visés. Une **pré-analyse automatique** "
            "(indicative) est jointe à ta demande ; la décision revient à la commission de l'établissement.")
    if user is None:
        return base + " Il faut d'abord créer ton compte candidat."
    reqs = db.scalars(select(EquivalenceRequest).where(EquivalenceRequest.user_id == user.id)
                      .order_by(EquivalenceRequest.created_at.desc())).all()
    if not reqs:
        return base
    verdicts = {"favorable": "plutôt favorable", "a_examiner": "à examiner", "defavorable": "plutôt défavorable"}
    lines = [base, "", "Tes demandes :"]
    for r in reqs:
        pa = r.pre_analysis or {}
        lines.append(f"- {r.source_diploma} → {r.target_program.name if r.target_program else 'formation'} "
                     f"({r.requested_level}) : statut « {r.status.value} »"
                     + (f", pré-analyse {verdicts.get(pa.get('verdict'), pa.get('verdict'))} ({pa.get('score')}/100)"
                        if pa else ""))
    return "\n".join(lines)


def _dossier_tool(db: Session, user: Optional[User], text: str) -> Optional[tuple]:
    n = nlu.normalize(text)
    if _BOOKING.search(n):
        return "booking", booking_reply(db, user)
    if _EQUIVALENCE.search(n):
        return "equivalence", equivalence_reply(db, user)
    return None


# ---------------------------------------------------------------------------
# Décision
# ---------------------------------------------------------------------------
def plan_turn(db: Session, user: Optional[User], conv: Conversation, text: str) -> Plan:
    """Décision du tour : graphe LangGraph (app/agent_graph.py). Le LLM choisit l'outil parmi les outils activés et
    autorisés ; Python vérifie les permissions et exécute. Les règles ci-dessous ne servent qu'en secours."""
    from .agent_graph import run_agent
    return run_agent(db, user, conv, text)


def plan_turn_rules(db: Session, user: Optional[User], conv: Conversation, text: str) -> Plan:
    """Décision par règles historiques (secours du graphe : LLM indisponible, sortie invalide, routeur « rules »)."""
    student = orientation.is_student(user, conv)
    trace = [f"mode={'etudiant' if student else 'visiteur'}"]

    if student and competence.active(db, user) is not None:
        return Plan("competence", reply=competence.answer(db, user, text), trace=trace + ["competence:reponse"])
    # Politesse seule (« slm », « merci », « bslema ») : avec le moteur de compréhension Qwen, elle est reconnue et
    # rédigée par le modèle (pipeline RAG, intention « politesse ») ; le texte fixe ne sert qu'avec le moteur à règles
    polite = smalltalk.reply(text) if settings.nlu_engine != "qwen" else None
    if polite is not None:
        if student:
            return Plan("smalltalk", reply=orientation.with_suffix(polite, orientation.pending_reminder(db, user)),
                        trace=trace + ["politesse"])
        return Plan("smalltalk", reply=orientation.visitor_reply(polite, text), trace=trace + ["politesse"])

    if student:
        if competence.wants_assessment(text):
            return Plan("competence", reply=competence.start(db, user), trace=trace + ["competence:debut"])
        # Demande sur le dossier (rendez-vous, équivalence) : traitée avant l'entretien, qui ne la prend pas pour
        # une réponse ; la question d'orientation en attente est simplement rappelée
        dossier = _dossier_tool(db, user, text)
        if dossier:
            tool, reply = dossier
            return Plan(tool, reply=orientation.with_suffix(reply, orientation.pending_reminder(db, user)),
                        trace=trace + [f"{tool}:dossier"])
        turn = orientation.handle_message(db, user, text)
        if turn.reply is not None:
            return Plan("orientation", reply=turn.reply, trace=trace + ["orientation:reponse"])

        def finish(answer: str) -> str:
            # Les questions de profil viennent de l'entretien : le modèle ne les repose pas
            return orientation.with_suffix(orientation.remove_profile_questions(answer) or answer, turn.suffix)
        return Plan("rag", finish=finish, trace=trace + ["rag:modele"] + (["orientation:rappel"] if turn.suffix else []))

    dossier = _dossier_tool(db, None, text)
    if dossier:
        tool, reply = dossier
        return Plan(tool, reply=orientation.visitor_reply(reply, text), trace=trace + [f"{tool}:procedure"])
    quick = orientation.profile_suggestions(db, text)
    if quick is not None:
        return Plan("profile_suggestions", reply=orientation.visitor_reply(quick, text),
                    trace=trace + ["profil:suggestions"])
    return Plan("rag", finish=lambda answer: orientation.visitor_reply(answer, text), trace=trace + ["rag:modele"])
