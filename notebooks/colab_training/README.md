# Fine-tuning QLoRA de SmartCampus AI sur Google Colab

Pipeline complet pour spécialiser un LLM Derja (**Qwen3-4B**, choix retenu le 2026-11-26 ; Qwen3-8B possible) sur l'orientation IIT / ISB, en
**français, arabe tunisien, Arabizi et mélange FR/derja**. Tout l'entraînement se fait sur un GPU
Google Colab (T4 16 Go). **Votre PC (8 Go RAM / 4 Go VRAM) n'entraîne rien.**

```
notebooks/colab_training/
├── 01_environment_setup.ipynb    GPU, dépendances, arborescence Drive, HF_TOKEN, disque
├── 02_dataset_preparation.ipynb  dataset FR / ar_tn / arabizi / mixed (sans GPU)
├── 03_model_loading.ipynb        vérification du modèle (id, accès, licence, tokenizer, QLoRA) + chargement 4-bit
├── 04_qlora_training.ipynb       entraînement réel, checkpoints Drive, reprise, gestion OOM
├── 05_model_evaluation.ipynb     avant / après sur le même test, par langue
├── 06_save_to_drive.ipynb        inventaire, intégrité SHA-256, archive, option Hub privé
├── 07_export_gguf.ipynb          fusion shard par shard, GGUF f16 -> Q4_K_M, Modelfile Ollama
├── build_dataset.py / build_dataset_v2.py / build_dataset_v21.py / build_dataset_v22.py   datasets v1 → v2.2 (CPU)
├── requirements.txt
├── MODEL_VERIFICATION.md         vérification du modèle Hugging Face + alternatives et licences
├── BENCHMARK_PROTOCOL.md         protocole d'évaluation avant / après
├── smartcampus_ft/               code partagé (testé) utilisé par les notebooks
├── data/processed/               dataset v1 (457 ex., conservé) + copie figée des règles backend
├── data/processed_v2/            dataset v2 (2 656 ex., conservé) + evaluation.jsonl (SA-32) + audit/
├── data/processed_v2_1/          dataset v2.1 = v2 + corrections linguistiques sûres (conservé) + CHANGELOG + audit/
├── data/processed_v2_2/          dataset v2.2 = v2.1 + couverture corrigée (PAR DÉFAUT) + CHANGELOG + audit/
├── data/DATASET.md, DATASET_V2_GENERATION.md   fiches des datasets
├── data/orientation_probes.json  sondes qualitatives d'orientation (évaluation uniquement)
├── tests/                        tests automatisés (dataset, audit, masquage, entraînement, fusion…)
└── tools/                        build_notebooks.py (source des notebooks), audit_dataset_v2.py
```

## 📋 État actuel : READY FOR COLAB SMOKE TEST

| Document | Contenu |
|---|---|
| [`reports/TRAINING_READINESS_REPORT.md`](reports/TRAINING_READINESS_REPORT.md) | Verdict, couverture, risques, tests exécutés |
| [`reports/COLAB_EXECUTION_GUIDE.md`](reports/COLAB_EXECUTION_GUIDE.md) | Étapes exactes sur Colab (smoke test, puis entraînement complet) |
| [`reports/FINAL_DATASET_AUDIT.md`](reports/FINAL_DATASET_AUDIT.md) | Audit final du dataset |
| [`reports/QUESTION_COVERAGE_MATRIX.csv`](reports/QUESTION_COVERAGE_MATRIX.csv) | Matrice de couverture des questions |
| [`reports/LANGUAGE_QUALITY_REPORT.md`](reports/LANGUAGE_QUALITY_REPORT.md) | Qualité linguistique |
| [`reports/COLAB_T4_COMPATIBILITY_REPORT.md`](reports/COLAB_T4_COMPATIBILITY_REPORT.md) | Compatibilité Colab T4 |
| `reports/dataset_preview_v2_2.html` | Aperçu du dataset dans les 4 langues |

Pour régénérer les rapports :

```powershell
python D:\backend\notebooks\colab_training\tools\readiness_reports.py
```

Le notebook 04 lance par défaut un **smoke test de 10 étapes**. L'entraînement complet exige `CONFIRM_FULL_TRAINING = True` **et** un smoke test réussi avec le même modèle et le même dataset.

## ✅ Prérequis et checklist AVANT le vrai entraînement

**Prérequis**

- Un compte Google avec Google Drive : ~2 Go libres pour l'entraînement, ~7 Go si le GGUF y est copié.
- Colab avec un GPU T4 (gratuit, sessions limitées) ou Colab Pro.
- Un compte Hugging Face et un token en lecture, stocké dans le secret Colab `HF_TOKEN`.
- Sur le PC : rien à installer pour l'entraînement. Ollama sert uniquement à utiliser le modèle exporté.

**Checklist**

1. **Dataset v2.2 (par défaut) : validé techniquement, 0 catégorie à risque élevé d'invention, relecture native requise.**
   - 3 043 exemples. Par rapport à v2.1 : 330 refus ciblés « la fiche ne précise pas X » (absence vérifiée dans tout le corpus), réponses inter-documents, pièces du dossier, contractions françaises, exclusion des paraphrases SA-32. Détail dans `data/processed_v2_2/CHANGELOG_v2.2.md`.
   - Audit dans `data/processed_v2_2/audit/` et `reports/FINAL_DATASET_AUDIT.md`.
   - Il reste à faire valider par un locuteur tunisien `reports/human_validation_required_v2_2.csv`, priorités 1 et 2 d'abord.
   - v2.1 (2 656 exemples) reste disponible.
   - v2 (audit : « à corriger ») reste disponible pour comparaison.
2. **Modèle : choisir explicitement** dans le notebook 03. Choix retenu : `Qwen/Qwen3-4B` (Apache-2.0, défaut du notebook) avec un nouvel adaptateur : rapide sur T4 et exécutable sur le PC via Ollama. `Qwen/Qwen3-8B` a aussi réussi son smoke test T4 (11,65 Go mesurés) mais est trop lourd pour le PC. Voir `MODEL_VERIFICATION.md`. L'adaptateur Derja `Artess99/…` n'a **pas de licence déclarée**.
3. Exécuter le notebook 03 jusqu'au **test de forward FP16** : la loss initiale doit être finie sur T4.
4. Lancer le notebook 04 tel quel : `SMOKE_TEST_STEPS = 10` par défaut. Il **mesure** la VRAM et les secondes par étape, vérifie le checkpoint et écrit `smoke_report.json`. Ensuite seulement, lancer le vrai run avec `SMOKE_TEST_STEPS = 0` et `CONFIRM_FULL_TRAINING = True` ; le notebook refuse de démarrer sans smoke test réussi.

> Les tests locaux utilisent un Qwen3 **minuscule et aléatoire** sur CPU. Ils valident le code et l'enchaînement des cellules, **pas** la faisabilité du 8B sur T4. Celle-ci n'est établie que par les contrôles des notebooks 03 et 04 sur Colab.

---

## 0. Diagnostic du projet (avant modification)

| Élément | Constat |
|---|---|
| LLM en production | Ollama local, `OLLAMA_MODEL=gemma3:1b` (`.env` et `app/config.py`). Modèles installés : `gemma3:1b`, `qwen2.5:3b`, `qwen3:4b`, `llama3.2:1b`. |
| RAG | `app/services_llm.py` : corpus `data/corpus_rag_iit_isb.json` (41 docs, tous `non_verifie`), recherche plein texte, 3 extraits tronqués à 300 caractères injectés dans le prompt système. |
| Règles métier / repli | Moteur déterministe `_fallback_rule_engine` (salutations, ambiguïtés, frais, admission), mentions « indicatif », citation obligatoire des sources. |
| Évaluation | 19 questions SA-32 (`data/eval_questions_sa32.json`, FR, sans réponse de référence) + endpoint `/llm/eval`. |
| Entraînement existant | Aucun script dans ce dépôt. Un adaptateur antérieur existe hors dépôt (`D:\smartcampus\lora\qwen25-1.5b-smartcampus`, Qwen2.5-1.5B, r=8) : **non modifié**. |
| Whisper Tiny, classificateur d'intentions | **Absents de ce dépôt** (aucune occurrence). Rien n'a été touché ; s'ils vivent dans un autre projet, ils ne sont pas affectés. |
| Modèle demandé | `ESPRIT-Derja-Qwen3-8B-v2` **introuvable** sur le Hub public (vérifié le 2026-11-25). Plus proche : `Artess99/derja-qwen3-8b-derja-v2`, **adaptateur LoRA** (r=16, α=32, 7 projections) pour `Qwen/Qwen3-8B` (Apache-2.0), **licence de l'adaptateur non déclarée**. Le notebook 03 n'opère **aucune substitution silencieuse**. Détails : `MODEL_VERIFICATION.md`. |

---

## 1. Ouvrir les notebooks dans Google Colab

**Option A — via Google Drive (recommandée, fonctionne sans GitHub)**

1. Copiez le dossier `notebooks/colab_training` dans `MyDrive/SmartCampusAI/code/` :
   - par le site drive.google.com : glisser-déposer le dossier ; ou
   - avec Google Drive pour ordinateur (lettre `G:` à adapter) :

```powershell
New-Item -ItemType Directory -Force "G:\Mon Drive\SmartCampusAI\code" | Out-Null
```

```powershell
Copy-Item -Recurse -Force "D:\backend\notebooks\colab_training" "G:\Mon Drive\SmartCampusAI\code\"
```

2. Dans Drive, clic droit sur `01_environment_setup.ipynb` → **Ouvrir avec → Google Colaboratory**.

**Option B — via GitHub** : après avoir poussé la branche `feature/frontend-integration`, le badge
« Ouvrir dans Colab » en tête de chaque notebook fonctionne, et la première cellule clone le dépôt
automatiquement si le code n'est pas sur Drive (variable `REPO_URL`).

## 2. Activer le GPU T4

Dans Colab : **Exécution → Modifier le type d'exécution → Accélérateur matériel : GPU T4 → Enregistrer**.
Les notebooks 01, 03, 04 et 05 le déclarent déjà ; le notebook 01 vérifie le GPU, la compute capability
(7.5 → **FP16**, le T4 n'a pas de BF16 natif) et teste une vraie couche 4-bit bitsandbytes.
Les notebooks 02, 06 et 07 n'ont pas besoin de GPU.

## 3. Connecter Google Drive

La première cellule de chaque notebook exécute `drive.mount("/content/drive")` : acceptez l'autorisation.
Le notebook 01 crée :

```
MyDrive/SmartCampusAI/
├── code/colab_training/   (copié par vous)
├── datasets/              processed/*.jsonl, raw_user/ (vos données réelles)
├── checkpoints/<run>/     checkpoint-N/ (reprise après déconnexion)
├── adapters/<run>/        adaptateur LoRA final + tokenizer + config de base + métadonnées
├── merged_model/<run>/    rapport de fusion (modèle fusionné ~16 Go seulement si demandé)
├── gguf/<run>/            *.gguf, Modelfile, Modelfile.adapter, local_feasibility.json
├── evaluation/<run>/      métriques avant/après, générations, rapport, grille d'annotation
├── logs/<run>/            train_log.jsonl, log_history.json, loss_curve.png
└── pipeline_config.json   configuration persistante (relue par tous les notebooks)
```

Tous les chemins sont configurables : `DRIVE_ROOT` (1re cellule) et `pipeline_config.json`
(ou variables d'environnement `SC_<PARAMÈTRE>`, ex. `SC_MAX_SEQ_LEN=768`).

## 4. Configurer HF_TOKEN

1. Sur huggingface.co : *Settings → Access Tokens → New token* (type **Read** ; **Write** seulement pour publier).
2. Dans Colab : icône **🔑 Secrets** (barre de gauche) → *Ajouter un secret* → nom `HF_TOKEN`, valeur = votre token →
   activez **Accès au notebook**.
3. Le code lit le secret avec `google.colab.userdata` ; il n'est **jamais** affiché, écrit sur Drive ni commité.

Les dépôts utilisés (`Qwen/Qwen3-8B`, `Artess99/derja-qwen3-8b-derja-v2`) sont publics : le token est
indispensable seulement pour un dépôt privé (par ex. le vrai dépôt ESPRIT si vous y avez accès).

## 5. Importer le dataset

Quatre versions sont versionnées. Les notebooks utilisent la **v2.2 par défaut** (`dataset_dir_name` dans
`pipeline_config.json`, ou `DATASET_VERSION` dans le notebook 02).

| Version | Dossier | Contenu | Documentation |
|---|---|---|---|
| **v2.2** (défaut) | `data/processed_v2_2/` | 3 043 exemples = v2.1 + 330 refus ciblés par fiche, réponses inter-documents, pièces du dossier, clarifications et hors-sujet supplémentaires, contractions françaises, sans paraphrase SA-32. Plus `evaluation.jsonl` | `CHANGELOG_v2.2.md`, `coverage_additions.json`, `audit/` |
| v2.1 (conservée) | `data/processed_v2_1/` | Les 2 656 exemples de v2, mêmes splits, dont 479 corrigés (formulations rédigées uniquement, extraits officiels identiques). Plus `evaluation.jsonl` (SA-32) | `CHANGELOG_v2.1.md`, `corrections.csv`, `audit/` |
| v2 (conservée) | `data/processed_v2/` | 2 656 exemples : paraphrases, fautes, multi-tours, comparaisons, orientation, hors sujet | `data/processed_v2/DATASET_REPORT.md` et `data/DATASET_V2_GENERATION.md` |
| v1 (conservée) | `data/processed/` | 457 exemples | `data/DATASET.md` |

Le notebook **02** reconstruit la version choisie à l'identique (contrôle SHA-256) et y ajoute vos données réelles
déposées dans `MyDrive/SmartCampusAI/datasets/raw_user/*.jsonl`. Pour reconstruire sur le PC (CPU, quelques secondes) :

```powershell
python D:\backend\notebooks\colab_training\build_dataset_v22.py
```

Pour la v2.1 :

```powershell
python D:\backend\notebooks\colab_training\build_dataset_v21.py
```

Pour la v2 :

```powershell
python D:\backend\notebooks\colab_training\build_dataset_v2.py
```

Pour la v1 :

```powershell
python D:\backend\notebooks\colab_training\build_dataset.py
```

**À faire avant l'entraînement :** faire relire `reports/human_validation_required_v2_2.csv`
(formulations derja et Arabizi, triées par priorité) et valider l'identifiant du modèle Hugging Face (notebook 03).

## 6. Ordre d'exécution

| # | Notebook | Durée indicative (T4) | Remarque |
|---|---|---|---|
| 1 | `01_environment_setup` | 3 min | à refaire à chaque nouvelle session si vous voulez le contrôle GPU |
| 2 | `02_dataset_preparation` | 1 min | sans GPU |
| 3 | `03_model_loading` | 10-15 min | **décision explicite du modèle**, téléchargement de ~16 Go sur Colab, contrôle de la VRAM, test de forward FP16 |
| 4 | `04_qlora_training` | ~256 étapes (1 époque). Durée **non mesurée** : faire d'abord l'essai `SMOKE_TEST_STEPS = 10`, qui projette la durée totale | contrôle de la VRAM libre, garde-fou NaN, checkpoints toutes les 20 étapes, reprise après coupure |
| 5 | `05_model_evaluation` | ~1 à 2 h | loss sur tout le test (296 exemples), générations sur un échantillon stratifié de 120 et sur 27 questions ouvertes |
| 6 | `06_save_to_drive` | 2 min | inventaire + archive |
| 7 | `07_export_gguf` | 40-60 min | runtime CPU « RAM élevée » conseillé, ~45 Go de disque |

**Décision du modèle (notebook 03)** — dans la cellule « Choix du modèle » :

```python
MODEL_ID = "Qwen/Qwen3-4B"    # choix retenu (Apache-2.0) ; "Qwen/Qwen3-8B" possible ; ou dépôt ESPRIT privé (-> HF_TOKEN)
ACCEPT_ALTERNATIVE = False    # True = Artess99/derja-qwen3-8b-derja-v2 (licence non déclarée : expérimentation seulement)
ADAPTER_STRATEGY = "fresh"    # "continue" = poursuivre l'adaptateur Derja (r=16, α=32 imposés)
```

Voir `MODEL_VERIFICATION.md` : fichiers, licences, compatibilité et alternatives.
La révision exacte (commit) est figée dans `pipeline_config.json` pour la reproductibilité. Le nom du run et du modèle Ollama est dérivé du modèle (`smartcampus-derja-qwen3-4b-v1`, `…-8b-v1`) : changer de modèle ne reprend jamais les checkpoints de l'autre, mais impose un nouveau smoke test.

**Configuration T4** (modifiable dans `pipeline_config.json`) :

| Élément | Réglage |
|---|---|
| Quantification | NF4 + double quantification |
| Compute | FP16 sur T4 (BF16 automatiquement sur Ampere et plus récent) |
| LoRA | r = 16, α = 32, dropout 0,05 sur `q,k,v,o,gate,up,down_proj` |
| Batch | 1 × accumulation 8 |
| Époques | **1** (voir ci-dessous) |
| Optimisation | LR 2e-4 cosinus + warmup 3 %, `max_grad_norm` 0,3, `paged_adamw_8bit` |
| Mémoire | gradient checkpointing |
| Évaluation pendant l'entraînement | sous-ensemble stratifié de 64 exemples de validation toutes les 60 étapes (la validation complète, 312 exemples, prendrait plus de temps que l'entraînement) |

**Pourquoi 1 époque :** dans le dataset v2, chaque réponse apparaît jusqu'à 8 fois (paraphrases, fautes, langues). 2 époques feraient environ 16 passages par réponse et un risque de sur-apprentissage. On peut passer à 2 si la loss de validation continue de baisser.

**Mémoire QLoRA à 1 024 tokens :**

| Modèle | Estimation (`gpu.estimate_qlora_memory`) | Mesure sur T4 |
|---|---|---|
| Qwen3-4B | ~5,9 Go | à mesurer par le smoke test |
| Qwen3-8B | ~9,7 Go | **11,65 Go** (smoke test du 2026-11-26) |

L'estimation sous-évalue d'environ 20 % (mesure 8B).

Le plafond est fixé à 1 024 tokens sur T4 (98,8 % des exemples). Avant chaque chargement, les notebooks 03 et 04 comparent l'estimation à la **VRAM libre**. Si elle ne suffit pas, ils réduisent `max_len` ou s'arrêtent avec un conseil (redémarrer la session).

**Risque FP16 :** le T4 n'a pas de BF16, et Qwen3 a été entraîné en BF16. Le notebook 03 fait un forward réel et exige une loss finie. Pendant l'entraînement, un garde-fou NaN arrête le run si la loss devient NaN ou infinie deux fois de suite.

**Longueur de séquence :** 512 demandé, mais 512 ne couvre que 2 % des exemples v2. Le notebook 04 choisit 1 024 et l'affiche.

**Ce que fait réellement l'entraînement** : template de chat du tokenizer (Qwen3, mode non-thinking),
loss **uniquement sur la réponse** (system/contexte/question à -100), loss train + validation, adaptateur LoRA
réellement mis à jour : le notebook mesure la variation des poids LoRA et échoue si elle est nulle.

> Choix technique : `transformers.Trainer` avec masquage explicite plutôt que `trl.SFTTrainer`, pour ne pas
> dépendre des changements d'API de TRL ; TRL reste installé.

## 7. Reprendre un entraînement interrompu

Les checkpoints (adaptateur + état de l'optimiseur + scheduler + RNG) sont écrits **directement sur Drive**
toutes les `save_steps` étapes (3 derniers conservés). Après une déconnexion :

1. Rouvrez `04_qlora_training.ipynb`, réactivez le GPU T4.
2. *Exécution → Tout exécuter*. Avec `RESUME = True`, l'entraînement repart du **dernier checkpoint valide**.

Un checkpoint incomplet (coupure pendant l'écriture) est détecté et renommé `corrupt-checkpoint-N-…` (jamais supprimé),
puis on repart du précédent. En cas de **CUDA OOM**, le pipeline réduit la charge (batch, puis longueur ×0,75),
libère la mémoire et reprend au dernier checkpoint (2 tentatives, `max_oom_retries`).
Un arrêt manuel (bouton ■) sauvegarde aussi l'adaptateur courant dans `adapters/<run>-interrupted/`.
`SMOKE_TEST_STEPS = 10` permet un essai rapide dans un dossier séparé `<run>-smoke`.

## 8. Télécharger le modèle

- **Adaptateur** (~170 Mo) : `MyDrive/SmartCampusAI/adapters/<run>-adapter.zip` (créé par le notebook 06).
- **GGUF** (~2,5 Go pour le 4B, ~5 Go pour le 8B) : `MyDrive/SmartCampusAI/gguf/<run>/smartcampus-derja-qwen3-4b-Q4_K_M.gguf` + `Modelfile`.
- **Option B** (~100-200 Mo) : `…-lora-f16.gguf` + `Modelfile.adapter`.

Téléchargez depuis drive.google.com, ou copiez avec Google Drive pour ordinateur :

```powershell
New-Item -ItemType Directory -Force C:\SmartCampusAI\gguf | Out-Null
```

```powershell
Copy-Item "G:\Mon Drive\SmartCampusAI\gguf\smartcampus-derja-qwen3-4b-v1\*" C:\SmartCampusAI\gguf\
```

## 9. Export GGUF (notebook 07)

1. Télécharge le modèle de base (`Qwen/Qwen3-4B` ~8 Go, ou `Qwen/Qwen3-8B` ~16 Go, safetensors).
2. **Fusion shard par shard** (`smartcampus_ft/merge.py`) : W' = W + (α/r)·B·A, un shard à la fois, car un 8B bf16
   (~16 Go) ne tient ni en RAM Colab gratuite ni dans un T4. Équivalence avec `merge_and_unload()` de PEFT vérifiée
   par test.
3. Vérifie que `convert_hf_to_gguf.py` de llama.cpp **supporte l'architecture** (`Qwen3ForCausalLM`).
   Si ce n'est pas le cas, le notebook s'arrête et propose les alternatives ci-dessous.
4. Conversion f16 puis `llama-quantize … Q4_K_M` ; test fumée de génération avec `llama-simple` sur CPU.
5. Génère le `Modelfile` (template Qwen3 non-thinking identique à l'entraînement, `num_ctx 4096`, température 0,2).

**Alternatives si l'export complet échoue** : (a) option B, l'adaptateur seul en GGUF appliqué à `qwen3:4b` (ou `qwen3:8b`) dans Ollama
(`FROM qwen3:4b` + `ADAPTER`) ; (b) servir le modèle fusionné avec transformers/vLLM sur un serveur GPU et pointer
`OLLAMA_BASE_URL` vers un proxy compatible ; (c) entraîner un modèle plus petit (voir §10).

## 10. Installer le modèle dans Ollama (Windows)

### ⚠️ Faisabilité réelle sur votre PC (8 Go RAM, 4 Go VRAM)

Estimation (pas une mesure) par `assess_local_feasibility` pour le GGUF Q4_K_M de Qwen3-8B (~5,0 Go) :

| Contexte | Besoin estimé | Disponible (≈3,5 Go VRAM + ≈3,5 Go RAM libres) | Verdict |
|---|---|---|---|
| `num_ctx 4096` | ~6,2 Go | ~7 Go | **très risqué** : swap probable avec PostgreSQL + backend + frontend lancés |
| `num_ctx 2048` | ~5,9 Go | ~7 Go | possible mais lent (~60 % des couches sur GPU) |

Or le prompt système du backend fait déjà ~1 300 tokens ; avec le contexte RAG et l'historique,
il faut **4096** de contexte. **Conclusion : le 8B n'est pas recommandé en production sur ce PC.** Il reste
utilisable pour des tests ponctuels (fermer les autres applications). Pour un usage local fluide, relancez le
même pipeline sur **Qwen3-4B** (Q4_K_M ≈ 2,5 Go → ~3,7 Go nécessaires, quasi tout en VRAM) :
dans le notebook 03, `MODEL_ID = "Qwen/Qwen3-4B"`, `ADAPTER_STRATEGY = "fresh"`. On perd alors l'adaptateur
Derja de départ, mais le dataset FR/derja/Arabizi reste le même.

### Commandes

Le nouveau modèle porte un **nom distinct** : `gemma3:1b`, `qwen2.5:3b`, `qwen3:4b` restent intacts.

```powershell
cd C:\SmartCampusAI\gguf
```

```powershell
ollama create smartcampus-derja-qwen3-4b -f Modelfile
```

Option B (adaptateur seul, nécessite la base `qwen3:8b`, ~5,2 Go) :

```powershell
ollama pull qwen3:8b
```

```powershell
ollama create smartcampus-derja-qwen3-4b -f Modelfile.adapter
```

## 11. Vérifier le fonctionnement

```powershell
ollama list
```

```powershell
ollama run smartcampus-derja-qwen3-4b "9adech el flous mta3 el licence informatique fel IIT ?"
```

```powershell
ollama ps
```

(`ollama ps` montre la répartition CPU/GPU ; 100 % GPU est impossible pour un 8B avec 4 Go de VRAM.)

### Activer le modèle dans le backend FastAPI (optionnel, réversible)

Dans `D:\backend\.env` :

```
LLM_MODEL_CHOICE=finetuned
OLLAMA_FINETUNED_MODEL=smartcampus-derja-qwen3-4b
LLM_FINETUNED_FALLBACK_TO_DEFAULT=true
OLLAMA_TIMEOUT_SECONDS=180
```

Puis redémarrez l'API et vérifiez :

```powershell
Invoke-RestMethod http://127.0.0.1:8000/llm/health
```

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/llm/chat -ContentType "application/json" -Body '{"query":"chnowa el chourout bech nodkhol licence informatique fel IIT ?"}'
```

Garanties de l'intégration (`app/config.py`, `app/services_llm.py`) :
- par défaut `LLM_MODEL_CHOICE=default` → **comportement strictement inchangé** (`OLLAMA_MODEL`) ;
- le RAG, le prompt système, les règles métier, la mention obligatoire sur les frais et le moteur de repli
  sont **les mêmes** pour les deux modèles : les sources officielles restent la référence ;
- si le modèle fine-tuné échoue, le backend se replie automatiquement sur `OLLAMA_MODEL`. Les cas couverts :
  - absent d'Ollama (404) ;
  - **délai dépassé** (fréquent pour un 8B sur un PC de 8 Go) ;
  - **erreur serveur 5xx**, par exemple « model requires more system memory ».

  Le motif est indiqué dans `fallback_reason`. Si Ollama lui-même est indisponible, le backend passe au moteur de règles.
- un modèle demandé explicitement dans une requête n'est jamais remplacé silencieusement ;
- les blocs `<think>…</think>` éventuels de Qwen3 sont retirés avant affichage ;
- Whisper et les fonctions vocales ne sont pas touchés (ils sont absents de ce dépôt backend).

Retour arrière : `LLM_MODEL_CHOICE=default` (et éventuellement `ollama rm smartcampus-derja-qwen3-4b`).

---

## Tests

```powershell
python -m pytest D:\backend\notebooks\colab_training\tests -q
```

Les tests de `test_torch_pipeline.py` nécessitent torch/transformers/peft et la variable `SC_TEST_TOKENIZER`
(dossier d'un tokenizer Qwen) ; ils utilisent un Qwen3 **minuscule et aléatoire** sur CPU (`CUDA_VISIBLE_DEVICES=""`)
pour vérifier le code (masquage, entraînement LoRA, reprise, fusion, évaluation) — ce n'est pas un entraînement du modèle.
Pour régénérer les notebooks après modification de `tools/build_notebooks.py` :

```powershell
python D:\backend\notebooks\colab_training\tools\build_notebooks.py
```

Audit d'un dataset (lecture seule, ~5 s) — v2.2 :

```powershell
python D:\backend\notebooks\colab_training\tools\audit_dataset_v2.py --data processed_v2_2
```

Pour la v2 :

```powershell
python D:\backend\notebooks\colab_training\tools\audit_dataset_v2.py --data processed_v2
```

Évaluation : voir `BENCHMARK_PROTOCOL.md`.

## Limites connues

- Les questions derja / Arabizi du dataset sont des **gabarits rédigés à la main** (les réponses, elles, sont des
  extraits officiels) : faites-les relire par un locuteur natif et ajoutez de vraies conversations.
- Corpus petit (41 documents) et entièrement `non_verifie` : le fine-tuning apprend surtout un **comportement**
  (citer, ne pas inventer, répondre dans la langue) ; les faits restent fournis par le RAG.
- Les contrôles automatiques de l'évaluation sont des indicateurs : utilisez la grille `human_annotation_grid.csv`.
- Le backend tronque chaque extrait RAG à 300 caractères ; le dataset utilise les documents complets.
  L'évaluation des questions SA-32 reproduit la troncature de production.
- Les durées et la VRAM indiquées ci-dessus sont des estimations : aucun entraînement 8B n'a encore été exécuté.
  Les tests locaux avec un modèle minuscule **ne prouvent pas** que le 8B s'entraîne sur T4.
- Sessions Colab gratuites : durée et disponibilité du GPU non garanties. La reprise par checkpoint est prévue pour ça.
