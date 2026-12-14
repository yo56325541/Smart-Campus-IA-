"""Mesure de la compréhension (intention, langue, formations, parcours, établissement) et de la recherche
(hit@1, hit@3, MRR), avec la latence, pour le système à règles (« rules ») et le pipeline piloté par Qwen (« qwen »).

    python -X utf8 scripts/understanding_benchmark.py --system rules --dataset dev
    python -X utf8 scripts/understanding_benchmark.py --system qwen  --dataset dev --json reports/x.json

--dataset dev  : data/eval_dev_understanding.json (réglage autorisé)
--dataset test : data/eval_comprehension_heldout.json (test indépendant : bilan final uniquement)
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import statistics
import sys
import time
from typing import Any, Callable, Dict, List

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
os.chdir(ROOT)
logging.disable(logging.WARNING)

from app import llm_nlu as nlu  # noqa: E402
from app import rag_pipeline as rp  # noqa: E402
from app import smalltalk  # noqa: E402
from rag_pipeline_benchmark import load_corpus  # noqa: E402

DATASETS = {"dev": "data/eval_dev_understanding.json", "nlu2": "data/eval_dev_nlu_v2.json",
            "cible": "data/eval_dev_cible.json",
            "test": "data/eval_comprehension_heldout.json"}


def load(name: str) -> List[Dict[str, Any]]:
    with open(DATASETS[name], encoding="utf-8") as f:
        cases = json.load(f)["cases"]
    if name == "test":  # jeu de test : mêmes champs, intention déduite des étiquettes existantes
        for c in cases:
            c.setdefault("intent", "politesse" if c.get("smalltalk") else "imprecis" if c.get("clarify")
                         else "hors_offre" if c.get("out_of_scope") else (c.get("intents") or [None])[0])
    return cases


def rules_system(idx: nlu.CorpusIndex, sem: Any) -> Callable:
    """Système actuel : règles (+ LLM d'appoint en mode auto), intentions ramenées au même vocabulaire."""
    def run(q: str, history: List[Dict[str, str]]) -> Dict[str, Any]:
        if smalltalk.reply(q) is not None:
            return {"intent": "politesse", "lang": nlu.detect_language(q), "programmes": [], "completed": [],
                    "inst": None, "docs": []}
        r = rp.run_pipeline(q, history, index=idx, semantic_search=sem)
        a = r.analysis
        if r.route == "clarify":
            intent = "imprecis"
        elif r.route == "catalogue":
            intent = "catalogue"
        elif r.route == "out_of_scope":
            intent = "hors_offre"
        elif a.completed and (a.wanted or a.anchors):
            intent = "parcours"
        elif rp._COMPARE.search(nlu.normalize(q)) and len(a.anchors) >= 2:
            intent = "comparaison"
        elif a.intents:
            intent = {"modules": "contenu"}.get(a.intents[0], a.intents[0])
        else:
            intent = "contenu" if a.anchors else "orientation"
        return {"intent": intent, "lang": a.language, "programmes": list(a.anchors),
                "completed": list(a.completed), "inst": a.institution or a.history_institution,
                "docs": [d["document_id"] for d in r.docs]}
    return run


def qwen_system(idx: nlu.CorpusIndex, sem: Any) -> Callable:
    def run(q: str, history: List[Dict[str, str]]) -> Dict[str, Any]:
        r = rp.run_pipeline(q, history, index=idx, semantic_search=sem)
        u = r.understanding
        return {"intent": u.intent if u else None, "lang": u.language if u else None,
                "programmes": list(u.targets) if u else [], "completed": list(u.completed) if u else [],
                "inst": u.institution if u else None, "docs": [d["document_id"] for d in r.docs],
                "source": u.source if u else None, "nlu_ms": u.ms if u else None,
                "json_ok": getattr(u, "json_ok", None) if u else None}
    return run


def evaluate(cases: List[Dict[str, Any]], fn: Callable) -> Dict[str, Any]:
    rows, lat = [], []
    for c in cases:
        t0 = time.perf_counter()
        out = fn(c["q"], c.get("history") or [])
        lat.append((time.perf_counter() - t0) * 1000)
        exp = list(c.get("expected") or [])
        docs = out["docs"]
        rank = next((i + 1 for i, d in enumerate(docs) if d in exp), None) if exp else None
        row = {"id": c["id"], "q": c["q"], "intent": out["intent"], "intent_ok": out["intent"] == c.get("intent"),
               "lang_ok": out["lang"] == c["lang"] if c.get("lang") else None,
               "prog_ok": set(c["programmes"]) <= set(out["programmes"]) if c.get("programmes") else None,
               "completed_ok": set(c["completed"]) <= set(out["completed"]) if c.get("completed") else None,
               "inst_ok": out["inst"] == c["inst"] if c.get("inst") else None,
               # Entités exactes : formations cibles, parcours fait et établissement, sans formation en trop
               "entity_ok": ((set(out["programmes"]) == set(c.get("programmes") or [])
                              or ("acceptable" in c and set(c.get("programmes") or []) <= set(out["programmes"])
                                  <= set(c["acceptable"])))
                             and set(out["completed"]) >= set(c.get("completed") or [])
                             and (not c.get("inst") or out["inst"] == c["inst"])),
               "nlu_ms": out.get("nlu_ms"), "json_ok": out.get("json_ok"),
               "rank": rank, "docs": docs[:3], "ms": round(lat[-1]), "source": out.get("source"),
               "programmes": out["programmes"], "completed": out["completed"]}
        rows.append(row)

    def rate(key: str) -> str:
        vals = [r[key] for r in rows if r[key] is not None]
        return f"{sum(vals)}/{len(vals)} ({100 * sum(vals) / max(len(vals), 1):.0f}%)"
    scored = [r for c, r in zip(cases, rows) if c.get("expected")]
    s = sorted(lat)
    return {
        "cases": len(rows),
        "intention": rate("intent_ok"), "langue": rate("lang_ok"), "formations": rate("prog_ok"),
        "parcours": rate("completed_ok"), "etablissement": rate("inst_ok"), "entites_exactes": rate("entity_ok"),
        "json_valide": rate("json_ok"),
        "secours_regles": f"{sum(r['source'] == 'rules' for r in rows)}/{len(rows)}",
        "nlu_p50_ms": round(statistics.median([r["nlu_ms"] for r in rows if r["nlu_ms"] is not None] or [0])),
        "nlu_p95_ms": round(sorted([r["nlu_ms"] for r in rows if r["nlu_ms"] is not None] or [0])[
            int(0.95 * (len([r for r in rows if r["nlu_ms"] is not None]) - 1))] if any(r["nlu_ms"] for r in rows) else 0),
        "hit@1": round(sum(r["rank"] == 1 for r in scored) / max(len(scored), 1), 3),
        "hit@3": round(sum(bool(r["rank"]) and r["rank"] <= 3 for r in scored) / max(len(scored), 1), 3),
        "MRR": round(sum(1 / r["rank"] for r in scored if r["rank"]) / max(len(scored), 1), 3),
        "latence_p50_ms": round(statistics.median(s)), "latence_p95_ms": round(s[int(0.95 * (len(s) - 1))]),
        "rows": rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", choices=["rules", "qwen"], required=True)
    ap.add_argument("--dataset", choices=list(DATASETS), default="dev")
    ap.add_argument("--json", default=None)
    ap.add_argument("--failures", action="store_true")
    args = ap.parse_args()
    from app.config import settings
    if args.system == "rules":
        settings.nlu_engine = "rules"
    else:
        settings.nlu_engine = "qwen"
    corpus = load_corpus()
    idx = nlu.CorpusIndex(corpus)
    from app import services_llm
    services_llm._CORPUS_CACHE, services_llm._NLU_INDEX = corpus, idx
    from app import rag_pipeline as _rp
    from app.database import SessionLocal
    sem = _rp.db_semantic_search(SessionLocal())  # recherche vectorielle dense pgvector (comme en production)
    if args.system == "qwen":  # modèle chargé avant la mesure (le chargement à froid est mesuré à part)
        from app import understanding
        understanding.call_qwen(understanding.build_messages("bonjour", [], idx))
    fn = (rules_system if args.system == "rules" else qwen_system)(idx, sem)
    res = evaluate(load(args.dataset), fn)
    res.update(system=args.system, dataset=args.dataset)
    for k in ("system", "dataset", "cases", "intention", "langue", "formations", "parcours", "etablissement",
              "entites_exactes", "json_valide", "secours_regles", "nlu_p50_ms", "nlu_p95_ms", "hit@1", "hit@3", "MRR", "latence_p50_ms", "latence_p95_ms"):
        print(f"{k:16s} {res[k]}")
    if args.failures:
        for r in res["rows"]:
            bad = [k for k in ("intent_ok", "lang_ok", "prog_ok", "completed_ok", "inst_ok", "entity_ok")
                   if r[k] is False]
            if bad or (r["rank"] or 1) > 1:
                print(f"  [{r['id']}] {r['q']} → intent={r['intent']} {bad} src={r['source']} "
                      f"rank={r['rank']} top={r['docs']}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
