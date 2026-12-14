"""Agent orchestré par LangGraph : outils et sources autorisés, journal des décisions, validations humaines

Revision ID: 009_agent_tools_sources
Revises: 008_pgvector_dense_rag
Create Date: 2026-12-13 12:00:00.000000

Ajout de tables uniquement : aucune donnée existante n'est modifiée ni supprimée. Tables vides = configuration par
défaut du catalogue (tous les outils activés, toutes les sources publiées autorisées).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '009_agent_tools_sources'
down_revision: Union[str, None] = '008_pgvector_dense_rag'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'agent_tools',
        sa.Column('name', sa.String(length=40), primary_key=True),
        sa.Column('enabled', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('allowed_modes', sa.JSON(), nullable=True),
        sa.Column('requires_validation', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('description', sa.Text(), server_default='', nullable=False),
        sa.Column('updated_by', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        'agent_sources',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('kind', sa.String(length=30), nullable=False),
        sa.Column('value', sa.String(length=150), nullable=False),
        sa.Column('enabled', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('note', sa.Text(), server_default='', nullable=False),
        sa.Column('updated_by', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('kind', 'value', name='uq_agent_sources_kind_value'),
    )
    op.create_index('ix_agent_sources_kind', 'agent_sources', ['kind'])
    op.create_table(
        'agent_decisions',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('conversation_id', sa.Uuid(), sa.ForeignKey('conversations.id', ondelete='CASCADE'),
                  nullable=False),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('message', sa.Text(), server_default='', nullable=False),
        sa.Column('tool', sa.String(length=40), nullable=False),
        sa.Column('decided_by', sa.String(length=20), server_default='llm', nullable=False),
        sa.Column('confidence', sa.Numeric(4, 3), nullable=True),
        sa.Column('reason', sa.Text(), server_default='', nullable=False),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('trace', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_agent_decisions_conversation_id', 'agent_decisions', ['conversation_id'])
    op.create_index('ix_agent_decisions_tool', 'agent_decisions', ['tool'])
    op.create_index('ix_agent_decisions_created_at', 'agent_decisions', ['created_at'])
    op.create_table(
        'agent_reviews',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('conversation_id', sa.Uuid(), sa.ForeignKey('conversations.id', ondelete='SET NULL'),
                  nullable=True),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('question', sa.Text(), server_default='', nullable=False),
        sa.Column('tool', sa.String(length=40), server_default='human_handoff', nullable=False),
        sa.Column('reason', sa.Text(), server_default='', nullable=False),
        sa.Column('status', sa.String(length=20), server_default='a_examiner', nullable=False),
        sa.Column('response', sa.Text(), server_default='', nullable=False),
        sa.Column('reviewed_by', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_agent_reviews_conversation_id', 'agent_reviews', ['conversation_id'])
    op.create_index('ix_agent_reviews_user_id', 'agent_reviews', ['user_id'])
    op.create_index('ix_agent_reviews_status', 'agent_reviews', ['status'])
    op.create_index('ix_agent_reviews_created_at', 'agent_reviews', ['created_at'])


def downgrade() -> None:
    op.drop_table('agent_reviews')
    op.drop_table('agent_decisions')
    op.drop_table('agent_sources')
    op.drop_table('agent_tools')
