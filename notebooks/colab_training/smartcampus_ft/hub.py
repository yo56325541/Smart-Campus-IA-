"""Vérifications Hugging Face avant tout téléchargement : identifiant, accès, licence,
nature du dépôt (modèle complet ou adaptateur LoRA), tokenizer et compatibilité QLoRA."""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

SUPPORTED_ARCHITECTURES_FOR_QLORA = {
    "Qwen3ForCausalLM", "Qwen2ForCausalLM", "LlamaForCausalLM", "MistralForCausalLM", "Gemma2ForCausalLM",
    "Gemma3ForCausalLM", "Phi3ForCausalLM",
}


def get_hf_token(secret_name: str = "HF_TOKEN") -> Optional[str]:
    """Lit le secret Colab (icône clé à gauche) puis l'environnement. Ne l'affiche jamais."""
    token = None
    try:
        from google.colab import userdata  # type: ignore

        try:
            token = userdata.get(secret_name)
        except Exception:  # secret absent ou accès non autorisé au notebook
            token = None
    except ImportError:
        pass
    return token or os.environ.get(secret_name) or None


def _download_json(repo_id: str, filename: str, token: Optional[str], revision: Optional[str]) -> Optional[Dict[str, Any]]:
    from huggingface_hub import hf_hub_download

    try:
        path = hf_hub_download(repo_id, filename, token=token, revision=revision)
    except Exception:
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def inspect_repo(repo_id: str, token: Optional[str] = None, revision: Optional[str] = None) -> Dict[str, Any]:
    """Retourne un rapport structuré ; ne lève pas d'exception pour un dépôt absent/inaccessible."""
    from huggingface_hub import HfApi

    api = HfApi(token=token)
    report: Dict[str, Any] = {"repo_id": repo_id, "exists": False, "accessible": False, "problems": []}
    try:
        info = api.model_info(repo_id, revision=revision, files_metadata=True)
    except Exception as exc:  # RepositoryNotFoundError, GatedRepoError, HfHubHTTPError, ValidationError
        name = type(exc).__name__
        report["error_type"] = name
        if "Gated" in name:
            report.update(exists=True, problems=["Dépôt à accès restreint : accepter les conditions sur la page du "
                                                 "modèle avec le compte du HF_TOKEN."])
        elif "NotFound" in name or "404" in str(exc) or "Validation" in name:
            report["problems"] = ["Dépôt introuvable (identifiant inexact, dépôt privé sans token valide, ou supprimé)."]
        else:
            report["problems"] = [f"Erreur d'accès : {name}"]
        return report

    files = [s.rfilename for s in (info.siblings or [])]
    card = getattr(info, "card_data", None) or getattr(info, "cardData", None) or {}
    card = card.to_dict() if hasattr(card, "to_dict") else dict(card or {})
    size = sum((getattr(s, "size", None) or 0) for s in (info.siblings or []))
    report.update(
        exists=True, accessible=True, sha=info.sha, gated=getattr(info, "gated", False),
        private=getattr(info, "private", False), files=files, total_size_gb=round(size / 1024**3, 2),
        license=card.get("license"), base_model_card=card.get("base_model"), tags=list(info.tags or []),
        is_adapter="adapter_config.json" in files, has_tokenizer=any(f.startswith("tokenizer") for f in files),
        has_chat_template="chat_template.jinja" in files,
    )
    if report["is_adapter"]:
        acfg = _download_json(repo_id, "adapter_config.json", token, revision) or {}
        report["adapter_config"] = {k: acfg.get(k) for k in (
            "base_model_name_or_path", "peft_type", "r", "lora_alpha", "lora_dropout", "target_modules",
            "use_dora", "use_rslora", "modules_to_save", "task_type", "fan_in_fan_out")}
        report["base_model_id"] = acfg.get("base_model_name_or_path")
        if acfg.get("peft_type") != "LORA":
            report["problems"].append(f"peft_type={acfg.get('peft_type')} : seul LORA est pris en charge.")
        if acfg.get("use_dora"):
            report["problems"].append("DoRA non pris en charge par la fusion shard par shard.")
        if acfg.get("modules_to_save"):
            report["problems"].append("modules_to_save non vide : fusion à adapter.")
    else:
        cfg = _download_json(repo_id, "config.json", token, revision) or {}
        report["architectures"] = cfg.get("architectures")
        report["model_type"] = cfg.get("model_type")
    if not report.get("license"):
        report["problems"].append("Licence non déclarée dans la fiche du modèle : vérifier les droits d'usage "
                                  "auprès de l'auteur avant toute diffusion.")
    return report


def check_base_compat(base_id: str, token: Optional[str] = None) -> Dict[str, Any]:
    base = inspect_repo(base_id, token)
    if not base.get("accessible"):
        return base
    archs = base.get("architectures") or []
    base["qlora_compatible"] = any(a in SUPPORTED_ARCHITECTURES_FOR_QLORA for a in archs)
    cfg = _download_json(base_id, "config.json", token, None) or {}
    base["attention"] = {k: cfg.get(k) for k in ("num_attention_heads", "num_key_value_heads", "head_dim",
                                                 "hidden_size", "num_hidden_layers", "max_position_embeddings",
                                                 "torch_dtype", "tie_word_embeddings")}
    return base


def search_candidates(query: str, token: Optional[str] = None, limit: int = 20) -> List[str]:
    from huggingface_hub import HfApi

    try:
        return [m.id for m in HfApi(token=token).list_models(search=query, limit=limit)]
    except Exception:
        return []
