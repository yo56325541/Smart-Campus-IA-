"""Évaluation de la recherche sémantique (SA-45 / SA-46 / SA-56).

Compare des méthodes d'embeddings sur data/eval_embeddings.json (questions en français, Arabizi et arabe tunisien,
avec la ou les fiches attendues). Les vecteurs sont recalculés EN MÉMOIRE à partir des mêmes extraits que l'index :
l'index de la base n'est jamais modifié.

Mesures (niveau document, score = meilleur extrait) : hit@1, hit@3, MRR et temps d'encodage.

Usage :
    python scripts/embedding_eval.py                      # méthodes disponibles
    python scripts/embedding_eval.py --methods local      # une seule méthode
    python scripts/embedding_eval.py --json reports/embeddings_eval.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Callable, Dict, List, Sequence

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import embeddings  # noqa: E402
from app.services_llm import get_rag_corpus  # noqa: E402

EVAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "eval_embeddings.json")


def corpus_chunks() -> tuple[List[str], List[str]]:
    texts, owners = [], []
    for d in get_rag_corpus():
        title = d.get("formation") or d["document_id"].replace("-", " ")
        for ch in embeddings.chunk_text(d.get("content", ""), title=str(title)):
            texts.append(ch)
            owners.append(d["document_id"])
    return texts, owners


def rankings(embed_docs: Callable[[Sequence[str]], np.ndarray],
             embed_queries: Callable[[Sequence[str]], np.ndarray], cases: List[dict]) -> tuple:
    """Classement des fiches pour chaque question (score d'une fiche = meilleur de ses extraits)."""
    texts, owners = corpus_chunks()
    t0 = time.perf_counter()
    dvec = embed_docs(texts)
    t_docs = time.perf_counter() - t0
    t0 = time.perf_counter()
    qvec = embed_queries([c["q"] for c in cases])
    t_q = (time.perf_counter() - t0) / max(len(cases), 1)
    slugs = sorted(set(owners))
    idx = {s: i for i, s in enumerate(slugs)}
    out = []
    for q in qvec:
        scores = dvec @ q
        best = np.full(len(slugs), -1e9)
        for s, o in zip(scores, owners):
            best[idx[o]] = max(best[idx[o]], s)
        out.append([slugs[i] for i in np.argsort(-best)])
    return out, t_docs, t_q, len(texts)


def fuse(rank_lists: List[List[List[str]]], k: int = 60) -> List[List[str]]:
    """Fusion par rangs réciproques (RRF) de plusieurs classements."""
    fused = []
    for per_query in zip(*rank_lists):
        score: Dict[str, float] = {}
        for ranking in per_query:
            for r, slug in enumerate(ranking, 1):
                score[slug] = score.get(slug, 0.0) + 1.0 / (k + r)
        fused.append(sorted(score, key=lambda s: -score[s]))
    return fused


def score(name: str, ranks_per_query: List[List[str]], cases: List[dict], t_docs: float = 0.0,
          t_q: float = 0.0, n_chunks: int = 0) -> Dict:
    hit1 = hit3 = mrr = 0.0
    misses = []
    for c, ranking in zip(cases, ranks_per_query):
        ranks = [ranking.index(e) + 1 for e in c["expected"] if e in ranking]
        r = min(ranks) if ranks else 999
        hit1 += r == 1
        hit3 += r <= 3
        mrr += 1.0 / r if r < 999 else 0
        if r > 3:
            misses.append({"q": c["q"], "rang": r, "top3": ranking[:3]})
    n = len(cases)
    return {"methode": name, "hit@1": round(hit1 / n, 3), "hit@3": round(hit3 / n, 3), "mrr": round(mrr / n, 3),
            "encodage_corpus_s": round(t_docs, 2), "encodage_question_ms": round(t_q * 1000, 1),
            "extraits": n_chunks, "questions": n, "echecs_top3": misses}


def methods(selected: List[str]) -> Dict[str, tuple]:
    out = {}
    if "local" in selected:
        e = embeddings.LocalEmbedder()
        out[e.name] = (e.embed_documents, e.embed_queries)
    if "ollama" in selected:
        o = embeddings.OllamaEmbedder()
        out[o.name] = (o.embed_documents, o.embed_queries)
    if "hybrid" in selected:
        h = embeddings.HybridEmbedder()
        out[h.name] = (h.embed_documents, h.embed_queries)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--methods", default="local,ollama,hybrid")
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    cases = json.load(open(EVAL, encoding="utf-8"))
    results, all_ranks = [], {}
    for name, (docs_fn, q_fn) in methods(args.methods.split(",")).items():
        try:
            ranks, t_docs, t_q, n_chunks = rankings(docs_fn, q_fn, cases)
            all_ranks[name] = ranks
            results.append(score(name, ranks, cases, t_docs, t_q, n_chunks))
        except Exception as exc:  # modèle absent, Ollama arrêté…
            results.append({"methode": name, "erreur": str(exc)})
    simple = [r for n, r in all_ranks.items() if not n.startswith("hybrid-")]
    if len(simple) >= 2:
        results.append(score("fusion RRF (comparaison)", fuse(simple), cases))
    for r in results:
        if "erreur" in r:
            print(f"{r['methode']:<32} ERREUR : {r['erreur']}")
            continue
        print(f"{r['methode']:<32} hit@1={r['hit@1']:.3f}  hit@3={r['hit@3']:.3f}  MRR={r['mrr']:.3f}  "
              f"corpus={r['encodage_corpus_s']}s  question={r['encodage_question_ms']}ms")
        for m in r["echecs_top3"]:
            print(f"    ✗ rang {m['rang']:>3}  {m['q']}  →  {m['top3']}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
