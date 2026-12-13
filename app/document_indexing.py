"""Automatic document indexing pipeline for SmartCampus AI."""

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text

from app.database import SessionLocal, engine
from app.document_processing import extract_document_text
from app.document_chunking import split_text_into_chunks
from app.embedding_service import embedding_service
from app.models import (
    Document,
    SyncLog,
    SyncStatus,
    VectorSyncAction,
    VectorSyncStatus,
    VectorSyncTask,
)
from app.vector_store import vector_store

logger = logging.getLogger("smartcampus.document_indexing")


def _advisory_lock_key(task_id: str) -> int:
    key = uuid.UUID(task_id).int & ((1 << 64) - 1)
    return key if key < (1 << 63) else key - (1 << 64)


def _try_acquire_task_lock(task_id: str):
    """Acquire a PostgreSQL session lock on a dedicated, pinned connection."""

    if engine.dialect.name != "postgresql":
        return True, None

    connection = engine.connect()
    try:
        acquired = connection.execute(
            text("SELECT pg_try_advisory_lock(:lock_key)"),
            {"lock_key": _advisory_lock_key(task_id)},
        ).scalar_one()
        connection.commit()
        if not acquired:
            connection.close()
            return False, None
        return True, connection
    except Exception:
        try:
            connection.invalidate()
        except Exception:
            logger.exception("Could not invalidate failed lock connection for task %s", task_id)
        finally:
            connection.close()
        raise


def _release_task_lock(task_id: str, connection) -> None:
    if connection is None:
        return

    try:
        released = connection.execute(
            text("SELECT pg_advisory_unlock(:lock_key)"),
            {"lock_key": _advisory_lock_key(task_id)},
        ).scalar_one()
        connection.commit()
        if not released:
            logger.error("Task advisory lock %s was not held at release", task_id)
    except Exception:
        try:
            connection.invalidate()
        except Exception:
            logger.exception("Could not invalidate lock connection for task %s", task_id)
        logger.exception("Could not release advisory lock for task %s", task_id)
    finally:
        connection.close()


def acquire_vector_sync_task_lock(task_id: str):
    """Public lock hook for operations that must synchronize with vector workers."""

    return _try_acquire_task_lock(task_id)


def release_vector_sync_task_lock(task_id: str, connection) -> None:
    _release_task_lock(task_id, connection)


def _record_failure(
    db,
    task_id: str,
    sync_log_id: uuid.UUID | None,
    error: Exception,
) -> None:
    """Persist failure status after rolling back the failed processing transaction."""

    error_message = str(error)[:4000]
    db.rollback()

    try:
        task = db.get(VectorSyncTask, task_id)
        if task is not None:
            task.status = VectorSyncStatus.failed
            task.error_message = error_message
            task.processed_at = datetime.now(timezone.utc)

        sync_log = db.get(SyncLog, sync_log_id) if sync_log_id else None
        if sync_log is None:
            sync_log = SyncLog(
                id=sync_log_id or uuid.uuid4(),
                entity_type="document_indexing",
                status=SyncStatus.failed,
                records_synced=0,
                error_message=error_message,
                completed_at=datetime.now(timezone.utc),
            )
            db.add(sync_log)
        else:
            sync_log.status = SyncStatus.failed
            sync_log.error_message = error_message
            sync_log.completed_at = datetime.now(timezone.utc)

        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Could not save failure status for task %s", task_id)


def process_vector_sync_task(task_id: str) -> bool:
    """Process or reclaim one document indexing or deletion task."""

    db = SessionLocal()
    sync_log_id = None
    lock_acquired = False
    lock_connection = None

    try:
        lock_acquired, lock_connection = _try_acquire_task_lock(task_id)
        if not lock_acquired:
            logger.info("Task %s is already being processed by another worker", task_id)
            return False

        task = db.get(VectorSyncTask, task_id, populate_existing=True)

        if task is None:
            raise ValueError(f"Vector sync task {task_id} not found.")

        if task.status == VectorSyncStatus.completed:
            return True

        # A task left in processing by an interrupted worker is safe to retry:
        # vector upserts and deletes are idempotent.
        sync_log = SyncLog(
            id=uuid.uuid4(),
            entity_type="document_indexing",
            status=SyncStatus.in_progress,
            records_synced=0,
        )
        sync_log_id = sync_log.id
        db.add(sync_log)

        task.status = VectorSyncStatus.processing
        task.error_message = None
        task.processed_at = None
        db.commit()

        if task.action == VectorSyncAction.delete:
            if task.document_id is None:
                raise ValueError("Cannot delete vectors: task has no document_id.")

            vector_store.delete_document(str(task.document_id))

            now = datetime.now(timezone.utc)
            task.status = VectorSyncStatus.completed
            task.chunk_count = 0
            task.processed_at = now

            sync_log.status = SyncStatus.success
            sync_log.records_synced = 0
            sync_log.completed_at = now

            db.commit()
            return True

        document = db.get(Document, task.document_id)
        if document is None:
            raise ValueError("Document not found.")

        file_path = Path(document.file_path)
        if not file_path.is_file():
            raise FileNotFoundError(f"Document file not found: {file_path}")

        extraction = extract_document_text(file_path)
        if not extraction.success:
            details = "; ".join(extraction.warnings)
            raise ValueError(f"Text extraction failed: {details}")

        chunks = split_text_into_chunks(extraction.text)
        if not chunks:
            raise ValueError("No text chunks were generated.")

        chunk_texts = [chunk.content for chunk in chunks]
        embeddings = asyncio.run(
            embedding_service.generate_embeddings(chunk_texts)
        )

        metadatas = [
            {
                "filename": document.filename,
                "version": document.current_version,
                "document_type": document.document_type.value,
                "chunk_index": chunk.chunk_index,
            }
            for chunk in chunks
        ]

        vector_store.add_chunks(
            document_id=str(document.id),
            chunks=chunk_texts,
            embeddings=embeddings,
            metadatas=metadatas,
        )

        stored = vector_store.collection.get(
            where={"document_id": str(document.id)}
        )
        expected_ids = {
            f"{document.id}_{index}"
            for index in range(len(chunks))
        }
        stale_ids = [
            stored_id
            for stored_id in stored["ids"]
            if stored_id not in expected_ids
        ]

        if stale_ids:
            vector_store.collection.delete(ids=stale_ids)

        now = datetime.now(timezone.utc)
        task.status = VectorSyncStatus.completed
        task.chunk_count = len(chunks)
        task.vector_dimensions = embedding_service.dimensions
        task.embedding_model = embedding_service.model
        task.processed_at = now
        task.error_message = (
            "; ".join(extraction.warnings)
            if extraction.warnings
            else None
        )

        sync_log.status = SyncStatus.success
        sync_log.records_synced = len(chunks)
        sync_log.completed_at = now
        sync_log.error_message = (
            "; ".join(extraction.warnings)
            if extraction.warnings
            else None
        )

        db.commit()

        logger.info(
            "Document %s indexed successfully: %s chunks",
            document.id,
            len(chunks),
        )
        return True

    except Exception as exc:
        _record_failure(db, task_id, sync_log_id, exc)
        logger.exception("Document indexing task %s failed", task_id)
        return False

    finally:
        try:
            if lock_acquired:
                _release_task_lock(task_id, lock_connection)
        except Exception:
            logger.exception("Could not release task lock for %s", task_id)
        finally:
            db.close()
