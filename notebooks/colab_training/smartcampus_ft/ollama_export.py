"""Génération du Modelfile Ollama et estimation de faisabilité sur le PC local."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

# Template Go pour un GGUF Qwen3 fusionné, aligné sur l'entraînement (mode « non-thinking » :
# bloc <think> vide pré-rempli, exactement comme apply_chat_template(..., enable_thinking=False)).
QWEN3_NOTHINK_TEMPLATE = '''{{- if .System }}<|im_start|>system
{{ .System }}<|im_end|>
{{ end }}
{{- range $i, $_ := .Messages }}
{{- $last := eq (len (slice $.Messages $i)) 1 -}}
{{- if eq .Role "user" }}<|im_start|>user
{{ .Content }}<|im_end|>
{{ else if eq .Role "assistant" }}<|im_start|>assistant
{{ .Content }}{{ if not $last }}<|im_end|>
{{ end }}
{{- end }}
{{- if and $last (ne .Role "assistant") }}<|im_start|>assistant
<think>

</think>

{{ end }}
{{- end }}'''

DEFAULT_SYSTEM = ("Tu es SmartCampus AI, assistant d'orientation de l'IIT et de l'ISB (Sfax). Réponds uniquement à partir "
                  "des documents officiels fournis, cite tes sources et n'invente jamais de frais, dates ou conditions.")


def render_modelfile(from_ref: str, adapter: Optional[str] = None, *, template: Optional[str] = QWEN3_NOTHINK_TEMPLATE,
                     system: Optional[str] = DEFAULT_SYSTEM, num_ctx: int = 4096, temperature: float = 0.2,
                     top_p: float = 0.9, repeat_penalty: float = 1.05) -> str:
    lines = [f"FROM {from_ref}"]
    if adapter:
        lines.append(f"ADAPTER {adapter}")
    if template:
        lines.append(f'TEMPLATE """{template}"""')
    if system:
        lines.append(f'SYSTEM """{system}"""')
    lines += [
        f"PARAMETER num_ctx {num_ctx}",
        f"PARAMETER temperature {temperature}",
        f"PARAMETER top_p {top_p}",
        f"PARAMETER repeat_penalty {repeat_penalty}",
        'PARAMETER stop "<|im_end|>"',
        'PARAMETER stop "<|endoftext|>"',
    ]
    return "\n".join(lines) + "\n"


def validate_modelfile(text: str) -> List[str]:
    problems = []
    if not re.search(r"^FROM \S+", text, re.M):
        problems.append("Instruction FROM manquante")
    if text.count('"""') % 2:
        problems.append("Guillemets triples non appariés")
    if "TEMPLATE" in text and "<|im_start|>assistant" not in text:
        problems.append("TEMPLATE sans tour assistant")
    return problems


def kv_cache_gb(num_ctx: int, n_layers: int = 36, n_kv_heads: int = 8, head_dim: int = 128, bytes_per: int = 2) -> float:
    """KV cache fp16 : 2 (K,V) × couches × têtes KV × dim × contexte. Valeurs par défaut = Qwen3-8B."""
    return 2 * n_layers * n_kv_heads * head_dim * bytes_per * num_ctx / 1024**3


def assess_local_feasibility(model_file_gb: float, ram_gb: float = 8.0, vram_gb: float = 4.0, num_ctx: int = 4096,
                             os_and_apps_gb: float = 4.5, n_layers: int = 36) -> Dict[str, Any]:
    """Estimation (pas une mesure) de la mémoire nécessaire pour servir le modèle avec Ollama."""
    kv = kv_cache_gb(num_ctx, n_layers=n_layers)
    overhead = 0.6  # buffers de calcul llama.cpp + runtime
    need = model_file_gb + kv + overhead
    usable_vram = max(0.0, vram_gb - 0.5)
    usable_ram = max(0.0, ram_gb - os_and_apps_gb)
    available = usable_vram + usable_ram
    gpu_fraction = min(1.0, usable_vram / need) if need else 0
    if need <= usable_vram:
        verdict = "OK : le modèle tient entièrement en VRAM."
    elif need <= available * 0.85:
        verdict = (f"POSSIBLE MAIS LENT : ~{gpu_fraction:.0%} des couches sur GPU, le reste sur CPU/RAM. "
                   "Prévoir quelques tokens/s.")
    elif need <= available:
        verdict = ("TRÈS RISQUÉ : marge mémoire quasi nulle ; swap probable, surtout avec PostgreSQL, "
                   "le backend et le frontend lancés en même temps.")
    else:
        verdict = "NON RECOMMANDÉ : mémoire insuffisante ; utiliser un modèle plus petit (Qwen3-4B / 1.7B) ou un serveur distant."
    return {"model_file_gb": round(model_file_gb, 2), "kv_cache_gb": round(kv, 2), "overhead_gb": overhead,
            "estimated_need_gb": round(need, 2), "usable_vram_gb": usable_vram, "usable_ram_gb": usable_ram,
            "gpu_layer_fraction": round(gpu_fraction, 2), "verdict": verdict, "num_ctx": num_ctx}


def ollama_commands(model_name: str, modelfile_name: str = "Modelfile") -> List[str]:
    return [
        f"ollama create {model_name} -f {modelfile_name}",
        "ollama list",
        f'ollama run {model_name} "Chnowa el chourout bech nodkhol el licence informatique fel IIT ?"',
    ]


def file_size_gb(path: Path) -> float:
    return Path(path).stat().st_size / 1024**3
