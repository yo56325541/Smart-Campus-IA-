# SmartCampus AI – Plateforme d'orientation IIT / ISB (Backend, LLM, Frontend)

**SmartCampus AI** est l'assistant d'orientation et d'admission de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business) de Sfax. Le dépôt contient :

- le **backend FastAPI** : catalogue académique, sessions visiteurs, conversations, authentification et rôles, candidatures, pièces justificatives, équivalences, entretiens et administration ;
- l'**assistant conversationnel** : LLM local via **Ollama**, RAG sur les documents officiels IIT / ISB, compréhension du **français, de la derja tunisienne (graphie arabe) et de l'Arabizi**, réponses en flux (streaming), **mode visiteur** et **mode étudiant** (entretien d'orientation, entretien de compétences) ;
- la **gestion des documents officiels** (dépôt, extraction du texte, publication) et une **base vectorielle** synchronisée avec PostgreSQL ;
- la **préinscription** : pré-analyse des équivalences, créneaux d'entretien réservables, confirmations et rappels ;
- le **modèle fine-tuné** `smartcampus-derja-qwen3-4b` (Qwen3-4B, QLoRA) et son pipeline d'entraînement Google Colab (`notebooks/colab_training/`) ;
- le **frontend Next.js** (`frontend/`).

> L'orchestration de l'agent est écrite directement en Python (pas de LangChain / LangGraph) : `app/agent.py`, `app/services_llm.py`, `app/llm_nlu.py`. La comparaison des architectures agentiques (SA-61) a conduit à ce choix : routage déterministe, outils sans appel au modèle quand c'est possible, modèle fine-tuné pour les réponses ouvertes.

---

## 1. Architecture & Technologies

| Domaine | Technologies |
|---|---|
| API | Python 3.12+ (testé sur 3.12 en Docker et 3.14 en local), FastAPI, Pydantic v2 |
| Base de données | PostgreSQL 16 (port 5433), SQLAlchemy 2.0, Alembic (migrations 001 → 007), Psycopg 3 |
| Sécurité | JWT HS256 (rôle relu en base à chaque requête), Argon2id, sessions visiteurs par jeton opaque (SHA-256), limiteur de débit (mémoire ou Redis), en-têtes de sécurité |
| LLM | Ollama : `smartcampus-derja-qwen3-4b` (fine-tuné) avec repli `gemma3:1b`, puis moteur de règles déterministe ; Server-Sent Events |
| RAG | Recherche lexicale (NLU dialectale) + recherche sémantique ; embeddings **hybrides** (locaux + `nomic-embed-text`) stockés dans PostgreSQL, recherche cosinus NumPy |
| Documents | Extraction PDF / DOCX / HTML / TXT sans dépendance externe, stockage disque contrôlé |
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS, Vitest |
| Fine-tuning | Google Colab, Transformers + PEFT (QLoRA NF4), export GGUF via llama.cpp |
| Conteneurs | Docker Compose : API, frontend, Redis (+ PostgreSQL optionnelle) |

### Vue d'ensemble

```mermaid
flowchart LR
    subgraph Client
        V[Visiteur] --> FE
        C[Candidat] --> FE
        S[Personnel<br/>admin, direction,<br/>responsables] --> FE
        FE[Frontend Next.js<br/>:3000]
    end
    FE -- REST + SSE --> API[API FastAPI<br/>:8000]
    API --> AG[Orchestrateur<br/>app/agent.py]
    AG --> T1[Entretien d'orientation<br/>app/orientation.py]
    AG --> T2[Entretien de compétences<br/>app/competence.py]
    AG --> T3[Rendez-vous / équivalences<br/>app/scheduling.py<br/>app/equivalence_analysis.py]
    AG --> RAG[RAG + modèle<br/>app/services_llm.py<br/>app/llm_nlu.py]
    RAG --> VS[(Base vectorielle<br/>document_chunks)]
    RAG -- /api/chat --> OL[Ollama :11434<br/>smartcampus-derja-qwen3-4b]
    VS -. /api/embed .-> OL
    API --> PG[(PostgreSQL :5433)]
    VS --- PG
    API --> FS[(storage/<br/>fichiers déposés)]
    API -. rate limiting .-> RD[(Redis)]
```

### Structure du dépôt

```
app/
  main.py                 Application, en-têtes de sécurité, démarrage (indexation, rappels)
  agent.py                Orchestrateur : choix de l'outil pour chaque message (SA-60)
  orientation.py          Mode visiteur / mode étudiant, entretien d'orientation, recommandations (SA-64)
  competence.py           Entretien de compétences et rapport (SA-77)
  services_llm.py         Client Ollama, prompts, RAG, repli déterministe, streaming, contrôles de sortie
  llm_nlu.py              Compréhension FR/derja/Arabizi, ambiguïté, recherche lexicale, contrôles
  text_extraction.py      Extraction PDF / DOCX / HTML / TXT (SA-44)
  embeddings.py           Découpage et embeddings locaux, Ollama, hybrides (SA-45)
  vector_store.py         Base vectorielle et recherche sémantique (SA-46)
  doc_sync.py             Détection des changements, indexation, erreurs et relances (SA-47 à SA-50)
  storage.py              Enregistrement sécurisé des fichiers (SA-42)
  equivalence_analysis.py Pré-analyse des équivalences par règles (SA-69)
  scheduling.py           Créneaux et réservation d'entretien (SA-73)
  notifications.py        Confirmations, rappels, historique du dossier (SA-68)
  routers/                Routes : auth, sessions, conversations, programs, applications, llm,
                          official_documents, candidate_services, admin, dashboard
alembic/versions/         Migrations 001 à 007
db/                       setup.sql (base), seed.py (catalogue officiel et comptes de démonstration)
data/                     Corpus RAG historique (41 documents), questions SA-32, jeu d'évaluation des embeddings
frontend/                 Application Next.js
notebooks/colab_training/ Pipeline de fine-tuning (notebooks 01-07, datasets, benchmark)
scripts/                  llm_quality_check.py, embedding_eval.py, cleanup_test_data.py
reports/                  Rapports de qualité (LLM, embeddings)
tests/                    Tests pytest du backend
docs/ARCHITECTURE.md      Documentation technique détaillée (flux, données, sécurité)
gguf/  storage/           Modèles GGUF et fichiers déposés (non versionnés)
```

---

## 2. Installation locale

### Prérequis
- Python 3.12 ou plus récent, Node.js 22, PostgreSQL 16, [Ollama](https://ollama.com)
- GPU facultatif (le modèle fine-tuné tourne sur une RTX 3050 4 Go, en partie sur CPU)

### Étape 1 : PostgreSQL (port 5433)
Au choix :
- **Conteneur Docker** (configuration actuelle du projet, volume persistant) :
  ```powershell
  docker run -d --name smartcampus_pg -p 5433:5432 -e POSTGRES_PASSWORD=postgres -v smartcampus_pgdata:/var/lib/postgresql/data postgres:16
  ```
- **Service natif** PostgreSQL écoutant sur le port 5433.

Puis, une seule fois, en superutilisateur :
```powershell
psql -U postgres -h 127.0.0.1 -p 5433 -f db/setup.sql
```
Ce script crée de manière idempotente l'utilisateur `smartcampus`, la base `smartcampus` et la base de test `smartcampus_test`.

### Étape 2 : Environnement Python
```powershell
git clone https://github.com/yo56325541/projet-ia.git
cd projet-ia
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### Étape 3 : Configuration (`.env`)
```powershell
copy .env.example .env
```
À définir dans `.env` (jamais versionné) :
- `ENVIRONMENT=dev` (ou `production`), `DATABASE_URL=postgresql+psycopg://smartcampus:smartcampus@127.0.0.1:5433/smartcampus?connect_timeout=5`
- `JWT_SECRET` (≥ 32 caractères aléatoires), `ADMIN_EMAIL`, `ADMIN_PASSWORD` (≥ 12 caractères)
- LLM (§ 6) : `LLM_MODEL_CHOICE=finetuned`, `OLLAMA_FINETUNED_MODEL=smartcampus-derja-qwen3-4b`, `OLLAMA_THINK=false`
- Recherche sémantique (§ 7) : `EMBEDDING_BACKEND=hybrid` (ou `local`, sans Ollama)

### Étape 4 : Modèles Ollama
```powershell
ollama pull gemma3:1b             # modèle de repli
ollama pull nomic-embed-text      # embeddings (274 Mo), pour EMBEDDING_BACKEND=hybrid ou ollama
# Modèle fine-tuné : GGUF produit par le notebook 07 (voir § 9)
python notebooks/colab_training/tools/evaluate_ollama.py --help
```

### Étape 5 : Base de données
```powershell
python -m alembic upgrade head    # migrations 001 à 007
python -m db.seed                 # catalogue officiel IIT / ISB, conditions, tarifs, comptes de démonstration
```
Au premier démarrage, l'API importe aussi les 41 documents officiels dans la table `official_documents` et les indexe dans la base vectorielle (quelques secondes).

### Étape 6 : Lancement
```powershell
python -m uvicorn app.main:app --reload --port 8000
cd frontend; copy .env.example .env.local; npm install; npm run dev
```
- Frontend : http://localhost:3000 — Swagger : http://127.0.0.1:8000/docs
- Sondes : `/health/live`, `/health/ready` (vérifie PostgreSQL)

---

## 3. Tests

```powershell
# Backend (base PostgreSQL smartcampus_test) : 247 tests, 2 ignorés
$env:TEST_DATABASE_URL="postgresql+psycopg://smartcampus:smartcampus@127.0.0.1:5433/smartcampus_test"
python -m pytest -q

# Frontend : 24 tests (Vitest), typage et lint
cd frontend; npx vitest run; npx tsc --noEmit; npx eslint src

# Pipeline de fine-tuning : 80 tests, sans GPU
cd notebooks\colab_training; python -m pytest -q
```

Les tests n'appellent jamais le vrai Ollama (réponses simulées) et utilisent un dossier temporaire pour les fichiers déposés. Ils forcent `LLM_MODEL_CHOICE=default` et `EMBEDDING_BACKEND=local`.

| Fichier | Couverture |
|---|---|
| `test_flow.py`, `test_concurrency.py`, `test_security*.py` | Sessions visiteurs, rattachement atomique (`FOR UPDATE`), JWT, rôles, rate limiting |
| `test_candidatures_documents.py`, `test_academic_advanced.py` | Candidatures, pièces, équivalences, entretiens |
| `test_llm_*.py` | Choix du modèle et repli, streaming SSE, compréhension FR / derja / Arabizi, contrôles de sortie |
| `test_orientation.py` | Mode visiteur / étudiant, entretien d'orientation, recommandations |
| `test_socle_technique.py` | Documents officiels, extraction, embeddings, base vectorielle, synchronisation, créneaux, compétences, agent |
| `test_security_audit.py` | Accès aux fichiers d'autrui, dépôts limités et contrôlés, fichiers servis sans exécution, permissions |
| `test_finalisation.py` | SA-68 (confirmations, rappels, historique), embeddings hybrides, script de nettoyage |

Contrôles réels (vrai modèle) : `scripts/llm_quality_check.py` (qualité des réponses), `scripts/embedding_eval.py` (recherche sémantique).

---

## 4. Sécurité

### Authentification et rôles
- **Rôle relu en base** à chaque requête protégée (jamais déduit du JWT) ; Argon2id avec rehash adaptatif.
- **Rôles** : `candidat`, `responsable_academique_iit`, `responsable_academique_isb` (périmètre de leur établissement), `responsable_entretien`, `direction`, `admin`.
- **Rattachement de session** (SA-29) : verrouillage pessimiste PostgreSQL, rattachement immuable, conversations d'un tiers refusées (404).
- **Rate limiting** sur la connexion et l'inscription (IP, e-mail, couple IP-e-mail, `Retry-After`), Redis en multi-workers.

### Documents et fichiers
- **Dépôts contrôlés** : extensions autorisées (PDF, DOCX, HTML, TXT, MD, PNG, JPEG), **signature du contenu vérifiée** (un script déguisé en image est refusé), taille limitée (`UPLOAD_MAX_BYTES`, 10 Mo, refus `413` sans lecture complète), nom de fichier assaini (pas de traversée de répertoire).
- **Accès aux fichiers** : une pièce n'est servie qu'à son propriétaire et au personnel autorisé, et **seulement si le fichier a été réellement déposé dans le dossier de cette candidature** (un chemin saisi à la main ne peut pas désigner le fichier d'un autre candidat).
- **Fichiers servis sans exécution** : `X-Content-Type-Options: nosniff`, `Content-Security-Policy: sandbox`, téléchargement forcé pour tout ce qui n'est pas PDF ou image.
- **Documents officiels** : création, modification, publication et suppression réservées à l'administrateur ; brouillons et documents retirés invisibles du public ; suppression traçable.
- **En-têtes** sur toutes les réponses : `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`.

### Données
- Le chatbot ne présente jamais un document `non_verifie` comme vérifié, signale les montants et les sources absents des documents fournis et **remplace les liens inventés**.
- Sessions : expiration glissante de 24 h bornée à 30 jours, purge via `POST /admin/cleanup-sessions`.
- Secrets uniquement dans `.env` (exclu de Git et de l'image Docker).

---

## 5. Endpoints de l'API

Documentation interactive complète : `/docs`. Principales routes :

| Méthode | Route | Rôle | Description |
|---|---|---|---|
| `GET` | `/health/live`, `/health/ready` | Public | Sondes de vivacité et de préparation |
| `POST` | `/sessions` · `GET /sessions/me` · `POST /sessions/link` | Visiteur / Candidat | Session anonyme et rattachement au compte |
| `POST` | `/auth/register` · `/auth/login` · `GET /auth/me` | Public / Connecté | Inscription, connexion, profil |
| `GET/POST` | `/conversations` · `/conversations/{id}` | Visiteur / Candidat | Conversations (propriétaire uniquement) |
| `POST` | `/conversations/{id}/messages` · `/messages/stream` | Propriétaire | Message → agent → réponse (JSON ou SSE ; l'événement `done` indique l'outil choisi) |
| `POST` | `/conversations/{id}/orientation/start` | Propriétaire | Mode étudiant : pose la question d'orientation en attente |
| `GET` | `/programs` · `/programs/{slug}` (+ conditions, tarifs, spécialités, cours) | Public | Catalogue ; écriture réservée aux responsables / admin |
| `POST/GET/PATCH` | `/applications` · `/applications/{id}` · `/applications/{id}/submit` · `/status` | Candidat / Staff | Candidatures et préinscription |
| `GET` | `/applications/{id}/history` | Propriétaire / Staff | Historique des statuts (SA-68) |
| `POST` | `/applications/{id}/documents/upload` · `GET /documents/{id}/file` | Propriétaire / Staff | Dépôt et téléchargement réels des pièces |
| `POST` | `/documents/{id}/versions/upload` | Propriétaire | Nouvelle version d'une pièce |
| `POST/GET` | `/equivalences` · `POST /equivalences/pre-analysis` | Candidat / Staff | Demandes d'équivalence avec pré-analyse (SA-69) |
| `POST/GET/DELETE` | `/interview-slots` | Resp. entretien / Admin (création) · Candidat (lecture) | Créneaux d'entretien (SA-73) |
| `POST` | `/applications/{id}/interview/book` · `/interview/cancel` | Candidat | Réservation et annulation (≥ 24 h avant) |
| `POST/GET` | `/applications/{id}/interview` · `/interview/result` | Resp. entretien / Admin | Programmation manuelle et résultat du jury |
| `GET` | `/users/me/notifications` | Candidat | Confirmations, rappels, annulations, statut (SA-68) |
| `GET` · `POST` | `/admin/notifications` · `/admin/notifications/dispatch` | Resp. entretien / Admin | Journal d'envoi, envoi des rappels échus |
| `GET/POST` | `/users/me/academic-profile` · `/users/me/orientation` | Candidat | Profil académique et avancement de l'entretien d'orientation |
| `POST/GET` | `/users/me/competence-assessment/start` · `/answer` · `/users/me/competence-report` | Candidat | Entretien de compétences et rapport (SA-77) |
| `GET` | `/official-documents` · `/official-documents/{slug}` | Public (publiés) / Staff | Documents officiels du RAG |
| `POST/PATCH/DELETE` | `/official-documents` · `/upload` · `/{slug}` · `/{slug}/publish` · `/unpublish` | Admin | Gestion et publication (SA-41) |
| `GET` | `/official-documents/{slug}/chunks` · `/file` | Admin | Extraits indexés, fichier source |
| `GET` | `/rag/search?q=` | Clé / connecté / session | Recherche sémantique |
| `GET` · `POST` | `/admin/vector-sync/status` · `/admin/vector-sync/run` | Admin | État de l'index, synchronisation immédiate |
| `POST` | `/llm/chat` · `/llm/chat/stream` · `GET /llm/health` · `/llm/models` · `/llm/evaluations/*` | Clé / connecté | Accès direct au LLM et évaluation SA-32 |
| `GET` | `/dashboard/stats` | Staff | Tableau de bord (entonnoir, IIT vs ISB) |
| `GET/POST/PATCH` | `/admin/users` · `/admin/roles` · `/admin/sync-logs` · `/admin/cleanup-sessions` | Admin | Administration |

---

## 6. Assistant conversationnel

### Modes et orchestration (SA-60)

```mermaid
flowchart TD
    M[Message reçu] --> Q{Statut réel<br/>JWT candidat +<br/>conversation à son compte ?}
    Q -- Étudiant --> E1{Entretien de compétences<br/>en cours ou demandé ?}
    E1 -- oui --> COMP[competence : question suivante<br/>ou rapport]
    E1 -- non --> E2{Rendez-vous /<br/>équivalence ?}
    E2 -- oui --> DOS[Réponse depuis le dossier<br/>+ rappel de la question d'orientation]
    E2 -- non --> E3{Réponse à la question<br/>d'orientation ?}
    E3 -- oui --> ORI[Profil enregistré → question suivante<br/>ou 2-3 licences recommandées]
    E3 -- non --> RAGE[RAG + modèle fine-tuné<br/>+ rappel de la question en attente]
    Q -- Visiteur --> V1{Rendez-vous /<br/>équivalence ?}
    V1 -- oui --> PROC[Procédure + invitation à créer un compte]
    V1 -- non --> V2{Description de profil ?<br/>« bac science, n7eb math »}
    V2 -- oui --> SUG[2-3 formations adaptées<br/>prépa incluse]
    V2 -- non --> RAGV[RAG + modèle fine-tuné<br/>+ invitation « Créer mon compte »]
```

- **Visiteur** : aucune question sur son parcours ; une courte invitation à créer un compte suit chaque réponse.
- **Étudiant** : entretien d'orientation (7 questions, une à la fois, sans répétition, profil enregistré), puis 2 à 3 licences justifiées et sourcées ; « test de compétences » lance l'entretien de compétences (rapport par compétence, indicatif).
- Les outils hors RAG répondent **sans appel au modèle** (instantané, aucune invention).

### Traitement d'une question (RAG)
1. Analyse (`app/llm_nlu.py`) : langue (FR / derja / Arabizi), intention, formation et établissement, fautes de frappe, suivi de l'historique.
2. Question vague sans référent → demande de précision immédiate.
3. Recherche : fiches de la formation (lexicale) ; si rien n'est trouvé, **recherche sémantique** dans la base vectorielle.
4. Appel Ollama (complet ou en flux), repli sur le modèle par défaut puis sur le moteur de règles.
5. Contrôles de sortie : sigles IIT / ISB, points demandés manquants complétés depuis les fiches, montants et sources non fournis signalés, liens inventés remplacés, réserve « tarifs indicatifs ».

### Configuration

| Variable | Valeur recommandée | Rôle |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Serveur Ollama |
| `LLM_MODEL_CHOICE` / `OLLAMA_FINETUNED_MODEL` | `finetuned` / `smartcampus-derja-qwen3-4b` | Modèle fine-tuné (repli `OLLAMA_MODEL`) |
| `OLLAMA_THINK` | `false` | Mode réflexion de Qwen3 désactivé (63 s → 6 s par réponse) |
| `OLLAMA_KEEP_ALIVE` | `30m` | Modèle gardé en mémoire |
| `LLM_COMPACT_NUM_CTX` / `LLM_COMPACT_MAX_TOKENS` | `2048` / `512` | Contexte réduit : +38 % de vitesse mesuré |
| `LLM_FALLBACK_ENABLED` | `true` | Moteur de règles si Ollama est indisponible |

Qualité réelle (13 questions, modèle fine-tuné) : 13/13 contrôles réussis, premier morceau affiché en 0,3 à 0,7 s. Détails : `reports/AMELIORATIONS_LLM_SANS_REENTRAINEMENT.md`.

---

## 7. Documents officiels et base vectorielle (SA-40 à SA-50)

```mermaid
flowchart LR
    A[Admin : dépôt PDF / DOCX / HTML / TXT<br/>ou saisie] --> B[storage.py<br/>contrôles, SHA-256]
    B --> C[text_extraction.py<br/>texte extrait]
    C --> D[(official_documents<br/>content_hash, version)]
    D -- empreinte ≠ indexée --> E[doc_sync.py<br/>tâche en file]
    E --> F[embeddings.py<br/>découpage + vecteurs]
    F --> G[(document_chunks)]
    G --> H[vector_store.py<br/>recherche cosinus]
    D --> I[Corpus du chatbot<br/>documents publiés]
```

- **Publication** : seuls les documents publiés alimentent le chatbot et la recherche ; dépublier ou supprimer retire aussi les extraits.
- **Détection des changements** (SA-48) : empreinte du contenu ≠ empreinte indexée → réindexation ; un changement de modèle d'embeddings est détecté et entraîne une réindexation complète.
- **Automatisation** (SA-49) : chaque modification par l'API déclenche l'indexation en arrière-plan ; au démarrage, les changements sont détectés et traités ; un verrou PostgreSQL évite les traitements concurrents entre workers.
- **Erreurs** (SA-50) : statut `failed` avec message, relance jusqu'à `VECTOR_SYNC_MAX_ATTEMPTS` (3), tâches dépassées par une version plus récente ignorées, journal `sync_logs`.

### Embeddings (SA-45)

| `EMBEDDING_BACKEND` | Principe | hit@1 | hit@3 | MRR | Temps / question |
|---|---|---|---|---|---|
| `local` | Hachage de mots, préfixes, bigrammes et n-grammes (hors ligne) | 0,841 | 0,864 | 0,861 | 0,1 ms |
| `ollama` | `nomic-embed-text` (CPU) | 0,773 | 0,932 | 0,845 | 25 ms |
| **`hybrid`** (recommandé) | Concaténation pondérée local (0,35) + nomic (0,65) | **0,886** | **0,932** | **0,910** | 25 ms |

Mesures sur `data/eval_embeddings.json` (44 questions FR / Arabizi / arabe tunisien) : `python -X utf8 scripts/embedding_eval.py`. En mode hybride, l'index local est tenu à jour en parallèle : si Ollama est indisponible, la recherche bascule sur l'index local au lieu d'échouer. `nomic-embed-text` tourne sur CPU (`OLLAMA_EMBED_USE_GPU=false`) pour laisser le GPU au modèle fine-tuné.

---

## 8. Préinscription, équivalences et entretiens (SA-68, SA-69, SA-73)

- **Candidature** : brouillon → soumission → examen → décision ; chaque changement est historisé (`/applications/{id}/history`) et notifié au candidat.
- **Pièces justificatives** : dépôt réel des fichiers, versions, vérification par les responsables.
- **Équivalences** (SA-69) : pré-analyse **par règles** (niveau habituel pour le diplôme d'origine, proximité de domaine, pays) jointe à chaque demande, avec avis indicatif (`favorable` / `a_examiner` / `defavorable`) ; la décision revient à la commission.
- **Entretiens** (SA-73) : le responsable des entretiens ouvre des créneaux ; le candidat dont le dossier est soumis réserve lui-même (double réservation impossible) et peut annuler jusqu'à 24 h avant.
- **Confirmations et rappels** (SA-68) : confirmation immédiate, rappel `INTERVIEW_REMINDER_HOURS` (24 h) avant, message d'annulation ; dates affichées en **heure de Tunis** (`DISPLAY_TIMEZONE`). Canal `demo` : messages journalisés et visibles dans l'espace candidat (aucun e-mail réel n'est envoyé : pas de serveur SMTP configuré).

---

## 9. Fine-tuning et benchmark du modèle

L'entraînement se fait **uniquement sur Google Colab** (`notebooks/colab_training/README.md`) : notebooks 01 (environnement, secret `HF_TOKEN`) à 07 (export GGUF Q4_K_M). Dataset v2.2 : 3 043 exemples FR / derja / Arabizi / mixte (loss de validation 0,2194) ; v2.3 ajoute 104 exemples de clarification et de hors-sujet.

Benchmark (247 questions, mêmes conditions, RTX 3050 4 Go) :

| | Qwen3-4B fine-tuné | Qwen3-4B original | qwen2.5:3b |
|---|---|---|---|
| Score global pondéré | **0,798** | 0,620 | 0,734 |
| Comportement correct | **83 %** | 64 % | 59 % |
| Abstention quand l'information manque | **82 %** | 12 % | 20 % |
| Hallucinations (juge LLM) | **3 %** | 20 % | 9 % |
| Latence moyenne | 15,2 s | 15,8 s | **4,9 s** |

Rapports : `notebooks/colab_training/reports/benchmark_smartcampus_v1/`. Le GGUF fusionné (`gguf/…Q4_K_M.gguf`, ~2,5 Go) n'est pas versionné.

---

## 10. Docker

```powershell
docker compose up -d --build              # API (8000), frontend (3000), Redis
docker compose --profile db up -d         # + PostgreSQL fournie (installation neuve, port 5434)
```

- **Base de données** : par défaut, l'instance PostgreSQL de l'hôte sur le port 5433 (`host.docker.internal`) — vos données y restent. Pour la base fournie : `DOCKER_DATABASE_URL=postgresql+psycopg://smartcampus:smartcampus@db:5432/smartcampus` dans `.env`.
- **Ollama** : sur l'hôte (`DOCKER_OLLAMA_BASE_URL`, par défaut `http://host.docker.internal:11434`).
- **Persistance** : volume `smartcampus_storage` pour les fichiers déposés, `smartcampus_pgdata` pour la base fournie.
- Au démarrage, le conteneur applique les migrations (`alembic upgrade head`) puis lance `WEB_CONCURRENCY` workers ; l'indexation et l'envoi des rappels ne s'exécutent qu'une fois grâce aux verrous PostgreSQL.
- Les secrets viennent de `.env` (`env_file`), exclu de l'image (`.dockerignore`). Le conteneur démarre en `production` : l'API **refuse de démarrer avec les secrets de développement** (`JWT_SECRET`, `ADMIN_PASSWORD` par défaut). Définissez de vrais secrets avant tout déploiement ; pour un simple essai local : `$env:DOCKER_ENVIRONMENT="dev"; docker compose up -d`.

---

## 11. Frontend Next.js (`frontend/`)

| Rôle | Espace | Principales fonctions |
|------|--------|-----------------------|
| Visiteur | `/chat` | Chat d'orientation, suggestions de formations, bouton « Créer mon compte » |
| `candidat` | `/chat`, `/dashboard`, `/candidatures`, `/profil` | Entretiens d'orientation et de compétences, candidatures, dépôt de fichiers, réservation d'entretien, suivi du dossier et messages, équivalences avec pré-analyse, rapport de compétences |
| `admin` | `/admin/*` | Tout, dont utilisateurs, **Documents officiels** (dépôt, publication, état de l'index) et **Créneaux d'entretien** |
| `direction` | `/admin/*` | Tableau de bord, candidatures, statuts |
| `responsable_academique_iit` / `_isb` | `/admin/*` | Périmètre de son établissement : statuts, pièces, équivalences (pré-analyse), formations |
| `responsable_entretien` | `/admin/*` | Créneaux, entretiens et résultats |

---

## 12. Maintenance

- **Données de test** : `python -X utf8 scripts/cleanup_test_data.py` liste (sans rien modifier) les comptes `@test.tn` / `@test.local` créés par les tests de bout en bout, les documents de démonstration `licence-demo-*` et tout ce qui leur est rattaché ; `--apply` les supprime, `--include-demo-staff` ajoute les comptes de démonstration du personnel. Quand l'API tourne dans Docker, les fichiers déposés sont dans le volume : lancez alors le script dans le conteneur (`docker compose exec backend python scripts/cleanup_test_data.py --apply`).
- **Index vectoriel** : `GET /admin/vector-sync/status`, `POST /admin/vector-sync/run` (ou bouton « Synchroniser maintenant »).
- **Rétention** : cron quotidien sur `POST /admin/cleanup-sessions`.
