"""Configuration centralisée et persistée du pipeline.

Principe : une seule source de vérité, `MyDrive/SmartCampusAI/pipeline_config.json`.
- Les valeurs par défaut sont définies dans `PipelineConfig`.
- Le notebook 03 y enregistre le modèle réellement résolu (identifiant, base, adaptateur).
- Les notebooks 04 à 07 relisent ce fichier : après une déconnexion Colab, rien n'est à ressaisir.
- Toute valeur peut être surchargée par variable d'environnement `SC_<NOM_EN_MAJUSCULES>`
  ou par `load_config(overrides={...})`.

Aucun secret (HF_TOKEN) n'est jamais stocké ici : seul le *nom* du secret Colab l'est.
"""
from __future__ import annotations

import dataclasses
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_DRIVE_ROOT = "/content/drive/MyDrive/SmartCampusAI"
CONFIG_FILENAME = "pipeline_config.json"
DRIVE_SUBDIRS = (
    "datasets",
    "checkpoints",
    "adapters",
    "merged_model",
    "gguf",
    "evaluation",
    "logs",
)

# Modèle demandé par le cahier des charges. Il n'existe pas (au 2026-11-25) sous cet
# identifiant exact sur le Hub public : le notebook 03 vérifie et documente l'alternative.
REQUESTED_MODEL_ID = "ESPRIT-Derja-Qwen3-8B-v2"
KNOWN_ALTERNATIVE_MODEL_ID = "Artess99/derja-qwen3-8b-derja-v2"
# Recommandation (vérifiée sur le Hub le 2026-11-25, métadonnées uniquement) : licence Apache-2.0 claire,
# même architecture et même tokenizer que l'adaptateur Derja, compatible QLoRA / llama.cpp.
# Choix retenu le 2026-11-26 : Qwen3-4B (même famille, même tokenizer et même template que le 8B), plus rapide
# sur T4 et exécutable en local via Ollama (8 Go RAM / 4 Go VRAM). Le 8B a réussi son smoke test et reste possible.
RECOMMENDED_MODEL_ID = "Qwen/Qwen3-4B"
MODEL_CHOICES = {
    "Qwen/Qwen3-4B": {"licence": "apache-2.0", "type": "modèle complet", "strategie": "fresh",
                      "remarque": "Choix retenu : rapide sur T4 (~5,9 Go estimés) et exécutable sur le PC en Q4_K_M."},
    "Qwen/Qwen3-8B": {"licence": "apache-2.0", "type": "modèle complet", "strategie": "fresh",
                      "remarque": "Smoke test T4 réussi (11,65 Go mesurés) ; trop lourd pour le PC (8 Go RAM)."},
    "Artess99/derja-qwen3-8b-derja-v2": {"licence": "non déclarée (adaptateur) / apache-2.0 (base)",
                                         "type": "adaptateur LoRA r=16", "strategie": "continue",
                                         "remarque": "Expérimentation seulement tant que l'auteur n'a pas précisé la "
                                                     "licence ; données et évaluation non documentées."},
    "CohereLabs/aya-expanse-8b": {"licence": "cc-by-nc-4.0 (non commercial), accès conditionnel",
                                  "type": "modèle complet", "strategie": "fresh",
                                  "remarque": "Arabe et français déclarés dans la fiche ; vocabulaire plus grand que "
                                              "Qwen (non vérifié ici : fichiers à accès conditionnel) ; usage "
                                              "commercial interdit."},
}


def model_slug(model_id: str) -> str:
    """« Qwen/Qwen3-4B » -> « qwen3-4b » (sert à nommer le run et le modèle Ollama)."""
    import re

    return re.sub(r"[^a-z0-9.]+", "-", model_id.split("/")[-1].lower()).strip("-")


def run_name_for(model_id: str, version: str = "v1") -> str:
    """Un run par modèle : les checkpoints d'un modèle ne peuvent jamais être repris par un autre."""
    return f"smartcampus-derja-{model_slug(model_id)}-{version}"


def ollama_name_for(model_id: str) -> str:
    return f"smartcampus-derja-{model_slug(model_id)}"


@dataclass
class PipelineConfig:
    # ---- Emplacements ----
    drive_root: str = DEFAULT_DRIVE_ROOT
    run_name: str = "smartcampus-derja-qwen3-4b-v1"   # recalculé par le notebook 03 à partir du modèle choisi

    # ---- Modèle ----
    requested_model_id: str = REQUESTED_MODEL_ID
    model_id: str = REQUESTED_MODEL_ID        # identifiant effectivement utilisé (résolu par le notebook 03)
    model_revision: Optional[str] = None      # commit exact (figé par le notebook 03 pour la reproductibilité)
    base_model_id: Optional[str] = None       # rempli automatiquement si model_id est un adaptateur LoRA
    is_adapter: Optional[bool] = None         # rempli automatiquement par le notebook 03
    tokenizer_id: Optional[str] = None        # par défaut : dépôt de l'adaptateur s'il contient un tokenizer, sinon la base
    adapter_strategy: str = "continue"        # "continue" (poursuivre l'adaptateur Derja) | "fresh" (nouvel adaptateur)
    model_resolution_note: str = ""
    hf_token_secret_name: str = "HF_TOKEN"
    enable_thinking: bool = False             # Qwen3 : on entraîne et on sert en mode « non-thinking »

    # ---- QLoRA ----
    load_in_4bit: bool = True
    bnb_4bit_quant_type: str = "nf4"
    bnb_4bit_use_double_quant: bool = True
    compute_dtype: str = "auto"               # "auto" -> bf16 si supporté (Ampere+), sinon fp16 (T4)
    lora_r: int = 16
    lora_alpha: int = 32
    lora_dropout: float = 0.05
    lora_target_modules: Any = "auto"         # "auto" -> projections attention + MLP détectées dans le modèle

    # ---- Entraînement ----
    max_seq_len: int = 512
    per_device_train_batch_size: int = 1
    per_device_eval_batch_size: int = 1
    gradient_accumulation_steps: int = 8
    # 1 époque par défaut : le dataset v2 réutilise chaque réponse jusqu'à 8 fois (paraphrases, fautes,
    # langues) ; 2 époques = 16 passages par réponse -> risque de sur-apprentissage. Modifiable.
    num_train_epochs: float = 1
    learning_rate: float = 2e-4
    lr_scheduler_type: str = "cosine"
    warmup_ratio: float = 0.03
    weight_decay: float = 0.0
    max_grad_norm: float = 0.3
    optim: str = "paged_adamw_8bit"
    gradient_checkpointing: bool = True
    logging_steps: int = 5
    eval_steps: int = 60                      # évaluation sur train_eval_subset (coûteuse sur T4)
    save_steps: int = 20                      # ~10-20 min sur T4 (estimation) : limite la perte en cas de coupure
    train_eval_subset: Optional[int] = 64     # validation stratifiée pendant l'entraînement ; complète dans le 05
    colab_session_hours: float = 4.0          # hypothèse pour projeter le nombre de sessions
    save_total_limit: int = 3
    seed: int = 42
    auto_adapt_to_gpu: bool = True
    max_oom_retries: int = 2

    # ---- Dataset ----
    # "processed" = v1 (457 ex.) ; "processed_v2" = v2 (2 656) ; "processed_v2_1" = v2 + corrections linguistiques ;
    # "processed_v2_2" = v2.1 + couverture corrigée (refus ciblés, pièces du dossier…) — DÉFAUT. Toutes conservées.
    dataset_dir_name: str = "processed_v2_2"
    val_ratio: float = 0.10
    test_ratio: float = 0.10
    split_seed: int = 42

    # ---- Évaluation ----
    eval_max_new_tokens: int = 320
    eval_max_examples: Optional[int] = 120    # générations sur un échantillon stratifié (loss : tout le test)
    eval_use_production_prompt: bool = False  # True = prompt système complet du backend (plus long)

    # ---- Export ----
    ollama_model_name: str = "smartcampus-derja-qwen3-4b"  # recalculé par le notebook 03
    gguf_quantization: str = "Q4_K_M"
    llama_cpp_repo: str = "https://github.com/ggml-org/llama.cpp"
    llama_cpp_ref: str = ""                   # tag/commit llama.cpp à figer (vide = branche par défaut)
    save_merged_model_to_drive: bool = False  # ~16 Go : désactivé par défaut (quota Drive gratuit 15 Go)

    extra: Dict[str, Any] = field(default_factory=dict)

    # ------------------------------------------------------------------
    @property
    def root(self) -> Path:
        return Path(self.drive_root)

    def dir(self, kind: str, per_run: bool = True) -> Path:
        if kind not in DRIVE_SUBDIRS:
            raise ValueError(f"Dossier inconnu '{kind}'. Attendu : {DRIVE_SUBDIRS}")
        base = self.root / kind
        return base / self.run_name if per_run and kind != "datasets" else base

    @property
    def datasets_dir(self) -> Path:
        return self.dir("datasets")

    @property
    def checkpoints_dir(self) -> Path:
        return self.dir("checkpoints")

    @property
    def adapter_dir(self) -> Path:
        return self.dir("adapters")

    @property
    def merged_dir(self) -> Path:
        return self.dir("merged_model")

    @property
    def gguf_dir(self) -> Path:
        return self.dir("gguf")

    @property
    def evaluation_dir(self) -> Path:
        return self.dir("evaluation")

    @property
    def logs_dir(self) -> Path:
        return self.dir("logs")

    @property
    def config_path(self) -> Path:
        return self.root / CONFIG_FILENAME

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)

    def save(self, path: Optional[Path] = None) -> Path:
        path = Path(path or self.config_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)  # écriture atomique : pas de fichier à moitié écrit si Colab coupe
        return path

    def validate(self) -> List[str]:
        problems = []
        if self.adapter_strategy not in ("continue", "fresh"):
            problems.append("adapter_strategy doit valoir 'continue' ou 'fresh'.")
        if self.max_seq_len < 128:
            problems.append("max_seq_len doit être >= 128.")
        if not (0 < self.val_ratio < 0.5 and 0 < self.test_ratio < 0.5):
            problems.append("val_ratio et test_ratio doivent être dans ]0 ; 0.5[.")
        if self.compute_dtype not in ("auto", "bf16", "fp16"):
            problems.append("compute_dtype doit valoir 'auto', 'bf16' ou 'fp16'.")
        if self.lora_r <= 0 or self.lora_alpha <= 0:
            problems.append("lora_r et lora_alpha doivent être > 0.")
        return problems


_FIELD_TYPES = {f.name: f.type for f in dataclasses.fields(PipelineConfig)}


def _coerce(name: str, raw: str) -> Any:
    default = getattr(PipelineConfig(), name)
    if isinstance(default, bool):
        return raw.strip().lower() in ("1", "true", "yes", "oui", "on")
    if isinstance(default, int) and not isinstance(default, bool):
        return int(raw)
    if isinstance(default, float):
        return float(raw)
    if raw.strip().lower() in ("none", "null", ""):
        return None
    if raw.strip().startswith(("[", "{")):
        return json.loads(raw)
    return raw


def load_config(drive_root: Optional[str] = None, overrides: Optional[Dict[str, Any]] = None,
                use_saved: bool = True) -> PipelineConfig:
    """Défauts  <  fichier Drive persistant  <  variables SC_*  <  overrides explicites."""
    drive_root = drive_root or os.environ.get("SC_DRIVE_ROOT") or DEFAULT_DRIVE_ROOT
    values: Dict[str, Any] = {"drive_root": drive_root}

    saved_path = Path(drive_root) / CONFIG_FILENAME
    if use_saved and saved_path.exists():
        saved = json.loads(saved_path.read_text(encoding="utf-8"))
        values.update({k: v for k, v in saved.items() if k in _FIELD_TYPES and k != "drive_root"})

    for name in _FIELD_TYPES:
        env_val = os.environ.get(f"SC_{name.upper()}")
        if env_val is not None and name != "drive_root":
            values[name] = _coerce(name, env_val)

    if overrides:
        unknown = set(overrides) - set(_FIELD_TYPES)
        if unknown:
            raise KeyError(f"Paramètres inconnus : {sorted(unknown)}")
        values.update(overrides)

    cfg = PipelineConfig(**values)
    problems = cfg.validate()
    if problems:
        raise ValueError("Configuration invalide :\n- " + "\n- ".join(problems))
    return cfg


def ensure_drive_tree(cfg: PipelineConfig) -> Dict[str, str]:
    """Crée MyDrive/SmartCampusAI/{datasets,checkpoints,adapters,merged_model,gguf,evaluation,logs}."""
    created = {}
    for sub in DRIVE_SUBDIRS:
        p = cfg.root / sub
        p.mkdir(parents=True, exist_ok=True)
        created[sub] = str(p)
    return created
