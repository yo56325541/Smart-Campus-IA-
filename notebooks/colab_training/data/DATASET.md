# Fiche du dataset v1 — SmartCampus AI (fine-tuning conversationnel)

> Ce dataset v1 est **conservé**. La version utilisée par défaut est maintenant la v2 (2 656 exemples).
> Voir [`DATASET_V2_GENERATION.md`](DATASET_V2_GENERATION.md) et [`processed_v2/DATASET_REPORT.md`](processed_v2/DATASET_REPORT.md).

Généré par `python notebooks/colab_training/build_dataset.py` (déterministe, graine 42).
Fichiers : `processed/{train,validation,test}.jsonl`, statistiques `processed/dataset_stats.json`,
rapport qualité `processed/quality_report.json`, copie figée des règles backend `processed/backend_prompts.json`.

## Provenance (aucune donnée inventée présentée comme réelle)

| Origine (`origin`) | Contenu | Ce qui est réel | Ce qui est rédigé |
|---|---|---|---|
| `template_corpus` | Questions-réponses ancrées sur les 41 documents de `data/corpus_rag_iit_isb.json` | Réponses : phrases **verbatim** du document, identifiant et URL de la source | Questions : gabarits écrits à la main en 4 variantes linguistiques (`synthetic_question: true`) |
| `backend_rules` | Salutation, clarification des requêtes ambiguës, information absente / formation non proposée | Réponses du moteur de règles de `app/services_llm.py`, extraites à l'identique | Variantes derja / Arabizi / mixtes des questions et formules d'introduction |
| `user_provided` | Vos conversations réelles (optionnel) | Tout | — |

Les 19 questions SA-32 (`data/eval_questions_sa32.json`) sont **réservées à l'évaluation** :
3 questions d'entraînement identiques après normalisation ont été exclues.

**Limites honnêtes :** il n'existait aucune donnée conversationnelle réelle en derja ni en Arabizi dans le projet.
Les questions dans ces langues sont des gabarits ; **faites-les relire par un locuteur natif** et ajoutez de
vraies questions d'utilisateurs dès que possible (format ci-dessous). Le corpus est intégralement
`non_verifie` : les réponses portent donc systématiquement la mention correspondante.

## Statistiques (build actuel)

| Split | Exemples | Groupes | fr | ar_tn | arabizi | mixed |
|---|---|---|---|---|---|---|
| train | 370 | 39 | 91 | 93 | 93 | 93 |
| validation | 39 | 6 | 9 | 10 | 10 | 10 |
| test | 48 | 6 | 12 | 12 | 12 | 12 |

Tâches (train / val / test) : `qa_grounded` 344/28/36, `no_info` 16/8/8, `clarification` 6/3/4, `greeting` 4/0/0.
Écart maximal des proportions linguistiques entre splits : 0,014. Invalides : 0. Doublons : 0. Contradictions : 0.
Longueur (tokenizer Qwen) : p50 ≈ 670 tokens, p95 ≈ 830 en train → `max_seq_len=512` n'en couvre que 3 % ;
le notebook 04 passe automatiquement à 1024 sur T4 (couverture 99,5 %).

## Contrôles appliqués

- **Validation** : rôles, ordre, dernier tour assistant, contenus non vides, gabarits non résolus, balises `<think>`.
- **Normalisation** (clés uniquement, texte d'origine intact) : NFKC, casse, accents, diacritiques arabes, alif/ya/ta marbuta.
- **Doublons** : conversation complète identique après normalisation.
- **Contradictions** : même entrée (contexte + question) avec des réponses différentes → toutes retirées.
- **Anti-fuite** : découpage par **groupe** (un document source = un groupe ; un scénario = un groupe), stratifié par tâche ;
  les documents distracteurs du contexte sont tirés **dans le même split** ; vérifications automatiques
  (`group_overlap`, `prompt_overlap`, `test_doc_in_train_context`) — le build échoue en cas de fuite.
- **Aucun nombre inventé** : test automatique — chaque nombre d'une réponse figure dans le prompt (contexte, question, contacts).

## Format d'un exemple

```json
{"id": "corpus::licence-seier-iit::frais::arabizi", "group_id": "doc::licence-seier-iit", "task": "qa_grounded",
 "intent": "frais", "language": "arabizi", "origin": "template_corpus", "synthetic_question": true,
 "institution": "IIT", "target_doc_ids": ["licence-seier-iit"], "context_doc_ids": ["licence-seier-iit"],
 "messages": [{"role": "system", "content": "Tu es SmartCampus AI ... --- CONTEXTE DOCUMENTAIRE ..."},
              {"role": "user", "content": "9adech el flous mta3 licence ... ?"},
              {"role": "assistant", "content": "7asb el document officiel `[licence-seier-iit]` ..."}]}
```

## Ajouter vos données réelles

Déposez des fichiers `*.jsonl` dans `MyDrive/SmartCampusAI/datasets/raw_user/` (Colab) ou
`notebooks/colab_training/data/raw_user/` (local), une conversation par ligne :

```json
{"messages": [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}], "language": "arabizi", "group_id": "conv-0042"}
{"question": "chnowa el chourout ...", "answer": "...", "context": "Extraits documentaires officiels ...", "language": "mixed"}
```

`language` (fr | ar_tn | arabizi | mixed) est détecté automatiquement s'il manque (heuristique documentée dans
`smartcampus_ft/text_utils.py`). Retirez toute donnée personnelle avant dépôt.
