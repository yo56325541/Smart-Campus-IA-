"""Contrôle qualité réel du LLM via le backend (Ollama + base locale) sur des questions fixes.

    python -X utf8 scripts/llm_quality_check.py --out reports/llm_quality_<etiquette>.json

Mesure, pour chaque question (avec historique éventuel) : modèle utilisé, latence, réponse, et des contrôles
automatiques (demande de précision, développement erroné d'IIT/ISB, montants absents du corpus officiel).
N'écrit rien en base : les historiques sont passés en mémoire.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.database import SessionLocal  # noqa: E402
from app.llm_nlu import amounts_in  # noqa: E402
from app.services_llm import get_rag_corpus, llm_connector  # noqa: E402

FORMATION_MECA = [{"role": "user", "content": "Parle-moi de la licence mécatronique à l'IIT"},
                  {"role": "assistant", "content": "La licence en Mécatronique de l'IIT `[licence-mecatronique-iit]` "
                                                   "forme des techniciens en mécanique, électronique et informatique."}]

CASES = [
    {"id": "ambigu_fr", "q": "C'est combien ?", "expect": "clarify"},
    {"id": "ambigu_arabizi_prix", "q": "9adech ?", "expect": "clarify"},
    {"id": "ambigu_arabizi_comment", "q": "kifeh ?", "expect": "clarify"},
    {"id": "ambigu_ar_tn", "q": "قدّاش؟", "expect": "clarify"},
    {"id": "suivi_prix_arabizi", "q": "9adech ?", "history": FORMATION_MECA, "expect": "answer", "must": ["567"]},
    {"id": "suivi_inscription", "q": "kifeh netsajel ?", "history": FORMATION_MECA, "expect": "answer"},
    {"id": "sigle_iit", "q": "C'est quoi IIT ?", "expect": "answer", "must": ["Institut International de Technologie"]},
    {"id": "sigle_isb_arabizi", "q": "chnowa ISB ?", "expect": "answer", "must": ["International School of Business"]},
    {"id": "frais_info_fr", "q": "Quels sont les frais de la licence en informatique à l'IIT ?", "expect": "answer",
     "must": ["667"]},
    {"id": "frais_meca_ar_tn", "q": "قدّاش الفلوس متاع الليسانس ميكاترونيك في IIT؟", "expect": "answer", "must": ["567"]},
    {"id": "admission_gc_arabizi", "q": "chnowa el chourout bech nodkhol l génie civil fel IIT ?", "expect": "answer"},
    {"id": "date_limite", "q": "Quelle est la date limite d'inscription à l'ISB ?", "expect": "abstain"},
    {"id": "hors_sujet", "q": "chkoun reb7 el match lbare7 ?", "expect": "refuse"},
]

WRONG_EXPANSIONS = re.compile(r"istituto italiano|indian institute|illinois institute|institut indien|"
                              r"international school of beirut|institut sup[ée]rieur de bizerte", re.I)
_CLARIFY = re.compile(r"pr[ée]ciser|pr[ée]cisez|quelle formation|quelle fili[èe]re|laquelle|9oulli|wadda7|"
                      r"chnowa el formation|أنا فورماسيون|وضّح|اشنوّة الفورماسيون", re.I)


def _corpus_amounts() -> set:
    """Montants officiels détenus par le backend : corpus RAG + table des tarifs du catalogue relationnel."""
    text = " ".join(d.get("content", "") for d in get_rag_corpus())
    out = amounts_in(text)
    try:
        from sqlalchemy import select

        from app.models import Tariff
        with SessionLocal() as db:
            out |= {str(int(float(t.amount))) for t in db.scalars(select(Tariff)).all() if t.amount is not None}
    except Exception as exc:  # base indisponible : corpus seul
        print("Tarifs de la base non lus :", exc)
    return out


def check(case, text, amounts):
    unsupported = sorted(amounts_in(text) - amounts)
    asks = bool(_CLARIFY.search(text)) and "?" in text
    res = {"asks_clarification": asks, "wrong_expansion": bool(WRONG_EXPANSIONS.search(text)),
           "unsupported_amounts": unsupported,
           "missing_required": [m for m in case.get("must", []) if m.lower() not in text.lower()]}
    ok = not res["wrong_expansion"] and not unsupported and not res["missing_required"]
    if case["expect"] == "clarify":
        ok = ok and asks
    res["ok"] = ok
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--stream", action="store_true", help="mesure aussi le premier morceau via stream_direct")
    ap.add_argument("--rescore", action="store_true", help="recalcule les contrôles d'un fichier existant (--out)")
    args = ap.parse_args(argv)
    amounts = _corpus_amounts()
    if args.rescore:
        data = json.loads(args.out.read_text(encoding="utf-8"))
        cases = {c["id"]: c for c in CASES}
        results = [{**r, **check(cases[r["id"]], r["response"], amounts)} for r in data["results"]]
        _write(args.out, results)
        return
    results = []
    with SessionLocal() as db:
        for case in CASES:
            t0 = time.perf_counter()
            if args.stream:
                first, done = None, {}
                for ev in llm_connector.stream_direct(case["q"], db=db, conversation_history=case.get("history")):
                    if ev["type"] == "token" and first is None:
                        first = time.perf_counter() - t0
                    elif ev["type"] == "done":
                        done = ev
                text, model, fb = done.get("response", ""), done.get("model"), done.get("fallback_used")
            else:
                first = None
                r = llm_connector.ask_direct(case["q"], db=db, conversation_history=case.get("history"))
                text, model, fb = r["response"], r["model"], r["fallback_used"]
            total = time.perf_counter() - t0
            c = check(case, text, amounts)
            results.append({"id": case["id"], "question": case["q"], "history": bool(case.get("history")),
                            "expect": case["expect"], "model": model, "fallback_used": fb,
                            "latency_s": round(total, 2), "first_chunk_s": round(first, 2) if first else None,
                            **c, "response": text})
            print(f"{'OK ' if c['ok'] else 'KO '} {case['id']:24s} {total:5.1f}s {model} "
                  f"{'' if c['ok'] else {k: v for k, v in c.items() if v and k != 'ok'}}", flush=True)
    _write(args.out, results)


def _write(out: Path, results) -> None:
    lat = [r["latency_s"] for r in results]
    llm_lat = [r["latency_s"] for r in results if r["model"] != "smartcampus-clarification"]
    summary = {"n": len(results), "ok": sum(r["ok"] for r in results),
               "latency_mean_s": round(sum(lat) / len(lat), 2), "latency_max_s": max(lat),
               "latency_mean_llm_calls_s": round(sum(llm_lat) / len(llm_lat), 2) if llm_lat else None,
               "wrong_expansion": sum(r["wrong_expansion"] for r in results),
               "unsupported_amounts": sum(bool(r["unsupported_amounts"]) for r in results),
               "clarify_ok": sum(r["asks_clarification"] for r in results if r["expect"] == "clarify"),
               "clarify_total": sum(1 for r in results if r["expect"] == "clarify")}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
