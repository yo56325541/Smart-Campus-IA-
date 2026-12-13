
import asyncio

from app.embedding_service import embedding_service
from app.vector_store import vector_store


def test_vector_store_add_search_delete():
    document_id = "test-vector-store-001"
    text = "SmartCampus AI aide les étudiants à choisir leur parcours."

    # Nettoyer un éventuel ancien test
    vector_store.delete_document(document_id)

    # Générer l'embedding avec Ollama
    embeddings = asyncio.run(
        embedding_service.generate_embeddings([text])
    )

    # Ajouter le chunk dans ChromaDB
    vector_store.add_chunks(
        document_id=document_id,
        chunks=[text],
        embeddings=embeddings,
        metadatas=[{"category": "test"}],
    )

    assert vector_store.count() >= 1

    # Rechercher le document
    results = vector_store.search(
        query_embedding=embeddings[0],
        limit=1,
    )

    assert results["ids"][0][0] == f"{document_id}_0"
    assert results["documents"][0][0] == text

    # Supprimer le document de test
    vector_store.delete_document(document_id)

    assert vector_store.collection.get(
        where={"document_id": document_id}
    )["ids"] == []
