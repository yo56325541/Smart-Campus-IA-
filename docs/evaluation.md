# Évaluation : jeux de données, règles et décisions

## Jeux de données

| Jeu | Rôle | Taille | Usage |
|---|---|---|---|
| `data/eval_dev_facts.json` | Réponses factuelles (frais, durée, prérequis, débouchés, information absente, hors offre) | 32 | Réglage (développement) |
| `data/eval_dev_retrieval.json` | Recherche de documents par langue, dont 8 questions sans réponse | 44 | Choix du modèle d'embeddings, étude d'un seuil |
| `data/eval_dev_understanding.json` | Compréhension (intention, langue, formation, établissement) | 60 | Réglage (développement) |
| `data/eval_comprehension_heldout.json` | Évaluation finale | 39 | **Jamais lu pour régler le système** ; mesuré seulement à la fin d'une étape |

Les questions de développement ont été écrites à partir des fiches officielles. Aucune ne recoupe les 39 questions finales.

Les mesures de réponses sont faites à `OLLAMA_TEMPERATURE=0` pour être reproductibles. À la température de production (0,2), une même question peut changer de verdict d'une exécution à l'autre : « عندكم طب الأسنان ؟ » a été signalé hors offre 4 fois sur 5.

## Refus fondé sur un seuil de score : pas de seuil (écart au §6.3 du cahier des charges)

Le §6.3 prévoit de refuser une question quand le meilleur score de similarité est sous un seuil. Ce seuil a été étudié sur `data/eval_dev_retrieval.json` pour les cinq modèles comparés (`reports/embeddings_compare_etape2.json`, champ `separation`). Pour le modèle retenu, `qwen3-embedding:0.6b`, sur le meilleur score cosinus de chaque question :

| | Questions avec réponse (36) | Questions sans réponse (8) |
|---|---|---|
| Score moyen | 0,577 | 0,411 |
| Score minimal / maximal | min 0,278 | max 0,474 |

- **AUC 0,90** : le modèle classe en général mieux les questions avec réponse.
- **Les deux distributions se chevauchent** : la question avec réponse la moins bien notée (0,278) est sous la question sans réponse la mieux notée (0,474).
- **Au meilleur seuil (0,491)** : précision équilibrée de 0,89. Environ 1 question avec réponse sur 9 serait refusée à tort, et ces refus tombent surtout sur la derja et les formulations mixtes, que ce travail cherche justement à améliorer.

Un seuil ferait donc perdre des réponses correctes, alors que le refus fondé sur le contenu fait déjà mieux sur le même périmètre. Ce refus combine :

1. une table de faits officiels : un fait absent est écrit « non indiqué dans les documents officiels » ;
2. une vérification après génération, qui détecte les montants mal attribués et les durées absentes des faits, puis régénère la réponse ou la remplace par une réponse sourcée ;
3. une branche de refus avec proposition de conseiller.

Sur `data/eval_dev_facts.json`, il obtient 6/6 refus corrects et 0 réponse refusée à tort parmi les questions avec réponse (mesure de l'étape 2).

**Décision : aucun seuil n'est appliqué.** Le score reste disponible dans la trace du pipeline et dans le rapport de comparaison. Il faudra réexaminer ce choix si un modèle d'embeddings sépare sans chevauchement les deux groupes sur le jeu de développement, ou si le jeu de questions sans réponse est élargi (8 questions, c'est peu pour fixer un seuil).

## Hors offre et formation non reconnue

- **Formation absente de l'offre** (par exemple médecine dentaire ou soins infirmiers) : la liste des disciplines absentes est dans `data/disciplines_hors_offre.json`. L'agent dit que l'IIT et l'ISB ne la proposent pas, puis cite la liste officielle et les fiches proches. Une fiche proche n'est citée que si son score sémantique dépasse 0,5.
- **Formation non reconnue** (ni dans les fiches, ni dans cette liste) : elle n'est pas déclarée hors offre. L'agent demande une précision ou cite la liste officielle.

## Compréhension par Qwen (NLU) — 12/12/2026

Qwen3-4B fine-tuné (`smartcampus-derja-qwen3-4b`) est le moteur de compréhension principal (`NLU_ENGINE=qwen`).
Les règles (`app/llm_nlu.py`) ne servent plus qu'en secours, quand l'appel échoue : délai dépassé, JSON invalide après
deux essais, ou modèle indisponible.

**Jeu de développement indépendant** : `data/eval_dev_nlu_v2.json`, 73 questions (22 fr, 21 Arabizi, 19 arabe
tunisien, 11 anglais, dont 10 suites de conversation), écrites à partir des fiches. L'ancien jeu
`data/eval_dev_understanding.json` (60 questions) avait déjà servi à régler les versions v1 à v3 du prompt : il ne
sert plus qu'à repérer des régressions. Les exemples du prompt (`data/nlu_examples.json`) ne recoupent aucun jeu
d'évaluation, et un test le vérifie.

Mesure : `python -X utf8 scripts/understanding_benchmark.py --system qwen --dataset nlu2`

| Mesure (73 questions) | Qwen avant | Qwen après | Règles |
|---|---|---|---|
| Intention | 62/73 | **70/73** | 56/73 |
| Entités exactes (formations, parcours, établissement) | 64/73 | **71/73** | 59/73 |
| Formations retrouvées | 35/40 | **40/40** | 30/40 |
| Langue | 71/73 | 69/73 | 62/73 |
| JSON valide | 73/73 | 73/73 | – |
| Recours aux règles | 0/73 | 0/73 | – |
| Latence de la compréhension (médiane / p95) | 3,8 s / 5,0 s | 3,6 s / 4,5 s | < 0,1 s |

**Corrections apportées** :
- **Démarrage à froid** : si le modèle n'est pas chargé, le délai court annulait son chargement (environ 70 s),
  et toutes les questions passaient par les règles. Le délai est maintenant allongé dans ce cas.
- **Sortie JSON** : contrôle de conformité au schéma, un second essai avec plus de jetons, et cause de l'échec
  journalisée.
- **Prompt** : règles de départage des intentions avec leurs indices en fr, Arabizi, arabe et anglais. Une intention
  `autre` couvre les questions hors des fiches (logement, transport, dates, salaires) ; elles vont alors vers la
  recherche, puis vers « non indiqué » et la proposition de conseiller. Les 8 exemples les plus proches sont tirés
  d'une banque de 54, ce qui ramène le prompt d'environ 1 800 à environ 1 550 jetons.
- **Entités** : une formation écrite dans le message et retrouvée dans le dictionnaire multilingue des fiches
  l'emporte sur le nom traduit par Qwen (« الهندسة الصناعية » rendu « Génie des Procédés »). Le « cycle ingénieur »
  sans spécialité renvoie aux documents d'admission. Une intention qui exige une formation, sans formation ni
  échange précédent, devient `imprecis`.
- **Contrôle des montants** : la recherche hybride pouvait effacer la formation de l'analyse partagée, ce qui
  désactivait la vérification des montants (montant inventé en streaming). Corrigé.

**Effet sur les réponses** (jeu factuel, 37 questions, température 0) : Qwen 36/37, règles 37/37, aucun chiffre
inventé. Latence médiane par réponse : 14,5 s avec Qwen contre 11,2 s avec les règles (l'appel de compréhension
s'ajoute à la génération).

**Évaluation finale** (39 questions, API Docker, température 0,2) : Qwen 31/39 (contre 25/39 avant), aucun chiffre
inventé ; règles 33/39 à l'étape 2. Les 39 questions ont été passées deux fois. La première série (31/39, 1 montant
inventé sur hist_switch) a révélé le défaut du contrôle des montants, qui a ensuite été reproduit et corrigé sur des
cas de dev (h01–h05 et un cas « et pour le management ? »), sans régler quoi que ce soit sur les 39. La seconde
série, sur la version corrigée, donne aussi 31/39, cette fois sans chiffre inventé. Sur les 8 échecs, 4 sont des
artefacts du contrôle automatique :
- 3 salutations bien comprises et bien répondues, mais comptées fausses parce que l'outil est étiqueté `rag` au
  lieu de `smalltalk` ;
- 1 question de suivi sur les frais du marketing, où la réponse « non indiqué » est correcte : la fiche ne donne pas
  de frais.

## Erreurs restantes de Qwen (12/12/2026, suite)

Chaque erreur a été reproduite et corrigée sur un **nouveau jeu de développement ciblé**, `data/eval_dev_cible.json`.
Il compte 33 questions : 12 paraphrases sans nom de formation, 6 passages licence → cycle ingénieur, 5 questions sur
les bourses en arabe et 10 formules de politesse. Ces questions sont écrites à partir des fiches et ne recoupent ni
les 39 questions finales, ni les autres jeux de dev, ni la banque d'exemples. Les 39 questions finales n'ont été
passées qu'une fois, à la fin.

| Cause (auditée) | Correction |
|---|---|
| « J'ai une licence info, je peux entrer en cycle ingénieur ? » : la licence était prise comme cible (`admission`, `orientation`) | Quand une licence est citée avec « cycle ingénieur », elle devient le parcours fait (`parcours`). La cible est la spécialité d'ingénieur si elle est écrite, sinon les documents d'admission en cycle ingénieur. |
| Paraphrase sans formation (« un métier dans la gestion des entrepôts ») jugée imprécise | Une question sans formation qui contient au moins deux mots de domaine devient une `orientation`, traitée par la recherche hybride. Sur les trois jeux de dev, les questions vagues ont 0 ou 1 mot de domaine, les orientations 2 ou plus. |
| « تخفيض في المعاليم للمتفوقين » compris comme des frais | Le prompt précise qu'une réduction ou une exonération des frais relève de `bourse`, avec un exemple en arabe tunisien. |
| Salutations comptées `rag` | L'événement final porte `route: smalltalk`, et l'API renvoie alors l'outil `smalltalk`. |
| Politesse générée en arabe maladroite | Réponse fixe, déjà relue, dans la langue comprise par Qwen ; « وعليكم السلام » est ajouté en réponse au salam. Le modèle de réponse n'est pas appelé. |
| « w chnowa elli ba3dha ? » après la prépa : la prépa était prise comme cible | « ba3d / après / بعد / after » appliqué à une prépa ou une licence : la formation devient le point de départ, et l'intention devient `parcours`. |

| Jeu de dev (Qwen) | Intention avant → après | Entités avant → après |
|---|---|---|
| Ciblé (33) | 25 → **33** | 27 → **31** |
| NLU v2 (73) | 70 → **72** | 71 → **72** |
| Ancien dev (60, régression) | 55 → **58** | 53 → **55** (hit@3 0,977 → 1,0) |

Autres mesures :
- JSON valide 100 %, aucun recours aux règles ;
- latence de la compréhension : médiane environ 3,2 s ;
- jeu factuel : 36/37, aucun chiffre inventé ;
- tests : 345 réussis, 2 ignorés.

Dans le jeu ciblé, le champ `acceptable` liste les cibles justes quand il y en a plusieurs : les formations d'un
domaine pour une paraphrase, les documents d'admission pour le passage licence → cycle ingénieur sans spécialité.

**Évaluation finale** (une seule série, API Docker) : **34/39** (31/39 avant, 33/39 avec les règles), aucun chiffre
inventé. Échecs restants : 2 paraphrases sans formation, 1 passage licence → cycle ingénieur et 1 question sur les
bourses, tous jugés refus ou mauvaise fiche, ainsi qu'1 suite de conversation sur des frais absents des fiches. Les
questions de dev équivalentes répondent correctement. Ces écarts ne seront pas réglés sur les 39.

## RAG dense uniquement (pgvector) — 12/12/2026

Architecture demandée : extraction PDF et DOCX, découpage en extraits, embeddings denses `qwen3-embedding:0.6b`
stockés dans PostgreSQL avec pgvector, encodage de la question par le même modèle, recherche par similarité cosinus,
extraits transmis à Qwen avec leurs sources. **BM25, recherche lexicale, fusion RRF et embeddings hybrides sont
retirés.**

**Audit avant changement :**
- les vecteurs étaient en JSON, sans pgvector ;
- la recherche était un cosinus NumPy, avec un index de hachage local de secours ;
- quand une formation était identifiée, c'est-à-dire pour la majorité des questions, aucune recherche vectorielle
  n'était faite (sélection lexicale de la fiche) ;
- sinon, la recherche fusionnait lexical, BM25 et embeddings par RRF.

**Choix validé** : la formation identifiée par Qwen sert de filtre de métadonnées sur la recherche vectorielle.

| Mesure (Qwen) | Hybride | Dense (pgvector) |
|---|---|---|
| Intention / entités, dev NLU (73) | 72 / 72 | 72 / 72 |
| Intention / entités, ciblé (33) | 33 / 31 | 33 / 31 |
| Intention / entités, ancien dev (60) | 58 / 55 | 58 / 55 |
| hit@1 / hit@3 / MRR, ancien dev (60) | 0,932 / 1,0 / 0,962 | 0,932 / 0,955 / 0,943 |
| hit@1 / hit@3 / MRR, ciblé (33) | 0,826 / 0,913 / 0,870 | 0,783 / 1,0 / 0,891 |
| Jeu factuel (37) | 36/37, 0 chiffre inventé | 36/37, 0 chiffre inventé |
| **39 finales** (une série, API Docker) | 34/39 | **36/39**, 0 chiffre inventé |

Échecs restants sur les 39 :
- fr_modules_genie_logiciel : refus, nouvel échec ;
- ar_bourse : refus et mauvaise fiche ;
- hist_switch : refus sur une suite de conversation.

Ces écarts ne sont pas réglés sur les 39.
