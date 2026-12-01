"""Découpage des textes et génération des embeddings (SA-45).

- Découpage par phrases en extraits de ~RAG_CHUNK_CHARS caractères, avec recouvrement (le titre du document est
  répété en tête de chaque extrait pour garder le contexte).
- Embeddings :
  * "local" (par défaut) : hachage signé de mots, bigrammes et trigrammes de caractères, normalisés comme la NLU
    (accents, Arabizi, graphie arabe), pondération sous-linéaire, vecteur L2-normé. Hors ligne, déterministe,
    aucun téléchargement ;
  * "ollama" : modèle d'embeddings servi par Ollama (/api/embed), ex. nomic-embed-text.
"""
from __future__ import annotations

import hashlib
import re
from typing import List, Sequence

import httpx
import numpy as np

from . import llm_nlu as nlu
from .config import settings


# ---------------------------------------------------------------------------
# Découpage
# ---------------------------------------------------------------------------
def chunk_text(text: str, title: str = "", max_chars: int | None = None, overlap: int | None = None) -> List[str]:
    max_chars = max_chars or settings.rag_chunk_chars
    overlap = settings.rag_chunk_overlap if overlap is None else overlap
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text:
        return []
    sentences = re.split(r"(?<=[.!?;])\s+(?=\S)", text)
    chunks: List[str] = []
    cur = ""
    for s in sentences:
        while len(s) > max_chars:  # phrase très longue : coupe sur un espace
            cut = s.rfind(" ", 0, max_chars)
            cut = cut if cut > max_chars // 2 else max_chars
            if cur:
                chunks.append(cur); cur = ""
            chunks.append(s[:cut].strip())
            s = s[cut:].strip()
        if cur and len(cur) + 1 + len(s) > max_chars:
            chunks.append(cur)
            tail = cur[-overlap:] if overlap else ""
            tail = tail[tail.find(" ") + 1:] if " " in tail else tail
            cur = f"{tail} {s}".strip() if tail else s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        chunks.append(cur)
    prefix = f"{title.strip()} — " if title and title.strip() else ""
    return [prefix + c for c in chunks if c]


# ---------------------------------------------------------------------------
# Embeddings
# ---------------------------------------------------------------------------
class EmbeddingError(RuntimeError):
    pass


_WEIGHTS = {"w": 2.0, "p": 1.2, "b": 1.0, "c": 0.15}


def _features(text: str) -> List[str]:
    """Mots, préfixes de 5 lettres (énergie / énergies / énergétique), bigrammes et 4-grammes de caractères
    (fautes de frappe, Arabizi) — ces derniers à faible poids pour ne pas rapprocher des mots sans rapport."""
    toks = [t for t in nlu.tokens(text) if t not in nlu.STOPWORDS and len(t) > 1]
    feats = [f"w:{t}" for t in toks]
    feats += [f"p:{t[:5]}" for t in toks if len(t) > 5]
    feats += [f"b:{a}_{b}" for a, b in zip(toks, toks[1:])]
    for t in toks:
        padded = f"#{t}#"
        feats += [f"c:{padded[i:i + 4]}" for i in range(len(padded) - 3)]
    return feats


class LocalEmbedder:
    def __init__(self, dims: int | None = None):
        self.dims = dims or settings.embedding_dimensions
        self.name = f"local-hashing-v2-{self.dims}"

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dims), dtype=np.float32)
        for row, text in enumerate(texts):
            counts: dict = {}
            for f in _features(text):
                counts[f] = counts.get(f, 0) + 1
            for f, c in counts.items():
                h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "little")
                weight = (1.0 + np.log(c)) * _WEIGHTS[f[0]]
                out[row, h % self.dims] += weight if (h >> 63) & 1 else -weight
            norm = np.linalg.norm(out[row])
            if norm:
                out[row] /= norm
        return out


class OllamaEmbedder:
    def __init__(self, model: str | None = None):
        self.model = model or settings.ollama_embed_model
        self.name = f"ollama:{self.model}"

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        try:
            r = httpx.post(f"{settings.ollama_base_url.rstrip('/')}/api/embed",
                           json={"model": self.model, "input": list(texts)}, timeout=120)
        except httpx.HTTPError as exc:
            raise EmbeddingError(f"Ollama injoignable pour les embeddings : {exc}") from exc
        if r.status_code != 200:
            raise EmbeddingError(f"Ollama /api/embed a répondu {r.status_code} : {r.text[:200]}")
        vecs = np.asarray(r.json().get("embeddings") or [], dtype=np.float32)
        if vecs.shape[0] != len(texts):
            raise EmbeddingError("Réponse d'embeddings incomplète.")
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        return vecs / np.where(norms == 0, 1, norms)


def get_embedder():
    backend = (settings.embedding_backend or "local").strip().lower()
    if backend == "ollama":
        return OllamaEmbedder()
    return LocalEmbedder()
