
"""Candidatures, documents, sync logs and conversation messages

Revision ID: 002_candidatures_docs_msgs
Revises: 002_applications
Create Date: 2026-11-21 18:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Revision identifiers
revision: str = "002_candidatures_docs_msgs"
down_revision: Union[str, None] = "002_applications"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    # 1. Rename legacy application enum if necessary.
    # This keeps the enum name consistent with app/models.py.
    if bind.dialect.name == "postgresql":
        bind.execute(sa.text("""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1
                    FROM pg_type
                    WHERE typname = 'applicationstatus'
                )
                AND NOT EXISTS (
                    SELECT 1
                    FROM pg_type
                    WHERE typname = 'application_status'
                )
                THEN
                    ALTER TYPE applicationstatus
                    RENAME TO application_status;
                END IF;
            END
            $$;
        """))

    # 2. Create document and message enums.
    document_type_enum = sa.Enum(
        "diplome",
        "releve_notes",
        "cin",
        "cv",
        "autre",
        name="document_type",
    )

    sync_status_enum = sa.Enum(
        "in_progress",
        "success",
        "failed",
        name="sync_status",
    )

    message_role_enum = sa.Enum(
        "user",
        "assistant",
        "system",
        name="message_role",
    )

    # 3. Create messages table.
    op.create_table(
        "messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column(
            "role",
            message_role_enum,
            server_default="user",
            nullable=False,
        ),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        op.f("ix_messages_conversation_id"),
        "messages",
        ["conversation_id"],
        unique=False,
    )

    op.create_index(
        op.f("ix_messages_created_at"),
        "messages",
        ["created_at"],
        unique=False,
    )

    # 4. Create documents table.
    op.create_table(
        "documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("application_id", sa.Uuid(), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "document_type",
            document_type_enum,
            server_default="autre",
            nullable=False,
        ),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column(
            "file_path",
            sa.String(length=500),
            server_default="",
            nullable=False,
        ),
        sa.Column(
            "mime_type",
            sa.String(length=100),
            server_default="application/octet-stream",
            nullable=False,
        ),
        sa.Column(
            "file_size",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "is_verified",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["applications.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        op.f("ix_documents_application_id"),
        "documents",
        ["application_id"],
        unique=False,
    )

    op.create_index(
        op.f("ix_documents_user_id"),
        "documents",
        ["user_id"],
        unique=False,
    )

    op.create_index(
        op.f("ix_documents_document_type"),
        "documents",
        ["document_type"],
        unique=False,
    )

    # 5. Create sync_logs table.
    op.create_table(
        "sync_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column(
            "status",
            sync_status_enum,
            server_default="in_progress",
            nullable=False,
        ),
        sa.Column(
            "records_synced",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        op.f("ix_sync_logs_entity_type"),
        "sync_logs",
        ["entity_type"],
        unique=False,
    )

    op.create_index(
        op.f("ix_sync_logs_status"),
        "sync_logs",
        ["status"],
        unique=False,
    )


def downgrade() -> None:
    # Remove sync_logs.
    op.drop_index(
        op.f("ix_sync_logs_status"),
        table_name="sync_logs",
    )
    op.drop_index(
        op.f("ix_sync_logs_entity_type"),
        table_name="sync_logs",
    )
    op.drop_table("sync_logs")

    # Remove documents.
    op.drop_index(
        op.f("ix_documents_document_type"),
        table_name="documents",
    )
    op.drop_index(
        op.f("ix_documents_user_id"),
        table_name="documents",
    )
    op.drop_index(
        op.f("ix_documents_application_id"),
        table_name="documents",
    )
    op.drop_table("documents")

    # Remove messages.
    op.drop_index(
        op.f("ix_messages_created_at"),
        table_name="messages",
    )
    op.drop_index(
        op.f("ix_messages_conversation_id"),
        table_name="messages",
    )
    op.drop_table("messages")

    # Remove only enums owned by this migration.
    bind = op.get_bind()

    if bind.dialect.name == "postgresql":
        sa.Enum(name="message_role").drop(
            bind,
            checkfirst=True,
        )
        sa.Enum(name="sync_status").drop(
            bind,
            checkfirst=True,
        )
        sa.Enum(name="document_type").drop(
            bind,
            checkfirst=True,
        )
