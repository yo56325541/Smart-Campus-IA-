"""Évaluation locale du modèle fine-tuné via Ollama (alternative au notebook 05 quand aucun GPU Colab n'est disponible).

    python notebooks/colab_training/tools/evaluate_ollama.py --create-from D:/backend/gguf
    python notebooks/colab_training/tools/evaluate_ollama.py --limit 120

- Mêmes jeux que le notebook 05 : échantillon stratifié du test v2.2 (langue × tâche) + questions SA-32 et sondes
  d'orientation (contexte récupéré comme en production).
- Mêmes contrôles automatiques (`evaluation.score_output`) et même comparaison appariée (bootstrap IC 95 %).
- Génération déterministe (température 0, graine fixe), mode « non-thinking », mêmes messages pour chaque modèle.
- Reprise : les réponses déjà obtenues sont relues (`generations_<modèle>.jsonl`) ; relancer la commande continue.

Limites (écrites dans le rapport) : pas de loss / perplexité via Ollama ; les modèles comparés sont quantifiés
en GGUF Q4_K_M (pas en NF4 comme pendant l'entraînement). La référence `qwen3-4b-original` est le GGUF officiel de la base
entraînée (Qwen/Qwen3-4B-GGUF). Le fine-tuné est le GGUF fusionné Q4_K_M du notebook 07 (Ollama >= 0.40 refuse
ADAPTER) ; à défaut, la même base + ADAPTER pour les versions d'Ollama qui l'acceptent encore.
(`qwen3:4b` d'Ollama est une autre révision, « 2507 », et n'est donc pas utilisé comme base.)
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

PIPE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPE))

from smartcampus_ft.dataset_builder import read_jsonl  # noqa: E402
from smartcampus_ft.evaluation import (aggregate, build_open_question_examples, compare_records, make_record,  # noqa: E402
                                       split_reference, strip_think, stratified_sample)

FINETUNED = "smartcampus-derja-qwen3-4b"
BASE_ORIGINAL = "qwen3-4b-original"   # GGUF officiel Qwen/Qwen3-4B-GGUF = même base que l'entraînement
BASE_GGUF = "Qwen3-4B-Q4_K_M.gguf"
LORA_GGUF = "smartcampus-derja-qwen3-4b-lora-f16.gguf"
MERGED_GGUF = "smartcampus-derja-qwen3-4b-Q4_K_M.gguf"   # notebook 07, option A (fusion + quantification)
DEFAULT_BASELINES = [BASE_ORIGINAL, "qwen2.5:3b"]
METRICS = ["instruction_score", "chrf", "rougeL_f1", "support_rate", "cites_source", "no_invented_numbers",
           "no_fake_citation", "no_verified_claim", "fee_caveat", "no_info_handled", "absence_recognized",
           "clarification_asked", "off_topic_refused", "sa32_behavior_ok", "language_consistent", "think_leak",
           "latency_s", "tokens_per_s"]


# ---------------------------------------------------------------------------
def _post(url: str, payload: Dict[str, Any], timeout: float) -> Dict[str, Any]:
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def ollama_models(base_url: str) -> List[str]:
    with urllib.request.urlopen(f"{base_url}/api/tags", timeout=10) as r:
        return [m["name"] for m in json.loads(r.read().decode("utf-8")).get("models", [])]


def generate_ollama(base_url: str, model: str, messages: List[Dict[str, str]], num_predict: int, num_ctx: int,
                    timeout: float = 900) -> Dict[str, Any]:
    payload = {"model": model, "messages": messages, "stream": False, "think": False,
               "options": {"temperature": 0, "seed": 42, "num_predict": num_predict, "num_ctx": num_ctx}}
    t0 = time.perf_counter()
    try:
        res = _post(f"{base_url}/api/chat", payload, timeout)
    except urllib.error.HTTPError as e:  # modèle sans capacité « thinking » : l'option think est refusée
        if e.code != 400:
            raise
        payload.pop("think")
        res = _post(f"{base_url}/api/chat", payload, timeout)
    dt = time.perf_counter() - t0
    raw = (res.get("message") or {}).get("content", "")
    n = res.get("eval_count") or 0
    ev = (res.get("eval_duration") or 0) / 1e9
    return {"raw": raw, "text": strip_think(raw), "latency_s": round(dt, 3), "new_tokens": n,
            "tokens_per_s": round(n / ev, 2) if ev else None, "prompt_tokens": res.get("prompt_eval_count")}


def write_modelfiles(gguf_dir: Path) -> Dict[str, Path]:
    """Base officielle + modèle fine-tuné, même template non-thinking que l'entraînement.

    Fine-tuné : GGUF fusionné Q4_K_M du notebook 07 (option A) s'il est présent — requis par Ollama >= 0.40
    qui refuse l'instruction ADAPTER (« LoRA adapters are no longer supported ») — sinon base + ADAPTER (option B).
    """
    from smartcampus_ft.ollama_export import render_modelfile, validate_modelfile

    base, lora, merged = gguf_dir / BASE_GGUF, gguf_dir / LORA_GGUF, gguf_dir / MERGED_GGUF
    if not base.exists():
        raise SystemExit(f"⛔ {base} introuvable.")
    if merged.exists():
        ft_from, ft_adapter = f"./{merged.name}", None
    elif lora.exists():
        ft_from, ft_adapter = f"./{base.name}", f"./{lora.name}"
    else:
        raise SystemExit(f"⛔ Ni {merged.name} (notebook 07, option A) ni {lora.name} dans {gguf_dir}.")
    out = {}
    for name, fname, src, adapter in ((BASE_ORIGINAL, "Modelfile.base", f"./{base.name}", None),
                                      (FINETUNED, "Modelfile.finetuned", ft_from, ft_adapter)):
        text = render_modelfile(src, adapter=adapter)
        problems = validate_modelfile(text)
        if problems:
            raise SystemExit(f"⛔ Modelfile invalide : {problems}")
        (gguf_dir / fname).write_text(text, encoding="utf-8")
        out[name] = gguf_dir / fname
    return out


def create_models(gguf_dir: Path) -> None:
    """`ollama create` des deux modèles. Ajoute des modèles, n'altère aucun modèle existant."""
    for name, mf in write_modelfiles(gguf_dir).items():
        print(f"ollama create {name} -f {mf.name}")
        subprocess.run(["ollama", "create", name, "-f", mf.name], cwd=str(gguf_dir), check=True)


# ---------------------------------------------------------------------------
def load_examples(limit: Optional[int], data_dir: Path) -> List[Dict[str, Any]]:
    src = PIPE / "data" / "processed"
    corpus = json.loads((src / "sources" / "corpus_rag_iit_isb.json").read_text(encoding="utf-8"))
    backend = json.loads((src / "backend_prompts.json").read_text(encoding="utf-8"))
    probes = json.loads((PIPE / "data" / "orientation_probes.json").read_text(encoding="utf-8"))["questions"]
    test = stratified_sample(read_jsonl(data_dir / "test.jsonl"), limit)
    for ex in test:
        ex["_set"] = "test"
    opn = read_jsonl(data_dir / "evaluation.jsonl") + build_open_question_examples(probes, corpus, backend["keywords"])
    for ex in opn:
        ex["_set"] = "open"
    return test + opn


def run_model(model: str, examples: List[Dict[str, Any]], out_dir: Path, base_url: str, num_predict: int,
              num_ctx: int) -> List[Dict[str, Any]]:
    path = out_dir / f"generations_{model.replace(':', '_').replace('/', '_')}.jsonl"
    done = {r["id"]: r for r in read_jsonl(path)} if path.exists() else {}
    todo = [ex for ex in examples if ex["id"] not in done]
    print(f"\n===== {model} : {len(done)} déjà faits, {len(todo)} à générer =====")
    t_start = time.time()
    with open(path, "a", encoding="utf-8") as fh:
        for i, ex in enumerate(todo, 1):
            msgs, ref = split_reference(ex)
            g = generate_ollama(base_url, model, msgs, num_predict, num_ctx)
            rec = {**make_record(ex, msgs, ref, g), "set": ex["_set"], "model": model}
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            done[ex["id"]] = rec
            eta = (time.time() - t_start) / i * (len(todo) - i)
            print(f"  [{i}/{len(todo)}] {ex['id']:40s} {g['latency_s']:6.1f} s  {g['new_tokens']:4d} tok"
                  f"  (reste ~{eta / 60:.0f} min)", flush=True)
    return [done[ex["id"]] for ex in examples if ex["id"] in done]


# ---------------------------------------------------------------------------
def _fmt(x):
    return "-" if x is None else (f"{x:.3f}" if isinstance(x, float) else str(x))


def write_report(out_dir: Path, recs: Dict[str, List[Dict[str, Any]]], finetuned: str, args) -> str:
    models = list(recs)
    agg = {m: {s: aggregate([r for r in recs[m] if r["set"] == s]) for s in ("test", "open")} for m in models}
    paired = {}
    for m in models:
        if m == finetuned:
            continue
        paired[m] = {s: compare_records([r for r in recs[m] if r["set"] == s],
                                        [r for r in recs[finetuned] if r["set"] == s],
                                        metrics=("instruction_score", "chrf", "rougeL_f1", "support_rate")
                                        if s == "test" else ("instruction_score",))
                     for s in ("test", "open")}
    (out_dir / "metrics.json").write_text(json.dumps(agg, indent=1, ensure_ascii=False), encoding="utf-8")
    (out_dir / "paired_bootstrap.json").write_text(json.dumps(paired, indent=1), encoding="utf-8")

    n_test = agg[finetuned]["test"]["_all"]["n"]
    n_open = agg[finetuned]["open"]["_all"]["n"]
    L = [f"# Évaluation locale (Ollama) — {finetuned}", "",
         f"- Date : {time.strftime('%Y-%m-%d %H:%M')} · GPU local, Ollama {args.base_url}",
         f"- Jeux : {n_test} exemples du test v2.2 (échantillon stratifié langue × tâche, documents jamais vus à "
         f"l'entraînement) + {n_open} questions ouvertes (SA-32 + orientation, contexte récupéré comme en production)",
         f"- Génération : température 0, graine 42, mode non-thinking, max {args.num_predict} tokens, num_ctx {args.num_ctx}",
         "- Prompt : prompt système compact d'entraînement (identique pour tous les modèles)", "",
         "**Limites :** pas de loss / perplexité (Ollama) ; modèles en GGUF Q4_K_M (adaptateur LoRA appliqué "
         f"à la base quantifiée). `{BASE_ORIGINAL}` = GGUF officiel de la base entraînée : l'écart avec `{FINETUNED}` "
         "mesure l'effet de l'adaptateur ; `qwen2.5:3b` = modèle actuel du backend. Les contrôles automatiques sont des indicateurs : compléter "
         "par `human_annotation_grid.csv`.", "",
         "## 1. Test v2.2 (toutes langues)", "", "| Métrique | " + " | ".join(f"`{m}`" for m in models) + " |",
         "|---|" + "---|" * len(models)]
    for k in METRICS:
        vals = [agg[m]["test"]["_all"].get(k) for m in models]
        if any(v is not None for v in vals):
            L.append(f"| {k} | " + " | ".join(_fmt(v) for v in vals) + " |")
    L += ["", "## 2. Score d'instructions par langue (test)", "",
          "| Langue | " + " | ".join(f"`{m}`" for m in models) + " |", "|---|" + "---|" * len(models)]
    for lang in ("fr", "ar_tn", "arabizi", "mixed"):
        L.append(f"| {lang} | " + " | ".join(_fmt(agg[m]["test"]["by_language"].get(lang, {}).get("instruction_score"))
                                             for m in models) + " |")
    L += ["", "## 3. Par tâche (test, score d'instructions)", "",
          "| Tâche | " + " | ".join(f"`{m}`" for m in models) + " |", "|---|" + "---|" * len(models)]
    tasks = sorted({t for m in models for t in agg[m]["test"]["by_task"]})
    for t in tasks:
        L.append(f"| {t} | " + " | ".join(_fmt(agg[m]["test"]["by_task"].get(t, {}).get("instruction_score"))
                                          for m in models) + " |")
    L += ["", "## 4. Questions ouvertes (SA-32 + orientation)", "",
          "| Métrique | " + " | ".join(f"`{m}`" for m in models) + " |", "|---|" + "---|" * len(models)]
    for k in ("instruction_score", "sa32_behavior_ok", "no_invented_numbers", "no_fake_citation",
              "language_consistent", "latency_s"):
        L.append(f"| {k} | " + " | ".join(_fmt(agg[m]["open"]["_all"].get(k)) for m in models) + " |")
    L += ["", f"## 5. Différence appariée `{finetuned}` − référence (mêmes exemples, IC 95 % bootstrap)", "",
          "| Référence | Jeu | Métrique | Δ moyen | IC 95 % | V / E / D |", "|---|---|---|---|---|---|"]
    for m, by_set in paired.items():
        for s, scopes in by_set.items():
            for metric, v in scopes["_all"].items():
                if v.get("n"):
                    L.append(f"| `{m}` | {s} | {metric} | {v['mean_delta']:+.3f} | {v['ci95']} | "
                             f"{v['wins']} / {v['ties']} / {v['losses']} |")
    L += ["", "Δ > 0 : le modèle fine-tuné fait mieux. Un IC 95 % qui ne contient pas 0 indique une différence "
          "nette sur cet échantillon ; V / E / D = exemples gagnés / égaux / perdus.", ""]
    text = "\n".join(L)
    (out_dir / "report.md").write_text(text, encoding="utf-8")

    # Grille d'annotation humaine (toutes les questions ouvertes + 24 exemples de test)
    import csv

    by_id = {m: {r["id"]: r for r in recs[m]} for m in models}
    ids = [r["id"] for r in recs[finetuned] if r["set"] == "open"] + \
          [r["id"] for r in recs[finetuned] if r["set"] == "test"][:24]
    with open(out_dir / "human_annotation_grid.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["id", "langue", "question"] + [f"réponse {m}" for m in models] +
                   [f"note {m} (1-5)" for m in models] + ["commentaire"])
        for i in ids:
            r0 = by_id[finetuned][i]
            w.writerow([i, r0["language"], r0["question"]] + [by_id[m].get(i, {}).get("output", "") for m in models] +
                       [""] * len(models) + [""])
    return text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-url", default="http://localhost:11434")
    ap.add_argument("--finetuned", default=FINETUNED)
    ap.add_argument("--baselines", default=",".join(DEFAULT_BASELINES),
                    help="modèles Ollama de référence, séparés par des virgules ('' = aucun)")
    ap.add_argument("--limit", type=int, default=120, help="exemples du test (échantillon stratifié)")
    ap.add_argument("--no-open", action="store_true", help="sans les questions SA-32 / orientation")
    ap.add_argument("--num-predict", type=int, default=320)
    ap.add_argument("--num-ctx", type=int, default=4096)
    ap.add_argument("--data", type=Path, default=PIPE / "data" / "processed_v2_2")
    ap.add_argument("--out", type=Path, default=PIPE / "reports" / "ollama_eval_smartcampus-derja-qwen3-4b-v1")
    ap.add_argument("--create-from", type=Path, help=f"dossier contenant {BASE_GGUF} et {LORA_GGUF} : crée les "
                    f"modèles Ollama {BASE_ORIGINAL} et {FINETUNED}")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if args.create_from:
        create_models(args.create_from)
    installed = ollama_models(args.base_url)
    models = [args.finetuned] + [m for m in args.baselines.split(",") if m.strip()]
    missing = [m for m in models if m not in installed and f"{m}:latest" not in installed]
    if missing:
        raise SystemExit(f"⛔ Modèles absents d'Ollama : {missing}. Installés : {installed}")

    examples = load_examples(args.limit, args.data)
    if args.no_open:
        examples = [e for e in examples if e["_set"] == "test"]
    args.out.mkdir(parents=True, exist_ok=True)
    print(f"{len(examples)} exemples × {len(models)} modèles -> {args.out}")
    recs = {m: run_model(m, examples, args.out, args.base_url, args.num_predict, args.num_ctx) for m in models}
    print("\n" + write_report(args.out, recs, args.finetuned, args))
    print(f"\n✅ Rapport : {args.out / 'report.md'}")


if __name__ == "__main__":
    main()
