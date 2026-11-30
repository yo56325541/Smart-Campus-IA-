"""Génère les 7 notebooks Colab à partir de ce fichier (source unique, relisible en revue de code).

    python notebooks/colab_training/tools/build_notebooks.py

Ne pas éditer les .ipynb à la main : modifier ce script puis le relancer.
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent
REPO_SLUG = "yo56325541/Smart-Campus-IA-"
BRANCH = "feature/frontend-integration"


def md(src: str):
    return {"cell_type": "markdown", "metadata": {}, "source": src.strip("\n").splitlines(keepends=True)}


def code(src: str, title: str | None = None):
    text = src.strip("\n")
    if title:
        text = f"# @title {title}\n" + text
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": text.splitlines(keepends=True)}


def badge(name: str) -> str:
    url = f"https://colab.research.google.com/github/{REPO_SLUG}/blob/{BRANCH}/notebooks/colab_training/{name}"
    return f"[![Ouvrir dans Colab](https://colab.research.google.com/assets/colab-badge.svg)]({url})"


BOOTSTRAP = r'''
import os, sys, subprocess, json, time
from pathlib import Path

# ---- Chemins configurables ----
DRIVE_ROOT = "/content/drive/MyDrive/SmartCampusAI"           # dossier racine sur Google Drive
REPO_URL = "https://github.com/yo56325541/Smart-Campus-IA-.git"  # utilisé si le code n'est pas copié sur Drive
REPO_BRANCH = "feature/frontend-integration"

try:
    from google.colab import drive
    drive.mount("/content/drive")
except ImportError:
    print("ℹ️ Hors Colab : DRIVE_ROOT doit pointer vers un dossier local existant.")

os.environ["SC_DRIVE_ROOT"] = DRIVE_ROOT
# Code accepté sous 3 formes, dans cet ordre : dossier copié sur Drive, archive colab_training.zip déposée sur Drive
# (décompressée sur le disque local de Colab, plus rapide que Drive), ou clone GitHub.
CODE_ZIP = Path(DRIVE_ROOT) / "code" / "colab_training.zip"
EXTRACT_DIR = Path("/content/sc_code") if Path("/content").is_dir() else Path(DRIVE_ROOT) / "_sc_code_local"
if not (Path(DRIVE_ROOT) / "code" / "colab_training" / "smartcampus_ft").is_dir() and CODE_ZIP.exists():
    import zipfile
    marker = EXTRACT_DIR / ".zip_mtime"
    if not marker.exists() or marker.read_text() != str(CODE_ZIP.stat().st_mtime):
        import shutil
        shutil.rmtree(EXTRACT_DIR, ignore_errors=True)
        with zipfile.ZipFile(CODE_ZIP) as zf:
            zf.extractall(EXTRACT_DIR)
        marker.write_text(str(CODE_ZIP.stat().st_mtime))
        print("📦 Archive décompressée :", CODE_ZIP, "->", EXTRACT_DIR)
CANDIDATES = [Path(DRIVE_ROOT) / "code" / "colab_training", EXTRACT_DIR / "colab_training",
              Path("/content/Smart-Campus-IA-/notebooks/colab_training")]
CODE_DIR = next((p for p in CANDIDATES if (p / "smartcampus_ft").is_dir()), None)
if CODE_DIR is None and REPO_URL:
    subprocess.run(["git", "clone", "--depth", "1", "--branch", REPO_BRANCH, REPO_URL, "/content/Smart-Campus-IA-"],
                   check=False)
    CODE_DIR = next((p for p in CANDIDATES if (p / "smartcampus_ft").is_dir()), None)
if CODE_DIR is None:
    raise FileNotFoundError("Code du pipeline introuvable : déposez colab_training.zip (ou le dossier colab_training) "
                            f"dans {DRIVE_ROOT}/code/ — voir reports/COLAB_EXECUTION_GUIDE.md, section A.")
REPO_ROOT = CODE_DIR.parent.parent if (CODE_DIR.parent.parent / "app" / "services_llm.py").exists() else None
sys.path.insert(0, str(CODE_DIR))
print("✅ Code du pipeline :", CODE_DIR, "| dépôt backend complet :", REPO_ROOT or "non (copie figée utilisée)")
'''

INSTALL = r'''
# Installe/valide les dépendances (rapide si déjà présentes dans la session).
%pip install -q -r "$CODE_DIR/requirements.txt"
from smartcampus_ft.training import collect_versions
print(json.dumps(collect_versions(), indent=1))
'''

CONFIG = r'''
from smartcampus_ft.config import load_config, ensure_drive_tree
cfg = load_config(DRIVE_ROOT)
ensure_drive_tree(cfg)
print(f"Run : {cfg.run_name} | modèle : {cfg.model_id} | base : {cfg.base_model_id} | stratégie : {cfg.adapter_strategy}")
'''

TOKEN = r'''
from smartcampus_ft.hub import get_hf_token
HF_TOKEN = get_hf_token(cfg.hf_token_secret_name)
print("HF_TOKEN :", "trouvé (valeur masquée)" if HF_TOKEN else "absent — suffisant pour les dépôts publics")
'''

# ---------------------------------------------------------------------------
NB01 = [
    md(f"""
# 01 — Préparation de l'environnement Colab
{badge("01_environment_setup.ipynb")}

Vérifie le GPU (T4 attendu), installe les dépendances, crée l'arborescence Google Drive,
contrôle le secret `HF_TOKEN` et l'espace disque. **Aucun calcul n'a lieu sur votre PC.**

Avant d'exécuter : *Exécution → Modifier le type d'exécution → GPU T4*.
"""),
    code(BOOTSTRAP, "Google Drive + code du pipeline"),
    code(INSTALL, "Dépendances"),
    code(r'''
!nvidia-smi
from smartcampus_ft.gpu import gpu_info, resolve_compute_dtype
info = gpu_info()
print(json.dumps(info, indent=1))
if not info["available"]:
    raise SystemExit("❌ Pas de GPU : Exécution > Modifier le type d'exécution > GPU T4, puis relancer.")
print("dtype de calcul retenu :", resolve_compute_dtype("auto", info),
      "(T4 = compute capability 7.5 : pas de BF16 natif -> FP16)")
''', "GPU"),
    code(r'''
# Vérifie que bitsandbytes dispose de ses noyaux CUDA (couche 4-bit NF4 réelle).
import torch, bitsandbytes as bnb
layer = bnb.nn.Linear4bit(64, 64, compute_dtype=torch.float16, quant_type="nf4").cuda()
y = layer(torch.randn(2, 64, dtype=torch.float16, device="cuda"))
print("✅ bitsandbytes 4-bit opérationnel :", tuple(y.shape), "| version", bnb.__version__)
''', "bitsandbytes / QLoRA"),
    code(CONFIG + r'''
cfg.save()
print("Arborescence Drive :")
for p in sorted(cfg.root.iterdir()):
    print("  ", p)
''', "Arborescence Google Drive"),
    code(TOKEN + r'''
if HF_TOKEN:
    from huggingface_hub import HfApi
    try:
        who = HfApi(token=HF_TOKEN).whoami()
        print("Compte Hugging Face :", who.get("name"))
    except Exception as exc:
        print("⚠️ Token refusé par Hugging Face :", type(exc).__name__)
''', "Secret HF_TOKEN (jamais affiché)"),
    code(r'''
import shutil
for label, path in [("Disque Colab (/content)", "/content"), ("Google Drive", DRIVE_ROOT)]:
    u = shutil.disk_usage(path)
    print(f"{label:24s} libre : {u.free / 1024**3:6.1f} Go / {u.total / 1024**3:6.1f} Go")
print("\nBesoins indicatifs : entraînement ~20 Go sur /content (cache du modèle) ; export GGUF ~40 Go sur /content ;"
      "\nDrive : adaptateur + checkpoints ~1 Go, GGUF Q4_K_M ~2,5 Go (4B) ou ~5 Go (8B).")
report = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "gpu": info, "versions": collect_versions()}
out = cfg.root / "logs" / f"environment_{time.strftime('%Y%m%d_%H%M%S')}.json"
out.write_text(json.dumps(report, indent=2), encoding="utf-8")
print("Rapport d'environnement :", out)
''', "Espace disque + rapport"),
]

NB02 = [
    md(f"""
# 02 — Préparation du dataset (FR / Derja / Arabizi / mixte)
{badge("02_dataset_preparation.ipynb")}

Reconstruit le dataset à partir des **données existantes du projet** :
- `data/corpus_rag_iit_isb.json` (41 documents officiels IIT / ISB) : réponses = extraits verbatim ;
- règles du moteur de repli de `app/services_llm.py` (salutation, clarification, information absente) ;
- questions SA-32 **réservées à l'évaluation** (`evaluation.jsonl`) ;
- vos données réelles optionnelles : fichiers `*.jsonl` déposés dans `MyDrive/SmartCampusAI/datasets/raw_user/`.

**v2.2 (par défaut)** = v2.1 + couverture corrigée, sans aucune information inventée :
- refus ciblés « cette fiche ne précise pas X », vérifiés sur tout le corpus ;
- réponses inter-documents ;
- pièces du dossier ;
- contractions françaises ;
- exclusion des paraphrases SA-32.

Voir `data/processed_v2_2/CHANGELOG_v2.2.md`. **v2.3** (`DATASET_VERSION = "v2.3"`) ajoute 104 exemples de
clarification et de hors-sujet en entraînement, validation et test inchangés (`data/processed_v2_3/CHANGELOG_v2.3.md`).
**v2.1**, **v2** et **v1** restent disponibles
(`DATASET_VERSION = "v2.1"` / `"v2"` / `"v1"`). Une relecture par un locuteur tunisien reste nécessaire.

Contrôles : exemples vides/invalides, doublons, contradictions, découpage par groupe (aucune fuite, y compris
entre paraphrases), proportions linguistiques. Ce notebook n'a pas besoin de GPU.
"""),
    code(BOOTSTRAP, "Google Drive + code du pipeline"),
    code(CONFIG, "Configuration"),
    code(r'''
DATASET_VERSION = "v2.2"   # "v2.2" (défaut) | "v2.3" (+ clarifications / hors sujet) | "v2.1" | "v2" | "v1" — tous conservés
USER_DIR = cfg.datasets_dir / "raw_user"
USER_DIR.mkdir(parents=True, exist_ok=True)
FROZEN = CODE_DIR / "data" / "processed"
if DATASET_VERSION in ("v2", "v2.1", "v2.2", "v2.3"):
    import build_dataset_v2, build_dataset_v21, build_dataset_v22, build_dataset_v23
    bd = {"v2": build_dataset_v2, "v2.1": build_dataset_v21, "v2.2": build_dataset_v22,
          "v2.3": build_dataset_v23}[DATASET_VERSION]
    OUT_DIR = cfg.datasets_dir / ("processed_" + DATASET_VERSION.replace(".", "_"))
    args = ["--out", str(OUT_DIR), "--user-dir", str(USER_DIR), "--frozen-dir", str(FROZEN), "--seed", str(cfg.split_seed)]
else:
    import build_dataset as bd
    OUT_DIR = cfg.datasets_dir / "processed"
    args = ["--out", str(OUT_DIR), "--user-dir", str(USER_DIR), "--frozen-dir", str(FROZEN),
            "--val-ratio", str(cfg.val_ratio), "--test-ratio", str(cfg.test_ratio), "--seed", str(cfg.split_seed)]
if REPO_ROOT:
    args += ["--repo-root", str(REPO_ROOT)]
print("Données utilisateur trouvées :", [p.name for p in USER_DIR.glob("*.jsonl")] or "aucune")
result = bd.main(args)
if isinstance(result, tuple):         # build_dataset_v21 / v22 / v23 .main renvoient (résultat, statistiques)
    result = result[0]
cfg.dataset_dir_name = OUT_DIR.name   # les notebooks 04 / 05 / 06 liront ce dataset
cfg.save()
print("✅ Dataset actif :", cfg.dataset_dir_name)
''', "Construction du dataset"),
    code(r'''
import pandas as pd
if DATASET_VERSION in ("v2", "v2.1", "v2.2", "v2.3"):
    from IPython.display import Markdown
    st = json.loads((OUT_DIR / "dataset_stats.json").read_text(encoding="utf-8"))
    display(pd.DataFrame(st["by_language"]).fillna(0).astype(int))
    display(pd.DataFrame(st["by_task_split"]).fillna(0).astype(int))
    print("Parts train/val/test :", st["split_share"], "| multi-tours :", st["multi_turn"],
          "| synthétiques :", st["synthetic_questions"], "| fautes :", st["typo_variants"])
    print("Fuites :", result.quality["leakage"])
    display(Markdown((OUT_DIR / "DATASET_REPORT.md").read_text(encoding="utf-8")))
else:
    stats = result.stats
    rows = [{"split": sp, "langue": l, "exemples": n} for sp, s in stats["splits"].items()
            for l, n in s["by_language"].items()]
    display(pd.DataFrame(rows).pivot(index="langue", columns="split", values="exemples"))
    display(pd.DataFrame({k: v["by_task"] for k, v in stats["splits"].items()}).fillna(0).astype(int))
    print("Écart max. des proportions linguistiques :", stats["max_language_share_deviation"])
    print("Qualité :", result.quality_report["counts"], "| fuites :", result.quality_report["leakage"])
''', "Statistiques et rapport"),
    code(r'''
from smartcampus_ft.text_utils import LANGUAGE_LABELS
shown = set()
for ex in result.splits["train"]:
    key = (ex["language"], ex["task"])
    wanted = ex["task"] == "qa_grounded" or (ex["language"] == "arabizi" and
                                             ex["task"] in ("multi_turn", "comparison", "orientation"))
    if key in shown or not wanted:
        continue
    shown.add(key)
    print("=" * 100)
    print(f"[{LANGUAGE_LABELS[ex['language']]} | {ex['task']}] {ex['id']}  (origine : {ex['origin']})")
    for m in ex["messages"][1:]:
        print(f"{m['role'].upper():9s}:", m["content"][:500])
''', "Exemples (4 langues + multi-tours, comparaison, orientation)"),
    code(r'''
# Cohérence avec la version figée dans le dépôt (même code, mêmes sources -> mêmes fichiers)
import hashlib
def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]
files = ("train", "validation", "test") + (("evaluation",) if DATASET_VERSION != "v1" else ())
for split in files:
    a, b = OUT_DIR / f"{split}.jsonl", CODE_DIR / "data" / OUT_DIR.name / f"{split}.jsonl"
    same = b.exists() and digest(a) == digest(b)
    print(f"{split:10s} Drive={digest(a)}  dépôt={digest(b) if b.exists() else '-'}  {'identique' if same else 'DIFFÉRENT (données utilisateur ou corpus modifié)'}")
''', "Vérification de reproductibilité"),
]

NB03 = [
    md(f"""
# 03 — Vérification et chargement du modèle
{badge("03_model_loading.ipynb")}

Avant tout téléchargement : identifiant exact, accès aux poids, licence, tokenizer et compatibilité QLoRA.

**État vérifié le 2026-11-25 (métadonnées du Hub, aucun poids téléchargé) :**

| Dépôt | Type | Licence | Remarques |
|---|---|---|---|
| `ESPRIT-Derja-Qwen3-8B-v2` | — | — | **introuvable** sur le Hub public |
| `Artess99/derja-qwen3-8b-derja-v2` | adaptateur LoRA r=16, α=32, 7 projections (87 Mo) | **non déclarée** | base `Qwen/Qwen3-8B`, template identique à la base ; fiche vide (données, évaluation, auteur) ; `training_args.bin` = fichier pickle, **ne jamais le charger** |
| `Qwen/Qwen3-4B` ⭐ | modèle complet | Apache-2.0 | **choix retenu** (2026-11-26) : même famille, tokenizer et template que le 8B ; QLoRA T4 estimé à ~5,9 Go à 1 024 tokens ; exécutable sur le PC local en Q4_K_M |
| `Qwen/Qwen3-8B` | modèle complet | Apache-2.0 | smoke test T4 réussi (11,65 Go mesurés) ; trop lourd pour le PC local |
| `CohereLabs/aya-expanse-8b` | modèle complet | CC-BY-NC-4.0, accès conditionnel | non commercial uniquement |

Aucune substitution automatique : choisissez explicitement dans la cellule « Choix du modèle ».
"""),
    code(BOOTSTRAP, "Google Drive + code du pipeline"),
    code(INSTALL, "Dépendances"),
    code(CONFIG + TOKEN, "Configuration + HF_TOKEN"),
    code(r'''
from smartcampus_ft.hub import inspect_repo, search_candidates
from smartcampus_ft.config import KNOWN_ALTERNATIVE_MODEL_ID
requested = inspect_repo(cfg.requested_model_id, HF_TOKEN)
print("Modèle demandé :", cfg.requested_model_id, "->", "accessible" if requested["accessible"] else requested["problems"])
for q in ("ESPRIT-Derja", "Derja-Qwen3", "derja qwen3"):
    print(f"Recherche Hub « {q} » :", search_candidates(q, HF_TOKEN)[:10])
''', "Recherche de l'identifiant exact"),
    code(r'''
# 👉 DÉCISION EXPLICITE — aucune substitution silencieuse
# Choix retenu : MODEL_ID = "Qwen/Qwen3-4B" (Apache-2.0) avec ADAPTER_STRATEGY = "fresh".
# Le nom du run (dossiers de checkpoints) et le nom du modèle Ollama sont dérivés du modèle choisi.
# L'adaptateur Derja (licence non déclarée) ne doit servir qu'à l'expérimentation tant que son auteur
# n'a pas précisé la licence.
from smartcampus_ft.config import MODEL_CHOICES
for mid, meta in MODEL_CHOICES.items():
    print(f"{mid:36s} {meta['licence']:48s} {meta['remarque']}")
MODEL_ID = "Qwen/Qwen3-4B"    # choix retenu (Apache-2.0). Autre option : "Qwen/Qwen3-8B". "" = chercher le modèle ESPRIT
ACCEPT_ALTERNATIVE = False    # True (avec MODEL_ID = "") = utiliser Artess99/derja-qwen3-8b-derja-v2 (expérimentation)
ADAPTER_STRATEGY = "fresh"    # "continue" = poursuivre l'adaptateur Derja ; "fresh" = nouvel adaptateur sur la base

if MODEL_ID:
    chosen, note = MODEL_ID, "identifiant fourni explicitement"
elif requested["accessible"]:
    chosen, note = cfg.requested_model_id, "identifiant demandé accessible"
elif ACCEPT_ALTERNATIVE:
    chosen, note = KNOWN_ALTERNATIVE_MODEL_ID, ("alternative acceptée explicitement : adaptateur LoRA Derja publié par "
                                                "Artess99 sur Qwen/Qwen3-8B ; provenance ESPRIT non vérifiable ; licence non déclarée")
else:
    raise SystemExit(
        "⛔ Le modèle demandé est introuvable. Choisissez :\n"
        "  • MODEL_ID = \"Qwen/Qwen3-4B\" (recommandé) ou identifiant exact (dépôt privé -> secret HF_TOKEN), ou\n"
        f"  • ACCEPT_ALTERNATIVE = True pour {KNOWN_ALTERNATIVE_MODEL_ID}.\n"
        "Différences de l'alternative : c'est un ADAPTATEUR LoRA (pas un modèle fusionné), la fiche ne précise ni la "
        "licence, ni les données, ni l'auteur institutionnel ; la base Qwen/Qwen3-8B est sous Apache-2.0.")
rep = inspect_repo(chosen, HF_TOKEN)
if not rep["accessible"]:
    raise SystemExit(f"⛔ {chosen} inaccessible : {rep['problems']}")
print(json.dumps({k: rep.get(k) for k in ("repo_id", "sha", "is_adapter", "license", "base_model_id", "gated",
                                           "private", "total_size_gb", "has_tokenizer", "has_chat_template",
                                           "adapter_config", "problems")}, indent=1, ensure_ascii=False))
''', "Choix du modèle"),
    code(r'''
from smartcampus_ft.hub import check_base_compat
base_id = rep.get("base_model_id") if rep["is_adapter"] else chosen
base = check_base_compat(base_id, HF_TOKEN)
print("Base :", base_id, "| licence :", base.get("license"), "| architectures :", base.get("architectures"))
print("Compatible QLoRA/bitsandbytes :", base.get("qlora_compatible"))
print("Attention :", json.dumps(base.get("attention"), indent=1))
if not base.get("qlora_compatible"):
    raise SystemExit("⛔ Architecture non prévue pour ce pipeline : vérifier manuellement avant de continuer.")
if rep["is_adapter"] and rep["adapter_config"].get("r") and (rep["adapter_config"]["r"], rep["adapter_config"]["lora_alpha"]) != (cfg.lora_r, cfg.lora_alpha):
    print("ℹ️ En stratégie « continue », r/alpha sont imposés par l'adaptateur existant.")

cfg.model_id, cfg.model_revision = chosen, rep["sha"]
cfg.is_adapter, cfg.base_model_id = rep["is_adapter"], (base_id if rep["is_adapter"] else None)
cfg.tokenizer_id = chosen if rep.get("has_tokenizer") else base_id
cfg.adapter_strategy = ADAPTER_STRATEGY if rep["is_adapter"] else "fresh"
cfg.model_resolution_note = note
from smartcampus_ft.config import run_name_for, ollama_name_for
cfg.run_name, cfg.ollama_model_name = run_name_for(chosen), ollama_name_for(chosen)
print("Run :", cfg.run_name, "| modèle Ollama :", cfg.ollama_model_name)
print("✅ Configuration enregistrée :", cfg.save())
''', "Compatibilité + enregistrement de la résolution"),
    code(r'''
import torch
from smartcampus_ft.gpu import require_gpu, resolve_compute_dtype, free_cuda_memory, gpu_info
from smartcampus_ft.training import load_tokenizer, load_quantized_model, detect_lora_targets
from smartcampus_ft.evaluation import generate
from transformers import AutoConfig
from smartcampus_ft.gpu import estimate_qlora_memory, preflight_vram
info = require_gpu()
DTYPE = resolve_compute_dtype(cfg.compute_dtype, info)
tok, tok_id = load_tokenizer(cfg, HF_TOKEN)
print("Tokenizer :", tok_id, "| vocab :", len(tok), "| pad :", tok.pad_token, "| eos :", tok.eos_token)
BASE_CFG = AutoConfig.from_pretrained(cfg.base_model_id if cfg.is_adapter else cfg.model_id, token=HF_TOKEN).to_dict()
est_inf = estimate_qlora_memory(BASE_CFG, 2048, cfg.lora_r, training=False)
est_train = estimate_qlora_memory(BASE_CFG, 1024, cfg.lora_r, training=True)
print("Estimation VRAM (Go) — inférence 2048 tokens :", est_inf["total"], "| entraînement 1024 tokens :", est_train)
pf = preflight_vram(est_inf["total"], gpu_info())
print("Contrôle avant chargement :", pf)
if not pf["ok"]:
    raise SystemExit("⛔ " + pf["advice"])
t0 = time.time()
model = load_quantized_model(cfg, HF_TOKEN, DTYPE)
print(f"Modèle 4-bit chargé en {time.time() - t0:.0f} s | empreinte : {model.get_memory_footprint() / 1024**3:.2f} Go "
      f"| VRAM max : {torch.cuda.max_memory_allocated() / 1024**3:.2f} Go")
print("Modules ciblables par LoRA :", detect_lora_targets(model))
''', "Chargement 4-bit NF4 (test réel)"),
    code(r'''
import torch
from peft import PeftModel
model.config.use_cache = True
test_model = PeftModel.from_pretrained(model, cfg.model_id, revision=cfg.model_revision, token=HF_TOKEN) \
    if cfg.is_adapter else model
for q in ["Bonjour, quelles formations propose l'IIT ?", "chnowa el chourout bech nodkhol licence informatique ?"]:
    g = generate(test_model, tok, [{"role": "user", "content": q}], max_new_tokens=96, enable_thinking=cfg.enable_thinking)
    print(f"\n❓ {q}\n💬 {g['text'][:500]}\n⏱️ {g['latency_s']} s, {g['tokens_per_s']} tokens/s")
''', "Génération de contrôle (modèle de départ)"),
    code(r'''
# Test de forward FP16 sur 2 exemples réels du dataset : la loss doit être finie (le T4 n'a pas de BF16).
from smartcampus_ft.training import sanity_forward
from smartcampus_ft.dataset_builder import read_jsonl
DATA_DIR = cfg.datasets_dir / cfg.dataset_dir_name
if not (DATA_DIR / "train.jsonl").exists():
    DATA_DIR = CODE_DIR / "data" / cfg.dataset_dir_name
losses = sanity_forward(test_model, tok, read_jsonl(DATA_DIR / "train.jsonl")[:8], max_len=1024,
                        enable_thinking=cfg.enable_thinking)
print("✅ Loss initiale finie :", [round(l, 3) for l in losses],
      f"| VRAM max : {torch.cuda.max_memory_allocated() / 1024**3:.2f} Go")
del test_model, model
free_cuda_memory()
''', "Test de forward FP16 (avant tout entraînement)"),
]

NB04 = [
    md(f"""
# 04 — Entraînement QLoRA (réel) avec checkpoints sur Drive
{badge("04_qlora_training.ipynb")}

- Charge le dataset préparé (notebook 02) et le modèle résolu (notebook 03).
- Adapte batch / accumulation / longueur de séquence à la mémoire GPU (le produit batch × accumulation est conservé).
- Loss calculée **uniquement sur les tokens de réponse** (system, contexte et question masqués à -100).
- Checkpoints écrits sur Drive toutes les `save_steps` étapes ; **relancer simplement ce notebook reprend
  automatiquement au dernier checkpoint valide** après une déconnexion.
- Récupération automatique d'un CUDA OOM (réduction de charge puis reprise).
"""),
    code(BOOTSTRAP, "Google Drive + code du pipeline"),
    code(INSTALL, "Dépendances"),
    code(CONFIG + TOKEN + r'''
if cfg.is_adapter is None:
    raise SystemExit("⛔ Exécutez d'abord 03_model_loading.ipynb (résolution du modèle).")
''', "Configuration + HF_TOKEN"),
    code(r'''
# Paramètres modifiables pour ce run (enregistrés dans pipeline_config.json)
RESUME = True                 # reprendre au dernier checkpoint valide s'il existe
SMOKE_TEST_STEPS = 10         # MODE 1 (défaut) : essai de 10 étapes. MODE 2 : mettre 0 = entraînement complet
CONFIRM_FULL_TRAINING = False # MODE 2 uniquement : passer à True APRÈS avoir validé le smoke test et le dataset
REQUIRE_SMOKE_PASS = True     # MODE 2 : exige un smoke_report.json réussi pour ce run

from smartcampus_ft.training import smoke_report_path, check_full_training_allowed
if not SMOKE_TEST_STEPS:
    gate = check_full_training_allowed(cfg, CONFIRM_FULL_TRAINING, REQUIRE_SMOKE_PASS)
    print("Contrôle avant entraînement complet :", gate)
    if not gate["allowed"]:
        raise SystemExit("⛔ Entraînement complet bloqué : " + gate["reason"])
cfg.extra["max_steps"] = SMOKE_TEST_STEPS or None
if SMOKE_TEST_STEPS:  # dossiers séparés : un essai rapide ne doit jamais être « repris » par le vrai run
    cfg.run_name = f"{cfg.run_name}-smoke"
    RESUME = False    # un smoke test repart toujours de zéro pour mesurer proprement
    print("🧪 MODE 1 — smoke test de", SMOKE_TEST_STEPS, "étapes : dossiers", cfg.checkpoints_dir,
          "(configuration Drive non modifiée)")
else:
    print("🚀 MODE 2 — entraînement complet confirmé :", cfg.run_name)
from smartcampus_ft.gpu import require_gpu, resolve_compute_dtype, auto_training_params, gpu_info
info = require_gpu()
DTYPE = resolve_compute_dtype(cfg.compute_dtype, info)
params = auto_training_params(info["total_gb"], cfg.to_dict()) if cfg.auto_adapt_to_gpu else \
    {"per_device_train_batch_size": cfg.per_device_train_batch_size,
     "gradient_accumulation_steps": cfg.gradient_accumulation_steps, "seq_cap": cfg.max_seq_len, "tier": "manuel"}
print(f"GPU {info['name']} ({info['total_gb']} Go) -> palier {params['tier']} | dtype {DTYPE} | "
      f"batch {params['per_device_train_batch_size']} × accumulation {params['gradient_accumulation_steps']}")
''', "Adaptation au GPU"),
    code(r'''
from smartcampus_ft.dataset_builder import read_jsonl
from smartcampus_ft.training import load_tokenizer
from smartcampus_ft.chat_format import token_lengths, percentile, choose_max_seq_len
DATA_DIR = cfg.datasets_dir / cfg.dataset_dir_name
if not (DATA_DIR / "train.jsonl").exists():
    DATA_DIR = CODE_DIR / "data" / cfg.dataset_dir_name
    print("ℹ️ Dataset Drive absent : utilisation de la version du dépôt", DATA_DIR)
print("Dataset :", DATA_DIR)
train_ex, val_ex = read_jsonl(DATA_DIR / "train.jsonl"), read_jsonl(DATA_DIR / "validation.jsonl")
tok, tok_id = load_tokenizer(cfg, HF_TOKEN)
lengths = token_lengths(tok, train_ex, cfg.enable_thinking)
print(f"{len(train_ex)} exemples train / {len(val_ex)} validation | tokens : p50={percentile(lengths, 50)} "
      f"p95={percentile(lengths, 95)} max={max(lengths)}")
seq = choose_max_seq_len(lengths, cfg.max_seq_len, params["seq_cap"])
print("Longueur de séquence :", json.dumps(seq, ensure_ascii=False))
MAX_LEN = seq["chosen"]

# Contrôle de la VRAM LIBRE avant chargement (estimation, pas une mesure)
from transformers import AutoConfig
from smartcampus_ft.gpu import estimate_qlora_memory, preflight_vram, max_seq_len_for_vram, release_previous_models
_freed = release_previous_models(globals())  # modèle du smoke test encore chargé si on relance dans la même session
if _freed:
    print("Mémoire GPU libérée (exécution précédente) :", _freed, "| libre :", gpu_info().get("free_gb"), "Go")
BASE_CFG = AutoConfig.from_pretrained(cfg.base_model_id if cfg.is_adapter else cfg.model_id, token=HF_TOKEN).to_dict()
est = estimate_qlora_memory(BASE_CFG, MAX_LEN, cfg.lora_r, params["per_device_train_batch_size"])
pf = preflight_vram(est["total"], gpu_info())
print("Estimation VRAM entraînement (Go) :", est, "\nContrôle :", pf)
if not pf["ok"]:
    fit = max_seq_len_for_vram(BASE_CFG, pf["free_gb"], cfg.lora_r)
    if fit is None or fit < 512:
        raise SystemExit("⛔ " + pf["advice"])
    print(f"⚠️ max_len réduit de {MAX_LEN} à {fit} pour tenir dans la VRAM libre.")
    MAX_LEN = fit
''', "Dataset + longueur de séquence"),
    code(r'''
import torch
from smartcampus_ft.training import load_quantized_model, attach_lora, snapshot_lora
model = load_quantized_model(cfg, HF_TOKEN, DTYPE)
model, lora_info = attach_lora(model, cfg, HF_TOKEN)
model.print_trainable_parameters()
print(json.dumps(lora_info, indent=1, ensure_ascii=False))
from smartcampus_ft.training import sanity_forward
sanity_losses = sanity_forward(model, tok, train_ex[:8], MAX_LEN, cfg.enable_thinking)  # lève une erreur si NaN/inf
print("Loss initiale (doit être finie) :", sanity_losses)
print(f"VRAM après chargement : {torch.cuda.memory_allocated() / 1024**3:.2f} Go")
before = snapshot_lora(model)
''', "Modèle 4-bit + adaptateur LoRA entraînable"),
    code(r'''
from smartcampus_ft.training import train_with_recovery
t0 = time.time()
trainer, train_result, run_report = train_with_recovery(
    model, tok, cfg, train_ex, val_ex, compute_dtype=DTYPE,
    batch_size=params["per_device_train_batch_size"], grad_accum=params["gradient_accumulation_steps"],
    max_len=MAX_LEN, resume=RESUME)
print(f"✅ Entraînement terminé en {(time.time() - t0) / 60:.1f} min")
print(train_result.metrics)
print(f"VRAM max mesurée : {torch.cuda.max_memory_allocated() / 1024**3:.2f} Go (estimation : {est['total']} Go)")
if SMOKE_TEST_STEPS:
    from smartcampus_ft.training import project_duration
    sps = train_result.metrics["train_runtime"] / max(1, trainer.state.global_step)
    proj = project_duration(sps, len(train_ex), run_report["final_batch_size"], run_report["final_grad_accum"],
                            cfg.num_train_epochs, cfg.colab_session_hours)
    print("⏱️ Projection pour le vrai run (extrapolation de l'essai, pas une mesure) :", proj)
''', "Entraînement"),
    code(r'''
from smartcampus_ft.training import lora_delta, plot_losses, save_final_artifacts
delta = lora_delta(before, model)
print("Variation des poids LoRA (preuve d'entraînement réel) :", delta)
if delta["tensors_changed"] == 0:
    raise RuntimeError("Les poids LoRA n'ont pas changé : entraînement inefficace.")
eval_metrics = trainer.evaluate()
print("Validation finale :", eval_metrics)
history = trainer.state.log_history
png = plot_losses(history, cfg.logs_dir / "loss_curve.png")
meta = {"train_metrics": train_result.metrics, "final_eval": eval_metrics, "lora_info": lora_info,
        "lora_delta": delta, "seq_len_decision": seq, "gpu": info, "compute_dtype": DTYPE, "run_report": run_report,
        "dataset_dir": str(DATA_DIR), "smoke_test_steps": SMOKE_TEST_STEPS}
out = save_final_artifacts(model, tok, cfg, meta, HF_TOKEN)
(cfg.logs_dir / "log_history.json").write_text(json.dumps(history, indent=1), encoding="utf-8")
if not SMOKE_TEST_STEPS:
    cfg.save()
print("✅ Adaptateur + tokenizer + configuration sauvegardés :", out)
if png:
    from IPython.display import Image, display
    display(Image(str(png)))

# Rapport du smoke test (MODE 1) : condition d'accès au MODE 2
from smartcampus_ft.training import find_last_valid_checkpoint, write_smoke_report
if SMOKE_TEST_STEPS:
    report = write_smoke_report(cfg, {
        "steps_done": trainer.state.global_step, "steps_requested": SMOKE_TEST_STEPS,
        "initial_losses": sanity_losses, "train_loss": train_result.metrics.get("train_loss"),
        "eval_loss": eval_metrics.get("eval_loss"), "lora_tensors_changed": delta["tensors_changed"],
        "checkpoint": find_last_valid_checkpoint(cfg.checkpoints_dir, quarantine=False),
        "adapter_saved": (out / "adapter_model.safetensors").exists(),
        "vram_max_gb": round(torch.cuda.max_memory_allocated() / 1024**3, 2), "vram_estimate_gb": est["total"],
        "seconds_per_step": round(sps, 1), "projection": proj, "max_len": MAX_LEN, "compute_dtype": DTYPE,
        "gpu": info.get("name"), "model_id": cfg.model_id, "dataset_dir": str(DATA_DIR)})
    print(json.dumps(report, indent=1, ensure_ascii=False))
    print("✅ SMOKE TEST RÉUSSI" if report["passed"] else "❌ SMOKE TEST ÉCHOUÉ : " + "; ".join(report["failures"]))
''', "Vérification, sauvegarde finale et courbes"),
]

NB05 = [
    md(f"""
# 05 — Évaluation avant / après sur le même jeu de test
{badge("05_model_evaluation.ipynb")}

Comparaison sur le **jeu de test indépendant** (documents jamais vus à l'entraînement) :
loss et perplexité par langue, génération (temps d'inférence, ROUGE-L), contrôles automatiques
(citation de source, nombres inventés, réserve sur les frais, information absente, clarification,
cohérence de langue), puis questions SA-32 et sondes d'orientation avec un contexte récupéré comme en production.
Tous les chiffres sont calculés par ce notebook ; une grille CSV permet l'annotation humaine.
"""),
    code(BOOTSTRAP, "Google Drive + code du pipeline"),
    code(INSTALL, "Dépendances"),
    code(CONFIG + TOKEN + r'''
if not (cfg.adapter_dir / "adapter_config.json").exists():
    raise SystemExit("⛔ Adaptateur entraîné introuvable : exécutez 04_qlora_training.ipynb.")
EVAL_MAX_EXAMPLES = cfg.eval_max_examples   # None = tout le jeu de test
USE_PRODUCTION_PROMPT = cfg.eval_use_production_prompt
''', "Configuration"),
    code(r'''
from smartcampus_ft.dataset_builder import read_jsonl
from smartcampus_ft.evaluation import build_open_question_examples, with_production_prompt, stratified_sample
DATA_DIR = cfg.datasets_dir / cfg.dataset_dir_name
if not (DATA_DIR / "test.jsonl").exists():
    DATA_DIR = CODE_DIR / "data" / cfg.dataset_dir_name
test_full = read_jsonl(DATA_DIR / "test.jsonl")          # loss / perplexité : tout le test
test_ex = stratified_sample(test_full, EVAL_MAX_EXAMPLES)  # générations : échantillon stratifié langue × tâche
src = CODE_DIR / "data" / "processed"
corpus = json.loads((src / "sources" / "corpus_rag_iit_isb.json").read_text(encoding="utf-8"))
backend = json.loads((src / "backend_prompts.json").read_text(encoding="utf-8"))
sa32 = json.loads((src / "sources" / "eval_questions_sa32.json").read_text(encoding="utf-8"))["questions"]
probes = json.loads((CODE_DIR / "data" / "orientation_probes.json").read_text(encoding="utf-8"))["questions"]
prod_tpl = backend["system_prompt_template"] if USE_PRODUCTION_PROMPT else None
if prod_tpl:
    test_full = with_production_prompt(test_full, corpus, prod_tpl)
    test_ex = with_production_prompt(test_ex, corpus, prod_tpl)
EVAL_FILE = DATA_DIR / "evaluation.jsonl"   # SA-32 figé (dataset v2), contexte récupéré comme en production
if EVAL_FILE.exists() and not prod_tpl:
    open_ex = read_jsonl(EVAL_FILE) + build_open_question_examples(probes, corpus, backend["keywords"])
else:
    open_ex = build_open_question_examples(sa32 + probes, corpus, backend["keywords"], prod_tpl)
from collections import Counter
print("Test (loss) :", len(test_full), "| test (génération) :", len(test_ex),
      dict(Counter((e["language"], e["task"]) for e in test_ex)), "| questions ouvertes :", len(open_ex))
''', "Jeux d'évaluation"),
    code(r'''
from smartcampus_ft.gpu import require_gpu, resolve_compute_dtype
from smartcampus_ft.training import load_tokenizer
from smartcampus_ft.evaluation import load_eval_model
info = require_gpu()
DTYPE = resolve_compute_dtype(cfg.compute_dtype, info)
tok, _ = load_tokenizer(cfg, HF_TOKEN)
tok.padding_side = "left"
model, before_label = load_eval_model(cfg, HF_TOKEN, DTYPE)
print("Variantes :", before_label, "| après = adaptateur entraîné", cfg.adapter_dir)
''', "Chargement des deux variantes"),
    code(r'''
from smartcampus_ft.evaluation import use_variant, loss_by_language, run_generation_eval, aggregate
OUT = cfg.evaluation_dir
OUT.mkdir(parents=True, exist_ok=True)
val_full = read_jsonl(DATA_DIR / "validation.jsonl")
if prod_tpl:
    val_full = with_production_prompt(val_full, corpus, prod_tpl)
results, records = {}, {}
for variant in ("before", "after"):
    print(f"\n===== Variante : {variant} =====")
    with use_variant(model, variant):
        val_losses = loss_by_language(model, tok, val_full, max_len=2048, enable_thinking=cfg.enable_thinking)
        losses = loss_by_language(model, tok, test_full, max_len=2048, enable_thinking=cfg.enable_thinking)
        gen = run_generation_eval(model, tok, test_ex, cfg.eval_max_new_tokens, cfg.enable_thinking)
        opn = run_generation_eval(model, tok, open_ex, cfg.eval_max_new_tokens, cfg.enable_thinking)
    records[variant] = {"test": gen, "open": opn}
    results[variant] = {"validation_loss": val_losses, "loss": losses, "generation": aggregate(gen),
                        "open_questions": aggregate(opn)}
    for name, recs in (("test_generations", gen), ("open_generations", opn)):
        with open(OUT / f"{name}_{variant}.jsonl", "w", encoding="utf-8") as fh:
            for r in recs:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    (OUT / f"metrics_{variant}.json").write_text(json.dumps(results[variant], indent=1, ensure_ascii=False), encoding="utf-8")
print("✅ Résultats bruts enregistrés dans", OUT)
''', "Évaluation (loss, génération, contrôles)"),
    code(r'''
import pandas as pd
from smartcampus_ft.evaluation import compare
rows = []
for lang, v in results["before"]["loss"].items():
    if isinstance(v, dict) and lang in results["after"]["loss"]:
        a = results["after"]["loss"][lang]
        rows.append({"langue": lang, "loss avant": v["loss"], "loss après": a["loss"],
                     "perplexité avant": v["perplexity"], "perplexité après": a["perplexity"], "tokens": v["tokens"]})
display(pd.DataFrame(rows).set_index("langue"))
print("Loss / perplexité — validation complète (tous les exemples)")
display(pd.DataFrame([{"langue": l, "loss avant": v["loss"], "loss après": results["after"]["validation_loss"][l]["loss"],
                       "perplexité avant": v["perplexity"],
                       "perplexité après": results["after"]["validation_loss"][l]["perplexity"]}
                      for l, v in results["before"]["validation_loss"].items()
                      if isinstance(v, dict) and l in results["after"]["validation_loss"]]).set_index("langue"))
keys = ["n", "chrf", "rougeL_f1", "support_rate", "cites_source", "no_invented_numbers", "no_fake_citation",
        "no_verified_claim", "fee_caveat", "no_info_handled", "clarification_asked", "off_topic_refused",
        "language_consistent", "instruction_score", "latency_s", "tokens_per_s"]
for scope in ("by_language", "by_task"):
    tbl = {}
    for variant in ("before", "after"):
        for k, m in results[variant]["generation"][scope].items():
            tbl[(k, variant)] = {kk: m.get(kk) for kk in keys}
    print(f"\nGénération sur le test — {scope}")
    display(pd.DataFrame(tbl).T)
cmp = pd.DataFrame(compare(results["before"], results["after"]))
cmp.to_csv(OUT / "comparison_before_after.csv", index=False)
print("\nQuestions ouvertes (SA-32 + orientation), toutes langues :")
display(pd.DataFrame({v: results[v]["open_questions"]["_all"] for v in ("before", "after")}))
# Comparaison appariée (mêmes exemples) : delta moyen, IC 95 % bootstrap, victoires / égalités / défaites
from smartcampus_ft.evaluation import compare_records
paired = compare_records(records["before"]["test"], records["after"]["test"])
paired_open = compare_records(records["before"]["open"], records["after"]["open"], metrics=("instruction_score",))
(OUT / "paired_bootstrap.json").write_text(json.dumps({"test": paired, "open": paired_open}, indent=1), encoding="utf-8")
print("\nDelta après - avant (IC 95 %, V/E/D) sur le test, par langue :")
display(pd.DataFrame({scope: {m: f"{v['mean_delta']:+.3f} {v['ci95']} (V{v['wins']}/E{v['ties']}/D{v['losses']})"
                              for m, v in ms.items() if v.get("n")} for scope, ms in paired.items()}))
sa32_before = {r["id"]: r for r in records["before"]["open"]}
print("\nSA-32 : comportement attendu selon la répondabilité (refus / clarification / citation) :")
display(pd.DataFrame([{"id": r["id"], "répondabilité": r["answerability"],
                       "OK avant": sa32_before[r["id"]].get("sa32_behavior_ok"), "OK après": r.get("sa32_behavior_ok")}
                      for r in records["after"]["open"] if r.get("answerability")]))
''', "Comparaison avant / après"),
    code(r'''
import pandas as pd
b = [json.loads(l) for l in open(OUT / "open_generations_before.jsonl", encoding="utf-8")]
a = [json.loads(l) for l in open(OUT / "open_generations_after.jsonl", encoding="utf-8")]
for rb, ra in list(zip(b, a))[:8]:
    print("=" * 110, f"\n[{rb['language']}] {rb['id']} — {rb['question']}")
    print(f"--- AVANT ({rb['latency_s']} s) :\n{rb['output'][:600]}")
    print(f"--- APRÈS ({ra['latency_s']} s) :\n{ra['output'][:600]}")
# Grille d'annotation humaine (à remplir : 1 à 5)
grid = pd.DataFrame([{"id": rb["id"], "langue": rb["language"], "question": rb["question"],
                      "réponse_avant": rb["output"], "réponse_après": ra["output"],
                      "pertinence_avant": "", "pertinence_après": "", "exactitude_avant": "", "exactitude_après": "",
                      "langue_ok_avant": "", "langue_ok_après": "", "commentaire": ""} for rb, ra in zip(b, a)])
grid.to_csv(OUT / "human_annotation_grid.csv", index=False)
print("\nGrille d'annotation :", OUT / "human_annotation_grid.csv")
''', "Exemples de réponses + grille d'annotation"),
    code(r'''
def fmt(x):
    return "-" if x is None else (f"{x:.3f}" if isinstance(x, float) else str(x))
ga, gb = results["after"]["generation"]["_all"], results["before"]["generation"]["_all"]
lines = [f"# Évaluation {cfg.run_name}", "", f"- Modèle : `{cfg.model_id}` (révision `{cfg.model_revision}`)",
         f"- {before_label}", f"- Jeu de test : {len(test_ex)} exemples (`{DATA_DIR}`)",
         f"- Prompt : {'production (backend)' if USE_PRODUCTION_PROMPT else 'compact d’entraînement'}", "",
         "| Métrique (test, toutes langues) | Avant | Après |", "|---|---|---|"]
lines += [f"| loss | {fmt(results['before']['loss']['_all']['loss'])} | {fmt(results['after']['loss']['_all']['loss'])} |",
          f"| perplexité | {fmt(results['before']['loss']['_all']['perplexity'])} | {fmt(results['after']['loss']['_all']['perplexity'])} |"]
for k in keys[1:]:
    lines.append(f"| {k} | {fmt(gb.get(k))} | {fmt(ga.get(k))} |")
lines += ["", "Les contrôles automatiques sont des indicateurs ; compléter par human_annotation_grid.csv."]
(OUT / "report.md").write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines))
''', "Rapport"),
]

NB06 = [
    md(f"""
# 06 — Sauvegarde et inventaire Google Drive
{badge("06_save_to_drive.ipynb")}

Les checkpoints, l'adaptateur, le tokenizer, la configuration, les logs et l'évaluation sont déjà écrits
sur Drive par les notebooks 04 et 05. Ce notebook vérifie l'intégrité de chaque artefact, produit un
manifeste (tailles + SHA-256), crée une archive téléchargeable de l'adaptateur et, en option,
publie l'adaptateur dans un dépôt Hugging Face **privé**.
"""),
    code(BOOTSTRAP, "Google Drive + code du pipeline"),
    code(CONFIG, "Configuration"),
    code(r'''
# Choix du run à inventorier. "" = automatique : le run complet s'il existe, sinon le smoke test.
RUN_NAME = ""
FULL_RUN = cfg.run_name
def _has_adapter(name):
    return (cfg.root / "adapters" / name / "adapter_model.safetensors").exists()
runs_found = sorted({p.name for sub in ("adapters", "checkpoints", "logs") if (cfg.root / sub).exists()
                     for p in (cfg.root / sub).iterdir() if p.is_dir()})
print("Runs trouvés sur Drive :", runs_found or "aucun")
if RUN_NAME:
    cfg.run_name = RUN_NAME
elif not _has_adapter(FULL_RUN) and _has_adapter(f"{FULL_RUN}-smoke"):
    cfg.run_name = f"{FULL_RUN}-smoke"
IS_SMOKE = cfg.run_name.endswith("-smoke")
NOTHING_TO_SAVE = not _has_adapter(cfg.run_name)
print("Run inventorié :", cfg.run_name)
if NOTHING_TO_SAVE:
    print(f"\n⚠️ Aucun adaptateur pour « {cfg.run_name} » : l'entraînement n'a pas encore produit de résultat.\n"
          "   Ce notebook sert APRÈS le notebook 04. Ordre : 01 → 02 → 03 → 04 (smoke test), puis 04 en MODE 2\n"
          "   (SMOKE_TEST_STEPS = 0, CONFIRM_FULL_TRAINING = True), puis 05 → 06 → 07.\n"
          "   Les cellules suivantes se contentent d'afficher l'inventaire, sans rien créer.")
elif IS_SMOKE:
    print("\nℹ️ Seul le smoke test (10 étapes) existe : son adaptateur sert à vérifier le pipeline, "
          "il n'est PAS un modèle utilisable. L'entraînement complet (MODE 2) reste à faire.")
''', "Choix du run"),
    code(r'''
import hashlib
def sha256(p, chunk=1 << 20):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(chunk), b""):
            h.update(b)
    return h.hexdigest()
required = {
    "adaptateur LoRA": cfg.adapter_dir / "adapter_model.safetensors",
    "config adaptateur": cfg.adapter_dir / "adapter_config.json",
    "tokenizer": cfg.adapter_dir / "tokenizer_config.json",
    "config du modèle de base": cfg.adapter_dir / "base_model_config" / "config.json",
    "métadonnées d'entraînement": cfg.adapter_dir / "training_metadata.json",
    "journal d'entraînement": cfg.logs_dir / "train_log.jsonl",
    "dataset (train)": cfg.datasets_dir / cfg.dataset_dir_name / "train.jsonl",
    "dataset (rapport)": cfg.datasets_dir / cfg.dataset_dir_name / "DATASET_REPORT.md",
    "évaluation": cfg.evaluation_dir / "report.md",
}
if IS_SMOKE:
    required["rapport du smoke test"] = cfg.logs_dir / "smoke_report.json"
optional = {"évaluation"} | ({"métadonnées d'entraînement"} if IS_SMOKE else set())  # 05 n'est pas lancé sur un smoke test
manifest, missing = {}, []
for label, p in required.items():
    if p.exists():
        manifest[label] = {"path": str(p), "size_mb": round(p.stat().st_size / 1024**2, 2), "sha256": sha256(p)}
        print(f"✅ {label:28s} {manifest[label]['size_mb']:9.2f} Mo  {p}")
    elif label in optional:
        print(f"➖ {label:28s} pas encore produit (notebook {'05' if label == 'évaluation' else '04'})")
    else:
        missing.append(label)
        print(f"❌ {label:28s} manquant : {p}")
from smartcampus_ft.training import find_last_valid_checkpoint
last = find_last_valid_checkpoint(cfg.checkpoints_dir, quarantine=False)
print("\nDernier checkpoint valide :", last)
manifest["_last_checkpoint"] = last
manifest["_missing"] = missing
if not NOTHING_TO_SAVE:
    manifest_path = cfg.root / "logs" / f"manifest_{cfg.run_name}.json"
    _ = manifest_path.write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    print("Manifeste :", manifest_path)
print("\n" + ("✅ Tous les artefacts obligatoires sont présents." if not missing else f"❌ Manquants : {', '.join(missing)}"))
''', "Inventaire + intégrité"),
    code(r'''
import shutil
if NOTHING_TO_SAVE:
    print("⏭️ Pas d'archive : aucun adaptateur à sauvegarder (voir la cellule « Choix du run »).")
else:
    archive = shutil.make_archive(str(cfg.adapter_dir.parent / f"{cfg.run_name}-adapter"), "zip", cfg.adapter_dir)
    print("Archive à télécharger depuis Google Drive :", archive, f"({Path(archive).stat().st_size / 1024**2:.0f} Mo)")
    if IS_SMOKE:
        print("ℹ️ Archive d'un smoke test : utile pour vérification seulement.")
    try:
        from google.colab import files
        DOWNLOAD_NOW = False   # True = téléchargement direct par le navigateur
        if DOWNLOAD_NOW:
            files.download(archive)
    except ImportError:
        pass
''', "Archive de l'adaptateur"),
    code(r'''
# Option : publier l'adaptateur sur un dépôt Hugging Face PRIVÉ (désactivé par défaut).
PUSH_TO_HUB = False
HUB_REPO = ""   # ex. "votre-compte/smartcampus-derja-qwen3-4b-lora"
if PUSH_TO_HUB and (NOTHING_TO_SAVE or IS_SMOKE):
    print("⏭️ Publication refusée : pas d'adaptateur issu d'un entraînement complet.")
elif PUSH_TO_HUB:
    from smartcampus_ft.hub import get_hf_token
    from huggingface_hub import HfApi
    if not HUB_REPO:
        raise SystemExit("Renseigner HUB_REPO.")
    api = HfApi(token=get_hf_token(cfg.hf_token_secret_name))
    api.create_repo(HUB_REPO, private=True, exist_ok=True)
    api.upload_folder(folder_path=str(cfg.adapter_dir), repo_id=HUB_REPO, commit_message=f"Adaptateur {cfg.run_name}")
    print("✅ Publié (privé) :", HUB_REPO)
else:
    print("Publication Hub désactivée (PUSH_TO_HUB=False).")
''', "Option : dépôt Hugging Face privé"),
    code(r'''
# Nettoyage OPTIONNEL des anciens checkpoints (désactivé : rien n'est supprimé par défaut).
CLEAN_OLD_CHECKPOINTS = False
ckpts = sorted(cfg.checkpoints_dir.glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[-1]))
print("Checkpoints présents :", [p.name for p in ckpts])
if CLEAN_OLD_CHECKPOINTS and len(ckpts) > 1:
    for p in ckpts[:-1]:
        shutil.rmtree(p)
        print("supprimé :", p.name)
''', "Option : nettoyage des checkpoints"),
]

NB07 = [
    md(f"""
# 07 — Fusion, export GGUF Q4_K_M et Modelfile Ollama
{badge("07_export_gguf.ipynb")}

1. Télécharge le modèle de base (safetensors) ; 2. fusionne l'adaptateur **shard par shard**
(économise la RAM : 4B ≈ 8 Go, 8B ≈ 16 Go en bf16) ; 3. vérifie que llama.cpp
supporte l'architecture ; 4. convertit en GGUF f16 puis quantifie en **Q4_K_M** ; 5. génère le Modelfile ;
6. (option B, plus légère) exporte l'adaptateur seul en GGUF pour `FROM qwen3:4b` (ou `qwen3:8b`) + `ADAPTER`.

**Prévoir ~25 Go libres sur /content et ~3 Go sur Drive pour le 4B (~45 Go et ~5,5 Go pour le 8B).** Un GPU n'est pas nécessaire pour ce notebook
(runtime CPU « RAM élevée » conseillé si disponible).

**Exécutez toutes les cellules dans l'ordre jusqu'à la 9 (bilan + synchronisation Drive) et ne fermez pas la session
avant son message final** : sinon le GGUF de 2,5 Go peut ne jamais apparaître dans Google Drive. Chaque étape s'arrête
avec un message ⛔ explicite en cas d'échec. Avec Ollama >= 0.40, seul le GGUF fusionné (cellules 4-7) est utilisable.
"""),
    code(BOOTSTRAP, "Google Drive + code du pipeline"),
    code(INSTALL, "Dépendances"),
    code(CONFIG + TOKEN + r'''
import shutil
if not (cfg.adapter_dir / "adapter_config.json").exists():
    raise SystemExit("⛔ Adaptateur entraîné introuvable : exécutez 04_qlora_training.ipynb.")
WORK = Path("/content/export")
WORK.mkdir(parents=True, exist_ok=True)
free = shutil.disk_usage("/content").free / 1024**3
need = 45 if "8b" in cfg.run_name.lower() else 25
print(f"Run : {cfg.run_name} | adaptateur : {cfg.adapter_dir}")
print(f"Espace libre /content : {free:.0f} Go (nécessaire ≈ {need} Go)")
if free < need:
    print(f"⚠️ Moins de {need} Go libres : la conversion f16 risque d'échouer. Supprimez /content/export/* ou utilisez l'option B.")
free_drive = shutil.disk_usage(DRIVE_ROOT).free / 1024**3
print(f"Espace libre Google Drive : {free_drive:.1f} Go (nécessaire ≈ 3 Go pour le 4B, 5,5 Go pour le 8B)")
''', "Configuration + espace disque"),
    code(r'''
from huggingface_hub import snapshot_download
BASE_ID = cfg.base_model_id if cfg.is_adapter else cfg.model_id
BASE_REV = None if cfg.is_adapter else cfg.model_revision
base_dir = Path(snapshot_download(BASE_ID, revision=BASE_REV, token=HF_TOKEN, local_dir=str(WORK / "base"),
                                  allow_patterns=["*.safetensors", "*.json", "*.txt", "*.jinja", "*.model", "*.tiktoken"]))
acfg = json.loads((cfg.adapter_dir / "adapter_config.json").read_text())
print("Base téléchargée :", base_dir, "| base déclarée par l'adaptateur :", acfg.get("base_model_name_or_path"))
if acfg.get("base_model_name_or_path") not in (BASE_ID, None) and cfg.is_adapter:
    print("⚠️ L'adaptateur déclare une autre base : vérifier avant de continuer.")
''', "1. Modèle de base"),
    code(r'''
from smartcampus_ft.merge import merge_shardwise
merged_dir = WORK / "merged"
# L'adaptateur final contient déjà l'adaptateur Derja poursuivi (stratégie « continue ») : une seule fusion.
report = merge_shardwise(base_dir, [cfg.adapter_dir], merged_dir, tokenizer_dir=cfg.adapter_dir)
print(json.dumps(report, indent=1))
if cfg.save_merged_model_to_drive:
    shutil.copytree(merged_dir, cfg.merged_dir, dirs_exist_ok=True)
    print("Modèle fusionné copié sur Drive :", cfg.merged_dir)
else:
    (cfg.merged_dir).mkdir(parents=True, exist_ok=True)
    (cfg.merged_dir / "merge_report.json").write_text(json.dumps(report, indent=1))
    print("ℹ️ Modèle fusionné (~16 Go) conservé seulement sur /content (save_merged_model_to_drive=False).")
''', "2. Fusion shard par shard"),
    code(r'''
LLAMA = WORK / "llama.cpp"
if not LLAMA.exists():
    cmd = ["git", "clone", "--depth", "1", cfg.llama_cpp_repo, str(LLAMA)]
    if cfg.llama_cpp_ref:
        cmd[3:3] = ["--branch", cfg.llama_cpp_ref]
    subprocess.run(cmd, check=True)
print(subprocess.run(["git", "-C", str(LLAMA), "log", "-1", "--format=%H %cd"], capture_output=True, text=True).stdout)
# Dépendances de conversion SANS réinstaller torch (le fichier requirements de llama.cpp peut changer sa version)
%pip install -q "$LLAMA/gguf-py" sentencepiece protobuf
arch = json.loads((merged_dir / "config.json").read_text())["architectures"][0]
# Les versions récentes de llama.cpp répartissent les classes de modèles dans plusieurs fichiers Python :
# on cherche l'architecture dans TOUT le dépôt, pas seulement dans convert_hf_to_gguf.py.
needle = (f'"{arch}"', f"'{arch}'")
hits = [p.relative_to(LLAMA) for p in LLAMA.rglob("*.py")
        if any(n in p.read_text(encoding="utf-8", errors="ignore") for n in needle)]
SUPPORTED = bool(hits)
print(f"Architecture {arch} déclarée dans llama.cpp : {SUPPORTED}", [str(h) for h in hits[:5]])
if not SUPPORTED:
    print("⚠️ Architecture non trouvée par recherche texte : la conversion sera tout de même tentée (cellule 4) ;\n"
          "   si elle échoue, le message d'erreur de llama.cpp s'affichera.")

def run_step(cmd, label, **kw):
    """Exécute une commande ; en cas d'échec, affiche la fin de la sortie et ARRÊTE le notebook (pas d'échec silencieux)."""
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print((r.stdout or "")[-3000:], "\n", (r.stderr or "")[-3000:])
        raise SystemExit(f"⛔ Échec : {label} (code {r.returncode}). Copiez la sortie ci-dessus pour diagnostic.")
    return r
''', "3. llama.cpp + vérification de l'architecture"),
    code(r'''
GGUF_DIR = WORK / "gguf"
GGUF_DIR.mkdir(exist_ok=True)
f16 = GGUF_DIR / f"{cfg.ollama_model_name}-f16.gguf"
if not (merged_dir / "config.json").exists():
    raise SystemExit("⛔ Modèle fusionné absent : réexécutez les cellules 1 et 2 (la session a peut-être redémarré).")
if not f16.exists():
    run_step([sys.executable, LLAMA / "convert_hf_to_gguf.py", merged_dir, "--outtype", "f16", "--outfile", f16],
             "conversion GGUF f16")
print(f"✅ {f16} : {f16.stat().st_size / 1024**3:.2f} Go")
''', "4. Conversion GGUF f16"),
    code(r'''
# Compilation de llama-quantize seulement (CPU, ~5-10 min)
quant_bin = LLAMA / "build" / "bin" / "llama-quantize"
if not f16.exists():
    raise SystemExit("⛔ GGUF f16 absent : exécutez la cellule 4.")
if not quant_bin.exists():
    run_step(["cmake", "-S", LLAMA, "-B", LLAMA / "build", "-DGGML_CUDA=OFF", "-DLLAMA_CURL=OFF",
              "-DLLAMA_BUILD_SERVER=OFF", "-DCMAKE_BUILD_TYPE=Release"], "configuration cmake")
    run_step(["cmake", "--build", LLAMA / "build", "--target", "llama-quantize", "-j", str(os.cpu_count())],
             "compilation de llama-quantize")
if not quant_bin.exists():
    found = [p for p in (LLAMA / "build").rglob("llama-quantize") if p.is_file()]
    if not found:
        raise SystemExit("⛔ Binaire llama-quantize introuvable après compilation.")
    quant_bin = found[0]
q = GGUF_DIR / f"{cfg.ollama_model_name}-{cfg.gguf_quantization}.gguf"
if not q.exists():
    run_step([quant_bin, f16, q, cfg.gguf_quantization], "quantification " + cfg.gguf_quantization)
size_q = q.stat().st_size / 1024**3
if size_q < 0.2 * f16.stat().st_size / 1024**3:
    raise SystemExit(f"⛔ {q.name} anormalement petit ({size_q:.2f} Go) : quantification incomplète.")
print(f"✅ {q} : {size_q:.2f} Go")
''', "5. Quantification Q4_K_M"),
    code(r'''
# Test fumée du GGUF sur CPU Colab (lent mais prouve que le fichier se charge et génère)
RUN_GGUF_SMOKE_TEST = True
simple = LLAMA / "build" / "bin" / "llama-simple"   # exemple minimal de llama.cpp (interface stable)
if RUN_GGUF_SMOKE_TEST and q.exists():
    try:
        if not simple.exists():
            subprocess.run(["cmake", "--build", str(LLAMA / "build"), "--target", "llama-simple", "-j",
                            str(os.cpu_count())], check=True)
        r = subprocess.run([str(simple), "-m", str(q), "-n", "48",
                            "Quels sont les frais de la licence informatique à l'IIT ?"],
                           capture_output=True, text=True, timeout=1800)
        print(r.stdout[-1500:] or r.stderr[-1500:])
    except Exception as exc:
        print("⚠️ Test fumée non exécuté :", exc, "— le GGUF reste testable avec `ollama run` sur le PC.")
''', "6. Test fumée du GGUF"),
    code(r'''
from smartcampus_ft.ollama_export import render_modelfile, validate_modelfile, assess_local_feasibility, ollama_commands
cfg.gguf_dir.mkdir(parents=True, exist_ok=True)
if not q.exists():
    raise SystemExit("⛔ GGUF quantifié absent : exécutez les cellules 4 et 5.")
dest = cfg.gguf_dir / q.name
free_drive = shutil.disk_usage(DRIVE_ROOT).free / 1024**3
if dest.exists() and dest.stat().st_size == q.stat().st_size:
    print("✅ Déjà présent sur Drive :", dest)
elif free_drive < q.stat().st_size / 1024**3 + 0.5:
    print(f"⚠️ Drive : {free_drive:.1f} Go libres, insuffisant pour {q.name} ({q.stat().st_size / 1024**3:.2f} Go).\n"
          "   Libérez de la place sur Drive (corbeille comprise) puis relancez cette cellule,\n"
          "   ou téléchargez directement le fichier avec la cellule 9 (DOWNLOAD_DIRECT = True).")
else:
    print(f"Copie de {q.name} vers Drive ({q.stat().st_size / 1024**3:.2f} Go, quelques minutes)…")
    shutil.copyfile(q, dest)
    if dest.stat().st_size != q.stat().st_size:
        raise SystemExit(f"⛔ Copie incomplète sur Drive ({dest.stat().st_size} / {q.stat().st_size} octets) : relancez la cellule.")
    print("✅ GGUF copié sur Drive :", dest, "— attendez la cellule 9 (synchronisation) avant de fermer la session.")
mf = render_modelfile(f"./{q.name}")
assert not validate_modelfile(mf), validate_modelfile(mf)
(cfg.gguf_dir / "Modelfile").write_text(mf, encoding="utf-8")
print("\n--- Modelfile ---\n" + mf)
feas = assess_local_feasibility(q.stat().st_size / 1024**3, ram_gb=8, vram_gb=4, num_ctx=4096)
(cfg.gguf_dir / "local_feasibility.json").write_text(json.dumps(feas, indent=1, ensure_ascii=False))
print("Faisabilité estimée sur le PC (8 Go RAM / 4 Go VRAM) :", json.dumps(feas, indent=1, ensure_ascii=False))
print("\nCommandes PowerShell (dans le dossier contenant le .gguf et le Modelfile) :")
for c in ollama_commands(cfg.ollama_model_name):
    print("  ", c)
''', "7. Modelfile + faisabilité locale"),
    code(r'''
# OPTION B — adaptateur seul en GGUF (~100-200 Mo) appliqué au modèle Ollama officiel (qwen3:4b ou qwen3:8b).
# À utiliser si la conversion complète échoue ou pour éviter de télécharger le GGUF complet.
from smartcampus_ft.config import model_slug
OLLAMA_BASE = model_slug(cfg.base_model_id or cfg.model_id).replace("qwen3-", "qwen3:")   # « qwen3:4b »
EXPORT_LORA_GGUF = True
lora_gguf = GGUF_DIR / f"{cfg.ollama_model_name}-lora-f16.gguf"
if EXPORT_LORA_GGUF and (LLAMA / "convert_lora_to_gguf.py").exists():
    subprocess.run([sys.executable, str(LLAMA / "convert_lora_to_gguf.py"), "--base", str(base_dir),
                    "--outtype", "f16", "--outfile", str(lora_gguf), str(cfg.adapter_dir)], check=True)
    shutil.copy2(lora_gguf, cfg.gguf_dir / lora_gguf.name)
    mf_b = render_modelfile(OLLAMA_BASE, adapter=f"./{lora_gguf.name}", template=None)
    (cfg.gguf_dir / "Modelfile.adapter").write_text(mf_b, encoding="utf-8")
    print(f"✅ {lora_gguf.name} ({lora_gguf.stat().st_size / 1024**2:.0f} Mo) + Modelfile.adapter sur Drive\n")
    print(mf_b)
    print(f"Note : {OLLAMA_BASE} (Ollama) est déjà quantifié Q4_K_M ; appliquer un LoRA sur une base quantifiée est "
          "supporté par llama.cpp mais peut légèrement différer du modèle fusionné.")
    print("⚠️ Ollama >= 0.40 refuse l'instruction ADAPTER (« LoRA adapters are no longer supported ») : "
          "utilisez alors le GGUF fusionné Q4_K_M (cellules 4-7).")
''', "8. Option B : adaptateur GGUF pour Ollama"),
    code(r'''
# Bilan + synchronisation Drive. À EXÉCUTER EN DERNIER : un fichier de 2,5 Go écrit sur /content/drive est d'abord
# mis en cache localement ; si la session se ferme avant la fin de l'envoi, il n'apparaît jamais dans Google Drive.
DOWNLOAD_DIRECT = False   # True = télécharger aussi le GGUF fusionné directement dans le navigateur
want = cfg.gguf_dir / f"{cfg.ollama_model_name}-{cfg.gguf_quantization}.gguf"
print("Contenu de", cfg.gguf_dir)
for p in sorted(cfg.gguf_dir.iterdir()):
    print(f"   {p.name:55s} {p.stat().st_size / 1024**2:10.0f} Mo")
if want.exists():
    print(f"\n✅ À télécharger sur le PC (dans D:\\backend\\gguf) : {want.name} ({want.stat().st_size / 1024**3:.2f} Go)")
else:
    print(f"\n❌ {want.name} absent du Drive : voir les messages des cellules 4, 5 et 7.")
if DOWNLOAD_DIRECT and "q" in globals() and q.exists():
    from google.colab import files
    files.download(str(q))
try:
    from google.colab import drive
    print("Synchronisation avec Google Drive (peut prendre plusieurs minutes pour 2,5 Go)…")
    drive.flush_and_unmount()
    print("✅ Synchronisation terminée : le fichier sera visible sur drive.google.com d'ici quelques minutes.")
except ImportError:
    pass
''', "9. Bilan + synchronisation Google Drive"),
]

KAGGLE_BOOTSTRAP = r'''
import os, sys, subprocess, json, time, zipfile
from pathlib import Path
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "0")   # « GPU T4 x2 » : un seul GPU suffit (4B en 4-bit)

RUN_NAME = ""          # "" = automatique (l'adaptateur de l'entraînement complet trouvé dans les entrées)
ALLOW_SMOKE = False    # True = accepter l'adaptateur du smoke test (pour tester le notebook seulement)
INPUT, WORK = Path("/kaggle/input"), Path("/kaggle/working")

# Kaggle monte souvent les entrées via des liens symboliques : os.walk(followlinks=True), pas Path.rglob.
def _walk_files(root):
    for d, _, files in os.walk(root, followlinks=True):
        for f in files:
            yield Path(d) / f
def _find_code(*roots):
    for r in roots:
        for p in sorted(_walk_files(r)):
            if p.name == "__init__.py" and p.parent.name == "smartcampus_ft":
                return p.parent.parent
def _show_inputs(root, depth=4):
    print(f"Contenu de {root} :")
    for d, dirs, files in os.walk(root, followlinks=True):
        level = len(Path(d).relative_to(root).parts)
        if level >= depth:
            dirs[:] = []
            continue
        print("  " * level + f"📁 {Path(d).name}/")
        for f in sorted(files)[:15]:
            print("  " * (level + 1) + f)
# 1. Code du pipeline : dossier déjà décompressé par Kaggle, sinon colab_training.zip
CODE_DIR = _find_code(INPUT, WORK / "sc_code")
if CODE_DIR is None:
    zips = [z for z in _walk_files(INPUT) if z.suffix == ".zip" and "colab_training" in z.name]
    if not zips:
        _show_inputs(INPUT)
        raise FileNotFoundError("Code introuvable dans /kaggle/input (contenu affiché ci-dessus). Vérifiez : "
                                "(1) le dataset est ajouté au notebook (panneau Input à droite -> Add Input), "
                                "(2) il contient colab_training.zip ou son contenu décompressé.")
    with zipfile.ZipFile(zips[0]) as zf:
        zf.extractall(WORK / "sc_code")
    CODE_DIR = _find_code(WORK / "sc_code")
sys.path.insert(0, str(CODE_DIR))
print("✅ Code du pipeline :", CODE_DIR)

# 2. Adaptateur entraîné + configuration de l'entraînement -> /kaggle/working/SmartCampusAI (comme sur Drive)
from smartcampus_ft.kaggle_setup import stage_kaggle_inputs
try:
    staged = stage_kaggle_inputs(INPUT, WORK, RUN_NAME, ALLOW_SMOKE)
except SystemExit:
    _show_inputs(INPUT)
    raise
DRIVE_ROOT = staged["drive_root"]
os.environ["SC_DRIVE_ROOT"] = DRIVE_ROOT
print("✅ Adaptateur :", staged["adapter_dir"], "| run :", staged["run_name"], "| modèle :", staged["model_id"])

# 3. HF_TOKEN facultatif (Qwen/Qwen3-4B est public) : Add-ons -> Secrets -> HF_TOKEN
try:
    from kaggle_secrets import UserSecretsClient
    os.environ["HF_TOKEN"] = UserSecretsClient().get_secret("HF_TOKEN")
except Exception:
    pass
'''

NB05_KAGGLE = [
    md("""
# 05 (Kaggle) — Évaluation avant / après, sans Google Drive

Même évaluation que `05_model_evaluation.ipynb`, adaptée à **Kaggle** (GPU T4 gratuit) quand le quota GPU de Colab est épuisé.

**Avant d'exécuter :**
1. *Settings* → **Accelerator : GPU T4 x2**, **Internet : On** (il faut un compte Kaggle vérifié par téléphone).
2. *Add Input* → votre dataset Kaggle contenant **`colab_training.zip`** et **`smartcampus-derja-qwen3-4b-v1-adapter.zip`**
   (créé par le notebook 06 dans `MyDrive/SmartCampusAI/adapters/`).
3. *Run All*.

Résultats : `/kaggle/working/SmartCampusAI/evaluation/<run>/` et l'archive `/kaggle/working/evaluation_<run>.zip`
(onglet *Output* du notebook, à télécharger puis à déposer sur Drive si vous voulez tout garder au même endroit).
"""),
    code(KAGGLE_BOOTSTRAP, "Entrées Kaggle + code du pipeline"),
    code(INSTALL, "Dépendances"),
] + NB05[3:] + [
    code(r'''
import shutil
archive = shutil.make_archive(str(Path("/kaggle/working") / f"evaluation_{cfg.run_name}"), "zip", OUT)
print("✅ À télécharger (onglet Output) :", archive)
''', "Archive des résultats"),
]

NOTEBOOKS = {
    "01_environment_setup.ipynb": NB01,
    "02_dataset_preparation.ipynb": NB02,
    "03_model_loading.ipynb": NB03,
    "04_qlora_training.ipynb": NB04,
    "05_model_evaluation.ipynb": NB05,
    "06_save_to_drive.ipynb": NB06,
    "07_export_gguf.ipynb": NB07,
    "kaggle_05_model_evaluation.ipynb": NB05_KAGGLE,
}
GPU_NOTEBOOKS = {"01_environment_setup.ipynb", "03_model_loading.ipynb", "04_qlora_training.ipynb",
                 "05_model_evaluation.ipynb", "kaggle_05_model_evaluation.ipynb"}


def notebook(name, cells):
    meta = {"kernelspec": {"name": "python3", "display_name": "Python 3"},
            "language_info": {"name": "python"},
            "colab": {"provenance": [], "toc_visible": True}}
    if name in GPU_NOTEBOOKS:
        meta["accelerator"] = "GPU"
        meta["colab"]["gpuType"] = "T4"
    return {"nbformat": 4, "nbformat_minor": 0, "metadata": meta, "cells": cells}


def main():
    for name, cells in NOTEBOOKS.items():
        path = OUT / name
        path.write_text(json.dumps(notebook(name, cells), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("écrit :", path.name, f"({len(cells)} cellules)")


if __name__ == "__main__":
    main()
