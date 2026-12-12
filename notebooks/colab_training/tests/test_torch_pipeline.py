"""Tests de bout en bout sur un Qwen3 MINUSCULE et aléatoire (CPU, quelques secondes).

Ils vérifient le code (masquage, entraînement LoRA réel, reprise, fusion, évaluation),
pas la qualité du modèle : aucun entraînement du vrai modèle 8B n'a lieu sur le PC.
Nécessite torch, transformers, peft, safetensors ; sinon les tests sont ignorés.
Tokenizer : variable SC_TEST_TOKENIZER (dossier contenant un tokenizer Qwen), sinon ignoré.
"""
import json
import os
import sys
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")
peft = pytest.importorskip("peft")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from smartcampus_ft.chat_format import IGNORE_INDEX, CausalLMCollator, encode_example  # noqa: E402
from smartcampus_ft.config import PipelineConfig  # noqa: E402
from smartcampus_ft.dataset_builder import read_jsonl  # noqa: E402
from smartcampus_ft.evaluation import aggregate, loss_by_language, run_generation_eval, score_output  # noqa: E402
from smartcampus_ft.merge import merge_shardwise  # noqa: E402
from smartcampus_ft.ollama_export import assess_local_feasibility, render_modelfile, validate_modelfile  # noqa: E402
from smartcampus_ft.training import (attach_lora, find_last_valid_checkpoint, lora_delta, snapshot_lora,  # noqa: E402
                                     train_with_recovery)

TOK_DIR = os.environ.get("SC_TEST_TOKENIZER")
needs_tok = pytest.mark.skipif(not TOK_DIR or not Path(TOK_DIR).exists(), reason="SC_TEST_TOKENIZER non défini")
DATA = HERE.parent / "data" / "processed"


def tiny_qwen3(vocab_size: int):
    from transformers import AutoModelForCausalLM, Qwen3Config

    torch.manual_seed(0)
    cfg = Qwen3Config(vocab_size=vocab_size, hidden_size=32, intermediate_size=64, num_hidden_layers=2,
                      num_attention_heads=4, num_key_value_heads=2, head_dim=8, max_position_embeddings=2048,
                      tie_word_embeddings=False)
    return AutoModelForCausalLM.from_config(cfg)


@pytest.fixture(scope="module")
def tok():
    from transformers import AutoTokenizer

    t = AutoTokenizer.from_pretrained(TOK_DIR)
    if t.pad_token is None:
        t.pad_token = t.eos_token
    return t


@needs_tok
def test_label_masking_only_assistant(tok):
    ex = read_jsonl(DATA / "train.jsonl")[0]
    enc = encode_example(tok, ex["messages"], 4096)
    assert enc["template_mode"] == "template"
    supervised = [t for t, l in zip(enc["input_ids"], enc["labels"]) if l != IGNORE_INDEX]
    text = tok.decode(supervised)
    assert text.startswith(ex["messages"][-1]["content"][:40])
    assert "<|im_end|>" in text  # le modèle apprend à terminer son tour
    assert ex["messages"][-2]["content"] not in text  # la question n'est pas supervisée
    assert encode_example(tok, ex["messages"], 32) is None  # trop long : écarté, pas tronqué


def test_collator_pads_labels_with_ignore_index():
    batch = CausalLMCollator(pad_token_id=0, pad_to_multiple_of=4)([
        {"input_ids": [5, 6, 7], "attention_mask": [1, 1, 1], "labels": [-100, 6, 7]},
        {"input_ids": [5], "attention_mask": [1], "labels": [5]},
    ])
    assert batch["input_ids"].shape == (2, 4)
    assert batch["labels"][1].tolist() == [5, -100, -100, -100]
    assert batch["attention_mask"][1].tolist() == [1, 0, 0, 0]


@needs_tok
def test_real_lora_training_changes_weights_and_resumes(tok, tmp_path):
    model = tiny_qwen3(len(tok))
    cfg = PipelineConfig(drive_root=str(tmp_path), run_name="smoke", model_id="tiny", is_adapter=False,
                         adapter_strategy="fresh", optim="adamw_torch", gradient_checkpointing=False,
                         num_train_epochs=1, save_steps=2, eval_steps=2, logging_steps=1, learning_rate=5e-3)
    cfg.extra["max_steps"] = 4
    model, info = attach_lora(model, cfg, token=None)
    assert info["trainable_params"] > 0 and set(info["target_modules"]) >= {"q_proj", "down_proj"}
    before = snapshot_lora(model)
    train = read_jsonl(DATA / "train.jsonl")[:6]
    val = read_jsonl(DATA / "validation.jsonl")[:2]
    trainer, result, rep = train_with_recovery(model, tok, cfg, train, val, compute_dtype="fp32", batch_size=1,
                                               grad_accum=2, max_len=1024, resume=True)
    delta = lora_delta(before, model)
    assert delta["relative_delta"] > 0 and delta["tensors_changed"] > 0
    assert result.training_loss == result.training_loss  # pas NaN
    logs = (cfg.logs_dir / "train_log.jsonl").read_text(encoding="utf-8").splitlines()
    assert any("eval_loss" in l for l in logs)
    last = find_last_valid_checkpoint(cfg.checkpoints_dir)
    assert last and last.endswith("checkpoint-4")  # max_steps=4 (mode essai rapide) respecté

    # Checkpoint corrompu (coupure Colab pendant l'écriture) : écarté, on reprend au précédent valide
    broken = cfg.checkpoints_dir / "checkpoint-99"
    broken.mkdir()
    (broken / "trainer_state.json").write_text("{tronqué", encoding="utf-8")
    assert find_last_valid_checkpoint(cfg.checkpoints_dir) == last
    assert not broken.exists() and any(p.name.startswith("corrupt-checkpoint-99") for p in cfg.checkpoints_dir.iterdir())

    # Évaluation : loss par langue + génération + métriques
    losses = loss_by_language(model, tok, val, max_len=1024)
    assert "_all" in losses and losses["_all"]["perplexity"] > 1
    recs = run_generation_eval(model, tok, val[:1], max_new_tokens=8, progress=False)
    assert recs[0]["new_tokens"] <= 8 and "instruction_score" in recs[0]
    assert aggregate(recs)["_all"]["n"] == 1


def test_nan_guard_stops_training(tmp_path):
    from transformers import TrainerControl, TrainerState

    from smartcampus_ft.training import make_nan_guard_callback

    cb = make_nan_guard_callback(tmp_path / "log.jsonl", patience=2)
    state, control = TrainerState(), TrainerControl()
    cb.on_log(None, state, control, logs={"loss": 2.0})
    cb.on_log(None, state, control, logs={"loss": float("nan")})
    assert not control.should_training_stop
    cb.on_log(None, state, control, logs={"loss": float("inf")})
    assert control.should_training_stop and cb.triggered


@needs_tok
def test_sanity_forward_finite_on_tiny_model(tok):
    from smartcampus_ft.training import NonFiniteLossError, sanity_forward

    model = tiny_qwen3(len(tok))
    losses = sanity_forward(model, tok, read_jsonl(DATA / "train.jsonl")[:4], max_len=1024)
    assert losses and all(l == l for l in losses)
    with torch.no_grad():
        for p in model.parameters():
            p.fill_(float("nan"))
    with pytest.raises(NonFiniteLossError):
        sanity_forward(model, tok, read_jsonl(DATA / "train.jsonl")[:4], max_len=1024)


def test_training_args_fp32_ok(tmp_path, monkeypatch):
    from smartcampus_ft.training import make_training_args

    cfg = PipelineConfig(drive_root=str(tmp_path), optim="adamw_torch")
    args, ignored = make_training_args(cfg, tmp_path, "fp32", 1, 8)
    assert args.gradient_accumulation_steps == 8 and args.prediction_loss_only
    assert args.save_steps == cfg.save_steps
    assert "warmup_ratio" not in ignored  # le warmup ne doit jamais être perdu silencieusement
    assert getattr(args, "warmup_ratio", None) == cfg.warmup_ratio or args.warmup_steps == cfg.warmup_ratio


def test_shardwise_merge_matches_peft(tmp_path):
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM

    base = tiny_qwen3(300)
    base_dir = tmp_path / "base"
    base.save_pretrained(base_dir, max_shard_size="60KB", safe_serialization=True)
    assert (base_dir / "model.safetensors.index.json").exists()  # plusieurs shards

    lcfg = LoraConfig(r=4, lora_alpha=8, target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj",
                                                         "up_proj", "down_proj"], init_lora_weights=False)
    pm = get_peft_model(AutoModelForCausalLM.from_pretrained(base_dir), lcfg)
    ad_dir = tmp_path / "adapter"
    pm.save_pretrained(ad_dir)
    ref = pm.merge_and_unload().state_dict()

    report = merge_shardwise(base_dir, [ad_dir], tmp_path / "merged")
    assert report["merged_tensors"] == 2 * 7
    merged = AutoModelForCausalLM.from_pretrained(tmp_path / "merged").state_dict()
    for k, v in ref.items():
        assert torch.allclose(v, merged[k], atol=1e-5), k


def test_score_output_flags_invented_numbers():
    ex = {"language": "fr", "task": "qa_grounded", "intent": "frais", "target_doc_ids": ["doc-a"],
          "messages": [{"role": "system", "content": "Frais : 567 DT"}, {"role": "user", "content": "Combien ?"},
                       {"role": "assistant", "content": "567 DT [doc-a]"}]}
    good = score_output(ex, "D'après [doc-a] : 567 DT, montant indicatif.", "567 DT [doc-a]")
    bad = score_output(ex, "Cela coûte 900 DT.", "567 DT [doc-a]")
    assert good["no_invented_numbers"] and good["cites_source"] and good["fee_caveat"]
    assert bad["invented_numbers"] == ["900"] and not bad["cites_source"]
    assert good["instruction_score"] > bad["instruction_score"]


def test_modelfile_and_feasibility():
    mf = render_modelfile("./model-Q4_K_M.gguf")
    assert not validate_modelfile(mf) and "<think>" in mf
    mf2 = render_modelfile("qwen3:8b", adapter="./smartcampus-lora.gguf", template=None)
    assert "ADAPTER ./smartcampus-lora.gguf" in mf2 and not validate_modelfile(mf2)
    f = assess_local_feasibility(5.03, ram_gb=8, vram_gb=4)
    assert f["estimated_need_gb"] > 5.03 and "VRAM" not in f["verdict"].split(":")[0]
