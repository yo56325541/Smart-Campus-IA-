# SmartCampus AI — Documentation technique

Ce document décrit l'architecture réelle du code (décembre 2026). Vue d'ensemble, installation et API : `README.md`.

## 1. Modèle de données

```mermaid
erDiagram
    users ||--o{ applications : "dépose"
    users ||--o| academic_profiles : "profil + état de l'entretien d'orientation"
    users ||--o{ equivalences : "demande (pre_analysis JSON)"
    users ||--o{ competence_assessments : "entretien de compétences + rapport"
    users ||--o{ notifications : "reçoit (SA-68)"
    users ||--o{ visitor_sessions : "rattachement"
    visitor_sessions ||--o{ conversations : ""
    conversations ||--o{ messages : ""
    programs ||--o{ applications : ""
    programs ||--o{ admission_conditions : ""
    programs ||--o{ tariffs : ""
    applications ||--o{ documents : "pièces déposées"
    documents ||--o{ document_versions : ""
    applications ||--o| interviews : "rendez-vous"
    applications ||--o{ application_status_history : "SA-68"
    interview_slots |o--o| applications : "réservé par"
    official_documents ||--o{ document_chunks : "extraits + embeddings"
    official_documents ||--o{ vector_sync_tasks : "file d'indexation"
```

| Table | Rôle | Migration |
|---|---|---|
| `official_documents` | Documents du RAG : texte, métadonnées (`extra`), `content_hash` / `indexed_hash`, publication, fichier source | 006 |
| `document_chunks` | Base vectorielle : texte de l'extrait, `embedding` (`vector`, pgvector, index HNSW cosinus par modèle), `embedding_model`, `dimensions`, `content_hash` | 006, 008 |
| `vector_sync_tasks` | File d'indexation : action, statut, tentatives, erreur | 003 + 006 |
| `interview_slots` | Créneaux ouverts par le personnel, réservés par une candidature (unique) | 006 |
| `competence_assessments` | État de l'entretien de compétences et rapport | 006 |
| `notifications` | Journal des confirmations, rappels, annulations et messages de statut | 007 |
| `application_status_history` | Historique des statuts d'une candidature | 007 |

Les dates sont stockées en UTC ; elles sont affichées en heure de Tunis (`DISPLAY_TIMEZONE`).

## 2. Traitement d'un message (streaming)

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant API as conversations.py
    participant AG as agent.plan_turn (graphe LangGraph)
    participant LLM as services_llm
    participant OL as Ollama
    FE->>API: POST /conversations/{id}/messages/stream
    API->>API: contrôle propriétaire, message enregistré
    API->>AG: statut réel (JWT + conversation), texte
    alt outil choisi par le LLM sans génération (orientation, compétences, rendez-vous, équivalence, validation humaine)
        AG-->>API: réponse complète
        API-->>FE: event token + event done (tool, trace)
    else RAG
        AG-->>API: plan (post-traitement visiteur / étudiant)
        API->>LLM: stream_reply (mémoire, NLU, documents)
        LLM->>OL: /api/chat (stream)
        OL-->>FE: event token (au fil de l'eau)
        LLM->>LLM: contrôles de sortie (sigles, montants, sources, liens)
        API-->>FE: event done (texte final contrôlé, tool, trace)
    end
    API->>API: réponse de l'assistant enregistrée
```

### Agent orchestré par LangGraph (`app/agent_graph.py`)

`agent.plan_turn` exécute le graphe de l'agent : contexte (mode réel, outils autorisés, état de la conversation) → décision du LLM (`ToolDecision`, sortie structurée Pydantic limitée aux outils activés et autorisés) → outil (rag, orientation, competence, equivalence, booking) ou validation humaine (`agent_reviews`) → journal (`agent_decisions`). Les règles historiques (`plan_turn_rules`) ne servent qu'en secours. La configuration des outils et des sources se fait par l'API `/agent` (tables `agent_tools`, `agent_sources`). Architectures comparées et responsabilités : `docs/architecture_agent.md`.

### Références et absence de passage fiable

- **Références** : `POST /conversations/{id}/messages` (`sources`, `next_action`), l'événement `done` du flux et `/llm` renvoient `sources`. C'est la liste des documents réellement transmis au modèle, un élément par document, dans l'ordre du contexte : `document_id`, `title`, `institution`, `source_url`, `verification_status`, `similarity` (cosinus du meilleur extrait) et `cited` (identifiant repris dans la réponse). Les réponses des outils (rendez-vous, orientation, QCM…), les demandes de précision et le repli déterministe renvoient une liste vide.
- **Aucun passage fiable** : si la recherche ne retrouve aucun extrait (publié, de la version courante, au-dessus du seuil de pertinence 0,2) et qu'aucun fait officiel n'est disponible, la réponse est fixe et le modèle n'est pas appelé. Elle annonce qu'aucun passage fiable n'a été trouvé, propose un conseiller (`next_action = escalate_human`, `model = smartcampus-no-passage`) et suit la langue de la question. Sur les 226 questions des jeux de dev, ce cas ne se produit jamais : il couvre surtout une panne des embeddings. Les questions sans réponse ont toujours des passages ; le refus repose alors sur le contenu (voir `docs/evaluation.md`).

### Pipeline RAG (`app/rag_pipeline.py`, LangGraph)

Nœuds et routes du graphe :

1. `rules_nlu` (toujours) → `llm_nlu`, seulement si un parcours est cité sans formation visée reconnue et que `NLU_LLM_MODE=auto`.
2. `validate` (query builder) → `clarify` (fin), `catalogue` (fin) ou `retrieve`.
3. `retrieve` : recherche vectorielle dense uniquement. La question est encodée par `qwen3-embedding:0.6b`, puis comparée aux extraits par similarité cosinus dans pgvector. Quand une formation est identifiée, un filtre de métadonnées restreint la recherche à sa fiche, au document général de l'intention et aux fiches rattachées. Ensuite, `rerank` (fin) regroupe les extraits par document, sans ajouter de score, dans la limite de `RAG_CONTEXT_CHARS`.

Choix mesurés (`scripts/rag_pipeline_benchmark.py`) :
- **Analyse par LLM sur les questions à plusieurs formations** : retirée. Elle n'améliorait pas le classement et coûtait 0,8 à 8 s.
- **Sortie JSON du LLM** : souvent inexacte (le modèle fine-tuné n'est pas entraîné à l'extraction). Elle n'est gardée qu'après validation : fiches du corpus, établissement cohérent avec le parcours, liste d'intentions qui n'est pas une copie du schéma.
- **Pas de recherche hybride** (12/12/2026) : BM25, la recherche lexicale et la fusion RRF ont été retirés à la demande du projet. Seule la similarité cosinus classe les extraits.
- **Génération et streaming** : restent dans `services_llm`. Si le pipeline est indisponible, une recherche vectorielle directe est faite dans pgvector.

## 3. Indexation des documents officiels

1. Création / dépôt / modification / (dé)publication / suppression par l'API → `content_hash` recalculé → tâche `vector_sync_tasks` en file → traitement en tâche d'arrière-plan.
2. `doc_sync.run_sync` : relance des tâches en échec (< 3 tentatives), détection des changements (empreinte ou modèle d'embeddings), traitement de la file, journal `sync_logs`. Un verrou consultatif PostgreSQL (connexion dédiée) garantit un seul traitement à la fois entre workers.
3. Traitement d'une tâche : découpage par phrases (~700 caractères, recouvrement 120, titre en tête), embeddings denses du modèle configuré, remplacement des extraits **du même modèle** uniquement, création de l'index HNSW si besoin.
4. Recherche : extraits publiés, du modèle configuré, **de la version courante** du document (`chunk.content_hash = document.content_hash`) ; tri par distance cosinus (pgvector). Si Ollama ne répond pas, aucun extrait n'est renvoyé : il n'y a pas de repli lexical.

## 4. Préinscription et entretiens

```mermaid
sequenceDiagram
    participant RE as Responsable entretiens
    participant C as Candidat
    participant API
    participant N as notifications.py
    RE->>API: POST /interview-slots
    C->>API: POST /applications (brouillon) → POST /submit
    API->>N: historique draft → submitted
    C->>API: POST /applications/{id}/interview/book {slot_id}
    API->>API: verrou du créneau (FOR UPDATE), contrôles (dossier soumis, créneau libre et futur, établissement)
    API->>N: confirmation envoyée + rappel programmé (J-1)
    N-->>C: GET /users/me/notifications
    Note over N: tâche périodique : rappels échus envoyés<br/>(SELECT … FOR UPDATE SKIP LOCKED)
    C->>API: POST /interview/cancel (≥ 24 h avant)
    API->>N: rappel annulé + message d'annulation
```

## 5. Sécurité des fichiers

| Risque | Protection | Test |
|---|---|---|
| Lire le fichier d'un autre candidat via un chemin forgé (ancienne API JSON) | Le fichier doit se trouver dans le dossier de stockage de cette candidature | `test_candidate_cannot_read_another_candidates_file_through_a_forged_path` |
| Fichier énorme | Lecture bornée à `UPLOAD_MAX_BYTES + 1`, refus `413` | `test_uploads_are_limited_and_content_checked` |
| Script déguisé (`.png`, `.docx`, `.pdf`) | Vérification de la signature du contenu | idem |
| Traversée de répertoire | Nom assaini, chemin résolu sous `STORAGE_DIR` | idem |
| HTML / script exécuté depuis l'API | `nosniff`, `CSP: sandbox`, téléchargement forcé | `test_served_files_cannot_run_in_the_browser` |
| Accès aux routes d'administration | Rôles vérifiés en base pour chaque route | `test_role_permissions_on_new_endpoints` |

## 6. Décisions et limites connues

- **SA-68** n'est décrit dans aucun document disponible (seulement cité parmi les priorités du PDF « Répartition des tâches »). D'après la numérotation, c'est l'élément parent des stories SA-69 / SA-73 ; il a été réalisé selon les critères du backlog (US-026, US-032, US-034). À confirmer avec le Jira de l'équipe.
- **Envoi d'e-mails** : canal `demo` (journal). Un vrai canal nécessite un serveur SMTP, non configuré.
- **Extraction PDF** : sans dépendance externe ; les PDF scannés (images) n'ont pas de texte (refus explicite) ; certaines polices sans table de correspondance donnent quelques caractères accentués erronés.
- **Embeddings** : `qwen3-embedding:0.6b` via Ollama (CPU). Sans Ollama, la recherche ne renvoie aucun extrait (pas de repli lexical) et l’agent donne la réponse « aucun passage fiable ». L’index local par hachage ne sert qu’aux tests.

## Dossier candidat, équivalences matière par matière et entretien de compétences (tâches 10 à 18)

| Module | Rôle |
|---|---|
| `app/transcripts.py` | Lecture des matières d'un relevé déposé (règles, puis Qwen en secours) et validation Pydantic |
| `app/subject_matching.py` | Comparaison matière par matière avec la formation visée : statuts, couverture, matières manquantes |
| `app/routers/transcripts.py` | `/documents/{id}/transcript`, `/transcripts/{id}`, `/equivalences/{id}/subject-analysis` |
| `app/agent_actions.py` | Préinscription, soumission, réservation et annulation par l'agent, avec collecte, récapitulatif et confirmation |
| `app/competence.py` | Entretien adaptatif à partir de la banque en base, comparaison aux critères, synthèse, réponses non évaluables |
| `app/routers/competence_admin.py` | API `/competence/questions` et `/competence/criteria` |

Détails, mesures et limites : [dossier_competences.md](dossier_competences.md).
