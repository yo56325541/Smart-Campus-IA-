"""Add SHA-256 checksums to document versions.

Revision ID: 005_document_version_sha256
Revises: 004_add_academic_roles
Create Date: 2026-12-08
"""

import hashlib
import logging
from pathlib import Path
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "005_document_version_sha256"
down_revision: Union[str, None] = "004_add_academic_roles"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

logger = logging.getLogger("alembic.document_version_sha256")


def upgrade() -> None:
    op.add_column(
        "document_versions",
        sa.Column("sha256_checksum", sa.String(length=64), nullable=True),
    )

    bind = op.get_bind()
    versions = sa.table(
        "document_versions",
        sa.column("id", sa.Uuid()),
        sa.column("file_path", sa.String()),
        sa.column("sha256_checksum", sa.String(length=64)),
    )
    project_root = Path(__file__).resolve().parents[2]
    upload_root = (project_root / "data" / "uploads").resolve()

    for version_id, stored_path in bind.execute(
        sa.select(versions.c.id, versions.c.file_path)
    ).all():
        try:
            path = Path(stored_path)
            if not path.is_absolute():
                path = project_root / path
            resolved_path = path.resolve(strict=True)
            resolved_path.relative_to(upload_root)
            if not resolved_path.is_file():
                raise OSError("Stored path is not a regular file.")

            digest = hashlib.sha256()
            with resolved_path.open("rb") as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(chunk)
        except (OSError, RuntimeError, ValueError) as exc:
            logger.warning(
                "Leaving checksum NULL for document version %s: %s",
                version_id,
                exc,
            )
            continue

        bind.execute(
            sa.update(versions)
            .where(versions.c.id == version_id)
            .values(sha256_checksum=digest.hexdigest())
        )


def downgrade() -> None:
    op.drop_column("document_versions", "sha256_checksum")
