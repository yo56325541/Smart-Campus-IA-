"""Base vectorielle (SA-46) : extraits des documents officiels et leurs embeddings denses, stockés dans PostgreSQL
avec l'extension pgvector (table document_chunks, colonne `vector`), recherche par similarité cosinus (opérateur
`<=>` de pgvector, index HNSW par modèle d'embeddings).

Recherche exclusivement dense : la question est transformée en embedding avec le même modèle que les extraits,
sans recherche lexicale ni combinaison de scores. Un filtre de métadonnées (établissement, documents autorisés)
peut restreindre les extraits comparés.
"""
from __future__ import annotations

import hashlib
import logging
import uuid
from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence

import numpy as np
from sqlalchemy import delete, text
from sqlalchemy.orm import Session

from .embeddings import EmbeddingError, get_embedder
from .models import DocumentChunk, OfficialDocument

logger = logging.getLogger(__name__)


def invalidate() -> None:
    """Conservé pour compatibilité : pgvector lit toujours l'état courant de la table (aucun cache en mémoire)."""


def ensure_index(db: Session, model: str, dimensions: int) -> None:
    """Index HNSW (distance cosinus) sur les extraits d'un modèle d'embeddings : la colonne `vector` n'a pas de
    dimension fixe, l'index en fixe une pour les lignes de ce modèle (index partiel)."""
    dim = int(dimensions)
    if dim <= 0 or dim > 2000:  # limite des index HNSW de pgvector pour le type vector
        return
    name = "ix_document_chunks_hnsw_" + hashlib.sha1(f"{model}:{dim}".encode()).hexdigest()[:10]
    literal = model.replace("'", "''")
    db.execute(text(f"CREATE INDEX IF NOT EXISTS {name} ON document_chunks USING hnsw "
                    f"((embedding::vector({dim})) vector_cosine_ops) "
                    f"WHERE embedding_model = '{literal}' AND dimensions = {dim}"))


def replace_chunks(db: Session, doc: OfficialDocument, texts: Sequence[str], vectors: np.ndarray,
                   model: str, content_hash: str) -> int:
    """Remplace les extraits d'un document pour CE modèle d'embeddings (idempotent)."""
    db.execute(delete(DocumentChunk).where(DocumentChunk.official_document_id == doc.id,
                                           DocumentChunk.embedding_model == model))
    for i, (chunk, vec) in enumerate(zip(texts, vectors)):
        db.add(DocumentChunk(official_document_id=doc.id, chunk_index=i, text=chunk,
                             embedding=[float(x) for x in vec], embedding_model=model,
                             dimensions=int(vectors.shape[1]), content_hash=content_hash))
    if len(texts):
        ensure_index(db, model, int(vectors.shape[1]))
    return len(texts)


def remove_chunks(db: Session, doc_id: uuid.UUID) -> int:
    return db.execute(delete(DocumentChunk).where(DocumentChunk.official_document_id == doc_id)).rowcount or 0


@dataclass
class Hit:
    slug: str
    institution: str
    chunk_index: int
    text: str
    score: float  # similarité cosinus (1 − distance cosinus de pgvector)
    verification_status: str
    source_url: str


def _literal(vec: np.ndarray) -> str:
    return "[" + ",".join(f"{float(x):.6f}" for x in vec) + "]"


def search(db: Session, query: str, k: int = 5, institution: Optional[str] = None,
           min_score: float = 0.0, slugs: Optional[Iterable[str]] = None,
           exclude_slugs: Optional[Iterable[str]] = None) -> List[Hit]:
    """Extraits les plus proches de la question (similarité cosinus, pgvector). `slugs` : filtre de métadonnées
    (seuls les extraits de ces documents sont comparés) ; `exclude_slugs` : documents retirés de l'agent par la
    configuration des sources (app/agent_config.py). [] si le service d'embeddings est indisponible."""
    if not (query or "").strip():
        return []
    embedder = get_embedder()
    try:
        q = embedder.embed_queries([query])[0]
    except EmbeddingError as exc:
        logger.warning(f"Embedding de la question impossible : {exc}")
        return []
    dim = int(q.shape[0])
    where = ["c.embedding_model = :model", f"c.dimensions = {dim}", "d.is_published", "d.deleted_at IS NULL",
             # jamais d'extrait d'une ancienne version du document
             "c.content_hash = d.content_hash"]
    params = {"q": _literal(q), "model": embedder.name, "k": int(k), "min_score": float(min_score)}
    if institution:
        where.append("upper(d.institution) = :inst")
        params["inst"] = institution.upper()
    if slugs is not None:
        allowed = list(dict.fromkeys(slugs))
        if not allowed:
            return []
        where.append("d.slug = ANY(:slugs)")
        params["slugs"] = allowed
    excluded = sorted({x for x in (exclude_slugs or []) if x})
    if excluded:
        where.append("NOT (lower(d.slug) = ANY(:excluded))")
        params["excluded"] = [x.lower() for x in excluded]
    distance = f"(c.embedding::vector({dim})) <=> CAST(:q AS vector({dim}))"
    rows = db.execute(text(
        f"SELECT d.slug, d.institution, c.chunk_index, c.text, d.verification_status, d.source_url, "
        f"1 - ({distance}) AS score "
        f"FROM document_chunks c JOIN official_documents d ON d.id = c.official_document_id "
        f"WHERE {' AND '.join(where)} AND 1 - ({distance}) >= :min_score "
        f"ORDER BY {distance} LIMIT :k"), params).all()
    return [Hit(r[0], r[1], r[2], r[3], round(float(r[6]), 4), r[4], r[5]) for r in rows]


def search_documents(db: Session, query: str, k: int = 3, min_score: Optional[float] = None) -> List[str]:
    """Identifiants des documents les plus proches (un document une seule fois). Seuil par défaut : 0,2 (modèle
    d'embeddings), celui de l'encodeur local de secours s'il en déclare un."""
    if min_score is None:
        min_score = getattr(get_embedder(), "min_relevance", 0.2)
    seen: List[str] = []
    from .agent_config import blocked_slugs
    for h in search(db, query, k=k * 4, min_score=min_score, exclude_slugs=blocked_slugs(db)):
        if h.slug not in seen:
            seen.append(h.slug)
        if len(seen) >= k:
            break
    return seen
