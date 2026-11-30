# Audit du dataset v2 — SmartCampus AI

Audit automatique (`tools/audit_dataset_v2.py`). Aucune donnée n'est modifiée. Les 41 documents du corpus ont tous le statut `non_verifie` : aucune réponse n'est présentée comme officiellement vérifiée.

## Verdict : **VALIDÉ TECHNIQUEMENT — VALIDATION LINGUISTIQUE HUMAINE REQUISE**

- 1994 formulations derja/Arabizi/mixtes jamais relues par un locuteur natif

## 1. Cohérence et répartition

- Exemples : **3043** ; identifiants uniques : oui ; doublons exacts : 0.
- Répartition : train 2379 (78.2%), validation 350 (11.5%), test 314 (10.3%) — cible 80/10/10, écart dû aux groupes indivisibles.
- Réponses distinctes : 968 ; une même réponse est réutilisée au plus 8 fois (paraphrases × fautes) → risque de sur-apprentissage, d'où 1 époque recommandée.

| Langue | train | validation | test |
|---|---|---|---|
| Français | 670 | 96 | 86 |
| Arabe tunisien (graphie arabe) | 569 | 85 | 76 |
| Arabizi (derja en lettres latines) | 567 | 84 | 76 |
| Mélange français / tunisien | 573 | 85 | 76 |

## 2. Fuites entre splits

- Groupes partagés : 0 ; conversations identiques : 0 ; documents d'évaluation dans un contexte d'entraînement : 0 ; SA-32 dans l'entraînement : 0.
- Paires de conversations très similaires (Jaccard trigrammes ≥ 0,9) entre splits : **0**. Elles partagent un même gabarit mais portent sur des documents différents (réponses différentes) : ce n'est pas une fuite de contenu, mais le modèle verra en test des tournures connues. À interpréter comme un test de *généralisation à de nouveaux documents*, pas à de nouvelles formulations.


## 3. Contrôles par exemple

| Gravité | Occurrences |
|---|---|
| basse | 25 |
| info | 868 |
| moyenne | 10 |

| Code | Occurrences |
|---|---|
| DETECT | 868 |
| COURT | 25 |
| LING:AR-REGISTRE | 10 |

Codes : NOMBRE = nombre absent du prompt ; SOURCE = référence invalide ; STATUT = mention « non vérifié » absente ; INTENT = réponse sans marqueur de l'intention ; DETECT = désaccord du détecteur heuristique (informatif) ; LING:* = règle linguistique (§4).

## 4. Contrôle linguistique (automatique — pas une validation native)

| Règle | Gravité | Catégorie | Exemples touchés | Formulation repérée | Suggestion |
|---|---|---|---|---|---|
| AR-REGISTRE | moyenne | registre littéraire (arabe standard) | 10 | القبول | ex. « كيفاش يصير الادميسيون » ; « كلّم الإدارة » |

- **1994 formulations distinctes** en graphie arabe, Arabizi ou mixte nécessitent une validation humaine : `human_validation_required.csv` (triées par priorité).
- Choix de conception à faire valider : les réponses ar_tn / arabizi / mixed ont une **phrase d'introduction en derja** mais un **corps en français** (extraits officiels non traduits, pour ne pas introduire d'erreur de traduction). Le modèle apprendra donc à répondre surtout en français aux questions en derja.
- Le détecteur de langue est une heuristique : ses désaccords (code DETECT) ne sont pas des erreurs d'étiquette.

## 5. Longueurs

p50 = 783, p95 = 953, max = 1095 tokens ; 98.9% ≤ 1 024 tokens.

## Livrables de l'audit

- `audit_report.html` : rapport consultable avec exemples
- `qc_examples.csv` : une ligne par exemple, problèmes et gravité
- `samples_30_per_language.md` / `.jsonl` : 120 exemples lisibles
- `human_validation_required.csv` : formulations à faire valider par un locuteur natif
- `linguistic_rules.csv` : règles appliquées et explications
