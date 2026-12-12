# Recommandation finale — modèle SmartCampus AI

Date : 2026-11-28 · Source : `full_benchmark_report.md`, `evaluation_results.csv`, `evaluation_summary.json` (247 questions × 3 modèles, 0 erreur, 212 jugements LLM).

## Verdict

**Le modèle fine-tuné `smartcampus-derja-qwen3-4b` est le meilleur des trois en qualité**, avec des écarts statistiquement significatifs (p Holm < 1e-7) sur le comportement attendu et toutes les métriques automatiques, dans les quatre langues.
**Il est en revanche 3 fois plus lent que `qwen2.5:3b` sur ce PC** (RTX 3050 4 Go : le modèle 4B ne tient pas entièrement en VRAM).

Recommandation : **adopter le fine-tuné comme modèle cible, mais ne pas remplacer `qwen2.5:3b` tout de suite**. Il faut d'abord trois actions : une revue humaine, une correction de la clarification et un déploiement qui règle la latence. Le backend n'a pas été modifié.

## Chiffres clés

| | Fine-tuné | Qwen3-4B original | qwen2.5:3b (backend) |
|---|---|---|---|
| Score global pondéré | **0.798** (1er) | 0.620 (3e) | 0.734 (2e) |
| Comportement correct (accuracy) | **0.830** | 0.640 | 0.587 |
| F1 macro comportement | **0.613** | 0.317 | 0.276 |
| Abstention quand l'info manque (rappel ABSTAIN) | **0.820** | 0.115 | 0.197 |
| BERTScore F1 | **0.917** | 0.717 | 0.696 |
| chrF | **0.829** | 0.433 | 0.374 |
| Faithfulness (juge, n=64) | **0.836** | 0.680 | 0.734 |
| Hallucination (juge, n=64) | **0.031** | 0.203 | 0.094 |
| Nombres inventés | **0.000** | 0.024 | 0.016 |
| Cite la fiche cible | **1.000** | 0.767 | 0.521 |
| Latence moyenne / P95 | 15.2 s / 22.8 s | 15.8 s / 24.7 s | **4.9 s / 7.1 s** |
| TTFT médian (premier mot) | 2.56 s | 2.54 s | **2.33 s** |
| Taille / VRAM utilisée | 3371 Mo / 2230 Mo | 3371 Mo / 2230 Mo | **2063 Mo (100 % GPU)** |

**Par langue** : le fine-tuné est premier en comportement et en chrF dans chaque langue (ar_tn, arabizi, fr, mixed).
- Le gain le plus net concerne le derja en écriture arabe : chrF 0.785 contre 0.318 et 0.214.
- Le seul point faible est l'hallucination par règles en `mixed` (0.088), mais il s'agit de faux positifs (voir ci-dessous).

**Le gain vient surtout des questions difficiles** (comportement 0.824 contre 0.46) :
- sans réponse : 0.80 contre 0.13 et 0.21 ;
- hors sujet : 0.63 contre 0.

Sur les questions faciles et factuelles, les trois modèles choisissent presque toujours le bon comportement. Le fine-tuné se distingue alors par la fidélité du contenu.

## Points de vigilance (vérifiés dans les réponses)

1. **Les « hallucinations par règles » du fine-tuné (3.6 %) sont presque toutes des faux positifs.**
   - Sur 9 cas signalés, 8 sont la formule « contactez le secrétariat pour obtenir une information *vérifiée* ». Ce n'est pas une fausse affirmation de vérification.
   - Le 9e cas est une citation de fiche absente du contexte, sur une question ouverte (`ORI-MX-001`).
   - Le taux réel est donc d'environ 0.4 %. Le chiffre du rapport n'a pas été modifié ; le détecteur de la règle « vérifié » est à affiner.
2. **La clarification reste faible pour les trois modèles.**
   - Rappel CLARIFY : fine-tuné 0.23, original 0.20, qwen2.5 0.07.
   - Le fine-tuné répond souvent à une question ambiguë (« c'est combien ? ») avec le gabarit d'abstention ou de hors-périmètre. Il ne demande pas de préciser.
   - C'est la priorité pour un prochain jeu de données.
3. **Les métriques textuelles (Exact Match 0.42, BLEU, ROUGE) surestiment l'avance du fine-tuné.**
   - Il reproduit mot pour mot le style des réponses de référence (60 des 80 factuelles en Exact Match).
   - Aucune question du test n'est identique au train (contrôle de fuite fait), mais les réponses suivent les mêmes gabarits.
   - Il faut s'appuyer d'abord sur le comportement, les hallucinations et le juge : l'avance y reste nette, mais plus modeste.
4. **Le juge LLM est petit**, il a été appliqué à 64 questions seulement et il est peu fiable sur la classification du comportement (0.40 sur les références).
   - Face à qwen2.5:3b, ses écarts ne sont pas significatifs après correction de Holm (exactitude p=0.56, hallucination p=1.0).
   - Face à l'original, l'hallucination jugée est à la limite (p Holm 0.074).
5. **La taille de l'échantillon limite la précision.** 247 questions donnent des intervalles environ 1.6 fois plus larges qu'avec les 659. Les types rares (hors sujet n=8, comparaison n=14) ne donnent que des tendances.
6. **La perplexité n'est pas comparable** entre les trois modèles via Ollama. Seule la loss du fine-tuné est connue : 0.2194 (PPL 1.245).

## Décision proposée

| Option | Avis |
|---|---|
| Remplacer `qwen2.5:3b` par le fine-tuné immédiatement | Non : +10 s par réponse sur ce GPU, clarification à corriger, revue humaine non faite |
| **Garder les deux, puis basculer vers le fine-tuné** | **Oui** (voir étapes) |
| Améliorer le fine-tuning | Oui, ciblé : clarification, refus hors sujet, variété de formulation |
| Garder `qwen2.5:3b` seul | Non : 0.587 de comportement correct, n'abstient que dans 20 % des cas sans information, ne refuse jamais le hors-sujet |

Étapes avant de basculer :
1. **Revue humaine native** (derja et arabizi) d'environ 40 réponses du fine-tuné, à prendre dans la colonne `output` de `evaluation_results.csv`.
2. **Ajouter au dataset des exemples de clarification et de hors-sujet**, puis relancer un entraînement sur Colab.
3. **Régler la latence** avec l'une de ces deux solutions :
   - un GPU d'au moins 6 Go, où le 4B tient entièrement en VRAM et descend probablement autour de 5 s ;
   - activer le streaming côté backend, car le premier mot arrive déjà en 2.6 s, comme avec qwen2.5.
4. Ensuite seulement, changer le modèle du backend, par une décision explicite.
