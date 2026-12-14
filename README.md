# SmartCampus AI – Plateforme d'orientation IIT / ISB (Backend, LLM, Frontend)

**SmartCampus AI** est l'assistant d'orientation et d'admission de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business) de Sfax. Le dépôt contient :

- le **backend FastAPI** : catalogue académique, sessions visiteurs, conversations, authentification et rôles, candidatures, pièces justificatives, équivalences, entretiens et administration ;
- l'**assistant conversationnel** : LLM local via **Ollama**, RAG sur les documents officiels IIT / ISB, compréhension du **français, de la derja tunisienne (graphie arabe) et de l'Arabizi**, réponses en flux (streaming), **mode visiteur** et **mode étudiant** (entretien d'orientation, entretien de compétences) ;
- la **gestion des documents officiels** (dépôt, extraction du texte, publication) et une **base vectorielle** synchronisée avec PostgreSQL ;
- la **préinscription** : pré-analyse des équivalences, créneaux d'entretien réservables, confirmations et rappels ;
- le **dossier candidat** : lecture des relevés de notes, comparaison matière par matière avec la formation visée, rapport d'équivalence (à examiner / validé / refusé), entretien de compétences adaptatif comparé aux critères de chaque formation ;
- un **agent LangGraph** qui choisit l'outil de chaque message avec le LLM et peut préparer une préinscription ou une réservation, exécutée seulement après confirmation du candidat ;
- le **modèle fine-tuné** `smartcampus-derja-qwen3-4b` (Qwen3-4B, QLoRA) et son pipeline d'entraînement Google Colab (`notebooks/colab_training/`) ;
- le **frontend Next.js** (`frontend/`).

> **Orchestration** : chaque message passe par l'agent LangGraph (`app/agent_graph.py`). Un premier appel à Qwen choisit l'outil parmi 7 (`rag`, `orientation`, `competence`, `equivalence`, `preinscription`, `booking`, `human_handoff`), avec une sortie JSON contrainte. Python vérifie ensuite que l'outil est autorisé et que la confiance est suffisante. Pour l'outil `rag`, un second graphe LangGraph (`app/rag_pipeline.py`) fait la compréhension (second appel à Qwen), la recherche pgvector et prépare la génération. Le routage par règles (`app/agent.py`) ne sert plus qu'en secours. Détails : [docs/architecture_agent.md](docs/architecture_agent.md).

## État actuel du projet (14/12/2026)

| Domaine | État | Mesure ou remarque |
|---|---|---|
| RAG sur documents officiels | ✅ En service | 44 fiches IIT/ISB collectées le 12/12/2026, recherche dense pgvector ; 36/39 sur l'évaluation finale, aucun chiffre inventé |
| Compréhension (Qwen) | ✅ | Intention et entités : 58/60 et 55/60 sur le jeu de dev ; hit@3 0,955 |
| Agent et routage LLM | ✅ | Bon outil choisi pour 52 messages sur 54 du jeu de dev ; outils et sources configurables par API |
| Préinscription, soumission et réservation par l'agent | ✅ | Récapitulatif, puis confirmation explicite ; actions extraites 9/9 |
| Relevés de notes, équivalence matière par matière | ✅ partiel | Pas d'OCR pour les scans ; référentiel des matières (`courses`) incomplet |
| Banque de questions, critères, entretien de compétences | ✅ | Aucun critère de formation n'est saisi par défaut |
| Tests backend | ✅ | 302 tests réussis |
| Tests du pipeline de fine-tuning | ⚠️ | 74 réussis, 6 en échec (comparaison des datasets versionnés avec le corpus reconstruit), 2 ignorés |

**Limites connues**
- **Corpus non vérifié** : les 44 fiches sont au statut `non_verifie`. Elles viennent des sites officiels, mais n'ont pas été relues une à une. Les réponses l'indiquent.
- **Routage détourné par l'orientation** : à l'ouverture d'une conversation, un candidat dont l'orientation n'est pas finie reçoit la question « Quelle est ta section au bac ? ». Cette question détourne le routeur : « Je veux soumettre mon dossier » part alors vers l'orientation, 3 fois sur 3 en mesure. Non corrigé.
- **Préinscription en arabizi** : « nheb netsajel fi licence … » n'est pas toujours reconnue comme une préinscription.
- **Un seul message à la fois** : Ollama traite une requête à la fois. Si deux messages arrivent ensemble, le routeur peut dépasser son délai de 8 s ; le secours par règles prend alors le relais.
- **Relevés et équivalences** : aucun OCR n'est installé pour les relevés scannés, et les seuils de comparaison n'ont pas été calibrés sur de vrais relevés.

---

## 1. Architecture & Technologies

| Domaine | Technologies |
|---|---|
| API | Python 3.12+ (testé sur 3.12 en Docker et 3.14 en local), FastAPI, Pydantic v2 |
| Base de données | PostgreSQL 16 avec pgvector (port 5433), SQLAlchemy 2.0, Alembic (migrations 001 → 010), Psycopg 3 |
| Sécurité | JWT HS256 (rôle relu en base à chaque requête), Argon2id, sessions visiteurs par jeton opaque (SHA-256), limiteur de débit (mémoire ou Redis), en-têtes de sécurité |
| LLM | Ollama : `smartcampus-derja-qwen3-4b` (fine-tuné) avec repli `gemma3:1b`, puis moteur de règles déterministe ; Server-Sent Events |
| RAG | **Dense uniquement** : embeddings `qwen3-embedding:0.6b` stockés dans PostgreSQL avec **pgvector** (index HNSW), recherche par similarité cosinus ; aucune recherche lexicale ni fusion |
| Documents | Extraction PDF / DOCX / HTML / TXT sans dépendance externe, stockage disque contrôlé |
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS, Vitest |
| Orchestration | LangGraph : graphe de l'agent (routeur LLM, 17 nœuds) et pipeline RAG |
| Fine-tuning | Google Colab, Transformers + PEFT (QLoRA NF4), export GGUF via llama.cpp |
| Conteneurs | Docker Compose : API, frontend, Redis (+ PostgreSQL optionnelle) |

### Vue d'ensemble

- Le **frontend Next.js** (port 3000) sert les visiteurs, les candidats et le personnel ; il appelle l'API en REST et en flux SSE.
- L'**API FastAPI** (port 8000) transmet chaque message à l'**agent LangGraph** (`app/agent_graph.py`). Son routeur LLM choisit l'outil : RAG, orientation, entretien de compétences, équivalence, préinscription, rendez-vous ou transmission à un responsable.
- Le **RAG** interroge la base vectorielle (table `document_chunks`) et le modèle fine-tuné servi par **Ollama** (port 11434), qui fournit aussi les embeddings.
- Les données sont dans **PostgreSQL** (port 5433), les fichiers déposés dans `storage/`, et **Redis** sert au rate limiting.

### Structure du dépôt

```
app/
  main.py                 Application, en-têtes de sécurité, démarrage (indexation, rappels)
  agent_graph.py          Agent LangGraph : contexte, routeur LLM (ToolDecision), outils, reprises, validation humaine
  agent_config.py         Catalogue des outils, outils et sources configurables
  agent_actions.py        Préinscription, soumission, réservation et annulation par l'agent (récapitulatif, confirmation)
  agent.py                Plan du tour ; routage par règles en secours
  orientation.py          Mode visiteur / mode étudiant, entretien d'orientation, recommandations
  competence.py           Entretien de compétences adaptatif, critères par formation, rapport
  transcripts.py          Lecture des matières d'un relevé de notes
  subject_matching.py     Comparaison matière par matière avec la formation visée
  understanding.py        Compréhension par Qwen : intention, langue, formations, établissement
  facts.py                Faits sourcés (frais, durées, prérequis) et contrôle des valeurs
  services_llm.py         Client Ollama, prompts, RAG, repli déterministe, streaming, contrôles de sortie
  llm_nlu.py              Compréhension FR/derja/Arabizi par règles (secours de Qwen), contrôles
  rag_pipeline.py         Pipeline RAG LangGraph : compréhension, validation, recherche vectorielle dense (pgvector)
  text_extraction.py      Extraction PDF / DOCX / HTML / TXT
  embeddings.py           Découpage en extraits et embeddings denses (Ollama ; hachage local pour les tests)
  vector_store.py         Base vectorielle et recherche sémantique
  doc_sync.py             Détection des changements, indexation, erreurs et relances
  storage.py              Enregistrement sécurisé des fichiers
  equivalence_analysis.py Pré-analyse des équivalences par règles
  scheduling.py           Créneaux et réservation d'entretien
  notifications.py        Confirmations, rappels, historique du dossier
  routers/                Routes : auth, sessions, conversations, programs, applications, llm,
                          official_documents, candidate_services, admin, dashboard,
                          agent, transcripts, competence_admin
alembic/versions/         Migrations 001 à 010
db/                       setup.sql (base), seed.py (catalogue officiel et comptes de démonstration)
data/                     corpus_rag_iit_isb.json (44 fiches officielles), sources_officielles/ (pages
                          récupérées sur iit.tn et isb.tn le 12/12/2026), jeux de dev et d'évaluation
frontend/                 Application Next.js
notebooks/colab_training/ Pipeline de fine-tuning (notebooks 01-07, datasets, benchmark)
scripts/                  Mesures (routing_benchmark.py, understanding_benchmark.py, rag_pipeline_benchmark.py,
                          embedding_model_compare.py…), build_corpus_officiel.py, cleanup_test_data.py
reports/                  Rapports de mesure (routage, compréhension, RAG, embeddings, réextraction)
tests/                    Tests pytest du backend
docs/                     ARCHITECTURE.md (flux, données, sécurité), architecture_agent.md (agent et routage),
                          dossier_competences.md (tâches 10-18), evaluation.md, verification_corpus_sites.md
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
- Recherche vectorielle (§ 7) : `EMBEDDING_BACKEND=ollama` (`qwen3-embedding:0.6b`), PostgreSQL avec pgvector (`pgvector/pgvector:pg16`)

### Étape 4 : Modèles Ollama
```powershell
ollama pull gemma3:1b             # modèle de repli
ollama pull qwen3-embedding:0.6b  # embeddings (639 Mo), EMBEDDING_BACKEND=ollama (voir « Embeddings »)
# Modèle fine-tuné : GGUF produit par le notebook 07 (voir § 9)
python notebooks/colab_training/tools/evaluate_ollama.py --help
```

### Étape 5 : Base de données
```powershell
python -m alembic upgrade head    # migrations 001 à 010
python -m db.seed                 # catalogue officiel IIT / ISB, conditions, tarifs, comptes de démonstration
```
Au premier démarrage, l'API importe aussi les 44 documents officiels dans la table `official_documents` et les indexe dans la base vectorielle (quelques secondes).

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
# Backend (base PostgreSQL smartcampus_test) : 302 tests, tous réussis (14/12/2026)
$env:TEST_DATABASE_URL="postgresql+psycopg://smartcampus:smartcampus@127.0.0.1:5433/smartcampus_test"
python -m pytest -q

# Frontend : 24 tests (Vitest), typage et lint
cd frontend; npx vitest run; npx tsc --noEmit; npx eslint src

# Pipeline de fine-tuning : 74 réussis, 6 en échec, 2 ignorés, sans GPU
cd notebooks\colab_training; python -m pytest -q
```

Les 6 échecs du pipeline de fine-tuning (`test_committed_v2x_matches_build`) viennent du corpus reconstruit le 12/12/2026 : les datasets versionnés ne correspondent plus à ce que le script de construction produit aujourd'hui. Les datasets versionnés n'ont volontairement pas été modifiés.

Les tests n'appellent jamais le vrai Ollama (réponses simulées) et utilisent un dossier temporaire pour les fichiers déposés. Ils forcent `LLM_MODEL_CHOICE=default` et `EMBEDDING_BACKEND=local`.

| Fichier | Couverture |
|---|---|
| `test_flow.py`, `test_concurrency.py`, `test_security*.py` | Sessions visiteurs, rattachement atomique (`FOR UPDATE`), JWT, rôles, rate limiting |
| `test_candidatures_documents.py`, `test_academic_advanced.py` | Candidatures, pièces, équivalences, entretiens |
| `test_llm_*.py` | Choix du modèle et repli, streaming SSE, compréhension FR / derja / Arabizi, contrôles de sortie |
| `test_orientation.py` | Mode visiteur / étudiant, entretien d'orientation, recommandations |
| `test_socle_technique.py` | Documents officiels, extraction, embeddings, base vectorielle, synchronisation, créneaux, compétences, agent |
| `test_security_audit.py` | Accès aux fichiers d'autrui, dépôts limités et contrôlés, fichiers servis sans exécution, permissions |
| `test_finalisation.py` | Confirmations, rappels, historique, base vectorielle pgvector, script de nettoyage |
| `test_rag_pipeline.py`, `test_understanding_qwen.py`, `test_facts.py`, `test_reply_sources.py` | Pipeline RAG, compréhension par Qwen, faits sourcés, références des documents |
| `test_dossier_agent_competences.py` | Relevés, comparaison matière par matière, décision d'équivalence, banque et critères, entretien adaptatif, préinscription et réservation par l'agent |

Contrôles réels (vrai modèle) :
- `scripts/routing_benchmark.py` : choix de l'outil par le routeur ;
- `scripts/understanding_benchmark.py` : compréhension ;
- `scripts/rag_pipeline_benchmark.py` : recherche ;
- `scripts/llm_quality_check.py` : qualité des réponses.

---

## 4. Sécurité

### Authentification et rôles
- **Rôle relu en base** à chaque requête protégée (jamais déduit du JWT) ; Argon2id avec rehash adaptatif.
- **Rôles** : `candidat`, `responsable_academique_iit`, `responsable_academique_isb` (périmètre de leur établissement), `responsable_entretien`, `direction`, `admin`.
- **Rattachement de session** : verrouillage pessimiste PostgreSQL, rattachement immuable, conversations d'un tiers refusées (404).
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
| `GET` | `/applications/{id}/history` | Propriétaire / Staff | Historique des statuts |
| `POST` | `/applications/{id}/documents/upload` · `GET /documents/{id}/file` | Propriétaire / Staff | Dépôt et téléchargement réels des pièces |
| `POST` | `/documents/{id}/versions/upload` | Propriétaire | Nouvelle version d'une pièce |
| `POST/GET` | `/equivalences` · `POST /equivalences/pre-analysis` | Candidat / Staff | Demandes d'équivalence avec pré-analyse |
| `POST/GET/DELETE` | `/interview-slots` | Resp. entretien / Admin (création) · Candidat (lecture) | Créneaux d'entretien |
| `POST` | `/applications/{id}/interview/book` · `/interview/cancel` | Candidat | Réservation et annulation (≥ 24 h avant) |
| `POST/GET` | `/applications/{id}/interview` · `/interview/result` | Resp. entretien / Admin | Programmation manuelle et résultat du jury |
| `GET` | `/users/me/notifications` | Candidat | Confirmations, rappels, annulations, statut |
| `GET` · `POST` | `/admin/notifications` · `/admin/notifications/dispatch` | Resp. entretien / Admin | Journal d'envoi, envoi des rappels échus |
| `GET/POST` | `/users/me/academic-profile` · `/users/me/orientation` | Candidat | Profil académique et avancement de l'entretien d'orientation |
| `POST/GET` | `/users/me/competence-assessment/start` · `/answer` · `GET /users/me/competence-assessment` · `/users/me/competence-report` | Candidat | Entretien de compétences, progression et rapport |
| `GET/POST/PATCH/DELETE` | `/competence/questions` · `/competence/criteria` · `/competence/labels` | Staff (écriture : admin, resp. entretien, resp. académique) | Banque de questions et critères par formation |
| `POST/GET` | `/documents/{id}/transcript` · `/transcripts/{id}` · `PUT /transcripts/{id}/subjects` | Propriétaire / Staff | Lecture d'un relevé de notes et correction par le candidat |
| `POST` | `/equivalences/{id}/subject-analysis` | Propriétaire / Staff | Comparaison matière par matière rattachée à la demande |
| `GET/PATCH/DELETE` | `/agent/tools` · `/agent/sources` · `/agent/decisions` · `/agent/reviews` | Admin / Staff | Outils et sources de l'agent, journal des décisions, demandes à valider |
| `GET` | `/official-documents` · `/official-documents/{slug}` | Public (publiés) / Staff | Documents officiels du RAG |
| `POST/PATCH/DELETE` | `/official-documents` · `/upload` · `/{slug}` · `/{slug}/publish` · `/unpublish` | Admin | Gestion et publication |
| `GET` | `/official-documents/{slug}/chunks` · `/file` | Admin | Extraits indexés, fichier source |
| `GET` | `/rag/search?q=` | Clé / connecté / session | Recherche sémantique |
| `GET` · `POST` | `/admin/vector-sync/status` · `/admin/vector-sync/run` | Admin | État de l'index, synchronisation immédiate |
| `POST` | `/llm/chat` · `/llm/chat/stream` · `GET /llm/health` · `/llm/models` · `/llm/evaluations/*` | Clé / connecté | Accès direct au LLM et évaluation |
| `GET` | `/dashboard/stats` | Staff | Tableau de bord (entonnoir, IIT vs ISB) |
| `GET/POST/PATCH` | `/admin/users` · `/admin/roles` · `/admin/sync-logs` · `/admin/cleanup-sessions` | Admin | Administration |

---

## 6. Assistant conversationnel

### Modes et orchestration

Pour chaque message, l'agent LangGraph (`app/agent_graph.py`) suit ces étapes :

1. **Contexte** : il vérifie le statut réel de l'utilisateur (JWT candidat et conversation rattachée à son compte), les outils autorisés pour ce mode et l'outil du tour précédent.
2. **État en cours** : un QCM en cours, ou une action qui attend un choix ou un « oui », reçoit le message sans passer par le routeur.
3. **Routeur** (premier appel à Qwen) : il renvoie `{tool, confidence, needs_human, reason}` en JSON contraint, avec seulement les outils autorisés.
4. **Contrôle Python** : si l'outil n'est pas autorisé ou si la confiance est inférieure à 0,5, c'est le RAG qui répond. Si Qwen est injoignable, l'agent fait deux essais, puis passe au routage par règles.
5. **Exécution de l'outil**, puis journalisation de la décision (`agent_decisions`).

| Outil | Visiteur | Étudiant |
|---|---|---|
| `rag` | Réponse sourcée | Réponse sourcée ; l'entretien d'orientation reprend après |
| `orientation` | 2 à 3 formations selon le profil décrit | Entretien d'orientation, puis licences recommandées |
| `competence` | — | Entretien adaptatif, puis rapport comparé aux critères |
| `equivalence` | Procédure | Suivi des demandes et des rapports |
| `preinscription` | — | Créer, soumettre ou consulter son dossier, après confirmation |
| `booking` | Procédure | Réserver ou annuler un créneau, après confirmation |
| `human_handoff` | Transmission à un responsable (`agent_reviews`) | Idem |

Mesure du routeur sur `data/eval_dev_routing.json` (54 messages en français, derja, arabizi et anglais) : bon outil pour 52 messages sur 54, aucune transmission à tort vers un humain, 3,0 s de latence médiane.

Autres ordres essayés puis retirés :

| Architecture | Bon outil choisi |
|---|---|
| Routeur, puis compréhension dans le RAG (actuelle) | 46/48 |
| Compréhension avant le routeur | 43/48 |
| Routage et compréhension en un seul appel | 28/48 |

- **Visiteur** : aucune question sur son parcours ; une courte invitation à créer un compte suit chaque réponse.
- **Étudiant** : entretien d'orientation (7 questions, une à la fois, sans répétition, profil enregistré), puis 2 à 3 licences justifiées et sourcées ; « test de compétences » lance l'entretien de compétences (rapport par compétence, indicatif).
- Les outils hors RAG répondent **sans appel au modèle** (instantané, aucune invention).

### Traitement d'une question (pipeline RAG dense)

Le pipeline (`app/rag_pipeline.py`) est orchestré par **LangGraph** : chaque étape est un nœud, et des routes conditionnelles évitent les étapes inutiles.

0. **Compréhension par Qwen** (`app/understanding.py`, mode actuel `NLU_ENGINE=qwen`) : intention (15 possibles), langue, formations visées, déjà faites ou suivies, établissement, et question reformulée en français, en JSON contraint. Les étapes 1 et 2 ci-dessous ne servent plus qu'en secours (`NLU_ENGINE=rules`) et dans les tests.
1. **NLU par règles** (`app/llm_nlu.py`, instantané) : langue (FR / derja / Arabizi), intentions, formations citées, établissement, fautes de frappe, suivi de l'historique, et rôle de chaque formation citée :
   - formation **terminée** (« kamalt prepa », « j'ai fini ma licence ») ;
   - formation **actuelle** (« je suis en prépa », « ena fi prepa ») ;
   - formation **antérieure** (« après la prépa ») ;
   - formation **souhaitée** (« n7eb cycle ingénieur »).
2. **NLU par LLM**, seulement si les règles sont incertaines : un parcours est cité, mais aucune formation visée n'est reconnue. Le modèle déjà chargé renvoie un JSON (température 0, délai de 8 s au plus). Sur le jeu d'évaluation, cela concerne 3 questions sur 77.
3. **Validation et query builder** : seules les valeurs vérifiables sont gardées (intentions connues, fiches du corpus, établissement cohérent avec le parcours). Le parcours sert de contexte et n'est jamais le sujet de la réponse. Une requête de recherche enrichie est construite.
4. **Routage** : question vague → demande de précision (sans modèle) ; question sur l'offre → catalogue ; sinon recherche.
5. **Recherche vectorielle dense** (12/12/2026) : la question, et sa reformulation française par Qwen, est encodée par `qwen3-embedding:0.6b` (le même modèle que les extraits), puis les extraits les plus proches sont trouvés dans PostgreSQL par **similarité cosinus** (opérateur `<=>` de pgvector, index HNSW). Il n'y a ni BM25, ni recherche lexicale, ni fusion ou combinaison de scores.
   - **Formation identifiée** : **filtre de métadonnées**. La recherche ne compare que sa fiche, le document général de l'intention (frais, procédure, bourses) et les fiches rattachées. La fiche et le document général sont toujours transmis.
   - **Sinon** : recherche sur tout le corpus, filtrée par l'établissement s'il est connu.
   - Un alias d'un seul mot courant (« réseaux », « industrie », « finance ») sans niveau d'études n'est qu'un indice : la recherche se fait alors sans filtre.
6. **Passages** : les extraits sont regroupés par document, dans l'ordre de similarité. Le parcours déjà fait est écarté. Le contexte est limité à `RAG_CONTEXT_CHARS`, car le modèle tourne avec `num_ctx = 2048`.
7. **Génération** (`app/services_llm.py`) : les passages et leurs sources officielles sont transmis à Qwen. L'appel Ollama se fait en réponse complète ou en flux, avec repli sur le modèle par défaut puis sur le moteur de règles. Si le pipeline échoue, une recherche vectorielle directe est faite dans pgvector.
8. **Contrôles de sortie** : sigles IIT / ISB, points demandés manquants complétés depuis les fiches, montants et sources non fournis signalés, liens inventés remplacés, réserve « tarifs indicatifs ».

Benchmark avant / après (`python -X utf8 scripts/rag_pipeline_benchmark.py`) sur `data/eval_rag_pipeline.json`, 77 questions : cas difficiles (parcours terminé / souhaité, suivi, paraphrases, fautes de frappe) et les 44 questions des embeddings.

| Mesure (ancienne architecture, avant le RAG dense) | Sélection d'origine | Pipeline hybride |
|---|---|---|
| hit@1 / hit@3 | 0,667 / 0,773 | **0,827 / 0,867** |
| MRR | 0,716 | **0,844** |
| Mauvaise fiche en 1re position | 5 | **0** |
| Parcours terminé reconnu | 5 / 8 | **8 / 8** |
| Appels LLM pour la compréhension | 0 | 3 (sur 77) |
| Latence de la recherche (hors génération) | 4 ms | 29 ms sans appel LLM, environ 1 s avec |

Aucune question n'est moins bien classée qu'avant. Rapports : `reports/rag_pipeline_avant.json`, `reports/rag_pipeline_apres.json`.

**Mesures actuelles** (compréhension Qwen et recherche dense pgvector, corpus réextrait ; détails dans [docs/evaluation.md](docs/evaluation.md)) :

| Mesure | Résultat |
|---|---|
| Intention / entités, dev (60) | 58 / 55 |
| hit@1 / hit@3 / MRR, dev (60) | 0,932 / 0,955 / 0,943 |
| Jeu factuel (37) | 36/37, aucun chiffre inventé |
| **Évaluation finale (39 questions, jamais utilisées pour régler)** | **36/39**, aucun chiffre inventé |

Chaque réponse renvoie ses `sources` (document, URL, statut de vérification). Sans passage fiable ni fait officiel, l'API répond explicitement que l'information n'est pas disponible, sans appeler le modèle, et propose de transmettre la question à un humain (`next_action = escalate_human`).

### Configuration

| Variable | Valeur recommandée | Rôle |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Serveur Ollama |
| `LLM_MODEL_CHOICE` / `OLLAMA_FINETUNED_MODEL` | `finetuned` / `smartcampus-derja-qwen3-4b` | Modèle fine-tuné (repli `OLLAMA_MODEL`) |
| `OLLAMA_THINK` | `false` | Mode réflexion de Qwen3 désactivé (63 s → 6 s par réponse) |
| `OLLAMA_KEEP_ALIVE` | `30m` | Modèle gardé en mémoire |
| `LLM_COMPACT_NUM_CTX` / `LLM_COMPACT_MAX_TOKENS` | `2048` / `512` | Contexte réduit : +38 % de vitesse mesuré |
| `LLM_FALLBACK_ENABLED` | `true` | Moteur de règles si Ollama est indisponible |
| `RAG_PIPELINE` | `graph` | Pipeline LangGraph, recherche vectorielle dense (pgvector) |
| `NLU_LLM_MODE` / `NLU_LLM_TIMEOUT_SECONDS` | `auto` / `8` | Analyse par le LLM seulement si les règles sont incertaines (`off`, `always`) |
| `RAG_CANDIDATES_K` / `RAG_CONTEXT_CHARS` | `8` / `1100` | Extraits renvoyés par la recherche vectorielle / taille maximale des passages transmis |
| `NLU_ENGINE` | `qwen` | Compréhension par Qwen (`rules` : règles seules) |
| `AGENT_ROUTER` / `AGENT_ROUTER_TIMEOUT_SECONDS` / `AGENT_ROUTER_MIN_CONFIDENCE` | `auto` / `8` / `0.5` | Routeur LLM de l'agent (`rules` : routage par règles) |

Qualité réelle (13 questions, modèle fine-tuné) : 13/13 contrôles réussis, premier morceau affiché en 0,3 à 0,7 s. Détails : `reports/AMELIORATIONS_LLM_SANS_REENTRAINEMENT.md`.

---

## 7. Documents officiels et base vectorielle

Chaîne de traitement : dépôt ou saisie par l'administrateur → `storage.py` (contrôles, SHA-256) → `text_extraction.py` (texte extrait) → `official_documents` → `doc_sync.py` (tâche en file si l'empreinte change) → `embeddings.py` (découpage et vecteurs) → `document_chunks` → `vector_store.py` (recherche cosinus).

- **Publication** : seuls les documents publiés alimentent le chatbot et la recherche ; dépublier ou supprimer retire aussi les extraits.
- **Détection des changements** : empreinte du contenu ≠ empreinte indexée → réindexation ; un changement de modèle d'embeddings est détecté et entraîne une réindexation complète.
- **Automatisation** : chaque modification par l'API déclenche l'indexation en arrière-plan ; au démarrage, les changements sont détectés et traités ; un verrou PostgreSQL évite les traitements concurrents entre workers.
- **Erreurs** : statut `failed` avec message, relance jusqu'à `VECTOR_SYNC_MAX_ATTEMPTS` (3), tâches dépassées par une version plus récente ignorées, journal `sync_logs`.

### Embeddings

**Modèle retenu : `qwen3-embedding:0.6b` (Ollama, CPU), `EMBEDDING_BACKEND=ollama` (T-093).** Cinq modèles ont été comparés sur `data/eval_dev_retrieval.json` (44 questions de développement : 10 en derja arabe, 8 Arabizi, 8 français, 4 anglais, 6 mixtes, 8 sans réponse dans les documents ; aucune ne recoupe les 39 questions d'évaluation finale) avec `python -X utf8 scripts/embedding_model_compare.py` (rapport `reports/embeddings_compare_etape2.json`). La priorité était la derja en graphie arabe, où l'ancien modèle échouait presque toujours : le rappel@5 (part des bonnes fiches présentes dans les 5 premiers résultats) y est de 0,10 avec `nomic-embed-text`, contre 0,95 avec `qwen3-embedding:0.6b`. Ce dernier a le meilleur rappel global, sans perte en Arabizi, en français ni en anglais, et la meilleure séparation entre questions avec et sans réponse (AUC 0,90). `multilingual-e5-large-instruct` fait jeu égal en derja, mais il encode une requête 4 à 5 fois plus lentement (1 s contre 225 ms) et demande une pile `transformers` en plus d'Ollama. `bge-m3` est le meilleur second choix (0,75 en derja, 73 ms). La concaténation avec l'index local n'améliore plus rien avec `qwen3-embedding` : le mode `hybrid` n'est donc plus recommandé. Le modèle tourne sur CPU (`OLLAMA_EMBED_USE_GPU=false`), ce qui laisse les 4 Go de VRAM au modèle de chat.

| Modèle (Ollama sauf mention) | Derja arabe R@5 / MRR | Arabizi | Français | Anglais | Mixte | Tout | AUC avec/sans réponse | Dim. | Latence requête | Mémoire |
|---|---|---|---|---|---|---|---|---|---|---|
| `nomic-embed-text` (ancien) | 0,10 / 0,10 | 1,00 / 0,88 | 1,00 / 0,88 | 1,00 / 1,00 | 1,00 / 1,00 | 0,75 / 0,69 | 0,64 | 768 | 58 ms | 372 Mo |
| hybride local + `nomic-embed-text` (ancien défaut) | 0,10 / 0,09 | 1,00 / 1,00 | 1,00 / 1,00 | 1,00 / 1,00 | 1,00 / 0,92 | 0,75 / 0,73 | 0,73 | 1280 | 58 ms | 372 Mo |
| `bge-m3` | 0,75 / 0,78 | 0,94 / 0,81 | 1,00 / 0,94 | 1,00 / 1,00 | 1,00 / 1,00 | 0,92 / 0,88 | 0,88 | 1024 | 73 ms | 1,19 Go |
| **`qwen3-embedding:0.6b`** | **0,95 / 0,90** | 1,00 / 0,88 | 1,00 / 1,00 | 1,00 / 1,00 | 1,00 / 0,89 | **0,99 / 0,93** | **0,90** | 1024 | 225 ms | 1,18 Go |
| `nomic-embed-text-v2-moe` | 0,85 / 0,76 | 1,00 / 0,92 | 1,00 / 1,00 | 1,00 / 1,00 | 1,00 / 0,89 | 0,96 / 0,90 | 0,84 | 768 | 86 ms | 0,93 Go |
| `multilingual-e5-large-instruct` (transformers, CPU) | 0,95 / 0,86 | 1,00 / 0,88 | 1,00 / 0,94 | 1,00 / 1,00 | 1,00 / 1,00 | 0,99 / 0,92 | 0,86 | 1024 | 1059 ms | 0,84 Go |

Mesures du 11/12/2026 sur CPU ; VRAM utilisée : 0 pour tous. Le même modèle sert à l'index et aux requêtes. Pour les requêtes, `qwen3-embedding` reçoit une instruction de recherche (`app/embeddings.py`, `QWEN3_EMBED_TASK`) ; les passages sont encodés sans préfixe.

- **Version de l'index** : chaque vecteur de `document_chunks` porte le nom de son modèle (`embedding_model`) et sa dimension (`dimensions`). Un changement de modèle est détecté par `doc_sync.detect_changes`, qui réindexe tous les documents. Les vecteurs des modèles précédents restent dans la table, chacun avec son nom de modèle : la recherche ne lit que ceux du modèle configuré.
- **Stockage** : les vecteurs sont stockés dans une colonne `vector` de pgvector (migration `008_pgvector_dense_rag`, image `pgvector/pgvector:pg16`). La colonne n'a pas de dimension fixe. Un index HNSW partiel (`vector_cosine_ops`) est créé pour chaque modèle et chaque dimension, par exemple 1024 pour `qwen3-embedding:0.6b`.
- **Sans repli lexical** : si Ollama est indisponible, la recherche ne renvoie aucun extrait, et la réponse indique que l'information n'est pas disponible. L'index de hachage local n'est plus construit : il ne sert plus qu'aux tests.
- **Pas de seuil de score** : voir `docs/evaluation.md`. Le refus reste fondé sur le contenu (faits officiels, consigne « non indiqué dans les documents officiels »).
- Installation : `ollama pull qwen3-embedding:0.6b` (639 Mo).

Ancienne mesure (`data/eval_embeddings.json`, `scripts/embedding_eval.py`) : hybride local + nomic hit@1 0,886 / MRR 0,910. Ce jeu contient peu de derja en graphie arabe, ce qui explique pourquoi la faiblesse de `nomic-embed-text` y était invisible.

---

## 8. Préinscription, équivalences et entretiens

- **Candidature** : brouillon → soumission → examen → décision ; chaque changement est historisé (`/applications/{id}/history`) et notifié au candidat.
- **Pièces justificatives** : dépôt réel des fichiers, versions, vérification par les responsables.
- **Équivalences** : pré-analyse **par règles** (niveau habituel pour le diplôme d'origine, proximité de domaine, pays) jointe à chaque demande, avec avis indicatif (`favorable` / `a_examiner` / `defavorable`) ; la décision revient à la commission.
- **Relevés de notes** (`app/transcripts.py`) : la lecture d'un relevé déposé (`document_type=releve_notes`) donne la liste des matières (nom, note, crédits, heures, semestre). Des règles font la lecture ; si elles trouvent moins de 2 matières, Qwen relit le texte. Chaque valeur est vérifiée, et une valeur absente reste vide. Le candidat corrige ensuite la liste. Pour un scan sans texte, faute d'OCR, il la saisit lui-même.
- **Comparaison matière par matière** (`app/subject_matching.py`) : chaque matière exigée est classée `equivalente`, `partielle` ou `manquante`. Le classement tient compte de la similarité des intitulés (embeddings et mots communs), du volume et de la note. Le rapport donne aussi le taux de couverture et les matières manquantes. Il est rattaché à la demande d'équivalence, dont l'état devient `a_examiner`, puis `valide` ou `refuse` par décision humaine ; le candidat en est notifié.
- **Entretien de compétences** : les questions et les critères par formation sont en base (`competence_questions`, `competence_criteria`). Les compétences évaluées sont celles des formations demandées. La difficulté s'adapte aux réponses. Le rapport compare les scores aux critères et signale les réponses non évaluables de façon fiable.
- **Actions par l'agent** (`app/agent_actions.py`) : préinscription, soumission, réservation et annulation se font dans le chat. Rien n'est écrit sans un « oui » explicite après le récapitulatif ; chaque action est journalisée (`agent_actions`). Détails : [docs/dossier_competences.md](docs/dossier_competences.md).
- **Entretiens** : le responsable des entretiens ouvre des créneaux ; le candidat dont le dossier est soumis réserve lui-même (double réservation impossible) et peut annuler jusqu'à 24 h avant.
- **Confirmations et rappels** : confirmation immédiate, rappel `INTERVIEW_REMINDER_HOURS` (24 h) avant, message d'annulation ; dates affichées en **heure de Tunis** (`DISPLAY_TIMEZONE`). Canal `demo` : messages journalisés et visibles dans l'espace candidat (aucun e-mail réel n'est envoyé : pas de serveur SMTP configuré).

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
