"""API de configuration de l'agent (tâche 9) et suivi des validations humaines (tâche 8).

- Outils : catalogue fixe ; activation, modes autorisés, validation humaine et description pour le LLM.
- Sources : règles d'autorisation des documents officiels utilisés par le RAG.
- Décisions : journal des outils choisis (audit).
- Validations humaines : demandes transmises par l'agent, décidées par un responsable (« valide » / « refuse »).

Permissions (vérifiées en Python, en base, à chaque appel) :
- outils : administrateur et direction ;
- sources : administrateur, direction, responsables académiques (limités aux documents de leur établissement) ;
- décisions et validations : personnel (administrateur, direction, responsables).
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import agent_config
from ..database import get_db
from ..deps import require_roles, require_staff
from ..models import (ROLE_METADATA, AgentDecision, AgentReview, AgentSource, AgentTool, OfficialDocument, Role,
                      User)
from ..schemas import (AgentDecisionOut, AgentEffectiveSourceOut, AgentReviewOut, AgentReviewUpdate, AgentSourceIn,
                       AgentSourceOut, AgentSourceUpdate, AgentToolOut, AgentToolUpdate)

logger = logging.getLogger("smartcampus.agent")
router = APIRouter(prefix="/agent", tags=["Agent : outils, sources et validations"])

require_tool_admin = require_roles(Role.admin, Role.direction)
require_source_admin = require_roles(Role.admin, Role.direction, Role.responsable_academique_iit,
                                     Role.responsable_academique_isb)


def _tool_out(c: agent_config.ToolConfig) -> AgentToolOut:
    return AgentToolOut(name=c.name, label=c.label, enabled=c.enabled, allowed_modes=c.allowed_modes,
                        available_modes=c.available_modes, requires_validation=c.requires_validation,
                        description=c.description, configured=c.configured)


def _user_institution(user: User) -> Optional[str]:
    inst = (ROLE_METADATA.get(user.role) or {}).get("institution")
    return getattr(inst, "value", inst)


# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------
@router.get("/tools", response_model=List[AgentToolOut])
def list_tools(db: Session = Depends(get_db), _: User = Depends(require_staff)):
    return [_tool_out(c) for c in agent_config.tool_configs(db).values()]


@router.patch("/tools/{name}", response_model=AgentToolOut)
def update_tool(name: str, body: AgentToolUpdate, db: Session = Depends(get_db),
                user: User = Depends(require_tool_admin)):
    spec = agent_config.TOOL_CATALOG.get(name)
    if spec is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Outil inconnu")
    row = db.get(AgentTool, name)
    if row is None:
        row = AgentTool(name=name, enabled=spec.default_enabled, allowed_modes=list(spec.modes),
                        requires_validation=False, description="")
        db.add(row)
    if body.allowed_modes is not None:
        refused = [m for m in body.allowed_modes if m not in spec.modes]
        if refused:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                                f"Mode(s) non permis pour cet outil : {', '.join(refused)} "
                                f"(possibles : {', '.join(spec.modes)})")
        row.allowed_modes = list(dict.fromkeys(body.allowed_modes))
    if body.enabled is not None:
        row.enabled = body.enabled
    if body.requires_validation is not None:
        row.requires_validation = body.requires_validation
    if body.description is not None:
        row.description = body.description.strip()
    row.updated_by = user.id
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    logger.info(f"AUDIT: '{user.email}' a modifié l'outil de l'agent '{name}' : {body.model_dump(exclude_none=True)}")
    return _tool_out(agent_config.tool_configs(db)[name])


@router.delete("/tools/{name}", response_model=AgentToolOut)
def reset_tool(name: str, db: Session = Depends(get_db), user: User = Depends(require_tool_admin)):
    """Revient à la configuration par défaut du catalogue (la ligne de configuration est retirée)."""
    if name not in agent_config.TOOL_CATALOG:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Outil inconnu")
    row = db.get(AgentTool, name)
    if row is not None:
        db.delete(row)
        db.commit()
        logger.info(f"AUDIT: '{user.email}' a remis l'outil de l'agent '{name}' à sa configuration par défaut")
    return _tool_out(agent_config.tool_configs(db)[name])


# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------
def _check_source_scope(db: Session, user: User, kind: str, value: str) -> None:
    """Un responsable académique ne gère que les sources de son établissement."""
    inst = _user_institution(user)
    if user.role in (Role.admin, Role.direction) or inst is None:
        return
    if kind == "institution" and value.upper() == inst.upper():
        return
    if kind == "document":
        doc = db.scalar(select(OfficialDocument).where(OfficialDocument.slug == value))
        if doc is not None and (doc.institution or "").upper() == inst.upper():
            return
    raise HTTPException(status.HTTP_403_FORBIDDEN,
                        f"Règle hors de votre périmètre : seuls les documents de l'établissement {inst} sont gérables.")


def _normalize_value(db: Session, kind: str, value: str) -> str:
    value = value.strip()
    if kind == "institution":
        value = value.upper()
        if value not in ("IIT", "ISB"):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Établissement attendu : IIT ou ISB")
    elif kind == "document":
        if db.scalar(select(OfficialDocument.id).where(OfficialDocument.slug == value)) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Document officiel introuvable")
    else:
        value = value.lower()
    return value


@router.get("/sources", response_model=List[AgentSourceOut])
def list_sources(db: Session = Depends(get_db), _: User = Depends(require_staff)):
    return db.scalars(select(AgentSource).order_by(AgentSource.kind, AgentSource.value)).all()


@router.get("/sources/effective", response_model=List[AgentEffectiveSourceOut])
def effective_sources(db: Session = Depends(get_db), _: User = Depends(require_staff)):
    """Documents officiels et autorisation effective pour l'agent (publié et non retiré par une règle)."""
    blocked = agent_config.blocked_slugs(db)
    docs = db.scalars(select(OfficialDocument).where(OfficialDocument.deleted_at.is_(None))
                      .order_by(OfficialDocument.position, OfficialDocument.slug)).all()
    return [AgentEffectiveSourceOut(slug=d.slug, title=d.title or d.slug, institution=d.institution or "",
                                    doc_type=d.doc_type or "", verification_status=d.verification_status or "",
                                    is_published=bool(d.is_published),
                                    allowed=bool(d.is_published) and not agent_config.is_blocked(d.slug, blocked))
            for d in docs]


@router.post("/sources", response_model=AgentSourceOut, status_code=status.HTTP_201_CREATED)
def create_source(body: AgentSourceIn, db: Session = Depends(get_db), user: User = Depends(require_source_admin)):
    value = _normalize_value(db, body.kind, body.value)
    _check_source_scope(db, user, body.kind, value)
    row = AgentSource(kind=body.kind, value=value, enabled=body.enabled, note=body.note, updated_by=user.id)
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Une règle existe déjà pour cette source")
    db.refresh(row)
    logger.info(f"AUDIT: '{user.email}' a créé la règle de source {body.kind}={value} (autorisée={body.enabled})")
    return row


@router.patch("/sources/{source_id}", response_model=AgentSourceOut)
def update_source(source_id: uuid.UUID, body: AgentSourceUpdate, db: Session = Depends(get_db),
                  user: User = Depends(require_source_admin)):
    row = db.get(AgentSource, source_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Règle introuvable")
    _check_source_scope(db, user, row.kind, row.value)
    if body.enabled is not None:
        row.enabled = body.enabled
    if body.note is not None:
        row.note = body.note
    row.updated_by = user.id
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    logger.info(f"AUDIT: '{user.email}' a modifié la règle de source {row.kind}={row.value} "
                f"(autorisée={row.enabled})")
    return row


@router.delete("/sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_source(source_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(require_source_admin)):
    """Retire une règle (la source revient à l'autorisation par défaut). Aucun document n'est supprimé."""
    row = db.get(AgentSource, source_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Règle introuvable")
    _check_source_scope(db, user, row.kind, row.value)
    db.delete(row)
    db.commit()
    logger.info(f"AUDIT: '{user.email}' a retiré la règle de source {row.kind}={row.value}")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Décisions et validations humaines
# ---------------------------------------------------------------------------
@router.get("/decisions", response_model=List[AgentDecisionOut])
def list_decisions(conversation_id: Optional[uuid.UUID] = None, tool: Optional[str] = None,
                   limit: int = Query(50, ge=1, le=500), db: Session = Depends(get_db),
                   _: User = Depends(require_staff)):
    q = select(AgentDecision).order_by(AgentDecision.created_at.desc()).limit(limit)
    if conversation_id is not None:
        q = q.where(AgentDecision.conversation_id == conversation_id)
    if tool:
        q = q.where(AgentDecision.tool == tool)
    return db.scalars(q).all()


@router.get("/reviews", response_model=List[AgentReviewOut])
def list_reviews(status_filter: Optional[str] = Query(None, alias="status"), limit: int = Query(100, ge=1, le=500),
                 db: Session = Depends(get_db), _: User = Depends(require_staff)):
    q = select(AgentReview).order_by(AgentReview.created_at.desc()).limit(limit)
    if status_filter:
        q = q.where(AgentReview.status == status_filter)
    return db.scalars(q).all()


@router.patch("/reviews/{review_id}", response_model=AgentReviewOut)
def decide_review(review_id: uuid.UUID, body: AgentReviewUpdate, db: Session = Depends(get_db),
                  user: User = Depends(require_staff)):
    """Décision humaine finale ; le candidat connecté est prévenu (journal des notifications)."""
    row = db.get(AgentReview, review_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Demande introuvable")
    if row.status != "a_examiner":
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette demande a déjà été traitée")
    row.status, row.response = body.status, body.response.strip()
    row.reviewed_by, row.reviewed_at = user.id, datetime.now(timezone.utc)
    if row.user_id is not None:
        from ..notifications import _queue
        verdict = "acceptée" if body.status == "valide" else "refusée"
        _queue(db, row.user_id, None, "agent_review", f"Votre demande a été {verdict}",
               (row.response or f"Votre demande « {row.question[:200]} » a été {verdict} par un responsable."),
               send_now=True)
    db.commit()
    db.refresh(row)
    logger.info(f"AUDIT: '{user.email}' a traité la demande transmise par l'agent {review_id} : {body.status}")
    return row
