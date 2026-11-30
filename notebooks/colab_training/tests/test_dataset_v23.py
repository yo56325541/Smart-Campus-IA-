import sys
from pathlib import Path

PIPE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPE))
sys.path.insert(0, str(PIPE / "tools"))

from smartcampus_ft.dataset_v23 import (EXTRA_CLARIFICATIONS_V23, EXTRA_OFFTOPIC_V23, NEW_AMBIGUOUS_V23,  # noqa: E402
                                        v23_additions)
from smartcampus_ft.text_utils import LANGUAGES  # noqa: E402

BACKEND = {"clarification_prefix": "Afin de vous donner une réponse exacte et officielle : ",
           "ambiguous_patterns": [["est-ce que je peux y accéder", "Préciser la formation ?"],
                                  ["quelle est la meilleure formation", "Vos matières préférées ?"]]}


def test_v23_additions_are_train_only_and_four_languages():
    exs = v23_additions(BACKEND, group_split={})
    assert exs and all(split == "train" for _, split in exs)
    langs = {e.language for e, _ in exs}
    assert langs == set(LANGUAGES)
    assert len({e.id for e, _ in exs}) == len(exs)
    assert all(e.review_status == "à_relire_natif" for e, _ in exs if e.language != "fr")


def test_v23_refuses_to_extend_eval_groups():
    import pytest
    with pytest.raises(AssertionError):
        v23_additions(BACKEND, group_split={"clarif::est ce que je peux y acceder": "test"})


def test_v23_texts_have_no_digits_and_no_cyrillic():
    """Aucun fait chiffré inventé dans les ajouts ; pas de caractères parasites dans l'arabizi."""
    import re
    texts = [s["clarif"] for s in NEW_AMBIGUOUS_V23.values()]
    for group in [*EXTRA_CLARIFICATIONS_V23.values(), *EXTRA_OFFTOPIC_V23.values(),
                  *[s["questions"] for s in NEW_AMBIGUOUS_V23.values()]]:
        for variants in group:
            assert set(variants) == set(LANGUAGES)
            texts.append(variants["fr"])
            for lang in ("arabizi", "mixed"):  # chiffres arabizi = lettres (9, 3, 7, 5, 2)
                texts.append(re.sub(r"[93752]", "", variants[lang]))
    for t in texts:
        assert not re.search(r"\d", t), t
        assert not re.search(r"[Ѐ-ӿ]", t), t


def test_native_review_docs_parsing():
    import native_review_sheet as nrs
    assert nrs._docs("['a', 'b']") == "a, b"
    assert nrs._docs("[]") == "" and nrs._docs(["x"]) == "x" and nrs._docs(None) == ""
