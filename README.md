# SmartCampus AI – Plateforme d'orientation IIT / ISB (Backend, LLM, Frontend)

**SmartCampus AI** est l'assistant d'orientation et d'admission de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business) de Sfax. Le dépôt contient :

- le **backend FastAPI** : catalogue académique (formations, conditions d'admission, tarifs), sessions visiteurs, conversations, authentification, candidatures, entretiens et administration ;
- l'**assistant conversationnel** : LLM local via **Ollama**, RAG sur le corpus officiel IIT / ISB (41 documents), compréhension du **français, de la derja tunisienne (graphie arabe) et de l'Arabizi**, réponses en flux (streaming) ;
- le **modèle fine-tuné** `smartcampus-derja-qwen3-4b` (Qwen3-4B, QLoRA) et son pipeline d'entraînement Google Colab (`notebooks/colab_training/`) ;
- le **frontend Next.js** (`frontend/`).

---

## 0. État d'avancement (novembre 2026)

| Volet | État |
|---|---|
| Backend API (catalogue, sessions, auth, candidatures, entretiens, équivalences, tableau de bord) | ✅ Opérationnel |
| Frontend Next.js 16 / React 19 (visiteur, candidat, personnel) | ✅ Intégré ; le chat n'utilise pas encore les routes de streaming |
| Datasets de fine-tuning v1 → v2.3 (FR, derja, Arabizi, mixte) | ✅ v2.2 utilisé pour l'entraînement ; v2.3 (+104 exemples de clarification / hors sujet) prêt |
| Fine-tuning QLoRA de Qwen3-4B (Colab) + export GGUF Q4_K_M | ✅ Modèle `smartcampus-derja-qwen3-4b` installé dans Ollama |
| Benchmark comparatif (247 questions × 3 modèles) | ✅ Le fine-tuné est 1er (voir § 8) |
| Backend relié au modèle fine-tuné (`LLM_MODEL_CHOICE=finetuned`) | ✅ Avec repli automatique sur `OLLAMA_MODEL` |
| Améliorations sans réentraînement (ambiguïté + historique, grounding, sigles IIT/ISB, derja/Arabizi, prompt compact) | ✅ 13/13 questions de contrôle (6/13 avant) |
| Relecture native (derja / Arabizi) des réponses et des ajouts v2.3 | ⏳ À faire (`notebooks/colab_training/reports/benchmark_smartcampus_v1/revue_native/`) |
| Réentraînement sur v2.3 | ⏳ À faire sur Colab |
| Streaming côté frontend | ⏳ À brancher sur `/conversations/{id}/messages/stream` |

> L'orchestration LLM est écrite directement en Python (pas de LangChain / LangGraph) : `app/services_llm.py` et `app/llm_nlu.py`.

---

## 1. Architecture & Technologies

- **Langage & Framework** : Python 3.13 / 3.14, FastAPI
- **Base de données relationnelle** : PostgreSQL (port natif 5433, **hors Docker**)
- **ORM & Migrations** : SQLAlchemy 2.0, Alembic, Psycopg 3
- **Sécurité & Authentification** : JWT (HS256 avec validation stricte), Argon2id (hachage et rehash adaptatif), sessions visiteurs par jeton opaque (SHA-256)
- **Protection & Anti-Abus** : Limiteur de débit multi-niveaux (In-Memory avec repli automatique, et support Redis pour environnements multi-workers)
- **Observabilité & Fiabilité** : Middleware `X-Request-ID`, journalisation structurée d'audit, sondes de santé (`/health/live`, `/health/ready`)
- **Validation des données** : Pydantic v2 avec contraintes numériques strictes (alignées sur `Numeric(10, 2)` PostgreSQL) et validation des années universitaires
- **LLM** : Ollama local (`smartcampus-derja-qwen3-4b` fine-tuné, repli `gemma3:1b`), RAG sur `data/corpus_rag_iit_isb.json`, Server-Sent Events pour le streaming
- **Fine-tuning** : Google Colab, Transformers + PEFT (QLoRA NF4), export GGUF via llama.cpp
- **Frontend** : Next.js 16 (App Router), React 19, TypeScript

### Structure du dépôt

```
app/                      API FastAPI (routers, modèles, schémas, services)
  services_llm.py         Client Ollama, prompts, RAG, repli déterministe, streaming
  llm_nlu.py              Compréhension FR/derja/Arabizi, ambiguïté, recherche documentaire, contrôles de sortie
alembic/  db/             Migrations et données officielles (seed)
data/                     Corpus RAG officiel (41 documents) et questions SA-32
frontend/                 Application Next.js
notebooks/colab_training/ Pipeline de fine-tuning (notebooks 01-07, datasets, benchmark)
scripts/                  llm_quality_check.py (contrôle qualité réel du LLM)
reports/                  Rapports de qualité du LLM
tests/                    Tests pytest du backend
gguf/                     Modèles GGUF locaux (non versionnés)
```

---

## 2. Installation Locale (PostgreSQL Natif, Sans Docker)

> **Règle d'infrastructure** : La base de données PostgreSQL fonctionne **directement sur la machine hôte** (service natif Windows sur le port 5433). Elle n'est pas déployée sur Docker.

### Étape 1 : Initialisation de la base PostgreSQL
Exécutez le script d'initialisation en superutilisateur PostgreSQL (exécutable une seule fois) :
```powershell
psql -U postgres -h 127.0.0.1 -p 5433 -f db/setup.sql
```
Ce script crée de manière idempotente :
- L'utilisateur `smartcampus` avec le droit `CREATEDB`
- La base de données applicative `smartcampus`
- La base de données de test `smartcampus_test`

### Étape 2 : Environnement Python
```powershell
# Cloner / se placer dans le projet
git clone https://github.com/yo56325541/Smart-Campus-IA-.git
cd Smart-Campus-IA-

# Créer et activer l'environnement virtuel
python -m venv .venv
.venv\Scripts\Activate.ps1

# Installer les dépendances
python -m pip install -r requirements.txt
```

### Étape 3 : Configuration (.env)
Copiez le modèle de configuration :
```powershell
copy .env.example .env
```
Éditez le fichier `.env` pour définir vos secrets :
- `ENVIRONMENT=dev` (ou `production`)
- `DATABASE_URL=postgresql+psycopg://smartcampus:smartcampus@127.0.0.1:5433/smartcampus?connect_timeout=5`
- `JWT_SECRET` (clé aléatoire d'au moins 32 caractères)
- `ADMIN_PASSWORD` (mot de passe robuste d'au moins 12 caractères)
- LLM (voir § 6) : `OLLAMA_MODEL`, `LLM_MODEL_CHOICE`, `OLLAMA_FINETUNED_MODEL`, `OLLAMA_THINK=false`

### Étape 4 : Migrations de schéma (Alembic)
Appliquez les migrations vers la version la plus récente :
```powershell
python -m alembic upgrade head
```

### Étape 4b : Peuplement des données officielles (SA-14, SA-18)
Pour initialiser le catalogue complet (32 filières officielles IIT et ISB, 45 spécialités, conditions d'admission, tarifs réels et synchronisation des 41 documents RAG) :
```powershell
python -m db.seed
```

Pour revenir en arrière (rollback) si nécessaire :
```powershell
python -m alembic downgrade base
```

### Étape 5 : Lancement du serveur
```powershell
python -m uvicorn app.main:app --reload --port 8000
```
- Documentation Swagger interactive : http://127.0.0.1:8000/docs
- Sonde de vivacité : http://127.0.0.1:8000/health/live
- Sonde de préparation (vérification DB) : http://127.0.0.1:8000/health/ready

---

## 3. Exécution des Tests

Les tests s'exécutent sur la base PostgreSQL dédiée `smartcampus_test` :

```powershell
# Exécution complète de la suite de tests (118 tests - 100% passants)
$env:TEST_DATABASE_URL="postgresql+psycopg://smartcampus:smartcampus@127.0.0.1:5433/smartcampus_test"
python -m pytest -v

# Pipeline de fine-tuning (80 tests, sans GPU)
cd notebooks\colab_training; python -m pytest -q

# Exécution avec rapport de couverture de code
python -m pytest --cov=app --cov-report=term-missing
```

La suite de tests couvre :
1. Les flux nominaux visiteur → création conversation → inscription → rattachement (SA-29).
2. La concurrence réelle PostgreSQL (verrouillage de ligne `SELECT ... FOR UPDATE`, rattachement simultané par deux candidats, idempotence).
3. La sécurité JWT (tokens expirés, signatures corrompues, UUID invalides, rejet du rôle forgé).
4. Le blocage des comptes désactivés.
5. La protection du dernier administrateur actif contre la désactivation.
6. Le rate limiting multi-niveaux (IP, email, couple IP-email, Retry-After).
7. La validation des années académiques (ex: 2026-2027 validé, 2026-2028 refusé avec 422).
8. L'alignement numérique Pydantic / PostgreSQL `Numeric(10, 2)` (prévention des débordements).
9. La pagination au niveau SQL pour les utilisateurs admin et les conversations.
10. La purge des sessions anonymes expirées selon la politique de rétention.
11. Le service LLM : choix du modèle et repli, mode réflexion désactivé, streaming SSE (`tests/test_llm_streaming.py`).
12. La compréhension des questions : ambiguïté et historique, derja / Arabizi, recherche documentaire, sigles IIT/ISB, contrôle des montants, prompt compact (`tests/test_llm_nlu.py`, sans appel à Ollama).

Les tests forcent `LLM_MODEL_CHOICE=default` : ils ne dépendent pas du modèle choisi dans votre `.env`.

---

## 4. Sécurité & Invariants Métier

### A. Rattachement Atomique et Concurrence (SA-29)
- **Problème résolu** : Le rattachement d'une session visiteur à un compte candidat est protégé contre les conditions de course via un verrouillage pessimiste PostgreSQL (`SELECT ... FOR UPDATE`).
- **Immuabilité** : Une session déjà liée à un candidat ne peut jamais être réassignée à un autre compte (conflit `409`). L'appel répété par le même candidat est idempotent (`200`).
- **Cohérence session / conversation** : Il est impossible qu'une conversation appartienne à un candidat tandis que sa session visiteur resterait orpheline. L'accès aux conversations liées par un visiteur anonyme ou un tiers est strictement refusé.

### B. Authentification & Rôles Métier (Projet IA Générative 2026-2027)
- **Rôle authoritative** : Le rôle de l'utilisateur n'est jamais déduit du token JWT. Il est systématiquement relu en base de données pour chaque requête protégée.
- **Argon2id** : Hachage sécurisé des mots de passe avec vérification automatique de l'opportunité de rehash (`check_needs_rehash`) lors d'une authentification réussie si les paramètres de sécurité sont modifiés.
- **Matrice des Rôles Spécifiques** :
  1. `responsable_academique_iit` : Supervise les informations et recommandations concernant les formations IIT, vérifie la cohérence de l'orientation, consulte les résultats QCM, valide les recommandations et gère les programmes IIT.
  2. `responsable_academique_isb` : Supervise les informations et recommandations concernant les formations ISB, vérifie la cohérence de l'orientation, consulte les résultats QCM, valide les recommandations et gère les programmes ISB.
  3. `responsable_entretien` : Organise et réalise les entretiens des candidats préinscrits, consulte les QCM et profils, valide les créneaux, saisit les résultats et notes du jury.
  4. `direction` : Supervise globalement le processus d'orientation, de préinscription et de conversion (entonnoir de conversion, comparatif IIT vs ISB, formations les plus demandées, dossiers en attente).
  5. `admin` : Supervise et administre l'ensemble du système et des utilisateurs.
  6. `candidat` : Espace candidat, formulaires de candidatures, pièces justificatives et suivi des entretiens.

- **Comptes de Démonstration Pré-alimentés (`Password123!`)** :
  - `admin@smartcampus.tn` (Admin)
  - `resp.iit@smartcampus.tn` (Responsable Académique IIT)
  - `resp.isb@smartcampus.tn` (Responsable Académique ISB)
  - `resp.entretien@smartcampus.tn` (Responsable Entretiens)
  - `direction@smartcampus.tn` (Direction Générale)
  - `candidat.demo@smartcampus.tn` (Candidat démo)

### C. Rate Limiting & Anti Brute-Force
- Limiteur glissant protégeant contre le password spraying et les attaques distribuées sur un compte cible.
- Support natif Redis via `REDIS_URL` pour les déploiements multi-instances, avec repli thread-safe en mémoire en environnement de développement.
- Prise en charge des reverse proxies de confiance (`TRUSTED_PROXIES` et `X-Forwarded-For`).

### D. Durée de Vie des Sessions & Rétention
- Expiration glissante de 24h bornée par une durée de vie absolue maximale de 30 jours (`SESSION_MAX_TTL_DAYS`).
- Endpoint d'administration `POST /admin/cleanup-sessions` et fonction de service pour purger les sessions orphelines expirées au-delà de 7 jours.

---

## 5. Endpoints de l'API

| Méthode | Route | Rôle requis | Description |
|---|---|---|---|
| `GET` | `/health/live` | Public | Sonde de vivacité (liveness probe) |
| `GET` | `/health/ready` | Public | Sonde de préparation vérifiant la connexion PostgreSQL |
| `POST` | `/sessions` | Public | Crée une session anonyme (retourne jeton opaque) |
| `GET` | `/sessions/me` | Visiteur | Consulte l'état de la session |
| `POST` | `/sessions/link` | Candidat | Lie atomiquement la session au candidat connecté |
| `POST` | `/auth/register` | Public | Inscription candidat (protégée par rate limit IP) |
| `POST` | `/auth/login` | Public | Connexion JSON (anti brute-force, `Retry-After`) |
| `GET` | `/auth/me` | Connecté | Profil de l'utilisateur connecté |
| `GET` | `/conversations` | Visiteur / Candidat | Liste paginée des conversations (`limit`, `offset`) |
| `POST` | `/conversations` | Visiteur / Candidat | Crée une conversation (rattachement automatique) |
| `GET` | `/conversations/{id}` | Propriétaire | Récupère une conversation spécifique |
| `GET` | `/programs` | Public | Catalogue des formations (filtres et recherche) |
| `GET` | `/programs/{slug}` | Public | Détails d'une formation (conditions et tarifs) |
| `POST` | `/programs` | Admin | Ajout d'une formation |
| `PATCH` | `/programs/{slug}` | Admin | Modification d'une formation |
| `DELETE` | `/programs/{slug}` | Admin | Désactivation logique d'une formation |
| `GET` | `/programs/{slug}/admission-conditions` | Public | Liste ordonnée des conditions d'admission |
| `POST` | `/programs/{slug}/admission-conditions` | Admin | Ajout d'une condition d'admission |
| `PATCH` | `/admission-conditions/{id}` | Admin | Mise à jour d'une condition |
| `DELETE` | `/admission-conditions/{id}` | Admin | Suppression d'une condition |
| `GET` | `/programs/{slug}/tariffs` | Public | Tarifs filtrés par année académique |
| `POST` | `/programs/{slug}/tariffs` | Admin | Ajout d'un tarif annuel |
| `PATCH` | `/tariffs/{id}` | Admin | Mise à jour d'un tarif |
| `DELETE` | `/tariffs/{id}` | Admin | Suppression d'un tarif |
| `GET` | `/admin/users` | Admin | Liste paginée des utilisateurs (`limit`, `offset`) |
| `POST` | `/admin/users` | Admin | Création d'un utilisateur par un admin (avec n'importe quel rôle) |
| `PATCH` | `/admin/users/{id}` | Admin | Activation/désactivation (protection dernier admin) |
| `GET` | `/admin/roles` | Admin | Liste exhaustive des rôles système, descriptions et permissions |
| `GET` | `/dashboard/stats` | Direction / Admin / Responsables | Tableau de bord décisionnel (KPI, entonnoir, comparatif IIT/ISB) |
| `POST` | `/admin/cleanup-sessions` | Admin | Purge des sessions anonymes expirées |
| `POST` | `/conversations/{id}/messages` | Propriétaire | Envoie un message et génère la réponse LLM (mémoire conversationnelle) |
| `POST` | `/conversations/{id}/messages/stream` | Propriétaire | Idem en flux SSE (`user_message`, `token`, `done`, `error`) |
| `POST` | `/llm/chat` | Clé `X-API-Key` ou connecté | Question directe au LLM (RAG, historique optionnel) |
| `POST` | `/llm/chat/stream` | Clé `X-API-Key` ou connecté | Idem en flux SSE (`token`, `done`, `error`) |
| `GET` | `/llm/health` | Public | Connectivité Ollama et disponibilité du modèle |
| `GET` | `/llm/models` | Clé / connecté | Modèles installés dans Ollama |
| `GET` | `/llm/evaluations/questions` | Clé / connecté | Les 19 questions d'évaluation SA-32 |
| `POST` | `/llm/evaluations/run` | Clé / connecté | Exécute l'évaluation SA-32 sur le modèle actif |
| `GET` | `/conversations/{id}/messages` | Propriétaire | Consulte l'historique complet des messages de la conversation |
| `POST` | `/applications` | Candidat | Dépôt d'un dossier de candidature pour un programme |
| `GET` | `/applications` | Candidat / Staff | Liste des candidatures (filtrée par candidat, ou par établissement IIT/ISB) |
| `GET` | `/applications/{id}` | Candidat / Staff | Consultation du détail d'un dossier de candidature |
| `PATCH` | `/applications/{id}` | Candidat / Admin | Mise à jour des notes d'une candidature |
| `PATCH` | `/applications/{id}/status` | Admin / Direction / Responsable | Validation/refus ou mise à jour de statut d'une candidature |
| `POST` | `/applications/{id}/documents` | Candidat | Dépôt d'un document justificatif (diplôme, CIN, etc.) |
| `GET` | `/applications/{id}/documents` | Candidat / Staff | Liste des documents d'une candidature |
| `PATCH` | `/documents/{id}/verify` | Admin / Resp. Académique | Validation de conformité d'une pièce justificative |
| `GET` | `/programs/{slug}/specialties` | Public | Liste des spécialités rattachées à une formation |
| `POST` | `/programs/{slug}/specialties` | Admin / Resp. Académique | Ajout d'une spécialité |
| `GET` | `/programs/{slug}/courses` | Public | Liste des matières enseignées (filtres semestre/spécialité) |
| `POST` | `/programs/{slug}/courses` | Admin / Resp. Académique | Ajout d'une matière enseignée |
| `GET` | `/users/me/academic-profile` | Candidat | Consultation de son profil académique détaillé |
| `POST` | `/users/me/academic-profile` | Candidat | Création ou mise à jour du profil académique |
| `POST` | `/equivalences` | Candidat | Dépôt d'une demande d'équivalence de diplôme |
| `GET` | `/equivalences` | Candidat / Staff | Liste des demandes d'équivalence |
| `PATCH` | `/equivalences/{id}/review` | Admin / Resp. Académique | Décision et validation d'une demande d'équivalence selon l'institution |
| `POST` | `/applications/{id}/interview` | Admin / Resp. Entretien | Programmation d'un rendez-vous d'entretien |
| `GET` | `/applications/{id}/interview` | Candidat / Staff | Consultation du rendez-vous d'entretien |
| `POST` | `/applications/{id}/interview/result` | Admin / Resp. Entretien | Enregistrement de l'évaluation et des notes du jury |
| `GET` | `/applications/{id}/interview/result` | Candidat / Staff | Consultation des résultats de l'entretien |
| `POST` | `/documents/{id}/versions` | Propriétaire | Dépôt d'une nouvelle version d'un document révisé |
| `GET` | `/documents/{id}/versions` | Propriétaire / Admin | Historique des versions d'un document |
| `POST` | `/documents/{id}/vector-sync` | Admin | Déclenchement du traitement automatique de vectorisation (RAG) |
| `GET` | `/admin/vector-sync-tasks` | Admin | Journal des traitements vectoriels de la base documentaire |
| `GET` | `/admin/sync-logs` | Admin | Journal de synchronisation et d'audit des données |
| `POST` | `/admin/sync-catalog` | Admin | Déclenchement de la synchronisation / seeding du catalogue |

---

## 6. Assistant conversationnel (LLM)

### Configuration (`.env`)

| Variable | Valeur actuelle | Rôle |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Serveur Ollama local |
| `OLLAMA_MODEL` | `gemma3:1b` | Modèle par défaut et de repli |
| `LLM_MODEL_CHOICE` | `finetuned` | `default` = `OLLAMA_MODEL` ; `finetuned` = `OLLAMA_FINETUNED_MODEL` |
| `OLLAMA_FINETUNED_MODEL` | `smartcampus-derja-qwen3-4b` | Modèle fine-tuné (GGUF fusionné, installé dans Ollama) |
| `LLM_FINETUNED_FALLBACK_TO_DEFAULT` | `true` | Repli sur `OLLAMA_MODEL` si le fine-tuné est absent, en erreur ou trop lent |
| `OLLAMA_THINK` | `false` | Désactive le mode réflexion de Qwen3 (63 s → 6 s par réponse mesuré) |
| `OLLAMA_KEEP_ALIVE` | `30m` | Garde le modèle en mémoire entre deux requêtes |
| `LLM_PROMPT_STYLE` | `auto` | Prompt compact d'entraînement pour le fine-tuné, prompt de production sinon |
| `LLM_COMPACT_MAX_TOKENS` | `512` | Longueur maximale des réponses avec le prompt compact |
| `LLM_FALLBACK_ENABLED` | `true` | Moteur de règles déterministe si Ollama est indisponible |

Pour revenir à l'ancien modèle : `LLM_MODEL_CHOICE=default`, puis redémarrer le backend.

### Traitement d'une question

1. **Salutation courte** → réponse immédiate du moteur de règles.
2. **Analyse** (`app/llm_nlu.py`) : langue (FR / derja arabe / Arabizi), intention (frais, inscription, admission, durée, débouchés, programme, bourse, orientation), formation et établissement cités, normalisation (accents, diacritiques arabes, lexique dialectal).
3. **Question vague** (« 9adech ? », « kifeh ? », « قدّاش؟ ») : si l'historique cite une formation, la question est explicitée ; sinon, **demande de précision immédiate** dans la langue de l'utilisateur, sans appel au modèle.
4. **Recherche documentaire** : fiche de la formation (documents complets) complétée par le document général si l'information manque (ex. frais) ; catalogue officiel pour « c'est quoi l'ISB ? ».
5. **Appel Ollama** (réponse complète ou flux), avec repli sur le modèle par défaut puis sur le moteur de règles.
6. **Contrôles de sortie** : sigles IIT / ISB mal développés corrigés, montants absents des documents fournis signalés, réserve « tarifs indicatifs » pour toute question financière.

### Contrôle qualité réel

```powershell
python -X utf8 scripts/llm_quality_check.py --stream --out reports/llm_quality_apres.json
```

Résultats (13 questions, modèle fine-tuné) : **13/13** contrôles réussis (6/13 avant les améliorations), 4/4 questions vagues clarifiées, latence moyenne 10,9 s (18,2 s avant), premier morceau affiché en 0,3 à 0,6 s en flux. Détails : `reports/AMELIORATIONS_LLM_SANS_REENTRAINEMENT.md`.

---

## 7. Fine-tuning du modèle (`notebooks/colab_training/`)

L'entraînement se fait **uniquement sur Google Colab** (jamais sur le PC local). Voir `notebooks/colab_training/README.md`.

| Notebook | Rôle |
|---|---|
| `01_environment_setup` | Environnement, GPU, Google Drive, secret Colab `HF_TOKEN` |
| `02_dataset_preparation` | Construction du dataset (`DATASET_VERSION` : v1, v2, v2.1, v2.2 par défaut, v2.3) |
| `03_model_loading` | Vérification et chargement de Qwen3-4B en 4 bits |
| `04_qlora_training` | Entraînement QLoRA (reprise sur checkpoint, adaptation automatique au GPU) |
| `05_model_evaluation` | Évaluation (loss, perplexité, SA-32) |
| `06_save_to_drive` | Sauvegarde de l'adaptateur LoRA sur Drive |
| `07_export_gguf` | Fusion + conversion GGUF Q4_K_M pour Ollama |

Datasets (`notebooks/colab_training/data/`) : tous conservés. v2.2 = 3 043 exemples (FR, derja, Arabizi, mixte), base de l'entraînement actuel (loss de validation 0,2194). v2.3 = v2.2 + 104 exemples de clarification et de hors-sujet, validation et test identiques à v2.2. Aucune information universitaire n'est inventée : les réponses viennent du corpus officiel ou des règles du backend.

Installation du modèle dans Ollama (après le notebook 07) :
```powershell
python notebooks/colab_training/tools/evaluate_ollama.py --help
```
Le fichier GGUF fusionné (`gguf/smartcampus-derja-qwen3-4b-Q4_K_M.gguf`, ~2,5 Go) n'est pas versionné.

---

## 8. Benchmark des modèles

`notebooks/colab_training/reports/benchmark_smartcampus_v1/` : 247 questions (FR 76, derja 57, Arabizi 57, mixte 57), mêmes conditions pour les trois modèles (température 0, GGUF Q4_K_M, RTX 3050 4 Go).

| | Qwen3-4B fine-tuné | Qwen3-4B original | qwen2.5:3b |
|---|---|---|---|
| Score global pondéré | **0,798** | 0,620 | 0,734 |
| Comportement correct | **83 %** | 64 % | 59 % |
| Abstention quand l'information manque | **82 %** | 12 % | 20 % |
| Hallucinations (juge LLM) | **3 %** | 20 % | 9 % |
| Latence moyenne | 15,2 s | 15,8 s | **4,9 s** |

Rapport complet : `full_benchmark_report.md` ; recommandation : `final_recommendation.md`. Point faible identifié : les demandes de précision (corrigé côté backend, et ciblé par le dataset v2.3).

---

## 9. Déploiement

### Déploiement Natif (Recommandé)
1. Configurez un service systemd ou Windows Service pour `uvicorn app.main:app --workers 4`.
2. Configurez un reverse proxy Nginx avec terminaison TLS (HTTPS) et transfert de l'en-tête `X-Forwarded-For`.
3. Ajoutez l'IP de votre reverse proxy dans `TRUSTED_PROXIES` dans `.env`.
4. Configurez un cron journalier appelant `/admin/cleanup-sessions` pour la rétention des données.

### Déploiement Conteneur de l'API (Docker Compose)
Pour conteneuriser l'API tout en conservant PostgreSQL sur la machine hôte :
```powershell
docker compose up -d --build
```
L'API communique directement avec l'instance PostgreSQL locale via `host.docker.internal:5433`.

---

## Frontend Next.js (`frontend/`)

Le frontend est intégré au dépôt et consomme cette API (sessions visiteurs, candidats et tous les rôles du personnel).

| Rôle | Espace | Principales fonctions |
|------|--------|-----------------------|
| Visiteur (session anonyme) | `/chat` | Chat d'orientation LLM ; conversations rattachées au compte à l'inscription/connexion |
| `candidat` | `/dashboard`, `/candidatures`, `/profil` | Candidatures (brouillon → soumission), documents, entretien, profil académique, équivalences |
| `admin` | `/admin/*` | Tout + gestion des utilisateurs et rôles |
| `direction` | `/admin/*` | Tableau de bord global, candidatures, statuts, catalogue (lecture) |
| `responsable_academique_iit` / `_isb` | `/admin/*` | Périmètre de son établissement : statuts, documents, équivalences, formations |
| `responsable_entretien` | `/admin/*` | Programmation des entretiens et saisie des résultats |

Développement local :
```powershell
cd frontend
copy .env.example .env.local   # NEXT_PUBLIC_API_URL=http://localhost:8000
npm install
npm run dev                    # http://localhost:3000
```

Docker : `docker compose up --build` démarre `backend` (8000), `frontend` (3000) et `redis` ; PostgreSQL reste sur l'hôte (port 5433).
Pensez à inclure l'origine du frontend dans `CORS_ORIGINS`.
