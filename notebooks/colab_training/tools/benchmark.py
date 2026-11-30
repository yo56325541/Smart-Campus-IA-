"""Benchmark comparatif SmartCampus AI : Qwen3-4B original vs Qwen3-4B fine-tuné (QLoRA) vs qwen2.5:3b (backend).

    python tools/benchmark.py build                 # construit benchmark/benchmark.jsonl (+ manifeste de fuite)
    python tools/benchmark.py generate              # génère (reprenable, sauvegarde après chaque réponse)
    python tools/benchmark.py judge                 # évaluateur LLM indépendant sur un sous-échantillon (reprenable)
    python tools/benchmark.py score                 # métriques, statistiques, CSV, graphiques, rapports

Principes :
- Mêmes questions, mêmes messages (prompt système identique), mêmes options de génération pour les trois modèles
  (température 0, graine 42, non-thinking, 320 tokens max, num_ctx 4096).
- Aucune question inventée : test + validation v2.2 (documents jamais vus à l'entraînement, regroupement par
  document), questions SA-32 et sondes d'orientation. Le test v1 est exclu (fuite mesurée avec le train v2.2).
- Lots de BATCH questions : chaque lot est généré pour les trois modèles avant le lot suivant, de sorte qu'une
  interruption laisse toujours des comparaisons appariées. Chaque réponse est écrite immédiatement (flush).
- Reprise : relancer la même commande ; les réponses déjà obtenues ne sont jamais régénérées. Les réponses de
  l'évaluation précédente (tools/evaluate_ollama.py, mêmes messages et options) sont importées.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

PIPE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPE))

from smartcampus_ft.dataset_builder import read_jsonl  # noqa: E402
from smartcampus_ft.evaluation import (build_open_question_examples, split_reference, strip_think,  # noqa: E402
                                       stratified_sample)

DATA = PIPE / "data" / "processed_v2_2"
OUT = PIPE / "reports" / "benchmark_smartcampus_v1"
PREV_EVAL = PIPE / "reports" / "ollama_eval_smartcampus-derja-qwen3-4b-v1"
MODELS = ["smartcampus-derja-qwen3-4b", "qwen3-4b-original", "qwen2.5:3b"]
LABELS = {"smartcampus-derja-qwen3-4b": "Qwen3-4B fine-tuné", "qwen3-4b-original": "Qwen3-4B original",
          "qwen2.5:3b": "qwen2.5:3b (backend)"}
GEN_OPTIONS = {"temperature": 0, "seed": 42, "num_predict": 320, "num_ctx": 4096}
BATCH = 30
LANGS = ("fr", "ar_tn", "arabizi", "mixed")


# ---------------------------------------------------------------------------------------------------------------
# Construction du jeu
def _norm(s: str) -> str:
    return re.sub(r"\W+", " ", s.lower()).strip()


def _user_text(ex) -> str:
    return " || ".join(m["content"] for m in ex["messages"] if m["role"] == "user")


def _ngrams(s: str, n: int = 5):
    w = s.split()
    return {" ".join(w[i:i + n]) for i in range(max(1, len(w) - n + 1))}


def difficulty(ex) -> str:
    """Règle déterministe et documentée (le dataset n'a pas de champ « difficulté »)."""
    task = ex.get("task")
    if ex.get("_set") == "open" or task in ("multi_turn", "absence_in_doc", "no_info", "off_topic"):
        return "difficile"
    if task in ("comparison", "clarification") or ex.get("noise") not in (None, "none"):
        return "moyenne"
    return "facile"


def question_type(ex) -> str:
    if ex.get("_set") == "open":
        return "ouverte"
    return {"qa_grounded": "factuelle", "multi_turn": "conversationnelle", "comparison": "complexe_comparaison",
            "no_info": "sans_reponse", "absence_in_doc": "sans_reponse", "clarification": "clarification",
            "off_topic": "hors_sujet"}.get(ex.get("task"), ex.get("task") or "autre")


def gold_behavior(ex) -> str:
    """Comportement attendu : ANSWER / ABSTAIN / CLARIFY / REFUSE."""
    ans = ex.get("answerability")
    if ans == "sans_reponse_verifiable":
        return "ABSTAIN"
    if ans == "clarification_attendue":
        return "CLARIFY"
    return {"no_info": "ABSTAIN", "absence_in_doc": "ABSTAIN", "clarification": "CLARIFY",
            "off_topic": "REFUSE"}.get(ex.get("task"), "ANSWER")


def build(args) -> None:
    from smartcampus_ft.dataset_builder import read_jsonl as rj
    train = rj(DATA / "train.jsonl")
    tr_q = {_norm(_user_text(r)) for r in train}
    tr_groups = {r.get("group_id") for r in train}
    tr_ng = set()
    for r in train:
        tr_ng |= _ngrams(_norm(_user_text(r)))

    pool, excluded = [], Counter()
    seen = set()
    for split in ("test", "validation"):
        for ex in rj(DATA / f"{split}.jsonl"):
            q = _norm(_user_text(ex))
            g = _ngrams(q)
            if q in tr_q:
                excluded["question_identique_train"] += 1
                continue
            if ex.get("group_id") in tr_groups:
                excluded["groupe_document_train"] += 1
                continue
            if g and sum(x in tr_ng for x in g) / len(g) > 0.8:
                excluded["recouvrement_5grammes_train>80%"] += 1
                continue
            if q in seen:
                excluded["doublon_interne"] += 1
                continue
            seen.add(q)
            ex["_set"] = split
            pool.append(ex)
    by_lang = defaultdict(list)
    for ex in pool:
        by_lang[ex["language"]].append(ex)
    target = min(len(by_lang[l]) for l in LANGS)
    closed = []
    for l in LANGS:
        items = by_lang[l]
        if len(items) > target:   # sous-échantillonnage stratifié par tâche (graine fixe) pour équilibrer les langues
            excluded[f"equilibrage_langue_{l}"] += len(items) - target
            items = stratified_sample(items, target, seed=42)
        closed += items

    src = PIPE / "data" / "processed"
    corpus = json.loads((src / "sources" / "corpus_rag_iit_isb.json").read_text(encoding="utf-8"))
    backend = json.loads((src / "backend_prompts.json").read_text(encoding="utf-8"))
    probes = json.loads((PIPE / "data" / "orientation_probes.json").read_text(encoding="utf-8"))["questions"]
    opn = rj(DATA / "evaluation.jsonl") + build_open_question_examples(probes, corpus, backend["keywords"])
    for ex in opn:
        ex["_set"] = "open"

    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for ex in closed + opn:
        msgs, ref = split_reference(ex)
        rows.append({
            "id": ex["id"], "set": ex["_set"], "language": ex.get("language", "fr"), "task": ex.get("task"),
            "intent": ex.get("intent"), "question_type": question_type(ex), "difficulty": difficulty(ex),
            "gold_behavior": gold_behavior(ex), "noise": ex.get("noise"), "n_user_turns": ex.get("n_user_turns"),
            "target_doc_ids": ex.get("target_doc_ids") or [], "context_doc_ids": ex.get("context_doc_ids") or [],
            "answerability": ex.get("answerability"), "expected_behavior": ex.get("expected_behavior"),
            "messages": msgs, "reference": ref,
            "msg_hash": hashlib.sha256(json.dumps(msgs, ensure_ascii=False).encode()).hexdigest()[:16]})
    with open(OUT / "benchmark.jsonl", "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    manifest = {
        "n_total": len(rows), "n_closed": len(closed), "n_open": len(opn),
        "by_set": Counter(r["set"] for r in rows), "by_language": Counter(r["language"] for r in rows),
        "by_difficulty": Counter(r["difficulty"] for r in rows), "by_type": Counter(r["question_type"] for r in rows),
        "by_gold_behavior": Counter(r["gold_behavior"] for r in rows),
        "excluded": excluded, "excluded_sources": {"v1_test": "exclu : 14/48 questions identiques au train v2.2"},
        "leak_checks": ["question normalisée identique au train", "même group_id (document) que le train",
                        "> 80 % des 5-grammes de la question présents dans le train", "doublons internes"],
        "generation_options": GEN_OPTIONS, "models": MODELS,
        "sha256": hashlib.sha256((OUT / "benchmark.jsonl").read_bytes()).hexdigest()}
    (OUT / "benchmark_manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(manifest, indent=1, ensure_ascii=False))


# ---------------------------------------------------------------------------------------------------------------
# Sous-échantillon représentatif (benchmark réduit, 2-3 h)
SENSITIVE_INTENTS = {"frais", "admission", "date_limite", "prerequis", "duree", "frais_absent", "duree_absent",
                     "modules_absent"}
SUBSET_FILE = "benchmark_subset.json"


def _done_ids() -> Dict[str, set]:
    return {m: ({r["id"] for r in read_jsonl(_gen_path(m))} if _gen_path(m).exists() else set()) for m in MODELS}


def select(args) -> None:
    """~250 questions : toutes les questions ouvertes ; par langue, TOUTES les questions de clarification et hors
    sujet, `abstain_per_lang` questions sans réponse (no_info / absence_in_doc à parts égales), puis des questions à
    répondre réparties en tourniquet sur (type × difficulté × sensibilité : frais, admission, dates…), en
    privilégiant celles déjà générées (réutilisation)."""
    rows = read_jsonl(OUT / "benchmark.jsonl")
    done = _done_ids()

    def reuse(r):
        return sum(r["id"] in done[m] for m in MODELS)

    opn = [r for r in rows if r["set"] == "open"]
    per_lang = max(1, (args.n - len(opn)) // len(LANGS))
    picked = list(opn)
    for lang in LANGS:
        cl = [r for r in rows if r["set"] != "open" and r["language"] == lang]
        must = [r for r in cl if r["gold_behavior"] in ("CLARIFY", "REFUSE")]
        abst = [r for r in cl if r["gold_behavior"] == "ABSTAIN"]
        rng0 = random.Random(42)
        rng0.shuffle(abst)
        by_task = defaultdict(list)    # sans réponse : no_info et absence_in_doc représentés à parts égales
        for r in sorted(abst, key=lambda r: -reuse(r)):
            by_task[r["task"]].append(r)
        while len([r for r in must if r["gold_behavior"] == "ABSTAIN"]) < args.abstain_per_lang and any(by_task.values()):
            for t in sorted(by_task):
                if by_task[t] and len([r for r in must if r["gold_behavior"] == "ABSTAIN"]) < args.abstain_per_lang:
                    must.append(by_task[t].pop(0))
        rest = [r for r in cl if r["gold_behavior"] == "ANSWER"]
        groups = defaultdict(list)
        for r in rest:
            groups[(r["question_type"], r["difficulty"], r["intent"] in SENSITIVE_INTENTS)].append(r)
        rng = random.Random(42)
        for g in groups.values():
            rng.shuffle(g)
            g.sort(key=lambda r: -reuse(r))     # stable : à réutilisation égale, ordre aléatoire (graine fixe)
        # groupes sensibles et rares d'abord dans chaque tour
        keys = sorted(groups, key=lambda k: (not k[2], len(groups[k])))
        take = []
        while len(take) < per_lang - len(must) and any(groups[k] for k in keys):
            for k in keys:
                if groups[k] and len(take) < per_lang - len(must):
                    take.append(groups[k].pop(0))
        picked += must + take
    ids = [r["id"] for r in picked]
    sel = [r for r in rows if r["id"] in set(ids)]
    remaining = {m: sum(r["id"] not in done[m] for r in sel) for m in MODELS}
    info = {"n": len(sel), "ids": ids, "by_language": Counter(r["language"] for r in sel),
            "by_difficulty": Counter(r["difficulty"] for r in sel), "by_type": Counter(r["question_type"] for r in sel),
            "by_gold_behavior": Counter(r["gold_behavior"] for r in sel),
            "sensitive_intents": sum(r["intent"] in SENSITIVE_INTENTS for r in sel),
            "already_done_by_all_3": sum(all(r["id"] in done[m] for m in MODELS) for r in sel),
            "remaining_generations": remaining, "remaining_total": sum(remaining.values()),
            "rule": select.__doc__}
    (OUT / SUBSET_FILE).write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in info.items() if k not in ("ids", "rule")}, indent=1, ensure_ascii=False))


def load_questions(use_subset: bool = True) -> List[Dict[str, Any]]:
    rows = read_jsonl(OUT / "benchmark.jsonl")
    if use_subset and (OUT / SUBSET_FILE).exists():
        keep = set(json.loads((OUT / SUBSET_FILE).read_text(encoding="utf-8"))["ids"])
        rows = [r for r in rows if r["id"] in keep]
    return rows


# ---------------------------------------------------------------------------------------------------------------
# Génération (streaming pour mesurer le TTFT) + mesures de ressources
def _stream_chat(base_url: str, model: str, messages, think: Optional[bool], timeout: float):
    payload = {"model": model, "messages": messages, "stream": True, "options": GEN_OPTIONS}
    if think is not None:
        payload["think"] = think
    req = urllib.request.Request(f"{base_url}/api/chat", data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    ttft, parts, final = None, [], {}
    with urllib.request.urlopen(req, timeout=timeout) as r:
        for line in r:
            if not line.strip():
                continue
            ch = json.loads(line.decode("utf-8"))
            if ch.get("error"):
                raise RuntimeError(ch["error"])
            c = (ch.get("message") or {}).get("content", "")
            if c and ttft is None:
                ttft = time.perf_counter() - t0
            parts.append(c)
            if ch.get("done"):
                final = ch
    return "".join(parts), ttft, time.perf_counter() - t0, final


def generate_one(base_url: str, model: str, messages, timeout: float = 900) -> Dict[str, Any]:
    try:
        raw, ttft, dt, fin = _stream_chat(base_url, model, messages, False, timeout)
    except urllib.error.HTTPError as e:   # modèle sans capacité « thinking »
        if e.code != 400:
            raise
        raw, ttft, dt, fin = _stream_chat(base_url, model, messages, None, timeout)
    n = fin.get("eval_count") or 0
    ev = (fin.get("eval_duration") or 0) / 1e9
    return {"raw": raw, "text": strip_think(raw), "latency_s": round(dt, 3),
            "ttft_s": round(ttft, 3) if ttft is not None else None, "new_tokens": n,
            "tokens_per_s": round(n / ev, 2) if ev else None, "prompt_tokens": fin.get("prompt_eval_count"),
            "load_s": round((fin.get("load_duration") or 0) / 1e9, 3),
            "prompt_eval_s": round((fin.get("prompt_eval_duration") or 0) / 1e9, 3),
            "done_reason": fin.get("done_reason")}


def sample_resources(base_url: str, model: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "model": model}
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        used, total, util = [float(x) for x in r.stdout.strip().split("\n")[0].split(",")]
        out.update(gpu_mem_used_mb=used, gpu_mem_total_mb=total, gpu_util_pct=util)
    except Exception as e:  # noqa: BLE001
        out["gpu_error"] = str(e)
    try:
        with urllib.request.urlopen(f"{base_url}/api/ps", timeout=10) as r:
            for m in json.loads(r.read().decode()).get("models", []):
                if m.get("name", "").split(":")[0] == model.split(":")[0] or m.get("name") == model:
                    out.update(ollama_size_mb=round(m.get("size", 0) / 2**20),
                               ollama_size_vram_mb=round(m.get("size_vram", 0) / 2**20),
                               ollama_context=m.get("context_length"))
    except Exception as e:  # noqa: BLE001
        out["ps_error"] = str(e)
    try:
        import psutil
        rss = sum(p.info["memory_info"].rss for p in psutil.process_iter(["name", "memory_info"])
                  if (p.info["name"] or "").lower().startswith("ollama") and p.info["memory_info"])
        vm = psutil.virtual_memory()
        out.update(ollama_rss_mb=round(rss / 2**20), sys_ram_used_mb=round(vm.used / 2**20),
                   sys_ram_total_mb=round(vm.total / 2**20))
    except Exception as e:  # noqa: BLE001
        out["ram_error"] = str(e)
    return out


def _gen_path(model: str) -> Path:
    return OUT / f"generations_{model.replace(':', '_').replace('/', '_')}.jsonl"


def import_previous(rows: List[Dict[str, Any]]) -> None:
    """Réutilise les réponses de tools/evaluate_ollama.py (mêmes messages, mêmes options déterministes)."""
    if not PREV_EVAL.exists():
        return
    by_id = {r["id"]: r for r in rows}
    for model in MODELS:
        prev = PREV_EVAL / f"generations_{model.replace(':', '_').replace('/', '_')}.jsonl"
        if not prev.exists():
            continue
        path = _gen_path(model)
        done = {r["id"] for r in read_jsonl(path)} if path.exists() else set()
        n = 0
        with open(path, "a", encoding="utf-8") as fh:
            for r in read_jsonl(prev):
                b = by_id.get(r["id"])
                if not b or r["id"] in done:
                    continue
                q_prev = r.get("question") or ""
                if q_prev and q_prev.strip() not in _user_text(b):
                    continue  # messages différents : ne pas réutiliser
                fh.write(json.dumps({"id": r["id"], "model": model, "output": r.get("output", ""),
                                     "latency_s": r.get("latency_s"), "ttft_s": None, "new_tokens": r.get("new_tokens"),
                                     "tokens_per_s": r.get("tokens_per_s"), "prompt_tokens": None,
                                     "reused_from": PREV_EVAL.name}, ensure_ascii=False) + "\n")
                n += 1
        if n:
            print(f"♻️  {model} : {n} réponses importées de {PREV_EVAL.name}")


def _gen_items(args, model: str, todo: List[Dict[str, Any]], done: Dict[str, set], prog: Dict[str, Any]) -> None:
    """Génère `todo` pour `model` (une seule session de chargement), écrit chaque réponse immédiatement."""
    if not todo:
        return
    t_model = time.time()
    with open(_gen_path(model), "a", encoding="utf-8") as fh,             open(OUT / f"resources_{model.replace(':', '_')}.jsonl", "a", encoding="utf-8") as fr,             open(OUT / "errors.jsonl", "a", encoding="utf-8") as fe:
        for i, r in enumerate(todo):
            try:
                g = generate_one(args.base_url, model, r["messages"])
            except Exception as e:  # noqa: BLE001 — compté dans l'Error Rate, réessayé à la reprise
                fe.write(json.dumps({"id": r["id"], "model": model, "error": repr(e)[:500],
                                     "t": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")
                fe.flush()
                print(f"  ⚠️ {model} {r['id']} : {e!r}"[:200], flush=True)
                continue
            fh.write(json.dumps({"id": r["id"], "model": model, "output": g["text"], "raw": g["raw"],
                                 **{k: g[k] for k in ("latency_s", "ttft_s", "new_tokens", "tokens_per_s",
                                                      "prompt_tokens", "load_s", "prompt_eval_s",
                                                      "done_reason")}}, ensure_ascii=False) + "\n")
            fh.flush()
            done[model].add(r["id"])
            prog["n_done"] += 1
            if i == 0 or i % 10 == 9:
                fr.write(json.dumps(sample_resources(args.base_url, model)) + "\n")
                fr.flush()
            if i % 10 == 9:
                el = time.time() - prog["t_start"]
                print(f"  {model:28s} {prog['n_done']}/{prog['total']} · {el / 60:.0f} min écoulées · reste "
                      f"~{el / prog['n_done'] * (prog['total'] - prog['n_done']) / 60:.0f} min (estimation brute)",
                      flush=True)
    wall = time.time() - t_model
    with open(OUT / "timing.jsonl", "a", encoding="utf-8") as ft:
        ft.write(json.dumps({"model": model, "n": len(todo), "wall_s": round(wall, 1),
                             "t_end": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")
    print(f"  {model:28s} {len(todo)} réponses en {wall / 60:.1f} min réelles", flush=True)


def generate(args) -> None:
    rows = load_questions(not args.full)
    if args.limit:
        rows = rows[: args.limit]
    import_previous(rows)
    done = _done_ids()
    order = list(rows)
    random.Random(42).shuffle(order)
    if args.full:   # mode exhaustif : lots alternés entre modèles
        plan = [(model, batch) for batch in (order[i:i + BATCH] for i in range(0, len(order), BATCH))
                for model in MODELS]
    else:           # un modèle à la fois -> un seul chargement par modèle (VRAM 4 Go)
        plan = [(model, order) for model in MODELS]
    total = sum(1 for m in MODELS for r in rows if r["id"] not in done[m])
    print(f"Benchmark : {len(rows)} questions × {len(MODELS)} modèles ; {total} générations restantes.", flush=True)
    prog = {"t_start": time.time(), "n_done": 0, "total": total}
    for model, batch in plan:
        _gen_items(args, model, [r for r in batch if r["id"] not in done[model]], done, prog)
    print("✅ Génération terminée." if all(len(done[m]) >= len(rows) for m in MODELS)
          else "ℹ️ Génération incomplète (erreurs) : relancer la commande pour réessayer.")


def run_all(args) -> None:
    """Pipeline continu par lots de `--batch` questions : génération des 3 modèles -> juge (questions du lot
    retenues pour le juge) -> scoring complet (rapport provisoire mis à jour). Une seule tâche GPU à la fois.
    Les questions les plus avancées (déjà générées par certains modèles) passent en premier."""
    from benchmark_scoring import judge, score
    rows = load_questions(not args.full)
    import_previous(rows)
    done = _done_ids()
    rng = random.Random(42)
    order = list(rows)
    rng.shuffle(order)
    order.sort(key=lambda r: -sum(r["id"] in done[m] for m in MODELS))   # tri stable : avancées d'abord
    total = sum(1 for m in MODELS for r in rows if r["id"] not in done[m])
    prog = {"t_start": time.time(), "n_done": 0, "total": total}
    batches = [order[i:i + args.batch] for i in range(0, len(order), args.batch)]
    print(f"Pipeline continu : {len(rows)} questions, {total} générations restantes, {len(batches)} lots.", flush=True)
    for bi, batch in enumerate(batches, 1):
        ids = {r["id"] for r in batch}
        for model in MODELS:
            _gen_items(args, model, [r for r in batch if r["id"] not in done[model]], done, prog)
        complete = {i for i in ids if all(i in done[m] for m in MODELS)}
        judge(args, only_ids=complete)
        score(args)
        n_common = sum(all(r["id"] in done[m] for m in MODELS) for r in rows)
        el = (time.time() - prog["t_start"]) / 60
        print(f"[lot {bi}/{len(batches)}] questions complètes : {n_common}/{len(rows)} · {el:.0f} min écoulées", flush=True)
    print("✅ Pipeline terminé : rapport final écrit.", flush=True)


# ---------------------------------------------------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["build", "select", "generate", "run", "judge", "score"])
    ap.add_argument("--batch", type=int, default=25, help="questions par lot (run)")
    ap.add_argument("--n", type=int, default=250, help="taille du sous-échantillon (select)")
    ap.add_argument("--abstain-per-lang", type=int, default=14, help="questions sans réponse par langue (select)")
    ap.add_argument("--full", action="store_true", help="utiliser les 659 questions au lieu du sous-échantillon")
    ap.add_argument("--judge-refs", type=int, default=20, help="réponses de référence jugées (calibration du juge)")
    ap.add_argument("--threads", type=int, default=2, help="threads CPU pour BERTScore (score)")
    ap.add_argument("--base-url", default="http://localhost:11434")
    ap.add_argument("--limit", type=int, default=0, help="limiter le nombre de questions (essai)")
    ap.add_argument("--judge-model", default="qwen3:4b")
    ap.add_argument("--judge-n", type=int, default=64, help="questions jugées (stratifiées par langue)")
    args = ap.parse_args()
    if args.command == "build":
        build(args)
    elif args.command == "select":
        select(args)
    elif args.command == "generate":
        generate(args)
    elif args.command == "run":
        run_all(args)
    else:
        from benchmark_scoring import judge, score  # noqa: E402 — module voisin (tools/)
        (judge if args.command == "judge" else score)(args)


if __name__ == "__main__":
    main()
