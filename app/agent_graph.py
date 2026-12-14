"""Orchestration de l'agent par LangGraph (tâche 8).

Le graphe remplace la suite de conditions de `agent.plan_turn` : le LLM comprend la demande et choisit un outil
parmi ceux qui sont activés et autorisés (tâche 9) ; Python garde les permissions, les calculs, les validations et
les transactions. Chaque outil réutilise les services existants.

    START → contexte ─┬─ entretien de compétences en cours ──────────────────────────────→ competence_answer ─┐
                      ├─ action en attente (choix / confirmation, tâche 15) ─→ pending_action ─┬─ réponse ───┤
                      │                                                       autre message → decide / secours │
                      ├─ routeur « rules » ───────────────────────────────────────────────→ secours ──────────┤
                      └─ decide (LLM, sortie Pydantic, reprises) ─┬─ décision invalide ───→ secours ──────────┤
                                                                   ├─ validation humaine ──→ human_review ─────┤
                                                                   └─ outil ───────────────→ rag / orientation /│
                                                                                             competence /      │
                                                                                             equivalence /     │
                                                                                             preinscription /  │
                                                                                             booking ──┬───────┤
                                                                                     erreur d'outil └→ recover ┤
                                                                                                        record → END

- **decide** : un appel au modèle déjà chargé, sortie JSON contrainte par le schéma Pydantic `ToolDecision` dont
  l'énumération des outils est limitée aux outils autorisés pour ce mode. Deux essais (sortie invalide), reprise
  automatique LangGraph (`RetryPolicy`) sur erreur réseau. Python vérifie ensuite la décision (outil autorisé,
  confiance) avant toute exécution.
- **secours** : la décision par règles historiques (`agent.plan_turn_rules`) ne sert que si le LLM est indisponible
  ou si sa sortie reste invalide, ou si le routeur est configuré en « rules » (tests, mode sans Qwen).
- **human_review** : demande transmise à un responsable (table `agent_reviews`, statut « a_examiner »), quand le
  LLM le juge nécessaire, que l'outil « human_handoff » est choisi ou qu'un outil exige une validation humaine.
- **record** : journal de la décision (`agent_decisions`), qui sert aussi d'état conversationnel (outil précédent
  donné au LLM au tour suivant).
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Callable, Dict, List, Literal, Optional, TypedDict

import httpx
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import agent_actions, agent_config, competence, llm_nlu as nlu, orientation
from .config import settings
from .models import AgentDecision, AgentReview, Conversation, User

logger = logging.getLogger("smartcampus.agent")

ROUTER_TOOLS = ("rag", "orientation", "competence", "equivalence", "preinscription", "booking", "human_handoff")


# ---------------------------------------------------------------------------
# Décision structurée du LLM
# ---------------------------------------------------------------------------
class ToolDecision(BaseModel):
    """Décision du LLM, validée par Pydantic puis par Python (outil autorisé, confiance)."""
    tool: Literal["rag", "orientation", "competence", "equivalence", "preinscription", "booking", "human_handoff"]
    confidence: float = Field(ge=0.0, le=1.0)
    needs_human: bool = False
    reason: str = Field(default="", max_length=300)


class RouterUnavailable(RuntimeError):
    """Erreur réseau vers Ollama : reprise automatique par LangGraph (RetryPolicy)."""


def decision_schema(allowed: List[str]) -> Dict[str, Any]:
    """Schéma JSON de ToolDecision, énumération des outils limitée aux outils autorisés (sortie contrainte Ollama)."""
    schema = ToolDecision.model_json_schema()
    schema["properties"]["tool"] = {"type": "string", "enum": list(allowed)}
    schema["required"] = ["tool", "confidence", "needs_human", "reason"]
    return schema


_SYSTEM = (
    "Tu es le routeur de l'agent SmartCampus (IIT et ISB, Sfax). Tu ne réponds PAS à la question : tu choisis "
    "l'outil qui doit la traiter, parmi les seuls outils listés. Les messages peuvent être en français, en anglais "
    "ou en derja tunisienne (lettres latines avec chiffres, ou graphie arabe).\n"
    "Réponds uniquement par un objet JSON : {\"tool\": nom de l'outil, \"confidence\": 0 à 1, \"needs_human\": "
    "true si seule une personne du personnel peut traiter la demande, \"reason\": justification courte}.\n"
    "En cas de doute, choisis \"rag\" s'il est listé."
)


def build_router_messages(text: str, tools: Dict[str, agent_config.ToolConfig], mode: str,
                          previous_tool: Optional[str], pending_question: Optional[str],
                          last_assistant: Optional[str]) -> List[Dict[str, str]]:
    lines = [f"- {name} : {cfg.description}" for name, cfg in tools.items()]
    ctx = [f"Mode : {'étudiant connecté (candidat)' if mode == agent_config.STUDENT else 'visiteur anonyme'}."]
    if previous_tool:
        ctx.append(f"Outil du tour précédent : {previous_tool}.")
    if pending_question:
        ctx.append(f"Question de l'entretien d'orientation en attente de réponse : « {pending_question[:300]} ».")
    if last_assistant:
        ctx.append(f"Dernière réponse de l'assistant : « {last_assistant[:300]} ».")
    return [{"role": "system", "content": _SYSTEM + "\n\nOutils disponibles :\n" + "\n".join(lines)},
            {"role": "user", "content": "\n".join(ctx) + f"\n\nMessage : « {text[:1000]} »"}]


def call_router(messages: List[Dict[str, str]], allowed: List[str]) -> Optional[ToolDecision]:
    """Décision du modèle (sortie JSON contrainte par le schéma). None si la sortie reste invalide après deux essais ;
    RouterUnavailable sur erreur réseau (reprise LangGraph) ; None sur délai dépassé (secours immédiat)."""
    from .services_llm import resolve_active_model_name
    from .understanding import _model_loaded
    model = settings.nlu_llm_model or resolve_active_model_name()
    loaded = _model_loaded(model)
    timeout = (settings.agent_router_timeout_seconds if loaded is not False
               else max(settings.agent_router_timeout_seconds, 180.0))
    schema = decision_schema(allowed)
    for attempt, num_predict in enumerate((90, 160)):
        payload = {"model": model, "stream": False, "format": schema, "think": False, "messages": messages,
                   "options": {"temperature": 0, "num_predict": num_predict, "num_ctx": settings.llm_compact_num_ctx},
                   **({"keep_alive": settings.ollama_keep_alive} if settings.ollama_keep_alive else {})}
        try:
            with httpx.Client(timeout=timeout) as client:
                r = client.post(f"{settings.ollama_base_url.rstrip('/')}/api/chat", json=payload)
                r.raise_for_status()
                content = (r.json().get("message") or {}).get("content") or ""
        except (httpx.ConnectError, httpx.RemoteProtocolError) as exc:
            raise RouterUnavailable(f"{type(exc).__name__}: {exc}") from exc
        except Exception as exc:  # délai dépassé, erreur HTTP : décision par règles
            logger.warning(f"Routeur LLM indisponible ({type(exc).__name__}: {exc}) : décision de secours.")
            return None
        try:
            decision = ToolDecision.model_validate(json.loads(content))
        except (ValueError, ValidationError) as exc:
            logger.warning(f"Routeur LLM, sortie invalide (essai {attempt + 1}) : {str(exc)[:160]} — {content[:120]!r}")
            continue
        return decision
    return None


# ---------------------------------------------------------------------------
# État du graphe
# ---------------------------------------------------------------------------
class AgentState(TypedDict, total=False):
    db: Session
    user: Optional[User]
    conv: Conversation
    text: str
    mode: str                              # visiteur / etudiant
    tools: Dict[str, agent_config.ToolConfig]
    previous_tool: Optional[str]
    pending_question: Optional[str]
    decision: Optional[Dict[str, Any]]     # ToolDecision validée (dict)
    decided_by: str                        # llm / etat / secours / garde
    plan: Any                              # agent.Plan
    error: Optional[str]
    trace: List[str]
    t0: float


def _t(state: AgentState, step: str) -> List[str]:
    return list(state.get("trace") or []) + [step]


def _student(state: AgentState) -> bool:
    return state.get("mode") == agent_config.STUDENT


def _default_tool(tools: Dict[str, agent_config.ToolConfig]) -> Optional[str]:
    return "rag" if "rag" in tools else ("human_handoff" if "human_handoff" in tools else None)


# ---------------------------------------------------------------------------
# Nœuds
# ---------------------------------------------------------------------------
def node_context(state: AgentState) -> AgentState:
    """État conversationnel : mode réel (JWT + conversation), outils autorisés, outil précédent, entretien en cours."""
    db, user, conv = state["db"], state.get("user"), state["conv"]
    student = orientation.is_student(user, conv)
    mode = agent_config.STUDENT if student else agent_config.VISITOR
    tools = agent_config.allowed_tools(db, mode)
    previous = None
    try:
        previous = db.scalar(select(AgentDecision.tool).where(AgentDecision.conversation_id == conv.id)
                             .order_by(AgentDecision.created_at.desc()).limit(1))
    except Exception:
        db.rollback()
    pending = orientation.pending_reminder(db, user) if student else None
    return {"mode": mode, "tools": tools, "previous_tool": previous, "pending_question": pending,
            "trace": _t(state, f"mode={'etudiant' if student else 'visiteur'}") +
            [f"outils={','.join(tools) or '-'}"]}


def _router_mode() -> str:
    mode = (settings.agent_router or "auto").lower()
    if mode == "auto":
        mode = "llm" if (settings.nlu_engine or "").lower() == "qwen" else "rules"
    return mode


def route_context(state: AgentState) -> str:
    if _student(state) and competence.active(state["db"], state["user"]) is not None:
        return "competence_answer"           # état : réponse à la question du QCM en cours
    if _student(state) and agent_actions.pending(state["db"], state["conv"].id, state["user"]) is not None:
        return "pending_action"              # état : choix ou confirmation attendus (tâche 15)
    return "decide" if _router_mode() == "llm" else "fallback"


def guard_decision(decision: ToolDecision, tools: Dict[str, agent_config.ToolConfig]):
    """Validation Python de la décision du LLM : outil autorisé, confiance suffisante. Renvoie (outil, origine)."""
    tool, decided_by = decision.tool, "llm"
    if tool not in tools:
        return _default_tool(tools), "garde"
    if tool != "rag" and decision.confidence < settings.agent_router_min_confidence and "rag" in tools:
        return "rag", "garde"
    return tool, decided_by


def node_decide(state: AgentState) -> AgentState:
    tools = state["tools"]
    allowed = [t for t in ROUTER_TOOLS if t in tools]
    if not allowed:
        return {"decision": None, "error": "aucun outil autorisé", "trace": _t(state, "decide:aucun-outil")}
    last_assistant = None
    try:
        from .services_llm import get_conversation_memory
        memory = get_conversation_memory(state["db"], state["conv"].id, limit=4)
        last_assistant = next((m["content"] for m in reversed(memory) if m["role"] == "assistant"), None)
    except Exception:
        state["db"].rollback()
    messages = build_router_messages(state["text"], tools, state["mode"], state.get("previous_tool"),
                                     state.get("pending_question"), last_assistant)
    t = time.perf_counter()
    decision = call_router(messages, allowed)   # RouterUnavailable → reprise (RetryPolicy)
    ms = (time.perf_counter() - t) * 1000
    if decision is None:
        return {"decision": None, "error": "sortie du routeur invalide ou indisponible",
                "trace": _t(state, f"decide:echec({ms:.0f} ms)")}
    tool, decided_by = guard_decision(decision, tools)
    d = decision.model_dump()
    d["proposed"], d["tool"] = decision.tool, tool
    return {"decision": d, "decided_by": decided_by,
            "trace": _t(state, f"decide:{decided_by}:{decision.tool}→{tool}({decision.confidence:.2f}, {ms:.0f} ms)")}


def route_decision(state: AgentState) -> str:
    d = state.get("decision")
    if not d or not d.get("tool"):
        return "fallback" if state.get("error") != "aucun outil autorisé" else "unavailable"
    tools = state["tools"]
    cfg = tools.get(d["tool"])
    # Validation humaine : outil « human_handoff » choisi, ou outil configuré avec validation obligatoire. L'indicateur
    # needs_human seul n'y mène pas (mesuré redondant avec human_handoff, risque de transmettre une question RAG)
    if d["tool"] == "human_handoff" or (cfg is not None and cfg.requires_validation):
        return "human_review"
    return d["tool"]


def _guarded(name: str, fn: Callable[[AgentState], AgentState]) -> Callable[[AgentState], AgentState]:
    """Erreur d'un outil : l'état garde l'erreur et le graphe passe par « recover » (aucune exception remontée)."""
    def run(state: AgentState) -> AgentState:
        try:
            return fn(state)
        except Exception as exc:
            logger.exception(f"Outil {name} en échec : {exc}")
            try:
                state["db"].rollback()
            except Exception:
                pass
            return {"error": f"{name}: {type(exc).__name__}: {exc}", "trace": _t(state, f"{name}:erreur")}
    return run


def _rag_plan(state: AgentState, suffix: Optional[str] = None, step: str = "rag:modele"):
    from .agent import Plan
    text = state["text"]
    if _student(state):
        def finish(answer: str) -> str:
            # Les questions de profil viennent de l'entretien : le modèle ne les repose pas
            return orientation.with_suffix(orientation.remove_profile_questions(answer) or answer, suffix)
        return Plan("rag", finish=finish, trace=_t(state, step) + (["orientation:rappel"] if suffix else []))
    return Plan("rag", finish=lambda answer: orientation.visitor_reply(answer, text), trace=_t(state, step))


def node_rag(state: AgentState) -> AgentState:
    """RAG + modèle (génération dans services_llm). Étudiant : l'entretien d'orientation avance d'abord (une
    réponse à sa question en attente est enregistrée ; sinon la question est rappelée après la réponse)."""
    from .agent import Plan
    if _student(state):
        turn = orientation.handle_message(state["db"], state["user"], state["text"])
        if turn.reply is not None:
            return {"plan": Plan("orientation", reply=turn.reply, trace=_t(state, "orientation:reponse"))}
        return {"plan": _rag_plan(state, turn.suffix)}
    return {"plan": _rag_plan(state)}


def node_orientation(state: AgentState) -> AgentState:
    from .agent import Plan
    if _student(state):
        return node_rag(state)   # même service : l'entretien d'orientation du candidat
    quick = orientation.profile_suggestions(state["db"], state["text"])
    if quick is not None:
        return {"plan": Plan("profile_suggestions", reply=orientation.visitor_reply(quick, state["text"]),
                             trace=_t(state, "profil:suggestions"))}
    return {"plan": _rag_plan(state, step="orientation→rag")}


def node_competence(state: AgentState) -> AgentState:
    from .agent import Plan
    if not _student(state):   # permission Python (jamais proposé à un visiteur)
        return {"plan": _rag_plan(state, step="competence:refus-visiteur")}
    return {"plan": Plan("competence", reply=competence.start(state["db"], state["user"]),
                         trace=_t(state, "competence:debut"))}


def node_competence_answer(state: AgentState) -> AgentState:
    from .agent import Plan
    return {"decision": {"tool": "competence", "confidence": 1.0, "reason": "entretien de compétences en cours"},
            "decided_by": "etat",
            "plan": Plan("competence", reply=competence.answer(state["db"], state["user"], state["text"]),
                         trace=_t(state, "competence:reponse"))}


def _dossier(state: AgentState, tool: str, reply_fn) -> AgentState:
    from .agent import Plan
    db, text = state["db"], state["text"]
    if _student(state):
        reply = reply_fn(db, state["user"])
        return {"plan": Plan(tool, reply=orientation.with_suffix(reply, orientation.pending_reminder(db, state["user"])),
                             trace=_t(state, f"{tool}:dossier"))}
    return {"plan": Plan(tool, reply=orientation.visitor_reply(reply_fn(db, None), text),
                         trace=_t(state, f"{tool}:procedure"))}


def node_equivalence(state: AgentState) -> AgentState:
    from .agent import equivalence_reply
    return _dossier(state, "equivalence", equivalence_reply)


def _action_plan(state: AgentState, tool: str) -> AgentState:
    """Tâche 15 : collecte, récapitulatif et confirmation avant toute écriture dans le dossier."""
    from .agent import Plan
    db, user = state["db"], state["user"]
    reply, step = agent_actions.prepare(db, user, state["conv"].id, tool, state["text"])
    return {"plan": Plan(tool, reply=orientation.with_suffix(reply, orientation.pending_reminder(db, user)),
                         trace=_t(state, step))}


def node_booking(state: AgentState) -> AgentState:
    from .agent import booking_reply
    if _student(state):
        return _action_plan(state, "booking")
    return _dossier(state, "booking", booking_reply)


def node_preinscription(state: AgentState) -> AgentState:
    from .agent import Plan
    if not _student(state):   # permission Python : un visiteur doit d'abord créer son compte
        return {"plan": Plan("preinscription", reply=orientation.visitor_reply(
            "La préinscription se fait dans l'espace candidat : crée ton compte, puis dis-moi à quelle formation tu "
            "veux t'inscrire et je préparerai ton dossier.", state["text"]), trace=_t(state, "preinscription:visiteur"))}
    return _action_plan(state, "preinscription")


def node_pending_action(state: AgentState) -> AgentState:
    """Réponse à un choix ou à un récapitulatif en attente. Un autre message abandonne l'action et suit le routage
    habituel (aucun plan : route_after_pending)."""
    from .agent import Plan
    db, user = state["db"], state["user"]
    action = agent_actions.pending(db, state["conv"].id, user)
    if action is None:
        return {"trace": _t(state, "action:aucune")}
    out = agent_actions.continue_pending(db, user, state["conv"].id, action, state["text"])
    if out is None:
        return {"trace": _t(state, f"action:{action.tool}:{action.action}:abandon")}
    reply, step = out
    return {"decision": {"tool": action.tool, "confidence": 1.0, "reason": "action en attente du candidat"},
            "decided_by": "etat", "plan": Plan(action.tool, reply=reply, trace=_t(state, step))}


def route_after_pending(state: AgentState) -> str:
    if state.get("plan") is not None:
        return "record"
    if state.get("error"):
        return "recover"
    return "decide" if _router_mode() == "llm" else "fallback"


_HANDOFF = {
    "fr": "J'ai transmis votre demande à un responsable de l'établissement : une personne l'examinera et prendra la "
          "décision.",
    "arabizi": "B3atht talbek l responsable mta3 l'établissement : bech ychoufha 3abd w ya5ou el 9arar.",
    "ar_tn": "بعثت طلبك لمسؤول في المؤسسة : باش يشوفو شخص ويقرر.",
}
_HANDOFF_STUDENT = {
    "fr": "Vous serez prévenu dans votre espace (notifications).",
    "arabizi": "Bech tousslek notification fi espace mte3ek.",
    "ar_tn": "باش توصلك نوتيفيكاسيون في الفضاء متاعك.",
}
_HANDOFF_VISITOR = {
    "fr": "Pour recevoir la réponse, créez votre compte ou contactez directement l'établissement : "
          "IIT : ameni.trigui@iit.ens.tn / ISB : contact@isb.ens.tn.",
    "arabizi": "Bech yousslek el jaweb, a3mel compte walla kalem l'établissement direct : "
               "IIT : ameni.trigui@iit.ens.tn / ISB : contact@isb.ens.tn.",
    "ar_tn": "باش يوصلك الجواب، اعمل حساب ولا اتصل بالمؤسسة مباشرة : "
             "IIT : ameni.trigui@iit.ens.tn / ISB : contact@isb.ens.tn.",
}


def node_human_review(state: AgentState) -> AgentState:
    """Validation humaine : la demande est enregistrée « à examiner » ; un responsable la valide ou la refuse
    (PATCH /agent/reviews/{id}), le candidat est prévenu. L'outil demandé n'est pas exécuté."""
    from .agent import Plan
    db, user, conv, d = state["db"], state.get("user"), state["conv"], state.get("decision") or {}
    review = AgentReview(conversation_id=conv.id, user_id=user.id if user is not None and _student(state) else None,
                         question=state["text"][:4000], tool=d.get("tool") or "human_handoff",
                         reason=(d.get("reason") or "")[:1000], status="a_examiner")
    db.add(review)
    db.commit()
    lang = nlu.detect_language(state["text"])
    follow = (_HANDOFF_STUDENT if _student(state) else _HANDOFF_VISITOR).get(lang)
    reply = f"{_HANDOFF.get(lang, _HANDOFF['fr'])} {follow or (_HANDOFF_STUDENT if _student(state) else _HANDOFF_VISITOR)['fr']}"
    return {"plan": Plan("human_handoff", reply=reply, trace=_t(state, f"validation-humaine:{review.id}"))}


def node_fallback(state: AgentState) -> AgentState:
    """Décision par règles historiques : seulement si le LLM ne décide pas (ou routeur « rules »). Les outils
    désactivés restent refusés."""
    from .agent import plan_turn_rules
    plan = plan_turn_rules(state["db"], state.get("user"), state["conv"], state["text"])
    family = {"smalltalk": "rag", "profile_suggestions": "orientation"}.get(plan.tool, plan.tool)
    if family not in state["tools"] and plan.tool != "smalltalk":
        plan = _rag_plan(state, step=f"secours:{plan.tool}-desactive")
    plan.trace = list(state.get("trace") or []) + [f"secours:{plan.tool}"] + [s for s in plan.trace if not s.startswith("mode=")]
    return {"plan": plan, "decided_by": "secours",
            "decision": {"tool": plan.tool, "confidence": None, "reason": state.get("error") or "routeur par règles"}}


def node_recover(state: AgentState) -> AgentState:
    """Un outil a échoué : réponse par le RAG (si autorisé), sans perdre le message du candidat."""
    from .agent import Plan
    if "rag" in state["tools"]:
        return {"plan": _rag_plan(state, step="recover:rag")}
    return node_unavailable(state)


def node_unavailable(state: AgentState) -> AgentState:
    from .agent import Plan
    return {"plan": Plan("unavailable", reply="Ce service de l'assistant est momentanément désactivé. Vous pouvez "
                                              "contacter directement l'établissement : IIT : ameni.trigui@iit.ens.tn "
                                              "/ ISB : contact@isb.ens.tn.",
                         trace=_t(state, "aucun-outil-autorise"))}


def route_after_tool(state: AgentState) -> str:
    return "record" if state.get("plan") is not None else "recover"


def node_record(state: AgentState) -> AgentState:
    """Journal de la décision (audit + état conversationnel du tour suivant). Jamais bloquant."""
    db, plan, d = state["db"], state.get("plan"), state.get("decision") or {}
    try:
        conf = d.get("confidence")
        db.add(AgentDecision(conversation_id=state["conv"].id,
                             user_id=state["user"].id if state.get("user") is not None else None,
                             message=state["text"][:2000], tool=getattr(plan, "tool", None) or d.get("tool") or "?",
                             decided_by=state.get("decided_by") or "llm",
                             confidence=round(float(conf), 3) if isinstance(conf, (int, float)) else None,
                             reason=(d.get("reason") or "")[:1000], error=state.get("error"),
                             trace=list(getattr(plan, "trace", None) or [])))
        db.commit()
    except Exception as exc:
        logger.warning(f"Journal de décision de l'agent non enregistré : {exc}")
        db.rollback()
    return {}


# ---------------------------------------------------------------------------
# Graphe
# ---------------------------------------------------------------------------
_GRAPH = None
TOOL_NODES = {"rag": node_rag, "orientation": node_orientation, "competence": node_competence,
              "equivalence": node_equivalence, "preinscription": node_preinscription, "booking": node_booking}


def build_graph():
    from langgraph.graph import END, START, StateGraph
    from langgraph.types import RetryPolicy
    g = StateGraph(AgentState)
    g.add_node("context", node_context)
    g.add_node("decide", node_decide,
               retry_policy=RetryPolicy(max_attempts=2, initial_interval=0.5, retry_on=RouterUnavailable))
    g.add_node("fallback", _guarded("fallback", node_fallback))
    g.add_node("competence_answer", _guarded("competence_answer", node_competence_answer))
    g.add_node("pending_action", _guarded("pending_action", node_pending_action))
    g.add_node("human_review", _guarded("human_review", node_human_review))
    for name, fn in TOOL_NODES.items():
        g.add_node(name, _guarded(name, fn))
    g.add_node("recover", node_recover)
    g.add_node("unavailable", node_unavailable)
    g.add_node("record", node_record)

    g.add_edge(START, "context")
    g.add_conditional_edges("context", route_context,
                            {"competence_answer": "competence_answer", "pending_action": "pending_action",
                             "decide": "decide", "fallback": "fallback"})
    g.add_conditional_edges("pending_action", route_after_pending,
                            {"record": "record", "recover": "recover", "decide": "decide", "fallback": "fallback"})
    g.add_conditional_edges("decide", route_decision,
                            {"fallback": "fallback", "unavailable": "unavailable", "human_review": "human_review",
                             **{n: n for n in TOOL_NODES}})
    for node in ("fallback", "competence_answer", "human_review", *TOOL_NODES):
        g.add_conditional_edges(node, route_after_tool, {"record": "record", "recover": "recover"})
    g.add_edge("recover", "record")
    g.add_edge("unavailable", "record")
    g.add_edge("record", END)
    return g.compile()


def run_agent(db: Session, user: Optional[User], conv: Conversation, text: str):
    """Plan du tour (agent.Plan). En cas d'échec du graphe lui-même (LangGraph absent, reprises épuisées),
    décision par règles : le candidat reçoit toujours une réponse."""
    global _GRAPH
    from .agent import plan_turn_rules
    t0 = time.perf_counter()
    try:
        if _GRAPH is None:
            _GRAPH = build_graph()
        out = _GRAPH.invoke({"db": db, "user": user, "conv": conv, "text": text, "trace": [], "t0": t0})
        plan = out.get("plan")
        if plan is not None:
            plan.trace = list(plan.trace) + [f"agent={round((time.perf_counter() - t0) * 1000)} ms"]
            return plan
        logger.error("Graphe de l'agent terminé sans plan : décision par règles.")
    except Exception as exc:
        logger.warning(f"Graphe de l'agent indisponible ({type(exc).__name__}: {exc}) : décision par règles.")
        try:
            db.rollback()
        except Exception:
            pass
    plan = plan_turn_rules(db, user, conv, text)
    plan.trace = list(plan.trace) + ["graphe:indisponible"]
    return plan
