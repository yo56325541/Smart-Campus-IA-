# Compatibilité Qwen3-8B / QLoRA / Colab T4 16 Go

Vérifié sur le Hub le 2026-11-26 (métadonnées uniquement : `reports/qwen3_8b_hub_snapshot.json`).

| Point | Constat |
|---|---|
| Dépôt | `Qwen/Qwen3-8B` révision `b968826d9c46` |
| Accès | public, gated=False |
| Licence | apache-2.0 |
| Architecture | Qwen3ForCausalLM (qwen3), 36 couches, 32 têtes / 8 KV (GQA), vocab 151936 |
| Poids | 15.26 Go en bfloat16 (5 shards safetensors) |
| Version minimale de transformers | 4.51.0 |
| Tokenizer | Qwen2Tokenizer, eos <|im_end|>, pad <|endoftext|> |
| Chat template | présent, `enable_thinking` géré : True |
| Embeddings liés | False |

## Estimation mémoire (calcul, pas mesure)

| Séquence | Poids 4-bit | Embeddings fp16 | LoRA+optim | Logits | Total estimé (Go) |
|---|---|---|---|---|---|
| 512 | 3.33 | 2.32 | 0.41 | 0.72 | 8.61 |
| 1024 | 3.33 | 2.32 | 0.41 | 1.45 | 9.69 |
| 2048 | 3.33 | 2.32 | 0.41 | 2.9 | 11.83 |

Paramètres LoRA entraînables (r=16, 7 projections) : 43.65 M. Longueur maximale estimée pour 14,5 Go libres : 2048 ; plafond retenu : 1 024.

## Compatibilité logicielle

| Composant | État |
|---|---|
| Transformers | Qwen3ForCausalLM depuis 4.51 ; code compatible 4.56+ et 5.x (argument `dtype`, `eval_strategy`) ; testé localement avec 5.20.1 (petit modèle, CPU) |
| PEFT | LoRA sur q/k/v/o/gate/up/down_proj, `prepare_model_for_kbit_training` ; testé avec 0.21.2 |
| BitsAndBytes | NF4 + double quantification + compute FP16, `paged_adamw_8bit` : nécessite CUDA → **non testable sur le PC**, vérifié par le notebook 01 (vraie couche 4-bit) puis 03 |
| TRL | installé mais non utilisé : `transformers.Trainer` + masquage explicite (indépendant des changements d'API TRL) |
| QLoRA | oui : base 4-bit gelée, adaptateur LoRA fp32 entraînable (`ADAPTER_STRATEGY = "fresh"`) |

## Contraintes T4

- Compute capability 7.5 : **pas de BF16** ; le modèle a été entraîné en BF16 → risque de débordement FP16. Le notebook 03 et le notebook 04 font un forward réel sur des exemples du dataset et **s'arrêtent** si la loss n'est pas finie (jamais de FP16 forcé). Pendant l'entraînement, un garde-fou NaN arrête le run.
- Alternative si l'échec FP16 se confirme : `Qwen/Qwen3-4B` (même famille, Apache-2.0) ou un GPU BF16 (L4/A100) — **à choisir manuellement**, jamais appliqué automatiquement.
- Mémoire : contrôle de la VRAM **libre** avant chaque chargement (notebooks 03 et 04).
- Durée : inconnue tant que le smoke test n'a pas mesuré les secondes par étape.

**Ce document ne prouve pas que le 8B s'entraîne sur T4** : seuls les notebooks 03 et 04 (smoke test) exécutés sur Colab peuvent l'établir.
