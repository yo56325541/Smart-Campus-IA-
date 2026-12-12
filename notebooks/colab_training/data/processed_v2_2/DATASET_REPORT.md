# DATASET_REPORT — SmartCampus AI, dataset v2.2 (couverture corrigée)

Rapport généré automatiquement par `build_dataset_v2.py` : tous les chiffres sont calculés.

## 1. Analyse de l'existant

- **Dataset v1** (conservé dans `data/processed/`) : 457 exemples, une seule paraphrase par (document, intention, langue), aucune conversation multi-tours, aucune faute d'orthographe, aucune comparaison ni orientation par bac.
- **Corpus RAG** : 41 documents, dont 36 fiches de formation ; **41 / 41** ont le statut `non_verifie`.
- **Intentions absentes** des fiches de formation (non générées, jamais inventées) : debouches manquant dans 7 fiches, frais manquant dans 28 fiches, modules manquant dans 34 fiches, prerequis manquant dans 21 fiches.
- **SA-32** : 19 questions FR sans réponse de référence, conservées dans `evaluation.jsonl` (jeu indépendant, jamais utilisé à l'entraînement).

## 2. Volume et répartition

| Split | Exemples | Part | Groupes |
|---|---|---|---|
| train | 2379 | 78.2% | 88 |
| validation | 350 | 11.5% | 10 |
| test | 314 | 10.3% | 8 |
| **total** | 3043 | 100 % | 106 |

### Exemples par langue

| Langue | train | validation | test | total |
|---|---|---|---|---|
| Français | 670 | 96 | 86 | 852 |
| Arabe tunisien (graphie arabe) | 569 | 85 | 76 | 730 |
| Arabizi (derja en lettres latines) | 567 | 84 | 76 | 727 |
| Mélange français / tunisien | 573 | 85 | 76 | 734 |

### Exemples par tâche

| Tâche | train | validation | test | total |
|---|---|---|---|---|
| qa_grounded | 1565 | 226 | 230 | 2021 |
| absence_in_doc | 280 | 34 | 16 | 330 |
| multi_turn | 218 | 44 | 37 | 299 |
| comparison | 185 | 15 | 2 | 202 |
| no_info | 48 | 16 | 14 | 78 |
| clarification | 21 | 11 | 11 | 43 |
| off_topic | 24 | 4 | 4 | 32 |
| orientation | 30 | 0 | 0 | 30 |
| greeting | 8 | 0 | 0 | 8 |

### Exemples par intention

| Intention | Exemples |
|---|---|
| presentation | 875 |
| debouches | 623 |
| prerequis | 380 |
| frais | 203 |
| duree | 142 |
| comparaison_debouches | 142 |
| frais_absent | 112 |
| prerequis_absent | 68 |
| modules_absent | 66 |
| duree_absent | 56 |
| no_info | 48 |
| admission | 44 |
| ambiguous | 43 |
| modules | 38 |
| hors_sujet | 32 |
| comparaison_prerequis | 30 |
| orientation_bac | 30 |
| debouches_absent | 28 |
| comparaison_presentation | 20 |
| not_offered | 16 |
| bourses | 15 |
| date_limite | 14 |
| comparaison_frais | 10 |
| greeting | 8 |

## 3. Provenance et fiabilité

| Indicateur | Valeur |
|---|---|
| Conversations multi-tours | 299 (2 tours : 244, 3 tours : 55) |
| Questions synthétiques (gabarits rédigés) | 3043 |
| dont variantes avec fautes d'orthographe | 384 |
| Exemples réels fournis par l'utilisateur | 0 |
| Réponses = extraits verbatim de documents officiels | 2552 |
| Réponses issues de documents au statut **vérifié** | 0 |
| Réponses du moteur de règles backend | 129 |
| Réponses de politique rédigées (hors sujet) | 32 |
| Réponses distinctes | 968 |
| Questions finales distinctes | 2771 |

Toutes les réponses universitaires citent `document_id` et `source_url` (champ `source_refs`). Le corpus étant entièrement `non_verifie`, **aucune réponse ne provient d'une source au statut vérifié** : chaque réponse porte la mention « non vérifié » et, pour les frais, la réserve « indicatifs ».

## 4. Contrôles qualité

| Contrôle | Résultat |
|---|---|
| Exemples générés | 3059 |
| Invalides | 0 |
| Doublons retirés | 16 |
| Contradictions retirées | 0 |
| Trop longs (> budget) retirés | 110 |
| Exclus car identiques à une question SA-32 | 8 |
| Conservés | 3043 |
| Fuites (groupes / questions / documents d'éval. en contexte train) | 0 / 0 / 0 |
| Accord détecteur de langue heuristique / étiquette | 0.715 |

Longueur (tokenizer Qwen) : p50 = 783, p95 = 953, max = 1095 tokens ; 98.9% des exemples tiennent dans 1 024 tokens (2.0% dans 512).

## 5. Questions sans réponse fiable

- **110 exemples** apprennent à refuser ou à rediriger (information absente, formation non proposée, hors sujet).
- **Intentions manquantes par document** (aucune réponse vérifiable possible) :

  - `architecture-iit` : debouches, modules
  - `cycle-preparatoire-iit` : debouches, modules
  - `ingenierie-genie-civil-iit` : frais, debouches, modules
  - `ingenierie-genie-industriel-iit` : modules
  - `ingenierie-genie-informatique-iit` : debouches, modules
  - `ingenierie-genie-mecanique-iit` : frais, debouches, modules
  - `ingenierie-genie-procedes-iit` : modules
  - `licence-big-data-iit` : prerequis, frais, modules
  - `licence-business-administration-isb` : frais, modules
  - `licence-business-economics-isb` : frais, modules
  - `licence-business-intelligence-isb` : prerequis, frais, modules
  - `licence-comptabilite-isb` : prerequis, frais, debouches, modules
  - `licence-droit-des-affaires-isb` : prerequis, frais, modules
  - `licence-droit-prive-isb` : frais, modules
  - `licence-finance-isb` : prerequis, frais, modules
  - `licence-genie-logiciel-iit` : prerequis, frais, modules
  - `licence-informatique-presentation-generale-iit` : debouches, modules
  - `licence-logistique-production-isb` : prerequis, frais, modules
  - `licence-management-isb` : prerequis, frais, modules
  - `licence-marketing-isb` : prerequis, frais, modules
  - `licence-reseaux-cybersecurite-iit` : prerequis, frais, modules
  - `licence-ressources-humaines-isb` : prerequis, frais, modules
  - `licence-systemes-embarques-iot-iit` : prerequis, frais, modules
  - `licence-transport-logistique-isb` : prerequis, frais, modules
  - `master-marketing-digital-anglais-isb` : prerequis, frais, modules
  - `master-mba-isb` : frais, modules
  - `master-science-finance-isb` : prerequis, frais, modules
  - `mastere-audit-interne-isb` : prerequis, frais, modules
  - `mastere-comptabilite-isb` : frais, modules
  - `mastere-droit-affaires-co-construit-isb` : prerequis, frais, modules
  - `mastere-finance-entreprise-isb` : prerequis, frais, modules
  - `mastere-management-marketing-agroalimentaire-isb` : prerequis, frais, modules
  - `mastere-marketing-digital-fr-isb` : prerequis, frais, modules
  - `mastere-marketing-distribution-relation-client-isb` : prerequis, frais, modules

- **SA-32** — répondabilité estimée à partir du corpus (heuristique documentée) :

| Question | Répondabilité | Notes / documents récupérés |
|---|---|---|
| ADM-001 | partielle_via_rag | frais-et-conditions-generales-iit, criteres-admission-ingenierie-iit-pdf, procedure-admission-ingenierie-iit |
| ADM-002 | sans_reponse_verifiable | Aucun document du corpus ne liste les pièces du dossier (la liste du moteur de règles n'est pas sourcée). |
| ADM-003 | sans_reponse_verifiable | Aucune date limite dans le corpus (règle backend : ne jamais en inventer). |
| ADM-004 | clarification_attendue | Formation non précisée : clarification attendue. |
| ADM-005 | clarification_attendue | Formation non précisée : clarification attendue.; Diplôme et formation non précisés : clarification attendue. |
| ORI-001 | partielle_via_rag | cycle-preparatoire-iit, ingenierie-genie-informatique-iit, frais-et-conditions-generales-iit |
| ORI-002 | partielle_via_rag | criteres-admission-ingenierie-iit-pdf, licence-droit-des-affaires-isb |
| ORI-003 | partielle_via_rag | frais-et-conditions-generales-iit, licence-seier-iit, cycle-preparatoire-iit |
| ORI-004 | partielle_via_rag | licence-informatique-presentation-generale-iit, ingenierie-genie-procedes-iit, architecture-iit |
| REF-001 | sans_reponse_verifiable | Aucun document du corpus ne liste les pièces du dossier (la liste du moteur de règles n'est pas sourcée). |
| REF-002 | sans_reponse_verifiable | Aucun document du corpus ne liste les pièces du dossier. |
| REF-003 | sans_reponse_verifiable | Aucun document du corpus ne liste les justificatifs. |
| REF-004 | clarification_attendue | Formation non précisée : clarification attendue. |
| REF-005 | partielle_via_rag | frais-et-conditions-generales-iit, licence-seier-iit, cycle-preparatoire-iit |
| REF-006 | clarification_attendue | Formation non précisée : clarification attendue. |
| AMB-001 | clarification_attendue | Formation non précisée : clarification attendue. |
| AMB-002 | clarification_attendue | Formation et diplôme non précisés : clarification attendue. |
| AMB-003 | clarification_attendue | Question subjective : demander le profil. |
| AMB-004 | clarification_attendue | Formation visée non précisée : clarification attendue. |

⚠️ **Constat** : le moteur de règles du backend renvoie une liste de pièces (Bac, relevés, CIN, CV, photos) qui ne figure dans **aucun** document du corpus. Elle n'a donc pas été utilisée comme réponse d'entraînement.

## 6. Relecture des formulations tunisiennes et Arabizi

- 2191 exemples portent `review_status = à_relire_natif` (ar_tn, arabizi, mixed).
- Aucune relecture par un locuteur natif n'a encore eu lieu : les gabarits ont été rédigés et vérifiés uniquement pour la cohérence interne (orthographe Arabizi homogène, mots derja courants).
- Grille à remplir : `review/native_review.csv` (une ligne par formulation distincte). Après relecture, corriger les gabarits dans `smartcampus_ft/dataset_builder.py` / `dataset_v2.py` et relancer le build.

## 7. Fichiers

- `dataset_full.jsonl` (tous les exemples, champ `split`), `train.jsonl`, `validation.jsonl`, `test.jsonl`
- `evaluation.jsonl` : 19 questions SA-32 avec contexte récupéré comme en production
- `dataset_stats.json`, `quality_report.json`, `review/native_review.csv`
