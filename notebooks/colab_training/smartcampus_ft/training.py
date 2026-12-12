"""Chargement QLoRA, entraînement réel des adaptateurs LoRA, checkpoints Drive et reprise.

Choix techniques (documentés dans le README) :
- `transformers.Trainer` + masquage explicite des labels (chat_format.py) plutôt que `trl.SFTTrainer` :
  le comportement ne dépend pas des renommages fréquents de l'API TRL, et le masquage est testé.
  TRL reste installé (requirements) pour qui préfère SFTTrainer.
- Les checkpoints sont écrits DIRECTEMENT sur Google Drive (save_steps) -> reprise après déconnexion.
- Un checkpoint incomplet (coupure pendant l'écriture) est détecté et écarté avant la reprise.
"""
from __future__ import annotations

import inspect
import json
import math
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .chat_format import CausalLMCollator, encode_example
from .config import PipelineConfig
from .gpu import free_cuda_memory, is_oom

LORA_TARGET_CANDIDATES = ("q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj")


# ---------------------------------------------------------------------------
# Utilitaires de compatibilité de versions
# ---------------------------------------------------------------------------
def _accepts(fn, name: str) -> bool:
    try:
        return name in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False


def dtype_kwargs(torch_dtype) -> Dict[str, Any]:
    """transformers >= 4.56 : `dtype=` ; versions antérieures : `torch_dtype=`."""
    import transformers
    from packaging import version

    key = "dtype" if version.parse(transformers.__version__) >= version.parse("4.56.0") else "torch_dtype"
    return {key: torch_dtype}


def collect_versions() -> Dict[str, str]:
    out = {}
    for mod in ("torch", "transformers", "peft", "trl", "bitsandbytes", "accelerate", "datasets", "huggingface_hub"):
        try:
            out[mod] = __import__(mod).__version__
        except Exception:
            out[mod] = "absent"
    return out


# ---------------------------------------------------------------------------
# Tokenizer & modèle
# ---------------------------------------------------------------------------
def load_tokenizer(cfg: PipelineConfig, token: Optional[str]):
    from transformers import AutoTokenizer

    tok_id = cfg.tokenizer_id or (cfg.model_id if cfg.is_adapter else (cfg.base_model_id or cfg.model_id))
    revision = cfg.model_revision if tok_id == cfg.model_id else None
    try:
        tok = AutoTokenizer.from_pretrained(tok_id, token=token, revision=revision)
    except Exception:
        if not cfg.base_model_id or tok_id == cfg.base_model_id:
            raise
        tok_id = cfg.base_model_id
        tok = AutoTokenizer.from_pretrained(tok_id, token=token)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    tok.padding_side = "right"
    if not getattr(tok, "chat_template", None):
        raise ValueError(f"Le tokenizer {tok_id} n'a pas de chat_template : fine-tuning conversationnel impossible.")
    return tok, tok_id


def load_quantized_model(cfg: PipelineConfig, token: Optional[str], compute_dtype: str):
    import torch
    from transformers import AutoModelForCausalLM, BitsAndBytesConfig

    tdtype = torch.bfloat16 if compute_dtype == "bf16" else torch.float16
    bnb = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type=cfg.bnb_4bit_quant_type,
        bnb_4bit_use_double_quant=cfg.bnb_4bit_use_double_quant,
        bnb_4bit_compute_dtype=tdtype,
    )
    base_id = cfg.base_model_id if cfg.is_adapter else cfg.model_id
    revision = None if cfg.is_adapter else cfg.model_revision
    model = AutoModelForCausalLM.from_pretrained(
        base_id, quantization_config=bnb, device_map={"": 0}, attn_implementation="sdpa",
        token=token, revision=revision, **dtype_kwargs(tdtype),
    )
    model.config.use_cache = False
    return model


def detect_lora_targets(model) -> List[str]:
    found = set()
    for name, module in model.named_modules():
        leaf = name.rsplit(".", 1)[-1]
        if leaf in LORA_TARGET_CANDIDATES and hasattr(module, "weight"):
            found.add(leaf)
    if not found:
        raise ValueError("Aucun module d'attention/MLP standard trouvé : renseigner lora_target_modules.")
    return sorted(found)


def attach_lora(model, cfg: PipelineConfig, token: Optional[str]) -> Tuple[Any, Dict[str, Any]]:
    """Prépare le modèle 4-bit et attache un adaptateur ENTRAÎNABLE (poursuite ou nouveau)."""
    import torch
    from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training

    kwargs = {"use_gradient_checkpointing": cfg.gradient_checkpointing}
    if _accepts(prepare_model_for_kbit_training, "gradient_checkpointing_kwargs"):
        kwargs["gradient_checkpointing_kwargs"] = {"use_reentrant": False}
    model = prepare_model_for_kbit_training(model, **kwargs)

    info: Dict[str, Any] = {"strategy": cfg.adapter_strategy}
    if cfg.is_adapter and cfg.adapter_strategy == "continue":
        model = PeftModel.from_pretrained(model, cfg.model_id, revision=cfg.model_revision, is_trainable=True,
                                          token=token)
        pc = model.peft_config["default"]
        info.update(source=cfg.model_id, r=pc.r, lora_alpha=pc.lora_alpha, lora_dropout=pc.lora_dropout,
                    target_modules=sorted(pc.target_modules))
        if (pc.r, pc.lora_alpha) != (cfg.lora_r, cfg.lora_alpha):
            info["note"] = (f"L'adaptateur existant impose r={pc.r}, alpha={pc.lora_alpha} "
                            f"(demandé : r={cfg.lora_r}, alpha={cfg.lora_alpha}).")
    else:
        targets = cfg.lora_target_modules if cfg.lora_target_modules != "auto" else detect_lora_targets(model)
        lcfg = LoraConfig(r=cfg.lora_r, lora_alpha=cfg.lora_alpha, lora_dropout=cfg.lora_dropout, bias="none",
                          task_type="CAUSAL_LM", target_modules=list(targets))
        model = get_peft_model(model, lcfg)
        info.update(source="nouvel adaptateur", r=cfg.lora_r, lora_alpha=cfg.lora_alpha,
                    lora_dropout=cfg.lora_dropout, target_modules=list(targets))

    # Les poids entraînables doivent être en fp32 (sinon GradScaler fp16 échoue : "unscale FP16 gradients")
    for p in model.parameters():
        if p.requires_grad and p.dtype != torch.float32:
            p.data = p.data.float()
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    if trainable == 0:
        raise RuntimeError("Aucun paramètre entraînable : l'adaptateur n'a pas été attaché correctement.")
    info.update(trainable_params=trainable, total_params=total, trainable_pct=round(100 * trainable / total, 4))
    return model, info


def snapshot_lora(model) -> Dict[str, Any]:
    return {n: p.detach().float().cpu().clone() for n, p in model.named_parameters() if p.requires_grad}


def lora_delta(before: Dict[str, Any], model) -> Dict[str, float]:
    """Preuve que l'entraînement a réellement modifié les poids LoRA."""
    import torch

    num = den = 0.0
    changed = 0
    for n, p in model.named_parameters():
        if n in before:
            d = (p.detach().float().cpu() - before[n])
            num += float(torch.sum(d * d))
            den += float(torch.sum(before[n] * before[n]))
            changed += int(torch.any(d != 0))
    return {"l2_delta": math.sqrt(num), "relative_delta": math.sqrt(num) / (math.sqrt(den) + 1e-12),
            "tensors_changed": changed, "tensors_total": len(before)}


# ---------------------------------------------------------------------------
# Données
# ---------------------------------------------------------------------------
class EncodedDataset:
    def __init__(self, items: List[Dict[str, Any]]):
        self.items = items

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        it = self.items[i]
        return {"input_ids": it["input_ids"], "attention_mask": it["attention_mask"], "labels": it["labels"]}


def encode_split(tokenizer, examples: Sequence[Dict[str, Any]], max_len: int, enable_thinking: bool):
    kept, dropped, modes = [], [], {}
    for ex in examples:
        enc = encode_example(tokenizer, ex["messages"], max_len, enable_thinking)
        if enc is None:
            dropped.append(ex["id"])
            continue
        enc["id"], enc["language"] = ex["id"], ex["language"]
        modes[enc["template_mode"]] = modes.get(enc["template_mode"], 0) + 1
        kept.append(enc)
    return EncodedDataset(kept), {"kept": len(kept), "dropped_too_long": dropped, "template_modes": modes}


# ---------------------------------------------------------------------------
# Checkpoints & reprise
# ---------------------------------------------------------------------------
def _checkpoint_valid(path: Path) -> bool:
    state = path / "trainer_state.json"
    weights = [path / "adapter_model.safetensors", path / "adapter_model.bin"]
    try:
        json.loads(state.read_text(encoding="utf-8"))
    except Exception:
        return False
    return any(w.exists() and w.stat().st_size > 0 for w in weights) and \
        any((path / f).exists() for f in ("optimizer.pt", "optimizer.bin"))


def find_last_valid_checkpoint(out_dir: Path, quarantine: bool = True) -> Optional[str]:
    out_dir = Path(out_dir)
    if not out_dir.exists():
        return None
    ckpts = sorted((p for p in out_dir.glob("checkpoint-*") if p.is_dir() and p.name.split("-")[-1].isdigit()),
                   key=lambda p: int(p.name.split("-")[-1]), reverse=True)
    for p in ckpts:
        if _checkpoint_valid(p):
            return str(p)
        if quarantine:  # écriture interrompue : on l'écarte sans la supprimer
            target = p.with_name(f"corrupt-{p.name}-{int(time.time())}")
            os.replace(p, target)
            print(f"⚠️ Checkpoint incomplet écarté : {p.name} -> {target.name}")
    return None


def make_training_args(cfg: PipelineConfig, out_dir: Path, compute_dtype: str, bs: int, accum: int):
    from transformers import TrainingArguments

    kw = dict(
        output_dir=str(out_dir), run_name=cfg.run_name, num_train_epochs=cfg.num_train_epochs,
        per_device_train_batch_size=bs, per_device_eval_batch_size=cfg.per_device_eval_batch_size,
        gradient_accumulation_steps=accum, learning_rate=cfg.learning_rate,
        lr_scheduler_type=cfg.lr_scheduler_type, warmup_ratio=cfg.warmup_ratio, weight_decay=cfg.weight_decay,
        max_grad_norm=cfg.max_grad_norm, optim=cfg.optim, logging_steps=cfg.logging_steps,
        save_strategy="steps", save_steps=cfg.save_steps, save_total_limit=cfg.save_total_limit,
        eval_steps=cfg.eval_steps, fp16=compute_dtype == "fp16", bf16=compute_dtype == "bf16",
        gradient_checkpointing=cfg.gradient_checkpointing, gradient_checkpointing_kwargs={"use_reentrant": False},
        report_to="none", seed=cfg.seed, data_seed=cfg.seed, remove_unused_columns=False,
        prediction_loss_only=True, save_safetensors=True, logging_first_step=True, dataloader_pin_memory=True,
    )
    if cfg.extra.get("max_steps"):  # essai rapide (smoke test) : limite le nombre d'étapes
        kw["max_steps"] = int(cfg.extra["max_steps"])
    params = inspect.signature(TrainingArguments.__init__).parameters
    kw["eval_strategy" if "eval_strategy" in params else "evaluation_strategy"] = "steps"
    if "warmup_ratio" not in params and 0 < cfg.warmup_ratio < 1:
        kw["warmup_steps"] = cfg.warmup_ratio  # transformers >= 5 : un flottant < 1 est interprété comme ratio
    dropped = sorted(k for k in kw if k not in params)
    if "warmup_ratio" in dropped and "warmup_steps" in kw:
        dropped.remove("warmup_ratio")  # remplacé, pas perdu
    return TrainingArguments(**{k: v for k, v in kw.items() if k in params}), dropped


def make_drive_log_callback(log_path: Path):
    from transformers import TrainerCallback

    class DriveLogCallback(TrainerCallback):
        """Journal JSONL sur Drive à chaque log + suivi mémoire GPU."""

        def on_log(self, args, state, control, logs=None, **kwargs):
            import torch

            rec = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "step": state.global_step,
                   "epoch": round(state.epoch or 0, 4), **(logs or {})}
            if torch.cuda.is_available():
                rec["gpu_mem_gb"] = round(torch.cuda.max_memory_allocated() / 1024**3, 2)
            with open(log_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

        def on_save(self, args, state, control, **kwargs):
            with open(log_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"event": "checkpoint_saved", "step": state.global_step,
                                     "time": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")

    return DriveLogCallback()


class NonFiniteLossError(RuntimeError):
    pass


def make_nan_guard_callback(log_path: Path, patience: int = 2):
    """Arrête l'entraînement si la loss devient NaN/inf (risque réel en FP16 sur T4 avec un modèle entraîné en BF16)."""
    from transformers import TrainerCallback

    class NanGuardCallback(TrainerCallback):
        def __init__(self):
            self.bad = 0
            self.triggered = False

        def on_log(self, args, state, control, logs=None, **kwargs):
            loss = (logs or {}).get("loss", (logs or {}).get("eval_loss"))
            if loss is None:
                return
            if not math.isfinite(float(loss)):
                self.bad += 1
                if self.bad >= patience:
                    self.triggered = True
                    control.should_training_stop = True
                    with open(log_path, "a", encoding="utf-8") as fh:
                        fh.write(json.dumps({"event": "nan_guard_stop", "step": state.global_step}) + "\n")
            else:
                self.bad = 0

    return NanGuardCallback()


def sanity_forward(model, tokenizer, examples, max_len: int, enable_thinking: bool = False, n: int = 2) -> List[float]:
    """Forward réel sur quelques exemples : vérifie que la loss est finie AVANT de lancer l'entraînement
    (détecte un débordement FP16 dès le chargement)."""
    import torch

    losses = []
    device = next(model.parameters()).device
    model.eval()
    for ex in examples:
        enc = encode_example(tokenizer, ex["messages"], max_len, enable_thinking)
        if enc is None:
            continue
        with torch.no_grad():
            out = model(input_ids=torch.tensor([enc["input_ids"]], device=device),
                        labels=torch.tensor([enc["labels"]], device=device))
        losses.append(float(out.loss))
        if len(losses) >= n:
            break
    model.train()
    if not losses:
        raise RuntimeError("Aucun exemple ne tient dans max_len pour le test de forward.")
    if not all(math.isfinite(l) for l in losses):
        raise NonFiniteLossError(f"Loss non finie au forward initial ({losses}) : probable débordement FP16. "
                                 "Ne pas forcer l'entraînement. Options (aucune n'est appliquée automatiquement) : "
                                 "GPU BF16 (L4/A100), ou MODEL_ID = 'Qwen/Qwen3-4B' dans le notebook 03.")
    return losses


def smoke_report_path(cfg: PipelineConfig) -> Path:
    """Emplacement du rapport du smoke test associé à un run (run principal ou run « -smoke »)."""
    run = cfg.run_name if cfg.run_name.endswith("-smoke") else f"{cfg.run_name}-smoke"
    return cfg.root / "logs" / run / "smoke_report.json"


def write_smoke_report(cfg: PipelineConfig, data: Dict[str, Any]) -> Dict[str, Any]:
    failures = []
    if (data.get("steps_done") or 0) < (data.get("steps_requested") or 1):
        failures.append("nombre d'étapes inférieur à la demande")
    for key in ("train_loss", "eval_loss"):
        v = data.get(key)
        if v is None or not math.isfinite(float(v)):
            failures.append(f"{key} absente ou non finie")
    if not data.get("initial_losses") or not all(math.isfinite(float(l)) for l in data["initial_losses"]):
        failures.append("loss initiale non finie")
    if not data.get("lora_tensors_changed"):
        failures.append("poids LoRA inchangés")
    if not data.get("checkpoint"):
        failures.append("aucun checkpoint valide sur Drive")
    if not data.get("adapter_saved"):
        failures.append("adaptateur non sauvegardé")
    report = {**data, "passed": not failures, "failures": failures, "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
    path = smoke_report_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return report


def check_full_training_allowed(cfg: PipelineConfig, confirmed: bool, require_smoke: bool = True) -> Dict[str, Any]:
    """Le MODE 2 (entraînement complet) n'est jamais lancé sans confirmation explicite ni smoke test réussi
    avec le même modèle et le même dataset."""
    if not confirmed:
        return {"allowed": False, "reason": "CONFIRM_FULL_TRAINING = False (validation explicite requise)."}
    if not require_smoke:
        return {"allowed": True, "reason": "smoke test non exigé (REQUIRE_SMOKE_PASS = False)"}
    path = smoke_report_path(cfg)
    if not path.exists():
        return {"allowed": False, "reason": f"aucun smoke test trouvé ({path}) : lancer d'abord SMOKE_TEST_STEPS = 10."}
    rep = json.loads(path.read_text(encoding="utf-8"))
    if not rep.get("passed"):
        return {"allowed": False, "reason": f"le smoke test a échoué : {rep.get('failures')}"}
    if rep.get("model_id") != cfg.model_id:
        return {"allowed": False, "reason": f"smoke test fait avec {rep.get('model_id')}, modèle actuel {cfg.model_id}."}
    if not str(rep.get("dataset_dir", "")).endswith(cfg.dataset_dir_name):
        return {"allowed": False, "reason": "smoke test fait sur un autre dataset : le relancer."}
    return {"allowed": True, "reason": f"smoke test réussi le {rep.get('time')}", "smoke": {
        k: rep.get(k) for k in ("vram_max_gb", "seconds_per_step", "projection", "compute_dtype", "gpu")}}


def project_duration(seconds_per_step: float, n_train: int, batch_size: int, grad_accum: int, epochs: float,
                     session_hours: float = 4.0) -> Dict[str, Any]:
    """Projection (extrapolation linéaire d'un essai court) — pas une mesure de l'entraînement complet."""
    steps = math.ceil(n_train / (batch_size * grad_accum) * epochs)
    total_h = steps * seconds_per_step / 3600
    return {"seconds_per_step": round(seconds_per_step, 1), "total_steps": steps, "estimated_hours": round(total_h, 2),
            "estimated_sessions": max(1, math.ceil(total_h / session_hours)),
            "note": f"Sessions Colab de ~{session_hours} h supposées ; la reprise par checkpoint couvre les coupures."}


def train_with_recovery(model, tokenizer, cfg: PipelineConfig, train_examples, val_examples, *, compute_dtype: str,
                        batch_size: int, grad_accum: int, max_len: int, resume: bool = True):
    """Lance trainer.train() ; en cas de CUDA OOM, réduit la charge et reprend au dernier checkpoint.
    Pendant l'entraînement, l'évaluation porte sur un sous-ensemble stratifié de la validation
    (`train_eval_subset`) ; la validation complète est faite dans le notebook 05."""
    from transformers import Trainer

    from .evaluation import stratified_sample

    if cfg.train_eval_subset:
        val_examples = stratified_sample(val_examples, cfg.train_eval_subset, seed=cfg.seed)

    out_dir = cfg.checkpoints_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg.logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = cfg.logs_dir / "train_log.jsonl"
    history: List[Dict[str, Any]] = []
    attempt = 0
    while True:
        train_ds, train_rep = encode_split(tokenizer, train_examples, max_len, cfg.enable_thinking)
        val_ds, val_rep = encode_split(tokenizer, val_examples, max_len, cfg.enable_thinking)
        if len(train_ds) == 0:
            raise RuntimeError(f"Aucun exemple d'entraînement ne tient dans max_len={max_len}.")
        args, ignored = make_training_args(cfg, out_dir, compute_dtype, batch_size, grad_accum)
        nan_guard = make_nan_guard_callback(log_path)
        trainer = Trainer(model=model, args=args, train_dataset=train_ds, eval_dataset=val_ds,
                          data_collator=CausalLMCollator(tokenizer.pad_token_id),
                          callbacks=[make_drive_log_callback(log_path), nan_guard])
        ckpt = find_last_valid_checkpoint(out_dir) if resume else None
        attempt_info = {"attempt": attempt, "batch_size": batch_size, "grad_accum": grad_accum, "max_len": max_len,
                        "resume_from": ckpt, "train_kept": train_rep["kept"],
                        "train_dropped": len(train_rep["dropped_too_long"]), "val_kept": val_rep["kept"],
                        "ignored_args": ignored}
        history.append(attempt_info)
        print("▶️ Lancement :", json.dumps(attempt_info, ensure_ascii=False))
        try:
            result = trainer.train(resume_from_checkpoint=ckpt)
            if nan_guard.triggered:
                raise NonFiniteLossError("Loss NaN/inf pendant l'entraînement : arrêt. Réduire learning_rate "
                                         "(ex. 1e-4), vérifier le dataset, ou utiliser un GPU BF16.")
            return trainer, result, {"attempts": history, "train_report": train_rep, "val_report": val_rep,
                                     "final_max_len": max_len, "final_batch_size": batch_size,
                                     "final_grad_accum": grad_accum}
        except KeyboardInterrupt:
            emergency = cfg.adapter_dir.parent / f"{cfg.run_name}-interrupted"
            trainer.model.save_pretrained(str(emergency))
            print(f"⏸️ Interruption : adaptateur courant sauvegardé dans {emergency}. "
                  "Relancer la cellule pour reprendre depuis le dernier checkpoint.")
            raise
        except Exception as exc:  # noqa: BLE001
            if not is_oom(exc) or attempt >= cfg.max_oom_retries:
                raise
            attempt += 1
            del trainer
            model.zero_grad(set_to_none=True)
            free_cuda_memory()
            if batch_size > 1:
                batch_size //= 2
                grad_accum *= 2
            else:
                max_len = max(256, int(max_len * 0.75) // 64 * 64)
            print(f"⚠️ CUDA OOM — nouvel essai {attempt}/{cfg.max_oom_retries} avec batch={batch_size}, "
                  f"accum={grad_accum}, max_len={max_len} (reprise au dernier checkpoint valide).")


# ---------------------------------------------------------------------------
# Sauvegardes finales
# ---------------------------------------------------------------------------
def save_final_artifacts(model, tokenizer, cfg: PipelineConfig, metadata: Dict[str, Any], token: Optional[str]) -> Path:
    from transformers import AutoConfig

    out = cfg.adapter_dir
    out.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(out), safe_serialization=True)
    tokenizer.save_pretrained(str(out))
    base_id = cfg.base_model_id if cfg.is_adapter else cfg.model_id
    AutoConfig.from_pretrained(base_id, token=token).save_pretrained(str(out / "base_model_config"))
    meta = {"pipeline_config": cfg.to_dict(), "versions": collect_versions(),
            "saved_at": time.strftime("%Y-%m-%dT%H:%M:%S"), **metadata}
    (out / "training_metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2, default=str),
                                                encoding="utf-8")
    return out


def plot_losses(log_history: List[Dict[str, Any]], path: Path) -> Optional[Path]:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    tr = [(h["step"], h["loss"]) for h in log_history if "loss" in h and "step" in h]
    ev = [(h["step"], h["eval_loss"]) for h in log_history if "eval_loss" in h and "step" in h]
    if not tr and not ev:
        return None
    fig, ax = plt.subplots(figsize=(8, 4.5))
    if tr:
        ax.plot(*zip(*tr), label="loss entraînement", color="#2a6fdb")
    if ev:
        ax.plot(*zip(*ev), label="loss validation", color="#d9622b", marker="o")
    ax.set_xlabel("étape d'optimisation")
    ax.set_ylabel("loss (tokens de réponse uniquement)")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path
