# Dataset v2.3 — journal des changements

Généré par `build_dataset_v23.py`. Les datasets v1, v2, v2.1 et v2.2 sont inchangés.

## Pourquoi

Benchmark du 2026-11-28 (`reports/benchmark_smartcampus_v1`) : le modèle fine-tuné sur v2.2 ne demande une précision que pour 23 % des questions ambiguës (souvent remplacée par le gabarit « information absente ») et refuse 62 % des questions hors sujet. Le train v2.2 ne contenait que 2 motifs ambigus.

## Ajouts (entraînement uniquement)

- 104 exemples : {'clarification': 56, 'off_topic': 48} ; langues {'fr': 26, 'ar_tn': 26, 'arabizi': 26, 'mixed': 26}.
- Clarification en train : 21 → 77 ; hors sujet : 24 → 72.
- Variantes des 2 motifs backend déjà en entraînement ; 5 nouveaux motifs ambigus (durée, débouchés, programme, concours, demande d'informations générale) ; 6 nouveaux sujets hors périmètre.
- **Aucune information universitaire créée** : les réponses sont des demandes de précision (sans fait) ou la réponse de politique hors sujet existante.
- Retirés car trop proches d'une question SA-32 : 0.

## Garanties

- Validation et test **identiques** à v2.2 (vérifié exemple par exemple) : les résultats du benchmark restent comparables.
- Aucun ajout dans les motifs ambigus de validation/test (« c'est combien », « comment faire »).
- 78 exemples à relire par un locuteur natif : `review/native_review_v23.csv`.
