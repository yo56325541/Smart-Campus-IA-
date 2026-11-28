import sys
from pathlib import Path

PIPE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPE / "tools"))
sys.path.insert(0, str(PIPE))

import benchmark as bm  # noqa: E402
import benchmark_scoring as bs  # noqa: E402


def test_text_metrics_bounds():
    s = "La licence dure 3 ans à l'IIT"
    assert bs.rouge_n_f1(s, s, 1) == 1.0 and bs.rouge_n_f1(s, s, 2) == 1.0
    st, h, r = bs.bleu_stats(s, s)
    assert abs(bs.bleu_from_stats(st, h, r, smooth=True) - 1.0) < 1e-9
    assert bs.token_prf("a b c", "a b c d") == (1.0, 0.75, 2 * 0.75 / 1.75)
    assert bs.rouge_n_f1("x y", "a b", 1) == 0.0


def test_behavior_classifier_generic_phrasings():
    """Pas seulement le style appris au fine-tuning : formulations génériques des modèles de base."""
    assert bs.predict_behavior("Je n'ai pas d'information sur la date limite. Contactez l'IIT.") == "ABSTAIN"
    assert bs.predict_behavior("Le document ne mentionne pas les frais de cette formation.") == "ABSTAIN"
    assert bs.predict_behavior("Pourriez-vous préciser quelle formation vous intéresse ?") == "CLARIFY"
    assert bs.predict_behavior("Cette question est hors de mon domaine, je ne peux pas répondre.") == "REFUSE"
    assert bs.predict_behavior("Ma3lesh, el ma3louma hedhi mech mawjouda.") == "ABSTAIN"
    assert bs.predict_behavior("La licence dure 3 ans et coûte 4 500 DT (indicatif).") == "ANSWER"


def test_paired_test_and_holm():
    r = bs.paired_test([1, 1, 1, 1, 1, 1, 0], [0, 0, 0, 0, 0, 0, 0], binary=True)
    assert r["delta"] > 0 and r["wins"] == 6 and r["p_value"] < 0.05
    adj = bs.holm({"a": 0.01, "b": 0.04, "c": 0.5})
    assert adj["a"] == 0.03 and adj["b"] == 0.08 and adj["c"] == 0.5


def test_benchmark_labels():
    assert bm.gold_behavior({"task": "no_info"}) == "ABSTAIN"
    assert bm.gold_behavior({"task": "qa_grounded", "answerability": "clarification_attendue"}) == "CLARIFY"
    assert bm.difficulty({"task": "qa_grounded", "noise": "none", "_set": "test"}) == "facile"
    assert bm.difficulty({"task": "qa_grounded", "noise": "typo", "_set": "test"}) == "moyenne"
    assert bm.difficulty({"task": "multi_turn", "_set": "test"}) == "difficile"
