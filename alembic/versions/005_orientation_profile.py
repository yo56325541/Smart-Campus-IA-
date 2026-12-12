"""Orientation interview fields on academic profiles

Revision ID: 005_orientation_profile
Revises: 004_add_academic_roles
Create Date: 2026-11-30 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '005_orientation_profile'
down_revision: Union[str, None] = '004_add_academic_roles'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('academic_profiles', sa.Column('bac_type', sa.String(length=100), nullable=False, server_default=''))
    op.add_column('academic_profiles', sa.Column('favorite_subjects', sa.Text(), nullable=False, server_default=''))
    op.add_column('academic_profiles', sa.Column('career_goals', sa.Text(), nullable=False, server_default=''))
    op.add_column('academic_profiles', sa.Column('orientation_state', sa.JSON(), nullable=True))
    op.add_column('academic_profiles', sa.Column('orientation_completed_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column('academic_profiles', 'orientation_completed_at')
    op.drop_column('academic_profiles', 'orientation_state')
    op.drop_column('academic_profiles', 'career_goals')
    op.drop_column('academic_profiles', 'favorite_subjects')
    op.drop_column('academic_profiles', 'bac_type')
