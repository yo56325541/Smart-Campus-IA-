"""Analyse statique des notebooks Colab (sans les exécuter).

Pour chaque notebook, en suivant l'ordre des cellules :
- syntaxe de chaque cellule (magics `%` / `!` neutralisées) ;
- noms utilisés avant d'avoir été définis dans une cellule précédente ou la cellule courante ;
- attributs `cfg.<x>` inexistants dans `PipelineConfig` ;
- `from smartcampus_ft.<m> import <n>` introuvables ;
- variables `$VAR` des magics non définies.
C'est un filet de sécurité contre les erreurs de câblage ; il ne remplace pas une exécution sur Colab.
"""
from __future__ import annotations

import ast
import builtins
import dataclasses
import importlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Set

IPYTHON_NAMES = {"display", "get_ipython", "__name__", "__file__"}


def _strip_magics(src: str) -> str:
    return "\n".join("pass" if l.lstrip().startswith(("%", "!")) else l for l in src.splitlines())


def _defined_names(tree: ast.AST) -> Set[str]:
    out: Set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            out.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(node.name)
            for a in node.args.args + node.args.kwonlyargs if hasattr(node, "args") else []:
                out.add(a.arg)
        elif isinstance(node, ast.Lambda):
            out.update(a.arg for a in node.args.args)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for a in node.names:
                out.add((a.asname or a.name).split(".")[0])
        elif isinstance(node, ast.ExceptHandler) and node.name:
            out.add(node.name)
        elif isinstance(node, ast.arg):
            out.add(node.arg)
    return out


def _config_attrs() -> Set[str]:
    from .config import PipelineConfig

    names = {f.name for f in dataclasses.fields(PipelineConfig)}
    names |= {n for n in dir(PipelineConfig) if not n.startswith("_")}
    return names


def check_notebook(path: Path) -> Dict[str, Any]:
    nb = json.loads(Path(path).read_text(encoding="utf-8"))
    defined = set(dir(builtins)) | IPYTHON_NAMES
    cfg_attrs = _config_attrs()
    problems: List[str] = []
    n_code = 0
    for i, cell in enumerate(nb["cells"]):
        if cell["cell_type"] != "code":
            continue
        n_code += 1
        raw = "".join(cell["source"])
        try:
            tree = ast.parse(_strip_magics(raw))
        except SyntaxError as exc:
            problems.append(f"cellule {i} : erreur de syntaxe ({exc.msg}, ligne {exc.lineno})")
            continue
        local = _defined_names(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                if node.id not in defined and node.id not in local:
                    problems.append(f"cellule {i} : « {node.id} » utilisé sans définition préalable")
            if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "cfg"
                    and node.attr not in cfg_attrs):
                problems.append(f"cellule {i} : cfg.{node.attr} n'existe pas dans PipelineConfig")
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("smartcampus_ft"):
                mod = importlib.import_module(node.module)
                for a in node.names:
                    if not hasattr(mod, a.name):
                        problems.append(f"cellule {i} : {node.module}.{a.name} introuvable")
        for var in re.findall(r"\$([A-Za-z_]\w*)", "\n".join(l for l in raw.splitlines() if l.lstrip().startswith(("%", "!")))):
            if var not in defined and var not in local:
                problems.append(f"cellule {i} : variable de magic ${var} non définie")
        defined |= local
    meta = nb.get("metadata", {})
    return {"notebook": Path(path).name, "code_cells": n_code, "gpu": meta.get("accelerator") == "GPU",
            "problems": sorted(set(problems))}


def check_all(folder: Path) -> List[Dict[str, Any]]:
    return [check_notebook(p) for p in sorted(Path(folder).glob("0*.ipynb"))]
