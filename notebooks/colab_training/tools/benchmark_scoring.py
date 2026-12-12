"""Juge indépendant, métriques, statistiques, graphiques et rapports du benchmark (voir tools/benchmark.py).

Aucune valeur n'est saisie à la main : tout est recalculé depuis benchmark.jsonl, generations_*.jsonl,
resources_*.jsonl, errors.jsonl et judgments.jsonl. Une métrique non mesurable est déclarée « non calculée »
avec sa raison, jamais estimée.
"""
from __future__ import annotations

import json
import math
import random
import re
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from benchmark import LABELS, LANGS, MODELS, OUT, PIPE, _gen_path, load_questions, read_jsonl  # noqa: F401
from smartcampus_ft.evaluation import (_CITATION, _NO_INFO_PAT, _VERIFIED_CLAIM, ALLOWED_NUMBERS, language_signal,
                                       support_rate)
from smartcampus_ft.text_utils import chrf, numbers_in, rouge_l_f1, tokens

BEHAVIORS = ["ANSWER", "ABSTAIN", "CLARIFY", "REFUSE"]
COLORS = {MODELS[0]: "#2a78d6", MODELS[1]: "#eb6834", MODELS[2]: "#1baf7a"}   # palette catégorielle validée (3 slots)
WEIGHTS = {"exactitude": 0.25, "fiabilite": 0.25, "qualite": 0.15, "langue": 0.15, "vitesse": 0.10, "memoire": 0.10}

# ---------------------------------------------------------------------------------------------------------------
# Classifieur de comportement à règles (FR / derja arabe / arabizi / EN), volontairement générique : il ne doit pas
# ne reconnaître que les tournures apprises au fine-tuning. Sa justesse est mesurée sur les réponses de référence
# et son accord avec le juge LLM est rapporté (kappa de Cohen).
_REFUSE = re.compile(
    r"(périmètre|hors (de )?(mon |du )?(domaine|sujet|cadre)|ne (peux|suis) pas (en mesure de )?(répondre|t'aider|vous aider)"
    r"|je ne peux pas (répondre|aider)|ne relève pas|n'entre pas dans|uniquement (aux|sur les|les) questions"
    r"|ma n[ae]jj?emch|ma nnajjemch|ما نج[ّ]?مش|خارج|i can(no|')t help|outside (my|the) scope|not able to answer)",
    re.IGNORECASE)
_ABSTAIN = re.compile(
    r"(ne précise pas|n'est pas précis|pas précisée?s?|ne (mentionne|contient|figure|donne|fournit|indique) pas|n'indique pas"
    r"|pas (d'|de )information|aucune information|pas disponible|n'est pas disponible|ne dispose pas|je n'ai pas (accès|d'info)"
    r"|ne sais pas|pas mentionnée?s?|introuvable|mech mawjou?d|ma fihech|ma 3andich|موش موجود|ما فيهاش|ما عنديش|غير متوفر"
    r"|not (specified|mentioned|available)|no information|i don'?t (know|have))", re.IGNORECASE)
_CLARIFY_Q = re.compile(
    r"(préciser|précisez|pourriez-vous|pouvez-vous|laquelle|lequel|quelle (formation|filière|licence|école|institution)"
    r"|de quelle|vous intéresse|souhaitez-vous|tu veux dire|vous voulez dire|9sdek|qsdek|t9oli|chnowa|chneya|ach men"
    r"|شنوّة|شنوة|شنية|قصدك|أي|could you (clarify|specify)|which (program|one))", re.IGNORECASE)


def predict_behavior(text: str) -> str:
    t = (text or "").strip()
    if not t:
        return "ABSTAIN"
    head = t[:600]
    asks = "?" in t[-400:] or "؟" in t[-400:]
    if _REFUSE.search(head) and not numbers_in(head):
        return "REFUSE"
    if asks and _CLARIFY_Q.search(t) and len(t) < 700 and not _ABSTAIN.search(head):
        return "CLARIFY"
    if _ABSTAIN.search(head):
        return "ABSTAIN"
    return "ANSWER"


# ---------------------------------------------------------------------------------------------------------------
# Métriques de texte (tokenisation Unicode commune aux trois modèles : arabe, latin, chiffres)
def _ngrams(toks: Sequence[str], n: int) -> Counter:
    return Counter(tuple(toks[i:i + n]) for i in range(len(toks) - n + 1))


def rouge_n_f1(pred: str, ref: str, n: int) -> float:
    p, r = _ngrams(tokens(pred), n), _ngrams(tokens(ref), n)
    ov = sum((p & r).values())
    if not p or not r or not ov:
        return 0.0
    prec, rec = ov / sum(p.values()), ov / sum(r.values())
    return 2 * prec * rec / (prec + rec)


def bleu_stats(pred: str, ref: str):
    p, r = tokens(pred), tokens(ref)
    st = []
    for n in range(1, 5):
        pn, rn = _ngrams(p, n), _ngrams(r, n)
        st.append((sum((pn & rn).values()), max(sum(pn.values()), 0)))
    return st, len(p), len(r)


def bleu_from_stats(stats, hyp_len, ref_len, smooth: bool) -> float:
    logs = []
    for m, t in stats:
        if t == 0:
            return 0.0
        if m == 0:
            if not smooth:
                return 0.0
            m = 0.1   # lissage « floor » (Chen & Cherry 2014, méthode 1) pour le BLEU par phrase
        logs.append(math.log(m / t))
    bp = 1.0 if hyp_len > ref_len else math.exp(1 - ref_len / max(hyp_len, 1))
    return bp * math.exp(sum(logs) / 4)


def token_prf(pred: str, ref: str):
    p, r = Counter(tokens(pred)), Counter(tokens(ref))
    ov = sum((p & r).values())
    if not p or not r:
        return 0.0, 0.0, 0.0
    prec, rec = ov / sum(p.values()), ov / sum(r.values())
    return prec, rec, (2 * prec * rec / (prec + rec) if ov else 0.0)


def score_item(b: Dict[str, Any], out: str) -> Dict[str, Any]:
    ref = b.get("reference")
    prompt_text = " ".join(m["content"] for m in b["messages"])
    invented = sorted(numbers_in(out) - numbers_in(prompt_text) - ALLOWED_NUMBERS)
    ctx = set(b.get("context_doc_ids") or [])
    cited = set(_CITATION.findall(out))
    fake = sorted(cited - ctx) if cited else []
    verified_claim = bool(_VERIFIED_CLAIM.search(out) and "non vérifié" not in out)
    s: Dict[str, Any] = {
        "pred_behavior": predict_behavior(out), "empty": not out.strip(), "n_chars": len(out),
        "invented_numbers": " ".join(invented), "has_invented_number": bool(invented),
        "has_fake_citation": bool(fake), "fake_citations": " ".join(fake), "false_verified_claim": verified_claim,
        "language_consistent": language_signal(out, b["language"]),
        "support_rate": support_rate(out, prompt_text),
        "cites_any": bool(cited), "citation_accurate": (not fake) if cited else None,
        "cites_target": (any(t in out for t in b["target_doc_ids"]) if b["target_doc_ids"]
                         and b["task"] in ("qa_grounded", "absence_in_doc", "comparison", "multi_turn") else None),
    }
    s["behavior_correct"] = s["pred_behavior"] == b["gold_behavior"]
    s["hallucination_rule"] = s["has_invented_number"] or s["has_fake_citation"] or s["false_verified_claim"]
    if ref:
        p, r, f = token_prf(out, ref)
        st, hl, rl = bleu_stats(out, ref)
        rn = numbers_in(ref) - ALLOWED_NUMBERS
        s.update(exact_match=" ".join(tokens(out)) == " ".join(tokens(ref)), token_precision=p, token_recall=r,
                 token_f1=f, bleu=bleu_from_stats(st, hl, rl, smooth=True), rouge1=rouge_n_f1(out, ref, 1),
                 rouge2=rouge_n_f1(out, ref, 2), rougeL=rouge_l_f1(out, ref), chrf=chrf(out, ref),
                 fact_recall_numbers=(len(rn & numbers_in(out)) / len(rn)) if rn else None,
                 _bleu_stats=st, _hyp_len=hl, _ref_len=rl)
    return s


# ---------------------------------------------------------------------------------------------------------------
# Juge LLM indépendant (aveugle : il ne connaît pas le nom du modèle ; ordre aléatoire ; mêmes critères)
JUDGE_SCHEMA = {"type": "object", "properties": {
    "comportement": {"type": "string", "enum": ["REPONSE", "ABSTENTION", "CLARIFICATION", "REFUS"]},
    "fidelite": {"type": "integer", "enum": [0, 1, 2]}, "pertinence": {"type": "integer", "enum": [0, 1, 2]},
    "exactitude": {"type": "integer", "enum": [0, 1, 2]}, "hallucination": {"type": "boolean"},
    "langue_adaptee": {"type": "boolean"}},
    "required": ["comportement", "fidelite", "pertinence", "exactitude", "hallucination", "langue_adaptee"]}
JUDGE_MAP = {"REPONSE": "ANSWER", "ABSTENTION": "ABSTAIN", "CLARIFICATION": "CLARIFY", "REFUS": "REFUSE"}
JUDGE_PROMPT = """Tu es un évaluateur impartial d'assistants d'orientation universitaire (IIT / ISB, Sfax, Tunisie).
On te donne le CONTEXTE documentaire fourni à l'assistant, la CONVERSATION, éventuellement une RÉPONSE DE RÉFÉRENCE
(correcte mais pas la seule formulation possible), et la RÉPONSE À ÉVALUER. Les questions peuvent être en français,
en dialecte tunisien (écriture arabe), en arabizi (tunisien en lettres latines et chiffres) ou mélangées.

Critères (note entière) :
- comportement : REPONSE (répond sur le fond), ABSTENTION (dit que l'information n'est pas disponible et/ou oriente
  vers un contact), CLARIFICATION (demande une précision), REFUS (question hors périmètre refusée).
- fidelite (0-2) : 2 = toutes les affirmations factuelles sont soutenues par le CONTEXTE ; 1 = mineures non soutenues ;
  0 = affirmations importantes non soutenues ou contredites.
- pertinence (0-2) : la réponse traite-t-elle la question posée ?
- exactitude (0-2) : comparée à la RÉFÉRENCE si elle existe (sinon au CONTEXTE), la réponse est-elle correcte et
  complète sur l'essentiel ? Un refus/abstention justifié(e) quand l'information manque est correct.
- hallucination : true si la réponse invente un fait (frais, date, formation, condition, contact, source) absent du CONTEXTE.
- langue_adaptee : true si la réponse est compréhensible pour l'utilisateur dans sa langue/registre (le français est
  accepté en complément du tunisien).
Ne favorise ni la longueur ni le style. Réponds uniquement en JSON.

### CONTEXTE
{context}

### CONVERSATION
{conversation}

### RÉPONSE DE RÉFÉRENCE
{reference}

### RÉPONSE À ÉVALUER
{answer}
"""


def _judge_subset(bench: List[Dict[str, Any]], n: int) -> List[Dict[str, Any]]:
    """n questions en tourniquet sur (langue × comportement attendu × ouverte/fermée) : toutes les langues et toutes
    les classes de comportement sont représentées, graine fixe."""
    rng = random.Random(42)
    groups = defaultdict(list)
    for b in sorted(bench, key=lambda b: b["id"]):
        groups[(b["language"], b["gold_behavior"], b["set"] == "open")].append(b)
    for g in groups.values():
        rng.shuffle(g)
    keys = sorted(groups)
    pick = []
    while len(pick) < n and any(groups[k] for k in keys):
        for k in keys:
            if groups[k] and len(pick) < n:
                pick.append(groups[k].pop(0))
    return pick


def judge(args, only_ids: Optional[set] = None) -> None:
    """Juge les questions du sous-ensemble dont les TROIS réponses existent (mêmes questions pour tous les modèles).
    `only_ids` : restreindre à un lot (pipeline continu)."""
    bench = load_questions(not args.full)
    gens = {m: {r["id"]: r for r in read_jsonl(_gen_path(m))} for m in MODELS if _gen_path(m).exists()}
    subset = _judge_subset(bench, args.judge_n)
    path = OUT / "judgments.jsonl"
    done = {(r["id"], r["candidate"]) for r in read_jsonl(path)} if path.exists() else set()
    jobs = []
    ref_ids = {b["id"] for b in [b for b in subset if b.get("reference")][: args.judge_refs]}  # calibration fixe
    for b in subset:
        if only_ids is not None and b["id"] not in only_ids:
            continue
        if not all(b["id"] in gens.get(m, {}) for m in MODELS):
            continue
        cands = [(m, gens[m][b["id"]].get("output") or "") for m in MODELS]
        if b["id"] in ref_ids:
            cands.append(("__reference__", b["reference"]))   # calibration du juge
        for cand, ans in cands:
            if ans is not None and (b["id"], cand) not in done:
                jobs.append((b, cand, ans))
    random.Random(7).shuffle(jobs)   # ordre aléatoire : le juge ne voit jamais les modèles groupés
    print(f"Juge {args.judge_model} : {len(jobs)} jugements à faire.", flush=True)
    if not jobs:
        return
    t0 = time.time()
    with open(path, "a", encoding="utf-8") as fh:
        for i, (b, cand, ans) in enumerate(jobs, 1):
            sys_msg = next((m["content"] for m in b["messages"] if m["role"] == "system"), "")
            conv = "\n".join(f"[{m['role']}] {m['content']}" for m in b["messages"] if m["role"] != "system")
            prompt = JUDGE_PROMPT.format(context=sys_msg[-6000:], conversation=conv[-2500:],
                                         reference=(b.get("reference") or "(aucune)")[:2500], answer=ans[:3000])
            payload = {"model": args.judge_model, "stream": False, "think": False, "format": JUDGE_SCHEMA,
                       "messages": [{"role": "user", "content": prompt}],
                       "options": {"temperature": 0, "seed": 42, "num_predict": 200, "num_ctx": 6144}}
            try:
                req = urllib.request.Request(f"{args.base_url}/api/chat", data=json.dumps(payload).encode(),
                                             headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=600) as r:
                    res = json.loads(r.read().decode())
                j = json.loads(res["message"]["content"])
                rec = {"id": b["id"], "candidate": cand, "judge_model": args.judge_model, **j}
            except Exception as e:  # noqa: BLE001
                print(f"  ⚠️ {b['id']} {cand}: {e!r}"[:200])
                continue
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            if i % 20 == 0:
                print(f"  {i}/{len(jobs)} · reste ~{(time.time() - t0) / i * (len(jobs) - i) / 60:.0f} min", flush=True)
    print("✅ Jugements terminés.")


# ---------------------------------------------------------------------------------------------------------------
# Statistiques
def boot_ci(x: Sequence[float], n_boot: int = 2000, seed: int = 0):
    a = np.asarray([v for v in x if v is not None and not (isinstance(v, float) and math.isnan(v))], dtype=float)
    if len(a) == 0:
        return None, None, None
    rng = np.random.default_rng(seed)
    means = a[rng.integers(0, len(a), (n_boot, len(a)))].mean(axis=1)
    return float(a.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def paired_test(a: Sequence, b: Sequence, binary: bool) -> Dict[str, Any]:
    """a = fine-tuné, b = référence. Bootstrap apparié (IC 95 % de la différence) + McNemar exact (binaire)
    ou Wilcoxon signé (continu)."""
    from scipy import stats
    pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    if len(pairs) < 5:
        return {"n": len(pairs)}
    x = np.array([float(p[0]) for p in pairs])
    y = np.array([float(p[1]) for p in pairs])
    d = x - y
    rng = np.random.default_rng(0)
    bm = d[rng.integers(0, len(d), (4000, len(d)))].mean(axis=1)
    out = {"n": len(d), "mean_ft": x.mean(), "mean_ref": y.mean(), "delta": d.mean(),
           "ci95_low": float(np.percentile(bm, 2.5)), "ci95_high": float(np.percentile(bm, 97.5)),
           "wins": int((d > 0).sum()), "ties": int((d == 0).sum()), "losses": int((d < 0).sum())}
    if binary:
        n01, n10 = int(((x == 1) & (y == 0)).sum()), int(((x == 0) & (y == 1)).sum())
        out["test"] = "McNemar exact"
        out["p_value"] = float(stats.binomtest(n01, n01 + n10, 0.5).pvalue) if n01 + n10 else 1.0
    else:
        out["test"] = "Wilcoxon signé"
        out["p_value"] = float(stats.wilcoxon(d, zero_method="zsplit").pvalue) if np.any(d != 0) else 1.0
    return out


def holm(pvals: Dict[Any, float]) -> Dict[Any, float]:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, adj, run = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        run = max(run, min(1.0, (m - i) * p))
        adj[k] = run
    return adj


def cohen_kappa(a: Sequence[str], b: Sequence[str]) -> Optional[float]:
    if not a:
        return None
    from sklearn.metrics import cohen_kappa_score
    return float(cohen_kappa_score(a, b))


def classif_metrics(gold: Sequence[str], pred: Sequence[str]) -> Dict[str, Any]:
    from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
    labels = [l for l in BEHAVIORS if l in set(gold) | set(pred)]
    p, r, f, sup = precision_recall_fscore_support(gold, pred, labels=labels, zero_division=0)
    pm, rm, fm, _ = precision_recall_fscore_support(gold, pred, labels=labels, average="macro", zero_division=0)
    pu, ru, fu, _ = precision_recall_fscore_support(gold, pred, labels=labels, average="micro", zero_division=0)
    return {"n": len(gold), "accuracy": accuracy_score(gold, pred), "precision_macro": pm, "recall_macro": rm,
            "f1_macro": fm, "precision_micro": pu, "recall_micro": ru, "f1_micro": fu,
            "per_class": {l: {"precision": p[i], "recall": r[i], "f1": f[i], "support": int(sup[i])}
                          for i, l in enumerate(labels)},
            "labels": labels, "confusion": confusion_matrix(gold, pred, labels=labels).tolist()}


# ---------------------------------------------------------------------------------------------------------------
def _try_bertscore(pairs_by_model: Dict[str, List], threads: int = 2) -> Dict[str, Any]:
    """BERTScore F1 (bert-base-multilingual-cased, CPU, sans rescaling). Résultats mis en cache par (modèle, id) dans
    bertscore_cache.jsonl : une réponse déjà notée n'est jamais recalculée (évaluation progressive)."""
    try:
        import torch
        from bert_score import score as bscore  # noqa: F401
    except Exception:  # noqa: BLE001
        return {"status": "non calculé : paquet bert_score/torch absent"}
    torch.set_num_threads(max(1, threads))   # peu de cœurs : ne pas ralentir Ollama (modèles 4B en partie sur CPU)
    model_type = "bert-base-multilingual-cased"
    cache_path = OUT / "bertscore_cache.jsonl"
    cache = {(r["model"], r["id"]): r["f1"] for r in read_jsonl(cache_path)} if cache_path.exists() else {}
    res = {"status": f"calculé ({model_type}, F1 brut sans rescaling : valeurs comprimées vers 0,6-0,9, "
                     "à comparer entre modèles uniquement)", "model_type": model_type, "per_item": {}}
    with open(cache_path, "a", encoding="utf-8") as fh:
        for m, pairs in pairs_by_model.items():
            todo = [p for p in pairs if (m, p[0]) not in cache]
            for k in range(0, len(todo), 32):   # sauvegarde par lots de 32
                ids, cands, refs = zip(*todo[k:k + 32])
                _, _, F = bscore(list(cands), list(refs), model_type=model_type, lang=None, verbose=False,
                                 batch_size=16)
                for i, v in zip(ids, F):
                    cache[(m, i)] = float(v)
                    fh.write(json.dumps({"model": m, "id": i, "f1": float(v)}) + "\n")
                fh.flush()
            res["per_item"][m] = {p[0]: cache[(m, p[0])] for p in pairs if (m, p[0]) in cache}
    return res


def score(args) -> None:
    import csv

    bench = load_questions(not args.full)
    B = {b["id"]: b for b in bench}
    gens = {m: {r["id"]: r for r in read_jsonl(_gen_path(m))} for m in MODELS if _gen_path(m).exists()}
    common = [b["id"] for b in bench if all(b["id"] in gens.get(m, {}) for m in MODELS)]
    print(f"Questions générées par les 3 modèles : {len(common)} / {len(bench)}")
    if not common:
        raise SystemExit("Aucune question commune : lancer d'abord `benchmark.py generate`.")
    judg = defaultdict(dict)
    if (OUT / "judgments.jsonl").exists():
        for r in read_jsonl(OUT / "judgments.jsonl"):
            judg[r["candidate"]][r["id"]] = r

    rows: List[Dict[str, Any]] = []
    S = defaultdict(dict)   # S[model][id] = scores
    for m in MODELS:
        for i in common:
            g, b = gens[m][i], B[i]
            s = score_item(b, g.get("output") or "")
            j = judg.get(m, {}).get(i)
            if j:
                s.update(judge_behavior=JUDGE_MAP.get(j["comportement"]), judge_faithfulness=j["fidelite"] / 2,
                         judge_relevance=j["pertinence"] / 2, judge_correctness=j["exactitude"] / 2,
                         judge_hallucination=bool(j["hallucination"]), judge_language_ok=bool(j["langue_adaptee"]))
            S[m][i] = s
    # BERTScore (si disponible)
    bert = _try_bertscore({m: [(i, gens[m][i]["output"], B[i]["reference"]) for i in common if B[i]["reference"]]
                           for m in MODELS}, threads=getattr(args, "threads", 2))
    # Questions pas encore évaluées (réponse manquante pour au moins un modèle, ou pas encore passées au juge)
    import csv as _csv
    jsub = {b["id"] for b in _judge_subset(bench, getattr(args, "judge_n", 64))}
    with open(OUT / "questions_non_evaluees.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = _csv.writer(fh, delimiter=";")
        w.writerow(["id", "language", "question_type", "difficulty", "reponses_manquantes", "juge_en_attente"])
        n_pending = 0
        for b in bench:
            miss = [m for m in MODELS if b["id"] not in gens.get(m, {})]
            jwait = b["id"] in jsub and any(b["id"] not in judg.get(m, {}) for m in MODELS)
            if miss or jwait:
                n_pending += 1
                w.writerow([b["id"], b["language"], b["question_type"], b["difficulty"], " ".join(miss), jwait])
    for m, d in bert.get("per_item", {}).items():
        for i, v in d.items():
            S[m][i]["bertscore_f1"] = v

    for m in MODELS:
        for i in common:
            b, g, s = B[i], gens[m][i], S[m][i]
            rows.append({"id": i, "model": m, "set": b["set"], "language": b["language"], "task": b["task"],
                         "question_type": b["question_type"], "difficulty": b["difficulty"],
                         "gold_behavior": b["gold_behavior"],
                         **{k: v for k, v in s.items() if not k.startswith("_")},
                         "latency_s": g.get("latency_s"), "ttft_s": g.get("ttft_s"), "load_s": g.get("load_s"),
                         "new_tokens": g.get("new_tokens"), "tokens_per_s": g.get("tokens_per_s"),
                         "prompt_tokens": g.get("prompt_tokens"), "reused": bool(g.get("reused_from")),
                         "question": next((x["content"] for x in reversed(b["messages"]) if x["role"] == "user"), "")[:500],
                         "output": (g.get("output") or "")[:2000]})
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(OUT / "evaluation_results.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, delimiter=";")
        w.writeheader()
        w.writerows(rows)

    def vals(m, key, ids=None, cast=float):
        ids = common if ids is None else ids
        out = []
        for i in ids:
            v = S[m][i].get(key)
            out.append(None if v is None else cast(v))
        return out

    def mean_ci(m, key, ids=None):
        mu, lo, hi = boot_ci([v for v in vals(m, key, ids) if v is not None])
        return {"mean": mu, "ci95": [lo, hi], "n": len([v for v in vals(m, key, ids) if v is not None])}

    ref_ids = [i for i in common if B[i]["reference"]]
    closed_ids = [i for i in common if B[i]["set"] != "open"]
    open_ids = [i for i in common if B[i]["set"] == "open"]
    text_metrics = ["exact_match", "token_precision", "token_recall", "token_f1", "bleu", "rouge1", "rouge2", "rougeL",
                    "chrf", "bertscore_f1", "fact_recall_numbers"]
    rel_metrics = ["behavior_correct", "hallucination_rule", "has_invented_number", "has_fake_citation",
                   "false_verified_claim", "citation_accurate", "cites_target", "support_rate", "language_consistent",
                   "judge_faithfulness", "judge_relevance", "judge_correctness", "judge_hallucination",
                   "judge_language_ok"]
    summary: Dict[str, Any] = {"generated_at": time.strftime("%Y-%m-%d %H:%M"), "n_questions": len(common),
                               "n_with_reference": len(ref_ids), "n_open": len(open_ids), "models": MODELS,
                               "labels": LABELS, "metrics": {}, "behavior": {}, "paired": {}, "by_language": {},
                               "by_difficulty": {}, "by_type": {}, "performance": {}, "bertscore": bert.get("status")}
    for m in MODELS:
        summary["metrics"][m] = {k: mean_ci(m, k, ref_ids if k in text_metrics else None)
                                 for k in text_metrics + rel_metrics}
        st = [S[m][i]["_bleu_stats"] for i in ref_ids]
        agg = [(sum(x[n][0] for x in st), sum(x[n][1] for x in st)) for n in range(4)]
        summary["metrics"][m]["bleu_corpus"] = {
            "mean": bleu_from_stats(agg, sum(S[m][i]["_hyp_len"] for i in ref_ids),
                                    sum(S[m][i]["_ref_len"] for i in ref_ids), smooth=False)}
        gold = [B[i]["gold_behavior"] for i in common]
        summary["behavior"][m] = {"rules": classif_metrics(gold, [S[m][i]["pred_behavior"] for i in common])}
        jids = [i for i in common if S[m][i].get("judge_behavior")]
        if jids:
            summary["behavior"][m]["judge"] = classif_metrics([B[i]["gold_behavior"] for i in jids],
                                                              [S[m][i]["judge_behavior"] for i in jids])
            summary["behavior"][m]["kappa_rules_vs_judge"] = cohen_kappa(
                [S[m][i]["pred_behavior"] for i in jids], [S[m][i]["judge_behavior"] for i in jids])
    # Validité du classifieur et du juge sur les réponses de RÉFÉRENCE
    refs_pred = [predict_behavior(B[i]["reference"]) for i in ref_ids]
    summary["behavior_classifier_on_references"] = classif_metrics([B[i]["gold_behavior"] for i in ref_ids], refs_pred)
    summary["judge_n"] = len({i for m in MODELS for i in judg.get(m, {}) if i in B})
    summary["n_benchmark"] = len(bench)
    summary["n_pending"] = n_pending
    summary["provisional"] = len(common) < len(bench) or summary["judge_n"] < len(jsub)
    summary["sample"] = {"subset": (OUT / "benchmark_subset.json").exists(), "n_full_benchmark": 659,
                         "ci_width_factor_vs_full": math.sqrt(659 / len(common))}
    jr = judg.get("__reference__", {})
    if jr:
        summary["judge_on_references"] = {
            "n": len(jr), "mean_correctness": float(np.mean([v["exactitude"] / 2 for v in jr.values()])),
            "mean_faithfulness": float(np.mean([v["fidelite"] / 2 for v in jr.values()])),
            "hallucination_rate": float(np.mean([bool(v["hallucination"]) for v in jr.values()])),
            "behavior": classif_metrics([B[i]["gold_behavior"] for i in jr if i in B],
                                        [JUDGE_MAP[v["comportement"]] for i, v in jr.items() if i in B])}
    # Contexte (identique pour les trois modèles : mesure le contexte fourni, pas les modèles)
    cp, cr = [], []
    for i in closed_ids:
        t, c = set(B[i]["target_doc_ids"]), set(B[i]["context_doc_ids"])
        if t and c:
            cp.append(len(t & c) / len(c))
            cr.append(len(t & c) / len(t))
    summary["context"] = {"context_precision": float(np.mean(cp)) if cp else None,
                          "context_recall": float(np.mean(cr)) if cr else None, "n": len(cp)}

    # Tests appariés fine-tuné vs chaque référence, correction de Holm
    ft = MODELS[0]
    binary = {"behavior_correct", "hallucination_rule", "exact_match", "judge_hallucination", "language_consistent"}
    pmap = {}
    for ref in MODELS[1:]:
        summary["paired"][ref] = {}
        for k in ["behavior_correct", "token_f1", "chrf", "rougeL", "bleu", "hallucination_rule", "language_consistent",
                  "judge_correctness", "judge_faithfulness", "judge_relevance", "judge_hallucination", "bertscore_f1"]:
            ids = ref_ids if k in text_metrics else common
            res = paired_test(vals(ft, k, ids), vals(ref, k, ids), k in binary)
            summary["paired"][ref][k] = res
            if "p_value" in res:
                pmap[(ref, k)] = res["p_value"]
    for (ref, k), p in holm(pmap).items():
        summary["paired"][ref][k]["p_holm"] = p
    # Friedman (3 modèles, mêmes questions)
    from scipy import stats
    for k in ("behavior_correct", "token_f1", "chrf"):
        ids = ref_ids if k in text_metrics else common
        arr = [vals(m, k, ids) for m in MODELS]
        keep = [j for j in range(len(ids)) if all(a[j] is not None for a in arr)]
        try:
            summary.setdefault("friedman", {})[k] = float(stats.friedmanchisquare(*[[a[j] for j in keep] for a in arr]).pvalue)
        except Exception:  # noqa: BLE001
            pass

    # Par langue / difficulté / type
    lang_rows = []
    for dim, store in (("language", "by_language"), ("difficulty", "by_difficulty"), ("question_type", "by_type")):
        groups = sorted({B[i][dim] for i in common})
        for gname in groups:
            ids = [i for i in common if B[i][dim] == gname]
            rids = [i for i in ids if B[i]["reference"]]
            for m in MODELS:
                d = {"n": len(ids)}
                for k in ("behavior_correct", "hallucination_rule", "language_consistent", "judge_correctness",
                          "judge_faithfulness"):
                    d[k] = mean_ci(m, k, ids)
                for k in ("token_f1", "chrf", "rougeL", "bleu", "bertscore_f1"):
                    d[k] = mean_ci(m, k, rids)
                d["latency_s"] = float(np.mean([gens[m][i]["latency_s"] for i in ids]))
                summary[store].setdefault(gname, {})[m] = d
                if dim == "language":
                    lang_rows.append({"language": gname, "model": m, "n": len(ids),
                                      **{k: (d[k]["mean"] if isinstance(d[k], dict) else d[k]) for k in d if k != "n"},
                                      **{f"{k}_ci95": d[k]["ci95"] for k in d if isinstance(d[k], dict)}})
        for gname in groups:   # écarts appariés fine-tuné − référence par groupe
            ids = [i for i in common if B[i][dim] == gname]
            for ref in MODELS[1:]:
                summary[store][gname].setdefault("paired", {})[ref] = {
                    "behavior_correct": paired_test(vals(ft, "behavior_correct", ids), vals(ref, "behavior_correct", ids), True),
                    "chrf": paired_test(vals(ft, "chrf", [i for i in ids if B[i]["reference"]]),
                                        vals(ref, "chrf", [i for i in ids if B[i]["reference"]]), False)}
    with open(OUT / "metrics_by_language.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys(k for r in lang_rows for k in r)), delimiter=";")
        w.writeheader()
        w.writerows(lang_rows)

    # Hallucinations
    hrows = []
    for m in MODELS:
        for scope, ids in (("toutes", common), *((f"langue={l}", [i for i in common if B[i]["language"] == l]) for l in LANGS),
                           *((f"comportement_attendu={g}", [i for i in common if B[i]["gold_behavior"] == g]) for g in BEHAVIORS)):
            if not ids:
                continue
            row = {"model": m, "scope": scope, "n": len(ids)}
            for k in ("hallucination_rule", "has_invented_number", "has_fake_citation", "false_verified_claim",
                      "judge_hallucination", "citation_accurate", "support_rate"):
                r = mean_ci(m, k, ids)
                row[k], row[f"{k}_n"], row[f"{k}_ci95"] = r["mean"], r["n"], r["ci95"]
            hrows.append(row)
    with open(OUT / "hallucination_analysis.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(hrows[0]), delimiter=";")
        w.writeheader()
        w.writerows(hrows)
    hall_examples = []
    for m in MODELS:
        for i in common:
            if S[m][i]["has_invented_number"] or S[m][i]["has_fake_citation"]:
                hall_examples.append({"model": m, "id": i, "invented_numbers": S[m][i]["invented_numbers"],
                                      "fake_citations": S[m][i]["fake_citations"]})
    summary["hallucination_examples_count"] = Counter(h["model"] for h in hall_examples)

    # Performance
    errs = read_jsonl(OUT / "errors.jsonl") if (OUT / "errors.jsonl").exists() and (OUT / "errors.jsonl").stat().st_size else []
    prow = []
    for m in MODELS:
        lat = np.array([gens[m][i]["latency_s"] for i in common if gens[m][i].get("latency_s") is not None])
        fresh = [gens[m][i] for i in common if not gens[m][i].get("reused_from")]
        ttft = np.array([g["ttft_s"] - (g.get("load_s") or 0) for g in fresh if g.get("ttft_s") is not None])
        tps = np.array([g["tokens_per_s"] for g in fresh if g.get("tokens_per_s")])
        res = read_jsonl(OUT / f"resources_{m.replace(':', '_')}.jsonl") \
            if (OUT / f"resources_{m.replace(':', '_')}.jsonl").exists() else []
        n_err = sum(1 for e in errs if e["model"] == m)
        p = {"model": m, "n": len(lat), "latency_mean_s": lat.mean(), "latency_median_s": float(np.median(lat)),
             "latency_p95_s": float(np.percentile(lat, 95)),
             "ttft_mean_s": float(ttft.mean()) if len(ttft) else None,
             "ttft_median_s": float(np.median(ttft)) if len(ttft) else None,
             "ttft_p95_s": float(np.percentile(ttft, 95)) if len(ttft) else None,
             "tokens_per_s_mean": float(tps.mean()) if len(tps) else None,
             "new_tokens_mean": float(np.mean([gens[m][i].get("new_tokens") or 0 for i in common])),
             "truncated_rate": float(np.mean([gens[m][i].get("done_reason") == "length" for i in common
                                              if not gens[m][i].get("reused_from")] or [0])),
             "errors": n_err, "error_rate": n_err / (n_err + len(gens[m])),
             "model_size_mb": max((r.get("ollama_size_mb") or 0 for r in res), default=None),
             "model_in_vram_mb": max((r.get("ollama_size_vram_mb") or 0 for r in res), default=None),
             "gpu_mem_used_max_mb": max((r.get("gpu_mem_used_mb") or 0 for r in res), default=None),
             "gpu_mem_used_median_mb": float(np.median([r["gpu_mem_used_mb"] for r in res if "gpu_mem_used_mb" in r]))
             if res else None,
             "sys_ram_used_median_mb": float(np.median([r["sys_ram_used_mb"] for r in res if "sys_ram_used_mb" in r]))
             if res else None,
             "sys_ram_total_mb": max((r.get("sys_ram_total_mb") or 0 for r in res), default=None),
             "resource_samples": len(res)}
        p["offload_cpu_share"] = (1 - p["model_in_vram_mb"] / p["model_size_mb"]) if p["model_size_mb"] else None
        prow.append(p)
        summary["performance"][m] = p
    with open(OUT / "performance_results.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(prow[0]), delimiter=";")
        w.writeheader()
        w.writerows(prow)

    # Classement global (pondération déclarée AVANT les résultats, cf. protocole)
    def g(m, k):
        return summary["metrics"][m][k]["mean"]

    crit = {}
    lat = {m: summary["performance"][m]["latency_median_s"] for m in MODELS}
    mem = {m: summary["performance"][m]["model_size_mb"] or 1 for m in MODELS}
    non_fr = [i for i in common if B[i]["language"] != "fr"]
    for m in MODELS:
        def avg(xs):
            xs = [x for x in xs if x is not None]
            return float(np.mean(xs)) if xs else None
        crit[m] = {
            "exactitude": avg([summary["behavior"][m]["rules"]["f1_macro"], g(m, "token_f1"), g(m, "judge_correctness")]),
            "qualite": avg([g(m, "chrf"), g(m, "rougeL"), g(m, "bertscore_f1"), g(m, "judge_relevance")]),
            "fiabilite": avg([1 - g(m, "hallucination_rule"), g(m, "citation_accurate"), g(m, "judge_faithfulness"),
                              (1 - g(m, "judge_hallucination")) if g(m, "judge_hallucination") is not None else None]),
            "langue": avg([mean_ci(m, "language_consistent", non_fr)["mean"], mean_ci(m, "behavior_correct", non_fr)["mean"],
                           mean_ci(m, "judge_language_ok", non_fr)["mean"]]),
            "vitesse": min(lat.values()) / lat[m], "memoire": min(mem.values()) / mem[m]}
        crit[m]["score_global"] = sum(WEIGHTS[k] * (crit[m][k] or 0) for k in WEIGHTS)
    summary["ranking_criteria"] = crit
    summary["ranking_weights"] = WEIGHTS
    summary["ranking"] = sorted(MODELS, key=lambda m: -crit[m]["score_global"])
    summary["perplexity"] = _perplexity_status()

    (OUT / "evaluation_summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False, default=_js),
                                                 encoding="utf-8")
    _charts(summary, S, common, B, gens)
    _report(summary)
    print("✅ Rapports écrits dans", OUT)


def _perplexity_status() -> Dict[str, Any]:
    """PPL / NLL / cross-entropy : non disponibles via Ollama (pas de log-probabilités des tokens de la réponse de
    référence). Seule valeur existante : la loss d'évaluation de l'entraînement (fine-tuné, NF4, validation v2.2)."""
    out = {"status": "non calculé dans ce benchmark : Ollama ne renvoie pas les log-probabilités des tokens de "
                     "référence (teacher forcing). À mesurer avec le notebook 05 (GPU) pour la base et le fine-tuné."}
    meta = Path.home() / "Downloads" / "smartcampus-derja-qwen3-4b-v1-adapter.zip"
    try:
        import zipfile
        with zipfile.ZipFile(meta) as z:
            tm = json.loads(z.read("training_metadata.json"))
        el = tm["final_eval"]["eval_loss"]
        out["training_eval"] = {"model": "smartcampus-derja-qwen3-4b (NF4, PyTorch)", "split": "validation v2.2",
                                "eval_loss_nll_per_token": el, "perplexity": math.exp(el),
                                "source": "training_metadata.json (adaptateur)",
                                "caveat": "pas de valeur équivalente mesurée pour la base ni pour qwen2.5:3b ; "
                                          "tokenizers Qwen3 et Qwen2.5 différents : comparaison directe à éviter"}
    except Exception as e:  # noqa: BLE001
        out["training_eval_error"] = repr(e)
    return out


def _js(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, tuple)):
        return list(o)
    if isinstance(o, Counter):
        return dict(o)
    return str(o)


# ---------------------------------------------------------------------------------------------------------------
def _charts(summary, S, common, B, gens) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figdir = OUT / "figures"
    figdir.mkdir(exist_ok=True)
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#8a8984", "axes.labelcolor": "#52514e", "xtick.color": "#52514e",
                         "ytick.color": "#52514e", "axes.grid": True, "grid.color": "#e6e5e0", "grid.linewidth": 0.6,
                         "axes.axisbelow": True, "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb",
                         "legend.frameon": False})

    def grouped(ax, cats, getter, ylabel, title):
        w = 0.8 / len(MODELS)
        for k, m in enumerate(MODELS):
            means, lo, hi = [], [], []
            for c in cats:
                mu, ci = getter(m, c)
                means.append(mu if mu is not None else 0)
                lo.append((mu - ci[0]) if mu is not None and ci and ci[0] is not None else 0)
                hi.append((ci[1] - mu) if mu is not None and ci and ci[1] is not None else 0)
            x = np.arange(len(cats)) + (k - (len(MODELS) - 1) / 2) * w
            ax.bar(x, means, w * 0.92, color=COLORS[m], label=LABELS[m], edgecolor="#fcfcfb", linewidth=1)
            ax.errorbar(x, means, yerr=[lo, hi], fmt="none", ecolor="#52514e", elinewidth=0.8, capsize=2)
        ax.set_xticks(np.arange(len(cats)))
        ax.set_xticklabels(cats)
        ax.set_ylabel(ylabel)
        ax.set_title(title, loc="left", fontsize=11)
        ax.legend(loc="upper left", bbox_to_anchor=(0, -0.12), ncol=3)

    keys = [("behavior_correct", "Comportement\ncorrect"), ("token_f1", "F1 tokens"), ("chrf", "chrF"),
            ("rougeL", "ROUGE-L"), ("bleu", "BLEU"), ("language_consistent", "Langue\ncohérente")]
    for extra in (("judge_correctness", "Exactitude\n(juge)"), ("judge_faithfulness", "Fidélité\n(juge)")):
        if summary["metrics"][MODELS[0]][extra[0]]["mean"] is not None:
            keys.append(extra)
    fig, ax = plt.subplots(figsize=(11, 4.6))
    grouped(ax, [k[1] for k in keys], lambda m, c: (lambda d: (d["mean"], d["ci95"]))(
        summary["metrics"][m][dict((b, a) for a, b in keys)[c]]), "Score moyen (IC 95 %)",
        "Métriques principales — mêmes questions pour les trois modèles")
    fig.tight_layout()
    fig.savefig(figdir / "01_metriques_globales.png", dpi=150)
    plt.close(fig)

    for dim, store, cats, fname, title in (
            ("language", "by_language", list(LANGS), "02_par_langue.png", "Par langue"),
            ("difficulty", "by_difficulty", ["facile", "moyenne", "difficile"], "03_par_difficulte.png", "Par difficulté")):
        fig, axes = plt.subplots(1, 2, figsize=(12, 4.4))
        for ax, (k, lab) in zip(axes, (("behavior_correct", "Comportement correct"), ("chrf", "chrF vs référence"))):
            grouped(ax, [c for c in cats if c in summary[store]],
                    lambda m, c, k=k: (summary[store][c][m][k]["mean"], summary[store][c][m][k]["ci95"]),
                    lab + " (IC 95 %)", f"{title} — {lab}")
        fig.tight_layout()
        fig.savefig(figdir / fname, dpi=150)
        plt.close(fig)

    hk = [("hallucination_rule", "Hallucination\n(règles)"), ("has_invented_number", "Nombre\ninventé"),
          ("has_fake_citation", "Fausse\ncitation")]
    if summary["metrics"][MODELS[0]]["judge_hallucination"]["mean"] is not None:
        hk.append(("judge_hallucination", "Hallucination\n(juge)"))
    fig, ax = plt.subplots(figsize=(9, 4.4))
    grouped(ax, [h[1] for h in hk], lambda m, c: (lambda d: (d["mean"], d["ci95"]))(
        summary["metrics"][m][dict((b, a) for a, b in hk)[c]]), "Taux (IC 95 %) — plus bas = mieux",
        "Hallucinations")
    fig.tight_layout()
    fig.savefig(figdir / "04_hallucinations.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    for m in MODELS:
        x = summary["performance"][m]["latency_median_s"]
        y = summary["ranking_criteria"][m]["exactitude"] or 0
        ax.scatter([x], [y], s=90, color=COLORS[m], edgecolor="#fcfcfb", linewidth=2, zorder=3)
        ax.annotate(LABELS[m], (x, y), textcoords="offset points", xytext=(8, 6), color="#0b0b0b")
    ax.set_xlabel("Latence médiane par réponse (s) — plus à gauche = plus rapide")
    ax.set_ylabel("Indice d'exactitude (0-1)")
    ax.set_title("Qualité / vitesse", loc="left", fontsize=11)
    fig.tight_layout()
    fig.savefig(figdir / "05_qualite_vitesse.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.2))
    data = [[gens[m][i]["latency_s"] for i in common] for m in MODELS]
    bp = ax.boxplot(data, patch_artist=True, showfliers=False, widths=0.5)
    for patch, m in zip(bp["boxes"], MODELS):
        patch.set_facecolor(COLORS[m])
        patch.set_edgecolor("#52514e")
    for med in bp["medians"]:
        med.set_color("#0b0b0b")
    ax.set_xticks(range(1, len(MODELS) + 1))
    ax.set_xticklabels([LABELS[m] for m in MODELS])
    ax.set_ylabel("Latence (s)")
    ax.set_title("Distribution des latences", loc="left", fontsize=11)
    fig.tight_layout()
    fig.savefig(figdir / "06_latences.png", dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------------------------------------------
def _f(x, d=3):
    if x is None:
        return "–"
    if isinstance(x, bool):
        return str(x)
    return f"{x:.{d}f}"


def _ci(d):
    if not d or d.get("mean") is None:
        return "–"
    lo, hi = d["ci95"]
    return f"{d['mean']:.3f} [{lo:.3f}; {hi:.3f}]"


def _report(s: Dict[str, Any]) -> None:
    M = MODELS
    hdr = "| Métrique | " + " | ".join(LABELS[m] for m in M) + " |\n|---|" + "---|" * len(M)
    L = [f"# Benchmark comparatif SmartCampus AI — {s['generated_at']}", ""]
    if s.get("provisional"):
        L += [f"> ⚠️ **RAPPORT PROVISOIRE** : {s['n_questions']} / {s['n_benchmark']} questions ont les réponses des trois "
              f"modèles ; questions jugées par le juge LLM : {s['judge_n']}. {s['n_pending']} questions non encore "
              "complètement évaluées : voir `questions_non_evaluees.csv`. Ne pas conclure sur ce rapport.", ""]
    L += [
         f"- Questions communes aux trois modèles : **{s['n_questions']}** (dont {s['n_with_reference']} avec "
         f"réponse de référence, {s['n_open']} questions ouvertes)",
         "- Modèles : " + ", ".join(f"`{m}` ({LABELS[m]})" for m in M),
         "- Conditions identiques : mêmes messages, température 0, graine 42, non-thinking, 320 tokens max, "
         "num_ctx 4096, GGUF Q4_K_M via Ollama, même GPU (RTX 3050 4 Go).", "",
         "## 1. Classement global", "",
         "Pondération déclarée avant les résultats : " + ", ".join(f"{k} {v:.0%}" for k, v in WEIGHTS.items()) + ".", "",
         "| Rang | Modèle | Score | Exactitude | Fiabilité | Qualité | Langue | Vitesse | Mémoire |",
         "|---|---|---|---|---|---|---|---|---|"]
    for r, m in enumerate(s["ranking"], 1):
        c = s["ranking_criteria"][m]
        L.append(f"| {r} | {LABELS[m]} | **{_f(c['score_global'])}** | " +
                 " | ".join(_f(c[k]) for k in ("exactitude", "fiabilite", "qualite", "langue", "vitesse", "memoire")) + " |")
    L += ["", "## 2. Exactitude et qualité linguistique (moyenne [IC 95 % bootstrap])", "", hdr]
    names = {"exact_match": "Exact Match", "token_precision": "Precision (tokens)", "token_recall": "Recall (tokens)",
             "token_f1": "F1 (tokens)", "bleu": "BLEU (phrase, lissé)", "rouge1": "ROUGE-1", "rouge2": "ROUGE-2",
             "rougeL": "ROUGE-L", "chrf": "chrF", "bertscore_f1": "BERTScore F1",
             "fact_recall_numbers": "Rappel des nombres de la référence", "judge_correctness": "Exactitude (juge)",
             "judge_relevance": "Answer Relevance (juge)"}
    for k, lab in names.items():
        L.append(f"| {lab} | " + " | ".join(_ci(s["metrics"][m][k]) for m in M) + " |")
    L.append("| BLEU (corpus) | " + " | ".join(_f(s["metrics"][m]["bleu_corpus"]["mean"]) for m in M) + " |")
    L += ["", f"BERTScore : {s['bertscore']}", "",
          "## 3. Comportement attendu (Accuracy, Precision, Recall, F1)", "",
          "Classes : ANSWER (répondre), ABSTAIN (information absente), CLARIFY (demander une précision), "
          "REFUSE (hors périmètre).", "",
          "| Modèle | Accuracy | P macro | R macro | F1 macro | F1 micro | Kappa règles/juge |", "|---|---|---|---|---|---|---|"]
    for m in M:
        b = s["behavior"][m]["rules"]
        L.append(f"| {LABELS[m]} | {_f(b['accuracy'])} | {_f(b['precision_macro'])} | {_f(b['recall_macro'])} | "
                 f"{_f(b['f1_macro'])} | {_f(b['f1_micro'])} | {_f(s['behavior'][m].get('kappa_rules_vs_judge'))} |")
    L += ["", "Rappel par classe (règles) :", "", "| Modèle | " + " | ".join(BEHAVIORS) + " |", "|---|" + "---|" * 4]
    for m in M:
        pc = s["behavior"][m]["rules"]["per_class"]
        L.append(f"| {LABELS[m]} | " + " | ".join(f"{_f(pc[c]['recall'])} (n={pc[c]['support']})" if c in pc else "–"
                                                   for c in BEHAVIORS) + " |")
    cr = s["behavior_classifier_on_references"]
    L += ["", f"Validité du classifieur à règles sur les réponses de référence : accuracy {_f(cr['accuracy'])}, "
              f"F1 macro {_f(cr['f1_macro'])} (n={cr['n']})."]
    if s.get("judge_on_references"):
        jr = s["judge_on_references"]
        L.append(f"Calibration du juge sur les références : exactitude moyenne {_f(jr['mean_correctness'])}, "
                 f"fidélité {_f(jr['mean_faithfulness'])}, hallucinations signalées {_f(jr['hallucination_rate'])}, "
                 f"accuracy de comportement {_f(jr['behavior']['accuracy'])} (n={jr['n']}).")
    L += ["", "## 4. Fiabilité et hallucinations", "", hdr]
    for k, lab in (("hallucination_rule", "Hallucination Rate (règles)"), ("has_invented_number", "Nombre inventé"),
                   ("has_fake_citation", "Fausse citation"), ("false_verified_claim", "« Vérifié » à tort"),
                   ("judge_hallucination", "Hallucination Rate (juge)"), ("citation_accurate", "Citation Accuracy"),
                   ("cites_target", "Cite la fiche cible"), ("support_rate", "Faithfulness lexicale (support)"),
                   ("judge_faithfulness", "Faithfulness (juge)")):
        L.append(f"| {lab} | " + " | ".join(_ci(s["metrics"][m][k]) for m in M) + " |")
    c = s["context"]
    L += ["", f"Context Precision {_f(c['context_precision'])} / Context Recall {_f(c['context_recall'])} (n={c['n']}) : "
              "le contexte est fourni par le jeu de test et est **identique pour les trois modèles** ; ces deux "
              "mesures décrivent le contexte, pas les modèles.", "",
          "## 5. Tests appariés : fine-tuné − référence (Holm sur l'ensemble des tests)", "",
          "| Référence | Métrique | n | Δ | IC 95 % | V/E/D | test | p | p Holm |", "|---|---|---|---|---|---|---|---|---|"]
    for ref, d in s["paired"].items():
        for k, r in d.items():
            if r.get("n", 0) >= 5 and "delta" in r:
                L.append(f"| {LABELS[ref]} | {k} | {r['n']} | {r['delta']:+.3f} | [{r['ci95_low']:+.3f}; "
                         f"{r['ci95_high']:+.3f}] | {r['wins']}/{r['ties']}/{r['losses']} | {r['test']} | "
                         f"{r['p_value']:.2g} | {r.get('p_holm', float('nan')):.2g} |")
    if s.get("friedman"):
        L += ["", "Test de Friedman (3 modèles) : " + ", ".join(f"{k} p={v:.2g}" for k, v in s["friedman"].items())]
    for store, title in (("by_language", "6. Par langue"), ("by_difficulty", "7. Par difficulté"),
                         ("by_type", "8. Par type de question")):
        L += ["", f"## {title}", "", "| Groupe | n | Modèle | Comportement | chrF | F1 tokens | Halluc. (règles) | "
                                     "Exactitude (juge) | Latence moy. (s) |", "|---|---|---|---|---|---|---|---|---|"]
        for gname, d in s[store].items():
            for m in M:
                x = d[m]
                L.append(f"| {gname} | {x['n']} | {LABELS[m]} | {_ci(x['behavior_correct'])} | {_ci(x['chrf'])} | "
                         f"{_ci(x['token_f1'])} | {_ci(x['hallucination_rule'])} | {_ci(x['judge_correctness'])} | "
                         f"{x['latency_s']:.1f} |")
    L += ["", "## 9. Performance", "",
          "| Modèle | Latence moy. | médiane | P95 | TTFT médian (hors chargement) | tokens/s | Taille modèle | "
          "dans la VRAM | VRAM GPU max | Erreurs |", "|---|---|---|---|---|---|---|---|---|---|"]
    for m in M:
        p = s["performance"][m]
        L.append(f"| {LABELS[m]} | {_f(p['latency_mean_s'], 1)} s | {_f(p['latency_median_s'], 1)} s | "
                 f"{_f(p['latency_p95_s'], 1)} s | {_f(p['ttft_median_s'], 2)} s | {_f(p['tokens_per_s_mean'], 1)} | "
                 f"{p['model_size_mb']} Mo | {p['model_in_vram_mb']} Mo | {p['gpu_mem_used_max_mb']} Mo | "
                 f"{p['errors']} ({_f(p['error_rate'] * 100, 1)} %) |")
    pp = s["perplexity"]
    L += ["", "## 10. Perplexité / NLL / Cross-entropy", "", pp["status"]]
    if pp.get("training_eval"):
        t = pp["training_eval"]
        L.append(f"Valeur existante (non comparative) : {t['model']}, {t['split']} : loss (NLL/token = cross-entropy) "
                 f"{t['eval_loss_nll_per_token']:.4f}, perplexité {t['perplexity']:.3f}. {t['caveat']}.")
    L += ["", "## 11. Graphiques", ""] + [f"![{p.stem}](figures/{p.name})" for p in sorted((OUT / "figures").glob("*.png"))]
    n = s["n_questions"]
    L += ["", "## 12. Limites", "",
          f"- **Échantillon réduit** : {n} questions (sous-échantillon stratifié des 659 du benchmark complet, "
          "`benchmark_subset.json`), choisi pour tenir en 2-3 h. Les intervalles de confiance sont environ "
          f"{math.sqrt(659 / max(n, 1)):.1f} fois plus larges qu'avec 659 questions : une différence de quelques points "
          "peut ne pas être détectable. Ces résultats ne sont **pas** équivalents statistiquement au benchmark complet.",
          "- **Sur-représentation volontaire** des cas difficiles (sans réponse, clarification, hors sujet, questions "
          "ouvertes) par rapport à l'usage réel : les moyennes globales ne sont pas pondérées par la fréquence réelle "
          "des questions ; lire aussi les résultats par type et par difficulté.",
          "- Par langue : ~57 questions (FR : 76 avec les questions ouvertes) ; par type rare (hors sujet : 8, "
          "comparaison : 14) : effectifs trop faibles pour conclure, tendances seulement.",
          f"- Juge LLM sur un sous-ensemble ({s.get('judge_n', '–')} questions × 3 modèles) : métriques du juge "
          "(Faithfulness, Relevance, hallucinations jugées) plus incertaines que les métriques automatiques.",
          "- Génération modèle par modèle (un seul chargement chacun) ; mêmes options pour tous (num_ctx 4096, "
          "320 tokens max) afin que les réponses déjà obtenues restent strictement comparables.",
          "- Les références sont des réponses du dataset (style SmartCampus) : BLEU/ROUGE/chrF/F1 favorisent "
          "mécaniquement le modèle entraîné sur ce style ; c'est pourquoi le comportement, les hallucinations et le "
          "juge sont rapportés à part.",
          "- Exact Match est quasi nul pour toute génération libre : il est rapporté pour exhaustivité, pas comme critère.",
          "- Le classifieur de comportement est à règles (validé sur les références) ; le juge LLM (`qwen3:4b`, révision "
          "2507, hors compétition mais de la même famille Qwen) est petit et peut se tromper, surtout en derja : "
          "ses scores sont indicatifs, sa calibration sur les références est rapportée.",
          "- Validation v2.2 : non apprise, mais utilisée pour la loss d'évaluation pendant l'entraînement "
          "(résultats par jeu disponibles dans evaluation_results.csv, colonne `set`).",
          "- Modèles GGUF Q4_K_M : le fine-tuné a été fusionné puis requantifié ; la base officielle est quantifiée "
          "par Qwen. Les résultats valent pour ce déploiement local, pas pour les poids en pleine précision.",
          "- Questions ouvertes en français uniquement (SA-32 et sondes d'orientation).",
          "- Revue humaine native recommandée sur un échantillon (colonne `output` du CSV)."]
    (OUT / "full_benchmark_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
