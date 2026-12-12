"""Official documents, vector store, interview slots, competence assessments, equivalence pre-analysis

Revision ID: 006_official_docs_vectors
Revises: 005_orientation_profile
Create Date: 2026-11-30 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = '006_official_docs_vectors'
down_revision: Union[str, None] = '005_orientation_profile'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'official_documents',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('slug', sa.String(length=150), nullable=False),
        sa.Column('institution', sa.String(length=20), server_default='', nullable=False),
        sa.Column('doc_type', sa.String(length=50), server_default='', nullable=False),
        sa.Column('title', sa.String(length=300), server_default='', nullable=False),
        sa.Column('source_url', sa.String(length=500), server_default='', nullable=False),
        sa.Column('collected_at', sa.String(length=30), server_default='', nullable=False),
        sa.Column('verification_status', sa.String(length=30), server_default='non_verifie', nullable=False),
        sa.Column('extraction_status', sa.String(length=30), server_default='', nullable=False),
        sa.Column('content', sa.Text(), server_default='', nullable=False),
        sa.Column('extra', sa.JSON(), nullable=True),
        sa.Column('content_hash', sa.String(length=64), server_default='', nullable=False),
        sa.Column('version', sa.Integer(), server_default='1', nullable=False),
        sa.Column('position', sa.Integer(), server_default='0', nullable=False),
        sa.Column('is_published', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('original_filename', sa.String(length=255), server_default='', nullable=False),
        sa.Column('file_path', sa.String(length=500), server_default='', nullable=False),
        sa.Column('mime_type', sa.String(length=100), server_default='', nullable=False),
        sa.Column('file_size', sa.Integer(), server_default='0', nullable=False),
        sa.Column('indexed_hash', sa.String(length=64), nullable=True),
        sa.Column('indexed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_official_documents_slug', 'official_documents', ['slug'], unique=True)
    op.create_index('ix_official_documents_institution', 'official_documents', ['institution'])
    op.create_index('ix_official_documents_is_published', 'official_documents', ['is_published'])

    op.create_table(
        'document_chunks',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('official_document_id', sa.Uuid(),
                  sa.ForeignKey('official_documents.id', ondelete='CASCADE'), nullable=False),
        sa.Column('chunk_index', sa.Integer(), server_default='0', nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('embedding', sa.JSON(), nullable=False),
        sa.Column('embedding_model', sa.String(length=100), server_default='', nullable=False),
        sa.Column('dimensions', sa.Integer(), server_default='0', nullable=False),
        sa.Column('content_hash', sa.String(length=64), server_default='', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_document_chunks_official_document_id', 'document_chunks', ['official_document_id'])

    op.add_column('vector_sync_tasks', sa.Column('official_document_id', sa.Uuid(),
                                                 sa.ForeignKey('official_documents.id', ondelete='SET NULL'),
                                                 nullable=True))
    op.add_column('vector_sync_tasks', sa.Column('content_hash', sa.String(length=64), nullable=True))
    op.add_column('vector_sync_tasks', sa.Column('attempts', sa.Integer(), server_default='0', nullable=False))
    op.create_index('ix_vector_sync_tasks_official_document_id', 'vector_sync_tasks', ['official_document_id'])

    interview_type = postgresql.ENUM('en_ligne', 'presentiel', name='interview_type', create_type=False)
    op.create_table(
        'interview_slots',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('starts_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('duration_minutes', sa.Integer(), server_default='30', nullable=False),
        sa.Column('interview_type', interview_type, server_default='en_ligne', nullable=False),
        sa.Column('location_or_link', sa.String(length=300), server_default='', nullable=False),
        sa.Column('institution', sa.String(length=20), nullable=True),
        sa.Column('created_by', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('booked_application_id', sa.Uuid(), sa.ForeignKey('applications.id', ondelete='SET NULL'),
                  nullable=True, unique=True),
        sa.Column('booked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_interview_slots_starts_at', 'interview_slots', ['starts_at'])

    op.create_table(
        'competence_assessments',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('status', sa.String(length=20), server_default='in_progress', nullable=False),
        sa.Column('state', sa.JSON(), nullable=True),
        sa.Column('report', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_competence_assessments_user_id', 'competence_assessments', ['user_id'])
    op.create_index('ix_competence_assessments_status', 'competence_assessments', ['status'])

    op.add_column('equivalences', sa.Column('pre_analysis', sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column('equivalences', 'pre_analysis')
    op.drop_table('competence_assessments')
    op.drop_table('interview_slots')
    op.drop_index('ix_vector_sync_tasks_official_document_id', table_name='vector_sync_tasks')
    op.drop_column('vector_sync_tasks', 'attempts')
    op.drop_column('vector_sync_tasks', 'content_hash')
    op.drop_column('vector_sync_tasks', 'official_document_id')
    op.drop_table('document_chunks')
    op.drop_table('official_documents')
