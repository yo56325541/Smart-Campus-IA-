"""Tâche 15 : l'agent relié à la préinscription et à la réservation d'entretien.

Déroulé, toujours dans cet ordre :
1. **Collecte** : le LLM extrait l'action voulue et la formation citée (sortie JSON contrainte, schéma Pydantic) ;
   Python résout la formation dans le catalogue, cherche le dossier ou les créneaux libres et demande ce qui manque
   (choix numéroté).
2. **Récapitulatif** : l'agent affiche exactement ce qui sera fait (formation, année, créneau…).
3. **Confirmation** : rien n'est écrit sans un « oui » explicite du candidat au tour suivant. Une autre réponse
   annule l'action, et le message est traité normalement.
4. **Exécution** par les routes existantes de l'API (mêmes contrôles : propriétaire du dossier, statut, verrou du
   créneau, notifications) ; le résultat est journalisé dans `agent_actions`.
Les identifiants (candidat, dossier, créneau) viennent toujours du JWT et de la base, jamais du modèle.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Literal, Optional, Tuple

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import llm_nlu as nlu, scheduling
from .config import settings
from .models import AgentAction, Application, ApplicationStatus, InterviewAppointment, Program, User

logger = logging.getLogger("smartcampus.agent")

PENDING = ("collecte", "a_confirmer")
PENDING_TTL = timedelta(minutes=30)
MAX_OPTIONS = 5


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def next_academic_year(now: Optional[datetime] = None) -> str:
    """Année de la prochaine rentrée : à partir de juillet, celle de l'année suivante."""
    now = now or _now()
    start = now.year + (1 if now.month >= 7 else 0)
    return f"{start}-{start + 1}"


# ---------------------------------------------------------------------------
# Paramètres de la demande (LLM, schéma contraint ; règles en secours)
# ---------------------------------------------------------------------------
class ActionParams(BaseModel):
    action: Literal["consulter", "creer", "soumettre", "reserver", "annuler"]
    programme: Optional[str] = Field(default=None, max_length=200)


_ACTIONS = {"preinscription": ["consulter", "creer", "soumettre"], "booking": ["consulter", "reserver", "annuler"]}
_PARAM_SYSTEM = (
    "Tu extrais les paramètres d'une demande d'un candidat à l'IIT ou à l'ISB (Sfax). Messages en français, anglais "
    "ou derja tunisienne. Réponds uniquement en JSON : {\"action\": une des actions proposées, \"programme\": la "
    "formation citée telle qu'écrite, ou null}. Actions : consulter (connaître l'état, la date, les créneaux), "
    "creer (s'inscrire, se préinscrire, créer un dossier), soumettre (envoyer, déposer, valider son dossier), "
    "reserver (prendre ou fixer un rendez-vous, choisir un créneau), annuler (annuler son rendez-vous)."
)
_RULES = [
    ("annuler", r"annul|cancel|ilgh|nfasa5|nfasakh|نلغي|الغاء|إلغاء"),
    ("soumettre", r"soumet|soumis|submit|envoyer mon dossier|valider mon dossier|deposer mon dossier|nab3ath"),
    ("reserver", r"reserv|book|prendre (un )?rendez|fixer|choisir (un )?creneau|n7ajez|na7jez|نحجز|ne5ou maw3ed"),
    ("creer", r"inscri|postuler|candidat(er|ure)|creer (mon|un) dossier|apply|register|netsajel|nsajel|نسجل|ترشح"),
]


def extract_params(text: str, tool: str) -> Tuple[ActionParams, str]:
    allowed = _ACTIONS[tool]
    if (settings.nlu_engine or "").lower() == "qwen":
        params = _extract_qwen(text, allowed)
        if params is not None:
            return params, "llm"
    n = nlu.normalize(text)
    action = next((a for a, pat in _RULES if a in allowed and re.search(pat, n)), "consulter")
    return ActionParams(action=action, programme=None), "regles"


def _extract_qwen(text: str, allowed: List[str]) -> Optional[ActionParams]:
    from .services_llm import resolve_active_model_name
    schema = ActionParams.model_json_schema()
    schema["properties"]["action"] = {"type": "string", "enum": allowed}
    schema["properties"]["programme"] = {"type": ["string", "null"]}
    schema["required"] = ["action", "programme"]
    model = settings.nlu_llm_model or resolve_active_model_name()
    payload = {"model": model, "stream": False, "format": schema, "think": False,
               "messages": [{"role": "system", "content": _PARAM_SYSTEM + f" Actions proposées : {', '.join(allowed)}."},
                            {"role": "user", "content": text[:800]}],
               "options": {"temperature": 0, "num_predict": 60, "num_ctx": settings.llm_compact_num_ctx},
               **({"keep_alive": settings.ollama_keep_alive} if settings.ollama_keep_alive else {})}
    try:
        with httpx.Client(timeout=max(settings.agent_router_timeout_seconds, 8.0)) as client:
            r = client.post(f"{settings.ollama_base_url.rstrip('/')}/api/chat", json=payload)
            r.raise_for_status()
            params = ActionParams.model_validate(json.loads((r.json().get("message") or {}).get("content") or ""))
        return params if params.action in allowed else None
    except (httpx.HTTPError, ValueError, ValidationError) as exc:
        logger.warning(f"Paramètres de l'action indisponibles ({type(exc).__name__}) : règles de secours.")
        return None


# ---------------------------------------------------------------------------
# Résolution dans le catalogue et dans le dossier
# ---------------------------------------------------------------------------
def match_programs(db: Session, text: str) -> List[Program]:
    """Formations actives dont l'intitulé (ou le slug) recouvre le texte ; les meilleures d'abord."""
    from .subject_matching import lexical_similarity
    if not text or len(nlu.normalize(text)) < 3:
        return []
    n = nlu.normalize(text)
    inst = "IIT" if re.search(r"\biit\b", n) else "ISB" if re.search(r"\bisb\b", n) else None
    scored = []
    for p in db.scalars(select(Program).where(Program.is_active.is_(True))).all():
        if inst and p.institution.value != inst:
            continue
        label = f"{p.name} {p.slug.replace('-', ' ')}"
        score = lexical_similarity(text, label)
        if score >= 0.34:
            scored.append((score, p))
    scored.sort(key=lambda x: (-x[0], x[1].name))
    if scored and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 0.25):
        return [scored[0][1]]
    return [p for _, p in scored[:MAX_OPTIONS]]


def _apps(db: Session, user: User) -> List[Application]:
    return db.scalars(select(Application).where(Application.user_id == user.id)
                      .order_by(Application.created_at.desc())).all()


def _active_interview(db: Session, app: Application) -> Optional[InterviewAppointment]:
    iv = db.scalar(select(InterviewAppointment).where(InterviewAppointment.application_id == app.id))
    return iv if iv is not None and iv.status.value != "annule" else None


def _program_label(p: Optional[Program]) -> str:
    return f"{p.name} ({p.institution.value})" if p is not None else "formation"


def _slot_label(slot) -> str:
    from .agent import fr_date
    kind = "en ligne" if slot.interview_type.value == "en_ligne" else "sur place"
    return f"{fr_date(slot.starts_at)} ({slot.duration_minutes} min, {kind})"


# ---------------------------------------------------------------------------
# Actions en attente (état conversationnel)
# ---------------------------------------------------------------------------
def pending(db: Session, conversation_id, user: Optional[User]) -> Optional[AgentAction]:
    if user is None:
        return None
    try:
        a = db.scalar(select(AgentAction).where(AgentAction.conversation_id == conversation_id,
                                                AgentAction.user_id == user.id, AgentAction.status.in_(PENDING))
                      .order_by(AgentAction.created_at.desc()).limit(1))
    except Exception:
        db.rollback()
        return None
    if a is not None and _now() - _aware(a.updated_at or a.created_at) > PENDING_TTL:
        a.status = "expiree"
        db.commit()
        return None
    return a


def _save(db: Session, conv_id, user: User, tool: str, action: str, status: str, params: Dict[str, Any]) -> AgentAction:
    for old in db.scalars(select(AgentAction).where(AgentAction.conversation_id == conv_id,
                                                    AgentAction.status.in_(PENDING))).all():
        old.status = "annulee"       # une seule action en attente par conversation
    a = AgentAction(conversation_id=conv_id, user_id=user.id, tool=tool, action=action, status=status, params=params)
    db.add(a)
    db.commit()
    return a


_YES = re.compile(r"^(oui|ouais|yes|yep|ok|okay|d'?accord|je confirme|confirme|confirmer|vas-?y|go|valide|"
                  r"ey+|eyh|ih|behi|bahi|mrigel|tamam|نعم|ايه|اي|باهي|موافق)\b")
_NO = re.compile(r"^(non|no|nope|pas maintenant|annule|annuler|stop|la|le|lé|la2|لا|بلاش)\b")


def confirmation(text: str) -> Optional[bool]:
    """Réponse explicite au récapitulatif : True (oui), False (non), None (autre message)."""
    n = nlu.normalize(text).strip(" .!?")
    if len(n.split()) > 8:
        return None
    if _NO.match(n) or re.search(r"\b(ne|n')\s*\w*\s*(pas|plus)\b", n):
        return False
    if _YES.match(n):
        return True
    return None


def _recap(tool: str, action: str, params: Dict[str, Any]) -> str:
    if action == "creer":
        body = (f"Je vais créer ta **préinscription** (dossier en brouillon) :\n- Formation : **{params['label']}**\n"
                f"- Année universitaire : **{params['academic_year']}**")
    elif action == "soumettre":
        body = (f"Je vais **soumettre** ton dossier :\n- Formation : **{params['label']}**\n"
                "- Après la soumission, il ne sera plus modifiable et pourra être examiné.")
    elif action == "reserver":
        body = (f"Je vais **réserver** ce créneau d'entretien :\n- Formation : **{params['program_label']}**\n"
                f"- Créneau : **{params['slot_label']}**")
    else:
        body = (f"Je vais **annuler** ton entretien :\n- Formation : **{params['label']}**\n"
                f"- Prévu le : **{params['interview_label']}**")
    return body + "\n\nTu confirmes ? Réponds **oui** pour valider ou **non** pour annuler."


def _options_text(question: str, options: List[Dict[str, Any]]) -> str:
    lines = [question] + [f"{i + 1}. {o['label']}" for i, o in enumerate(options)]
    return "\n".join(lines) + "\n\nRéponds par le numéro de ton choix."


# ---------------------------------------------------------------------------
# Préparation (collecte puis récapitulatif)
# ---------------------------------------------------------------------------
def prepare(db: Session, user: User, conv_id, tool: str, text: str) -> Tuple[str, str]:
    """Réponse de l'agent (collecte, récapitulatif ou consultation) et étape de trace."""
    params, by = extract_params(text, tool)
    action = params.action
    if tool == "preinscription":
        if action == "creer":
            return _prepare_create(db, user, conv_id, params.programme or text) + (f"preinscription:creer[{by}]",)
        if action == "soumettre":
            return _prepare_submit(db, user, conv_id), f"preinscription:soumettre[{by}]"
        return dossier_status(db, user), f"preinscription:consulter[{by}]"
    if action == "reserver":
        return _prepare_booking(db, user, conv_id), f"booking:reserver[{by}]"
    if action == "annuler":
        return _prepare_cancel(db, user, conv_id), f"booking:annuler[{by}]"
    from .agent import booking_reply
    return booking_reply(db, user), f"booking:consulter[{by}]"


def _create_params(p: Program) -> Dict[str, Any]:
    return {"program_id": str(p.id), "label": _program_label(p), "academic_year": next_academic_year()}


def _prepare_create(db: Session, user: User, conv_id, programme: str) -> Tuple[str]:
    programs = match_programs(db, programme)
    if len(programs) == 1:
        params = _create_params(programs[0])
        _save(db, conv_id, user, "preinscription", "creer", "a_confirmer", params)
        return (_recap("preinscription", "creer", params),)
    if programs:
        options = [{"program_id": str(p.id), "label": _program_label(p)} for p in programs]
        _save(db, conv_id, user, "preinscription", "creer", "collecte", {"stage": "programme", "options": options})
        return (_options_text("Plusieurs formations correspondent. Laquelle veux-tu ?", options),)
    _save(db, conv_id, user, "preinscription", "creer", "collecte", {"stage": "programme", "options": []})
    return ("À quelle formation veux-tu te préinscrire ? Donne son nom (par exemple « licence en génie logiciel "
            "IIT »).",)


def _prepare_submit(db: Session, user: User, conv_id) -> str:
    drafts = [a for a in _apps(db, user) if a.status == ApplicationStatus.draft]
    if not drafts:
        return "Tu n'as aucun dossier en brouillon à soumettre. " + dossier_status(db, user)
    options = [{"application_id": str(a.id), "label": f"{_program_label(a.program)} — {a.academic_year}"}
               for a in drafts[:MAX_OPTIONS]]
    if len(options) == 1:
        params = {**options[0]}
        _save(db, conv_id, user, "preinscription", "soumettre", "a_confirmer", params)
        return _recap("preinscription", "soumettre", params)
    _save(db, conv_id, user, "preinscription", "soumettre", "collecte", {"stage": "dossier", "options": options})
    return _options_text("Quel dossier veux-tu soumettre ?", options)


def _slot_options(db: Session, app: Application) -> List[Dict[str, Any]]:
    inst = app.program.institution.value if app.program else None
    return [{"slot_id": str(s.id), "application_id": str(app.id), "label": _slot_label(s),
             "slot_label": _slot_label(s), "program_label": _program_label(app.program)}
            for s in scheduling.available_slots(db, inst)[:MAX_OPTIONS]]


def _prepare_booking(db: Session, user: User, conv_id) -> str:
    bookable = [a for a in _apps(db, user)
                if a.status in scheduling.BOOKABLE_STATUSES and _active_interview(db, a) is None]
    if not bookable:
        drafts = [a for a in _apps(db, user) if a.status == ApplicationStatus.draft]
        if drafts:
            return ("Ton dossier est encore en brouillon : soumets-le d'abord (écris « soumettre mon dossier »), "
                    "puis tu pourras réserver un créneau.")
        from .agent import booking_reply
        return booking_reply(db, user)
    if len(bookable) > 1:
        options = [{"application_id": str(a.id), "label": _program_label(a.program)} for a in bookable[:MAX_OPTIONS]]
        _save(db, conv_id, user, "booking", "reserver", "collecte", {"stage": "dossier", "options": options})
        return _options_text("Pour quelle candidature veux-tu réserver un entretien ?", options)
    return _offer_slots(db, user, conv_id, bookable[0])


def _offer_slots(db: Session, user: User, conv_id, app: Application) -> str:
    options = _slot_options(db, app)
    if not options:
        return (f"Aucun créneau libre pour **{_program_label(app.program)}** pour le moment : de nouveaux créneaux "
                "seront ouverts par le responsable des entretiens.")
    _save(db, conv_id, user, "booking", "reserver", "collecte", {"stage": "creneau", "options": options})
    return _options_text(f"Créneaux libres pour **{_program_label(app.program)}** :", options)


def _prepare_cancel(db: Session, user: User, conv_id) -> str:
    booked = [(a, iv) for a in _apps(db, user) if (iv := _active_interview(db, a)) is not None]
    if not booked:
        return "Tu n'as aucun entretien programmé à annuler."
    from .agent import fr_date
    options = [{"application_id": str(a.id), "label": _program_label(a.program),
                "interview_label": fr_date(iv.scheduled_at)} for a, iv in booked[:MAX_OPTIONS]]
    if len(options) == 1:
        _save(db, conv_id, user, "booking", "annuler", "a_confirmer", options[0])
        return _recap("booking", "annuler", options[0])
    _save(db, conv_id, user, "booking", "annuler", "collecte", {"stage": "dossier", "options": options})
    return _options_text("Quel entretien veux-tu annuler ?",
                         [{"label": f"{o['label']} — {o['interview_label']}"} for o in options])


def dossier_status(db: Session, user: User) -> str:
    apps = _apps(db, user)
    if not apps:
        return ("Tu n'as pas encore de dossier. Dis-moi à quelle formation tu veux te préinscrire et je prépare ta "
                "préinscription.")
    labels = {"draft": "brouillon", "submitted": "soumis", "under_review": "en cours d'examen", "accepted": "accepté",
              "rejected": "refusé"}
    return "Tes dossiers :\n" + "\n".join(f"- **{_program_label(a.program)}** ({a.academic_year}) : "
                                          f"{labels.get(a.status.value, a.status.value)}" for a in apps)


# ---------------------------------------------------------------------------
# Tour suivant : choix, confirmation, exécution
# ---------------------------------------------------------------------------
def _choice(text: str, options: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    n = nlu.normalize(text).strip(" .!?")
    m = re.match(r"^(?:n(?:o|°|umero)?\s*|le |la |choix |option )?([1-9])\b", n)
    if m and 1 <= int(m.group(1)) <= len(options):
        return options[int(m.group(1)) - 1]
    hits = [o for o in options if nlu.normalize(o["label"]).startswith(n) or n in nlu.normalize(o["label"])] \
        if len(n) >= 4 else []
    return hits[0] if len(hits) == 1 else None


def continue_pending(db: Session, user: User, conv_id, action: AgentAction, text: str) -> Optional[Tuple[str, str]]:
    """Réponse au tour qui suit une collecte ou un récapitulatif. None : le message ne répond pas à l'action en
    attente (elle est abandonnée) et doit être traité normalement."""
    params = dict(action.params or {})
    if action.status == "a_confirmer":
        answer = confirmation(text)
        if answer is None:
            action.status = "expiree"
            db.commit()
            return None
        if not answer:
            action.status = "annulee"
            db.commit()
            return "D'accord, je n'ai rien modifié dans ton dossier.", f"{action.tool}:{action.action}:refus"
        return execute(db, user, action), f"{action.tool}:{action.action}:execution"
    # Collecte
    stage = params.get("stage")
    if stage == "programme" and not params.get("options"):
        programs = match_programs(db, text)
        if not programs:
            action.status = "expiree"
            db.commit()
            return None
        action.status = "annulee"
        db.commit()
        return _prepare_create(db, user, conv_id, text)[0], "preinscription:creer:programme"
    chosen = _choice(text, params.get("options") or [])
    if chosen is None:
        if confirmation(text) is False:
            action.status = "annulee"
            db.commit()
            return "D'accord, je n'ai rien modifié dans ton dossier.", f"{action.tool}:{action.action}:refus"
        action.status = "expiree"
        db.commit()
        return None
    action.status = "annulee"     # remplacée par l'étape suivante
    db.commit()
    if action.action == "creer":
        program = db.get(Program, chosen["program_id"])
        if program is None:
            return "Cette formation n'est plus disponible.", "preinscription:creer:introuvable"
        new = _create_params(program)
        _save(db, conv_id, user, "preinscription", "creer", "a_confirmer", new)
        return _recap("preinscription", "creer", new), "preinscription:creer:choix"
    if action.action == "reserver" and stage == "dossier":
        app = db.get(Application, chosen["application_id"])
        if app is None or app.user_id != user.id:
            return "Candidature introuvable.", "booking:reserver:introuvable"
        return _offer_slots(db, user, conv_id, app), "booking:reserver:dossier"
    _save(db, conv_id, user, action.tool, action.action, "a_confirmer", chosen)
    return _recap(action.tool, action.action, chosen), f"{action.tool}:{action.action}:choix"


def execute(db: Session, user: User, action: AgentAction) -> str:
    """Exécution par les routes existantes de l'API (mêmes contrôles et notifications que l'interface)."""
    import uuid as _uuid
    from .routers import applications as app_routes, candidate_services as svc_routes
    from .schemas import ApplicationIn, InterviewBookingIn
    p = dict(action.params or {})
    action.confirmed_at = _now()
    try:
        if action.action == "creer":
            app = app_routes.create_application(
                ApplicationIn(program_id=_uuid.UUID(p["program_id"]), academic_year=p["academic_year"],
                              notes="Préinscription préparée avec l'assistant SmartCampus"), user, db)
            result, msg = {"application_id": str(app.id)}, (
                f"✅ Ta préinscription en **{p['label']}** ({p['academic_year']}) est créée, en brouillon. Dépose tes "
                "pièces (relevés, diplôme, CIN) depuis la page du dossier, puis écris « soumettre mon dossier ».")
        elif action.action == "soumettre":
            app_routes.submit_application(_uuid.UUID(p["application_id"]), user, db)
            result, msg = {"application_id": p["application_id"]}, (
                f"✅ Ton dossier **{p['label']}** est soumis. Tu peux maintenant réserver un entretien "
                "(écris « réserver un entretien »).")
        elif action.action == "reserver":
            iv = svc_routes.book_interview(_uuid.UUID(p["application_id"]),
                                           InterviewBookingIn(slot_id=_uuid.UUID(p["slot_id"])), user, db)
            result, msg = {"interview_id": str(iv.id)}, (
                f"✅ Entretien réservé : **{p['slot_label']}**. Une confirmation et un rappel te seront envoyés.")
        else:
            svc_routes.cancel_interview(_uuid.UUID(p["application_id"]), user, db)
            result, msg = {"application_id": p["application_id"]}, (
                "✅ Ton entretien est annulé et le créneau est libéré. Écris « réserver un entretien » pour en "
                "choisir un autre.")
    except HTTPException as exc:
        db.rollback()
        action = db.merge(action)
        action.status, action.error = "echec", str(exc.detail)[:1000]
        db.commit()
        logger.info(f"AUDIT: action agent '{action.tool}:{action.action}' refusée pour '{user.email}' : {exc.detail}")
        return f"⚠️ Action impossible : {exc.detail}"
    action = db.merge(action)
    action.status, action.result = "executee", result
    db.commit()
    logger.info(f"AUDIT: action agent '{action.tool}:{action.action}' confirmée et exécutée pour '{user.email}'")
    return msg
