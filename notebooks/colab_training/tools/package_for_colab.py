"""Crée l'archive à déposer sur Google Drive : MyDrive/SmartCampusAI/code/colab_training.zip

    python notebooks/colab_training/tools/package_for_colab.py [--all-datasets]

Contenu : code (smartcampus_ft, scripts), 7 notebooks, sources figées (data/processed : v1 + corpus + règles backend),
dataset par défaut (data/processed_v2_2), documentation. Les datasets v2 / v2.1 sont reconstruits au besoin
par le notebook 02 (options --all-datasets pour les inclure). Exclus : caches Python, résultats de tests.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

PIPE = Path(__file__).resolve().parent.parent
DEFAULT_OUT = PIPE.parent / "dist" / "colab_training.zip"
EXCLUDE_PARTS = {"__pycache__", ".pytest_cache", ".ipynb_checkpoints"}
OPTIONAL_DATASETS = {"processed_v2", "processed_v2_1"}
REQUIRED = [
    "smartcampus_ft/__init__.py", "smartcampus_ft/config.py", "smartcampus_ft/training.py",
    "build_dataset.py", "build_dataset_v2.py", "build_dataset_v21.py", "build_dataset_v22.py", "requirements.txt",
    "data/processed/backend_prompts.json", "data/processed/sources/corpus_rag_iit_isb.json",
    "data/processed/sources/eval_questions_sa32.json", "data/processed/dataset_stats.json",
    "data/processed_v2_2/train.jsonl", "data/processed_v2_2/validation.jsonl", "data/processed_v2_2/test.jsonl",
    "data/processed_v2_2/evaluation.jsonl", "data/orientation_probes.json",
] + [f"0{i}_{n}.ipynb" for i, n in enumerate(["environment_setup", "dataset_preparation", "model_loading",
                                              "qlora_training", "model_evaluation", "save_to_drive", "export_gguf"], 1)] + ["kaggle_05_model_evaluation.ipynb", "smartcampus_ft/kaggle_setup.py"]


def iter_files(all_datasets: bool):
    for p in sorted(PIPE.rglob("*")):
        rel = p.relative_to(PIPE)
        if not p.is_file() or EXCLUDE_PARTS & set(rel.parts) or p.suffix in (".pyc", ".pyo"):
            continue
        if not all_datasets and len(rel.parts) > 1 and rel.parts[0] == "data" and rel.parts[1] in OPTIONAL_DATASETS:
            continue
        if rel.parts[0] == "reports" and p.name.startswith("test_results"):
            continue
        yield p, rel


def build_zip(out: Path, all_datasets: bool = False) -> dict:
    out.parent.mkdir(parents=True, exist_ok=True)
    names = []
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for p, rel in iter_files(all_datasets):
            arc = f"colab_training/{rel.as_posix()}"
            zf.write(p, arc)
            names.append(rel.as_posix())
    missing = [r for r in REQUIRED if r not in names]
    if missing:
        raise RuntimeError(f"Archive incomplète, fichiers manquants : {missing}")
    with zipfile.ZipFile(out) as zf:
        bad = zf.testzip()
    if bad:
        raise RuntimeError(f"Archive corrompue : {bad}")
    return {"path": str(out), "files": len(names), "size_mb": round(out.stat().st_size / 1024**2, 2),
            "sha256": hashlib.sha256(out.read_bytes()).hexdigest()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--all-datasets", action="store_true")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # console Windows (cp1252)
    info = build_zip(args.out, args.all_datasets)
    print(f"✅ {info['path']}\n   {info['files']} fichiers, {info['size_mb']} Mo, sha256 {info['sha256'][:16]}…")
    print("À déposer dans Google Drive : MyDrive/SmartCampusAI/code/colab_training.zip")
    return info


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
