"""Matrice de couverture, contrôle SA-32, analyse statique des notebooks et verrous MODE 1 / MODE 2."""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PIPE = HERE.parent
sys.path.insert(0, str(PIPE))

from smartcampus_ft.audit_v2 import load_v2  # noqa: E402
from smartcampus_ft.config import PipelineConfig  # noqa: E402
from smartcampus_ft.notebook_check import check_all, check_notebook  # noqa: E402
from smartcampus_ft.readiness import CATEGORIES, category_of, coverage_matrix, sa32_check  # noqa: E402
from smartcampus_ft.training import check_full_training_allowed, smoke_report_path, write_smoke_report  # noqa: E402

DATA = PIPE / "data" / "processed_v2_1"
SRC = PIPE / "data" / "processed" / "sources"


@pytest.fixture(scope="module")
def splits():
    return load_v2(DATA)


@pytest.fixture(scope="module")
def corpus():
    return json.loads((SRC / "corpus_rag_iit_isb.json").read_text(encoding="utf-8"))


def test_coverage_matrix_counts_every_example_once(splits, corpus):
    rows = coverage_matrix(splits, corpus)
    assert [r["cle"] for r in rows] == [k for k, _ in CATEGORIES]
    exclusive = sum(r["exemples"] for r in rows if r["cle"] != "typo")
    assert exclusive == sum(len(v) for v in splits.values()) == 2656
    by = {r["cle"]: r for r in rows}
    assert by["documents"]["exemples"] == 0 and by["documents"]["etat"] == "ABSENT"
    assert by["frais"]["risque_invention"].startswith("ÉLEVÉ")  # frais absents de 28 fiches sans exemple de refus ciblé
    for r in rows:
        assert r["lang_fr"] + r["lang_ar_tn"] + r["lang_arabizi"] + r["lang_mixed"] == r["exemples"]
        assert r["train"] + r["validation"] + r["test"] == r["exemples"]


def test_category_of_is_exhaustive(splits):
    keys = {k for k, _ in CATEGORIES}
    assert all(category_of(e) in keys for s in splits.values() for e in s)


def test_sa32_independent(splits):
    sa32 = json.loads((SRC / "eval_questions_sa32.json").read_text(encoding="utf-8"))["questions"]
    res = sa32_check(DATA / "evaluation.jsonl", splits, sa32)
    assert res["count"] == 19 and res["ids_match_source"] and not res["any_in_train"]
    assert sum(res["answerability"].values()) == 19


def test_all_notebooks_pass_static_check():
    results = check_all(PIPE)
    assert len(results) == 7
    assert {r["notebook"]: r["problems"] for r in results if r["problems"]} == {}


def test_static_check_catches_undefined_name(tmp_path):
    nb = {"cells": [{"cell_type": "code", "source": ["x = 1\n"]},
                    {"cell_type": "code", "source": ["print(y)\n", "cfg.n_existe_pas\n"]}], "metadata": {}}
    p = tmp_path / "09_t.ipynb"
    p.write_text(json.dumps(nb), encoding="utf-8")
    probs = check_notebook(p)["problems"]
    assert any("« y »" in m for m in probs) and any("cfg.n_existe_pas" in m for m in probs)


def test_notebook04_defaults_to_smoke_test_and_locks_full_training():
    nb = json.loads((PIPE / "04_qlora_training.ipynb").read_text(encoding="utf-8"))
    src = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
    assert "SMOKE_TEST_STEPS = 10" in src and "CONFIRM_FULL_TRAINING = False" in src
    assert "check_full_training_allowed" in src and "write_smoke_report" in src


def _smoke_data(**over):
    d = {"steps_done": 10, "steps_requested": 10, "initial_losses": [2.1, 2.3], "train_loss": 1.9, "eval_loss": 1.8,
         "lora_tensors_changed": 252, "checkpoint": "/x/checkpoint-10", "adapter_saved": True,
         "model_id": "Qwen/Qwen3-8B", "dataset_dir": f"/d/{PipelineConfig().dataset_dir_name}"}
    d.update(over)
    return d


def test_full_training_gate(tmp_path):
    cfg = PipelineConfig(drive_root=str(tmp_path), model_id="Qwen/Qwen3-8B")
    assert not check_full_training_allowed(cfg, confirmed=False)["allowed"]
    assert "aucun smoke test" in check_full_training_allowed(cfg, confirmed=True)["reason"]
    smoke_cfg = PipelineConfig(drive_root=str(tmp_path), model_id="Qwen/Qwen3-8B", run_name=f"{cfg.run_name}-smoke")
    assert smoke_report_path(smoke_cfg) == smoke_report_path(cfg)
    bad = write_smoke_report(smoke_cfg, _smoke_data(train_loss=float("nan"), checkpoint=None))
    assert not bad["passed"] and len(bad["failures"]) == 2
    assert not check_full_training_allowed(cfg, confirmed=True)["allowed"]
    good = write_smoke_report(smoke_cfg, _smoke_data())
    assert good["passed"]
    assert check_full_training_allowed(cfg, confirmed=True)["allowed"]
    other = PipelineConfig(drive_root=str(tmp_path), model_id="Qwen/Qwen3-4B")
    assert not check_full_training_allowed(other, confirmed=True)["allowed"]  # smoke test fait sur un autre modèle
    old_ds = PipelineConfig(drive_root=str(tmp_path), model_id="Qwen/Qwen3-8B", dataset_dir_name="processed_v2_1")
    assert not check_full_training_allowed(old_ds, confirmed=True)["allowed"]  # smoke test fait sur un autre dataset


def test_run_name_depends_on_model():
    from smartcampus_ft.config import RECOMMENDED_MODEL_ID, ollama_name_for, run_name_for

    assert RECOMMENDED_MODEL_ID == "Qwen/Qwen3-4B"
    assert run_name_for("Qwen/Qwen3-4B") == PipelineConfig().run_name == "smartcampus-derja-qwen3-4b-v1"
    assert run_name_for("Qwen/Qwen3-8B") == "smartcampus-derja-qwen3-8b-v1"  # le smoke test 8B existant reste valable
    assert ollama_name_for("Qwen/Qwen3-4B") == PipelineConfig().ollama_model_name
    nb = json.loads((PIPE / "03_model_loading.ipynb").read_text(encoding="utf-8"))
    src = "".join("".join(c["source"]) for c in nb["cells"])
    assert 'MODEL_ID = "Qwen/Qwen3-4B"' in src and "run_name_for(chosen)" in src


def _fake_adapter(d: Path, run: str, model="Qwen/Qwen3-4B"):
    d.mkdir(parents=True)
    (d / "adapter_config.json").write_text("{}", encoding="utf-8")
    (d / "adapter_model.safetensors").write_bytes(b"x")
    cfg = PipelineConfig(run_name=run, model_id=model, model_revision="abc", is_adapter=False,
                         drive_root="/content/drive/MyDrive/SmartCampusAI", extra={"max_steps": 10})
    (d / "training_metadata.json").write_text(json.dumps({"pipeline_config": cfg.to_dict()}), encoding="utf-8")


def test_kaggle_staging_from_zips(tmp_path):
    import shutil

    from smartcampus_ft.config import load_config
    from smartcampus_ft.kaggle_setup import stage_kaggle_inputs

    inp, work = tmp_path / "input" / "smartcampus", tmp_path / "working"
    inp.mkdir(parents=True)
    _fake_adapter(tmp_path / "a", "smartcampus-derja-qwen3-4b-v1")
    shutil.make_archive(str(inp / "smartcampus-derja-qwen3-4b-v1-adapter"), "zip", tmp_path / "a")
    _fake_adapter(inp / "smoke", "smartcampus-derja-qwen3-4b-v1-smoke")  # dossier déjà décompressé
    res = stage_kaggle_inputs(tmp_path / "input", work)
    assert res["run_name"] == "smartcampus-derja-qwen3-4b-v1" and not res["smoke"]
    cfg = load_config(res["drive_root"])
    assert cfg.model_id == "Qwen/Qwen3-4B" and cfg.model_revision == "abc" and cfg.drive_root == res["drive_root"]
    assert (cfg.adapter_dir / "adapter_model.safetensors").exists() and "max_steps" not in cfg.extra


def test_kaggle_staging_refuses_smoke_only(tmp_path):
    from smartcampus_ft.kaggle_setup import stage_kaggle_inputs

    _fake_adapter(tmp_path / "input" / "s", "smartcampus-derja-qwen3-4b-v1-smoke")
    with pytest.raises(SystemExit, match="smoke test"):
        stage_kaggle_inputs(tmp_path / "input", tmp_path / "w")
    assert stage_kaggle_inputs(tmp_path / "input", tmp_path / "w", allow_smoke=True)["smoke"]
    with pytest.raises(SystemExit, match="introuvable"):
        stage_kaggle_inputs(tmp_path / "vide", tmp_path / "w2")


def test_kaggle_notebook_static_check():
    res = check_notebook(PIPE / "kaggle_05_model_evaluation.ipynb")
    assert res["problems"] == []
    src = "".join("".join(c["source"]) for c in json.loads(
        (PIPE / "kaggle_05_model_evaluation.ipynb").read_text(encoding="utf-8"))["cells"])
    assert "stage_kaggle_inputs" in src and "drive.mount" not in src


def test_package_for_colab(tmp_path):
    import zipfile

    sys.path.insert(0, str(PIPE / "tools"))
    from package_for_colab import REQUIRED, build_zip

    info = build_zip(tmp_path / "colab_training.zip")
    names = zipfile.ZipFile(info["path"]).namelist()
    assert all(f"colab_training/{r}" in names for r in REQUIRED)
    assert not any("__pycache__" in n or n.endswith(".pyc") for n in names)
    assert not any("/processed_v2/" in n or "/processed_v2_1/" in n for n in names)  # reconstruits par le notebook 02
    nb = json.loads((PIPE / "02_dataset_preparation.ipynb").read_text(encoding="utf-8"))
    assert "colab_training.zip" in "".join("".join(c["source"]) for c in nb["cells"])


def test_reports_generated():
    for name in ("FINAL_DATASET_AUDIT.md", "QUESTION_COVERAGE_MATRIX.csv", "LANGUAGE_QUALITY_REPORT.md",
                 "COLAB_T4_COMPATIBILITY_REPORT.md", "dataset_preview_v2_1.html", "SA32_CHECK.csv"):
        assert (PIPE / "reports" / name).exists(), name


def test_evaluate_ollama_end_to_end_without_ollama(tmp_path, monkeypatch):
    sys.path.insert(0, str(PIPE / "tools"))
    import evaluate_ollama as eo

    def fake_gen(base_url, model, messages, num_predict, num_ctx, timeout=900):
        txt = "La fiche ne précise pas cette information. [IIT-LIC-INFO]" if "smartcampus" in model else "Je ne sais pas."
        return {"raw": txt, "text": txt, "latency_s": 0.1, "new_tokens": 10, "tokens_per_s": 100.0, "prompt_tokens": 50}

    monkeypatch.setattr(eo, "generate_ollama", fake_gen)
    monkeypatch.setattr(eo, "ollama_models", lambda url: ["smartcampus-derja-qwen3-4b:latest", "qwen2.5:3b"])
    eo.main(["--baselines", "qwen2.5:3b", "--limit", "6", "--out", str(tmp_path)])
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "`smartcampus-derja-qwen3-4b`" in report and "## 5." in report
    gens = (tmp_path / "generations_qwen2.5_3b.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(gens) == 6 + 27  # 6 exemples de test + 19 SA-32 + 8 sondes d'orientation
    eo.main(["--baselines", "qwen2.5:3b", "--limit", "6", "--out", str(tmp_path)])  # reprise : rien à refaire
    assert len((tmp_path / "generations_qwen2.5_3b.jsonl").read_text(encoding="utf-8").splitlines()) == 33
    assert (tmp_path / "human_annotation_grid.csv").exists()


def test_evaluate_ollama_modelfiles_differ_only_by_adapter(tmp_path):
    sys.path.insert(0, str(PIPE / "tools"))
    import evaluate_ollama as eo

    (tmp_path / eo.BASE_GGUF).write_bytes(b"x")
    (tmp_path / eo.LORA_GGUF).write_bytes(b"x")
    mfs = eo.write_modelfiles(tmp_path)
    base = mfs[eo.BASE_ORIGINAL].read_text(encoding="utf-8").splitlines()
    fine = mfs[eo.FINETUNED].read_text(encoding="utf-8").splitlines()
    assert base[0] == fine[0] == f"FROM ./{eo.BASE_GGUF}"
    assert [l for l in fine if l not in base] == [f"ADAPTER ./{eo.LORA_GGUF}"]
    assert any("<|im_start|>assistant" in l for l in fine)  # template non-thinking de l'entraînement


def test_evaluate_ollama_prefers_merged_gguf(tmp_path):
    """Ollama >= 0.40 refuse ADAPTER : le GGUF fusionné du notebook 07 est prioritaire, même template."""
    sys.path.insert(0, str(PIPE / "tools"))
    import evaluate_ollama as eo

    for f in (eo.BASE_GGUF, eo.LORA_GGUF, eo.MERGED_GGUF):
        (tmp_path / f).write_bytes(b"x")
    mfs = eo.write_modelfiles(tmp_path)
    base = mfs[eo.BASE_ORIGINAL].read_text(encoding="utf-8").splitlines()
    fine = mfs[eo.FINETUNED].read_text(encoding="utf-8").splitlines()
    assert fine[0] == f"FROM ./{eo.MERGED_GGUF}" and base[0] == f"FROM ./{eo.BASE_GGUF}"
    assert not any(l.startswith("ADAPTER") for l in fine)
    assert base[1:] == fine[1:]
