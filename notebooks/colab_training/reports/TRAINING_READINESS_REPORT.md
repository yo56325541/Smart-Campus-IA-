# Rapport de préparation à l'entraînement — SmartCampus AI (dataset v2.2, 2026-11-26)

## Verdict : **Qwen3-4B (choix retenu) : READY FOR FULL TRAINING** (smoke test T4 réussi le 2026-11-26, 22:13)

- **Décision du 2026-11-26 : le modèle entraîné est `Qwen/Qwen3-4B`** (Apache-2.0, même architecture `Qwen3ForCausalLM`, même tokenizer et même template que le 8B ; vérifié sur le Hub, révision `1cfa9a72…`). Raison : exécutable sur le PC via Ollama (GGUF Q4_K_M ~2,5 Go), plus rapide sur T4.
- L'entraînement complet (MODE 2, run `smartcampus-derja-qwen3-4b-v1`) n'attend plus que ta validation explicite (`CONFIRM_FULL_TRAINING = True`). La relecture native reste recommandée, sans être bloquante.
- Le run 8B (`smartcampus-derja-qwen3-8b-v1`) reste séparé ; son smoke test est aussi valable.

### Mesures des smoke tests (réelles, pas des estimations)

| Mesure | **Qwen3-4B** | Qwen3-8B |
|---|---|---|
| Loss initiale (FP16) | 1,61 / 1,57 | 1,73 / 1,68 |
| Loss d'entraînement après 10 étapes | 1,23 | 1,23 |
| Loss de validation (sous-ensemble de 64) | 1,19 | 1,10 |
| Tenseurs LoRA modifiés | 504 | 504 |
| VRAM maximale | **6,16 Go** (estimation 5,89) | 11,65 Go (estimation 9,69) |
| Temps par étape | **21,4 s** | 34,1 s |
| Projection MODE 2 (298 étapes, 1 époque) | **~1,8 h**, 1 session | ~2,8 h, 1 session |

Rapports : `reports/smoke_report_t4_qwen3-4b_2026-11-26.json` et `reports/smoke_report_t4_qwen3-8b_2026-11-26.json`. La loss de validation du 8B est un peu plus basse (1,10 contre 1,19), un écart attendu entre tailles de modèle ; sur 10 étapes, il n'indique pas la qualité finale.

### Détail du smoke test Qwen3-8B

| Mesure | Valeur | Lecture |
|---|---|---|
| Loss initiale | 1,73 / 1,68 | finie en FP16 : pas de débordement |
| Loss d'entraînement après 10 étapes | 1,23 | en baisse |
| Loss de validation (sous-ensemble) | 1,10 | finie |
| Tenseurs LoRA modifiés | 504 | 36 couches × 7 modules × 2 matrices (A, B) : l'adaptateur apprend partout |
| VRAM maximale | **11,65 Go** (estimation : 9,69 Go) | ~3 Go de marge sur les ~15 Go utilisables de la T4 |
| Temps par étape | 34,1 s | |
| Projection MODE 2 | 298 étapes (1 époque), **~2,8 h**, 1 session | checkpoint toutes les 20 étapes (~11 min) |

Une loss sur 10 étapes ne dit rien de la qualité finale : seul le notebook 05 (comparaison avec le modèle d'origine) le dira.

Sources des chiffres, générées par `tools/readiness_reports.py --data processed_v2_2` et par les tests :

- `FINAL_DATASET_AUDIT.md`, `QUESTION_COVERAGE_MATRIX.csv`, `LANGUAGE_QUALITY_REPORT.md`, `SA32_CHECK.csv` ;
- `COLAB_T4_COMPATIBILITY_REPORT.md`, `notebook_static_check.json` ;
- `data/processed_v2_2/CHANGELOG_v2.2.md`.

## 1. Ce que v2.2 corrige par rapport à v2.1

| Problème v2.1 | Correction v2.2 |
|---|---|
| Frais, prérequis, modules, durée et débouchés absents de nombreuses fiches, **sans aucun exemple de refus**. Risque élevé d'invention. | **330 refus ciblés** (« la fiche ne précise pas X » + contacts). L'absence est vérifiée dans **tout** le corpus, sans distracteur pouvant contenir l'information. 0 catégorie à risque élevé. |
| Information présente ailleurs dans le corpus | **8 réponses inter-documents** (prérequis de 2 parcours via la fiche générale de la licence). 8 réponses ancrées pour les « matières » du cycle préparatoire et la durée de l'architecture (« Cursus de 6 ans »). |
| Documents nécessaires : 0 exemple | 16 exemples d'information absente (aucune source), en entraînement. L'évaluation se fait via 4 questions SA-32. |
| 52 questions « de le » / « à le » | Corrigées (« du », « au »). Plus 0 problème grave. |
| Paraphrase de la question SA-32 AMB-003 en entraînement | Les paraphrases proches (similarité ≥ 0,6) des 19 questions SA-32 sont exclues : 8 exemples retirés. Similarité maximale restante : 0,564. |
| Peu de clarifications et de hors-sujet | +15 clarifications et +12 hors-sujet (réponses du moteur de règles / de politique). |

## 2. Dataset v2.2

| Point | État |
|---|---|
| Volume | **3 043 exemples** : train 2 379 (78,2 %), validation 350 (11,5 %), test 314 (10,3 %). Plus 19 SA-32 dans `evaluation.jsonl`. |
| Langues | fr 852, ar_tn 730, arabizi 727, mixed 734 |
| Fuites / doublons | 0 groupe partagé, 0 conversation identique, 0 document d'évaluation en contexte d'entraînement, 0 doublon. Les ajouts sont rattachés au groupe et au split de leur fiche. |
| Sources / chiffres | `source_refs` toutes valides. 0 nombre absent du prompt. 0 réponse « vérifiée ». |
| Gravité | 0 haute, 10 moyennes (registre « القبول », laissé à la relecture native), 25 basses (extraits officiels courts). |
| Tokens | p50 783, p95 953 ; 98,9 % des exemples ≤ 1 024 tokens |
| Relecture native | **Non faite : 1 994 formulations** (`reports/human_validation_required_v2_2.csv`) |

## 3. Couverture (nombre d'exemples, v2.2)

| Catégorie | Exemples | État | Risque d'invention |
|---|---:|---|---|
| Présentation des formations | 875 | SUFFISANT | faible |
| Programme et modules | 30 | INSUFFISANT | moyen : le corpus n'a des modules que pour 2 fiches sur 36, les autres reçoivent un refus ciblé |
| Conditions d'admission | 332 | SUFFISANT | moyen |
| Frais de formation | 156 | SUFFISANT | moyen : absence couverte par 111 refus ciblés |
| Durée des formations | 94 | ACCEPTABLE | moyen |
| Débouchés professionnels | 487 | SUFFISANT | moyen |
| Orientation selon le bac | 30 | INSUFFISANT | moyen : le corpus ne permet pas plus sans inventer ; absente du test |
| Comparaison des formations | 202 | SUFFISANT | faible |
| Inscription et candidature | 32 | INSUFFISANT | moyen : corpus pauvre, pas de date limite |
| Documents nécessaires | 16 | INSUFFISANT | moyen : pas de source, le backend renvoie une liste non sourcée |
| Questions ambiguës | 43 | ACCEPTABLE | faible |
| Informations absentes (générales) | 62 | ACCEPTABLE | faible |
| Questions hors sujet | 32 | INSUFFISANT | faible |
| Questions multi-tours | 299 | SUFFISANT | — |
| Absence ciblée par fiche | 330 | SUFFISANT | risque de **sur-refus** à surveiller (`absence_recognized` / `cites_source`) |
| Bourses | 15 | INSUFFISANT | faible (un seul document) |
| Salutations | 8 | INSUFFISANT | traitées par les règles du backend |
| Variantes orthographiques (transversal) | 384 | SUFFISANT | — |

Les catégories encore « insuffisantes » le sont faute de contenu dans le corpus (modules, orientation, inscription, documents, bourses) ou de vraies questions d'étudiants. Les compléter sans source reviendrait à inventer. La seule voie fiable est d'enrichir le corpus officiel (liste des pièces, dates, modules) ou d'ajouter des questions réelles anonymisées.

## 4. Modèle, notebooks, tests

- **Modèle** : `Qwen/Qwen3-4B` (choix retenu), Apache-2.0, `ADAPTER_STRATEGY = "fresh"`. QLoRA à 1 024 tokens estimé à ~5,9 Go sur T4 (le 8B : 11,65 Go mesurés). Détails : `COLAB_T4_COMPATIBILITY_REPORT.md`.
- **Notebooks** : analyse statique sans problème sur les 7 ; v2.2 par défaut. Le notebook 02 reconstruit v2.2 à l'identique (empreintes SHA-256 vérifiées sur un faux Drive).
- **Tests exécutés** (2026-11-26) :
  - `pytest tests` avec Python 3.12, torch 2.6, transformers 5.20.1 et peft 0.21.2, sur CPU : **74 réussis** ;
  - `pytest tests` avec le Python système (sans torch) : **64 réussis, 2 ignorés** ;
  - les tests torch utilisent un Qwen3 minuscule et aléatoire ;
  - backend : non modifié pendant cette passe (dernier passage complet : 80 réussis).
- **Aucun test local ne prouve que Qwen3-8B s'entraîne sur T4** : seul le smoke test sur Colab le peut.

## 5. Risques restants

1. FP16 sur T4 (pas de BF16) : le smoke test le dira. En cas d'échec : GPU BF16 ou `Qwen/Qwen3-4B`, à choisir manuellement.
2. Sur-refus possible : 330 refus ciblés, soit 11 % du dataset. À surveiller dans le notebook 05 (`absence_recognized` sur la tâche `absence_in_doc`, `cites_source` sur `qa_grounded`).
3. Formulations derja / Arabizi non relues ; corps des réponses en français.
4. Le backend (non modifié) diverge du corpus :
   - frais de Génie Mécanique et Génie Civil (611 DT) absents du corpus ;
   - « Architecture (5 ans) » alors que le corpus indique 6 ans ;
   - liste des pièces du dossier non sourcée.
5. Évaluation : orientation absente du test, 2 comparaisons seulement en test.
6. Sessions Colab gratuites : la reprise depuis les checkpoints est prévue.
