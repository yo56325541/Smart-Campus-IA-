
from pathlib import Path
from typing import Any

import chromadb

from app.config import settings


# Stockage persistant des vecteurs sur le disque.
VECTOR_STORE_PATH = Path("data/chroma").resolve()
VECTOR_STORE_PATH.mkdir(parents=True, exist_ok=True)

client = chromadb.PersistentClient(path=str(VECTOR_STORE_PATH))


class VectorStore:
    """Gestion du stockage et de la recherche des embeddings."""

    def __init__(self):
        self.collection = client.get_or_create_collection(
            name="smartcampus_documents",
            metadata={"description": "SmartCampus AI document embeddings"},
        )

    def add_chunks(
        self,
        document_id: str,
        chunks: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict[str, Any]] | None = None,
    ) -> None:
        if not chunks:
            return

        if len(chunks) != len(embeddings):
            raise ValueError("Le nombre de chunks et d'embeddings doit correspondre.")

        if metadatas is not None and len(chunks) != len(metadatas):
            raise ValueError("Le nombre de métadonnées doit correspondre aux chunks.")

        for vector in embeddings:
            if len(vector) != settings.embedding_dimensions:
                raise ValueError(
                    f"Dimension invalide: attendu {settings.embedding_dimensions}, "
                    f"reçu {len(vector)}."
                )

        ids = [f"{document_id}_{index}" for index in range(len(chunks))]

        chunk_metadatas = []
        for index in range(len(chunks)):
            metadata = dict(metadatas[index]) if metadatas else {}
            metadata["document_id"] = document_id
            metadata["chunk_index"] = index
            chunk_metadatas.append(metadata)

        self.collection.upsert(
            ids=ids,
            documents=chunks,
            embeddings=embeddings,
            metadatas=chunk_metadatas,
        )

    def delete_document(self, document_id: str) -> None:
        self.collection.delete(
            where={"document_id": document_id}
        )

    def search(
        self,
        query_embedding: list[float],
        limit: int = 5,
        where: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if len(query_embedding) != settings.embedding_dimensions:
            raise ValueError(
                f"Dimension invalide: attendu {settings.embedding_dimensions}, "
                f"reçu {len(query_embedding)}."
            )

        return self.collection.query(
            query_embeddings=[query_embedding],
            n_results=limit,
            where=where,
        )

    def count(self) -> int:
        return self.collection.count()


vector_store = VectorStore()
