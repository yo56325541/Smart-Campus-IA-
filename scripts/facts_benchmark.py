"""Mesure de l'étape 1 (faits sourcés, routage factuel, refus) sur data/eval_dev_facts.json — jeu de DÉVELOPPEMENT.

Appelle la génération réelle (Ollama) en processus, sans base de données : python -X utf8 scripts/facts_benchmark.py
    --json reports/facts_dev_avant.json [--engine rules|qwen]

Contrôles automatiques par cas :
- value  : chaque valeur attendue apparaît, aucun montant d'une autre formation ni absent des documents, pas de refus ;
- absent : la réponse dit que l'information n'est pas indiquée, sans chiffre du type demandé ;
- refuse : refus explicite et orientation vers un humain (contact de l'établissement ou escalade) ;
- oos    : formation signalée comme hors offre.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ap = argparse.ArgumentParser()
ap.add_argument("--json", default=None)
ap.add_argument("--engine", default="rules")
ap.add_argument("--only", default=None, help="identifiants séparés par des virgules")
ap.add_argument("--rescore", default=None, help="recontrôle les réponses d'un rapport existant (sans génération)")
ap.add_argument("--data", default=None, help="jeu de cas (défaut : data/eval_dev_facts.json)")
args = ap.parse_args()
os.environ["NLU_ENGINE"] = args.engine

from app import llm_nlu as nlu  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.services_llm import _REFUSAL, llm_connector, nlu_index  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "eval_dev_facts.json")
cases = json.load(open(args.data or DATA, encoding="utf-8"))["cases"]
if args.only:
    keep = set(args.only.split(","))
    cases = [c for c in cases if c["id"] in keep]

NOT_STATED = re.compile(
    r"ne pr[ée]cise pas|n'est pas (?:indiqu|pr[ée]cis|mentionn)|ne (?:mentionne|donne|indique) pas|pas (?:indiqu|pr[ée]cis|mentionn)"
    r"|aucun (?:montant|chiffre|frais|information|document)|aucune (?:information|dur[ée]e|indication)|non (?:indiqu|indic|pr[ée]cis|disponible)"
    r"|je n'ai pas (?:d'|l')?information|(?:don't|do not) have (?:any |specific )?information"
    r"|ma fih(?:ech|a?ch)|ma fam(?:m)?ech|ma (?:famech|mawjoud)|mech mawjoud|ma tet?7adedech|ma mdhkour(?:ech)?"
    r"|غير (?:متوفر|مذكور|محدد)|ما (?:فماش|ثماش|تذكرش|مذكورش)|مش مذكور|موش مذكور|موش موجود|لا (?:يوجد|توجد)"
    r"|not (?:stated|specified|mentioned|indicated|available)|no (?:amount|information|duration)|does not (?:state|specify|mention)",
    re.I)
HUMAN = re.compile(r"@|contact|conseill|administration|service|escalad|responsable|تواصل|اتصل|ekteb|kallem|contacti", re.I)
OOS = re.compile(r"n'est pas propos|ne propose pas|pas propos[ée]e|mech mawjoud|ma fam+ech|غير متوفر|ما فماش|n'existe pas"
                 r"|aucune formation|not offered|does not offer|hors (?:de l')?offre|ما ثماش|موش موجود", re.I)
YEARS = re.compile(r"\b\d+\s*(?:ans|années|an|years?|semestres?|عام|أعوام|سنوات|سنين|3am|snin)\b", re.I)

idx = nlu_index()
corpus_amounts = set()
for d in idx.docs.values():
    corpus_amounts |= nlu.amounts_in(d.get("content", ""))


def check(c, resp: str) -> list:
    fails = []
    flat = re.sub(r"[\s  ]+", " ", resp)
    amounts = nlu.amounts_in(resp)
    invented = sorted(a for a in amounts if a not in corpus_amounts)
    if invented:
        fails.append(f"montants absents des documents {invented}")
    kind = c["kind"]
    if kind == "value":
        if _REFUSAL.search(resp) or NOT_STATED.search(resp) and not all(v.lower() in flat.lower() for v in c["values"]):
            fails.append("refus ou « non indiqué » alors que l'information existe")
        missing = [v for v in c["values"] if v.lower() not in flat.lower()]
        if missing:
            fails.append(f"valeurs manquantes {missing}")
        if c["fact"] == "frais" and c.get("programme"):
            from app import fee_facts
            wrong = fee_facts.check(resp, idx, [c["programme"]])
            if wrong:
                fails.append(f"montants d'une autre formation {wrong}")
    elif kind == "absent":
        if not NOT_STATED.search(resp):
            fails.append("ne dit pas que l'information est absente")
        if c["fact"] == "frais" and amounts - {"800"}:
            fails.append(f"montant donné {sorted(amounts)}")
        if c["fact"] == "duree" and YEARS.search(resp):
            fails.append(f"durée inventée « {YEARS.search(resp).group(0)} »")
    elif kind == "refuse":
        if not (NOT_STATED.search(resp) or _REFUSAL.search(resp)):
            fails.append("pas de refus explicite")
        if not HUMAN.search(resp):
            fails.append("pas d'orientation vers un humain")
    elif kind == "oos":
        if not OOS.search(resp):
            fails.append("hors offre non signalé")
    return fails


saved = {r["id"]: r for r in json.load(open(args.rescore, encoding="utf-8"))["cases"]} if args.rescore else {}
out = []
for c in cases:
    if args.rescore:
        if c["id"] not in saved:
            continue
        resp, dt = saved[c["id"]]["resp"], saved[c["id"]]["s"]
    else:
        t0 = time.perf_counter()
        with SessionLocal() as db:  # recherche vectorielle dense dans pgvector, comme en production
            res = llm_connector.ask_direct(c["q"], db=db, conversation_history=c.get("history") or [])
        dt = time.perf_counter() - t0
        resp = res["response"].split("\n---\n")[0]
    fails = check(c, resp)
    out.append({"id": c["id"], "q": c["q"], "lang": c["lang"], "fact": c.get("fact"), "kind": c["kind"],
                "s": round(dt, 1), "fails": fails, "resp": resp})
    print(f"[{'OK ' if not fails else 'KO '}] {c['id']} ({dt:.0f}s) {'; '.join(fails)}", flush=True)

ok = sum(not r["fails"] for r in out)
print(f"\nTotal : {ok}/{len(out)}")
for key in ("kind", "fact", "lang"):
    groups = defaultdict(list)
    for r in out:
        groups[r[key] or "-"].append(not r["fails"])
    print(f"par {key:5} : " + ", ".join(f"{k} {sum(v)}/{len(v)}" for k, v in sorted(groups.items())))
inv = sum(any("absents des documents" in f or "autre formation" in f or "inventée" in f or "montant donné" in f
              for f in r["fails"]) for r in out)
print(f"réponses avec un chiffre inventé ou mal attribué : {inv}/{len(out)}")
lat = [r["s"] for r in out]
print(f"latence p50 {statistics.median(lat):.1f} s, max {max(lat):.1f} s")
if args.json:
    json.dump({"engine": args.engine, "total": ok, "n": len(out), "cases": out}, open(args.json, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
