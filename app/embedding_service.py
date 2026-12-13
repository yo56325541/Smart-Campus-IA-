
from typing import List

import httpx

from app.config import settings


class EmbeddingService:
    """Service de génération des embeddings via Ollama."""

    def __init__(self):
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.embedding_model
        self.dimensions = settings.embedding_dimensions
        self.timeout = settings.embedding_timeout_seconds

    def _build_headers(self) -> dict:
        headers = {"Content-Type": "application/json"}

        if settings.ollama_api_key:
            headers["Authorization"] = f"Bearer {settings.ollama_api_key}"

        return headers

    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []

        if any(not isinstance(text, str) or not text.strip() for text in texts):
            raise ValueError("Les textes à encoder ne doivent pas être vides.")

        payload = {
            "model": self.model,
            "input": texts,
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/api/embed",
                    json=payload,
                    headers=self._build_headers(),
                )
                response.raise_for_status()
                data = response.json()

        except httpx.HTTPError as exc:
            raise RuntimeError(
                f"Erreur lors de la génération des embeddings via Ollama: {exc}"
            ) from exc

        embeddings = data.get("embeddings")

        if not isinstance(embeddings, list) or len(embeddings) != len(texts):
            raise RuntimeError("Réponse Ollama invalide: nombre d'embeddings incorrect.")

        for index, vector in enumerate(embeddings):
            if not isinstance(vector, list) or len(vector) != self.dimensions:
                raise RuntimeError(
                    f"Dimension invalide pour le texte {index}: "
                    f"attendu {self.dimensions}, reçu "
                    f"{len(vector) if isinstance(vector, list) else 'invalide'}."
                )

        return embeddings


embedding_service = EmbeddingService()
