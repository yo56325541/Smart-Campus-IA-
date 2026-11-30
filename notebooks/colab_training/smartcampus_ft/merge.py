"""Fusion LoRA -> poids du modèle de base, shard par shard (mémoire maîtrisée).

Pourquoi pas `merge_and_unload()` ? Un 8B en bf16 pèse ~16,4 Go : il ne tient ni dans la RAM
du Colab gratuit (~12,7 Go) ni dans la VRAM d'un T4 (15 Go). Ici on ne charge qu'un fichier
`model-0000X-of-0000N.safetensors` à la fois et on applique W' = W + (alpha/r)·B·A en float32,
puis on réécrit le shard dans son dtype d'origine. Résultat numériquement équivalent à PEFT
(vérifié par tests/test_merge.py sur un petit Qwen3 aléatoire).
"""
from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

_LORA_KEY = re.compile(r"^(?:base_model\.model\.)?(?P<module>.+)\.lora_(?P<ab>[AB])(?:\.[\w-]+)?\.weight$")
WEIGHT_SUFFIXES = (".safetensors", ".bin", ".pt", ".pth", ".gguf")


def _load_adapter(adapter_dir: Path) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    from safetensors.torch import load_file

    adapter_dir = Path(adapter_dir)
    cfg = json.loads((adapter_dir / "adapter_config.json").read_text(encoding="utf-8"))
    if cfg.get("peft_type") != "LORA":
        raise ValueError(f"{adapter_dir} : peft_type={cfg.get('peft_type')} non pris en charge")
    if cfg.get("use_dora"):
        raise NotImplementedError("DoRA non pris en charge par la fusion shard par shard")
    if cfg.get("modules_to_save"):
        raise NotImplementedError(f"modules_to_save={cfg['modules_to_save']} non pris en charge")
    st = adapter_dir / "adapter_model.safetensors"
    if not st.exists():
        raise FileNotFoundError(f"{st} introuvable")
    return cfg, load_file(str(st))


def _pattern_value(module: str, patterns: Dict[str, Any], default):
    for pat, val in (patterns or {}).items():
        if re.match(rf"(.*\.)?{pat}$", module):
            return val
    return default


def collect_deltas(adapter_dirs: Sequence[Path]) -> Dict[str, List[Dict[str, Any]]]:
    """base_weight_key -> [{A, B, scale, fan_in_fan_out}] (plusieurs adaptateurs appliqués dans l'ordre)."""
    deltas: Dict[str, List[Dict[str, Any]]] = {}
    for adir in adapter_dirs:
        cfg, tensors = _load_adapter(adir)
        pairs: Dict[str, Dict[str, Any]] = {}
        for key, t in tensors.items():
            m = _LORA_KEY.match(key)
            if not m:
                if "lora_" in key or "magnitude" in key:
                    raise ValueError(f"Clé d'adaptateur non reconnue : {key}")
                continue
            pairs.setdefault(m.group("module"), {})[m.group("ab")] = t
        for module, ab in pairs.items():
            if set(ab) != {"A", "B"}:
                raise ValueError(f"Paire LoRA incomplète pour {module}")
            r = ab["A"].shape[0]
            alpha = _pattern_value(module, cfg.get("alpha_pattern"), cfg["lora_alpha"])
            scale = alpha / math.sqrt(r) if cfg.get("use_rslora") else alpha / r
            deltas.setdefault(f"{module}.weight", []).append(
                {"A": ab["A"], "B": ab["B"], "scale": scale, "fan_in_fan_out": bool(cfg.get("fan_in_fan_out"))})
    return deltas


def merge_shardwise(base_dir: Path, adapter_dirs: Sequence[Path], out_dir: Path,
                    tokenizer_dir: Path | None = None) -> Dict[str, Any]:
    import torch
    from safetensors import safe_open
    from safetensors.torch import save_file

    base_dir, out_dir = Path(base_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    deltas = collect_deltas([Path(a) for a in adapter_dirs])
    index_path = base_dir / "model.safetensors.index.json"
    shards = sorted(set(json.loads(index_path.read_text())["weight_map"].values())) if index_path.exists() \
        else ["model.safetensors"]

    merged, pending = 0, set(deltas)
    for shard in shards:
        tensors, metadata = {}, None
        with safe_open(str(base_dir / shard), framework="pt") as fh:
            metadata = fh.metadata()
            for k in fh.keys():
                tensors[k] = fh.get_tensor(k)
        for k in list(tensors):
            if k not in deltas:
                continue
            w = tensors[k]
            wf = w.to(torch.float32)
            for d in deltas[k]:
                delta = d["B"].to(torch.float32) @ d["A"].to(torch.float32)
                wf += d["scale"] * (delta.T if d["fan_in_fan_out"] else delta)
            tensors[k] = wf.to(w.dtype).contiguous()
            merged += 1
            pending.discard(k)
        save_file(tensors, str(out_dir / shard), metadata=metadata or {"format": "pt"})
        del tensors
        print(f"  shard fusionné : {shard}")

    if pending:
        raise RuntimeError(f"{len(pending)} poids LoRA sans correspondance dans le modèle de base, ex. {sorted(pending)[:3]}")

    for f in base_dir.iterdir():
        if f.is_file() and not f.name.endswith(WEIGHT_SUFFIXES):
            shutil.copy2(f, out_dir / f.name)
    if index_path.exists():
        shutil.copy2(index_path, out_dir / index_path.name)
    if tokenizer_dir:  # tokenizer / chat template utilisés à l'entraînement
        for f in Path(tokenizer_dir).iterdir():
            if f.is_file() and (f.name.startswith(("tokenizer", "special_tokens", "vocab", "merges", "added_tokens"))
                                or f.name == "chat_template.jinja"):
                shutil.copy2(f, out_dir / f.name)
    report = {"base_dir": str(base_dir), "adapters": [str(a) for a in adapter_dirs], "merged_tensors": merged,
              "shards": len(shards), "out_dir": str(out_dir)}
    (out_dir / "merge_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
