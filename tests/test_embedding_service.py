
import asyncio

from app.embedding_service import embedding_service


def test_generate_embeddings_french_and_arabic():
    texts = [
        "Bienvenue à SmartCampus AI",
        "مرحبا بكم في منصة SmartCampus AI",
    ]

    embeddings = asyncio.run(
        embedding_service.generate_embeddings(texts)
    )

    assert len(embeddings) == 2
    assert len(embeddings[0]) == 1024
    assert len(embeddings[1]) == 1024
    assert all(
        isinstance(value, (int, float))
        for vector in embeddings
        for value in vector
    )
