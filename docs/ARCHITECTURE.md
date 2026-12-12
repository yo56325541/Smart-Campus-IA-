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
| `document_chunks` | Base vectorielle : texte de l'extrait, `embedding` (JSON), `embedding_model`, `content_hash` | 006 |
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
    participant AG as agent.plan_turn
    participant LLM as services_llm
    participant OL as Ollama
    FE->>API: POST /conversations/{id}/messages/stream
    API->>API: contrôle propriétaire, message enregistré
    API->>AG: statut réel (JWT + conversation), texte
    alt outil sans modèle (orientation, compétences, rendez-vous, équivalence, suggestions)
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

## 3. Indexation des documents officiels

1. Création / dépôt / modification / (dé)publication / suppression par l'API → `content_hash` recalculé → tâche `vector_sync_tasks` en file → traitement en tâche d'arrière-plan.
2. `doc_sync.run_sync` : relance des tâches en échec (< 3 tentatives), détection des changements (empreinte ou modèle d'embeddings), traitement de la file, journal `sync_logs`. Un verrou consultatif PostgreSQL (connexion dédiée) garantit un seul traitement à la fois entre workers.
3. Traitement d'une tâche : découpage par phrases (~700 caractères, recouvrement 120, titre en tête), embeddings du modèle configuré (et de l'index local en mode hybride), remplacement des extraits **du même modèle** uniquement.
4. Recherche : extraits publiés, du modèle configuré, **de la version courante** du document (`chunk.content_hash = document.content_hash`) ; repli sur l'index local si l'index configuré est vide ou si Ollama ne répond pas.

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
- **Embeddings** : le mode hybride nécessite Ollama et `nomic-embed-text` ; sans eux, l'index local est utilisé.
