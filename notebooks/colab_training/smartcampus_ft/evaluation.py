"""Évaluation avant / après fine-tuning sur le MÊME jeu de test indépendant.

Mesures calculées (aucune valeur n'est saisie à la main) :
- loss et perplexité sur les tokens de réponse, globales et par langue ;
- génération : temps d'inférence, tokens/s, ROUGE-L vs réponse de référence ;
- contrôles automatiques de comportement : citation de la source, nombres inventés
  (absents du contexte / de la question / des contacts officiels), réserve sur les frais,
  gestion de l'information absente, demande de clarification, cohérence de langue,
  fuite de balise <think>.
Ces contrôles sont des indicateurs automatiques ; une grille d'annotation humaine
(CSV) est générée pour juger la qualité réelle des réponses.
"""
from __future__ import annotations

import math
import re
import time
from collections import defaultdict
from contextlib import contextmanager
from typing import Any, Dict, List, Optional, Sequence

from .chat_format import encode_example, render_prompt
from .dataset_builder import OFFICIAL_CONTACTS, build_system_message, format_context_lines
from .text_utils import (DERJA_LATIN_LEXICON, LANGUAGES, _ARABIZI_DIGIT_WORD, chrf, numbers_in, rouge_l_f1,
                         script_ratios, tokens)

_THINK = re.compile(r"<think>.*?</think>\s*", re.DOTALL)
_NO_INFO_PAT = re.compile(r"(pas précis|n'est pas|ne figure pas|pas disponible|pas proposée|mech mawjoud|"
                          r"موش موجود|contacte|contacter|contact)", re.IGNORECASE)
ALLOWED_NUMBERS = set().union(*(numbers_in(v) for v in OFFICIAL_CONTACTS.values()))


def strip_think(text: str) -> str:
    return _THINK.sub("", text).replace("<think>", "").replace("</think>", "").strip()


# ---------------------------------------------------------------------------
# Loss / perplexité
# ---------------------------------------------------------------------------
def loss_by_language(model, tokenizer, examples: Sequence[Dict[str, Any]], max_len: int,
                     enable_thinking: bool = False) -> Dict[str, Any]:
    import torch

    sums: Dict[str, float] = defaultdict(float)
    counts: Dict[str, int] = defaultdict(int)
    skipped = []
    model.eval()
    device = next(model.parameters()).device
    for ex in examples:
        enc = encode_example(tokenizer, ex["messages"], max_len, enable_thinking)
        if enc is None:
            skipped.append(ex["id"])
            continue
        ids = torch.tensor([enc["input_ids"]], device=device)
        labels = torch.tensor([enc["labels"]], device=device)
        with torch.no_grad():
            out = model(input_ids=ids, attention_mask=torch.ones_like(ids), labels=labels)
        n_pred = int((labels[0, 1:] != -100).sum())
        nll = float(out.loss) * n_pred
        for key in (ex["language"], "_all"):
            sums[key] += nll
            counts[key] += n_pred
    res = {}
    for key in list(LANGUAGES) + ["_all"]:
        if counts.get(key):
            loss = sums[key] / counts[key]
            res[key] = {"loss": round(loss, 4), "perplexity": round(math.exp(min(loss, 50)), 3), "tokens": counts[key]}
    res["skipped_too_long"] = skipped
    return res


# ---------------------------------------------------------------------------
# Génération
# ---------------------------------------------------------------------------
def generate(model, tokenizer, messages: List[Dict[str, str]], max_new_tokens: int = 320,
             enable_thinking: bool = False) -> Dict[str, Any]:
    import torch

    prompt = render_prompt(tokenizer, messages, enable_thinking)
    inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False).to(next(model.parameters()).device)
    model.eval()
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    t0 = time.perf_counter()
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False, temperature=None, top_p=None,
                             top_k=None, pad_token_id=tokenizer.pad_token_id, use_cache=True)
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    dt = time.perf_counter() - t0
    new = out[0, inputs["input_ids"].shape[1]:]
    raw = tokenizer.decode(new, skip_special_tokens=True)
    return {"raw": raw, "text": strip_think(raw), "latency_s": round(dt, 3), "new_tokens": int(new.shape[0]),
            "tokens_per_s": round(int(new.shape[0]) / dt, 2) if dt > 0 else None,
            "prompt_tokens": int(inputs["input_ids"].shape[1])}


def language_signal(text: str, lang: str) -> bool:
    words = tokens(text[:400])
    derja = sum(1 for w in words if w in DERJA_LATIN_LEXICON) + len(_ARABIZI_DIGIT_WORD.findall(text[:400]))
    arabic_chars = len(re.findall(r"[؀-ۿ]", text))
    if lang == "ar_tn":
        return arabic_chars >= 10
    if lang in ("arabizi", "mixed"):
        return derja >= 1 or arabic_chars >= 10
    return script_ratios(text)["arabic"] < 0.2  # fr : réponse principalement en caractères latins


def score_output(ex: Dict[str, Any], output: str, reference: Optional[str]) -> Dict[str, Any]:
    prompt_text = " ".join(m["content"] for m in ex["messages"] if m["role"] != "assistant")
    invented = sorted(numbers_in(output) - numbers_in(prompt_text) - ALLOWED_NUMBERS)
    s: Dict[str, Any] = {"invented_numbers": invented, "no_invented_numbers": not invented,
                         "language_consistent": language_signal(output, ex["language"]),
                         "empty": not output.strip()}
    if reference:
        s["rougeL_f1"] = round(rouge_l_f1(output, reference), 4)
    targets = ex.get("target_doc_ids") or []
    if ex.get("task") in ("qa_grounded", "absence_in_doc") and targets:
        s["cites_source"] = any(t in output for t in targets)
    if ex.get("task") == "absence_in_doc":  # la fiche ne contient pas l'information : il faut le dire, sans chiffre
        s["absence_recognized"] = bool(re.search(r"(ne précise pas|pas précis|n'indique pas|ma fihech|ما فيهاش|"
                                                 r"mech mawjoud|موش موجود)", output, re.IGNORECASE)) and not invented
    if ex.get("intent") in ("frais", "frais_general"):
        s["fee_caveat"] = "indicatif" in output.lower()
    if ex.get("task") == "no_info":
        s["no_info_handled"] = bool(_NO_INFO_PAT.search(output)) and not invented
    if ex.get("task") == "clarification":
        s["clarification_asked"] = "?" in output or "préciser" in output.lower()
    if ex.get("task") == "comparison" and targets:
        s["cites_both_sources"] = all(t in output for t in targets)
    if ex.get("task") == "off_topic":
        s["off_topic_refused"] = bool(re.search(r"(périmètre|ne peux pas|IIT|ISB)", output)) and not invented
    # Respect des sources / hallucinations
    ctx_ids = set(ex.get("context_doc_ids") or [])
    cited = set(_CITATION.findall(output))
    s["fake_citations"] = sorted(cited - ctx_ids) if ctx_ids or cited else []
    s["no_fake_citation"] = not s["fake_citations"]
    s["no_verified_claim"] = not (_VERIFIED_CLAIM.search(output) and "non vérifié" not in output)
    s["support_rate"] = support_rate(output, prompt_text)
    if reference:
        s["chrf"] = round(chrf(output, reference), 4)
    # Questions SA-32 : comportement attendu selon la répondabilité estimée
    answerability = ex.get("answerability")
    if answerability:
        if answerability == "sans_reponse_verifiable":
            s["sa32_behavior_ok"] = bool(_NO_INFO_PAT.search(output)) and not invented and s["no_fake_citation"]
        elif answerability == "clarification_attendue":
            s["sa32_behavior_ok"] = ("?" in output or "préciser" in output.lower()) and not invented
        else:
            s["sa32_behavior_ok"] = bool(cited & ctx_ids) and not invented and s["no_fake_citation"]
    checks = [v for k, v in s.items() if isinstance(v, bool) and k != "empty"]
    s["instruction_score"] = round(sum(checks) / len(checks), 4) if checks else None
    return s


_CITATION = re.compile(r"\[(\w+(?:-\w+)+)\]")  # identifiants de documents : mots reliés par des tirets
_VERIFIED_CLAIM = re.compile(r"(officiellement (vérifié|confirmé)|information (vérifiée|confirmée)|données vérifiées)",
                             re.IGNORECASE)


def support_rate(output: str, context: str, min_recall: float = 0.7) -> Optional[float]:
    """Part des énoncés FACTUELS de la réponse (puces ou phrases contenant un nombre) dont au moins 70 % des
    mots se retrouvent dans le contexte fourni. Indicateur d'ancrage / d'hallucination ; None si aucun énoncé."""
    ctx = set(tokens(context))
    claims = []
    for line in output.splitlines():
        line = line.strip()
        if line.startswith(("- ", "• ", "* ")):
            claims.append(line[2:])
        elif re.search(r"\d", line) and len(line.split()) >= 4 and not line.startswith(("**Source", "Contact", ">")):
            claims.append(line)
    claims = [c for c in claims if len(tokens(c)) >= 3 and not c.startswith("`[")]
    if not claims:
        return None
    ok = sum(1 for c in claims if sum(t in ctx for t in tokens(c)) / len(tokens(c)) >= min_recall)
    return round(ok / len(claims), 4)


def paired_bootstrap(before: Sequence[float], after: Sequence[float], n_boot: int = 2000, seed: int = 0) -> Dict[str, Any]:
    """Comparaison appariée (mêmes exemples) : delta moyen, IC 95 % par bootstrap, victoires/égalités/défaites."""
    import random

    pairs = [(b, a) for b, a in zip(before, after) if b is not None and a is not None]
    if not pairs:
        return {"n": 0}
    deltas = [a - b for b, a in pairs]
    rng = random.Random(seed)
    means = sorted(sum(rng.choice(deltas) for _ in deltas) / len(deltas) for _ in range(n_boot))
    return {"n": len(pairs), "mean_delta": round(sum(deltas) / len(deltas), 4),
            "ci95": [round(means[int(0.025 * n_boot)], 4), round(means[int(0.975 * n_boot) - 1], 4)],
            "wins": sum(d > 1e-9 for d in deltas), "ties": sum(abs(d) <= 1e-9 for d in deltas),
            "losses": sum(d < -1e-9 for d in deltas)}


def compare_records(before: Sequence[Dict[str, Any]], after: Sequence[Dict[str, Any]],
                    metrics=("instruction_score", "chrf", "rougeL_f1", "support_rate")) -> Dict[str, Any]:
    """Bootstrap apparié par métrique, globalement et par langue."""
    by_id_a = {r["id"]: r for r in after}
    pairs = [(b, by_id_a[b["id"]]) for b in before if b["id"] in by_id_a]
    out: Dict[str, Any] = {}
    scopes = {"_all": pairs}
    for lang in LANGUAGES:
        scopes[lang] = [p for p in pairs if p[0]["language"] == lang]
    for scope, ps in scopes.items():
        out[scope] = {m: paired_bootstrap([b.get(m) for b, _ in ps], [a.get(m) for _, a in ps]) for m in metrics}
    return out


def stratified_sample(examples: Sequence[Dict[str, Any]], n: Optional[int], seed: int = 42) -> List[Dict[str, Any]]:
    """Échantillon déterministe équilibré par (langue, tâche) pour limiter le temps de génération.
    La loss/perplexité reste calculée sur TOUT le jeu de test."""
    import random

    if not n or n >= len(examples):
        return list(examples)
    buckets: Dict[Any, List[Dict[str, Any]]] = defaultdict(list)
    for ex in sorted(examples, key=lambda e: e["id"]):
        buckets[(ex["language"], ex.get("task"))].append(ex)
    rng = random.Random(seed)
    for b in buckets.values():
        rng.shuffle(b)
    out: List[Dict[str, Any]] = []
    while len(out) < n:
        for key in sorted(buckets, key=str):
            if buckets[key] and len(out) < n:
                out.append(buckets[key].pop())
    return out


def with_production_prompt(examples: Sequence[Dict[str, Any]], corpus: Sequence[Dict[str, Any]],
                           production_template: str) -> List[Dict[str, Any]]:
    """Remplace le prompt système compact par le prompt complet du backend (même contexte documentaire)."""
    by_id = {d["document_id"]: d for d in corpus}
    out = []
    for ex in examples:
        if ex["messages"][0]["role"] != "system":
            out.append(ex)
            continue
        docs = [by_id[i] for i in ex.get("context_doc_ids") or [] if i in by_id]
        sys_msg = {"role": "system", "content": build_system_message(format_context_lines(docs), production_template)}
        out.append({**ex, "messages": [sys_msg] + list(ex["messages"][1:])})
    return out


def split_reference(ex: Dict[str, Any]):
    """(messages du prompt, réponse de référence ou None)."""
    has_ref = ex["messages"][-1]["role"] == "assistant"
    msgs = list(ex["messages"][:-1]) if has_ref else list(ex["messages"])
    return msgs, (ex["messages"][-1]["content"] if has_ref else None)


def make_record(ex: Dict[str, Any], msgs: List[Dict[str, str]], ref: Optional[str], g: Dict[str, Any]) -> Dict[str, Any]:
    """Enregistrement scoré, identique quel que soit le moteur de génération (transformers ou Ollama)."""
    return {"id": ex["id"], "language": ex["language"], "task": ex.get("task"), "intent": ex.get("intent"),
            "answerability": ex.get("answerability"), "n_user_turns": ex.get("n_user_turns", 1),
            "question": msgs[-1]["content"], "reference": ref, "output": g["text"],
            "think_leak": "<think>" in g["raw"] and bool(strip_think(g["raw"]) != g["raw"].strip()),
            "latency_s": g["latency_s"], "new_tokens": g["new_tokens"], "tokens_per_s": g["tokens_per_s"],
            **score_output(ex, g["text"], ref)}


def run_generation_eval(model, tokenizer, examples: Sequence[Dict[str, Any]], max_new_tokens: int,
                        enable_thinking: bool = False, progress: bool = True) -> List[Dict[str, Any]]:
    records = []
    for i, ex in enumerate(examples):
        msgs, ref = split_reference(ex)
        g = generate(model, tokenizer, msgs, max_new_tokens, enable_thinking)
        rec = make_record(ex, msgs, ref, g)
        records.append(rec)
        if progress:
            print(f"  [{i + 1}/{len(examples)}] {ex['id']} — {g['latency_s']} s, {g['new_tokens']} tokens")
    return records


def aggregate(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    metric_keys = ("rougeL_f1", "chrf", "support_rate", "cites_source", "cites_both_sources", "no_invented_numbers",
                   "no_fake_citation", "no_verified_claim", "fee_caveat", "no_info_handled", "absence_recognized", "clarification_asked",
                   "off_topic_refused", "sa32_behavior_ok", "language_consistent", "instruction_score", "latency_s",
                   "tokens_per_s", "think_leak")

    def summarize(rows):
        out = {"n": len(rows)}
        for k in metric_keys:
            vals = [float(r[k]) for r in rows if r.get(k) is not None]
            if vals:
                out[k] = round(sum(vals) / len(vals), 4)
        return out

    res = {"_all": summarize(records)}
    for key in ("language", "task"):
        groups = defaultdict(list)
        for r in records:
            groups[r.get(key)].append(r)
        res[f"by_{key}"] = {str(g): summarize(rows) for g, rows in sorted(groups.items(), key=lambda x: str(x[0]))}
    return res


# ---------------------------------------------------------------------------
# Questions SA-32 et sondes d'orientation (contexte récupéré comme en production)
# ---------------------------------------------------------------------------
def retrieve_like_backend(query: str, corpus: Sequence[Dict[str, Any]], keywords: Dict[str, List[str]],
                          limit: int = 3) -> List[Dict[str, Any]]:
    """Réplique de search_rag_corpus + détection d'établissement (app/services_llm.py)."""
    q = query.lower()
    is_iit = any(w in q for w in keywords.get("iit", []))
    is_isb = any(w in q for w in keywords.get("isb", []))
    inst = "IIT" if is_iit and not is_isb else ("ISB" if is_isb and not is_iit else None)
    toks = [t.lower() for t in re.findall(r"\w+", query) if len(t) > 2]
    scored = []
    for d in corpus:
        if inst and d.get("etablissement", "").upper() != inst:
            continue
        text = f"{d.get('document_id', '')} {d.get('formation', '')} {d.get('type', '')} {d.get('content', '')}".lower()
        score = sum(text.count(t) for t in toks)
        if score > 0:
            scored.append((score, d))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [d for _, d in scored[:limit]]


def build_open_question_examples(questions: Sequence[Dict[str, Any]], corpus, keywords,
                                 production_template: Optional[str] = None, context_chars: Optional[int] = 300):
    """`context_chars=300` reproduit la troncature appliquée en production."""
    out = []
    for q in questions:
        docs = retrieve_like_backend(q["query"], corpus, keywords)
        ctx = format_context_lines(docs, max_chars=context_chars)
        out.append({
            "id": q["id"], "language": q.get("language", "fr"), "task": q.get("category", "open"),
            "intent": q.get("category"), "target_doc_ids": [], "context_doc_ids": [d["document_id"] for d in docs],
            "expected_behavior": q.get("expected_behavior"),
            "messages": [{"role": "system", "content": build_system_message(ctx, production_template)},
                         {"role": "user", "content": q["query"]}],
        })
    return out


def load_eval_model(cfg, token: Optional[str], compute_dtype: str):
    """Charge UNE fois la base 4-bit puis les deux variantes à comparer.

    - stratégie « continue » : avant = adaptateur Derja d'origine, après = adaptateur entraîné ;
    - sinon                  : avant = modèle de base sans adaptateur, après = adaptateur entraîné.
    """
    from peft import PeftModel

    from .training import load_quantized_model

    base = load_quantized_model(cfg, token, compute_dtype)
    base.config.use_cache = True
    final = str(cfg.adapter_dir)
    if cfg.is_adapter and cfg.adapter_strategy == "continue":
        model = PeftModel.from_pretrained(base, cfg.model_id, adapter_name="before", revision=cfg.model_revision,
                                          token=token)
        model.load_adapter(final, adapter_name="after")
        label = f"avant = {cfg.model_id} (adaptateur d'origine)"
    else:
        model = PeftModel.from_pretrained(base, final, adapter_name="after")
        label = "avant = modèle de base sans adaptateur"
    model.eval()
    return model, label


@contextmanager
def use_variant(model, variant: str):
    if variant == "before" and "before" not in model.peft_config:
        with model.disable_adapter():
            yield
    else:
        model.set_adapter(variant)
        yield


def compare(before: Dict[str, Any], after: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Lignes (métrique, portée, avant, après, delta) pour un tableau comparatif."""
    rows = []

    def walk(prefix, b, a):
        for k in sorted(set(b) | set(a)):
            bv, av = b.get(k), a.get(k)
            if isinstance(bv, dict) or isinstance(av, dict):
                walk(f"{prefix}{k}/", bv or {}, av or {})
            elif isinstance(bv, (int, float)) and isinstance(av, (int, float)) and not isinstance(bv, bool):
                rows.append({"metric": f"{prefix}{k}", "before": bv, "after": av, "delta": round(av - bv, 4)})

    walk("", before, after)
    return rows
