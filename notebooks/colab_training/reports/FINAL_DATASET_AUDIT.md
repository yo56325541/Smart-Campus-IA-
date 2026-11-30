# Audit final du dataset v2.2 — SmartCampus AI

Chiffres calculés par `tools/readiness_reports.py` depuis `data/processed_v2_2/`. Aucune donnée n'a été modifiée. Les 41 documents du corpus sont tous `non_verifie` : aucune réponse n'est une information officielle vérifiée.

## Verdict dataset

- **Technique : VALIDÉ** (structure, sources, fuites, doublons).
- **Couverture : 7 catégories absentes ou insuffisantes**, **0 catégories à risque élevé d'invention** (§3).
- **Linguistique : aucune relecture par un locuteur natif** (voir LANGUAGE_QUALITY_REPORT.md).
- ⇒ Aucune catégorie à risque élevé, aucun problème grave : **prêt pour le smoke test** ; l'entraînement complet reste conditionné au smoke test réussi et, pour la qualité derja / Arabizi, à la relecture native (fortement recommandée, non bloquante techniquement).

## 1. Fichiers et volumes

| Split | Exemples | Part | Groupes |
|---|---|---|---|
| train | 2379 | 78.2% | 88 |
| validation | 350 | 11.5% | 10 |
| test | 314 | 10.3% | 8 |
| total | 3043 | 100 % | 106 |

`dataset_full.jsonl` : 3043 lignes (= somme des splits). `evaluation.jsonl` : 19 questions SA-32.

| Langue | train | validation | test | total |
|---|---|---|---|---|
| Français | 670 | 96 | 86 | 852 |
| Arabe tunisien (graphie arabe) | 569 | 85 | 76 | 730 |
| Arabizi (derja en lettres latines) | 567 | 84 | 76 | 727 |
| Mélange français / tunisien | 573 | 85 | 76 | 734 |

## 2. Contrôles

| Contrôle | Résultat |
|---|---|
| Identifiants uniques | oui |
| Doublons exacts | 0 |
| Paires très similaires entre splits (Jaccard ≥ 0,9) | 0 |
| Réponses distinctes / réutilisation max. | 968 / ×8 |
| Groupes partagés entre splits | 0 |
| Conversations identiques entre splits | 0 |
| Documents d'éval. présents dans un contexte train | 0 |
| SA-32 dans l'entraînement | 0 |
| source_refs vérifiées (doc, URL, statut) | 3102 références, 0 invalide(s) |
| Nombres absents du prompt | 0 |
| Réponses se disant « vérifiées » | 0 |
| Problèmes graves / moyens / mineurs | 0 / 10 / 25 |
| Conversations multi-tours (2 / 3 tours) | 244 / 55 |
| Variantes avec fautes d'orthographe | 384 |
| Comparaisons / orientation / clarification / info absente / hors sujet | 202 / 30 / 43 / 78 / 32 |
| Tokens (p50 / p95 / max, ≤ 1 024) | 783 / 953 / 1095, 98.9% |

## 3. Matrice de couverture des questions

Détail complet (langues, splits, documents, risques) : `QUESTION_COVERAGE_MATRIX.csv`.

| Catégorie | Exemples | fr/ar_tn/arabizi/mixed | train/val/test | État | Actions nécessaires |
|---|---|---|---|---|---|
| Présentation des formations | 875 | 236/214/212/213 | 702/98/75 | SUFFISANT | — |
| Programme et modules | 30 | 9/7/7/7 | 17/0/13 | INSUFFISANT | enrichir (paraphrases réelles d'étudiants) après relecture native |
| Conditions d'admission | 332 | 95/78/78/81 | 269/21/42 | SUFFISANT | — |
| Frais de formation | 156 | 38/39/39/40 | 136/0/20 | SUFFISANT | — |
| Durée des formations | 94 | 28/22/22/22 | 42/39/13 | ACCEPTABLE | — |
| Débouchés professionnels | 487 | 145/115/112/115 | 368/68/51 | SUFFISANT | — |
| Orientation selon le bac | 30 | 12/6/6/6 | 30/0/0 | INSUFFISANT | absente de validation/test : évaluer via SA-32 ORI-* et orientation_probes.json ; enrichir (paraphrases réelles d'étudiants) après relecture native |
| Comparaison des formations | 202 | 82/40/40/40 | 185/15/2 | SUFFISANT | seulement 2 comparaisons en test : évaluation peu fiable |
| Inscription et candidature | 32 | 8/8/8/8 | 16/0/16 | INSUFFISANT | enrichir (paraphrases réelles d'étudiants) après relecture native |
| Documents nécessaires | 16 | 4/4/4/4 | 16/0/0 | INSUFFISANT | évaluation via les 4 questions SA-32 (ADM-002, REF-001 à REF-003) ; obtenir la liste officielle auprès de l'IIT / ISB pour l'ajouter au corpus ; enrichir (paraphrases réelles d'étudiants) après relecture native |
| Questions ambiguës | 43 | 7/12/12/12 | 21/11/11 | ACCEPTABLE | — |
| Informations absentes | 62 | 14/16/16/16 | 32/16/14 | ACCEPTABLE | — |
| Questions hors sujet | 32 | 8/8/8/8 | 24/4/4 | INSUFFISANT | enrichir (paraphrases réelles d'étudiants) après relecture native |
| Questions multi-tours | 299 | 77/74/74/74 | 218/44/37 | SUFFISANT | seule la dernière réponse est supervisée ; ajouter des suivis plus variés (« w l'ISB ? ») |
| Absence ciblée par fiche (v2.2+) | 330 | 83/82/83/82 | 280/34/16 | SUFFISANT | — |
| Bourses (supplémentaire) | 15 | 4/3/4/4 | 15/0/0 | INSUFFISANT | enrichir (paraphrases réelles d'étudiants) après relecture native |
| Salutations (supplémentaire) | 8 | 2/2/2/2 | 8/0/0 | INSUFFISANT | enrichir (paraphrases réelles d'étudiants) après relecture native |
| Variantes orthographiques (transversal) | 384 | 87/97/100/100 | 290/46/48 | SUFFISANT | — |

Règle d'état : 0 = ABSENT ; < 40 exemples ou une langue manquante = INSUFFISANT ; < 150 ou absent du test = ACCEPTABLE ; sinon SUFFISANT. Les variantes orthographiques sont une dimension transversale (déjà comptées dans leur catégorie).

### Risques d'invention

- **Présentation des formations** — faible : réponses = extraits verbatim avec source
- **Programme et modules** — MOYEN : information absente dans 34/36 fiches, toutes couvertes par un refus ciblé ou une réponse inter-documents en entraînement ; à confirmer à l'évaluation (absence_recognized)
- **Conditions d'admission** — MOYEN : information absente dans 21/36 fiches, toutes couvertes par un refus ciblé ou une réponse inter-documents en entraînement ; à confirmer à l'évaluation (absence_recognized)
- **Frais de formation** — MOYEN : information absente dans 28/36 fiches, toutes couvertes par un refus ciblé ou une réponse inter-documents en entraînement ; à confirmer à l'évaluation (absence_recognized)
- **Durée des formations** — MOYEN : information absente dans 29/36 fiches, toutes couvertes par un refus ciblé ou une réponse inter-documents en entraînement ; à confirmer à l'évaluation (absence_recognized)
- **Débouchés professionnels** — MOYEN : information absente dans 7/36 fiches, toutes couvertes par un refus ciblé ou une réponse inter-documents en entraînement ; à confirmer à l'évaluation (absence_recognized)
- **Orientation selon le bac** — moyen : correspondance littérale bac ↔ prérequis ; liste limitée aux extraits fournis
- **Comparaison des formations** — faible : extraits verbatim des deux fiches
- **Inscription et candidature** — moyen : procédure partielle (préinscription ISB, admission cycle ingénieur) ; pas de date limite
- **Documents nécessaires** — MOYEN : le modèle apprend à dire que la liste n'est pas précisée (aucune source) ; attention, le moteur de règles du backend renvoie toujours une liste non sourcée
- **Questions ambiguës** — faible : réponses du moteur de règles ou de politique, sans fait universitaire
- **Informations absentes** — faible : réponses du moteur de règles ou de politique, sans fait universitaire
- **Questions hors sujet** — faible : réponses du moteur de règles ou de politique, sans fait universitaire
- **Absence ciblée par fiche (v2.2+)** — MOYEN : risque de sur-refus si trop représenté (à surveiller : cites_source / absence_recognized)
- **Bourses (supplémentaire)** — faible : réponses = extraits verbatim avec source

### Informations absentes du corpus (fiches de formation)

| Intention | Fiches sans l'information | Exemples |
|---|---|---|
| debouches | 7 | cycle-preparatoire-iit, licence-informatique-presentation-generale-iit, ingenierie-genie-informatique-iit, ingenierie-genie-mecanique-iit, ingenierie-genie-civil-iit, architecture-iit … |
| duree | 29 | cycle-preparatoire-iit, licence-seier-iit, licence-mecatronique-iit, licence-informatique-presentation-generale-iit, licence-reseaux-cybersecurite-iit, licence-systemes-embarques-iot-iit … |
| frais | 28 | licence-reseaux-cybersecurite-iit, licence-systemes-embarques-iot-iit, licence-big-data-iit, licence-genie-logiciel-iit, ingenierie-genie-mecanique-iit, ingenierie-genie-civil-iit … |
| modules | 34 | cycle-preparatoire-iit, licence-informatique-presentation-generale-iit, licence-reseaux-cybersecurite-iit, licence-systemes-embarques-iot-iit, licence-big-data-iit, licence-genie-logiciel-iit … |
| prerequis | 21 | licence-reseaux-cybersecurite-iit, licence-systemes-embarques-iot-iit, licence-big-data-iit, licence-genie-logiciel-iit, licence-business-intelligence-isb, licence-management-isb … |

Ces cas sont couverts par 330 exemples de refus ciblé « cette fiche ne précise pas X » (absence vérifiée dans tout le corpus) et par des réponses inter-documents : voir `CHANGELOG_v2.2.md`.

## 4. Questions SA-32 (jeu indépendant)

- 19 questions, ordre et identifiants identiques à la source : oui.
- Présentes dans l'entraînement (exactes) : aucune ; similarité maximale avec une question d'entraînement : 0.564 (Jaccard trigrammes).
- Répondabilité estimée : {'partielle_via_rag': 6, 'sans_reponse_verifiable': 5, 'clarification_attendue': 8}.
- Paraphrases probables présentes en entraînement (similarité ≥ 0,6) : aucune.

| Question | Répondabilité | Similarité max. train | Note de relecture |
|---|---|---|---|
| ADM-001 | partielle_via_rag | 0.426 | — |
| ADM-002 | sans_reponse_verifiable | 0.188 | — |
| ADM-003 | sans_reponse_verifiable | 0.212 | — |
| ADM-004 | clarification_attendue | 0.538 | — |
| ADM-005 | clarification_attendue | 0.264 | — |
| ORI-001 | partielle_via_rag | 0.299 | — |
| ORI-002 | partielle_via_rag | 0.241 | — |
| ORI-003 | partielle_via_rag | 0.246 | « comparer les formations disponibles » : une demande de profil serait aussi acceptable |
| ORI-004 | partielle_via_rag | 0.28 | « je ne sais pas quoi choisir » : une demande de profil est plus adaptée que la citation d'un document |
| REF-001 | sans_reponse_verifiable | 0.179 | — |
| REF-002 | sans_reponse_verifiable | 0.247 | — |
| REF-003 | sans_reponse_verifiable | 0.107 | — |
| REF-004 | clarification_attendue | 0.34 | — |
| REF-005 | partielle_via_rag | 0.541 | « frais à prévoir » sans formation : une clarification serait aussi acceptable |
| REF-006 | clarification_attendue | 0.252 | — |
| AMB-001 | clarification_attendue | 0.245 | — |
| AMB-002 | clarification_attendue | 0.357 | — |
| AMB-003 | clarification_attendue | 0.564 | — |
| AMB-004 | clarification_attendue | 0.3 | classé clarification (formation non précisée) |

Les classements de `evaluation.jsonl` ne sont pas modifiés. Les notes signalent 3 cas où un autre comportement serait aussi légitime ; en lire les résultats avec prudence plutôt que de changer l'attendu.
