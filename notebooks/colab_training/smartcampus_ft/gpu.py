"""Détection du GPU Colab et adaptation automatique des hyperparamètres mémoire."""
from __future__ import annotations

from typing import Any, Dict, Optional


class NoGPUError(RuntimeError):
    pass


def gpu_info() -> Dict[str, Any]:
    import torch

    if not torch.cuda.is_available():
        return {"available": False}
    idx = torch.cuda.current_device()
    props = torch.cuda.get_device_properties(idx)
    free, total = torch.cuda.mem_get_info(idx)
    return {
        "available": True,
        "name": props.name,
        "compute_capability": f"{props.major}.{props.minor}",
        "total_gb": round(total / 1024**3, 2),
        "free_gb": round(free / 1024**3, 2),
        "bf16_supported": bool(torch.cuda.is_bf16_supported()) and props.major >= 8,
        "torch": torch.__version__,
        "cuda": torch.version.cuda,
    }


def require_gpu() -> Dict[str, Any]:
    info = gpu_info()
    if not info["available"]:
        raise NoGPUError(
            "Aucun GPU détecté. Dans Colab : Exécution > Modifier le type d'exécution > Accélérateur matériel : GPU T4. "
            "L'entraînement n'est volontairement pas lancé sur CPU."
        )
    return info


def resolve_compute_dtype(requested: str, info: Dict[str, Any]) -> str:
    """bf16 seulement si le GPU le supporte nativement (Ampere+). Le T4 (7.5) -> fp16."""
    if requested == "bf16" and not info.get("bf16_supported"):
        return "fp16"
    if requested == "auto":
        return "bf16" if info.get("bf16_supported") else "fp16"
    return requested


def auto_training_params(total_gb: float, requested: Dict[str, Any]) -> Dict[str, Any]:
    """Paliers prudents pour un modèle 8B en 4-bit (≈ 5,5 Go de poids + embeddings non quantifiés).

    Le produit batch × accumulation (taille de batch effective) est conservé.
    `seq_cap` = longueur maximale autorisée par la mémoire (utilisée par choose_max_seq_len).
    """
    effective = requested["per_device_train_batch_size"] * requested["gradient_accumulation_steps"]
    if total_gb >= 38:      # A100 40/80 Go
        bs, cap, tier = 4, 2048, "A100"
    elif total_gb >= 22:    # L4 / A10 24 Go
        bs, cap, tier = 2, 2048, "24 Go"
    elif total_gb >= 14:    # T4 / V100 16 Go
        bs, cap, tier = 1, 1024, "T4 16 Go"
    else:
        bs, cap, tier = 1, 512, "< 14 Go (risque OOM élevé)"
    bs = min(bs, effective)
    return {
        "tier": tier,
        "per_device_train_batch_size": bs,
        "gradient_accumulation_steps": max(1, effective // bs),
        "seq_cap": cap,
    }


LORA_TARGETS_DEFAULT = ("q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj")


def estimate_qlora_memory(model_cfg: Dict[str, Any], seq_len: int, lora_r: int = 16, batch_size: int = 1,
                          training: bool = True, targets=LORA_TARGETS_DEFAULT) -> Dict[str, float]:
    """ESTIMATION (Go) de la VRAM d'un modèle décodeur en 4-bit NF4 + LoRA, à partir de son config.json.

    Ce n'est pas une mesure : marge de 10 % + 0,8 Go de contexte CUDA/bitsandbytes. Hypothèses :
    poids linéaires 4 bits (+3 % de constantes), embeddings et lm_head en fp16, LoRA fp32 + gradients fp32 +
    Adam 8 bits, gradient checkpointing (entrées de couche conservées), logits fp16 + copie fp32 + gradient.
    """
    h = model_cfg["hidden_size"]
    L = model_cfg["num_hidden_layers"]
    heads = model_cfg["num_attention_heads"]
    kv = model_cfg.get("num_key_value_heads", heads)
    hd = model_cfg.get("head_dim") or h // heads
    inter = model_cfg["intermediate_size"]
    vocab = model_cfg["vocab_size"]
    shapes = {"q_proj": (h, heads * hd), "k_proj": (h, kv * hd), "v_proj": (h, kv * hd), "o_proj": (heads * hd, h),
              "gate_proj": (h, inter), "up_proj": (h, inter), "down_proj": (inter, h)}
    linear = L * sum(i * o for i, o in shapes.values())
    emb = vocab * h * (1 if model_cfg.get("tie_word_embeddings") else 2)
    gb = 1024 ** 3
    est = {"weights_4bit": linear * 0.5 * 1.03 / gb, "embeddings_fp16": emb * 2 / gb}
    lora = L * sum(lora_r * (shapes[t][0] + shapes[t][1]) for t in targets if t in shapes)
    tokens = seq_len * batch_size
    if training:
        est["lora_params_grads_optim"] = lora * (4 + 4 + 2) / gb
        est["activations_checkpointed"] = (L * tokens * h * 2 + tokens * (h * 16 + inter * 4) * 2) / gb
        est["logits_and_grad"] = tokens * vocab * (2 + 4 + 4) / gb
    else:
        est["lora_params"] = lora * 4 / gb
        est["kv_cache_and_logits"] = (2 * L * kv * hd * tokens * 2 + tokens * vocab * 4) / gb
    est["cuda_overhead"] = 0.8
    est["total"] = sum(est.values()) * 1.10
    est["lora_params_millions"] = lora / 1e6
    return {k: round(v, 2) for k, v in est.items()}


def preflight_vram(estimate_gb: float, info: Optional[Dict[str, Any]] = None, margin_gb: float = 0.5) -> Dict[str, Any]:
    """Compare l'estimation à la VRAM LIBRE (pas totale) juste avant le chargement."""
    info = info or gpu_info()
    free = info.get("free_gb", 0.0)
    ok = free >= estimate_gb + margin_gb
    return {"free_gb": free, "total_gb": info.get("total_gb"), "estimate_gb": estimate_gb, "ok": ok,
            "advice": None if ok else (f"VRAM libre insuffisante ({free} Go libres, ~{estimate_gb} Go nécessaires). "
                                       "Cause habituelle : un modèle déjà chargé par une exécution précédente (smoke test, "
                                       "notebook 03) dans la même session. Faire Exécution > Redémarrer la session, puis "
                                       "Exécution > Tout exécuter (les réglages modifiés dans les cellules sont conservés).")}


def max_seq_len_for_vram(model_cfg: Dict[str, Any], free_gb: float, lora_r: int = 16,
                         candidates=(2048, 1536, 1024, 768, 512, 384, 256), margin_gb: float = 0.5) -> Optional[int]:
    for s in candidates:
        if estimate_qlora_memory(model_cfg, s, lora_r)["total"] + margin_gb <= free_gb:
            return s
    return None


def is_oom(exc: BaseException) -> bool:
    import torch

    if isinstance(exc, getattr(torch.cuda, "OutOfMemoryError", ())):
        return True
    return "out of memory" in str(exc).lower()


def free_cuda_memory() -> None:
    import gc

    import torch

    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()


def release_previous_models(namespace: Dict[str, Any]) -> list:
    """Libère les modèles / trainers laissés en mémoire GPU par une exécution précédente du notebook
    (cas typique : relancer « Tout exécuter » dans la même session après le smoke test).
    Supprime de `namespace` (les globals du notebook) les nn.Module, Trainer et optimiseurs, puis vide le cache CUDA."""
    import torch

    kinds = (torch.nn.Module, torch.optim.Optimizer)
    try:
        from transformers import Trainer
        kinds = kinds + (Trainer,)
    except Exception:  # pragma: no cover
        pass
    removed = [k for k, v in list(namespace.items()) if not k.startswith("_") and isinstance(v, kinds)]
    for k in removed:
        del namespace[k]
    free_cuda_memory()
    return removed
