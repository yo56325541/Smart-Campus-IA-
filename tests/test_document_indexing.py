from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import UUID, uuid4

from app import document_indexing
from app.models import (
    DocumentType,
    SyncLog,
    SyncStatus,
    VectorSyncAction,
    VectorSyncStatus,
    VectorSyncTask,
)


class FakeSession:
    def __init__(self, task, document=None, failing_commits=()):
        self.task = task
        self.document = document
        self.failing_commits = set(failing_commits)
        self.sync_logs = {}
        self.pending_logs = []
        self.commit_count = 0
        self.rollback_count = 0
        self.close_count = 0
        self.get_calls = []
        self._task_state = self._snapshot_task()
        self._sync_log_states = {}

    def _snapshot_task(self):
        if self.task is None:
            return None
        return {
            key: deepcopy(getattr(self.task, key))
            for key in (
                "status",
                "error_message",
                "processed_at",
                "chunk_count",
                "vector_dimensions",
                "embedding_model",
            )
        }

    @staticmethod
    def _snapshot_sync_log(sync_log):
        return {
            key: deepcopy(getattr(sync_log, key))
            for key in (
                "status",
                "records_synced",
                "error_message",
                "completed_at",
            )
        }

    def get(self, model, object_id, **kwargs):
        self.get_calls.append((model, object_id, kwargs))
        if model is VectorSyncTask:
            if self.task is None:
                return None
            return self.task if str(self.task.id) == str(object_id) else None
        if model is document_indexing.Document:
            if self.task is None:
                return None
            return self.document if str(self.task.document_id) == str(object_id) else None
        if model is SyncLog:
            try:
                return self.sync_logs.get(UUID(str(object_id)))
            except ValueError:
                return None
        return None

    def add(self, record):
        if isinstance(record, SyncLog):
            self.pending_logs.append(record)

    def commit(self):
        self.commit_count += 1
        if self.commit_count in self.failing_commits:
            raise RuntimeError("Database commit failed")

        for sync_log in self.pending_logs:
            self.sync_logs[sync_log.id] = sync_log
        self.pending_logs.clear()
        self._task_state = self._snapshot_task()
        self._sync_log_states = {
            sync_log_id: self._snapshot_sync_log(sync_log)
            for sync_log_id, sync_log in self.sync_logs.items()
        }

    def rollback(self):
        self.rollback_count += 1
        self.pending_logs.clear()
        if self.task is not None and self._task_state is not None:
            for key, value in self._task_state.items():
                setattr(self.task, key, deepcopy(value))
        for sync_log_id, state in self._sync_log_states.items():
            sync_log = self.sync_logs[sync_log_id]
            for key, value in state.items():
                setattr(sync_log, key, deepcopy(value))

    def close(self):
        self.close_count += 1


def make_task(action=VectorSyncAction.upsert, status=VectorSyncStatus.pending):
    return SimpleNamespace(
        id=uuid4(),
        document_id=uuid4(),
        action=action,
        status=status,
        error_message=None,
        processed_at=None,
        chunk_count=0,
        vector_dimensions=1024,
        embedding_model="qwen3-embedding:0.6b",
    )


def make_document(task, file_path):
    return SimpleNamespace(
        id=task.document_id,
        file_path=str(file_path),
        filename="test.pdf",
        current_version=1,
        document_type=DocumentType.autre,
    )


def setup_database(monkeypatch, task, document=None, failing_commits=()):
    db = FakeSession(task, document, failing_commits)
    monkeypatch.setattr(document_indexing, "SessionLocal", lambda: db)
    db.acquire_task_lock = MagicMock(return_value=(True, None))
    db.release_task_lock = MagicMock()
    monkeypatch.setattr(
        document_indexing,
        "_try_acquire_task_lock",
        db.acquire_task_lock,
    )
    monkeypatch.setattr(
        document_indexing,
        "_release_task_lock",
        db.release_task_lock,
    )
    return db


def configure_successful_upsert(monkeypatch, task, chunks=None):
    chunks = chunks or [
        SimpleNamespace(content="First chunk", chunk_index=0),
        SimpleNamespace(content="Second chunk", chunk_index=1),
    ]
    monkeypatch.setattr(
        document_indexing,
        "extract_document_text",
        lambda path: SimpleNamespace(
            success=True,
            text="SmartCampus document content",
            warnings=[],
        ),
    )
    monkeypatch.setattr(
        document_indexing,
        "split_text_into_chunks",
        lambda text: chunks,
    )

    async def fake_embeddings(texts):
        return [[0.1] * 1024 for _ in texts]

    monkeypatch.setattr(
        document_indexing.embedding_service,
        "generate_embeddings",
        fake_embeddings,
    )
    add_chunks = MagicMock()
    monkeypatch.setattr(document_indexing.vector_store, "add_chunks", add_chunks)
    monkeypatch.setattr(
        document_indexing.vector_store.collection,
        "get",
        lambda **kwargs: {
            "ids": [
                f"{task.document_id}_0",
                f"{task.document_id}_1",
                f"{task.document_id}_old",
            ]
        },
    )
    delete_stale = MagicMock()
    monkeypatch.setattr(
        document_indexing.vector_store.collection,
        "delete",
        delete_stale,
    )
    return add_chunks, delete_stale


def assert_failed_task_and_log(task, db, message):
    assert task.status == VectorSyncStatus.failed
    assert message in task.error_message
    assert len(db.sync_logs) == 1
    sync_log = next(iter(db.sync_logs.values()))
    assert sync_log.status == SyncStatus.failed
    assert message in sync_log.error_message
    assert sync_log.completed_at is not None
    return sync_log


def test_successful_document_indexing_removes_stale_chunks(monkeypatch, tmp_path):
    task = make_task()
    file_path = tmp_path / "test.pdf"
    file_path.write_bytes(b"fake PDF")
    document = make_document(task, file_path)
    db = setup_database(monkeypatch, task, document)
    add_chunks, delete_stale = configure_successful_upsert(monkeypatch, task)

    result = document_indexing.process_vector_sync_task(str(task.id))

    assert result is True
    assert task.status == VectorSyncStatus.completed
    assert task.chunk_count == 2
    assert task.error_message is None
    add_chunks.assert_called_once()
    delete_stale.assert_called_once_with(ids=[f"{task.document_id}_old"])
    assert len(db.sync_logs) == 1
    sync_log = next(iter(db.sync_logs.values()))
    assert sync_log.status == SyncStatus.success
    assert sync_log.records_synced == 2
    db.release_task_lock.assert_called_once_with(str(task.id), None)
    assert db.close_count == 1


def test_delete_document_vectors_and_repeat_completed_task(monkeypatch):
    task = make_task(action=VectorSyncAction.delete)
    db = setup_database(monkeypatch, task)
    delete_document = MagicMock()
    monkeypatch.setattr(
        document_indexing.vector_store,
        "delete_document",
        delete_document,
    )

    assert document_indexing.process_vector_sync_task(str(task.id)) is True
    assert task.status == VectorSyncStatus.completed
    assert task.chunk_count == 0
    first_log = next(iter(db.sync_logs.values()))
    assert first_log.status == SyncStatus.success

    assert document_indexing.process_vector_sync_task(str(task.id)) is True
    delete_document.assert_called_once_with(str(task.document_id))
    assert len(db.sync_logs) == 1
    assert db.close_count == 2


def test_delete_task_can_retry_after_sql_commit_failure(monkeypatch):
    task = make_task(action=VectorSyncAction.delete)
    db = setup_database(monkeypatch, task, failing_commits={2})
    delete_document = MagicMock()
    monkeypatch.setattr(
        document_indexing.vector_store,
        "delete_document",
        delete_document,
    )

    assert document_indexing.process_vector_sync_task(str(task.id)) is False
    assert_failed_task_and_log(task, db, "Database commit failed")

    assert document_indexing.process_vector_sync_task(str(task.id)) is True
    assert task.status == VectorSyncStatus.completed
    assert delete_document.call_count == 2
    delete_document.assert_called_with(str(task.document_id))
    assert list(db.sync_logs.values())[-1].status == SyncStatus.success
    assert db.close_count == 2


def test_processing_task_is_reclaimed(monkeypatch, tmp_path):
    task = make_task(status=VectorSyncStatus.processing)
    file_path = tmp_path / "stale-processing.pdf"
    file_path.write_bytes(b"fake PDF")
    document = make_document(task, file_path)
    db = setup_database(monkeypatch, task, document)
    configure_successful_upsert(monkeypatch, task)

    assert document_indexing.process_vector_sync_task(str(task.id)) is True
    assert task.status == VectorSyncStatus.completed
    assert next(iter(db.sync_logs.values())).status == SyncStatus.success


def test_completed_upsert_task_is_not_processed_again(monkeypatch):
    task = make_task(status=VectorSyncStatus.completed)
    db = setup_database(monkeypatch, task)
    add_chunks = MagicMock()
    monkeypatch.setattr(document_indexing.vector_store, "add_chunks", add_chunks)

    assert document_indexing.process_vector_sync_task(str(task.id)) is True
    add_chunks.assert_not_called()
    assert db.commit_count == 0
    db.acquire_task_lock.assert_called_once_with(str(task.id))
    db.release_task_lock.assert_called_once_with(str(task.id), None)
    assert db.get_calls[0][2] == {"populate_existing": True}
    assert db.close_count == 1


def test_locked_task_is_not_processed_or_marked_failed(monkeypatch):
    task = make_task()
    db = setup_database(monkeypatch, task)
    db.acquire_task_lock.return_value = (False, None)

    assert document_indexing.process_vector_sync_task(str(task.id)) is False
    assert task.status == VectorSyncStatus.pending
    assert task.error_message is None
    assert db.get_calls == []
    assert db.sync_logs == {}
    db.release_task_lock.assert_not_called()
    assert db.close_count == 1


def test_missing_task_is_logged_and_session_is_closed(monkeypatch):
    db = setup_database(monkeypatch, None)

    assert document_indexing.process_vector_sync_task(str(uuid4())) is False
    assert len(db.sync_logs) == 1
    sync_log = next(iter(db.sync_logs.values()))
    assert sync_log.status == SyncStatus.failed
    assert "not found" in sync_log.error_message
    assert db.close_count == 1


def test_document_not_found_marks_task_and_sync_log_failed(monkeypatch):
    task = make_task()
    db = setup_database(monkeypatch, task)

    assert document_indexing.process_vector_sync_task(str(task.id)) is False
    assert_failed_task_and_log(task, db, "Document not found")
    db.release_task_lock.assert_called_once_with(str(task.id), None)
    assert db.close_count == 1


def test_delete_without_document_id_marks_task_and_sync_log_failed(monkeypatch):
    task = make_task(action=VectorSyncAction.delete)
    task.document_id = None
    db = setup_database(monkeypatch, task)
    delete_document = MagicMock()
    monkeypatch.setattr(
        document_indexing.vector_store,
        "delete_document",
        delete_document,
    )

    assert document_indexing.process_vector_sync_task(str(task.id)) is False
    assert_failed_task_and_log(task, db, "task has no document_id")
    delete_document.assert_not_called()
    db.release_task_lock.assert_called_once_with(str(task.id), None)


def test_missing_file_marks_task_and_sync_log_failed(monkeypatch, tmp_path):
    task = make_task()
    document = make_document(task, tmp_path / "missing.pdf")
    db = setup_database(monkeypatch, task, document)

    assert document_indexing.process_vector_sync_task(str(task.id)) is False
    assert_failed_task_and_log(task, db, "Document file not found")


def test_extraction_failure_marks_task_and_sync_log_failed(monkeypatch, tmp_path):
    task = make_task()
    file_path = tmp_path / "invalid.pdf"
    file_path.write_bytes(b"fake PDF")
    document = make_document(task, file_path)
    db = setup_database(monkeypatch, task, document)
    monkeypatch.setattr(
        document_indexing,
        "extract_document_text",
        lambda path: SimpleNamespace(
            success=False,
            text="",
            warnings=["PDF contains no readable text"],
        ),
    )

    assert document_indexing.process_vector_sync_task(str(task.id)) is False
    assert_failed_task_and_log(task, db, "Text extraction failed")


def test_embedding_failure_marks_task_and_sync_log_failed(monkeypatch, tmp_path):
    task = make_task()
    file_path = tmp_path / "embedding-failure.pdf"
    file_path.write_bytes(b"fake PDF")
    document = make_document(task, file_path)
    db = setup_database(monkeypatch, task, document)
    monkeypatch.setattr(
        document_indexing,
        "extract_document_text",
        lambda path: SimpleNamespace(success=True, text="content", warnings=[]),
    )
    monkeypatch.setattr(
        document_indexing,
        "split_text_into_chunks",
        lambda text: [SimpleNamespace(content="chunk", chunk_index=0)],
    )

    async def failing_embeddings(texts):
        raise RuntimeError("Embedding service unavailable")

    monkeypatch.setattr(
        document_indexing.embedding_service,
        "generate_embeddings",
        failing_embeddings,
    )

    assert document_indexing.process_vector_sync_task(str(task.id)) is False
    assert_failed_task_and_log(task, db, "Embedding service unavailable")


def test_chroma_write_failure_marks_task_and_sync_log_failed(monkeypatch, tmp_path):
    task = make_task()
    file_path = tmp_path / "chroma-write-failure.pdf"
    file_path.write_bytes(b"fake PDF")
    document = make_document(task, file_path)
    db = setup_database(monkeypatch, task, document)
    configure_successful_upsert(monkeypatch, task)
    monkeypatch.setattr(
        document_indexing.vector_store,
        "add_chunks",
        MagicMock(side_effect=RuntimeError("Chroma write failed")),
    )

    assert document_indexing.process_vector_sync_task(str(task.id)) is False
    assert_failed_task_and_log(task, db, "Chroma write failed")


def test_failure_after_chroma_write_can_be_retried(monkeypatch, tmp_path):
    task = make_task()
    file_path = tmp_path / "retry-after-write.pdf"
    file_path.write_bytes(b"fake PDF")
    document = make_document(task, file_path)
    db = setup_database(monkeypatch, task, document)
    add_chunks, delete_stale = configure_successful_upsert(monkeypatch, task)
    get_chunks = MagicMock(
        side_effect=[
            RuntimeError("Chroma read after write failed"),
            {"ids": [f"{task.document_id}_0", f"{task.document_id}_1"]},
        ]
    )
    monkeypatch.setattr(
        document_indexing.vector_store.collection,
        "get",
        get_chunks,
    )

    assert document_indexing.process_vector_sync_task(str(task.id)) is False
    assert_failed_task_and_log(task, db, "Chroma read after write failed")

    assert document_indexing.process_vector_sync_task(str(task.id)) is True
    assert task.status == VectorSyncStatus.completed
    assert task.error_message is None
    assert add_chunks.call_count == 2
    delete_stale.assert_not_called()
    assert list(db.sync_logs.values())[-1].status == SyncStatus.success
    assert list(db.sync_logs.values())[0].status == SyncStatus.failed
    assert db.close_count == 2


def test_stale_chunk_deletion_failure_marks_task_failed(monkeypatch, tmp_path):
    task = make_task()
    file_path = tmp_path / "stale-delete-failure.pdf"
    file_path.write_bytes(b"fake PDF")
    document = make_document(task, file_path)
    db = setup_database(monkeypatch, task, document)
    configure_successful_upsert(monkeypatch, task)
    monkeypatch.setattr(
        document_indexing.vector_store.collection,
        "delete",
        MagicMock(side_effect=RuntimeError("Stale vector deletion failed")),
    )

    assert document_indexing.process_vector_sync_task(str(task.id)) is False
    assert_failed_task_and_log(task, db, "Stale vector deletion failed")


def test_delete_failure_marks_task_and_sync_log_failed(monkeypatch):
    task = make_task(action=VectorSyncAction.delete)
    db = setup_database(monkeypatch, task)
    monkeypatch.setattr(
        document_indexing.vector_store,
        "delete_document",
        MagicMock(side_effect=RuntimeError("Vector deletion failed")),
    )

    assert document_indexing.process_vector_sync_task(str(task.id)) is False
    assert_failed_task_and_log(task, db, "Vector deletion failed")


def test_initial_commit_failure_records_failed_task_and_sync_log(monkeypatch):
    task = make_task()
    db = setup_database(monkeypatch, task, failing_commits={1})

    assert document_indexing.process_vector_sync_task(str(task.id)) is False
    assert_failed_task_and_log(task, db, "Database commit failed")
    assert db.rollback_count == 1
    assert db.close_count == 1


def test_session_closes_when_failure_status_commit_fails(monkeypatch):
    task = make_task()
    db = setup_database(monkeypatch, task, failing_commits={1, 2})

    assert document_indexing.process_vector_sync_task(str(task.id)) is False
    assert db.rollback_count == 2
    assert db.close_count == 1
