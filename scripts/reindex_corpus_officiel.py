"""Charge un corpus JSON dans PostgreSQL (official_documents) puis réindexe pgvector, avec le modèle d'embeddings
et la méthode de découpage actuels (app/doc_sync.py : chunk_text + embedder dense configuré).

- fiche existante (même slug) : contenu et métadonnées mis à jour ; l'empreinte change, la fiche est réindexée ;
- nouvelle fiche : créée, publiée, indexée ;
- fiche en base absente du JSON : jamais supprimée ; avec --unpublish-missing elle est seulement dépubliée
  (retour arrière vers un corpus plus petit), ses extraits sont alors retirés de l'index.

Sauvegarde préalable obligatoire (pg_dump) : voir backups/corpus_avant_reextraction_20261212/.
Retour arrière : python scripts/reindex_corpus_officiel.py --corpus backups/corpus_avant_reextraction_20261212/
corpus_rag_iit_isb.json --unpublish-missing   (ou pg_restore du dump).

Usage : python -X utf8 scripts/reindex_corpus_officiel.py [--corpus data/corpus_rag_iit_isb.json] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from sqlalchemy import func, select  # noqa: E402

from app import doc_sync, vector_store  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.embeddings import get_embedder  # noqa: E402
from app.models import DocumentChunk, OfficialDocument  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default=os.path.join(ROOT, "data", "corpus_rag_iit_isb.json"))
    ap.add_argument("--unpublish-missing", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    items = json.load(open(args.corpus, encoding="utf-8"))
    created, updated, same, unpublished = [], [], [], []
    with SessionLocal() as db:
        by_slug = {d.slug: d for d in db.scalars(select(OfficialDocument)).all()}
        pos = (db.scalar(select(func.max(OfficialDocument.position))) or 0) + 1
        for it in items:
            extra = {k: v for k, v in it.items() if k not in doc_sync._BASE_KEYS} or None
            doc = by_slug.get(it["document_id"])
            if doc is None:
                doc = OfficialDocument(slug=it["document_id"], position=pos, is_published=True,
                                       title=str((extra or {}).get("formation") or
                                                 doc_sync._title_from_slug(it["document_id"])))
                pos += 1
                db.add(doc)
                created.append(it["document_id"])
            doc.institution = it.get("etablissement", "")
            doc.doc_type = it.get("type", "")
            doc.extra = extra
            doc.source_url = it.get("source_url", "")
            doc.collected_at = str(it.get("date_collecte", ""))
            doc.verification_status = it.get("statut_verification", "non_verifie")
            doc.extraction_status = it.get("statut_extraction", "")
            doc.content = it.get("content", "")
            if doc.deleted_at is None and it["document_id"] in by_slug and not doc.is_published:
                doc.is_published = True  # retour arrière d'une dépublication
            new_hash = doc_sync.doc_hash(doc)
            if it["document_id"] in by_slug:
                (same if new_hash == doc.content_hash else updated).append(it["document_id"])
            doc.content_hash = new_hash
        if args.unpublish_missing:
            keep = {it["document_id"] for it in items}
            for slug, doc in by_slug.items():
                if slug not in keep and doc.is_published and doc.deleted_at is None and "-demo-" not in slug:
                    doc.is_published = False
                    doc.content_hash = doc_sync.doc_hash(doc)
                    unpublished.append(slug)
        print(f"créées {len(created)} {created}\nmodifiées {len(updated)}\ninchangées {len(same)}\n"
              f"dépubliées {len(unpublished)} {unpublished}")
        if args.dry_run:
            db.rollback()
            return
        db.commit()
        report = doc_sync.run_sync(db)
        print("synchronisation :", report.as_dict())
        model = get_embedder().name
        row = db.execute(select(DocumentChunk.embedding_model, DocumentChunk.dimensions)
                         .where(DocumentChunk.embedding_model == model).limit(1)).first()
        if row:
            vector_store.ensure_index(db, row[0], row[1])
            db.commit()
        print("état :", {k: v for k, v in doc_sync.status(db).items() if k != "pending_changes"},
              "| changements en attente :", len(doc_sync.status(db)["pending_changes"]))


if __name__ == "__main__":
    main()
