"""Faits de frais (compatibilité) : vue « frais » de la table des faits sourcés (app/facts.py)."""
from __future__ import annotations

from typing import List, Sequence

from . import facts as _facts
from . import llm_nlu as nlu

FeeFact = _facts.Fact


def facts(index: nlu.CorpusIndex) -> List[_facts.Fact]:
    return [f for f in _facts.facts(index) if f.kind == "frais"]


def facts_for(index: nlu.CorpusIndex, targets: Sequence[str]) -> List[_facts.Fact]:
    """Faits des formations visées, puis conditions générales de leurs établissements."""
    insts = {index.docs[t].get("etablissement") for t in targets if t in index.docs}
    own = [f for f in facts(index) if set(f.programmes) & set(targets)]
    return own + _facts.general(index, insts)


def context_lines(index: nlu.CorpusIndex, targets: Sequence[str]) -> str:
    return _facts.context_lines(index, targets, ["frais"])


def check(text: str, index: nlu.CorpusIndex, targets: Sequence[str]) -> List[str]:
    return _facts.check(text, index, targets, ["frais"])


def sourced_answer(index: nlu.CorpusIndex, targets: Sequence[str], lang: str) -> str:
    return _facts.sourced_answer(index, targets, ["frais"], lang)
