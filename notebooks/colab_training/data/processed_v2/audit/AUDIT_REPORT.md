# Audit du dataset v2 — SmartCampus AI

Audit automatique (`tools/audit_dataset_v2.py`). Aucune donnée n'est modifiée. Les 41 documents du corpus ont tous le statut `non_verifie` : aucune réponse n'est présentée comme officiellement vérifiée.

## Verdict : **À CORRIGER AVANT ENTRAÎNEMENT**

- 17 problèmes de gravité haute
- 1695 formulations derja/Arabizi/mixtes jamais relues par un locuteur natif

## 1. Cohérence et répartition

- Exemples : **2656** ; identifiants uniques : oui ; doublons exacts : 0.
- Répartition : train 2048 (77.1%), validation 312 (11.7%), test 296 (11.1%) — cible 80/10/10, écart dû aux groupes indivisibles.
- Réponses distinctes : 622 ; une même réponse est réutilisée au plus 8 fois (paraphrases × fautes) → risque de sur-apprentissage, d'où 1 époque recommandée.

| Langue | train | validation | test |
|---|---|---|---|
| Français | 587 | 87 | 83 |
| Arabe tunisien (graphie arabe) | 487 | 75 | 71 |
| Arabizi (derja en lettres latines) | 483 | 75 | 71 |
| Mélange français / tunisien | 491 | 75 | 71 |

## 2. Fuites entre splits

- Groupes partagés : 0 ; conversations identiques : 0 ; documents d'évaluation dans un contexte d'entraînement : 0 ; SA-32 dans l'entraînement : 0.
- Paires de conversations très similaires (Jaccard trigrammes ≥ 0,9) entre splits : **0**. Elles partagent un même gabarit mais portent sur des documents différents (réponses différentes) : ce n'est pas une fuite de contenu, mais le modèle verra en test des tournures connues. À interpréter comme un test de *généralisation à de nouveaux documents*, pas à de nouvelles formulations.


## 3. Contrôles par exemple

| Gravité | Occurrences |
|---|---|
| basse | 76 |
| haute | 17 |
| info | 733 |
| moyenne | 461 |

| Code | Occurrences |
|---|---|
| DETECT | 733 |
| LING:GENRE-SUIVI | 145 |
| LING:Q-PROGRAMME | 71 |
| LING:AR-GENRE-HIA | 70 |
| LING:AZ-GENRE-HIYA | 56 |
| LING:FR-CONTRACTION | 52 |
| LING:AZ-T9OLI | 36 |
| LING:AR-LITTERAL | 28 |
| COURT | 25 |
| LING:AZ-REGISTRE | 17 |
| LING:AR-REGISTRE | 16 |
| LING:AZ-SNA | 14 |
| LING:AZ-TODHOM | 12 |
| LING:MX-HAD | 5 |
| LING:MX-KIFECH-NOM | 4 |
| LING:AR-FOYER | 2 |
| LING:MX-REDONDANT | 1 |

Codes : NOMBRE = nombre absent du prompt ; SOURCE = référence invalide ; STATUT = mention « non vérifié » absente ; INTENT = réponse sans marqueur de l'intention ; DETECT = désaccord du détecteur heuristique (informatif) ; LING:* = règle linguistique (§4).

## 4. Contrôle linguistique (automatique — pas une validation native)

| Règle | Gravité | Catégorie | Exemples touchés | Formulation repérée | Suggestion |
|---|---|---|---|---|---|
| AZ-TODHOM | haute | erreur d'écriture Arabizi | 12 | todhom | w 9adech men 3am tdoum ? |
| MX-HAD | haute | dialecte non tunisien | 5 | had | Désolé, el question hedhi hors de mon périmètre. |
| GENRE-SUIVI | moyenne | accord de genre | 145 | فيها | -ou / -h (mte3ou, fih, ba3dou) pour cycle / master |
| Q-PROGRAMME | moyenne | réponse décalée | 71 | programme | Réserver « programme » à l'intention modules. |
| AR-GENRE-HIA | moyenne | accord de genre | 70 | شنوّة هي | شنوّة هو {fb} …؟ |
| AZ-GENRE-HIYA | moyenne | accord de genre | 56 | chnowa hiya | chnowa houwa {fb} … ? |
| FR-CONTRACTION | moyenne | grammaire française | 52 | de le | du / au / des / aux (« les frais du cycle ingénieur », « l'accès au cycle ») |
| AR-LITTERAL | moyenne | traduction littérale | 28 | وين توصّل في الخدمة | « شنوّة الخدمة اللي فيها بعد {fb}؟ » |
| AZ-REGISTRE | moyenne | registre littéraire transcrit | 17 | yodhkor | « elli fih bac … » ; « mech men ikhtisasi » -> « ma na3rafch nja3wbek 3la hedha » |
| AR-REGISTRE | moyenne | registre littéraire (arabe standard) | 16 | القبول | ex. « كيفاش يصير الادميسيون » ; « كلّم الإدارة » |
| MX-KIFECH-NOM | moyenne | question incomplète / artificielle | 4 | kifech les | « kifech nekhou bourse ? » / « chnouma les bourses ? » |
| AR-FOYER | moyenne | transcription inhabituelle | 2 | فواييه | « فمّا مبيت ؟ » / « فمّا فوايي ؟ » |
| AZ-T9OLI | basse | orthographe Arabizi | 36 | t9oli | t9olli |
| AZ-SNA | basse | variante lexicale | 14 | men sna | 9adech men 3am … |
| MX-REDONDANT | basse | formulation artificielle | 1 | comment faire, kifech | « kifech na3mel ? » |

- **1695 formulations distinctes** en graphie arabe, Arabizi ou mixte nécessitent une validation humaine : `human_validation_required.csv` (triées par priorité).
- Choix de conception à faire valider : les réponses ar_tn / arabizi / mixed ont une **phrase d'introduction en derja** mais un **corps en français** (extraits officiels non traduits, pour ne pas introduire d'erreur de traduction). Le modèle apprendra donc à répondre surtout en français aux questions en derja.
- Le détecteur de langue est une heuristique : ses désaccords (code DETECT) ne sont pas des erreurs d'étiquette.

## 5. Longueurs

p50 = 794, p95 = 960, max = 1095 tokens ; 98.8% ≤ 1 024 tokens.

## Livrables de l'audit

- `audit_report.html` : rapport consultable avec exemples
- `qc_examples.csv` : une ligne par exemple, problèmes et gravité
- `samples_30_per_language.md` / `.jsonl` : 120 exemples lisibles
- `human_validation_required.csv` : formulations à faire valider par un locuteur natif
- `linguistic_rules.csv` : règles appliquées et explications
