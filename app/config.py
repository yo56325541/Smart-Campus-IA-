import re
from typing import List, Optional
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_JWT_SECRET = "dev-secret-change-me-please-use-32-bytes-min"
_DEV_ADMIN_PASSWORD = "ChangeMe123!"
_SUPPORTED_ENVIRONMENTS = frozenset({"dev", "test", "production"})


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Environnement : "dev", "test", ou "production".
    # En production, l'application refuse strictement les secrets par défaut.
    environment: str = "dev"

    database_url: str = "postgresql+psycopg://smartcampus:smartcampus@127.0.0.1:5433/smartcampus"
    
    # Paramètres de pool SQLAlchemy
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_timeout: int = 30
    db_pool_recycle: int = 1800

    jwt_secret: str = _DEV_JWT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    
    # Durées de vie des sessions visiteurs
    session_ttl_hours: int = 24
    session_max_ttl_days: int = 30  # Durée de vie absolue maximale (anti-glissement infini)

    admin_email: str = "admin@smartcampus.tn"
    admin_password: str = _DEV_ADMIN_PASSWORD
    cors_origins: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # Limitation des tentatives (anti brute-force / abus)
    login_max_attempts: int = 5
    login_window_seconds: int = 300
    login_ip_max_attempts: int = 25
    register_ip_max_attempts: int = 10
    register_window_seconds: int = 900

    # Redis pour rate limiting distribué (facultatif en dev, recommandé en prod)
    redis_url: Optional[str] = None

    # Proxies de confiance pour la résolution sécurisée des IP clientes (ex: reverse proxy nginx)
    trusted_proxies: List[str] = ["127.0.0.1", "::1"]

    # ---- Configuration LLM Local (Ollama - Modèle Gemma) ----
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "gemma3:1b"
    ollama_timeout_seconds: float = 60.0
    ollama_temperature: float = 0.2
    ollama_top_p: float = 0.9
    ollama_max_tokens: int = 1024
    ollama_api_key: Optional[str] = None  # Clé API si Ollama est protégé par reverse proxy
    llm_service_api_key: Optional[str] = None  # Clé secrète d'accès à l'API LLM (/llm)
    llm_fallback_enabled: bool = True  # Repli automatique vers corpus RAG si Ollama est indisponible ou timeout
    # Mode « réflexion » (Qwen3) : désactivé par défaut. Activé, Qwen3 génère des centaines de jetons cachés avant de
    # répondre (mesuré : 63 s au lieu de 6 s par réponse sur RTX 3050 4 Go). Sans effet sur les modèles sans réflexion.
    ollama_think: bool = False
    # Durée de maintien du modèle en mémoire après une requête (évite un rechargement de plusieurs secondes)
    ollama_keep_alive: Optional[str] = "30m"
    # Prompt : "auto" = prompt compact d'entraînement pour le modèle fine-tuné, prompt de production sinon ;
    # "backend" = toujours le prompt de production ; "compact" = toujours le prompt compact.
    llm_prompt_style: str = "auto"
    # Jetons max. avec le prompt compact (réponses du fine-tuné : médiane 194, P95 285 au benchmark)
    llm_compact_max_tokens: int = 512
    # Contexte Ollama avec le prompt compact : 2048 au lieu de 4096 = +38 % de vitesse mesurée sur RTX 3050 4 Go
    # (cache plus petit). L'historique est réduit pour que prompt + réponse tiennent toujours dans ce contexte.
    llm_compact_num_ctx: int = 2048
    # Marge de sécurité (jetons) : prompt compté par le tokenizer du modèle + réponse + marge ≤ llm_compact_num_ctx
    llm_compact_ctx_margin: int = 64

    # ---- Documents officiels, embeddings et base vectorielle (SA-40 à SA-50) ----
    storage_dir: str = "storage"                    # fichiers déposés (documents officiels, pièces de candidature)
    upload_max_bytes: int = 10 * 1024 * 1024
    # RAG dense : "ollama" = modèle d'embeddings dense servi par Ollama (OLLAMA_EMBED_MODEL, multilingue : français,
    # arabe, derja), seul backend de production. "local" (hachage de n-grammes, hors ligne) ne sert qu'aux tests.
    embedding_backend: str = "ollama"
    ollama_embed_model: str = "qwen3-embedding:0.6b"
    ollama_embed_use_gpu: bool = False          # CPU par défaut : GPU de 4 Go réservé au modèle fine-tuné
    embedding_dimensions: int = 512                 # backend local (tests)
    rag_chunk_chars: int = 700
    rag_chunk_overlap: int = 120
    vector_sync_max_attempts: int = 3
    vector_sync_on_startup: bool = True             # détecte les changements et indexe au démarrage

    # ---- Pipeline RAG (app/rag_pipeline.py, orchestré par LangGraph) ----
    # "graph" : compréhension (Qwen, règles en secours) + validation + recherche vectorielle dense (pgvector)
    rag_pipeline: str = "graph"
    # Analyse par le LLM des formulations complexes : "auto" (seulement si les règles sont incertaines),
    # "off" (règles seules), "always" (évaluation)
    nlu_llm_mode: str = "auto"
    # Moteur de compréhension : "qwen" (le modèle analyse chaque question, sortie JSON structurée ; les règles
    # ne servent qu'en secours) ou "rules" (analyse par règles, LLM d'appoint selon nlu_llm_mode)
    nlu_engine: str = "qwen"
    nlu_llm_model: Optional[str] = None             # défaut : le modèle de réponse (déjà chargé en mémoire)
    nlu_llm_timeout_seconds: float = 8.0
    # ---- Agent orchestré par LangGraph (app/agent_graph.py) ----
    # Choix de l'outil : "llm" (décision structurée du modèle, règles en secours seulement), "rules" (règles
    # historiques) ou "auto" (= "llm" avec le moteur de compréhension Qwen, "rules" sinon)
    agent_router: str = "auto"
    agent_router_timeout_seconds: float = 8.0
    # En dessous de cette confiance, l'outil par défaut (RAG) est utilisé au lieu de l'outil proposé
    agent_router_min_confidence: float = 0.5
    rag_candidates_k: int = 8                       # extraits renvoyés par la recherche vectorielle (top-k)
    # Taille maximale des passages transmis au modèle (le premier document est toujours transmis) : le modèle
    # fine-tuné tourne avec num_ctx = 2048 (prompt + historique + réponse)
    rag_context_chars: int = 1100

    # ---- Confirmations et rappels d'entretien (SA-68) ----
    # Fuseau horaire des créneaux affichés aux candidats (la base stocke en UTC)
    display_timezone: str = "Africa/Tunis"
    # "demo" : messages journalisés dans la table notifications (aucun e-mail réel envoyé)
    notification_channel: str = "demo"
    interview_reminder_hours: int = 24           # rappel envoyé N heures avant l'entretien
    notification_dispatch_seconds: int = 300     # vérification des rappels à envoyer (0 = désactivé)

    # ---- Modèle fine-tuné optionnel (pipeline Colab QLoRA : notebooks/colab_training) ----
    # "default"   : OLLAMA_MODEL (comportement actuel, inchangé)
    # "finetuned" : OLLAMA_FINETUNED_MODEL ; s'il est absent d'Ollama, repli automatique sur OLLAMA_MODEL.
    # Le RAG, les règles métier et le moteur de repli restent identiques quel que soit le choix.
    llm_model_choice: str = "default"
    ollama_finetuned_model: Optional[str] = None
    llm_finetuned_fallback_to_default: bool = True

    @field_validator("llm_model_choice", mode="before")
    @classmethod
    def _validate_llm_model_choice(cls, v: str) -> str:
        clean = (v or "default").strip().lower() if isinstance(v, str) else v
        if clean not in ("default", "finetuned"):
            raise ValueError("LLM_MODEL_CHOICE doit valoir 'default' ou 'finetuned'.")
        return clean

    @field_validator("environment", mode="before")
    @classmethod
    def _validate_environment(cls, v: str) -> str:
        if not isinstance(v, str):
            raise ValueError("L'environnement doit être une chaîne de caractères.")
        clean_env = v.strip().lower()
        if clean_env not in _SUPPORTED_ENVIRONMENTS:
            raise ValueError(
                f"Environnement '{v}' non supporté. Valeurs autorisées : {', '.join(sorted(_SUPPORTED_ENVIRONMENTS))}."
            )
        return clean_env

    @model_validator(mode="after")
    def _check_production_secrets(self):
        if self.environment == "production":
            problems = []
            if self.jwt_secret == _DEV_JWT_SECRET or len(self.jwt_secret) < 32:
                problems.append("JWT_SECRET doit être défini (≥ 32 caractères, aléatoire)")
            if self.admin_password == _DEV_ADMIN_PASSWORD or len(self.admin_password) < 12:
                problems.append("ADMIN_PASSWORD doit être défini (≥ 12 caractères)")
            if not self.admin_email or "@" not in self.admin_email:
                problems.append("ADMIN_EMAIL doit être une adresse email valide")
            if not self.cors_origins:
                problems.append("CORS_ORIGINS doit contenir au moins une origine valide")
            if "*" in self.cors_origins:
                problems.append("CORS_ORIGINS ne doit pas contenir '*' en production (incompatible avec allow_credentials=True)")
            if problems:
                raise ValueError("Configuration production invalide : " + " ; ".join(problems))
        return self


settings = Settings()
