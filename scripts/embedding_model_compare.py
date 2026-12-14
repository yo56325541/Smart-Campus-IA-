"""Comparaison des modèles d'embeddings sur data/eval_dev_retrieval.json (jeu de DÉVELOPPEMENT de la recherche).

    python -X utf8 scripts/embedding_model_compare.py --models nomic-embed-text,bge-m3 --json reports/embeddings_compare.json

Pour chaque modèle (seul, puis combiné au hachage local comme en production : EMBEDDING_BACKEND=hybrid) :
- Recall@5 et MRR (au niveau des fiches : score d'une fiche = meilleur de ses extraits), par langue ;
- séparation des questions avec / sans réponse : score du 1er résultat, AUC, meilleur seuil et sa précision équilibrée ;
- temps d'encodage d'une requête (médiane, modèle chaud), mémoire (Ollama /api/ps ou RSS du processus), dimension.
Les modèles Ollama tournent sur CPU (num_gpu 0), comme en production (OLLAMA_EMBED_USE_GPU=false).
Préfixe « hf: » = modèle HuggingFace chargé avec transformers (ex. hf:intfloat/multilingual-e5-base).
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from collections import defaultdict
from typing import Dict, List, Sequence

import httpx
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from app import embeddings  # noqa: E402
from app.config import settings  # noqa: E402

QWEN_TASK = "Given a student's question, retrieve the official university document passage that answers it"
E5_TASK = "Given a student's question, retrieve the official university document passage that answers it"


class OllamaModel:
    def __init__(self, name: str):
        self.name = name

    def _prefix(self, kind: str) -> str:
        if "nomic" in self.name:
            return "search_query: " if kind == "query" else "search_document: "
        if "qwen3-embedding" in self.name and kind == "query":
            return f"Instruct: {QWEN_TASK}\nQuery: "
        return ""

    def embed(self, texts: Sequence[str], kind: str) -> np.ndarray:
        out = []
        for i in range(0, len(texts), 16):
            payload = {"model": self.name, "input": [self._prefix(kind) + t for t in texts[i:i + 16]],
                       "keep_alive": "5m", "options": {"num_gpu": 0}}
            r = httpx.post(f"{settings.ollama_base_url.rstrip('/')}/api/embed", json=payload, timeout=600)
            r.raise_for_status()
            out.append(np.asarray(r.json()["embeddings"], dtype=np.float32))
        v = np.vstack(out)
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def memory(self) -> str:
        ps = httpx.get(f"{settings.ollama_base_url.rstrip('/')}/api/ps", timeout=10).json().get("models", [])
        for m in ps:
            if m.get("name", "").split(":")[0] == self.name.split(":")[0]:
                return f"{m.get('size', 0) / 2**20:.0f} Mo (VRAM {m.get('size_vram', 0) / 2**20:.0f} Mo)"
        return "?"

    def unload(self) -> None:
        httpx.post(f"{settings.ollama_base_url.rstrip('/')}/api/embed",
                   json={"model": self.name, "input": [], "keep_alive": 0}, timeout=60)


class HFModel:
    """Modèle e5 via transformers (CPU, pooling moyen, préfixes « query: » / « passage: »)."""

    def __init__(self, repo: str):
        import psutil
        import torch
        from transformers import AutoModel, AutoTokenizer
        self.name, self.torch = repo, torch
        before = psutil.Process().memory_info().rss
        self.tok = AutoTokenizer.from_pretrained(repo)
        self.model = AutoModel.from_pretrained(repo).eval()
        self.rss = psutil.Process().memory_info().rss - before

    def _prefix(self, kind: str) -> str:
        if "instruct" in self.name:
            return f"Instruct: {E5_TASK}\nQuery: " if kind == "query" else ""
        return "query: " if kind == "query" else "passage: "

    def embed(self, texts: Sequence[str], kind: str) -> np.ndarray:
        out = []
        with self.torch.no_grad():
            for i in range(0, len(texts), 16):
                batch = self.tok([self._prefix(kind) + t for t in texts[i:i + 16]], padding=True, truncation=True,
                                 max_length=512, return_tensors="pt")
                h = self.model(**batch).last_hidden_state
                mask = batch["attention_mask"].unsqueeze(-1).float()
                out.append(((h * mask).sum(1) / mask.sum(1)).numpy())
        v = np.vstack(out).astype(np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def memory(self) -> str:
        return f"{self.rss / 2**20:.0f} Mo (RAM, CPU)"

    def unload(self) -> None:
        del self.model


def auc(pos: List[float], neg: List[float]) -> float:
    if not pos or not neg:
        return float("nan")
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def best_threshold(pos: List[float], neg: List[float]):
    best = (0.0, 0.0)
    for t in sorted(set(pos + neg)):
        tpr = sum(p >= t for p in pos) / len(pos)
        tnr = sum(n < t for n in neg) / len(neg)
        bal = (tpr + tnr) / 2
        if bal > best[1]:
            best = (t, bal)
    return best


def evaluate(scores: np.ndarray, owners: List[str], cases: List[dict]) -> dict:
    per_lang = defaultdict(lambda: {"recall": [], "rr": []})
    pos, neg = [], []
    for row, c in zip(scores, cases):
        best: Dict[str, float] = {}
        for s, o in zip(row, owners):
            if s > best.get(o, -9):
                best[o] = float(s)
        ranked = sorted(best, key=lambda d: -best[d])
        top1 = best[ranked[0]]
        exp = c["expected"]
        if not exp:
            neg.append(top1)
            continue
        pos.append(top1)
        top5 = ranked[:5]
        rank = next((i + 1 for i, d in enumerate(ranked) if d in exp), None)
        for key in (c["lang"], "tout"):
            per_lang[key]["recall"].append(len(set(top5) & set(exp)) / len(exp))
            per_lang[key]["rr"].append(1 / rank if rank else 0.0)
    t, bal = best_threshold(pos, neg)
    return {"par_langue": {k: {"recall@5": round(float(np.mean(v["recall"])), 3), "mrr": round(float(np.mean(v["rr"])), 3),
                               "n": len(v["rr"])} for k, v in per_lang.items()},
            "separation": {"moy_avec": round(float(np.mean(pos)), 3), "moy_sans": round(float(np.mean(neg)), 3),
                           "min_avec": round(min(pos), 3), "max_sans": round(max(neg), 3), "auc": round(auc(pos, neg), 3),
                           "seuil": round(t, 3), "precision_equilibree": round(bal, 3)}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    corpus = json.load(open(os.path.join(ROOT, "data", "corpus_rag_iit_isb.json"), encoding="utf-8"))
    cases = json.load(open(os.path.join(ROOT, "data", "eval_dev_retrieval.json"), encoding="utf-8"))["cases"]
    texts, owners = [], []
    for d in corpus:
        title = d.get("formation") or d["document_id"].replace("-", " ")
        for ch in embeddings.chunk_text(d.get("content", ""), title=str(title)):
            texts.append(ch)
            owners.append(d["document_id"])
    queries = [c["q"] for c in cases]
    local = embeddings.LocalEmbedder()
    local_scores = local.embed_queries(queries) @ local.embed_documents(texts).T
    report = {"extraits": len(texts), "questions": len(cases), "modeles": {}}
    report["modeles"]["local-hashing (seul)"] = {**evaluate(local_scores, owners, cases), "dimension": local.dims}
    for name in [m.strip() for m in args.models.split(",") if m.strip()]:
        print(f"== {name}", flush=True)
        try:
            model = HFModel(name[3:]) if name.startswith("hf:") else OllamaModel(name)
            t0 = time.perf_counter()
            dvec = model.embed(texts, "document")
            index_s = time.perf_counter() - t0
            qvec = model.embed(queries, "query")
            lat = []
            for q in queries[:15]:
                t0 = time.perf_counter()
                model.embed([q], "query")
                lat.append((time.perf_counter() - t0) * 1000)
            mem = model.memory()
            sc = qvec @ dvec.T
            report["modeles"][name] = {**evaluate(sc, owners, cases), "dimension": int(dvec.shape[1]),
                                       "latence_requete_ms": round(statistics.median(lat)), "memoire": mem,
                                       "indexation_s": round(index_s, 1)}
            model.unload()
        except Exception as exc:
            report["modeles"][name] = {"erreur": str(exc)[:300]}
            print(f"   indisponible : {exc}", flush=True)
    langs = ["tn", "arabizi", "fr", "en", "mixte", "tout"]
    print(f"\n{'modèle':42} " + " ".join(f"{l:>12}" for l in langs) + "   AUC  seuil  préc.éq.  dim  latence  mémoire")
    for name, r in report["modeles"].items():
        if "erreur" in r:
            print(f"{name:42} indisponible : {r['erreur'][:80]}")
            continue
        cells = " ".join(f"{r['par_langue'][l]['recall@5']:.2f}/{r['par_langue'][l]['mrr']:.2f}".rjust(12) for l in langs)
        s = r["separation"]
        print(f"{name:42} {cells}  {s['auc']:.2f}  {s['seuil']:.3f}  {s['precision_equilibree']:.2f}  "
              f"{r.get('dimension', ''):>5}  {r.get('latence_requete_ms', '')!s:>6}  {r.get('memoire', '')}")
    print("(cellules : Recall@5 / MRR)")
    if args.json:
        json.dump(report, open(args.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
