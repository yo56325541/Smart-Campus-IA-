"""Application du template conversationnel du tokenizer et masquage des labels.

Seuls les tokens de la DERNIÈRE réponse assistant (et son marqueur de fin de tour)
contribuent à la loss ; system, contexte RAG et question utilisateur reçoivent -100.

Méthode indépendante du modèle :
  prompt = template(messages[:-1], add_generation_prompt=True)
  full   = template(messages,      add_generation_prompt=False)
  si full commence par prompt  -> completion = full[len(prompt):]   (cas Qwen3 / ChatML)
  sinon                         -> completion = réponse + eos_token   (repli documenté)
Les exemples trop longs ne sont JAMAIS tronqués côté réponse : ils sont écartés et comptés.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

IGNORE_INDEX = -100


def render_prompt(tokenizer, messages: List[Dict[str, str]], enable_thinking: bool = False) -> str:
    return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True,
                                         enable_thinking=enable_thinking)


def split_prompt_completion(tokenizer, messages: List[Dict[str, str]], enable_thinking: bool = False):
    if messages[-1]["role"] != "assistant":
        raise ValueError("Le dernier message doit être la réponse assistant.")
    prompt = render_prompt(tokenizer, messages[:-1], enable_thinking)
    full = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=False,
                                         enable_thinking=enable_thinking)
    if full.startswith(prompt) and len(full) > len(prompt):
        return prompt, full[len(prompt):], "template"
    eos = tokenizer.eos_token or ""
    return prompt, messages[-1]["content"] + eos, "fallback_eos"


def encode_example(tokenizer, messages: List[Dict[str, str]], max_len: int,
                   enable_thinking: bool = False) -> Optional[Dict[str, Any]]:
    prompt, completion, mode = split_prompt_completion(tokenizer, messages, enable_thinking)
    p_ids = tokenizer(prompt, add_special_tokens=False)["input_ids"]
    c_ids = tokenizer(completion, add_special_tokens=False)["input_ids"]
    if len(p_ids) + len(c_ids) > max_len or not c_ids:
        return None
    return {
        "input_ids": p_ids + c_ids,
        "attention_mask": [1] * (len(p_ids) + len(c_ids)),
        "labels": [IGNORE_INDEX] * len(p_ids) + c_ids,
        "prompt_tokens": len(p_ids),
        "completion_tokens": len(c_ids),
        "template_mode": mode,
    }


def token_lengths(tokenizer, examples: Sequence[Dict[str, Any]], enable_thinking: bool = False) -> List[int]:
    out = []
    for ex in examples:
        prompt, completion, _ = split_prompt_completion(tokenizer, ex["messages"], enable_thinking)
        out.append(len(tokenizer(prompt + completion, add_special_tokens=False)["input_ids"]))
    return out


def percentile(values: Sequence[int], q: float) -> int:
    if not values:
        return 0
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round(q / 100 * (len(s) - 1)))))
    return s[idx]


def choose_max_seq_len(lengths: Sequence[int], requested: int, gpu_cap: int,
                       candidates: Sequence[int] = (512, 768, 1024, 1536, 2048), coverage: float = 0.98) -> Dict[str, Any]:
    """Garde la valeur demandée si elle couvre `coverage` des exemples ; sinon monte au
    plus petit palier qui les couvre, sans dépasser la limite mémoire du GPU."""
    n = len(lengths) or 1
    cov = lambda L: sum(1 for x in lengths if x <= L) / n  # noqa: E731
    decision = {"requested": requested, "gpu_cap": gpu_cap, "coverage_requested": round(cov(requested), 3)}
    if cov(requested) >= coverage:
        decision.update(chosen=requested, reason="la valeur demandée couvre assez d'exemples")
        return decision
    for c in candidates:
        if c > requested and c <= gpu_cap and cov(c) >= coverage:
            decision.update(chosen=c, reason=f"{requested} ne couvre que {cov(requested):.0%} des exemples")
            break
    else:
        best = max([c for c in candidates if c <= gpu_cap] + [requested])
        decision.update(chosen=best, reason="plafond mémoire GPU atteint : des exemples longs seront écartés")
    decision["coverage_chosen"] = round(cov(decision["chosen"]), 3)
    return decision


@dataclass
class CausalLMCollator:
    """Padding à droite : input_ids <- pad_token_id, labels <- -100, attention_mask <- 0."""
    pad_token_id: int
    pad_to_multiple_of: Optional[int] = 8

    def __call__(self, features: List[Dict[str, Any]]) -> Dict[str, Any]:
        import torch

        max_len = max(len(f["input_ids"]) for f in features)
        if self.pad_to_multiple_of:
            m = self.pad_to_multiple_of
            max_len = ((max_len + m - 1) // m) * m
        batch = {"input_ids": [], "attention_mask": [], "labels": []}
        for f in features:
            pad = max_len - len(f["input_ids"])
            batch["input_ids"].append(list(f["input_ids"]) + [self.pad_token_id] * pad)
            batch["attention_mask"].append(list(f["attention_mask"]) + [0] * pad)
            batch["labels"].append(list(f["labels"]) + [IGNORE_INDEX] * pad)
        return {k: torch.tensor(v, dtype=torch.long) for k, v in batch.items()}
