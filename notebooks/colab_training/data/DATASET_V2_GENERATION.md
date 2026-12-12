# Dataset v2 : génération et validation

> **Version par défaut désormais : v2.2** (`processed_v2_2`, 3 043 exemples, `build_dataset_v22.py`, `smartcampus_ft/dataset_v22.py`).
> Elle reprend v2.1, avec les mêmes groupes et les mêmes splits, et ajoute :
>
> - **330 refus ciblés** par fiche (`task = absence_in_doc`) ; l'absence est vérifiée dans tout le corpus, sans distracteur ;
> - des réponses inter-documents ;
> - les pièces du dossier ;
> - des clarifications et des hors-sujet supplémentaires ;
> - la correction des contractions françaises ;
> - l'exclusion des paraphrases des questions SA-32 (similarité ≥ 0,6).
>
> Détail : `processed_v2_2/CHANGELOG_v2.2.md`. Tests : `tests/test_dataset_v22.py`.

> **Mise à jour : v2.1 est la version par défaut** (`dataset_dir_name = "processed_v2_1"`).
> Elle est produite par le même générateur et garde exactement les mêmes exemples, groupes, splits et contextes.
> Des corrections linguistiques « sûres » s'appliquent ensuite au seul texte rédigé (`smartcampus_ft/dataset_v21.py`, 25 règles) :
>
> - `todhom` → `tdoum` / `ydoum` ;
> - « had » marocain → « hedhi » ;
> - accords de genre pour les formations masculines (cycle, master) ;
> - calques et registre littéraire des formules rédigées.
>
> Résultat : 479 exemples corrigés, extraits officiels identiques (vérifié par `tests/test_dataset_v21.py`). Audit v2.1 : aucun problème grave, aucune fuite, aucun doublon.
>
> Détail des corrections : `processed_v2_1/CHANGELOG_v2.1.md` et `processed_v2_1/corrections.csv`.
> Restent pour la relecture native : le registre « القبول », le choix des réponses au corps en français et les 1 702 formulations de `processed_v2_1/audit/human_validation_required.csv`.
>
> Pour reconstruire la v2.1 :
>
> ```powershell
> python D:\backend\notebooks\colab_training\build_dataset_v21.py
> ```

Le dataset v2 reste disponible (`dataset_dir_name = "processed_v2"`), inchangé.
Le dataset v1 (`data/processed/`, 457 exemples) est **conservé intact** et reste sélectionnable
(`DATASET_VERSION = "v1"` dans le notebook 02).

Chiffres, répartition et limites : voir [`processed_v2/DATASET_REPORT.md`](processed_v2/DATASET_REPORT.md), généré automatiquement.

## Régénérer

Sur PC (CPU, quelques secondes, sans GPU, sans entraînement) :

```powershell
python D:\backend\notebooks\colab_training\build_dataset_v2.py
```

Pour mesurer aussi les longueurs en tokens, il faut `transformers` et un tokenizer Qwen. Le chemin ci-dessous est celui du tokenizer Qwen déjà présent sur le PC :

```powershell
python D:\backend\notebooks\colab_training\build_dataset_v2.py --tokenizer D:\smartcampus\lora\qwen25-1.5b-smartcampus
```

Sur Colab, c'est le notebook `02_dataset_preparation.ipynb` qui le reconstruit, avec une vérification SHA-256 contre la version du dépôt.
Le build est déterministe (graine 42) : mêmes sources, mêmes fichiers.

## Sources et méthode

| Bloc | Source de la réponse | Ce qui est rédigé (synthétique) |
|---|---|---|
| Questions-réponses ancrées : toutes les paraphrases | Phrases verbatim du document (`dataset_builder._render_answer`) | Questions : 3 à 6 gabarits par intention et par langue |
| Variantes avec fautes | Même réponse que la paraphrase d'origine | Fautes déterministes (`TYPO_RULES`, une par intention et par langue) |
| Multi-tours (2 et 3 tours) | Tours précédents : extraits verbatim condensés. Dernier tour : réponse complète | Questions de suivi anaphoriques (`FOLLOW_UPS`) |
| Comparaisons | Extraits verbatim des deux documents (même établissement, même niveau) | Question de comparaison |
| Orientation par bac | Liste des fiches dont une phrase contenant « bac » cite **littéralement** le type de bac | Question « j'ai un bac X… » |
| Information absente / formation non proposée | Texte exact du moteur de règles backend ou règle « date limite » du prompt système | Questions |
| Clarification, salutation | Textes exacts du moteur de règles backend | Variantes linguistiques |
| Hors sujet | Réponse de politique rédigée (pas d'information universitaire) | Questions |

Seule la **dernière** réponse de chaque conversation est supervisée (loss). Les tours précédents servent d'historique, comme en production.

### Ce qui n'est jamais fait

- Aucune réponse n'est générée pour une intention absente d'un document. Par exemple, les frais manquent dans 28 fiches.
- Aucune équivalence de bac n'est déduite. « Bac scientifique » n'est pas traduit en « bac maths ».
- La liste des pièces du dossier codée dans le moteur de règles n'est pas réutilisée, car elle n'est sourcée par aucun document.
- Aucun exemple n'est dupliqué pour gonfler le volume : les doublons normalisés sont retirés.

## Champs ajoutés (v2)

| Champ | Contenu |
|---|---|
| `dataset_version` | Toujours `v2` |
| `split` | Split de l'exemple |
| `stratum` | `doc`, `comparison`, `orientation`, `no_info`, `clarification`, `off_topic`, `greeting` ou `user` |
| `answer_source` | `verbatim_corpus`, `backend_rules`, `authored_policy` ou `user` |
| `synthetic_question` | Question rédigée (gabarit) ou réelle |
| `noise` | `none` ou `typo` |
| `review_status` | `à_relire_natif` (ar_tn, arabizi, mixed), `non_relu` (fr) ou `réel` |
| `n_user_turns` | Nombre de tours utilisateur |
| `source_refs` | Liste de `{document_id, source_url, statut_verification}` |

Le format `messages` (system, user/assistant alternés) passe directement par `tokenizer.apply_chat_template` de Qwen3 (mode non-thinking), via `smartcampus_ft/chat_format.py`.

## Découpage et anti-fuite

Les exemples sont répartis par **groupes** avec un algorithme glouton pondéré, pour viser 80 / 10 / 10. Résultat obtenu : 77,1 / 11,7 / 11,1. L'écart vient de la taille des groupes et du minimum d'un groupe par split d'évaluation.

| Type de groupe | Contenu |
|---|---|
| Document | Toutes ses paraphrases, fautes et conversations |
| Paire comparée | Les deux documents sont pris dans le même split |
| Profil d'orientation (bac × établissement) | Documents de contexte pris dans le split du groupe |
| Scénario de règles | Tous ses exemples |

Contrôles automatiques : le build échoue si l'un d'eux détecte une fuite.

- `group_overlap` : aucun groupe partagé entre deux splits ;
- `question_overlap` : aucune conversation (suite des questions normalisées) identique entre deux splits ;
- `eval_doc_in_train_context` : aucun document de validation ou de test n'apparaît dans un contexte d'entraînement.

Les 19 questions SA-32 sont exclues de l'entraînement (4 formulations identiques retirées). Elles sont placées dans `evaluation.jsonl` avec le contexte RAG récupéré comme en production (extraits tronqués à 300 caractères).

### Limites du découpage

- **Orientation :** elle n'apparaît qu'en train (30 exemples). Aucun document des splits de validation et de test ne mentionne de type de bac. Elle s'évalue donc avec les questions SA-32 `ORI-*` et `data/orientation_probes.json`.
- **Comparaisons :** seulement 2 en test, car il y a peu de documents de même niveau dans ce split.

## Validation (tests)

```powershell
python -m pytest D:\backend\notebooks\colab_training\tests -q
```

`tests/test_dataset_v2.py` vérifie :

- volume ≥ 2 000 ;
- fichiers du dépôt identiques au build ;
- v1 intact ;
- absence de fuite, y compris entre paraphrases ;
- proportions des splits et des langues ;
- aucun nombre absent du prompt ;
- chaque puce d'une réponse ancrée présente telle quelle dans le contexte ;
- correspondance littérale de l'orientation ;
- SA-32 réservé ;
- marquages et multi-tours ;
- fautes d'orthographe ;
- avec `SC_TEST_TOKENIZER` : au moins 98 % des exemples dans 1 024 tokens et seule la dernière réponse supervisée.

## Relecture par un locuteur natif

`processed_v2/review/native_review.csv` contient une ligne par formulation distincte en graphie arabe, Arabizi ou mixte (1 695 lignes). Les colonnes à remplir sont `correct (oui/non)`, `correction proposée` et `relecteur`.

Après relecture :

1. corriger les gabarits dans `smartcampus_ft/dataset_builder.py` (gabarits v1) et `smartcampus_ft/dataset_v2.py` (gabarits v2, suivis, fautes) ;
2. relancer `build_dataset_v2.py` puis les tests.

Aucune relecture native n'a encore été faite.
