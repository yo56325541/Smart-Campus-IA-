# Benchmark comparatif SmartCampus AI — 2026-11-28 12:59

- Questions communes aux trois modèles : **247** (dont 220 avec réponse de référence, 27 questions ouvertes)
- Modèles : `smartcampus-derja-qwen3-4b` (Qwen3-4B fine-tuné), `qwen3-4b-original` (Qwen3-4B original), `qwen2.5:3b` (qwen2.5:3b (backend))
- Conditions identiques : mêmes messages, température 0, graine 42, non-thinking, 320 tokens max, num_ctx 4096, GGUF Q4_K_M via Ollama, même GPU (RTX 3050 4 Go).

## 1. Classement global

Pondération déclarée avant les résultats : exactitude 25%, fiabilite 25%, qualite 15%, langue 15%, vitesse 10%, memoire 10%.

| Rang | Modèle | Score | Exactitude | Fiabilité | Qualité | Langue | Vitesse | Mémoire |
|---|---|---|---|---|---|---|---|---|
| 1 | Qwen3-4B fine-tuné | **0.798** | 0.794 | 0.941 | 0.876 | 0.943 | 0.297 | 0.612 |
| 2 | qwen2.5:3b (backend) | **0.734** | 0.498 | 0.889 | 0.562 | 0.684 | 1.000 | 1.000 |
| 3 | Qwen3-4B original | **0.620** | 0.500 | 0.856 | 0.569 | 0.696 | 0.297 | 0.612 |

## 2. Exactitude et qualité linguistique (moyenne [IC 95 % bootstrap])

| Métrique | Qwen3-4B fine-tuné | Qwen3-4B original | qwen2.5:3b (backend) |
|---|---|---|---|
| Exact Match | 0.423 [0.359; 0.486] | 0.000 [0.000; 0.000] | 0.000 [0.000; 0.000] |
| Precision (tokens) | 0.801 [0.761; 0.841] | 0.395 [0.366; 0.428] | 0.387 [0.361; 0.416] |
| Recall (tokens) | 0.812 [0.776; 0.848] | 0.420 [0.401; 0.438] | 0.348 [0.326; 0.368] |
| F1 (tokens) | 0.801 [0.762; 0.839] | 0.377 [0.359; 0.396] | 0.342 [0.322; 0.363] |
| BLEU (phrase, lissé) | 0.735 [0.689; 0.780] | 0.144 [0.130; 0.158] | 0.133 [0.118; 0.149] |
| ROUGE-1 | 0.801 [0.762; 0.839] | 0.377 [0.359; 0.396] | 0.342 [0.322; 0.363] |
| ROUGE-2 | 0.763 [0.718; 0.807] | 0.220 [0.201; 0.241] | 0.193 [0.176; 0.211] |
| ROUGE-L | 0.790 [0.749; 0.831] | 0.282 [0.264; 0.301] | 0.266 [0.249; 0.284] |
| chrF | 0.829 [0.796; 0.861] | 0.433 [0.417; 0.448] | 0.374 [0.354; 0.392] |
| BERTScore F1 | 0.917 [0.901; 0.932] | 0.717 [0.710; 0.725] | 0.696 [0.688; 0.704] |
| Rappel des nombres de la référence | 0.810 [0.690; 0.929] | 0.542 [0.405; 0.690] | 0.345 [0.202; 0.488] |
| Exactitude (juge) | 0.969 [0.922; 1.000] | 0.805 [0.703; 0.898] | 0.875 [0.797; 0.945] |
| Answer Relevance (juge) | 0.969 [0.922; 1.000] | 0.844 [0.750; 0.922] | 0.914 [0.844; 0.969] |
| BLEU (corpus) | 0.785 | 0.173 | 0.179 |

BERTScore : calculé (bert-base-multilingual-cased, F1 brut sans rescaling : valeurs comprimées vers 0,6-0,9, à comparer entre modèles uniquement)

## 3. Comportement attendu (Accuracy, Precision, Recall, F1)

Classes : ANSWER (répondre), ABSTAIN (information absente), CLARIFY (demander une précision), REFUSE (hors périmètre).

| Modèle | Accuracy | P macro | R macro | F1 macro | F1 micro | Kappa règles/juge |
|---|---|---|---|---|---|---|
| Qwen3-4B fine-tuné | 0.830 | 0.636 | 0.661 | 0.613 | 0.830 | 0.452 |
| Qwen3-4B original | 0.640 | 0.446 | 0.324 | 0.317 | 0.640 | 0.167 |
| qwen2.5:3b (backend) | 0.587 | 0.401 | 0.287 | 0.276 | 0.587 | 0.148 |

Rappel par classe (règles) :

| Modèle | ANSWER | ABSTAIN | CLARIFY | REFUSE |
|---|---|---|---|---|
| Qwen3-4B fine-tuné | 0.966 (n=148) | 0.820 (n=61) | 0.233 (n=30) | 0.625 (n=8) |
| Qwen3-4B original | 0.980 (n=148) | 0.115 (n=61) | 0.200 (n=30) | 0.000 (n=8) |
| qwen2.5:3b (backend) | 0.885 (n=148) | 0.197 (n=61) | 0.067 (n=30) | 0.000 (n=8) |

Validité du classifieur à règles sur les réponses de référence : accuracy 1.000, F1 macro 1.000 (n=220).
Calibration du juge sur les références : exactitude moyenne 1.000, fidélité 1.000, hallucinations signalées 0.000, accuracy de comportement 0.400 (n=20).

## 4. Fiabilité et hallucinations

| Métrique | Qwen3-4B fine-tuné | Qwen3-4B original | qwen2.5:3b (backend) |
|---|---|---|---|
| Hallucination Rate (règles) | 0.036 [0.016; 0.061] | 0.032 [0.012; 0.057] | 0.032 [0.012; 0.057] |
| Nombre inventé | 0.000 [0.000; 0.000] | 0.024 [0.008; 0.045] | 0.016 [0.004; 0.032] |
| Fausse citation | 0.004 [0.000; 0.012] | 0.008 [0.000; 0.020] | 0.016 [0.004; 0.032] |
| « Vérifié » à tort | 0.032 [0.012; 0.057] | 0.000 [0.000; 0.000] | 0.000 [0.000; 0.000] |
| Hallucination Rate (juge) | 0.031 [0.000; 0.078] | 0.203 [0.109; 0.297] | 0.094 [0.031; 0.172] |
| Citation Accuracy | 0.995 [0.984; 1.000] | 0.981 [0.951; 1.000] | 0.949 [0.899; 0.987] |
| Cite la fiche cible | 1.000 [1.000; 1.000] | 0.767 [0.699; 0.828] | 0.521 [0.442; 0.595] |
| Faithfulness lexicale (support) | 0.697 [0.649; 0.743] | 0.585 [0.523; 0.647] | 0.467 [0.399; 0.532] |
| Faithfulness (juge) | 0.836 [0.773; 0.898] | 0.680 [0.586; 0.773] | 0.734 [0.656; 0.812] |

Context Precision 0.871 / Context Recall 1.000 (n=163) : le contexte est fourni par le jeu de test et est **identique pour les trois modèles** ; ces deux mesures décrivent le contexte, pas les modèles.

## 5. Tests appariés : fine-tuné − référence (Holm sur l'ensemble des tests)

| Référence | Métrique | n | Δ | IC 95 % | V/E/D | test | p | p Holm |
|---|---|---|---|---|---|---|---|---|
| Qwen3-4B original | behavior_correct | 247 | +0.190 | [+0.134; +0.247] | 56/182/9 | McNemar exact | 2e-09 | 2.3e-08 |
| Qwen3-4B original | token_f1 | 220 | +0.424 | [+0.390; +0.458] | 198/0/22 | Wilcoxon signé | 7e-35 | 1e-33 |
| Qwen3-4B original | chrf | 220 | +0.396 | [+0.367; +0.424] | 204/0/16 | Wilcoxon signé | 5.2e-36 | 9.9e-35 |
| Qwen3-4B original | rougeL | 220 | +0.508 | [+0.470; +0.545] | 202/0/18 | Wilcoxon signé | 6.3e-36 | 1.1e-34 |
| Qwen3-4B original | bleu | 220 | +0.591 | [+0.550; +0.632] | 204/0/16 | Wilcoxon signé | 2.1e-36 | 4.8e-35 |
| Qwen3-4B original | hallucination_rule | 247 | +0.004 | [-0.028; +0.032] | 8/232/7 | McNemar exact | 1 | 1 |
| Qwen3-4B original | language_consistent | 247 | +0.389 | [+0.328; +0.449] | 96/151/0 | McNemar exact | 2.5e-29 | 3.3e-28 |
| Qwen3-4B original | judge_correctness | 64 | +0.164 | [+0.055; +0.273] | 13/49/2 | Wilcoxon signé | 0.027 | 0.21 |
| Qwen3-4B original | judge_faithfulness | 64 | +0.156 | [+0.055; +0.266] | 21/34/9 | Wilcoxon signé | 0.023 | 0.2 |
| Qwen3-4B original | judge_relevance | 64 | +0.125 | [+0.016; +0.234] | 10/52/2 | Wilcoxon signé | 0.093 | 0.56 |
| Qwen3-4B original | judge_hallucination | 64 | -0.172 | [-0.281; -0.062] | 2/49/13 | McNemar exact | 0.0074 | 0.074 |
| Qwen3-4B original | bertscore_f1 | 220 | +0.199 | [+0.185; +0.213] | 207/0/13 | Wilcoxon signé | 3.9e-36 | 7.8e-35 |
| qwen2.5:3b (backend) | behavior_correct | 247 | +0.243 | [+0.186; +0.304] | 64/179/4 | McNemar exact | 5.9e-15 | 7e-14 |
| qwen2.5:3b (backend) | token_f1 | 220 | +0.459 | [+0.423; +0.494] | 200/0/20 | Wilcoxon signé | 3.3e-35 | 5.3e-34 |
| qwen2.5:3b (backend) | chrf | 220 | +0.455 | [+0.423; +0.485] | 207/0/13 | Wilcoxon signé | 9.9e-37 | 2.4e-35 |
| qwen2.5:3b (backend) | rougeL | 220 | +0.524 | [+0.486; +0.561] | 202/0/18 | Wilcoxon signé | 6.3e-36 | 1.1e-34 |
| qwen2.5:3b (backend) | bleu | 220 | +0.602 | [+0.559; +0.645] | 207/0/13 | Wilcoxon signé | 2.1e-36 | 4.8e-35 |
| qwen2.5:3b (backend) | hallucination_rule | 247 | +0.004 | [-0.028; +0.036] | 9/230/8 | McNemar exact | 1 | 1 |
| qwen2.5:3b (backend) | language_consistent | 247 | +0.397 | [+0.336; +0.457] | 98/149/0 | McNemar exact | 6.3e-30 | 8.8e-29 |
| qwen2.5:3b (backend) | judge_correctness | 64 | +0.094 | [+0.008; +0.180] | 10/52/2 | Wilcoxon signé | 0.099 | 0.56 |
| qwen2.5:3b (backend) | judge_faithfulness | 64 | +0.102 | [+0.000; +0.195] | 23/29/12 | Wilcoxon signé | 0.069 | 0.48 |
| qwen2.5:3b (backend) | judge_relevance | 64 | +0.055 | [-0.031; +0.133] | 6/56/2 | Wilcoxon signé | 0.38 | 1 |
| qwen2.5:3b (backend) | judge_hallucination | 64 | -0.062 | [-0.141; +0.016] | 2/56/6 | McNemar exact | 0.29 | 1 |
| qwen2.5:3b (backend) | bertscore_f1 | 220 | +0.221 | [+0.205; +0.235] | 208/0/12 | Wilcoxon signé | 2.4e-36 | 5.1e-35 |

Test de Friedman (3 modèles) : behavior_correct p=1.8e-15, token_f1 p=5.6e-49, chrf p=8.4e-59

## 6. Par langue

| Groupe | n | Modèle | Comportement | chrF | F1 tokens | Halluc. (règles) | Exactitude (juge) | Latence moy. (s) |
|---|---|---|---|---|---|---|---|---|
| ar_tn | 57 | Qwen3-4B fine-tuné | 0.825 [0.719; 0.912] | 0.785 [0.703; 0.857] | 0.759 [0.664; 0.842] | 0.018 [0.000; 0.053] | 1.000 [1.000; 1.000] | 14.5 |
| ar_tn | 57 | Qwen3-4B original | 0.632 [0.509; 0.754] | 0.318 [0.290; 0.344] | 0.269 [0.243; 0.296] | 0.053 [0.000; 0.123] | 0.688 [0.438; 0.875] | 16.0 |
| ar_tn | 57 | qwen2.5:3b (backend) | 0.632 [0.509; 0.754] | 0.214 [0.188; 0.245] | 0.191 [0.159; 0.224] | 0.035 [0.000; 0.088] | 0.781 [0.562; 0.969] | 4.9 |
| arabizi | 57 | Qwen3-4B fine-tuné | 0.789 [0.684; 0.895] | 0.804 [0.743; 0.864] | 0.765 [0.687; 0.841] | 0.018 [0.000; 0.053] | 1.000 [1.000; 1.000] | 16.1 |
| arabizi | 57 | Qwen3-4B original | 0.614 [0.491; 0.737] | 0.433 [0.407; 0.458] | 0.333 [0.301; 0.365] | 0.000 [0.000; 0.000] | 0.933 [0.800; 1.000] | 16.3 |
| arabizi | 57 | qwen2.5:3b (backend) | 0.596 [0.474; 0.719] | 0.400 [0.368; 0.434] | 0.331 [0.295; 0.367] | 0.035 [0.000; 0.088] | 0.867 [0.700; 1.000] | 5.1 |
| fr | 76 | Qwen3-4B fine-tuné | 0.829 [0.737; 0.908] | 0.888 [0.837; 0.933] | 0.869 [0.803; 0.927] | 0.026 [0.000; 0.066] | 0.950 [0.850; 1.000] | 14.7 |
| fr | 76 | Qwen3-4B original | 0.618 [0.513; 0.724] | 0.511 [0.486; 0.533] | 0.475 [0.440; 0.510] | 0.053 [0.013; 0.105] | 0.825 [0.650; 0.975] | 16.0 |
| fr | 76 | qwen2.5:3b (backend) | 0.500 [0.395; 0.606] | 0.451 [0.429; 0.475] | 0.429 [0.402; 0.458] | 0.039 [0.000; 0.079] | 0.925 [0.800; 1.000] | 4.9 |
| mixed | 57 | Qwen3-4B fine-tuné | 0.877 [0.789; 0.947] | 0.838 [0.775; 0.891] | 0.812 [0.733; 0.882] | 0.088 [0.018; 0.175] | 0.923 [0.769; 1.000] | 15.6 |
| mixed | 57 | Qwen3-4B original | 0.702 [0.579; 0.807] | 0.470 [0.448; 0.493] | 0.431 [0.399; 0.463] | 0.018 [0.000; 0.053] | 0.769 [0.538; 1.000] | 14.7 |
| mixed | 57 | qwen2.5:3b (backend) | 0.649 [0.526; 0.772] | 0.429 [0.404; 0.456] | 0.418 [0.389; 0.448] | 0.018 [0.000; 0.053] | 0.923 [0.769; 1.000] | 4.7 |

## 7. Par difficulté

| Groupe | n | Modèle | Comportement | chrF | F1 tokens | Halluc. (règles) | Exactitude (juge) | Latence moy. (s) |
|---|---|---|---|---|---|---|---|---|
| difficile | 131 | Qwen3-4B fine-tuné | 0.824 [0.756; 0.885] | 0.809 [0.760; 0.855] | 0.784 [0.725; 0.841] | 0.038 [0.008; 0.076] | 0.953 [0.884; 1.000] | 15.3 |
| difficile | 131 | Qwen3-4B original | 0.458 [0.366; 0.542] | 0.422 [0.397; 0.446] | 0.392 [0.361; 0.424] | 0.031 [0.008; 0.061] | 0.756 [0.628; 0.884] | 14.9 |
| difficile | 131 | qwen2.5:3b (backend) | 0.466 [0.382; 0.550] | 0.367 [0.340; 0.394] | 0.358 [0.330; 0.388] | 0.031 [0.008; 0.061] | 0.814 [0.698; 0.907] | 4.6 |
| facile | 40 | Qwen3-4B fine-tuné | 0.925 [0.825; 1.000] | 0.957 [0.929; 0.981] | 0.955 [0.921; 0.983] | 0.000 [0.000; 0.000] | 1.000 [1.000; 1.000] | 15.7 |
| facile | 40 | Qwen3-4B original | 0.975 [0.925; 1.000] | 0.481 [0.453; 0.507] | 0.405 [0.373; 0.436] | 0.000 [0.000; 0.000] | 0.875 [0.625; 1.000] | 16.5 |
| facile | 40 | qwen2.5:3b (backend) | 0.900 [0.800; 0.975] | 0.407 [0.363; 0.450] | 0.370 [0.328; 0.414] | 0.050 [0.000; 0.125] | 1.000 [1.000; 1.000] | 4.8 |
| moyenne | 76 | Qwen3-4B fine-tuné | 0.789 [0.697; 0.882] | 0.789 [0.729; 0.845] | 0.744 [0.669; 0.812] | 0.053 [0.013; 0.105] | 1.000 [1.000; 1.000] | 14.7 |
| moyenne | 76 | Qwen3-4B original | 0.776 [0.671; 0.868] | 0.422 [0.397; 0.446] | 0.341 [0.311; 0.370] | 0.053 [0.013; 0.105] | 0.923 [0.769; 1.000] | 17.0 |
| moyenne | 76 | qwen2.5:3b (backend) | 0.632 [0.526; 0.737] | 0.365 [0.332; 0.397] | 0.305 [0.268; 0.341] | 0.026 [0.000; 0.066] | 1.000 [1.000; 1.000] | 5.6 |

## 8. Par type de question

| Groupe | n | Modèle | Comportement | chrF | F1 tokens | Halluc. (règles) | Exactitude (juge) | Latence moy. (s) |
|---|---|---|---|---|---|---|---|---|
| clarification | 22 | Qwen3-4B fine-tuné | 0.318 [0.136; 0.501] | 0.403 [0.376; 0.431] | 0.274 [0.228; 0.320] | 0.182 [0.045; 0.364] | 1.000 [1.000; 1.000] | 8.2 |
| clarification | 22 | Qwen3-4B original | 0.273 [0.091; 0.455] | 0.326 [0.304; 0.347] | 0.216 [0.196; 0.238] | 0.045 [0.000; 0.136] | 0.923 [0.769; 1.000] | 14.5 |
| clarification | 22 | qwen2.5:3b (backend) | 0.000 [0.000; 0.000] | 0.284 [0.236; 0.327] | 0.187 [0.149; 0.224] | 0.045 [0.000; 0.136] | 1.000 [1.000; 1.000] | 5.5 |
| complexe_comparaison | 14 | Qwen3-4B fine-tuné | 1.000 [1.000; 1.000] | 0.882 [0.853; 0.916] | 0.845 [0.803; 0.891] | 0.000 [0.000; 0.000] | – | 21.5 |
| complexe_comparaison | 14 | Qwen3-4B original | 1.000 [1.000; 1.000] | 0.481 [0.412; 0.545] | 0.393 [0.325; 0.453] | 0.143 [0.000; 0.357] | – | 23.0 |
| complexe_comparaison | 14 | qwen2.5:3b (backend) | 0.786 [0.571; 1.000] | 0.370 [0.316; 0.423] | 0.282 [0.227; 0.335] | 0.000 [0.000; 0.000] | – | 6.2 |
| conversationnelle | 40 | Qwen3-4B fine-tuné | 1.000 [1.000; 1.000] | 0.959 [0.946; 0.971] | 0.972 [0.964; 0.981] | 0.000 [0.000; 0.000] | 1.000 [1.000; 1.000] | 14.5 |
| conversationnelle | 40 | Qwen3-4B original | 0.975 [0.925; 1.000] | 0.471 [0.430; 0.512] | 0.491 [0.438; 0.542] | 0.050 [0.000; 0.125] | 0.667 [0.333; 1.000] | 11.9 |
| conversationnelle | 40 | qwen2.5:3b (backend) | 0.825 [0.700; 0.925] | 0.412 [0.367; 0.458] | 0.421 [0.375; 0.466] | 0.050 [0.000; 0.125] | 1.000 [1.000; 1.000] | 4.1 |
| factuelle | 80 | Qwen3-4B fine-tuné | 0.950 [0.900; 0.988] | 0.962 [0.944; 0.978] | 0.961 [0.940; 0.979] | 0.000 [0.000; 0.000] | 1.000 [1.000; 1.000] | 15.8 |
| factuelle | 80 | Qwen3-4B original | 0.975 [0.938; 1.000] | 0.468 [0.448; 0.487] | 0.398 [0.374; 0.422] | 0.013 [0.000; 0.037] | 0.875 [0.625; 1.000] | 16.4 |
| factuelle | 80 | qwen2.5:3b (backend) | 0.912 [0.838; 0.975] | 0.408 [0.373; 0.439] | 0.374 [0.339; 0.408] | 0.037 [0.000; 0.087] | 1.000 [1.000; 1.000] | 5.1 |
| hors_sujet | 8 | Qwen3-4B fine-tuné | 0.625 [0.250; 0.875] | 0.708 [0.446; 0.902] | 0.657 [0.346; 0.888] | 0.125 [0.000; 0.375] | 1.000 [1.000; 1.000] | 9.6 |
| hors_sujet | 8 | Qwen3-4B original | 0.000 [0.000; 0.000] | 0.400 [0.358; 0.435] | 0.302 [0.229; 0.357] | 0.000 [0.000; 0.000] | 1.000 [1.000; 1.000] | 11.4 |
| hors_sujet | 8 | qwen2.5:3b (backend) | 0.000 [0.000; 0.000] | 0.317 [0.189; 0.414] | 0.265 [0.154; 0.360] | 0.000 [0.000; 0.000] | 1.000 [1.000; 1.000] | 4.7 |
| ouverte | 27 | Qwen3-4B fine-tuné | 0.667 [0.481; 0.815] | – | – | 0.037 [0.000; 0.111] | 0.933 [0.800; 1.000] | 16.7 |
| ouverte | 27 | Qwen3-4B original | 0.519 [0.333; 0.704] | – | – | 0.037 [0.000; 0.111] | 0.633 [0.400; 0.867] | 21.4 |
| ouverte | 27 | qwen2.5:3b (backend) | 0.593 [0.407; 0.778] | – | – | 0.037 [0.000; 0.111] | 0.700 [0.467; 0.900] | 5.5 |
| sans_reponse | 56 | Qwen3-4B fine-tuné | 0.804 [0.696; 0.911] | 0.716 [0.643; 0.785] | 0.667 [0.580; 0.752] | 0.054 [0.000; 0.125] | 0.929 [0.786; 1.000] | 16.1 |
| sans_reponse | 56 | Qwen3-4B original | 0.125 [0.054; 0.214] | 0.390 [0.356; 0.423] | 0.335 [0.299; 0.367] | 0.018 [0.000; 0.054] | 0.786 [0.571; 1.000] | 14.3 |
| sans_reponse | 56 | qwen2.5:3b (backend) | 0.214 [0.107; 0.339] | 0.341 [0.311; 0.372] | 0.327 [0.293; 0.361] | 0.018 [0.000; 0.054] | 0.750 [0.571; 0.929] | 4.4 |

## 9. Performance

| Modèle | Latence moy. | médiane | P95 | TTFT médian (hors chargement) | tokens/s | Taille modèle | dans la VRAM | VRAM GPU max | Erreurs |
|---|---|---|---|---|---|---|---|---|---|
| Qwen3-4B fine-tuné | 15.2 s | 15.1 s | 22.8 s | 2.56 s | 15.6 | 3371 Mo | 2230 Mo | 2482.0 Mo | 0 (0.0 %) |
| Qwen3-4B original | 15.8 s | 15.1 s | 24.7 s | 2.54 s | 16.0 | 3371 Mo | 2230 Mo | 2482.0 Mo | 0 (0.0 %) |
| qwen2.5:3b (backend) | 4.9 s | 4.5 s | 7.1 s | 2.33 s | 68.1 | 2063 Mo | 2063 Mo | 2322.0 Mo | 0 (0.0 %) |

## 10. Perplexité / NLL / Cross-entropy

non calculé dans ce benchmark : Ollama ne renvoie pas les log-probabilités des tokens de référence (teacher forcing). À mesurer avec le notebook 05 (GPU) pour la base et le fine-tuné.
Valeur existante (non comparative) : smartcampus-derja-qwen3-4b (NF4, PyTorch), validation v2.2 : loss (NLL/token = cross-entropy) 0.2194, perplexité 1.245. pas de valeur équivalente mesurée pour la base ni pour qwen2.5:3b ; tokenizers Qwen3 et Qwen2.5 différents : comparaison directe à éviter.

## 11. Graphiques

![01_metriques_globales](figures/01_metriques_globales.png)
![02_par_langue](figures/02_par_langue.png)
![03_par_difficulte](figures/03_par_difficulte.png)
![04_hallucinations](figures/04_hallucinations.png)
![05_qualite_vitesse](figures/05_qualite_vitesse.png)
![06_latences](figures/06_latences.png)

## 12. Limites

- **Échantillon réduit** : 247 questions (sous-échantillon stratifié des 659 du benchmark complet, `benchmark_subset.json`), choisi pour tenir en 2-3 h. Les intervalles de confiance sont environ 1.6 fois plus larges qu'avec 659 questions : une différence de quelques points peut ne pas être détectable. Ces résultats ne sont **pas** équivalents statistiquement au benchmark complet.
- **Sur-représentation volontaire** des cas difficiles (sans réponse, clarification, hors sujet, questions ouvertes) par rapport à l'usage réel : les moyennes globales ne sont pas pondérées par la fréquence réelle des questions ; lire aussi les résultats par type et par difficulté.
- Par langue : ~57 questions (FR : 76 avec les questions ouvertes) ; par type rare (hors sujet : 8, comparaison : 14) : effectifs trop faibles pour conclure, tendances seulement.
- Juge LLM sur un sous-ensemble (64 questions × 3 modèles) : métriques du juge (Faithfulness, Relevance, hallucinations jugées) plus incertaines que les métriques automatiques.
- Génération modèle par modèle (un seul chargement chacun) ; mêmes options pour tous (num_ctx 4096, 320 tokens max) afin que les réponses déjà obtenues restent strictement comparables.
- Les références sont des réponses du dataset (style SmartCampus) : BLEU/ROUGE/chrF/F1 favorisent mécaniquement le modèle entraîné sur ce style ; c'est pourquoi le comportement, les hallucinations et le juge sont rapportés à part.
- Exact Match est quasi nul pour toute génération libre : il est rapporté pour exhaustivité, pas comme critère.
- Le classifieur de comportement est à règles (validé sur les références) ; le juge LLM (`qwen3:4b`, révision 2507, hors compétition mais de la même famille Qwen) est petit et peut se tromper, surtout en derja : ses scores sont indicatifs, sa calibration sur les références est rapportée.
- Validation v2.2 : non apprise, mais utilisée pour la loss d'évaluation pendant l'entraînement (résultats par jeu disponibles dans evaluation_results.csv, colonne `set`).
- Modèles GGUF Q4_K_M : le fine-tuné a été fusionné puis requantifié ; la base officielle est quantifiée par Qwen. Les résultats valent pour ce déploiement local, pas pour les poids en pleine précision.
- Questions ouvertes en français uniquement (SA-32 et sondes d'orientation).
- Revue humaine native recommandée sur un échantillon (colonne `output` du CSV).
