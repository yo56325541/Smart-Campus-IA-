"""Exécution du notebook 05 sur Kaggle (sans Google Drive).

Entrées attendues dans /kaggle/input (un « Dataset » Kaggle créé par l'utilisateur), sous forme d'archives .zip
ou de dossiers déjà décompressés par Kaggle :
- le code : colab_training.zip (ou un dossier contenant smartcampus_ft/) ;
- l'adaptateur entraîné : <run>-adapter.zip créé par le notebook 06 (ou le dossier adapters/<run>/ téléchargé
  depuis Drive). Il contient training_metadata.json, qui embarque la configuration complète de l'entraînement.

`stage_kaggle_inputs` reconstitue dans /kaggle/working/SmartCampusAI la même arborescence que sur Drive
(pipeline_config.json + adapters/<run>/), pour que les cellules du notebook 05 s'exécutent sans modification.
"""
from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional


def walk_files(root: Path):
    """Comme rglob("*"), mais suit les liens symboliques (Kaggle monte /kaggle/input/<dataset> ainsi)."""
    import os

    for d, _, files in os.walk(root, followlinks=True):
        for f in files:
            yield Path(d) / f


def _extract_zips(input_dir: Path, dest: Path) -> List[Path]:
    """Décompresse chaque .zip trouvé (Kaggle peut aussi les avoir déjà décompressés)."""
    out = []
    for z in sorted(p for p in walk_files(input_dir) if p.suffix == ".zip" and "colab_training" not in p.name):
        target = dest / z.stem
        if not target.exists():
            with zipfile.ZipFile(z) as zf:
                zf.extractall(target)
        out.append(target)
    return out


def find_code_dir(*roots: Path) -> Optional[Path]:
    for root in roots:
        if not root.exists():
            continue
        for p in sorted(walk_files(root)):
            if p.name == "__init__.py" and p.parent.name == "smartcampus_ft":
                return p.parent.parent
    return None


def _adapter_candidates(roots: List[Path]) -> List[Dict[str, Any]]:
    found = []
    for root in roots:
        if not root.exists():
            continue
        for cfg_file in sorted(p for p in walk_files(root) if p.name == "adapter_config.json"):
            d = cfg_file.parent
            if not (d / "adapter_model.safetensors").exists():
                continue
            meta_file = d / "training_metadata.json"
            meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}
            run = (meta.get("pipeline_config") or {}).get("run_name") or d.name
            found.append({"dir": d, "run_name": run, "meta": meta, "smoke": run.endswith("-smoke")})
    return found


def stage_kaggle_inputs(input_dir: Path = Path("/kaggle/input"), work_dir: Path = Path("/kaggle/working"),
                        run_name: str = "", allow_smoke: bool = False) -> Dict[str, Any]:
    """Prépare /kaggle/working/SmartCampusAI comme un Drive. Renvoie drive_root, run_name, adapter_dir."""
    input_dir, work_dir = Path(input_dir), Path(work_dir)
    unpacked = work_dir / "_inputs_unpacked"
    _extract_zips(input_dir, unpacked)
    cands = _adapter_candidates([input_dir, unpacked])
    if run_name:
        cands = [c for c in cands if c["run_name"] == run_name]
    elif not allow_smoke:
        full = [c for c in cands if not c["smoke"]]
        if not full and cands:
            raise SystemExit("⛔ Seul l'adaptateur du smoke test (10 étapes) a été trouvé. Ajoutez l'archive "
                             "<run>-adapter.zip de l'entraînement complet (créée par le notebook 06), "
                             "ou mettez ALLOW_SMOKE = True pour tester le notebook uniquement.")
        cands = full
    if not cands:
        raise SystemExit("⛔ Adaptateur entraîné introuvable dans /kaggle/input. Ajoutez en entrée l'archive "
                         "smartcampus-derja-qwen3-4b-v1-adapter.zip (créée par le notebook 06 dans "
                         "MyDrive/SmartCampusAI/adapters/).")
    if len({c["run_name"] for c in cands}) > 1:
        raise SystemExit(f"⛔ Plusieurs adaptateurs trouvés : {sorted({c['run_name'] for c in cands})}. "
                         "Précisez RUN_NAME.")
    chosen = cands[0]
    saved_cfg = dict(chosen["meta"].get("pipeline_config") or {})
    if not saved_cfg.get("model_id"):
        raise SystemExit("⛔ training_metadata.json absent ou incomplet dans l'adaptateur : impossible de savoir "
                         "sur quel modèle il a été entraîné.")
    drive_root = work_dir / "SmartCampusAI"
    run = chosen["run_name"]
    adapter_dir = drive_root / "adapters" / run
    if adapter_dir.exists():
        shutil.rmtree(adapter_dir)
    shutil.copytree(chosen["dir"], adapter_dir)
    saved_cfg["drive_root"] = str(drive_root)
    saved_cfg["run_name"] = run
    saved_cfg.setdefault("extra", {})
    if isinstance(saved_cfg["extra"], dict):
        saved_cfg["extra"].pop("max_steps", None)
    (drive_root / "pipeline_config.json").write_text(json.dumps(saved_cfg, ensure_ascii=False, indent=2),
                                                     encoding="utf-8")
    return {"drive_root": str(drive_root), "run_name": run, "adapter_dir": str(adapter_dir),
            "model_id": saved_cfg.get("model_id"), "smoke": chosen["smoke"]}
