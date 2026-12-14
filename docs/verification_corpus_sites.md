# Vérification du corpus RAG avec les sites officiels — 12/12/2026

Les 41 documents de `data/corpus_rag_iit_isb.json` ont été comparés à leur page officielle sur iit.tn et isb.tn
(lecture du 12/12/2026). Les menus et les sitemaps des deux sites ont aussi été inventoriés. Le PDF des critères
d'admission a été relu avec l'extracteur du projet (`app/text_extraction.py`).
Ce rapport ne modifie pas le corpus. La comparaison a été faite par lecture automatique des pages : les points
marqués « à confirmer » demandent une relecture humaine ou une confirmation de l'établissement.

## 1. Résumé

| Constat | Nombre |
|---|---|
| Pages sources accessibles (HTTP 200), liées depuis les menus officiels | 41 / 41 |
| Montant du corpus contredit par le site | **0** |
| Documents conformes mais incomplets | 36 |
| Documents à corriger (identité de la formation, attribution ou formulation inexacte) | 5 |
| Formations ou pages utiles du site absentes du corpus | voir § 4 |

**Conclusion** : le corpus provient bien des sites officiels, et aucune valeur chiffrée n'y est fausse. En revanche,
c'est un **résumé de 2 à 3 lignes par formation**. Il manque presque partout la liste des modules, la durée, les
crédits, la langue d'enseignement, la date limite d'inscription et, pour les licences informatique, les frais
affichés sur la fiche. Cela explique les réponses « non précisé » du chatbot, par exemple pour les matières de
Génie Logiciel.

## 2. Documents à corriger

| Document | Problème | Source |
|---|---|---|
| `licence-transport-logistique-isb` | La page liée (`/licence-nationale-en-ingenierie-economique-et-financiere/`) a pour titre « Transport et Logistique », mais elle présente un programme d'économie monétaire, financière et bancaire. « Économie des transports » n'y figure pas. Le sitemap contient une autre URL, `/licence-nationale-en-economie-de-transport-et-de-la-logistique/`, absente du corpus. | Le site est incohérent : demander à l'ISB quelle page est la bonne |
| `mastere-droit-affaires-co-construit-isb` | L'URL dit « business law english » et l'encadré indique « Langue : Anglais », alors que le texte dit que la formation se déroule en français. Le contenu du corpus est exact. | Le site est incohérent sur la langue : à confirmer auprès de l'ISB |
| `mastere-comptabilite-isb` | « Expert-comptable » est cité comme débouché, alors que la page parle seulement de préparation à l'expertise comptable, avec des conditions d'accès. | Formulation du corpus à corriger |
| `mastere-audit-interne-isb` | « Risk Consultant » n'est pas sur la page, qui cite « Conseiller en gestion » et « Consultant interne en gestion ». | Formulation du corpus à corriger |
| `mastere-marketing-digital-fr-isb` | Le corpus dit « 50 % d'intégration de l'IA générative », la page dit « plus de 50 % d'intégration de l'intelligence artificielle ». | Formulation du corpus à corriger |

Écarts mineurs : il s'agit de formulations, pas de valeurs.
- `licence-genie-civil` :
  - Le corpus exige une « Licence Génie Civil ». Le **PDF officiel** le confirme, mais la liste de la page web ne contient pas cette licence.
  - La page affiche des frais de 556 DT par période de 9 mois, absents du corpus.
  - Le site est donc incohérent : le PDF et la page divergent.
- `mastere-marketing-distribution-relation-client-isb` : la page dit « multicanal » et non « omnicanal ». « Responsable e-commerce » n'y figure pas tel quel.
- `mastere-management-marketing-agroalimentaire-isb` : « traçabilité » n'est pas sur la page.
- `master-marketing-digital-anglais-isb` : « Growth Marketer » figure seulement sur la page française.
- `licence-ressources-humaines-isb` : « gestion prévisionnelle des emplois et compétences » n'est pas un module de la page.
- `licence-comptabilite-isb` : le sigle « CES » n'est pas sur la page.
- `licence-droit-des-affaires-isb` et `licence-droit-prive-isb` : la page précise qu'avocat et magistrat demandent des conditions d'accès propres à la profession.
- Totaux « soit 5004 / 5103 / 6003 / 7002 / 5499 / 6984 DT » :
  - ils sont calculés par le corpus (montant × 9) et ne sont affichés sur aucune page ;
  - ils ignorent la majoration de 5 % par an à partir de la 2e année.

## 3. Informations du site absentes du corpus (principales)

**IIT**
- **Frais des licences informatique et des filières d'ingénieur** :
  - les fiches des 4 parcours affichent 667 DT ou 189 € par période de 9 mois, plus le droit d'inscription ;
  - Génie Mécanique : 611 DT ou 234 € ; Génie Civil : 556 DT ou 234 € ;
  - les frais internationaux (€) manquent dans toutes les fiches du corpus.
- Règles de frais, sur la page « procédure et frais » :
  - les frais affichés ne valent que pour la 1re année ;
  - la majoration de 5 % ne s'applique pas à l'Architecture de la 4e à la 6e année ;
  - en cas d'abandon, la totalité des frais reste due ;
  - les étudiants internationaux paient au taux de change du 1er octobre.
- **Modules** : 11 à 13 « principaux modules » par parcours de licence, à ajouter.
- **Langue** : français ou anglais. Architecture : deux cycles (2 ans puis 4 ans) et pièces du dossier.
- **Critères d'admission en cycle ingénieur (PDF)** : la **liste des licences acceptées par filière** est lisible, de
  6 à 20 spécialités par filière, mais absente du corpus. C'est l'information clé des questions « licence → cycle
  ingénieur ».
- **Bourses** : valables pour l'année en cours seulement. Une commission nommée par le Directeur établit la liste.

**ISB**
- **Modules** semestre par semestre (S1 à S6 pour les licences, S1 à S4 pour les masters).
- **Durée et crédits** :
  - licences : 3 ans, 180 crédits ;
  - masters : 2 ans, 120 crédits.
- **Langue** : français ; anglais pour la LBA, le MBA, le MSc Finance et le MSc Digital Marketing.
- **Dates limites** :
  - licences : 15 septembre ;
  - MBA, masters de marketing digital et mastère de droit : 1er octobre ;
  - mastères Comptabilité et Finance d'entreprise : 16 septembre.
- **Admission des masters** : dossier, commission, puis entretien. Pièces : CV, relevés, diplômes.
- **Frais de scolarité** : **publiés nulle part** sur isb.tn (ni sur les pages lues, ni dans le sitemap). Le
  sous-domaine inscription.isb.tn n'a pas été ouvert. « Non indiqué » reste donc la bonne réponse.
- **Bourses, calendrier, logement, équivalences** : introuvables sur isb.tn.

## 4. Pages officielles absentes du corpus

- **IIT** :
  - formations : `/mastere/`, `/formation-continue/` ;
  - admission : `/test/inscription/`, `/test/guide-etudiants-reglement-interieur/` ;
  - autres : contact `/contact-3/`, stage, international, accréditations.
- **ISB** :
  - formation du menu : licence **Gestion (LNG)** `/lng/` ;
  - autres : contact `/contact/`, vie étudiante, centre de carrière `/pcp/`, international ;
  - le sitemap contient aussi des pages de formations hors menu (`/finance-islamique/`, `/transport-et-logistique/`,
    `/digital-marketing/`…) : à confirmer avant de les ajouter (anciennes versions possibles).
- Pages à **ne pas** ingérer : anciennes versions et pages de test des sitemaps (`*-old`, `/__trashed/`,
  `/page-d-exemple/`, `/about-me/`, doublons `/filieres-ingenieur/...` de 2024-2025).

## 5. Incohérences relevées sur les sites (à signaler aux établissements)

- **ISB** :
  - la pré-inscription affiche toujours « 2025-2026 » ;
  - les pages Marketing, Management et Ressources humaines partagent le même bloc de modules au S4 ; sur la page
    Marketing, ce bloc est répété au S5 ;
  - sur la page du mastère agroalimentaire, la liste du S2 est identique à celle du S1 ;
  - les pages des mastères Distribution et Agroalimentaire ont une balise de titre « Licence » ;
  - la page Business Intelligence annonce 51 cours mais en affiche environ 63.
- **IIT** :
  - les pages d'admission sont sous `/test/`, mais elles sont bien publiées et liées depuis le menu ;
  - sur la page Bourses, la formulation du délai de demande est ambiguë ;
  - sur l'accueil, des compteurs affichent une valeur de remplacement non remplie.

## 6. Prochaines étapes possibles (réalisées le 12-13/12/2026 : voir section 7, sauf l'arbitrage de l'ISB)

1. Ré-extraire le texte complet des 41 pages et du PDF (modules, frais affichés, durée, langue, dates), en gardant
   `statut_verification = non_verifie`.
2. Corriger les 5 documents de la section 2, et faire trancher par l'ISB le cas « Transport et Logistique ».
3. Ajouter les pages utiles absentes : `/lng/`, `/mastere/`, contacts, inscription.
4. Garder « non indiqué » pour les frais de l'ISB tant qu'aucune source officielle ne les publie.

## 7. Reconstruction du corpus et réindexation (12-13/12/2026)

### 7.1 Ce qui a été fait

- **Sauvegardes, avant toute modification** :
  - dossier `backups/corpus_avant_reextraction_20261212/` ;
  - contenu : ancien JSON et ancien Markdown, export CSV de `official_documents`, `programme_aliases.json` ;
  - `pg_dump` complet de la base (`smartcampus_avant_reextraction.dump`).
  - Aucune donnée n'a été supprimée.
- **Instantané des sources** : `data/sources_officielles/2026-12-12/`.
  - 40 pages du corpus, 11 pages ajoutées et le texte du PDF des critères d'admission ;
  - modules par semestre (`plans.json`), encadrés ISB (`fields.json`) ;
  - coordonnées bancaires retirées.
- **Corpus v2.0** construit par `scripts/build_corpus_officiel.py` (reproductible) :
  - 44 documents : 41 modifiés et 3 ajoutés (`licence-gestion-isb`, `mastere-industrie-4-0-iit`,
    `contact-et-inscription-iit`) ;
  - tous restent `non_verifie`, avec `extraction_status = site_officiel_2026-12-12` ;
  - aucune information sans source sur la page officielle.
- **Corrections de la section 2** :
  - mastère Comptabilité : débouchés ;
  - mastère Audit interne : « Risk Consultant » retiré ;
  - mastère Marketing digital FR : « plus de 50 % d'IA » ;
  - mastère Droit co-construit : contradiction de langue signalée ;
  - licence Transport et logistique : page incohérente signalée.
  - Corrections mineures : distribution, agroalimentaire, MMD EN, RH, comptabilité, droit ; prérequis GC et GI
    remplacés par la liste du PDF ; doublon « 6 ans » de la fiche Architecture fusionné.
- **Ajouts tirés des pages officielles** :
  - frais IIT par formation (dont GC 556 DT, GM 611 DT, licences informatique 667 DT, mastère Industrie 4.0) ;
  - durées, langues, rentrée et date limite ISB, modules par semestre, métiers, conditions d'admission, contacts ;
  - « Frais de scolarité ISB : non publiés sur isb.tn ».
- **Alias** ajoutés dans `data/programme_aliases.json` : licence Gestion, mastère Industrie 4.0.

### 7.2 Réindexation (pgvector, modèle et méthode inchangés)

- Script : `scripts/reindex_corpus_officiel.py`. Il met à jour ou crée les documents, ne supprime jamais rien, puis
  lance `doc_sync`.
- Modèle d'embedding inchangé : `ollama:qwen3-embedding:0.6b`, 1024 dimensions. Découpage inchangé (700 / 120),
  recherche dense seule (pas d'hybride).
- Chunks : 43 → 157 (156 pour le corpus + 1 extrait de démonstration). Moyenne 576 caractères, maximum 847.
  Index HNSW cosinus recréé.
- Les 2 documents de démonstration n'ont pas été touchés (suppression toujours en attente d'accord).
- Image du backend reconstruite : `/app/data` est copié dans l'image.
- **Retour arrière** :

  ```
  python scripts/reindex_corpus_officiel.py --corpus backups/corpus_avant_reextraction_20261212/corpus_rag_iit_isb.json --unpublish-missing
  ```

  Puis restaurer `programme_aliases.json`. On peut aussi faire un `pg_restore` du dump.

### 7.3 Corrections du backend rendues nécessaires (fiches plus longues)

Avec des fiches 2 à 5 fois plus longues, des tests ont révélé de vraies régressions. Corrections minimales :

1. `rag_pipeline.node_retrieve` :
   - **problème** : une fiche longue remplissait les k extraits candidats, et la 2e formation d'une comparaison (ou
     la prépa) n'était plus retrouvée ;
   - **correction** : chaque document sujet du filtre garde au moins son meilleur extrait, avec la même recherche
     dense filtrée.
2. `rag_pipeline.metadata_filter` :
   - le document général de l'intention n'est un sujet que si la fiche ne contient pas l'information (même règle
     que `nlu.retrieve`) ;
   - les fiches de parcours qui en parlent deviennent sujets (débouchés de la licence informatique).
3. `rag_pipeline.passages_to_docs` :
   - résumé (1er extrait) de la fiche ajouté à ses extraits retrouvés ;
   - un seul résumé de parcours ;
   - documents d'orientation réduits à leurs premières phrases entières pour garder 3 propositions dans le budget.
4. `services_llm._fit_history` : la question enrichie (faits sourcés, consignes) est comptée dans le budget
   num_ctx avant de garder l'historique.
5. Garde-fou calendrier (`llm_nlu.docs_have_calendar`) :
   - **problème** : les fiches ISB publient désormais rentrée et date limite, ce qui désactivait le garde-fou pour
     toutes les questions ;
   - **correction** : il porte sur les documents transmis au modèle ; « 1er octobre » (taux de change) n'est pas
     une date du calendrier.
6. `vector_store.search_documents` : seuil propre à l'encodeur local de secours (hachage, tests). Il vaut 0,1 ;
   la production reste à 0,2.

**Correction retirée car le jeu de dev a baissé.** J'avais d'abord limité tout le contexte à
`RAG_CONTEXT_CHARS = 1100`. Résultats sur le jeu de dev :

| Mesure | Contexte limité | Avant cette limite |
|---|---|---|
| Couverture | 19/32 | 26/32 |
| Rappel du contexte | 0,70 | 0,967 |
| heldout39 | 32/39 | 37/39 |

Je l'ai donc retirée. Mesuré avec Ollama, un prompt avec fiche complète fait 1 312 à 1 526 jetons (environ 3,35
caractères par jeton). Avec les 512 jetons de réponse, il tient dans num_ctx 2048.

### 7.4 Résultats avant / après (configuration identique, Qwen, mêmes jeux)

| Mesure | Avant (ancien corpus) | Après (corpus v2 + corrections) |
|---|---|---|
| Tests `tests/` | 267 ✔ (347 au total) | 265 ✔, 2 ✘ (voir 7.5) |
| Pipeline RAG : hit@1 / hit@3 / MRR | 0,853 / 0,907 / 0,880 | 0,880 / 0,893 / 0,887 |
| Pipeline RAG : hard hit@1 / mauvais 1er doc | 0,806 / 1 | 0,839 / 1 |
| Pipeline RAG : latence moyenne / p95 | 4,43 s / 5,64 s | 4,00 s / 5,07 s |
| Compréhension dev : intention / entités | 58/60 / 55/60 | 58/60 / 55/60 |
| Compréhension dev : hit@1 / hit@3 / MRR | 0,932 / 0,955 / 0,943 | 0,909 / 0,955 / 0,932 |
| Compréhension cible : hit@1 / hit@3 / MRR | 0,783 / 1,0 / 0,891 | 0,870 / 0,957 / 0,913 |
| NLU v2 : intention / entités | 72/73 / 72/73 | 72/73 / 72/73 |
| **Couverture (32 questions de dev, pages officielles)** : recall@1 / recall@3 | 0,812 / 0,844 | **0,938 / 0,938** |
| Couverture : rappel du contexte | 0,233 | **0,967** |
| Couverture : réponses justes | 6/32 | **28/32** |
| Couverture : taux « non précisé » (questions à valeur) | 0,60 | **0,033** |
| Couverture : montants inventés | 0 | 0 |
| Couverture : latence p50 / max | 15,1 s / 28,0 s | 14,7 s / 32,4 s |
| Faits (37, attentes de l'ancien corpus) | 35/37 | 30/37 (*) |
| Faits (37, attentes mises à jour : f05, f10, du2, du4) | — | 32/37 ; 0 montant inventé |
| heldout39 (mesure seule, aucun réglage dessus) | 35/39 (36/39 au run précédent) | 36/39 (37/39 au run précédent) |

(*) Les écarts de l'ancien jeu viennent des 4 cas qui attendaient « non indiqué » : frais GC et GM, durée des
mastères ISB. Ces informations sont maintenant publiées dans le corpus à partir des pages officielles. Le jeu
`data/eval_dev_facts_corpus_v2.json` ne change que ces 4 attentes.

Échecs restants sur les faits (v2) :

- f07 : « registration fee at IIT ». Le droit d'inscription de 800 DT n'est pas repris.
- p02 : prérequis du Génie Informatique. La liste MP/PC/… est dans le contexte, mais la réponse renvoie à « la
  liste ci-dessous ».
- n04, n06 et o03 : refus et hors offre. Ces cas varient d'un run à l'autre : n04 passait au run précédent, n06
  et o03 réussissaient avant.

Différences pipeline et compréhension, cas par cas (dev et cible) :

- d29 (programmation mobile) et d59 (droit à l'ISB) : le bon document passe du rang 1 au rang 2, derrière la fiche
  Business Intelligence et la nouvelle fiche `licence-gestion-isb`.
- t02 (« recruter et gérer le personnel ») : seule la fiche Management est retenue. La fiche RH n'est plus
  transmise.
- d18 : la fiche attendue n'est plus retenue.
- À l'inverse, t01 et t19 (cible) et d22 (dev) passent au rang 1.

### 7.5 Problèmes restants

- ~~2 tests de seuil de prompt~~ : résolus en comptant les jetons réels (section 7.6).
- **6 tests `notebooks/colab_training`** comparent les jeux d'entraînement versionnés à une reconstruction depuis
  `data/corpus_rag_iit_isb.json`. Ils sont construits avec l'ancien corpus. Il faut soit régénérer ces jeux, soit
  fixer ces tests sur la copie du corpus v1 : décision en attente. Aucun entraînement n'a été lancé.
- **Pages officielles incohérentes**, signalées dans les fiches :
  - « Transport et Logistique » (ISB) ;
  - langue du mastère Droit co-construit ;
  - modules en double sur plusieurs pages ISB ;
  - texte de remplacement sur la page du mastère Industrie 4.0 (IIT), exclu du corpus.
- **Frais ISB** non publiés : réponse « non indiqué ».
- **Documents de démonstration** `licence-demo-*` : toujours en base, suppression en attente d'accord.
- Rien n'est commité.

Résultats bruts : `reports/reextraction/` :

- `avant_*` : ancien corpus ;
- `apres_*` : nouveau corpus seul ;
- `apres2_*` : contexte limité, correction retirée ;
- `apres3_*` : fiches complètes ;
- `apres4_*` : avant le comptage des jetons ; `apres5_*`, `apres5b_*` et `apres6_*` : avec le comptage (`apres6` = état final).

### 7.6 Limite du contexte vérifiée avec le tokenizer réel (13/12/2026)

**Mesures avec le tokenizer du modèle** (Ollama, `prompt_eval_count`, 103 textes du corpus et des jeux de dev) :

| Type de texte | Caractères par jeton |
|---|---|
| Graphie arabe (derja) | ≈ 2,0 (minimum 1,6) |
| Questions en écriture latine | 2,5 à 3,6 |
| Fiches du corpus | 2,78 à 4,5 (médiane 3,8) |
| Chiffres | 1 jeton par chiffre |

L'ancienne règle de 2,5 caractères par jeton était trop prudente pour le français. Pour un historique en arabe,
elle n'était pas sûre : elle sous-estimait le nombre de jetons.

**Débordements réels.** Sur 69 prompts compacts du jeu de dev, 3 dépassaient la limite, jusqu'à 1 741 jetons.
Avec les 512 jetons de réponse, cela faisait 2 253 jetons, au-delà de `num_ctx = 2048` : Ollama aurait coupé le
début du prompt, c'est-à-dire les règles. Après correction, le maximum est de 1 447 jetons.

**Correction** (`app/services_llm.py`, `app/config.py`) :

- `OllamaClient.count_prompt_tokens` : nombre exact de jetons du prompt. Il passe par le tokenizer et le gabarit de
  chat du modèle, avec un appel limité à 1 jeton généré.
  - Le prompt reste dans le cache d'Ollama, donc la génération ne le réévalue pas : évaluation du prompt 0,3 s →
    0,07 s.
  - Coût mesuré en A/B sur 10 questions : **+0,53 s en médiane par réponse** (environ 4 %).
- `LLMConnector._fit_compact` impose : jetons du prompt + 512 jetons de réponse + marge ≤ 2048.
  - Le prompt complet est compté : règles, documents, historique, question enrichie.
  - Marge `LLM_COMPACT_CTX_MARGIN = 64` jetons (3 %), donc prompt ≤ 1 472 jetons.
  - Au-delà, dans l'ordre :
    1. échanges les plus anciens de l'historique ;
    2. réponse à corriger raccourcie (régénération) ;
    3. extrait le moins similaire à la question, jamais le résumé de la fiche ;
    4. fin du document le plus long coupée à une fin de phrase ;
    5. dernier document.
  - La régénération après une valeur erronée passe par la même vérification.
- Repli quand Ollama ne compte pas : estimation par type de caractère (arabe / 1,5, chiffres = 1, reste / 2,4).
  C'est une borne haute vérifiée sur les 103 textes mesurés : elle ne sous-estime jamais, au prix d'une
  surestimation médiane de 56 %.
- Le prompt n'a pas été modifié.
- Correction de la première version, constatée à la mesure : couper la fin d'une fiche faisait perdre les métiers
  de la licence BI (cv29). On retire désormais l'extrait le moins similaire à la question.

**Tests**

- Les 2 tests de seuil (`tests/test_llm_nlu.py`) vérifient désormais une limite en jetons, et non en caractères.
  Sans Ollama (tests simulés), ils s'appuient sur la borne haute de repli.
- Nouveau fichier `tests/test_prompt_tokens_ollama.py`, avec 18 tests et le tokenizer réel :
  - 6 questions aux prompts les plus longs (FR, derja, arabizi, EN) : prompt + 512 + 64 ≤ 2048 ;
  - historique long en arabe, arabizi et français, réduit pour tenir ;
  - preuve qu'il dépasserait sans réduction ;
  - régénération ;
  - l'estimation de repli est une borne haute des vrais jetons ;
  - marge raisonnable.
  - Ces tests sont ignorés si Ollama ou le modèle est absent.

**Résultats** (jeu de dev, même configuration ; heldout39 mesuré seulement) :

| Mesure | Avant cette correction (apres4) | Après (apres6) |
|---|---|---|
| Tests `tests/` | 265 ✔, 2 ✘ | **285 ✔** (dont 18 avec le tokenizer réel) |
| Couverture : justes / rappel du contexte / « non précisé » | 28/32 / 0,967 / 0,033 | 27/32 / 0,967 / 0,033 |
| Faits v2 | 32/37 | 34/37, 0 montant inventé |
| heldout39 | 36/39 | 36/39 |
| Prompt compact maximum (jetons réels) | 1 741 (dépassement) | 1 447 |

- L'écart de couverture (28 → 27) est dans la variance mesurée entre runs, qui va de 26 à 28/32. Les cas en
  échec sont les mêmes, et aucun contexte n'est perdu par la réduction.
- Latence p50 des faits : 15,6 → 20,6 s d'un run à l'autre, mais le coût isolé du comptage est de +0,53 s. Le reste
  est de la variance du GPU (le run précédent donnait 19,0 s avant ce changement).

**Toujours en attente**

- 6 tests `notebooks/colab_training` : jeux d'entraînement construits avec l'ancien corpus. Ils ne sont pas
  modifiés et aucun entraînement n'a été lancé.
- Documents de démonstration : non supprimés.
- Rien n'est commité.
