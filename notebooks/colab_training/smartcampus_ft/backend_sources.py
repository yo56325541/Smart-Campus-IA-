"""Extraction (sans exécution) des textes métier du backend FastAPI.

On lit `app/services_llm.py` avec le module `ast` pour récupérer, à l'identique :
- le prompt système de production (`SYSTEM_PROMPT_TEMPLATE`) ;
- le lexique FR / Derja / Arabizi (`TUNISIAN_ARABIZI_KEYWORDS`) ;
- les réponses déterministes du moteur de règles (salutation, clarifications, information absente).

Ainsi le dataset réutilise les règles métier existantes au lieu de les réécrire, et un
changement côté backend est repris à la prochaine reconstruction du dataset.
Le résultat est figé dans `data/processed/backend_prompts.json` pour Colab (où le backend
n'est pas forcément présent).
"""
from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any, Dict, List, Optional


class BackendExtractionError(RuntimeError):
    pass


def _find_class_method(tree: ast.Module, cls: str, method: str) -> Optional[ast.FunctionDef]:
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == cls:
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == method:
                    return item
    return None


def extract_backend_prompts(services_llm_path: Path) -> Dict[str, Any]:
    source = Path(services_llm_path).read_text(encoding="utf-8")
    tree = ast.parse(source)
    out: Dict[str, Any] = {"source_file": "app/services_llm.py"}

    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name == "SYSTEM_PROMPT_TEMPLATE":
                out["system_prompt_template"] = ast.literal_eval(node.value)
            elif name == "TUNISIAN_ARABIZI_KEYWORDS":
                out["keywords"] = ast.literal_eval(node.value)

    fallback = _find_class_method(tree, "SmartCampusLLMConnector", "_fallback_rule_engine")
    if fallback is None:
        raise BackendExtractionError("Méthode SmartCampusLLMConnector._fallback_rule_engine introuvable.")

    returns: List[str] = []
    for node in ast.walk(fallback):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "ambiguous_patterns" for t in node.targets):
            out["ambiguous_patterns"] = [list(p) for p in ast.literal_eval(node.value)]
        if isinstance(node, ast.Return) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            returns.append(node.value.value)

    for text in returns:
        if text.startswith("Marhba bik"):
            out["greeting_reply"] = text
        elif text.startswith("Cette information n'est pas précisée"):
            out["no_info_reply"] = text
    # Préfixe de clarification : f"Afin de vous donner une réponse exacte et officielle : {prompt_clarif}"
    for node in ast.walk(fallback):
        if isinstance(node, ast.JoinedStr):
            parts = [v.value for v in node.values if isinstance(v, ast.Constant)]
            if parts and parts[0].startswith("Afin de vous donner"):
                out["clarification_prefix"] = parts[0]

    required = ["system_prompt_template", "keywords", "ambiguous_patterns", "greeting_reply",
                "no_info_reply", "clarification_prefix"]
    missing = [k for k in required if k not in out]
    if missing:
        raise BackendExtractionError(f"Éléments introuvables dans services_llm.py : {missing}")
    if "{academic_context}" not in out["system_prompt_template"]:
        raise BackendExtractionError("SYSTEM_PROMPT_TEMPLATE ne contient plus {academic_context}.")
    return out


def load_backend_prompts(repo_root: Optional[Path], frozen_json: Optional[Path]) -> Dict[str, Any]:
    """Priorité au code backend s'il est présent (dépôt cloné), sinon à la copie figée."""
    if repo_root is not None:
        candidate = Path(repo_root) / "app" / "services_llm.py"
        if candidate.exists():
            return extract_backend_prompts(candidate)
    if frozen_json is not None and Path(frozen_json).exists():
        return json.loads(Path(frozen_json).read_text(encoding="utf-8"))
    raise FileNotFoundError("Ni app/services_llm.py ni backend_prompts.json n'ont été trouvés.")
