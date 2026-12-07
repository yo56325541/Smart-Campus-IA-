"""Base vectorielle (SA-46) : extraits des documents officiels et leurs embeddings, stockés dans PostgreSQL
(table document_chunks), recherche par similarité cosinus. La matrice des vecteurs est gardée en mémoire et
reconstruite après chaque écriture (quelques centaines d'extraits : recherche en moins d'une milliseconde)."""
from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass
from typing import List, Optional, Sequence

import numpy as np
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .embeddings import EmbeddingError, LocalEmbedder, get_embedder
from .models import DocumentChunk, OfficialDocument

_lock = threading.Lock()
_cache: dict = {"version": -1, "model": None, "matrix": None, "rows": []}
_version = 0


def invalidate() -> None:
    global _version
    with _lock:
        _version += 1


def replace_chunks(db: Session, doc: OfficialDocument, texts: Sequence[str], vectors: np.ndarray,
                   model: str, content_hash: str) -> int:
    """Remplace les extraits d'un document pour CE modèle d'embeddings (idempotent). Les extraits d'un autre modèle
    sont conservés : l'index local reste disponible en secours pendant et après un changement de modèle."""
    db.execute(delete(DocumentChunk).where(DocumentChunk.official_document_id == doc.id,
                                           DocumentChunk.embedding_model == model))
    for i, (text, vec) in enumerate(zip(texts, vectors)):
        db.add(DocumentChunk(official_document_id=doc.id, chunk_index=i, text=text,
                             embedding=[round(float(x), 6) for x in vec], embedding_model=model,
                             dimensions=int(vectors.shape[1]), content_hash=content_hash))
    invalidate()
    return len(texts)


def remove_chunks(db: Session, doc_id: uuid.UUID) -> int:
    n = db.execute(delete(DocumentChunk).where(DocumentChunk.official_document_id == doc_id)).rowcount or 0
    invalidate()
    return n


@dataclass
class Hit:
    slug: str
    institution: str
    chunk_index: int
    text: str
    score: float
    verification_status: str
    source_url: str


def _load(db: Session, model: str):
    with _lock:
        if _cache["version"] == _version and _cache["model"] == model and _cache["matrix"] is not None:
            return _cache["matrix"], _cache["rows"]
    rows = db.execute(
        select(DocumentChunk.embedding, DocumentChunk.chunk_index, DocumentChunk.text, OfficialDocument.slug,
               OfficialDocument.institution, OfficialDocument.verification_status, OfficialDocument.source_url)
        .join(OfficialDocument, OfficialDocument.id == DocumentChunk.official_document_id)
        .where(OfficialDocument.is_published.is_(True), OfficialDocument.deleted_at.is_(None),
               DocumentChunk.embedding_model == model,
               # jamais d'extrait d'une ancienne version du document (index de secours d'un autre modèle)
               DocumentChunk.content_hash == OfficialDocument.content_hash)
        .order_by(OfficialDocument.position, DocumentChunk.chunk_index)
    ).all()
    matrix = np.asarray([r[0] for r in rows], dtype=np.float32) if rows else np.zeros((0, 1), dtype=np.float32)
    meta = [r[1:] for r in rows]
    with _lock:
        _cache.update(version=_version, model=model, matrix=matrix, rows=meta)
    return matrix, meta


def search(db: Session, query: str, k: int = 5, institution: Optional[str] = None,
           min_score: float = 0.0) -> List[Hit]:
    if not (query or "").strip():
        return []
    embedder = get_embedder()
    matrix, meta = _load(db, embedder.name)
    q = None
    if meta:
        try:
            q = embedder.embed_queries([query])[0]
        except EmbeddingError:
            q = None  # Ollama indisponible : repli ci-dessous
    if q is None and not isinstance(embedder, LocalEmbedder):
        # Index du modèle configuré pas encore construit, ou service d'embeddings indisponible : l'index local
        # existant reste utilisable (il n'est remplacé qu'une fois la nouvelle indexation réussie)
        embedder = LocalEmbedder()
        matrix, meta = _load(db, embedder.name)
        q = embedder.embed_queries([query])[0] if meta else None
    if q is None or matrix.shape[1] != q.shape[0]:
        return []
    scores = matrix @ q
    order = np.argsort(-scores)
    hits: List[Hit] = []
    for i in order:
        chunk_index, text, slug, inst, verif, url = meta[i]
        if institution and inst.upper() != institution.upper():
            continue
        if scores[i] < min_score:
            break
        hits.append(Hit(slug, inst, chunk_index, text, round(float(scores[i]), 4), verif, url))
        if len(hits) >= k:
            break
    return hits


def search_documents(db: Session, query: str, k: int = 3, min_score: float = 0.2) -> List[str]:
    """Identifiants des documents les plus proches (un document une seule fois)."""
    seen: List[str] = []
    for h in search(db, query, k=k * 4, min_score=min_score):
        if h.slug not in seen:
            seen.append(h.slug)
        if len(seen) >= k:
            break
    return seen
