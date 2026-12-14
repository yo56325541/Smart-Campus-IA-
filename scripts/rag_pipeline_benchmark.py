"""Benchmark avant / après du pipeline RAG (compréhension + recherche + classement), sans génération.

Mesure le pipeline LangGraph (app/rag_pipeline.py) : compréhension, validation, query builder, recherche
vectorielle dense dans PostgreSQL (pgvector, lecture seule).

Jeu : data/eval_rag_pipeline.json (cas difficiles : parcours terminé / souhaité, suivi, paraphrases, fautes,
français / Arabizi / arabe tunisien) + les 44 questions de data/eval_embeddings.json.
Corpus : data/corpus_rag_iit_isb.json pour la compréhension ; extraits et embeddings lus dans pgvector (la base
n'est jamais modifiée).

Mesures : hit@1, hit@3, MRR, mauvaise fiche en 1re position (« not@1 »), demandes de précision correctes,
parcours terminé reconnu, latence (moyenne, p95) et nombre d'appels au LLM pour la compréhension.

Usage :
    python -X utf8 scripts/rag_pipeline_benchmark.py --json reports/rag_pipeline_benchmark.json
    python -X utf8 scripts/rag_pipeline_benchmark.py --nlu-llm off      # sans appel LLM (règles seules)
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app import embeddings, llm_nlu as nlu  # noqa: E402
from app import services_llm  # noqa: E402
from app.config import settings  # noqa: E402


def load_corpus() -> List[Dict[str, Any]]:
    with open(os.path.join(ROOT, "data", "corpus_rag_iit_isb.json"), encoding="utf-8") as f:
        return json.load(f)


def load_cases() -> List[Dict[str, Any]]:
    with open(os.path.join(ROOT, "data", "eval_rag_pipeline.json"), encoding="utf-8") as f:
        cases = json.load(f)["cases"]
    with open(os.path.join(ROOT, "data", "eval_embeddings.json"), encoding="utf-8") as f:
        for i, c in enumerate(json.load(f)):
            cases.append({"id": f"embed_{i:02d}", "q": c["q"], "expected": c["expected"]})
    return cases


def graph(idx: nlu.CorpusIndex, semantic: Any) -> Callable:
    from app import rag_pipeline

    def run(q: str, history: Optional[List[Dict[str, str]]]) -> Dict[str, Any]:
        r = rag_pipeline.run_pipeline(q, history or [], index=idx, semantic_search=semantic)
        return {"clarify": r.clarify, "docs": [d["document_id"] for d in r.docs],
                "completed": r.analysis.completed if r.analysis else [], "llm_calls": r.llm_calls,
                "route": r.route, "trace": r.trace}
    return run


def evaluate(name: str, fn: Callable, cases: List[Dict[str, Any]]) -> Dict[str, Any]:
    rows, lat = [], []
    for c in cases:
        t0 = time.perf_counter()
        out = fn(c["q"], c.get("history"))
        lat.append((time.perf_counter() - t0) * 1000)
        docs, exp = out["docs"], set(c.get("expected") or [])
        rank = next((i + 1 for i, d in enumerate(docs) if d in exp), None)
        rows.append({"id": c["id"], "q": c["q"], "docs": docs[:4], "rank": rank,
                     "hit1": bool(exp) and rank == 1, "hit3": bool(exp) and rank is not None and rank <= 3,
                     "rr": (1 / rank) if rank else 0.0,
                     "bad1": bool(docs) and docs[0] in set(c.get("not") or []),
                     "clarify_ok": out["clarify"] == bool(c.get("clarify")),
                     "completed_ok": set(c["completed"]) <= set(out["completed"]) if c.get("completed") else None,
                     "llm_calls": out["llm_calls"], "ms": round(lat[-1], 2),
                     **({"route": out["route"]} if "route" in out else {})})
    scored = [r for r in rows if set(next(c for c in cases if c["id"] == r["id"]).get("expected") or [])]
    hard = [r for r in scored if not r["id"].startswith("embed_")]
    comp = [r for r in rows if r["completed_ok"] is not None]
    m = lambda rs, k: round(sum(r[k] for r in rs) / max(len(rs), 1), 3)  # noqa: E731
    lat_sorted = sorted(lat)
    return {
        "pipeline": name, "cases": len(rows),
        "hit@1": m(scored, "hit1"), "hit@3": m(scored, "hit3"), "MRR": m(scored, "rr"),
        "hard_hit@1": m(hard, "hit1"), "hard_MRR": m(hard, "rr"),
        "wrong_first_doc": sum(r["bad1"] for r in rows),
        "clarify_accuracy": m(rows, "clarify_ok"),
        "completed_detected": f"{sum(r['completed_ok'] for r in comp)}/{len(comp)}",
        "llm_nlu_calls": sum(r["llm_calls"] for r in rows),
        "latency_ms_mean": round(statistics.mean(lat), 2),
        "latency_ms_p95": round(lat_sorted[int(0.95 * (len(lat_sorted) - 1))], 2),
        "rows": rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pipelines", nargs="+", default=["graph"], choices=["graph"])
    ap.add_argument("--nlu-llm", choices=["off", "auto", "always"], default=None,
                    help="mode de l'analyse LLM pour 'graph' (défaut : NLU_LLM_MODE)")
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    if args.nlu_llm:
        settings.nlu_llm_mode = args.nlu_llm

    corpus = load_corpus()
    services_llm._CORPUS_CACHE = corpus  # corpus fixe pour une comparaison reproductible
    idx = nlu.CorpusIndex(corpus)
    services_llm._NLU_INDEX = idx
    from app import rag_pipeline
    from app.database import SessionLocal
    db = SessionLocal()
    semantic = rag_pipeline.db_semantic_search(db)  # recherche vectorielle dense pgvector (comme en production)
    cases = load_cases()
    semantic("échauffement", 1)  # charge le modèle d'embeddings avant les mesures

    results = []
    for name in args.pipelines:
        fn = graph(idx, semantic)
        fn("échauffement", None)
        results.append(evaluate(name, fn, cases))

    from app.embeddings import get_embedder
    print(f"Embeddings : {get_embedder().name} (pgvector) — "
          f"{len(cases)} questions — NLU LLM : {getattr(settings, 'nlu_llm_mode', 'n/a')}\n")
    keys = ["hit@1", "hit@3", "MRR", "hard_hit@1", "hard_MRR", "wrong_first_doc", "clarify_accuracy",
            "completed_detected", "llm_nlu_calls", "latency_ms_mean", "latency_ms_p95"]
    print(f"{'mesure':<20}" + "".join(f"{r['pipeline']:>14}" for r in results))
    for k in keys:
        print(f"{k:<20}" + "".join(f"{str(r[k]):>14}" for r in results))
    if len(results) == 2:
        a, b = results
        changed = [(x, y) for x, y in zip(a["rows"], b["rows"]) if x["rank"] != y["rank"] or x["bad1"] != y["bad1"]]
        print(f"\nQuestions dont le classement change ({len(changed)}) :")
        for x, y in changed:
            print(f"  {x['id']:<32} rang {x['rank']} → {y['rank']}   1re fiche : {x['docs'][:1]} → {y['docs'][:1]}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"embedding_backend": settings.embedding_backend, "results": results}, f, ensure_ascii=False,
                      indent=1)
        print(f"\nRapport : {args.json}")


if __name__ == "__main__":
    main()
