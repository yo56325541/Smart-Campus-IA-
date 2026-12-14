"""Documents officiels ↔ base vectorielle (SA-47 à SA-50).

- SA-48 Détection des changements : chaque document porte l'empreinte de son contenu (content_hash) et celle de la
  version indexée (indexed_hash). Différentes → réindexation ; dépublié ou supprimé mais encore indexé → retrait.
- SA-49 Automatisation : toute création / modification / publication / suppression par l'API met une tâche en file
  et la traite aussitôt en arrière-plan ; au démarrage, les changements sont détectés et traités.
- SA-50 Modifications, suppressions, erreurs : une tâche dépassée par une version plus récente est ignorée, une
  erreur est enregistrée (statut failed + message) et la tâche est relancée jusqu'à VECTOR_SYNC_MAX_ATTEMPTS.
Chaque exécution est tracée dans sync_logs (entity_type « rag_embeddings »).
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import settings
from .embeddings import EmbeddingError, chunk_text, get_embedder
from .models import (DocumentChunk, OfficialDocument, SyncLog, SyncStatus, VectorSyncAction, VectorSyncStatus,
                     VectorSyncTask)
from . import vector_store

logger = logging.getLogger("smartcampus.doc_sync")
CORPUS_JSON = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "corpus_rag_iit_isb.json")


def _now() -> datetime:
    return datetime.now(timezone.utc)


_BASE_KEYS = {"document_id", "etablissement", "type", "source_url", "date_collecte", "statut_verification",
              "statut_extraction", "content"}


def doc_hash(doc: OfficialDocument) -> str:
    raw = "\n".join([doc.title or "", doc.institution or "", doc.content or "",
                     json.dumps(doc.extra or {}, sort_keys=True, ensure_ascii=False)])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _title_from_slug(slug: str) -> str:
    return slug.replace("-", " ").strip().capitalize()


def notify_corpus_changed() -> None:
    """Le corpus du chatbot (RAG lexical) est relu depuis la base au prochain message."""
    from . import services_llm
    services_llm.invalidate_corpus()


# ---------------------------------------------------------------------------
# Corpus
# ---------------------------------------------------------------------------
def seed_from_json(db: Session) -> int:
    """Importe le corpus historique (data/corpus_rag_iit_isb.json) si la table est vide."""
    if db.scalar(select(func.count()).select_from(OfficialDocument)):
        return 0
    if not os.path.exists(CORPUS_JSON):
        return 0
    with open(CORPUS_JSON, encoding="utf-8") as f:
        items = json.load(f)
    for pos, it in enumerate(items):
        extra = {k: v for k, v in it.items() if k not in _BASE_KEYS}
        doc = OfficialDocument(
            slug=it["document_id"], institution=it.get("etablissement", ""), doc_type=it.get("type", ""),
            title=str(extra.get("formation") or _title_from_slug(it["document_id"])), extra=extra or None,
            source_url=it.get("source_url", ""),
            collected_at=str(it.get("date_collecte", "")), verification_status=it.get("statut_verification", "non_verifie"),
            extraction_status=it.get("statut_extraction", ""), content=it.get("content", ""), position=pos,
            is_published=True)
        doc.content_hash = doc_hash(doc)
        db.add(doc)
    db.commit()
    logger.info(f"Corpus officiel importé en base : {len(items)} documents")
    return len(items)


def corpus_dicts(db: Session) -> List[Dict[str, Any]]:
    """Documents publiés au format du corpus RAG (mêmes clés que le fichier JSON historique)."""
    docs = db.scalars(select(OfficialDocument)
                      .where(OfficialDocument.is_published.is_(True), OfficialDocument.deleted_at.is_(None))
                      .order_by(OfficialDocument.position, OfficialDocument.created_at)).all()
    out = []
    for d in docs:
        item: Dict[str, Any] = {"document_id": d.slug, "etablissement": d.institution}
        item.update(d.extra or {})
        item.update({"type": d.doc_type, "source_url": d.source_url, "date_collecte": d.collected_at,
                     "statut_verification": d.verification_status, "content": d.content})
        if d.extraction_status and not d.extraction_status.startswith(("ok", "saisie")):
            item["statut_extraction"] = d.extraction_status
        out.append(item)
    return out


# ---------------------------------------------------------------------------
# Détection des changements (SA-48)
# ---------------------------------------------------------------------------
def needed_action(doc: OfficialDocument, model: str) -> Optional[VectorSyncAction]:
    live = doc.is_published and doc.deleted_at is None and bool((doc.content or "").strip())
    if live:
        if doc.indexed_hash != doc.content_hash:
            return VectorSyncAction.upsert
        return None
    return VectorSyncAction.delete if doc.indexed_hash is not None else None


def detect_changes(db: Session) -> List[Tuple[OfficialDocument, VectorSyncAction]]:
    model = get_embedder().name
    changes = []
    indexed_models: Dict[Any, set] = {}
    for doc_id, chunk_model in db.execute(select(DocumentChunk.official_document_id, DocumentChunk.embedding_model)
                                          .distinct()).all():
        indexed_models.setdefault(doc_id, set()).add(chunk_model)
    for doc in db.scalars(select(OfficialDocument).order_by(OfficialDocument.position)).all():
        action = needed_action(doc, model)
        # Changement de modèle d'embeddings : tout est réindexé avec le nouveau modèle
        if action is None and doc.indexed_hash is not None and model not in indexed_models.get(doc.id, set()) \
                and doc.is_published and doc.deleted_at is None:
            action = VectorSyncAction.upsert
        if action is not None:
            changes.append((doc, action))
    return changes


def enqueue(db: Session, doc: OfficialDocument, action: VectorSyncAction) -> VectorSyncTask:
    """Met une tâche en file (pas de doublon : une tâche en attente identique est réutilisée)."""
    existing = db.scalar(select(VectorSyncTask).where(
        VectorSyncTask.official_document_id == doc.id, VectorSyncTask.action == action,
        VectorSyncTask.status == VectorSyncStatus.pending, VectorSyncTask.content_hash == doc.content_hash))
    if existing:
        return existing
    embedder = get_embedder()
    task = VectorSyncTask(official_document_id=doc.id, action=action, status=VectorSyncStatus.pending,
                          embedding_model=embedder.name, collection_name="official_documents",
                          content_hash=doc.content_hash, vector_dimensions=0, attempts=0)
    db.add(task)
    db.flush()
    return task


# ---------------------------------------------------------------------------
# Traitement (SA-49 / SA-50)
# ---------------------------------------------------------------------------
@dataclass
class SyncReport:
    detected: int = 0
    processed: int = 0
    indexed: int = 0
    removed: int = 0
    skipped: int = 0
    failed: int = 0
    chunks: int = 0
    errors: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return self.__dict__.copy()


def _process(db: Session, task: VectorSyncTask, report: SyncReport) -> None:
    doc = db.get(OfficialDocument, task.official_document_id) if task.official_document_id else None
    task.status = VectorSyncStatus.processing
    task.attempts = (task.attempts or 0) + 1
    db.flush()
    try:
        if doc is None:
            task.error_message = "Document supprimé avant le traitement : rien à indexer."
            report.skipped += 1
        elif task.action == VectorSyncAction.delete:
            vector_store.remove_chunks(db, doc.id)
            report.removed += 1
            doc.indexed_hash = None
            doc.indexed_at = _now()
        elif task.content_hash and task.content_hash != doc.content_hash:
            # SA-50 : une version plus récente est arrivée, une autre tâche la traitera
            task.error_message = "Remplacée par une version plus récente du document."
            report.skipped += 1
        elif not doc.is_published or doc.deleted_at is not None:
            task.error_message = "Document dépublié : indexation annulée."
            report.skipped += 1
        else:
            embedder = get_embedder()
            texts = chunk_text(doc.content, title=doc.title)
            if not texts:
                raise ValueError("Document sans texte exploitable : extraction à refaire.")
            vectors = embedder.embed_documents(texts)
            n = vector_store.replace_chunks(db, doc, texts, vectors, embedder.name, doc.content_hash)
            doc.indexed_hash = doc.content_hash
            doc.indexed_at = _now()
            task.chunk_count = n
            task.vector_dimensions = int(vectors.shape[1])
            task.embedding_model = embedder.name
            report.indexed += 1
            report.chunks += n
        task.status = VectorSyncStatus.completed
        task.processed_at = _now()
        report.processed += 1
        db.commit()
    except (EmbeddingError, ValueError, Exception) as exc:  # SA-50 : l'erreur est tracée, jamais silencieuse
        db.rollback()
        task = db.get(VectorSyncTask, task.id)
        task.status = VectorSyncStatus.failed
        task.attempts = max(task.attempts or 0, 1)
        task.error_message = f"{type(exc).__name__}: {exc}"[:1000]
        task.processed_at = _now()
        db.commit()
        report.failed += 1
        report.errors.append(f"{doc.slug if doc else task.official_document_id}: {exc}")
        logger.error(f"Indexation échouée ({doc.slug if doc else '?'}) : {exc}")


def process_pending(db: Session, limit: Optional[int] = None) -> SyncReport:
    report = SyncReport()
    tasks = db.scalars(select(VectorSyncTask).where(VectorSyncTask.status == VectorSyncStatus.pending,
                                                    VectorSyncTask.official_document_id.is_not(None))
                       .order_by(VectorSyncTask.created_at).limit(limit)).all()
    for task in tasks:
        _process(db, task, report)
    return report


def retry_failed(db: Session) -> int:
    """Relance les tâches en échec qui n'ont pas atteint le nombre maximal de tentatives."""
    tasks = db.scalars(select(VectorSyncTask).where(
        VectorSyncTask.status == VectorSyncStatus.failed, VectorSyncTask.official_document_id.is_not(None),
        VectorSyncTask.attempts < settings.vector_sync_max_attempts)).all()
    for t in tasks:
        t.status = VectorSyncStatus.pending
    db.commit()
    return len(tasks)


_SYNC_LOCK_ID = 74210001  # verrou consultatif PostgreSQL : une seule synchronisation à la fois (plusieurs workers)


def run_sync(db: Session, retry: bool = True) -> SyncReport:
    """Détection des changements + traitement de la file + journal de synchronisation. Si une autre instance de
    l'API synchronise déjà (plusieurs workers au démarrage), celle-ci n'en lance pas une seconde : le verrou
    consultatif est tenu sur une connexion dédiée pendant tout le traitement."""
    bind = db.get_bind()
    if bind.dialect.name != "postgresql":
        return _run_sync(db, retry)
    from sqlalchemy import text
    with bind.connect() as lock_conn:
        if not lock_conn.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": _SYNC_LOCK_ID}).scalar():
            logger.info("Synchronisation déjà en cours dans un autre processus : ignorée.")
            return SyncReport()
        try:
            return _run_sync(db, retry)
        finally:
            lock_conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": _SYNC_LOCK_ID})
            lock_conn.commit()


def _run_sync(db: Session, retry: bool = True) -> SyncReport:
    log = SyncLog(entity_type="rag_embeddings", status=SyncStatus.in_progress)
    db.add(log)
    db.commit()
    if retry:
        retry_failed(db)
    changes = detect_changes(db)
    for doc, action in changes:
        enqueue(db, doc, action)
    db.commit()
    report = process_pending(db)
    report.detected = len(changes)
    log = db.get(SyncLog, log.id)
    log.status = SyncStatus.failed if report.failed and not report.indexed and not report.removed else SyncStatus.success
    log.records_synced = report.indexed + report.removed
    log.error_message = "; ".join(report.errors)[:2000] or None
    log.completed_at = _now()
    db.commit()
    if report.indexed or report.removed:
        notify_corpus_changed()
    return report


def run_sync_in_new_session() -> None:
    """Pour les tâches d'arrière-plan (la session de la requête est fermée)."""
    from .database import SessionLocal
    with SessionLocal() as db:
        run_sync(db)


def status(db: Session) -> Dict[str, Any]:
    by_status = dict(db.execute(select(VectorSyncTask.status, func.count())
                                .where(VectorSyncTask.official_document_id.is_not(None))
                                .group_by(VectorSyncTask.status)).all())
    docs = db.scalars(select(OfficialDocument)).all()
    embedder = get_embedder()
    return {
        "embedding_model": embedder.name,
        "documents": len(docs),
        "published": sum(1 for d in docs if d.is_published and d.deleted_at is None),
        "indexed": sum(1 for d in docs if d.indexed_hash and d.indexed_hash == d.content_hash),
        "chunks": db.scalar(select(func.count()).select_from(DocumentChunk)) or 0,
        "pending_changes": [{"slug": d.slug, "action": a.value} for d, a in detect_changes(db)],
        "tasks": {getattr(k, "value", str(k)): v for k, v in by_status.items()},
    }


def bootstrap(db: Session) -> None:
    """Démarrage : import du corpus historique si besoin, puis indexation des changements."""
    try:
        try:
            seed_from_json(db)
        except Exception as exc:  # autre worker en train d'importer le même corpus (identifiants uniques)
            db.rollback()
            logger.info(f"Import du corpus déjà fait par un autre processus : {type(exc).__name__}")
        if settings.vector_sync_on_startup:
            report = run_sync(db)
            if report.processed:
                logger.info(f"Base vectorielle à jour : {report.as_dict()}")
        # Index HNSW (cosinus, pgvector) des extraits du modèle d'embeddings configuré
        row = db.execute(select(DocumentChunk.embedding_model, DocumentChunk.dimensions)
                         .where(DocumentChunk.embedding_model == get_embedder().name).limit(1)).first()
        if row:
            vector_store.ensure_index(db, row[0], row[1])
            db.commit()
    except Exception as exc:  # le démarrage de l'API ne doit pas dépendre de l'index
        db.rollback()
        logger.error(f"Initialisation des documents officiels / de l'index impossible : {exc}")
