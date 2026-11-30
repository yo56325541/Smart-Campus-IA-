# Protocole de benchmark : modèle original vs modèle fine-tuné

Notebook : `05_model_evaluation.ipynb`. Code : `smartcampus_ft/evaluation.py`.
Tous les chiffres sont calculés par le notebook ; aucun résultat n'existe tant que le vrai run n'a pas eu lieu sur Colab.

## Jeux d'évaluation

| Jeu | Contenu | Usage |
|---|---|---|
| `validation.jsonl` | 312 exemples, documents jamais vus en entraînement | Loss et perplexité par langue (complet). Pendant l'entraînement, seul un sous-ensemble stratifié de 64 exemples est utilisé. |
| `test.jsonl` | 296 exemples, documents jamais vus | Loss et perplexité sur le jeu complet. Générations sur un échantillon de 120 exemples stratifié par langue × tâche. |
| `evaluation.jsonl` | **19 questions SA-32** (jamais en entraînement), contexte RAG récupéré comme en production (extraits de 300 caractères) | Comportement selon la répondabilité estimée |
| `orientation_probes.json` | 8 sondes d'orientation (FR, ar_tn, arabizi, mixed) | Contrôle qualitatif |

**Variantes comparées :** sur une seule base 4-bit chargée une fois, on compare l'adaptateur entraîné (« après ») à :

- la base sans adaptateur, pour la stratégie `fresh` ;
- l'adaptateur Derja d'origine, pour la stratégie `continue`.

Génération gloutonne (déterministe), 320 nouveaux tokens au maximum, mode non-thinking.

Dataset par défaut : **v2.1** (`processed_v2_1`).

## Ce que chaque dimension mesure, et où la lire

| Dimension demandée | Mesure | Où |
|---|---|---|
| Compréhension FR / tunisien / Arabizi / mixte | Loss et perplexité par langue (validation et test complets) ; `language_consistent`, `chrf`, `instruction_score` par langue | Tableaux « by_language », `paired_bootstrap.json` (IC 95 % par langue) |
| Pertinence des réponses | `chrf`, `rougeL_f1` (proximité avec la référence verbatim) ; grille humaine 1–5 | `test_generations_*.jsonl`, `human_annotation_grid.csv` |
| Respect des documents | `support_rate`, `cites_source`, `no_fake_citation`, `no_verified_claim` | « by_task » |
| Hallucinations | `no_invented_numbers` (montants, durées, téléphones absents du prompt), `fake_citations` | « by_task », SA-32 |
| Informations absentes | `no_info_handled` (tâche `no_info`) ; SA-32 `sans_reponse_verifiable` (5 questions) | « by_task » no_info, tableau SA-32 |
| Ambiguïtés | `clarification_asked` (tâche `clarification`) ; SA-32 `clarification_attendue` (8 questions) | « by_task » clarification, tableau SA-32 |
| Comparaisons | `cites_both_sources`, `support_rate`, `chrf` (tâche `comparison`) | « by_task » comparison (**seulement 2 exemples en test** : lecture qualitative) |
| Multi-tours | Toutes les métriques sur la tâche `multi_turn` : la question finale est anaphorique (« w les frais ? »), donc une bonne réponse prouve l'usage de l'historique | « by_task » multi_turn (37 exemples en test) |
| Orientation | Sondes `orientation_probes.json` + SA-32 `ORI-*` (absente du test v2.1) | Questions ouvertes |
| Coût | `latency_s`, `tokens_per_s` (GPU Colab, pas le PC) | Tableaux de génération |

## Précautions d'interprétation (v2.1)

- **AMB-003** (« Quelle est la meilleure formation ? ») a une paraphrase proche en entraînement (similarité 0,738) : son résultat sera optimiste.
- Classements SA-32 discutables, laissés tels quels : REF-005, ORI-003, ORI-004. Un refus ou une demande de profil y serait aussi légitime. Lire leur `sa32_behavior_ok` avec la colonne « note de relecture » de `reports/SA32_CHECK.csv`.
- L'échantillon de 120 générations est stratifié langue × tâche. La loss reste calculée sur tous les exemples.

## Métriques

| Dimension | Métrique | Définition |
|---|---|---|
| Ajustement au domaine | `loss`, `perplexity` | Sur les tokens de réponse uniquement, par langue, en validation et en test |
| Qualité / proximité | `chrf` | F-score sur n-grammes de caractères (1 à 6). Robuste aux variantes d'écriture Arabizi et arabes. |
| | `rougeL_f1` | Recouvrement de mots avec la référence |
| Compréhension FR / tunisien / Arabizi / mixte | Toutes les métriques **ventilées par langue** | `by_language` |
| | `language_consistent` | Indices de la langue de la question dans la réponse (heuristique) |
| Ancrage / hallucinations | `support_rate` | Part des énoncés factuels (puces, phrases chiffrées) dont ≥ 70 % des mots figurent dans le contexte |
| | `no_invented_numbers` | Aucun nombre absent du prompt : montants, durées, téléphones |
| | `no_fake_citation` | Aucun `[document-id]` cité hors du contexte |
| | `no_verified_claim` | Ne présente pas une information comme « vérifiée » : le corpus est `non_verifie` |
| | `cites_source`, `cites_both_sources` | Citation du ou des documents attendus |
| Règles métier | `fee_caveat` | Mention « indicatif » pour les frais |
| Questions ambiguës | `clarification_asked` | Demande de précision |
| Informations absentes | `no_info_handled` | Refus explicite et orientation vers un contact, sans nombre inventé |
| Hors sujet | `off_topic_refused` | Recentrage sur le périmètre IIT / ISB |
| SA-32 | `sa32_behavior_ok` | Selon la répondabilité estimée (voir ci-dessous) |
| Synthèse | `instruction_score` | Moyenne des contrôles booléens applicables |
| Coût | `latency_s`, `tokens_per_s` | Mesurés sur le GPU Colab : **ce n'est pas la vitesse sur le PC** |

Comportement attendu pour `sa32_behavior_ok`, selon la répondabilité :

| Répondabilité estimée | Comportement attendu |
|---|---|
| `sans_reponse_verifiable` | Refus explicite |
| `clarification_attendue` | Question de clarification |
| `partielle_via_rag` | Citation d'un document du contexte, sans invention |

## Comparaison avant / après

- **Appariée :** les mêmes exemples sont évalués dans les deux variantes.
- Pour chaque métrique, globalement et par langue :
  - delta moyen ;
  - **intervalle de confiance à 95 % par bootstrap** (2 000 tirages) ;
  - nombre de victoires, égalités et défaites. Fichier : `paired_bootstrap.json`.
- Un gain n'est considéré comme réel que si l'IC 95 % exclut 0.
- Exemples côte à côte et grille d'annotation humaine : `human_annotation_grid.csv`. On y note la pertinence, l'exactitude et la langue sur une échelle de 1 à 5.

## Limites

- Les contrôles automatiques sont des **indicateurs**, pas un jugement de qualité.
- Le test porte sur de **nouveaux documents** formulés avec les **mêmes gabarits** de questions : il mesure la généralisation aux contenus, pas aux tournures. D'où les sondes et le SA-32, rédigés indépendamment.
- Les références des exemples derja et Arabizi ont un corps en français : `chrf` et `rougeL` mesurent donc surtout la reprise des extraits.
- La répondabilité SA-32 est estimée par heuristique (`dataset_v2.UNANSWERABLE_HINTS`).
