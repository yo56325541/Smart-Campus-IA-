# Guide d'exécution sur Google Colab (T4 16 Go)

Tout se fait dans Colab : aucun calcul n'a lieu sur le PC. Les notebooks sont dans `notebooks/colab_training/`.

## A. Préparation (une seule fois)

1. **Créer l'archive du code sur le PC** (quelques secondes, aucun calcul lourd) :

   ```powershell
   python D:\backend\notebooks\colab_training\tools\package_for_colab.py
   ```

   Elle produit `D:\backend\notebooks\dist\colab_training.zip` (~1,2 Mo, 90 fichiers) : code, 7 notebooks, sources figées et dataset v2.2.
2. **Déposer l'archive sur Google Drive** (Google Drive pour ordinateur n'est pas installé sur ce PC) :
   - ouvrir drive.google.com ;
   - créer le dossier `SmartCampusAI`, puis à l'intérieur le sous-dossier `code` ;
   - y glisser `colab_training.zip` **sans le décompresser**.

   Chemin final : `MyDrive/SmartCampusAI/code/colab_training.zip`. Chaque notebook décompresse l'archive sur le disque local de Colab au démarrage, et la re-décompresse automatiquement si tu la remplaces par une version plus récente.
3. **Déposer aussi les notebooks** pour pouvoir les ouvrir dans Colab : les 7 fichiers `0X_*.ipynb` de `D:\backend\notebooks\colab_training\`, par exemple dans `MyDrive/SmartCampusAI/notebooks/`.
4. **Créer le token Hugging Face** : huggingface.co → Settings → Access Tokens → token en *Read*.
5. **Déclarer le secret dans Colab** : icône 🔑 → *Ajouter un secret* → nom `HF_TOKEN` → activer « Accès au notebook ». Le token n'est jamais affiché ni écrit sur Drive.

## B. Smoke test (MODE 1) — à faire maintenant

Pour chaque notebook : clic droit sur le fichier dans Drive → *Ouvrir avec* → *Google Colaboratory*. Pour les notebooks 01, 03 et 04, activer le GPU T4 : *Exécution → Modifier le type d'exécution → GPU T4*.

| Ordre | Notebook | Ce qu'il faut faire | Résultat attendu |
|---|---|---|---|
| 1 | `01_environment_setup` | Tout exécuter | GPU « Tesla T4 », dtype `fp16`, couche bitsandbytes 4-bit opérationnelle, arborescence Drive créée |
| 2 | `02_dataset_preparation` (sans GPU) | Laisser `DATASET_VERSION = "v2.2"`, tout exécuter | « Dataset actif : processed_v2_2 », 4 fichiers « identique » |
| 3 | `03_model_loading` | Vérifier dans « Choix du modèle » : `MODEL_ID = "Qwen/Qwen3-4B"` et `ADAPTER_STRATEGY = "fresh"` (valeurs par défaut), puis tout exécuter | « Run : smartcampus-derja-qwen3-4b-v1 », modèle 4-bit chargé (~8 Go téléchargés sur Colab), « ✅ Loss initiale finie » |
| 4 | `04_qlora_training` | Laisser `SMOKE_TEST_STEPS = 10` et `CONFIRM_FULL_TRAINING = False`, puis tout exécuter | **« ✅ SMOKE TEST RÉUSSI »**, VRAM maximale mesurée, secondes par étape, projection de durée |

Si le notebook 03 affiche « Loss non finie », **ne pas forcer** : choisir manuellement un GPU L4/A100 (Colab Pro).

Le rapport du smoke test est écrit dans `MyDrive/SmartCampusAI/logs/smartcampus-derja-qwen3-4b-v1-smoke/smoke_report.json`. Envoyer ce fichier pour décider de la suite.

**Changer de modèle** (4B ↔ 8B) : modifier `MODEL_ID` dans le notebook 03, puis refaire 03 → 04 (smoke test). Chaque modèle a son propre run (`smartcampus-derja-qwen3-4b-v1`, `…-8b-v1`) : leurs checkpoints ne se mélangent jamais, et le smoke test 8B déjà réussi reste valable pour le 8B.

## C. Avant l'entraînement complet (MODE 2)

1. ~~Corriger la couverture du dataset~~ : **fait dans v2.2** (refus ciblés, pièces du dossier, contractions, paraphrases SA-32). Voir `data/processed_v2_2/CHANGELOG_v2.2.md`.
2. Faire relire `reports/human_validation_required_v2_2.csv` par un locuteur tunisien (fortement recommandé).
3. Si la relecture modifie des gabarits : reconstruire le dataset, relancer le notebook 02, puis refaire le smoke test. Le verrou vérifie que le smoke test porte sur le même dataset et le même modèle.

## D. Entraînement complet (MODE 2) — uniquement après validation

Dans le notebook 04 :

```python
SMOKE_TEST_STEPS = 0
CONFIRM_FULL_TRAINING = True
```

Puis *Tout exécuter*. Le notebook refuse de démarrer sans smoke test réussi pour ce modèle et ce dataset.

- **Checkpoints** : toutes les 20 étapes dans `MyDrive/SmartCampusAI/checkpoints/<run>/`.
- **Reprise après coupure** : rouvrir le notebook 04, réactiver la T4, garder les mêmes réglages et tout exécuter. Avec `RESUME = True`, il repart du dernier checkpoint valide ; un checkpoint incomplet est mis de côté, jamais supprimé.

## E. Évaluation, sauvegarde, export

| Notebook | Rôle |
|---|---|
| `05_model_evaluation` (GPU) | Compare le modèle d'origine et le modèle fine-tuné sur les mêmes exemples. Résultats : `MyDrive/SmartCampusAI/evaluation/<run>/` (`report.md`, `paired_bootstrap.json`, `human_annotation_grid.csv`). |
| `06_save_to_drive` | Vérifie les fichiers (empreintes SHA-256) et crée l'archive `adapters/<run>-adapter.zip`. |
| `07_export_gguf` (runtime CPU « RAM élevée », ~45 Go de disque) | Fusion, GGUF Q4_K_M si l'architecture est supportée par llama.cpp, Modelfile. Option B : adaptateur GGUF seul. |

Détail des métriques : `BENCHMARK_PROTOCOL.md`.

## F. Intégration dans SmartCampus AI (facultative)

Sur le PC, après téléchargement du GGUF dans `C:\SmartCampusAI\gguf` :

```powershell
cd C:\SmartCampusAI\gguf
```

```powershell
ollama create smartcampus-derja-qwen3-4b -f Modelfile
```

Puis dans `D:\backend\.env` : `LLM_MODEL_CHOICE=finetuned`, `OLLAMA_FINETUNED_MODEL=smartcampus-derja-qwen3-4b`. Pour revenir en arrière : `LLM_MODEL_CHOICE=default`.

- **Repli automatique** vers le modèle actuel si le modèle fine-tuné est absent, trop lent ou en erreur 5xx.
- **Inchangés** : le RAG, les règles métier et les modèles Ollama existants.
- Le 4B (GGUF Q4_K_M ~2,5 Go) est adapté au PC (8 Go RAM / 4 Go VRAM) ; le 8B y est déconseillé. Voir le README, section 10.

## G. Évaluation sur Kaggle (si le quota GPU de Colab est épuisé)

Le notebook `kaggle_05_model_evaluation.ipynb` fait la même évaluation que le 05, sans Google Drive.

1. **Sur Colab, sans GPU** (« Se connecter sans GPU ») : exécuter le notebook **06**. Il crée `MyDrive/SmartCampusAI/adapters/smartcampus-derja-qwen3-4b-v1-adapter.zip`.
2. **Télécharger sur le PC**, depuis drive.google.com, cette archive ainsi que `colab_training.zip` (ou reprendre `D:\backend\notebooks\dist\colab_training.zip`).
3. **Sur kaggle.com** :
   - *Datasets → New Dataset* : y déposer les deux .zip (nom libre, par exemple `smartcampus-eval`, visibilité privée) ;
   - *Code → New Notebook → File → Import Notebook* : importer `kaggle_05_model_evaluation.ipynb` ;
   - *Settings* : **Accelerator = GPU T4 x2**, **Internet = On** (compte vérifié par téléphone obligatoire) ;
   - *Add Input* : ajouter le dataset créé ;
   - *Run All*.
4. **Récupérer les résultats** : onglet *Output* → `evaluation_smartcampus-derja-qwen3-4b-v1.zip` (contient `report.md`, `paired_bootstrap.json`, `human_annotation_grid.csv`).

Le notebook refuse l'adaptateur du smoke test (10 étapes) : seul l'adaptateur de l'entraînement complet est évalué.
