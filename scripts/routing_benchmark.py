"""Mesure du choix de l'outil par l'agent (routage, app/agent_graph.py) sur data/eval_dev_routing.json.

    python -X utf8 scripts/routing_benchmark.py --json reports/routage/x.json

Appel du routeur de l'agent (agent_graph.call_router), puis même validation Python que le graphe (outil autorisé, confiance minimale), outils par défaut selon le mode.
Jeu de développement : réglage autorisé (indépendant des 39 questions d'évaluation finale).
"""
from __future__ import annotations

import argparse
import collections
import json
import logging
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
os.chdir(ROOT)
logging.disable(logging.WARNING)

from app import agent_config, agent_graph, llm_nlu as nlu  # noqa: E402
from app import understanding as und  # noqa: E402  (préchargement du modèle)
from rag_pipeline_benchmark import load_corpus  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    from app.config import settings
    settings.nlu_engine = "qwen"
    corpus = load_corpus()
    idx = nlu.CorpusIndex(corpus)
    from app import services_llm
    services_llm._CORPUS_CACHE, services_llm._NLU_INDEX = corpus, idx
    und.call_qwen(und.build_messages("bonjour", [], idx))  # modèle chargé avant la mesure
    with open("data/eval_dev_routing.json", encoding="utf-8") as f:
        cases = json.load(f)["cases"]
    rows, lat = [], []
    for c in cases:
        cfg = agent_config.allowed_tools(None, c["mode"])
        allowed = [t for t in agent_graph.ROUTER_TOOLS if t in cfg]
        t0 = time.perf_counter()
        decision = None
        msgs = agent_graph.build_router_messages(c["q"], cfg, c["mode"], None, None, None)
        try:
            decision = agent_graph.call_router(msgs, allowed)
        except agent_graph.RouterUnavailable:
            decision = None
        lat.append((time.perf_counter() - t0) * 1000)
        if decision is None:
            tool, by, proposed, conf = None, "secours", None, None
        else:
            (tool, by), proposed, conf = agent_graph.guard_decision(decision, cfg), decision.tool, decision.confidence
            # même routage que le graphe : human_handoff (ou outil à validation obligatoire) → validation humaine
        ok = tool == c["tool"] or tool in (c.get("acceptable") or [])
        action = None
        if c.get("action") and tool == c["tool"] and c["mode"] == "etudiant":
            from app import agent_actions
            params, _ = agent_actions.extract_params(c["q"], tool)
            action = params.action
        rows.append({"id": c["id"], "mode": c["mode"], "lang": c["lang"], "q": c["q"], "expected": c["tool"],
                     "tool": tool, "proposed": proposed, "confidence": conf, "by": by, "ok": ok,
                     "ms": round(lat[-1]), "action": action,
                     "action_ok": (action in c["action"]) if action else None})
    per_tool = collections.defaultdict(lambda: [0, 0])
    per_lang = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        per_tool[r["expected"]][0] += r["ok"]
        per_tool[r["expected"]][1] += 1
        per_lang[r["lang"]][0] += r["ok"]
        per_lang[r["lang"]][1] += 1
    acted = [r for r in rows if r["action_ok"] is not None]
    s = sorted(lat)
    res = {"cases": len(rows),
           "exactitude": f"{sum(r['ok'] for r in rows)}/{len(rows)}",
           "par_outil": {k: f"{a}/{b}" for k, (a, b) in sorted(per_tool.items())},
           "par_langue": {k: f"{a}/{b}" for k, (a, b) in sorted(per_lang.items())},
           "vers_humain_a_tort": sum(r["tool"] == "human_handoff" and r["expected"] != "human_handoff" for r in rows),
           "secours": sum(r["by"] == "secours" for r in rows),
           "actions_etudiant": f"{sum(r['action_ok'] for r in acted)}/{len(acted)}",
           "latence_p50_ms": round(statistics.median(s)), "latence_p95_ms": round(s[int(0.95 * (len(s) - 1))]),
           "rows": rows}
    for k in ("cases", "exactitude", "par_outil", "par_langue", "vers_humain_a_tort", "secours", "actions_etudiant",
              "latence_p50_ms", "latence_p95_ms"):
        print(f"{k:20s} {res[k]}")
    for r in rows:
        if r["action_ok"] is False:
            print(f"  [{r['id']}] action {r['action']} attendue {next(c['action'] for c in cases if c['id'] == r['id'])}")
        if not r["ok"]:
            print(f"  [{r['id']}] {r['mode']} {r['q']} → {r['tool']} (proposé {r['proposed']}, "
                  f"{r['confidence']}, {r['by']}) attendu {r['expected']}")
    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
