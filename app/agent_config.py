"""Configuration dynamique de l'agent (tâche 9) : outils métier et sources autorisés.

- Le catalogue des outils est fixe (le code de chaque outil existe) ; la base ne fait qu'activer, restreindre à un mode
  (visiteur / étudiant), exiger une validation humaine ou changer la description donnée au LLM. Sans ligne en base,
  les valeurs par défaut du catalogue s'appliquent : rien ne change tant que le responsable ne configure rien.
- Les permissions réelles restent vérifiées en Python, quelle que soit la configuration : un outil « étudiant »
  n'est jamais proposé à un visiteur, même si la configuration l'autorise.
- Sources : tout document officiel publié est autorisé par défaut ; une règle désactivée retire les documents qu'elle
  désigne (document, établissement, type, statut de vérification) de la recherche et du contexte du modèle.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AgentSource, AgentTool, OfficialDocument

logger = logging.getLogger("smartcampus.agent")

VISITOR, STUDENT = "visiteur", "etudiant"
MODES = (VISITOR, STUDENT)
SOURCE_KINDS = ("document", "institution", "doc_type", "verification_status")


@dataclass(frozen=True)
class ToolSpec:
    name: str
    label: str
    description: str                       # description donnée au LLM pour choisir l'outil
    modes: tuple = MODES                   # modes où l'outil peut exister (permission Python, non configurable)
    default_enabled: bool = True


TOOL_CATALOG: Dict[str, ToolSpec] = {t.name: t for t in (
    ToolSpec("rag", "Questions sur les formations (RAG)",
             "questions d'information sur les formations de l'IIT et de l'ISB (programme, admission, frais, "
             "bourses, durée, débouchés, comparaison, formation non proposée), salutations, remerciements, messages "
             "vagues. Outil par défaut."),
    ToolSpec("orientation", "Orientation",
             "la personne décrit son profil ou ses goûts et demande quelle formation choisir, ou répond à la "
             "question d'orientation en attente."),
    ToolSpec("competence", "Test de compétences (QCM)",
             "la personne demande à passer le test (QCM, quiz) de compétences.", modes=(STUDENT,)),
    ToolSpec("equivalence", "Équivalences",
             "équivalence ou reconnaissance d'un diplôme, ou suivi d'une demande d'équivalence."),
    ToolSpec("preinscription", "Préinscription et dossier",
             "s'inscrire ou se préinscrire à une formation (créer son dossier de candidature), soumettre son "
             "dossier, ou connaître l'état de sa candidature.", modes=(STUDENT,)),
    ToolSpec("booking", "Rendez-vous d'entretien",
             "rendez-vous ou entretien d'admission : créneaux, réservation, date, annulation."),
    ToolSpec("human_handoff", "Transmission à un responsable",
             "UNIQUEMENT si la personne demande explicitement à parler à un humain (conseiller, responsable) ou "
             "fait une réclamation."),
)}


@dataclass
class ToolConfig:
    name: str
    label: str
    enabled: bool
    allowed_modes: List[str]
    requires_validation: bool
    description: str
    configured: bool = False              # ligne présente en base
    available_modes: List[str] = field(default_factory=list)


def tool_configs(db: Optional[Session]) -> Dict[str, ToolConfig]:
    """Configuration effective de chaque outil du catalogue (base > valeurs par défaut)."""
    rows: Dict[str, AgentTool] = {}
    if db is not None:
        try:
            rows = {r.name: r for r in db.scalars(select(AgentTool)).all()}
        except Exception as exc:  # table absente (migration non appliquée) : valeurs par défaut
            logger.warning(f"Configuration des outils illisible ({exc}) : valeurs par défaut.")
            _rollback(db)
    out: Dict[str, ToolConfig] = {}
    for name, spec in TOOL_CATALOG.items():
        row = rows.get(name)
        modes = [m for m in (row.allowed_modes if row is not None and row.allowed_modes is not None else spec.modes)
                 if m in spec.modes]
        out[name] = ToolConfig(name=name, label=spec.label,
                               enabled=row.enabled if row is not None else spec.default_enabled,
                               allowed_modes=modes,
                               requires_validation=bool(row.requires_validation) if row is not None else False,
                               description=(row.description or spec.description) if row is not None else spec.description,
                               configured=row is not None, available_modes=list(spec.modes))
    return out


def allowed_tools(db: Optional[Session], mode: str) -> Dict[str, ToolConfig]:
    """Outils activés ET autorisés pour ce mode : les seuls proposés au LLM et acceptés de sa réponse.
    L'outil RAG reste toujours disponible (réponse par défaut) sauf s'il est explicitement désactivé."""
    return {n: c for n, c in tool_configs(db).items() if c.enabled and mode in c.allowed_modes}


# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------
def _rollback(db) -> None:
    """Annule la transaction en erreur (sans jamais lever : la configuration n'est pas bloquante)."""
    try:
        db.rollback()
    except Exception:
        pass


def blocked_slugs(db: Optional[Session]) -> Set[str]:
    """Documents officiels retirés de l'agent par une règle désactivée (ensemble vide sans règle)."""
    if db is None:
        return set()
    try:
        rules = db.scalars(select(AgentSource).where(AgentSource.enabled.is_(False))).all()
    except Exception as exc:
        logger.warning(f"Règles de sources illisibles ({exc}) : toutes les sources publiées restent autorisées.")
        _rollback(db)
        return set()
    if not rules:
        return set()
    by_kind: Dict[str, Set[str]] = {}
    for r in rules:
        by_kind.setdefault(r.kind, set()).add((r.value or "").strip().lower())
    blocked: Set[str] = set(by_kind.get("document", set()))
    others = {k: v for k, v in by_kind.items() if k != "document"}
    if others:
        docs = db.execute(select(OfficialDocument.slug, OfficialDocument.institution, OfficialDocument.doc_type,
                                 OfficialDocument.verification_status)
                          .where(OfficialDocument.deleted_at.is_(None))).all()
        for slug, inst, dtype, status in docs:
            values = {"institution": (inst or "").lower(), "doc_type": (dtype or "").lower(),
                      "verification_status": (status or "").lower()}
            if any(values.get(k) in v for k, v in others.items()):
                blocked.add(slug.lower())
    return blocked


def is_blocked(slug: Optional[str], blocked: Set[str]) -> bool:
    return bool(slug) and slug.lower() in blocked
