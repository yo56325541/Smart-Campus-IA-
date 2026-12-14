"""Relevés extraits, comparaison matière par matière, actions de l'agent sur le dossier, banque de questions et
critères de l'entretien de compétences (tâches 10, 11, 12, 15, 16, 17, 18)

Revision ID: 010_dossier_agent_competences
Revises: 009_agent_tools_sources
Create Date: 2026-12-14 10:00:00.000000

Ajouts uniquement : aucune donnée existante n'est modifiée ni supprimée.
- tables transcript_extractions, agent_actions, competence_questions, competence_criteria ;
- colonnes equivalences.transcript_id et equivalences.subject_report (nullables) ;
- reprise dans competence_questions des 11 questions déjà utilisées par l'entretien (liste écrite jusqu'ici dans
  app/competence.py), avec un niveau de difficulté modifiable par l'API. Aucun critère de formation n'est créé :
  ils sont fixés par l'établissement (API /competence/criteria).
"""
import uuid
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '010_dossier_agent_competences'
down_revision: Union[str, None] = '009_agent_tools_sources'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (code, compétence, énoncé, options, bonne réponse, difficulté) — mêmes questions que app/competence.BANK
QUESTIONS = [
    ("log1", "logique", "Quel nombre complète la suite : 2, 6, 12, 20, 30, … ?", ["36", "40", "42", "44"], 2, 3),
    ("log2", "logique", "Tous les étudiants de la classe parlent anglais. Sami est dans la classe. Que peut-on "
                        "affirmer ?", ["Sami parle anglais", "Sami ne parle pas anglais", "On ne peut rien dire",
                                       "Seul Sami parle anglais"], 0, 2),
    ("log3", "logique", "Si aujourd'hui est mardi, quel jour serons-nous dans 10 jours ?",
     ["Jeudi", "Vendredi", "Samedi", "Lundi"], 1, 1),
    ("mat1", "maths", "Un article coûte 80 DT. Il est soldé de 25 %. Quel est son nouveau prix ?",
     ["55 DT", "60 DT", "65 DT", "70 DT"], 1, 2),
    ("mat2", "maths", "Quelle est la solution de l'équation 3x + 5 = 20 ?", ["x = 3", "x = 4", "x = 5", "x = 6"], 2, 1),
    ("inf1", "informatique", "Combien de valeurs différentes peut-on représenter avec 3 bits ?",
     ["3", "6", "8", "9"], 2, 2),
    ("inf2", "informatique", "Dans un programme, une boucle sert à…",
     ["stocker un fichier", "répéter des instructions", "afficher une image", "éteindre l'ordinateur"], 1, 1),
    ("ges1", "gestion", "Une entreprise vend pour 10 000 DT et ses charges sont de 7 500 DT. Quel est son bénéfice ?",
     ["1 500 DT", "2 500 DT", "3 500 DT", "17 500 DT"], 1, 1),
    ("ges2", "gestion", "Quand le prix d'un produit augmente, sans autre changement, la demande pour ce produit…",
     ["augmente en général", "diminue en général", "ne change jamais", "double toujours"], 1, 2),
    ("lan1", "langues", "Choose the correct sentence:",
     ["She don't like math.", "She doesn't likes math.", "She doesn't like math.", "She not like math."], 2, 2),
    ("lan2", "langues", "Quel mot est correctement orthographié ?",
     ["developement", "développement", "dévelopement", "developpemant"], 1, 1),
]


def upgrade() -> None:
    op.create_table(
        'transcript_extractions',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('document_id', sa.Uuid(), sa.ForeignKey('documents.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('status', sa.String(length=20), server_default='extrait', nullable=False),
        sa.Column('method', sa.String(length=30), server_default='regles', nullable=False),
        sa.Column('text_status', sa.String(length=30), server_default='ok', nullable=False),
        sa.Column('message', sa.Text(), server_default='', nullable=False),
        sa.Column('subjects', sa.JSON(), nullable=True),
        sa.Column('extracted_subjects', sa.JSON(), nullable=True),
        sa.Column('document_version', sa.Integer(), server_default='1', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_transcript_extractions_document_id', 'transcript_extractions', ['document_id'])
    op.create_index('ix_transcript_extractions_user_id', 'transcript_extractions', ['user_id'])
    op.create_index('ix_transcript_extractions_status', 'transcript_extractions', ['status'])

    op.add_column('equivalences', sa.Column('transcript_id', sa.Uuid(),
                                            sa.ForeignKey('transcript_extractions.id', ondelete='SET NULL'),
                                            nullable=True))
    op.create_index('ix_equivalences_transcript_id', 'equivalences', ['transcript_id'])
    op.add_column('equivalences', sa.Column('subject_report', sa.JSON(), nullable=True))

    op.create_table(
        'agent_actions',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('conversation_id', sa.Uuid(), sa.ForeignKey('conversations.id', ondelete='CASCADE'),
                  nullable=False),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('tool', sa.String(length=40), nullable=False),
        sa.Column('action', sa.String(length=30), nullable=False),
        sa.Column('status', sa.String(length=20), server_default='collecte', nullable=False),
        sa.Column('params', sa.JSON(), nullable=True),
        sa.Column('result', sa.JSON(), nullable=True),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('confirmed_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_agent_actions_conversation_id', 'agent_actions', ['conversation_id'])
    op.create_index('ix_agent_actions_user_id', 'agent_actions', ['user_id'])
    op.create_index('ix_agent_actions_status', 'agent_actions', ['status'])

    questions = op.create_table(
        'competence_questions',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('code', sa.String(length=40), nullable=False, unique=True),
        sa.Column('competence', sa.String(length=30), nullable=False),
        sa.Column('kind', sa.String(length=10), server_default='qcm', nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('options', sa.JSON(), nullable=True),
        sa.Column('correct_index', sa.Integer(), nullable=True),
        sa.Column('reference_answer', sa.Text(), server_default='', nullable=False),
        sa.Column('expected_keywords', sa.JSON(), nullable=True),
        sa.Column('difficulty', sa.Integer(), server_default='2', nullable=False),
        sa.Column('program_slugs', sa.JSON(), nullable=True),
        sa.Column('is_active', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('created_by', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_competence_questions_code', 'competence_questions', ['code'])
    op.create_index('ix_competence_questions_competence', 'competence_questions', ['competence'])
    op.create_index('ix_competence_questions_difficulty', 'competence_questions', ['difficulty'])
    op.create_index('ix_competence_questions_is_active', 'competence_questions', ['is_active'])

    op.create_table(
        'competence_criteria',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('program_id', sa.Uuid(), sa.ForeignKey('programs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('competence', sa.String(length=30), nullable=False),
        sa.Column('min_score', sa.Integer(), server_default='50', nullable=False),
        sa.Column('weight', sa.Integer(), server_default='1', nullable=False),
        sa.Column('description', sa.Text(), server_default='', nullable=False),
        sa.Column('updated_by', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('program_id', 'competence', name='uq_competence_criteria_program_competence'),
    )
    op.create_index('ix_competence_criteria_program_id', 'competence_criteria', ['program_id'])

    now = datetime.now(timezone.utc)
    op.bulk_insert(questions, [
        {"id": uuid.uuid4(), "code": code, "competence": comp, "kind": "qcm", "text": text, "options": options,
         "correct_index": correct, "reference_answer": options[correct], "expected_keywords": None,
         "difficulty": difficulty, "program_slugs": None, "is_active": True, "created_by": None,
         "created_at": now, "updated_at": now}
        for code, comp, text, options, correct, difficulty in QUESTIONS
    ])


def downgrade() -> None:
    op.drop_table('competence_criteria')
    op.drop_table('competence_questions')
    op.drop_table('agent_actions')
    op.drop_index('ix_equivalences_transcript_id', table_name='equivalences')
    op.drop_column('equivalences', 'subject_report')
    op.drop_column('equivalences', 'transcript_id')
    op.drop_table('transcript_extractions')
