# Dataset v2.2 — journal des changements

Généré par `build_dataset_v22.py`. Les datasets v1, v2 et v2.1 sont inchangés. **Aucune information universitaire n'a été créée** : les ajouts sont soit des extraits verbatim d'un document du corpus, soit des réponses d'absence (« la fiche ne précise pas… » + contacts), soit des réponses du moteur de règles / de politique.

## 1. Absence ciblée par fiche (`task = absence_in_doc`)

Pour chaque fiche de formation et chaque intention (frais, prérequis, modules, durée, débouchés), l'absence est vérifiée dans **tout le corpus**, pas seulement dans la fiche.

| Intention | Fiches avec refus ciblé | Exemples |
|---|---|---|
| debouches | 7 | 28 |
| duree | 28 | 56 |
| frais | 28 | 112 |
| modules | 33 | 66 |
| prerequis | 17 | 68 |

Modules et durée : 2 langues par fiche (rotation) pour ne pas sur-représenter le refus ; les 4 langues restent équilibrées sur l'ensemble.

## 2. Cas où l'information existe AILLEURS (pas de refus)

| Cas | Fiches | Traitement |
|---|---|---|
| prerequis — autre document officiel | licence-big-data-iit, licence-systemes-embarques-iot-iit | réponse inter-documents (2 sources citées) |
| duree — autre formulation dans la fiche | architecture-iit | réponse ancrée verbatim |
| modules — autre formulation dans la fiche | cycle-preparatoire-iit | réponse ancrée verbatim |
| licence-big-data-iit:frais | — | non généré : inter-documents trop long pour 1 024 tokens → refus ciblé de la fiche |
| licence-genie-logiciel-iit:frais | — | non généré : inter-documents trop long pour 1 024 tokens → refus ciblé de la fiche |
| licence-genie-logiciel-iit:prerequis | — | non généré : source dans un autre split |
| licence-reseaux-cybersecurite-iit:frais | — | non généré : inter-documents trop long pour 1 024 tokens → refus ciblé de la fiche |
| licence-reseaux-cybersecurite-iit:prerequis | — | non généré : source dans un autre split |
| licence-systemes-embarques-iot-iit:frais | — | non généré : inter-documents trop long pour 1 024 tokens → refus ciblé de la fiche |

## 3. Autres ajouts

- Pièces du dossier (aucune source) : 16 exemples d'information absente, en entraînement uniquement (l'évaluation passe par les 4 questions SA-32).
- Clarifications et hors-sujet supplémentaires (réponses du moteur de règles / de politique).

## 4. Corrections de texte

- 575 exemples corrigés : règles v2.1 + contractions françaises (« de le » → « du », « à le » → « au »).
- Exclusion des questions identiques **ou proches (similarité ≥ 0,6)** des 19 questions SA-32 : 8 exemples retirés.

## 5. Constat backend (non modifié)

- Le moteur de règles annonce des frais pour Génie Mécanique et Génie Civil (611 DT) : ce montant **ne figure pas** dans le corpus (le document général ne cite que Procédés et Industriel).
- Il annonce « Architecture (5 ans) » alors que la fiche du corpus indique « Cursus de 6 ans ».
- Il renvoie une liste de pièces du dossier absente du corpus.

Relecture native toujours requise : `review/native_review.csv` et l'audit.
