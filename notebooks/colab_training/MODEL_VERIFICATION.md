# Vérification des modèles Hugging Face (2026-11-25)

Méthode : API publique du Hub (`/api/models/...`), lecture de `adapter_config.json`, `README.md`,
`chat_template.jinja`, `config.json` et `tokenizer_config.json`. **Aucun fichier de poids n'a été téléchargé.**
Le contenu de `training_args.bin` n'a pas été lu : c'est un fichier pickle, et le charger permettrait d'exécuter du code arbitraire.
Les licences proviennent du champ `license` des fiches. Les estimations de VRAM sont calculées par `smartcampus_ft/gpu.py` : ce ne sont pas des mesures.

## `Artess99/derja-qwen3-8b-derja-v2`

| Point | Constat |
|---|---|
| Existence / accès | Dépôt **public**, non restreint (`gated: False`), révision `85a4e31a2702a21435f5850b20db6a7a85952608`. 2 commits, le 2026-10-23. 31 téléchargements. |
| Type | **Adaptateur LoRA** (PEFT 0.21.2) : r = 16, α = 32, dropout 0,05, sur q/k/v/o/gate/up/down_proj. Pas de DoRA, pas de `modules_to_save`. |
| Modèle de base | `Qwen/Qwen3-8B` (déclaré dans `adapter_config.json` et dans la fiche) |
| Fichiers | `adapter_model.safetensors` (87,4 Mo), `adapter_config.json`, `tokenizer.json` (11,4 Mo), `tokenizer_config.json`, `chat_template.jinja`, `README.md`, `training_args.bin` |
| Licence de l'adaptateur | **Non déclarée.** La fiche contient « License: [More Information Needed] ». Faute de licence, aucun droit de réutilisation ou de redistribution n'est accordé par défaut. |
| Licence de la base | Apache-2.0 |
| Documentation | Fiche générée automatiquement et vide : données, procédure, évaluation et auteur ne sont pas renseignés. Aucun lien avec ESPRIT n'est vérifiable. |
| Template de chat | **Identique** à celui de `Qwen/Qwen3-8B` (même empreinte MD5) : compatible avec le pipeline. |
| Compatibilité | Transformers (Qwen3ForCausalLM), PEFT (`PeftModel.from_pretrained`), QLoRA 4-bit NF4 : oui en théorie. Non testé ici avec les vrais poids. |
| T4 16 Go | Estimation pour la base en 4-bit + LoRA r = 16 : ~9,7 Go à 1 024 tokens, ~11,8 Go à 2 048 tokens. Faisable d'après l'estimation, à confirmer par le notebook 03 (contrôle de la VRAM + forward FP16). |

**Conclusion :** utilisable techniquement, **juridiquement incertain**. À réserver à l'expérimentation interne tant que l'auteur n'a pas précisé de licence.
Le dépôt `ESPRIT-Derja-Qwen3-8B-v2` reste **introuvable** sur le Hub public.

## Alternatives vérifiées (métadonnées)

| Modèle | Licence | Accès | Points forts | Limites |
|---|---|---|---|---|
| **`Qwen/Qwen3-8B`** ⭐ | Apache-2.0 | public | Même architecture et même tokenizer que l'adaptateur Derja. Multilingue. Support Qwen3 dans llama.cpp. QLoRA ~9,7 Go (estimation). | La fiche ne documente pas le tunisien ni l'Arabizi. Pas de BF16 sur T4, d'où un risque de débordement FP16 (contrôlé par le notebook 03). |
| `Qwen/Qwen3-4B` | Apache-2.0 | public | Entraînement plus rapide (~5,9 Go estimés à 1 024 tokens). Le GGUF Q4_K_M (~2,5 Go) tourne sur le PC local. | Qualité probablement inférieure au 8B, surtout en dialecte. |
| `CohereLabs/aya-expanse-8b` | **CC-BY-NC-4.0** (non commercial) | accès conditionnel (acceptation des conditions) | Arabe et français listés dans la fiche. | Usage commercial interdit. Vocabulaire et architecture différents de Qwen (VRAM et export non vérifiés ici). |

Écartés :

- `google/gemma-3-*` : licence Gemma avec restrictions, accès manuel. De plus, Gemma est connu pour mal supporter le FP16, ce qui pose problème sur T4.
- `silma-ai/SILMA-9B-Instruct` : licence Gemma, 9B, plus lourd.
- Modèles communautaires « tunisian » du Hub : licence et évaluation non documentées.

## Recommandation

1. **Entraînement principal :** `Qwen/Qwen3-8B` avec un **nouvel adaptateur** (`ADAPTER_STRATEGY = "fresh"`). Licence claire et pipeline identique.
2. **Expérimentation facultative :** comparer avec `Artess99/derja-qwen3-8b-derja-v2` (`"continue"`) dans un run séparé. Ne pas diffuser le résultat sans l'accord de l'auteur.
3. **Usage local (PC 8 Go / 4 Go VRAM) :** relancer le même pipeline sur `Qwen/Qwen3-4B`.

Revérification : cellules « Recherche de l'identifiant exact » et « Choix du modèle » du notebook 03 (appels réels à l'API).
