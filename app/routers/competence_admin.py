"""Tâche 16 : gestion de la banque de questions de l'entretien de compétences et des critères par formation.

- GET    /competence/questions            liste (personnel ; filtre compétence, difficulté, formation, actives)
- POST   /competence/questions            création (admin, responsable des entretiens, responsables académiques)
- PATCH  /competence/questions/{id}       modification
- DELETE /competence/questions/{id}       retrait de la banque (désactivation : les rapports passés la citent)
- GET    /competence/criteria             critères (filtre program_id)
- PUT    /competence/criteria             création ou mise à jour d'un critère (formation, compétence)
- DELETE /competence/criteria/{id}        suppression d'un critère
Les responsables académiques ne gèrent que les critères des formations de leur établissement.
"""
import logging
import uuid
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..competence import COMPETENCE_LABELS
from ..database import get_db
from ..deps import require_roles, require_staff
from ..models import CompetenceCriterion, CompetenceQuestion, Institution, Program, Role, User

logger = logging.getLogger("smartcampus.competence_admin")
router = APIRouter(prefix="/competence", tags=["Entretien de compétences : banque et critères"])
require_bank_editor = require_roles(Role.admin, Role.responsable_entretien, Role.responsable_academique_iit,
                                    Role.responsable_academique_isb)
Competence = Literal["logique", "maths", "informatique", "gestion", "langues", "motivation"]


class QuestionIn(BaseModel):
    code: str = Field(min_length=2, max_length=40, pattern=r"^[a-z0-9_-]+$")
    competence: Competence
    kind: Literal["qcm", "ouverte"] = "qcm"
    text: str = Field(min_length=5, max_length=2000)
    options: Optional[List[str]] = Field(default=None, min_length=2, max_length=4)
    correct_index: Optional[int] = Field(default=None, ge=0, le=3)
    reference_answer: str = Field(default="", max_length=2000)
    expected_keywords: Optional[List[str]] = Field(default=None, max_length=20)
    difficulty: int = Field(default=2, ge=1, le=3)
    program_slugs: Optional[List[str]] = Field(default=None, max_length=30)
    is_active: bool = True

    @model_validator(mode="after")
    def _coherent(self):
        if self.kind == "qcm":
            if not self.options or self.correct_index is None:
                raise ValueError("Une question QCM exige des options et l'index de la bonne réponse.")
            if self.correct_index >= len(self.options):
                raise ValueError("L'index de la bonne réponse dépasse le nombre d'options.")
            if not self.reference_answer:
                self.reference_answer = self.options[self.correct_index]
        elif self.options:
            raise ValueError("Une question ouverte n'a pas d'options.")
        return self


class QuestionUpdate(BaseModel):
    competence: Optional[Competence] = None
    text: Optional[str] = Field(default=None, min_length=5, max_length=2000)
    options: Optional[List[str]] = Field(default=None, min_length=2, max_length=4)
    correct_index: Optional[int] = Field(default=None, ge=0, le=3)
    reference_answer: Optional[str] = Field(default=None, max_length=2000)
    expected_keywords: Optional[List[str]] = Field(default=None, max_length=20)
    difficulty: Optional[int] = Field(default=None, ge=1, le=3)
    program_slugs: Optional[List[str]] = Field(default=None, max_length=30)
    is_active: Optional[bool] = None


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    competence: str
    kind: str
    text: str
    options: Optional[List[str]]
    correct_index: Optional[int]
    reference_answer: str
    expected_keywords: Optional[List[str]]
    difficulty: int
    program_slugs: Optional[List[str]]
    is_active: bool


class CriterionIn(BaseModel):
    program_id: uuid.UUID
    competence: Competence
    min_score: int = Field(default=50, ge=0, le=100)
    weight: int = Field(default=1, ge=1, le=5)
    description: str = Field(default="", max_length=1000)


class CriterionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    program_id: uuid.UUID
    competence: str
    min_score: int
    weight: int
    description: str


def _check_programs(db: Session, slugs: Optional[List[str]]) -> None:
    if not slugs:
        return
    known = set(db.scalars(select(Program.slug).where(Program.slug.in_(slugs))).all())
    unknown = [s for s in slugs if s not in known]
    if unknown:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Formation(s) inconnue(s) : {', '.join(unknown)}")


def _can_edit_program(user: User, program: Program) -> bool:
    if user.role in (Role.admin, Role.responsable_entretien):
        return True
    return (user.role == Role.responsable_academique_iit and program.institution == Institution.IIT) or \
           (user.role == Role.responsable_academique_isb and program.institution == Institution.ISB)


@router.get("/questions", response_model=list[QuestionOut])
def list_questions(competence: Optional[str] = Query(None, max_length=30), difficulty: Optional[int] = Query(None, ge=1, le=3),
                   program: Optional[str] = Query(None, max_length=120), include_inactive: bool = Query(False),
                   _: User = Depends(require_staff), db: Session = Depends(get_db)):
    stmt = select(CompetenceQuestion).order_by(CompetenceQuestion.competence, CompetenceQuestion.difficulty,
                                               CompetenceQuestion.code)
    if competence:
        stmt = stmt.where(CompetenceQuestion.competence == competence)
    if difficulty:
        stmt = stmt.where(CompetenceQuestion.difficulty == difficulty)
    if not include_inactive:
        stmt = stmt.where(CompetenceQuestion.is_active.is_(True))
    rows = db.scalars(stmt).all()
    if program:
        rows = [q for q in rows if not q.program_slugs or program in q.program_slugs]
    return rows


@router.post("/questions", response_model=QuestionOut, status_code=status.HTTP_201_CREATED)
def create_question(body: QuestionIn, user: User = Depends(require_bank_editor), db: Session = Depends(get_db)):
    if db.scalar(select(CompetenceQuestion).where(CompetenceQuestion.code == body.code)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Le code « {body.code} » existe déjà")
    _check_programs(db, body.program_slugs)
    q = CompetenceQuestion(**body.model_dump(), created_by=user.id)
    db.add(q)
    db.commit()
    db.refresh(q)
    logger.info(f"AUDIT: question de compétences '{q.code}' créée par '{user.email}'")
    return q


@router.patch("/questions/{question_id}", response_model=QuestionOut)
def update_question(question_id: uuid.UUID, body: QuestionUpdate, user: User = Depends(require_bank_editor),
                    db: Session = Depends(get_db)):
    q = db.get(CompetenceQuestion, question_id)
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question introuvable")
    changes = body.model_dump(exclude_unset=True)
    _check_programs(db, changes.get("program_slugs"))
    merged: Dict[str, Any] = {**QuestionOut.model_validate(q).model_dump(exclude={"id"}), **changes}
    try:
        QuestionIn.model_validate(merged)          # cohérence QCM / question ouverte après modification
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc).splitlines()[-1][:300])
    for k, v in changes.items():
        setattr(q, k, v)
    db.commit()
    db.refresh(q)
    logger.info(f"AUDIT: question de compétences '{q.code}' modifiée par '{user.email}' ({', '.join(changes)})")
    return q


@router.delete("/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_question(question_id: uuid.UUID, user: User = Depends(require_bank_editor),
                        db: Session = Depends(get_db)):
    """Retire la question des prochains entretiens (désactivation : les rapports déjà produits la citent)."""
    q = db.get(CompetenceQuestion, question_id)
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question introuvable")
    q.is_active = False
    db.commit()
    logger.info(f"AUDIT: question de compétences '{q.code}' désactivée par '{user.email}'")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/criteria", response_model=list[CriterionOut])
def list_criteria(program_id: Optional[uuid.UUID] = Query(None), _: User = Depends(require_staff),
                  db: Session = Depends(get_db)):
    stmt = select(CompetenceCriterion).order_by(CompetenceCriterion.program_id, CompetenceCriterion.competence)
    if program_id:
        stmt = stmt.where(CompetenceCriterion.program_id == program_id)
    return db.scalars(stmt).all()


@router.put("/criteria", response_model=CriterionOut)
def upsert_criterion(body: CriterionIn, user: User = Depends(require_bank_editor), db: Session = Depends(get_db)):
    program = db.get(Program, body.program_id)
    if program is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Formation introuvable")
    if not _can_edit_program(user, program):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Formation d'un autre établissement")
    row = db.scalar(select(CompetenceCriterion).where(CompetenceCriterion.program_id == body.program_id,
                                                     CompetenceCriterion.competence == body.competence))
    if row is None:
        row = CompetenceCriterion(program_id=body.program_id, competence=body.competence)
        db.add(row)
    row.min_score, row.weight, row.description, row.updated_by = body.min_score, body.weight, body.description, user.id
    db.commit()
    db.refresh(row)
    logger.info(f"AUDIT: critère '{body.competence}' ≥ {body.min_score} (poids {body.weight}) pour '{program.slug}' "
                f"fixé par '{user.email}'")
    return row


@router.delete("/criteria/{criterion_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_criterion(criterion_id: uuid.UUID, user: User = Depends(require_bank_editor), db: Session = Depends(get_db)):
    row = db.get(CompetenceCriterion, criterion_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Critère introuvable")
    program = db.get(Program, row.program_id)
    if program is not None and not _can_edit_program(user, program):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Formation d'un autre établissement")
    db.delete(row)
    db.commit()
    logger.info(f"AUDIT: critère '{row.competence}' de '{program.slug if program else row.program_id}' supprimé par "
                f"'{user.email}'")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/labels")
def competence_labels(_: User = Depends(require_staff)) -> Dict[str, str]:
    return COMPETENCE_LABELS
