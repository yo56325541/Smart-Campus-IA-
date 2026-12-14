"""Mesure avant / après d'une reconstruction du corpus, sur data/eval_dev_couverture.json (jeu de DÉVELOPPEMENT).

Même chemin que la production (services_llm : compréhension, recherche dense pgvector, génération Qwen, contrôles),
avec la base PostgreSQL courante : lancer une fois avant la réindexation et une fois après, configuration identique.

Mesures :
- recall@1 / recall@3 / recall@5 des documents (au moins une fiche attendue parmi les K premiers documents du contexte) ;
- rappel du contexte : la valeur attendue figure dans les extraits transmis au modèle (pertinence des extraits) ;
- précision des réponses : valeurs attendues présentes dans la réponse (« value ») ou absence signalée (« absent ») ;
- taux de réponses « non précisé » quand l'information est publiée ;
- montants absents des documents (inventés) ; latence (p50, max) et taille du contexte.

Usage : python -X utf8 scripts/corpus_coverage_benchmark.py --json reports/couverture_avant.json [--no-gen]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

ap = argparse.ArgumentParser()
ap.add_argument("--json", default=None)
ap.add_argument("--data", default=os.path.join(ROOT, "data", "eval_dev_couverture.json"))
ap.add_argument("--engine", default="qwen")
ap.add_argument("--no-gen", action="store_true", help="récupération seulement (sans appel au modèle de génération)")
ap.add_argument("--only", default=None)
args = ap.parse_args()
os.environ["NLU_ENGINE"] = args.engine

from app import llm_nlu as nlu  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.services_llm import _REFUSAL, llm_connector, nlu_index  # noqa: E402

# Même détecteur « information non indiquée » que scripts/facts_benchmark.py
NOT_STATED = re.compile(
    r"ne pr[ée]cise pas|n'est pas (?:indiqu|pr[ée]cis|mentionn)|ne (?:mentionne|donne|indique) pas|pas (?:indiqu|pr[ée]cis|mentionn)"
    r"|aucun (?:montant|chiffre|frais|information|document)|aucune (?:information|dur[ée]e|indication)|non (?:indiqu|indic|pr[ée]cis|disponible)"
    r"|je n'ai pas (?:d'|l')?information|(?:don't|do not) have (?:any |specific )?information"
    r"|ma fih(?:ech|a?ch)|ma fam(?:m)?ech|ma (?:famech|mawjoud)|mech mawjoud|ma tet?7adedech|ma mdhkour(?:ech)?"
    r"|غير (?:متوفر|مذكور|محدد)|ما (?:فماش|ثماش|تذكرش|مذكورش)|مش مذكور|موش مذكور|موش موجود|لا (?:يوجد|توجد)"
    r"|not (?:stated|specified|mentioned|indicated|available)|no (?:amount|information|duration)|does not (?:state|specify|mention)",
    re.I)

cases = json.load(open(args.data, encoding="utf-8"))["cases"]
if args.only:
    cases = [c for c in cases if c["id"] in set(args.only.split(","))]
idx = nlu_index()
corpus_amounts = set()
for d in idx.docs.values():
    corpus_amounts |= nlu.amounts_in(d.get("content", ""))


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("’", "'").replace(" ", " ")).lower()


def found(c, text: str) -> bool:
    t = norm(text)
    ok_all = all(norm(v) in t for v in c.get("all", []))
    ok_any = not c.get("any") or any(norm(v) in t for v in c["any"])
    return ok_all and ok_any


rows = []
for c in cases:
    t0 = time.perf_counter()
    with SessionLocal() as db:
        plan = llm_connector._direct_plan(c["q"], db, None, None, c.get("history") or [], True)
        docs = [d.get("document_id") for d in plan.docs]
        context = "\n".join(d.get("content", "") for d in plan.docs)
        resp = plan.clarification or ""
        if not plan.clarification and not args.no_gen:
            res = llm_connector.client.chat_completion(messages=plan.messages, max_tokens=plan.max_tokens,
                                                      num_ctx=plan.num_ctx)
            resp = llm_connector._finalize(c["q"], res.get("content", "").strip(), plan)
    dt = time.perf_counter() - t0
    resp = resp.split("\n---\n")[0]
    exp = set(c.get("expected") or [])
    rank = next((i + 1 for i, d in enumerate(docs) if d in exp), None)
    ctx_ok = found(c, context) if c["kind"] == "value" else None
    not_stated = bool(NOT_STATED.search(resp) or _REFUSAL.search(resp))
    invented = sorted(a for a in nlu.amounts_in(resp) if a not in corpus_amounts)
    if args.no_gen:
        ok = None
    elif c["kind"] == "value":
        ok = found(c, resp) and not invented
    else:
        ok = not_stated and not invented
    rows.append({"id": c["id"], "lang": c["lang"], "fact": c["fact"], "kind": c["kind"], "q": c["q"], "docs": docs,
                 "rank": rank, "context_ok": ctx_ok, "context_chars": len(context), "clarify": bool(plan.clarification),
                 "ok": ok, "not_stated": not_stated, "invented": invented, "s": round(dt, 1), "resp": resp})
    print(f"[{'OK ' if ok else '-- ' if ok is None else 'KO '}] {c['id']} rang={rank} ctx={ctx_ok} "
          f"non_précisé={not_stated} ({dt:.0f}s)", flush=True)

val = [r for r in rows if r["kind"] == "value"]
pct = lambda xs: round(sum(xs) / max(len(xs), 1), 3)  # noqa: E731
summary = {
    "n": len(rows),
    "recall@1": pct([r["rank"] == 1 for r in rows]),
    "recall@3": pct([r["rank"] is not None and r["rank"] <= 3 for r in rows]),
    "recall@5": pct([r["rank"] is not None and r["rank"] <= 5 for r in rows]),
    "context_recall": pct([r["context_ok"] for r in val]),
    "context_chars_mean": round(statistics.mean(r["context_chars"] for r in rows)),
    "clarifications": sum(r["clarify"] for r in rows),
}
if not args.no_gen:
    summary.update({
        "accuracy": f"{sum(bool(r['ok']) for r in rows)}/{len(rows)}",
        "accuracy_value": f"{sum(bool(r['ok']) for r in val)}/{len(val)}",
        "not_stated_rate_value": pct([r["not_stated"] for r in val]),
        "invented_amounts": sum(bool(r["invented"]) for r in rows),
        "latency_p50_s": round(statistics.median(r["s"] for r in rows), 1),
        "latency_max_s": round(max(r["s"] for r in rows), 1),
    })
print(json.dumps(summary, ensure_ascii=False, indent=1))
if args.json:
    json.dump({"summary": summary, "rows": rows}, open(args.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
