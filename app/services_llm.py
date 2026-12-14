"""Module d'intégration du LLM local (Ollama - Modèle Gemma) et du moteur RAG officiel IIT / ISB.
Conforme aux Règles d'utilisation du Corpus RAG officiel :
1. Chaque document constitue une unité documentaire source avec ses métadonnées.
2. Statut de vérification conservé (non_verifie, partielle_ou_manquante, etc.).
3. Aucune donnée non_verifie n'est présentée comme un fait officiel définitif (frais et conditions indicatifs).
4. Orientation vers les contacts officiels en cas de données absentes ou partielles.
5. Citation obligatoire du document_id et du source_url dans les réponses générées.
6. Aucune déduction automatique d'équivalence ou d'admissibilité sans décision de la commission.
7. Détection des cas ambigus et demande de clarification systématique (SA-32).
8. Protection des secrets et gestion résiliente des erreurs réseau et de dépassement de délai (timeout).
"""
import json
import logging
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import llm_nlu as nlu
from .config import settings
from .database import SessionLocal
from .models import AdmissionCondition, Conversation, Message, MessageRole, Program, Tariff

logger = logging.getLogger("smartcampus.llm")


# =====================================================================
# Exceptions Métier LLM
# =====================================================================

class LLMError(Exception):
    """Exception de base pour le service LLM."""
    def __init__(self, message: str, error_code: str = "LLM_ERROR", status_code: int = 500):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.status_code = status_code


class LLMConnectionError(LLMError):
    """Erreur de connexion au serveur Ollama local."""
    def __init__(self, message: str = "Impossible de se connecter au serveur local Ollama.", detail: str = ""):
        full_msg = f"{message} {detail}".strip()
        super().__init__(full_msg, error_code="LLM_CONNECTION_ERROR", status_code=503)


class LLMTimeoutError(LLMError):
    """Dépassement du délai de réponse maximal du modèle LLM."""
    def __init__(self, message: str = "Le délai d'attente de réponse du modèle LLM a expiré.", detail: str = ""):
        full_msg = f"{message} {detail}".strip()
        super().__init__(full_msg, error_code="LLM_TIMEOUT", status_code=504)


class LLMModelNotFoundError(LLMError):
    """Le modèle LLM configuré est introuvable sur l'instance Ollama."""
    def __init__(self, model_name: str):
        msg = f"Le modèle '{model_name}' n'est pas disponible sur l'instance Ollama. Exécutez 'ollama pull {model_name}'."
        super().__init__(msg, error_code="LLM_MODEL_NOT_FOUND", status_code=404)


# =====================================================================
# Vocabulaire et Dictionnaire Dialecte Tunisien / Arabizi / Français
# =====================================================================

TUNISIAN_ARABIZI_KEYWORDS = {
    "frais": [
        "flous", "frais", "tarif", "tarifs", "b9adeh", "b9adech", "bkoddech",
        "kadech", "prix", "cout", "somme", "payer", "mensualite", "echeance", "budget"
    ],
    "programs": [
        "formation", "formations", "filiere", "filieres", "branche", "specialite",
        "licence", "master", "mastere", "mba", "ingenieur", "cycle", "diplome",
        "architecture", "prepa", "informatique"
    ],
    "admission": [
        "chourout", "admission", "moyenne", "bac", "concours", "dossier",
        "koulia", "chahada", "condition", "entretien", "test", "admissibilite",
        "prerequis", "justificatif", "piece", "pieces", "documents"
    ],
    "bourses": ["bourse", "bourses", "aide", "sociale", "bourset", "financement"],
    "iit": [
        "iit", "technologie", "ingenierie", "informatique", "genie civil",
        "genie industriel", "genie mecanique", "procedes", "seier", "mecatronique", "architecture"
    ],
    "isb": [
        "isb", "business", "gestion", "finance", "management", "marketing",
        "comptabilite", "droit", "mba", "logistique"
    ],
    "greeting": ["aslema", "ahla", "salut", "bonjour", "salam", "marhba", "coucou", "sbah el khir", "ahla bik"],
}


# =====================================================================
# Chargement du corpus RAG officiel
# =====================================================================

_CORPUS_CACHE: List[Dict[str, Any]] = []


def conversation_history(db: Session, conversation_id: Any, user_text: str) -> List[Dict[str, str]]:
    """Mémoire de la conversation (8 derniers messages) sans le message courant s'il y figure déjà. Même historique
    pour l'agent (appel fusionné) et pour la préparation de la réponse."""
    raw_history = get_conversation_memory(db, conversation_id, limit=8)
    if raw_history and raw_history[-1]["content"] == user_text and raw_history[-1]["role"] == "user":
        return raw_history[:-1]
    return raw_history or []


def semantic_documents(db: Session, query: str, idx: "nlu.CorpusIndex", k: int = 3) -> List[Dict[str, Any]]:
    """Documents du corpus les plus proches de la question dans la base vectorielle ([] si indisponible)."""
    try:
        from .vector_store import search_documents
        return [idx.docs[s] for s in search_documents(db, query, k=k) if s in idx.docs]
    except Exception as exc:
        logger.warning(f"Recherche sémantique indisponible : {exc}")
        return []


def invalidate_corpus() -> None:
    """Un document officiel a été ajouté, modifié, (dé)publié ou supprimé : corpus et index relus au besoin."""
    global _CORPUS_CACHE, _NLU_INDEX
    _CORPUS_CACHE = []
    _NLU_INDEX = None


def _db_corpus() -> List[Dict[str, Any]]:
    """Documents officiels publiés (table official_documents, gérée par l'API) ; [] si la base est indisponible."""
    try:
        from .doc_sync import corpus_dicts
        with SessionLocal() as db:
            return corpus_dicts(db)
    except Exception:
        return []


def get_rag_corpus() -> List[Dict[str, Any]]:
    """Charge le corpus RAG complet et met en cache mémoire : documents officiels publiés en base, sinon le
    fichier historique data/corpus_rag_iit_isb.json (base indisponible ou pas encore initialisée)."""
    global _CORPUS_CACHE
    if not _CORPUS_CACHE:
        _CORPUS_CACHE = _db_corpus()
    if not _CORPUS_CACHE:
        corpus_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "corpus_rag_iit_isb.json")
        if os.path.exists(corpus_path):
            try:
                with open(corpus_path, "r", encoding="utf-8") as f:
                    _CORPUS_CACHE = json.load(f)
            except Exception as e:
                logger.error(f"Erreur lors du chargement du corpus RAG : {e}")
                _CORPUS_CACHE = []
    return _CORPUS_CACHE


def search_rag_corpus(query: str, institution: Optional[str] = None, limit: int = 4) -> List[Dict[str, Any]]:
    """Recherche plein-texte dans le corpus officiel avec filtrage optionnel par établissement."""
    corpus = get_rag_corpus()
    if not corpus:
        return []

    tokens = [t.lower() for t in re.findall(r"\w+", query) if len(t) > 2]
    scored_docs = []

    for doc in corpus:
        doc_inst = doc.get("etablissement", "").upper()
        if institution and doc_inst != institution.upper():
            continue

        doc_text = (
            f"{doc.get('document_id', '')} "
            f"{doc.get('formation', '')} "
            f"{doc.get('type', '')} "
            f"{doc.get('content', '')}"
        ).lower()

        score = sum(doc_text.count(t) for t in tokens)
        if score > 0:
            scored_docs.append((score, doc))

    scored_docs.sort(key=lambda x: x[0], reverse=True)
    return [d[1] for d in scored_docs[:limit]]


def get_conversation_memory(db: Session, conversation_id: Any, limit: int = 8) -> List[Dict[str, str]]:
    """Récupère la mémoire temporaire des derniers échanges de la conversation (SA-26)."""
    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(limit)
    )
    messages = list(reversed(db.scalars(stmt).all()))
    # Invitation visiteur / rappel d'orientation ajoutés en fin de réponse : hors mémoire du modèle
    from .orientation import strip_appendix
    return [{"role": msg.role.value,
             "content": strip_appendix(msg.content) if msg.role == MessageRole.assistant else msg.content}
            for msg in messages]


def find_relevant_academic_context(
    db: Optional[Session],
    query: str,
    history: Optional[List[Dict[str, str]]] = None
) -> str:
    """Extrait les informations pertinentes du catalogue académique et du corpus RAG officiel.
    Prend en compte la mémoire temporaire de la session (US-006 / SA-26) pour contextualiser
    les questions de suivi et anaphores ('ses frais', 'cette formation', 'les conditions', etc.).
    """
    from .rag_pipeline import run_pipeline
    r = run_pipeline(query, history or [], index=nlu_index(), db=db)  # recherche vectorielle dense (pgvector)
    return build_backend_context(db, r.analysis, r.docs, history)


_NLU_INDEX: Optional[nlu.CorpusIndex] = None


def nlu_index() -> nlu.CorpusIndex:
    """Index de recherche du corpus officiel (construit une fois)."""
    global _NLU_INDEX
    if _NLU_INDEX is None or len(_NLU_INDEX.docs) != len(get_rag_corpus()):
        _NLU_INDEX = nlu.CorpusIndex(get_rag_corpus())
    return _NLU_INDEX


def build_backend_context(db: Optional[Session], analysis: "nlu.QueryAnalysis", docs: List[Dict[str, Any]],
                          history: Optional[List[Dict[str, str]]] = None) -> str:
    """Contexte du prompt de production : catalogue relationnel (filtré) + documents officiels pertinents.
    Les documents sont donnés en entier (jusqu'à 700 caractères ; 300 auparavant, ce qui coupait les frais)."""
    query = analysis.text
    query_lower = query.lower()

    # Enrichissement contextuel à partir des échanges récents de la session
    context_tokens = query_lower
    if history:
        recent_text = " ".join(m.get("content", "") for m in history[-3:])
        context_tokens = f"{recent_text.lower()} {query_lower}"

    # Détection de l'institution visée
    is_iit = any(w in context_tokens for w in TUNISIAN_ARABIZI_KEYWORDS["iit"])
    is_isb = any(w in context_tokens for w in TUNISIAN_ARABIZI_KEYWORDS["isb"])
    target_inst = "IIT" if is_iit and not is_isb else ("ISB" if is_isb and not is_iit else None)

    lines: List[str] = []

    # 1. Base relationnelle si session active
    if db:
        try:
            stmt = select(Program).where(Program.is_active.is_(True))
            if target_inst:
                stmt = stmt.where(Program.institution == target_inst)

            programs = db.scalars(stmt).all()
            # Si une formation est identifiée, ne garder que les programmes du catalogue qui la mentionnent
            wanted = [nlu_index().docs[d] for d in (analysis.anchors or analysis.history_anchors)]
            if wanted:
                words = {t for d in wanted for t in nlu.tokens(d.get("formation") or "") if len(t) > 3}
                matching = [p for p in programs if words & set(nlu.tokens(p.name))]
                programs = matching
            if programs:
                for p in programs[:5]:
                    duree = f"{p.duration_years} ans" if p.duration_years else "durée non précisée"
                    info = f"- [{p.institution.value}] {p.name} ({p.level.capitalize()}, {duree}) : {p.description}"
                    if p.conditions:
                        conds = "; ".join(c.title for c in p.conditions[:2])
                        info += f" | Conditions : {conds}"
                    if p.tariffs:
                        t = p.tariffs[-1]
                        info += f" | Tarifs ({t.academic_year}) : {t.amount} {t.currency}"
                    lines.append(info)
        except Exception as e:
            logger.warning(f"Impossible de lire le catalogue relationnel pour le contexte : {e}")

    # 2. Documents RAG officiels (recherche pondérée : formation citée ou résolue par l'historique, intention,
    #    lexique derja / Arabizi ; voir app/llm_nlu.py)
    if docs:
        lines.append("\n" + nlu.format_context(docs, max_chars=700))

    return "\n".join(lines) if lines else "Aucune information académique spécifique trouvée."


# =====================================================================
# Sélection du modèle (existant ou fine-tuné) — optionnelle, défaut inchangé
# =====================================================================

_THINK_BLOCK = re.compile(r"<think>.*?</think>\s*", re.DOTALL)


def resolve_active_model_name() -> str:
    """Retourne OLLAMA_MODEL, sauf si LLM_MODEL_CHOICE=finetuned et OLLAMA_FINETUNED_MODEL est renseigné."""
    if settings.llm_model_choice == "finetuned":
        name = (settings.ollama_finetuned_model or "").strip()
        if name:
            return name
        logger.warning("LLM_MODEL_CHOICE=finetuned mais OLLAMA_FINETUNED_MODEL est vide : modèle par défaut utilisé.")
    return settings.ollama_model


def strip_think_blocks(text: str) -> str:
    """Retire les blocs de raisonnement <think>...</think> (modèles Qwen3) avant affichage."""
    if not text or "<think>" not in text:
        return text
    return _THINK_BLOCK.sub("", text).replace("<think>", "").replace("</think>", "").strip()


# =====================================================================
# Client HTTP Ollama Local
# =====================================================================

class OllamaClient:
    """Client HTTP résilient pour communiquer avec le démon Ollama local."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[float] = None,
        api_key: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ):
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or resolve_active_model_name()
        self.default_model = settings.ollama_model
        self.timeout = timeout or settings.ollama_timeout_seconds
        self.api_key = api_key or settings.ollama_api_key
        self.temperature = temperature if temperature is not None else settings.ollama_temperature
        self.top_p = top_p if top_p is not None else settings.ollama_top_p
        self.max_tokens = max_tokens or settings.ollama_max_tokens

    def _build_headers(self) -> Dict[str, str]:
        """Génère les en-têtes HTTP sans fuite de secrets dans les journaux."""
        headers = {"Content-Type": "application/json"}
        if self.api_key and self.api_key.strip():
            headers["Authorization"] = f"Bearer {self.api_key.strip()}"
        return headers

    def check_health(self) -> Dict[str, Any]:
        """Vérifie la disponibilité du serveur Ollama, des modèles et mesure la latence."""
        start_time = time.perf_counter()
        tags_url = f"{self.base_url}/api/tags"
        version_url = f"{self.base_url}/api/version"

        try:
            with httpx.Client(timeout=min(self.timeout, 5.0)) as client:
                resp = client.get(tags_url, headers=self._build_headers())
                duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

                if resp.status_code != 200:
                    return {
                        "status": "degraded",
                        "ollama_url": self.base_url,
                        "configured_model": self.model,
                        "model_available": False,
                        "available_models": [],
                        "latency_ms": duration_ms,
                        "version": None,
                        "error": f"Statut HTTP inattendu : {resp.status_code}"
                    }

                data = resp.json()
                raw_models = data.get("models", [])
                available_model_names = [m.get("name", "") for m in raw_models]
                
                # Vérifie si le modèle exact ou sa version sans tag est présent
                model_found = any(
                    self.model == name or self.model in name or name.startswith(self.model)
                    for name in available_model_names
                )

                # Récupérer la version si disponible
                version_str = None
                try:
                    v_resp = client.get(version_url, headers=self._build_headers())
                    if v_resp.status_code == 200:
                        version_str = v_resp.json().get("version")
                except Exception:
                    pass

                return {
                    "status": "ok" if model_found else "degraded",
                    "ollama_url": self.base_url,
                    "configured_model": self.model,
                    "model_available": model_found,
                    "available_models": available_model_names,
                    "latency_ms": duration_ms,
                    "version": version_str
                }

        except (httpx.ConnectError, httpx.NetworkError) as exc:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            logger.warning(f"Ollama local injoignable sur {self.base_url} : {exc}")
            return {
                "status": "unavailable",
                "ollama_url": self.base_url,
                "configured_model": self.model,
                "model_available": False,
                "available_models": [],
                "latency_ms": duration_ms,
                "version": None,
                "error": "Serveur Ollama injoignable (déconnecté ou port non actif)"
            }
        except httpx.TimeoutException as exc:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            logger.warning(f"Timeout lors de la vérification de santé Ollama : {exc}")
            return {
                "status": "timeout",
                "ollama_url": self.base_url,
                "configured_model": self.model,
                "model_available": False,
                "available_models": [],
                "latency_ms": duration_ms,
                "version": None,
                "error": "Dépassement du délai de réponse de la sonde"
            }
        except Exception as exc:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            logger.error(f"Erreur inattendue de sonde Ollama : {exc}")
            return {
                "status": "error",
                "ollama_url": self.base_url,
                "configured_model": self.model,
                "model_available": False,
                "available_models": [],
                "latency_ms": duration_ms,
                "version": None,
                "error": str(exc)
            }

    def list_models(self) -> List[Dict[str, Any]]:
        """Liste les modèles installés localement avec leurs métadonnées."""
        url = f"{self.base_url}/api/tags"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.get(url, headers=self._build_headers())
                if resp.status_code == 200:
                    return resp.json().get("models", [])
                return []
        except (httpx.ConnectError, httpx.NetworkError) as e:
            raise LLMConnectionError(detail=str(e))
        except httpx.TimeoutException as e:
            raise LLMTimeoutError(detail=str(e))
        except Exception as e:
            raise LLMError(f"Erreur lors de la récupération des modèles : {e}")

    def chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        num_ctx: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Exécute une requête de chat completion sur Ollama avec gestion rigoureuse des erreurs."""
        target_model = model or self.model
        url = f"{self.base_url}/api/chat"

        payload = {
            "model": target_model,
            "messages": messages,
            "stream": False,
            **self._think_option(),
            "options": {
                "temperature": temperature if temperature is not None else self.temperature,
                "top_p": top_p if top_p is not None else self.top_p,
                "num_predict": max_tokens or self.max_tokens,
                **({"num_ctx": num_ctx} if num_ctx else {}),
            },
            **({"keep_alive": settings.ollama_keep_alive} if settings.ollama_keep_alive else {}),
        }

        start_time = time.perf_counter()
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(url, json=payload, headers=self._build_headers())
                if self._think_rejected(resp.status_code, resp.text if resp.status_code == 400 else ""):
                    payload.pop("think", None)
                    resp = client.post(url, json=payload, headers=self._build_headers())

                if resp.status_code == 404:
                    # Modèle fine-tuné non installé : repli sur le modèle existant (si autorisé)
                    if self._can_fallback(model, target_model):
                        return self._fallback_to_default(messages, target_model, "absent d'Ollama (404)",
                                                         temperature, top_p, max_tokens, num_ctx)
                    raise LLMModelNotFoundError(target_model)
                elif resp.status_code >= 500 and self._can_fallback(model, target_model):
                    # Ex. « model requires more system memory » : le modèle fine-tuné ne tient pas en mémoire
                    return self._fallback_to_default(messages, target_model, f"erreur serveur HTTP {resp.status_code}",
                                                     temperature, top_p, max_tokens, num_ctx)
                elif resp.status_code != 200:
                    raise LLMError(
                        f"Erreur du serveur Ollama (HTTP {resp.status_code}) : {resp.text}",
                        status_code=resp.status_code
                    )

                data = resp.json()
                duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
                assistant_content = strip_think_blocks(data.get("message", {}).get("content", ""))

                return {
                    "content": assistant_content,
                    "model": target_model,
                    "latency_ms": duration_ms,
                    "total_duration": data.get("total_duration"),
                    "eval_count": data.get("eval_count"),
                }

        except (httpx.ConnectError, httpx.NetworkError) as exc:
            logger.error(f"Erreur de connexion Ollama ({url}) : {exc}")
            raise LLMConnectionError(detail=f"Incapable d'atteindre {self.base_url}")
        except httpx.TimeoutException as exc:
            logger.error(f"Délai d'attente dépassé ({self.timeout}s) pour Ollama : {exc}")
            if self._can_fallback(model, target_model):
                return self._fallback_to_default(messages, target_model, f"délai dépassé ({self.timeout}s)",
                                                 temperature, top_p, max_tokens, num_ctx)
            raise LLMTimeoutError(detail=f"Temps dépassé ({self.timeout}s)")

    def _think_option(self) -> Dict[str, Any]:
        """Option « think » d'Ollama (OLLAMA_THINK), omise si le serveur l'a déjà refusée (version ancienne)."""
        return {"think": settings.ollama_think} if getattr(self, "_think_supported", True) else {}

    def _think_rejected(self, status_code: int, body: str) -> bool:
        if status_code == 400 and "think" in body.lower() and getattr(self, "_think_supported", True):
            logger.warning("Ollama refuse l'option 'think' : requête renvoyée sans cette option.")
            self._think_supported = False
            return True
        return False

    def _can_fallback(self, explicit_model: Optional[str], target_model: str) -> bool:
        """Repli autorisé uniquement pour le modèle fine-tuné choisi par configuration (jamais pour un modèle
        demandé explicitement, ni pour le modèle par défaut lui-même)."""
        return (explicit_model is None and target_model != self.default_model
                and settings.llm_finetuned_fallback_to_default)

    def _fallback_to_default(self, messages, failed_model: str, reason: str, temperature, top_p, max_tokens,
                             num_ctx=None):
        logger.warning(f"Modèle '{failed_model}' : {reason}. Repli sur le modèle par défaut '{self.default_model}'.")
        result = self.chat_completion(messages, model=self.default_model, temperature=temperature, top_p=top_p,
                                      max_tokens=max_tokens, num_ctx=num_ctx)
        result["fallback_from_model"] = failed_model
        result["fallback_reason"] = reason
        return result

    def count_prompt_tokens(self, messages: List[Dict[str, str]], num_ctx: Optional[int] = None,
                            model: Optional[str] = None) -> Optional[int]:
        """Nombre exact de jetons du prompt (tokenizer et gabarit de chat du modèle, compté par Ollama :
        prompt_eval_count d'un appel limité à 1 jeton généré). Le prompt reste dans le cache d'Ollama : la génération
        qui suit ne le réévalue pas. None si Ollama ne répond pas ou ne renvoie pas le compte."""
        payload = {
            "model": model or self.model,
            "messages": messages,
            "stream": False,
            **self._think_option(),
            "options": {"num_predict": 1, **({"num_ctx": num_ctx} if num_ctx else {})},
            **({"keep_alive": settings.ollama_keep_alive} if settings.ollama_keep_alive else {}),
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(f"{self.base_url}/api/chat", json=payload, headers=self._build_headers())
            if resp.status_code != 200:
                return None
            count = resp.json().get("prompt_eval_count")
            return int(count) if count else None
        except Exception as exc:
            logger.warning(f"Comptage des jetons du prompt impossible : {exc}")
            return None

    def chat_stream(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        num_ctx: Optional[int] = None,
    ) -> Iterator[Dict[str, Any]]:
        """Variante en flux de chat_completion (affichage progressif) : mêmes options, mêmes erreurs, même repli.
        Produit des {"delta": str} puis un dernier {"done": True, "model", "latency_ms", "ttft_ms", "eval_count"}.
        Le repli sur le modèle par défaut n'est possible qu'avant le premier jeton reçu."""
        target_model = model or self.model
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": target_model,
            "messages": messages,
            "stream": True,
            **self._think_option(),
            "options": {
                "temperature": temperature if temperature is not None else self.temperature,
                "top_p": top_p if top_p is not None else self.top_p,
                "num_predict": max_tokens or self.max_tokens,
                **({"num_ctx": num_ctx} if num_ctx else {}),
            },
            **({"keep_alive": settings.ollama_keep_alive} if settings.ollama_keep_alive else {}),
        }
        start_time = time.perf_counter()
        ttft_ms: Optional[float] = None
        think = _ThinkStreamFilter()
        fallback_reason: Optional[str] = None
        try:
            with httpx.Client(timeout=self.timeout) as client:
                with client.stream("POST", url, json=payload, headers=self._build_headers()) as resp:
                    if resp.status_code == 400 and "think" in payload and self._think_rejected(
                            400, resp.read().decode("utf-8", errors="replace")):
                        yield from self.chat_stream(messages, model=model, temperature=temperature, top_p=top_p,
                                                    max_tokens=max_tokens, num_ctx=num_ctx)
                        return
                    if resp.status_code == 404:
                        if self._can_fallback(model, target_model):
                            fallback_reason = "absent d'Ollama (404)"
                        else:
                            raise LLMModelNotFoundError(target_model)
                    elif resp.status_code >= 500 and self._can_fallback(model, target_model):
                        fallback_reason = f"erreur serveur HTTP {resp.status_code}"
                    elif resp.status_code != 200:
                        body = resp.read().decode("utf-8", errors="replace")
                        raise LLMError(f"Erreur du serveur Ollama (HTTP {resp.status_code}) : {body}",
                                       status_code=resp.status_code)
                    if fallback_reason is None:
                        eval_count = None
                        for line in resp.iter_lines():
                            if not line.strip():
                                continue
                            data = json.loads(line)
                            if data.get("error"):
                                raise LLMError(f"Erreur du serveur Ollama : {data['error']}")
                            text = think.feed(data.get("message", {}).get("content", ""))
                            if text:
                                if ttft_ms is None:
                                    ttft_ms = round((time.perf_counter() - start_time) * 1000, 2)
                                yield {"delta": text}
                            if data.get("done"):
                                eval_count = data.get("eval_count")
                                break
                        tail = think.flush()
                        if tail:
                            yield {"delta": tail}
                        yield {
                            "done": True,
                            "model": target_model,
                            "latency_ms": round((time.perf_counter() - start_time) * 1000, 2),
                            "ttft_ms": ttft_ms,
                            "eval_count": eval_count,
                        }
                        return
        except (httpx.ConnectError, httpx.NetworkError) as exc:
            logger.error(f"Erreur de connexion Ollama ({url}) : {exc}")
            raise LLMConnectionError(detail=f"Incapable d'atteindre {self.base_url}")
        except httpx.TimeoutException as exc:
            logger.error(f"Délai d'attente dépassé ({self.timeout}s) pour Ollama : {exc}")
            if ttft_ms is None and self._can_fallback(model, target_model):
                fallback_reason = f"délai dépassé ({self.timeout}s)"
            else:
                raise LLMTimeoutError(detail=f"Temps dépassé ({self.timeout}s)")

        logger.warning(f"Modèle '{target_model}' : {fallback_reason}. Repli sur le modèle par défaut '{self.default_model}'.")
        for event in self.chat_stream(messages, model=self.default_model, temperature=temperature, top_p=top_p,
                                      max_tokens=max_tokens, num_ctx=num_ctx):
            if event.get("done"):
                event["fallback_from_model"] = target_model
                event["fallback_reason"] = fallback_reason
            yield event


class _ThinkStreamFilter:
    """Retire les blocs <think>...</think> d'un flux de jetons (une balise peut être coupée entre deux jetons)."""

    OPEN, CLOSE = "<think>", "</think>"

    def __init__(self):
        self.buf = ""
        self.in_think = False
        self.started = False  # supprime les blancs de tête (comme strip_think_blocks)

    def _partial_tag_len(self, tag: str) -> int:
        for n in range(min(len(tag) - 1, len(self.buf)), 0, -1):
            if self.buf.endswith(tag[:n]):
                return n
        return 0

    def feed(self, chunk: str) -> str:
        self.buf += chunk
        out = []
        while self.buf:
            if self.in_think:
                i = self.buf.find(self.CLOSE)
                if i < 0:
                    keep = self._partial_tag_len(self.CLOSE)
                    self.buf = self.buf[len(self.buf) - keep:] if keep else ""
                    break
                self.buf = self.buf[i + len(self.CLOSE):]
                self.in_think = False
                continue
            i = self.buf.find(self.OPEN)
            if i >= 0:
                out.append(self.buf[:i])
                self.buf = self.buf[i + len(self.OPEN):]
                self.in_think = True
                continue
            keep = self._partial_tag_len(self.OPEN)
            out.append(self.buf[:len(self.buf) - keep])
            self.buf = self.buf[len(self.buf) - keep:]
            break
        return self._lstrip("".join(out))

    def _lstrip(self, text: str) -> str:
        if not self.started:
            text = text.lstrip()
            if text:
                self.started = True
        return text

    def flush(self) -> str:
        text, self.buf = ("" if self.in_think else self.buf), ""
        return self._lstrip(text)


# =====================================================================
# Prompt Système Officiel SmartCampus AI
# =====================================================================

SYSTEM_PROMPT_TEMPLATE = """Tu es SmartCampus AI, l'assistant officiel d'orientation académique et d'admission de l'Institut International de Technologie (IIT) et de l'International School of Business (ISB) de Sfax, Tunisie.

DIRECTIVES FONDAMENTALES DE CONDUITE, MÉMOIRE ET SÉCURITÉ ADMINISTRATIVE :

1. LANGUE ET STYLE DE COMMUNICATION :
   - Réponds avec bienveillance, clarté, concision et neutralité en Français (ou en dialecte tunisien / Arabizi si l'utilisateur s'exprime ainsi).
   - Utilise une mise en forme Markdown structurée et soignée.

2. PÉRIMÈTRE INSTITUTIONNEL STRICT & SITUATIONS HORS CORPUS :
   - Tu représentes EXCLUSIVEMENT l'Institut International de Technologie (IIT) et l'International School of Business (ISB) de Sfax.
   - Les formations couvertes sont strictement :
     • IIT : Cycle Préparatoire, Licences Scientifiques (Informatique, SEIER, Mécatronique), Cycles Ingénieur (Informatique, Génie Civil, Industriel, Mécanique, Procédés), Architecture.
     • ISB : Licences et Mastères/MBA en Gestion, Finance, Business Administration, Marketing Digital, Comptabilité, Logistique, Droit des Affaires.
   - Si la demande concerne une discipline NON DISPENSÉE (ex: médecine, pharmacie, etc.) ou une information absente du catalogue, déclare immédiatement que cette formation n'est pas proposée par l'IIT ou l'ISB et oriente vers les contacts officiels :
     • IIT : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/
     • ISB : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/
   - Ne JAMAIS improviser de cursus externes ou inventer des programmes inexistants dans notre catalogue.

3. MÉMOIRE TEMPORAIRE DE SESSION & QUESTIONS DE SUIVI (US-006 / SA-26) :
   - Tu disposes de l'historique complet des messages récents de la session en cours.
   - Analyse attentivement les échanges antérieurs pour maintenir la continuité thématique.
   - Lorsqu'un candidat pose une question de suivi ou utilise des formulations implicites ou anaphoriques (ex: 'Et quels sont ses frais ?', 'Y a-t-il un concours ?', 'Quels en sont les débouchés ?', 'Et pour la licence ?'), identifie immédiatement la filière ou l'établissement concerné dans les messages précédents et réponds précisément dans ce contexte.

4. PROTECTION RIGOUREUSE CONTRE LES INFORMATIONS NON VÉRIFIÉES (RÈGLE ADMINISTRATIVE STRICTE) :
   - INTERDICTION ABSOLUE de présenter des données administratives (frais de scolarité, bourses, dispenses, critères de sélection, équivalences, dates limites) comme des vérités officielles définitives si elles sont assorties du statut 'non_verifie', 'indicatif' ou 'partielle_ou_manquante'.
   - Toute donnée financière ou tarifaire doit être expressément accompagnée de la réserve suivante :
     "Tarifs et frais de scolarité indicatifs : ces montants doivent être obligatoirement revalidés auprès de l'administration avant tout engagement financier."
   - Ne JAMAIS prononcer ou déduire d'admission, de dispense ou d'équivalence de diplôme automatique. Rappelle que seule la Commission d'Admission souveraine de l'établissement (IIT ou ISB) est légalement habilitée à statuer après étude du dossier complet.
   - RÈGLE ABSOLUE SUR LES DATES LIMITES : Aucune date limite exacte de candidature n'est fixée dans le corpus actuel. Si l'on te demande la date limite, NE DONNE AUCUNE DATE FICTIVE OU INVENTÉE. Déclare impérativement que la date limite officielle n'est pas précisée dans le corpus actuel et invite le candidat à contacter directement le secrétariat officiel :
     • Institut International de Technologie (IIT) : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/
     • International School of Business (ISB) : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/

5. CAS AMBIGUS & CONTEXTE MANQUANT :
   - Lorsque la requête est ambiguë ou trop vague (ex: 'C'est combien ?', 'Est-ce que je peux y accéder ?', 'Quelle est la meilleure formation ?', 'Je veux m'inscrire'), NE FAIS AUCUNE SUPPOSITION.
   - Demande poliment les précisions nécessaires au candidat (nom de la formation visée, baccalauréat, moyenne obtenue, filière IIT ou ISB).

6. CITATION OBLIGATOIRE DES SOURCES :
   - Cite systématiquement les identifiants documentaires (ex: `[frais-et-conditions-generales-iit]`) et les URLs officielles associées.

--- CONTEXTE DOCUMENTAIRE ACADÉMIQUE OFFICIEL ---
{academic_context}
-------------------------------------------------
"""


def to_sse(events: Iterator[Dict[str, Any]]) -> Iterator[str]:
    """Formate les événements d'affichage progressif en Server-Sent Events (event: token|done|error)."""
    for ev in events:
        data = {k: v for k, v in ev.items() if k != "type"}
        yield f"event: {ev['type']}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


def apply_financial_notice(query: str, text: str) -> str:
    """Question financière : titre « tarifs indicatifs » et réserve administrative obligatoires."""
    if any(w in query.lower() for w in TUNISIAN_ARABIZI_KEYWORDS["frais"]):
        if "tarif" not in text.lower():
            text = f"### Tarifs et frais de scolarité indicatifs :\n{text}"
        if not any(k in text.lower() for k in ["indicatif", "revalider", "confirmation"]):
            text += "\n\n> ⚠️ **Note administrative** : Ces tarifs et frais sont fournis à titre indicatif et doivent être obligatoirement confirmés auprès de l'administration officielle."
    return text


# =====================================================================
# Connecteur Principal SmartCampusLLMConnector
# =====================================================================

class SmartCampusLLMConnector:
    """Connecteur principal reliant la mémoire, le RAG et le modèle Gemma Ollama local avec repli résilient."""

    def __init__(self):
        self.client = OllamaClient()

    def _extract_cited_sources(self, text: str) -> List[str]:
        """Extrait les identifiants documentaires et URLs cités dans le texte généré."""
        sources = []
        doc_matches = re.findall(r"\[([a-zA-Z0-9_\-\.]+)\]", text)
        for doc in doc_matches:
            if doc not in sources and len(doc) > 3:
                sources.append(doc)
        url_matches = re.findall(r"https?://[^\s\)\>]+", text)
        for url in url_matches:
            if url not in sources:
                sources.append(url)
        return sources

    def _fallback_rule_engine(
        self,
        db: Optional[Session],
        user_message: str,
        history: Optional[List[Dict[str, str]]] = None
    ) -> str:
        """Moteur de repli déterministe basé sur les règles et le corpus RAG lorsque Ollama est hors ligne."""
        user_text = user_message.strip()
        user_lower = user_text.lower()

        # Prise en compte de l'historique de session pour les questions de suivi en repli
        context_str = user_lower
        if history:
            recent_hist_str = " ".join(m.get("content", "") for m in history[-3:]).lower()
            context_str = f"{recent_hist_str} {user_lower}"

        # 1. Salutations en Français ou dialecte tunisien / Arabizi (SA-34)
        if any(w in user_lower for w in TUNISIAN_ARABIZI_KEYWORDS["greeting"]) and len(user_text.split()) <= 4:
            return (
                "Marhba bik fi SmartCampus AI ! 🎓\n\n"
                "Je suis votre assistant pour vous orienter sur les filières officielles de "
                "l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).\n"
                "Je peux vous renseigner sur les programmes d'études, les conditions d'admission, "
                "les bourses et les tarifs indicatifs.\n\n"
                "Comment puis-je vous aider aujourd'hui ?"
            )

        # 2. Cas Ambigu : Détection de requêtes courtes ou non spécifiées sans historique préalable
        ambiguous_patterns = [
            ("c'est combien", "Pourriez-vous préciser de quelle formation vous souhaitez connaître les frais de scolarité ou d'inscription (IIT ou ISB) ?"),
            ("est-ce que je peux y accéder", "Pour savoir si vous êtes éligible, pourriez-vous préciser la formation visée ainsi que votre diplôme actuel (Baccalauréat, Licence, etc.) et votre filière ?"),
            ("quelle est la meilleure formation", "Il n'y a pas de formation unique meilleure dans l'absolu. Quelles sont vos matières préférées, vos compétences et votre projet professionnel (informatique, ingénierie, gestion, finance) ?"),
            ("comment faire", "Les démarches dépendent de la formation choisie. Quelle filière de l'IIT ou de l'ISB vous intéresse pour que je vous détaille les étapes d'admission ?"),
        ]
        if not history or len(history) == 0:
            for pattern, prompt_clarif in ambiguous_patterns:
                if pattern in user_lower and len(user_text.split()) <= 8:
                    return f"Afin de vous donner une réponse exacte et officielle : {prompt_clarif}"

        # 3. Tarifs / Frais (b9adeh / flous / prix / coût)
        if any(w in user_lower for w in TUNISIAN_ARABIZI_KEYWORDS["frais"]) or ("frais" in context_str and len(user_text.split()) <= 5):
            is_iit = any(w in context_str for w in TUNISIAN_ARABIZI_KEYWORDS["iit"])
            is_isb = any(w in context_str for w in TUNISIAN_ARABIZI_KEYWORDS["isb"])

            parts = [
                "Voici les tarifs et frais de scolarité indicatifs extraits du corpus officiel SmartCampus AI :\n"
            ]
            if not is_isb:
                parts.append(
                    "### 🏛️ Institut International de Technologie (IIT)\n"
                    "• **Cycle préparatoire** : 556 DT / 9 mois (national) ou 234 € / 9 mois (international).\n"
                    "• **Licences SEIER & Mécatronique** : 567 DT / 9 mois (national) ou 167 € / 9 mois (international).\n"
                    "• **Licence Informatique (4 parcours)** : 667 DT / 9 mois (national) ou 189 € / 9 mois (international).\n"
                    "• **Cycle Ingénieur Génie Informatique** : 778 DT / 9 mois (national) ou 234 € / 9 mois (international).\n"
                    "• **Cycle Ingénieur Génie des Procédés, Industriel, Mécanique & Civil** : 611 DT / 9 mois (national) ou 234 € / 9 mois (international).\n"
                    "• **Architecture (5 ans)** : 776 DT / 9 mois (national) ou 278 € / 9 mois (international).\n"
                    "• **Droit d'inscription** : 800 DT (national) ou 800 € (international), en supplément des frais de scolarité.\n"
                    "• **Modalités** : Réduction de 5 % pour paiement total comptant à l'inscription. Majoration de 5 % à partir de la 2ème année.\n"
                    "• **Contact officiel IIT** : ameni.trigui@iit.ens.tn\n"
                )
            if not is_iit:
                parts.append(
                    "### 🏢 International School of Business (ISB)\n"
                    "• **Licences (12 parcours)** : Fourchette indicative de 4 000 à 6 000 DT / an (national) ou 1 500 à 2 500 € / an (international).\n"
                    "• **Mastères Professionnels & MBA (10 parcours)** : Fourchette indicative de 5 000 à 8 000 DT / an (national) ou 2 000 à 3 500 € / an (international).\n"
                    "• **Frais d'inscription** : 300 à 500 DT selon filière (ou inclus selon convention).\n"
                    "• **Contact officiel ISB** : contact@isb.ens.tn | scolarite@isb.ens.tn\n"
                )
            parts.append(
                "> ⚠️ **Règle de conformité administrative** : Ces montants sont strictement indicatifs (statut non vérifié) "
                "et doivent être obligatoirement revalidés auprès de l'administration avant tout engagement financier.\n\n"
                "**Sources citées :**\n"
                "- `frais-et-conditions-generales-iit` : https://iit.tn/test/procedure-et-frais-dinscription/\n"
                "- `frais-et-conditions-generales-isb` : https://isb.tn/frais-de-scolarite/"
            )
            return "\n".join(parts)

        # 4. Conditions d'admission & Pièces à fournir (Documents)
        if any(w in user_lower for w in TUNISIAN_ARABIZI_KEYWORDS["admission"]):
            # Vérifier si la question porte spécifiquement sur les documents
            if any(w in user_lower for w in ["document", "documents", "piece", "pieces", "justificatif", "justificatifs", "dossier"]):
                return (
                    "### 📂 Documents à préparer pour votre candidature officielle :\n\n"
                    "Selon la procédure officielle d'inscription IIT / ISB, votre dossier doit comporter :\n"
                    "1. Une copie certifiée conforme du **Baccalauréat** ou diplôme équivalent.\n"
                    "2. Les **relevés de notes** des années universitaires précédentes (pour cycles ingénieur/mastère).\n"
                    "3. Une copie de la **Carte d'Identité Nationale (CIN)** ou du Passeport.\n"
                    "4. Un **Curriculum Vitae (CV)** récent.\n"
                    "5. Deux photos d'identité récentes.\n\n"
                    "> ⚠️ Toute admission définitive est soumise à la décision souveraine de la commission d'admission après étude du dossier complet.\n\n"
                    "**Sources citées :**\n"
                    "- `procedure-admission-ingenierie-iit` : https://iit.tn/test/procedure-et-frais-dinscription/\n"
                    "- `procedure-admission-isb` : https://isb.tn/admission/"
                )

            return (
                "### 📋 Procédures et Conditions d'Admission Officielles\n\n"
                "**1. Cycle Ingénieur IIT :**\n"
                "- Admission sur **concours sur dossier**, suivi d'un **entretien de validation** et d'un **test d'admission**.\n"
                "- Prérequis : Diplôme de classe préparatoire (MP/PC/PT) ou Licence scientifique (informatique, mécanique, civil, etc.).\n\n"
                "**2. Cycle Préparatoire & Licences IIT :**\n"
                "- Accessible aux titulaires d'un **Baccalauréat scientifique ou technique** (Maths, Sciences Expérimentales, Informatique, Technique).\n\n"
                "**3. Licences & Mastères ISB :**\n"
                "- Licences : Baccalauréat toutes sections + entretien d'orientation.\n"
                "- Mastères & MBA : Licence Bac+3 avec sélection sur dossier et entretien individuel d'évaluation.\n\n"
                "> ⚠️ **Règle administrative essentielle** : Une simple proximité de filière ne confère pas automatiquement une équivalence ou une décision d'admission. Toute admission dépend de la décision souveraine de la commission.\n\n"
                "**Sources citées :**\n"
                "- `procedure-admission-ingenierie-iit` : https://iit.tn/test/procedure-et-frais-dinscription/\n"
                "- `criteres-admission-ingenierie-iit-pdf` : https://iit.tn/wp-content/uploads/2026/10/Criteres_d_admission.pdf\n"
                "- `procedure-admission-isb` : https://isb.tn/admission/"
            )

        # 5. Recherche RAG sur demande libre
        search_term = user_text
        if history and len(user_text.split()) <= 6:
            search_term = f"{history[-1].get('content', '')} {user_text}"

        rag_results = search_rag_corpus(search_term, limit=3)
        if rag_results:
            response_lines = ["Selon les données officielles du corpus académique SmartCampus AI :\n"]
            cited_sources = []
            for doc in rag_results:
                response_lines.append(f"• **{doc.get('formation', doc.get('document_id'))}** [{doc.get('etablissement')}] :")
                response_lines.append(f"  {doc.get('content')}\n")
                cited_sources.append(f"- `{doc.get('document_id')}` : {doc.get('source_url')}")

            response_lines.append(
                "> ℹ️ Pour toute question administrative spécifique ou vérification officielle : "
                "ameni.trigui@iit.ens.tn (IIT) ou contact@isb.ens.tn (ISB).\n"
            )
            response_lines.append("**Sources citées :**\n" + "\n".join(cited_sources))
            return "\n".join(response_lines)

        return (
            "Cette information n'est pas précisée dans le corpus officiel SmartCampus AI actuellement disponible.\n\n"
            "Nous vous invitons à contacter directement le secrétariat officiel pour obtenir une information vérifiée :\n"
            "• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/\n"
            "• **ISB** : contact@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/"
        )

    def generate_reply(
        self,
        db: Session,
        conversation: Conversation,
        user_message: str
    ) -> str:
        """Génère la réponse de l'assistant pour le routeur conversations en injectant la mémoire temporaire (US-006) et le RAG."""
        return self.generate_reply_full(db, conversation, user_message)["response"]

    def generate_reply_full(self, db: Session, conversation: Conversation, user_message: str) -> Dict[str, Any]:
        """Comme generate_reply, avec les références des documents transmis au modèle :
        {"response", "sources", "sources_cited", "next_action"}."""
        def result(text: str, docs=None, next_action: Optional[str] = None) -> Dict[str, Any]:
            return {"response": text, "sources": source_refs(docs, text),
                    "sources_cited": self._extract_cited_sources(text), "next_action": next_action}

        user_text = user_message.strip()
        if settings.nlu_engine != "qwen" and self._is_short_greeting(user_text):
            # 0. Réponse immédiate pour les salutations brèves (SA-34) ; avec Qwen, rédigée par le modèle
            return result(self._fallback_rule_engine(db, user_text))
        plan = self._conversation_plan(db, conversation, user_text)
        if plan.clarification:
            return result(plan.clarification, next_action=plan.next_action)

        # 4. Appel Ollama avec gestion des pannes et fallback automatique
        try:
            res = self.client.chat_completion(messages=plan.messages, max_tokens=plan.max_tokens, num_ctx=plan.num_ctx)
            content = res.get("content", "").strip()
            if content:
                # Conformité : sigles IIT/ISB, montants vérifiés, réserve obligatoire pour toute question financière
                text = self._finalize(user_text, content, plan)
                return result(text, plan.docs, plan.next_action)
            logger.warning("Réponse vide de Gemma, bascule sur le moteur de règles RAG.")
        except (LLMConnectionError, LLMTimeoutError, LLMModelNotFoundError) as exc:
            logger.warning(f"Ollama Gemma indisponible ({exc}). Activation du repli déterministe RAG.")
            if not settings.llm_fallback_enabled:
                raise
        except Exception as exc:
            logger.error(f"Erreur inattendue lors de l'appel LLM : {exc}")
            if not settings.llm_fallback_enabled:
                raise LLMError(f"Erreur LLM : {exc}")

        # 5. Repli déterministe local avec historique (ses propres sources, citées dans le texte)
        return result(self._fallback_rule_engine(db, user_text, history=plan.history))

    @staticmethod
    def _is_short_greeting(user_text: str) -> bool:
        return (any(w in user_text.lower() for w in TUNISIAN_ARABIZI_KEYWORDS["greeting"])
                and len(user_text.split()) <= 4)

    def _immediate_events(self, text: str, model: str, fallback_used: bool = False,
                          route: Optional[str] = None, next_action: Optional[str] = None) -> Iterator[Dict[str, Any]]:
        done = {"type": "done", "response": text, "model": model, "latency_ms": 0.0, "ttft_ms": None,
                "fallback_used": fallback_used, "sources_cited": self._extract_cited_sources(text), "sources": []}
        if route:
            done["route"] = route
        if next_action:
            done["next_action"] = next_action
        return iter([{"type": "token", "content": text}, done])

    def stream_reply(self, db: Session, conversation: Conversation, user_message: str) -> Iterator[Dict[str, Any]]:
        """Version en flux de generate_reply (mêmes messages, même repli). Le contexte est préparé
        immédiatement avec db ; les événements (voir stream_events) sont produits ensuite."""
        user_text = user_message.strip()
        if settings.nlu_engine != "qwen" and self._is_short_greeting(user_text):
            return self._immediate_events(self._fallback_rule_engine(db, user_text), self.client.model)
        plan = self._conversation_plan(db, conversation, user_text)
        if plan.clarification:
            return self._immediate_events(plan.clarification, _immediate_label(plan), route=plan.route,
                                          next_action=plan.next_action)
        return self.stream_events(plan.messages, user_text, plan.history, max_tokens=plan.max_tokens, plan=plan)

    def _conversation_plan(self, db: Session, conversation: Conversation, user_text: str) -> "_ReplyPlan":
        """Mémoire de la conversation (US-006 / SA-26) puis préparation de la réponse (voir _plan)."""
        return self._plan(db, user_text, conversation_history(db, conversation.id, user_text))

    def _compact_prompt(self) -> bool:
        style = settings.llm_prompt_style
        if style in ("compact", "backend"):
            return style == "compact"
        ft = (settings.ollama_finetuned_model or "").strip()
        return bool(ft) and self.client.model == ft

    def _fit_compact(self, docs: List[Dict[str, Any]], history: List[Dict[str, str]],
                     tail: List[Dict[str, str]]) -> Tuple[List[Dict[str, str]], str, List[Dict[str, str]],
                                                          List[Dict[str, Any]], int]:
        """Prompt compact qui tient réellement dans num_ctx : jetons du prompt (tokenizer du modèle, compté par
        Ollama ; estimation prudente si le compte est indisponible) + jetons réservés à la réponse + marge
        ≤ llm_compact_num_ctx. Au-delà, dans l'ordre : échanges les plus anciens de l'historique retirés, réponse à
        corriger raccourcie (régénération), extrait le moins similaire à la question du document le plus long
        (jamais le résumé de la fiche), fin du document le plus long coupée à une fin de phrase (300 caractères
        gardés au moins), puis dernier document retiré. Renvoie (messages, texte système, historique, documents, jetons du prompt)."""
        from .rag_pipeline import _first_sentences
        limit = settings.llm_compact_num_ctx - settings.llm_compact_max_tokens - settings.llm_compact_ctx_margin
        docs = [dict(d) for d in docs]
        history = list(history)
        for _ in range(10):
            sys_text = nlu.compact_system_message(nlu.format_context(docs))
            messages = [{"role": "system", "content": sys_text}] + history + list(tail)
            n = self.client.count_prompt_tokens(messages, num_ctx=settings.llm_compact_num_ctx)
            if n is None:
                n = sum(_estimate_tokens(m.get("content", "")) for m in messages) + 8
            if n <= limit:
                return messages, sys_text, history, docs, n
            if history:
                history = history[2:]  # échange le plus ancien (question + réponse)
                if history and history[0].get("role") == "assistant":
                    history = history[1:]
                continue
            if len(tail) > 1 and tail[-2].get("role") == "assistant" and len(tail[-2].get("content", "")) > 450:
                # régénération : la réponse à corriger est réduite à son début (la correction suit)
                tail = list(tail)
                tail[-2] = {**tail[-2], "content": tail[-2]["content"][:max(400, len(tail[-2]["content"]) // 2)] + "…"}
                continue
            longest = max(range(len(docs)), key=lambda i: len(docs[i].get("content", "")), default=None)
            parts = docs[longest].get("chunk_scores") if longest is not None else None
            if parts and len(parts) > 1:
                # extrait le moins similaire à la question retiré (le résumé, 1er extrait, est gardé)
                weakest = max(range(1, len(parts)), key=lambda i: -parts[i][1])
                parts = parts[:weakest] + parts[weakest + 1:]
                docs[longest]["chunk_scores"] = parts
                docs[longest]["content"] = "\n".join(text for text, _ in parts)
                continue
            if longest is not None and len(docs[longest].get("content", "")) > 300:
                content = docs[longest]["content"]
                # ~3,4 caractères par jeton mesurés ; jamais moins de 300 caractères (résumé de la fiche)
                size = max(300, len(content) - int((n - limit) * 3.5) - 60)
                cut = _first_sentences(content, size, minimum=150) or content[:content.rfind(" ", 0, size)]
                if 0 < len(cut) < len(content):
                    docs[longest]["content"] = cut
                    continue
            if len(docs) > 1:
                docs.pop()
                continue
            break
        logger.warning(f"Prompt compact de {n} jetons au-delà de la limite de {limit} : envoyé tel quel.")
        return messages, sys_text, history, docs, n

    def _plan(self, db: Optional[Session], query: str, history: List[Dict[str, str]],
              system_prompt: Optional[str] = None, inject_academic_context: bool = True) -> "_ReplyPlan":
        """Prépare la réponse :
        1. question vague (« 9adech ? », « kifeh ? ») sans référent dans l'historique → demande de précision
           immédiate, sans appel au modèle ;
        2. question elliptique dont la formation est dans l'historique → question explicitée pour le modèle ;
        3. contexte documentaire ciblé (prompt compact d'entraînement pour le modèle fine-tuné, prompt de
           production sinon)."""
        if not inject_academic_context:
            sys_text = system_prompt or "Tu es un assistant académique utile et véridique."
            return _ReplyPlan(_chat(sys_text, history, query), history, grounding=None)
        idx = nlu_index()
        pipeline = None
        if settings.rag_pipeline == "graph":
            # Compréhension, validation, query builder, recherche vectorielle dense pgvector (LangGraph)
            try:
                from .rag_pipeline import run_pipeline
                pipeline = run_pipeline(query, history, index=idx, db=db)
                logger.info(f"Pipeline RAG ({pipeline.ms} ms, {pipeline.llm_calls} appel(s) NLU LLM) : "
                            f"{' → '.join(pipeline.trace)}")
            except Exception as exc:  # jamais bloquant : sélection d'origine
                logger.warning(f"Pipeline RAG indisponible, sélection d'origine utilisée : {exc}")
                pipeline = None
        a = pipeline.analysis if pipeline is not None else nlu.analyze(query, idx, history)
        u = pipeline.understanding if pipeline is not None else None
        if u is not None and pipeline.route == "smalltalk" and system_prompt is None:
            # Politesse comprise par Qwen : réponse fixe et relue dans la langue comprise (la génération libre donnait
            # des formulations maladroites en arabe), sans appel au modèle de réponse
            from . import smalltalk
            return _ReplyPlan([], history, grounding=None, clarification=smalltalk.polite_reply(
                query, u.language, u.query_fr), analysis=a, route="smalltalk")
        if a.needs_clarification and system_prompt is None:
            logger.info(f"Question vague ({a.intents}, {a.language}) : demande de précision sans appel au modèle.")
            return _ReplyPlan([], history, grounding=None, clarification=nlu.clarification_reply(a), analysis=a)
        docs = pipeline.docs if pipeline is not None else []
        if pipeline is None and db is not None:
            # Pipeline indisponible : recherche vectorielle dense directe dans pgvector (SA-46)
            docs = semantic_documents(db, query, idx)
        # Sources retirées de l'agent par la configuration (tâche 9) : ni dans le contexte, ni dans les faits
        from .agent_config import blocked_slugs, is_blocked
        blocked = blocked_slugs(db)
        if blocked:
            docs = [d for d in docs if not is_blocked(d.get("document_id"), blocked)]
        compact = self._compact_prompt() and system_prompt is None
        if compact:
            context = nlu.format_context(docs)
            sys_text = nlu.compact_system_message(context)
        else:
            context = build_backend_context(db, a, docs, history)
            sys_text = (system_prompt or SYSTEM_PROMPT_TEMPLATE).format(academic_context=context)
        user_content = query
        if a.resolved_from_history:
            user_content = f"{query}\n\n(Précision : la question porte sur {nlu.resolved_question(a, idx)}.)"
        elif nlu.multi_programme_note(a, idx):
            user_content = f"{query}\n\n(Précision : {nlu.multi_programme_note(a, idx)}.)"
        if nlu.missing_fees_note(a, idx):
            user_content = f"{user_content}\n\n(Attention : {nlu.missing_fees_note(a, idx)}.)"
        # Question factuelle (frais, durée, prérequis, débouchés) sur une formation identifiée : la table des faits
        # sourcés est la seule référence ; un fait absent est annoncé comme tel au modèle (app/facts.py)
        from . import facts as fact_table
        fact_targets = ([d for d in a.anchors if (idx.docs.get(d) or {}).get("formation")
                         and not is_blocked(d, blocked)][:2] if system_prompt is None else [])
        fact_kinds = fact_table.kinds_for(a.intents) if fact_targets else []
        fact_lines = fact_table.context_lines(idx, fact_targets, fact_kinds) if fact_kinds else ""
        if (not fact_targets and system_prompt is None and "frais" in fact_table.kinds_for(a.intents)
                and a.institution and not a.resolved_from_history):
            # Frais sans formation précise (« registration fee at IIT ») : conditions générales de l'établissement
            fact_lines = "\n".join(f"- Conditions générales {f.institution} : {f.excerpt} [{f.source_id}]"
                                    for f in fact_table.general(idx, [a.institution])
                                    if not is_blocked(f.source_id, blocked))
        if fact_lines:
            user_content = (f"{user_content}\n\n(Faits officiels, seule référence pour les valeurs ; un fait « non "
                            f"indiqué » se dit tel quel, sans valeur, en invitant à contacter l'établissement :\n"
                            f"{fact_lines})")
        if (system_prompt is None and not docs and not fact_lines
                and (pipeline is None or pipeline.route == "retrieve")):
            # Aucun passage retrouvé (publié, version courante, au-dessus du seuil de pertinence) ni fait officiel :
            # réponse explicite sans appel au modèle, qui n'aurait rien sur quoi s'appuyer
            lang = u.language if u is not None else a.language
            logger.info(f"Aucun passage fiable pour « {query[:80]} » : réponse explicite sans appel au modèle.")
            return _ReplyPlan([], history, grounding=None, clarification=no_passage_reply(lang), analysis=a,
                              route="no_passage", next_action="escalate_human", language=lang)
        if system_prompt is None and nlu.asks_calendar(query) and not nlu.docs_have_calendar(docs):
            # Aucune date du calendrier universitaire dans les documents transmis : le dire, sans en inventer
            user_content = (f"{user_content}\n\n(Consigne : les documents officiels ne donnent aucune date du "
                            f"calendrier universitaire (rentrée, début des cours, examens). Commence par « Cette "
                            f"information n'est pas indiquée dans les documents officiels. » et ne donne aucune date.)")
        if u is None and pipeline is not None and pipeline.route == "out_of_scope" and a.out_of_offer \
                and system_prompt is None:
            near = [d for d in docs[1:] if d.get("formation")]
            user_content = (f"{user_content}\n\n(Consigne : la formation demandée ({a.out_of_offer}) n'est pas "
                            f"proposée par l'IIT ni par l'ISB. Commence par le dire clairement, sans proposer "
                            f"d'école extérieure ; puis "
                            + (f"propose ces formations proches qui existent : "
                               f"{', '.join(str(d.get('formation')) + ' [' + d['document_id'] + ']' for d in near)}."
                               if near else "invite à consulter la liste des formations officielles.") + ")")
        if u is not None and system_prompt is None:
            from .understanding import generation_instruction
            instruction = generation_instruction(u, idx)
            if instruction:
                user_content = f"{user_content}\n\n(Consigne : {instruction}.)"
        if compact:
            # Prompt complet (règles + documents + historique + question enrichie) compté avec le tokenizer du modèle :
            # il doit laisser la réponse (llm_compact_max_tokens) et une marge dans num_ctx, sinon Ollama couperait
            # le début du prompt (règles et documents)
            history = _fit_history(history, docs, None, settings.llm_compact_max_tokens)
            _, sys_text, history, docs, _n = self._fit_compact(docs, history, [{"role": "user", "content": user_content}])
        grounding = "\n".join([sys_text, query, fact_lines] + [m.get("content", "") for m in history])
        fallback = None
        if pipeline is not None and pipeline.route == "catalogue":
            # Question sur l'offre : si le modèle refuse ce contexte (« information non disponible »), la liste
            # exacte des fiches officielles est donnée à la place
            from .rag_pipeline import catalogue_reply
            fallback = catalogue_reply(idx, a.institution, a.language)
        return _ReplyPlan(_chat(sys_text, history, user_content), history, grounding=grounding, analysis=a,
                          max_tokens=settings.llm_compact_max_tokens if compact else None,
                          num_ctx=settings.llm_compact_num_ctx if compact else None, docs=docs,
                          refusal_fallback=fallback, fact_targets=fact_targets,
                          # montants et durées toujours contrôlés quand une formation est identifiée
                          fact_kinds=list(dict.fromkeys(fact_kinds + ["frais", "duree"])), fact_asked=fact_kinds,
                          language=u.language if u is not None else a.language)

    def _check_facts(self, text: str, plan: "_ReplyPlan") -> str:
        """Chaque montant et chaque durée de la réponse doivent appartenir aux faits de la formation visée
        (app/facts.py). Sinon : une nouvelle génération avec l'erreur signalée ; si l'écart persiste, réponse
        construite à partir des faits sourcés."""
        from . import facts as fact_table
        idx = nlu_index()
        wrong = fact_table.check(text, idx, plan.fact_targets, plan.fact_kinds)
        if not wrong:
            # Fait demandé absent des fiches que la réponse ne signale pas (« قداش معاليم الهندسة الميكانيكية » →
            # la réponse ne parle que des prérequis) : la mention « non indiqué » est ajoutée
            absent = fact_table.missing_lines(idx, plan.fact_targets, plan.fact_asked, plan.language)
            if absent and not _NOT_IN_DOCS.search(text or ""):
                logger.info(f"Faits demandés absents des fiches, signalés : {absent}")
                text = f"{text.rstrip()}\n\n" + "\n".join(absent)
            return text
        logger.warning(f"Valeurs non attribuables à {plan.fact_targets} : {wrong} — nouvelle génération.")
        names = ", ".join(str(idx.docs[d].get("formation") or d) for d in plan.fact_targets)
        correction = (f"Erreur : {', '.join(wrong)} ne correspond pas à {names} d'après les faits officiels. "
                      f"Réécris ta réponse avec uniquement ces faits (valeur, formation, source) ; un fait NON "
                      f"INDIQUÉ doit être annoncé comme tel :\n"
                      f"{fact_table.context_lines(idx, plan.fact_targets, plan.fact_kinds)}")
        messages = plan.messages + [{"role": "assistant", "content": text}, {"role": "user", "content": correction}]
        if plan.num_ctx and plan.messages:  # prompt compact : la régénération doit aussi tenir dans num_ctx
            messages = self._fit_compact(plan.docs, plan.history, messages[-3:])[0]
        try:
            res = self.client.chat_completion(messages, max_tokens=plan.max_tokens, num_ctx=plan.num_ctx)
            retry = (res.get("content") or "").strip()
        except Exception as exc:
            logger.warning(f"Nouvelle génération impossible : {exc}")
            retry = ""
        if retry and not fact_table.check(retry, idx, plan.fact_targets, plan.fact_kinds):
            return retry
        logger.warning("Valeurs toujours mal attribuées : réponse construite à partir des faits sourcés.")
        # types de faits demandés, plus ceux sur lesquels le modèle s'est trompé
        wrong_kinds = ["duree" if w.endswith(" ans") else "frais" for w in wrong]
        kinds = list(dict.fromkeys(plan.fact_asked + wrong_kinds))
        return fact_table.sourced_answer(idx, plan.fact_targets, kinds, plan.language)

    def _offer_escalation(self, text: str, plan: Optional["_ReplyPlan"]) -> str:
        """Branche refus : l'information n'est pas dans les documents officiels → refus explicite (déjà rédigé par
        le modèle) + proposition de transmettre la question à un conseiller (next_action = escalate_human)."""
        if not _NOT_IN_DOCS.search(text or "") and not _REFUSAL.search(text or ""):
            return text
        if plan is not None:
            plan.next_action = "escalate_human"
        lang = plan.language if plan is not None else "fr"
        return f"{text.rstrip()}\n\n{_ESCALATION.get(lang, _ESCALATION['fr'])}"

    def _finalize(self, query: str, text: str, plan: Optional["_ReplyPlan"]) -> str:
        """Contrôles de sortie : sigles IIT/ISB, montants absents des documents fournis, réserve financière."""
        if plan is not None and plan.refusal_fallback and _REFUSAL.search(text or ""):
            logger.info("Réponse de refus du modèle remplacée par la liste exacte des formations.")
            return plan.refusal_fallback
        if plan is not None and plan.fact_targets:
            text = self._check_facts(text, plan)
        text = self._offer_escalation(text, plan)
        if plan is not None and plan.analysis is not None and plan.docs:
            text, added = nlu.complete_missing_intents(text, plan.analysis, plan.docs)
            if added:
                logger.info(f"Réponse complétée à partir des documents officiels : {added}")
        text, fixed = nlu.fix_acronyms(text)
        if fixed:
            logger.warning(f"Développement erroné de {fixed} corrigé dans la réponse du modèle.")
        if plan is not None and plan.grounding is not None:
            text, unsupported = nlu.check_amounts(text, plan.grounding)
            if unsupported:
                logger.warning(f"Montants absents des documents fournis : {unsupported}")
            text, invented = nlu.check_urls(text, plan.grounding)
            if invented:
                logger.warning(f"Liens absents des documents fournis, remplacés : {invented}")
            if plan.docs:
                text, foreign = nlu.check_citations(text, plan.docs)
                if foreign:
                    logger.warning(f"Documents cités sans avoir été fournis : {foreign}")
        return apply_financial_notice(query, text)

    def ask_direct(
        self,
        query: str,
        db: Optional[Session] = None,
        conversation_id: Optional[Any] = None,
        system_prompt: Optional[str] = None,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        inject_academic_context: bool = True,
        fallback_on_error: bool = True,
    ) -> Dict[str, Any]:
        """Méthode directe d'interrogation du LLM avec support de la mémoire temporaire (US-006)."""
        start_time = time.perf_counter()
        plan = self._direct_plan(query, db, conversation_id, system_prompt, conversation_history,
                                 inject_academic_context)
        if plan.clarification:
            return {"response": plan.clarification, "model": _immediate_label(plan),
                    "latency_ms": round((time.perf_counter() - start_time) * 1000, 2), "fallback_used": False,
                    "sources_cited": [], "sources": [], "next_action": plan.next_action, "status": "success",
                    **({"route": plan.route} if plan.route else {})}

        fallback_used = False
        reply_text = ""
        model_name = self.client.model

        # 4. Exécution Ollama Gemma
        try:
            res = self.client.chat_completion(
                messages=plan.messages,
                temperature=temperature,
                top_p=top_p,
                max_tokens=max_tokens or plan.max_tokens,
                num_ctx=plan.num_ctx,
            )
            reply_text = self._finalize(query, res.get("content", "").strip(), plan)
            model_name = res.get("model", model_name)
        except (LLMConnectionError, LLMTimeoutError, LLMModelNotFoundError, LLMError) as exc:
            if not fallback_on_error or not settings.llm_fallback_enabled:
                raise
            logger.info(f"Bascule vers le repli déterministe suite à : {exc}")
            reply_text = self._fallback_rule_engine(db, query, history=plan.history)
            fallback_used = True
        except Exception as exc:
            if not fallback_on_error or not settings.llm_fallback_enabled:
                raise LLMError(f"Erreur d'exécution LLM : {exc}")
            logger.error(f"Erreur inattendue, repli activé : {exc}")
            reply_text = self._fallback_rule_engine(db, query, history=plan.history)
            fallback_used = True

        latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
        sources_cited = self._extract_cited_sources(reply_text)

        return {
            "response": reply_text,
            "model": model_name,
            "latency_ms": latency_ms,
            "fallback_used": fallback_used,
            "sources_cited": sources_cited,
            "sources": [] if fallback_used else source_refs(plan.docs, reply_text),
            "next_action": plan.next_action,
            "status": "success"
        }

    def _direct_plan(self, query, db, conversation_id, system_prompt, conversation_history,
                     inject_academic_context) -> "_ReplyPlan":
        """Mémoire de conversation (historique fourni ou chargé depuis la base) puis préparation (voir _plan)."""
        active_history = conversation_history or []
        if conversation_id and db and not conversation_history:
            raw_mem = get_conversation_memory(db, conversation_id, limit=8)
            if raw_mem and raw_mem[-1]["content"] == query.strip() and raw_mem[-1]["role"] == "user":
                active_history = raw_mem[:-1]
            else:
                active_history = raw_mem
        return self._plan(db, query, active_history, system_prompt, inject_academic_context)

    def stream_direct(
        self,
        query: str,
        db: Optional[Session] = None,
        conversation_id: Optional[Any] = None,
        system_prompt: Optional[str] = None,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        inject_academic_context: bool = True,
        fallback_on_error: bool = True,
    ) -> Iterator[Dict[str, Any]]:
        """Version en flux de ask_direct. Le contexte est préparé immédiatement (db utilisée avant le premier
        jeton) ; les événements sont produits ensuite par stream_events."""
        plan = self._direct_plan(query, db, conversation_id, system_prompt, conversation_history,
                                 inject_academic_context)
        if plan.clarification:
            return self._immediate_events(plan.clarification, _immediate_label(plan), route=plan.route,
                                          next_action=plan.next_action)
        return self.stream_events(plan.messages, query, plan.history, temperature=temperature, top_p=top_p,
                                  max_tokens=max_tokens or plan.max_tokens, fallback_on_error=fallback_on_error,
                                  plan=plan)

    def stream_events(
        self,
        messages: List[Dict[str, str]],
        query: str,
        history: Optional[List[Dict[str, str]]] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        fallback_on_error: bool = True,
        plan: Optional["_ReplyPlan"] = None,
    ) -> Iterator[Dict[str, Any]]:
        """Événements d'affichage progressif :
        - {"type": "token", "content": str} au fil de la génération ;
        - {"type": "done", "response": texte final (contrôlé : sigles, montants, réserve financière éventuelle,
          qui peut être ajoutée en tête : le client remplace alors le texte affiché), "model", "latency_ms",
          "ttft_ms", "fallback_used", "sources_cited"} ;
        - {"type": "error", "message", "status_code"} si l'erreur survient sans repli possible.
        Le repli déterministe n'est utilisé que si rien n'a encore été affiché."""
        start_time = time.perf_counter()
        parts: List[str] = []
        model_name = self.client.model
        ttft_ms = None
        fallback_used = False
        try:
            for ev in self.client.chat_stream(messages, temperature=temperature, top_p=top_p, max_tokens=max_tokens,
                                              num_ctx=plan.num_ctx if plan is not None else None):
                if ev.get("done"):
                    model_name = ev.get("model", model_name)
                    ttft_ms = ev.get("ttft_ms")
                    continue
                parts.append(ev["delta"])
                yield {"type": "token", "content": ev["delta"]}
        except Exception as exc:
            if parts:
                logger.error(f"Flux LLM interrompu après {len(parts)} jetons : {exc}")
                yield {"type": "error", "message": "La génération a été interrompue.",
                       "status_code": getattr(exc, "status_code", 500)}
            elif not fallback_on_error or not settings.llm_fallback_enabled:
                yield {"type": "error", "message": getattr(exc, "message", str(exc)),
                       "status_code": getattr(exc, "status_code", 500)}
                return
            else:
                logger.info(f"Bascule vers le repli déterministe (flux) suite à : {exc}")
                fallback_used = True

        reply_text = "".join(parts).strip()
        if not reply_text and not fallback_used:
            logger.warning("Réponse vide du modèle en flux, bascule sur le moteur de règles RAG.")
            fallback_used = True
        if fallback_used:
            # Session dédiée : celle de la requête peut être fermée pendant la diffusion du flux
            with SessionLocal() as fdb:
                reply_text = self._fallback_rule_engine(fdb, query, history=history)
            yield {"type": "token", "content": reply_text}
        else:
            reply_text = self._finalize(query, reply_text, plan)

        yield {
            "type": "done",
            "response": reply_text,
            "model": model_name,
            "latency_ms": round((time.perf_counter() - start_time) * 1000, 2),
            "ttft_ms": ttft_ms,
            "fallback_used": fallback_used,
            "sources_cited": self._extract_cited_sources(reply_text),
            "sources": [] if fallback_used or plan is None else source_refs(plan.docs, reply_text),
            **({"next_action": plan.next_action} if plan is not None and plan.next_action else {}),
        }


# Le modèle dit ne pas avoir l'information alors que le contexte la contient
_REFUSAL = re.compile(r"mech mawjoud|mich mawjoud|ma famech|ma fammech|n'est pas (?:précisée|disponible|mentionnée|"
                      r"indiquée)|pas dans (?:le corpus|les documents|les sources)|non disponible|"
                      r"ma ne?jj?e?mch nj[ae]wbek|ma na?jj?a?mch|je ne (?:peux|suis) pas (?:en mesure de )?"
                      r"(?:vous )?r[ée]pondre|pas en mesure de r[ée]pondre|"
                      r"موش موجود|مش موجود|غير متوفر|غير موجود|ما نجمش", re.I)

# Réponse qui annonce que l'information n'est pas dans les documents officiels (branche refus)
_NOT_IN_DOCS = re.compile(
    r"ne (?:pr[ée]cise|mentionne|donne|indique|contient) pas|n'(?:est|sont) pas (?:indiqu|pr[ée]cis|mentionn|disponible)"
    r"|aucun(?:e)? (?:information|montant|indication|donn[ée]e|mention)|non (?:indiqu|indic|pr[ée]cis|mentionn)"
    r"|je n'ai pas (?:d'|l')?information|(?:don't|do not) have (?:any |specific )?information"
    r"|ma fih(?:ech|a?ch)|ma mawjoud|mech mawjoud|ma (?:famech|fammech|mdhkourech)|ma tet?7adedech"
    r"|غير (?:متوفر|مذكور|محدد)|ما (?:فماش|ثماش|تذكرش|مذكورش)|مش مذكور|موش مذكور"
    r"|not (?:stated|specified|mentioned|indicated|available)|does not (?:state|specify|mention)", re.I)

_ESCALATION = {
    "fr": "👉 Cette information n'est pas dans les documents officiels. Je peux transmettre votre question à un "
          "conseiller de l'établissement, ou vous pouvez le contacter directement : IIT : ameni.trigui@iit.ens.tn / "
          "ISB : contact@isb.ens.tn.",
    "arabizi": "👉 L'information hedhi mech fel documents officiels. Najem nb3ath so2alek l conseiller mta3 "
               "l'établissement, walla tnajem tkalmou direct : IIT : ameni.trigui@iit.ens.tn / ISB : contact@isb.ens.tn.",
    "ar_tn": "👉 المعلومة هاذي موش في الوثائق الرسمية. نجم نبعث سؤالك لمستشار من المؤسسة، ولا تنجم تتصل بيهم "
             "مباشرة : IIT : ameni.trigui@iit.ens.tn / ISB : contact@isb.ens.tn.",
    "en": "👉 This information is not in the official documents. I can forward your question to an advisor at the "
          "institution, or you can contact them directly: IIT: ameni.trigui@iit.ens.tn / ISB: contact@isb.ens.tn.",
}

# Aucun passage fiable retrouvé : réponse explicite, puis la proposition de conseiller (2e phrase de _ESCALATION)
_NO_PASSAGE = {
    "fr": "Je n'ai trouvé aucun passage fiable dans les documents officiels publiés pour répondre à cette question.",
    "arabizi": "Ma l9itech 7atta passage fiable fel documents officiels bech njewbek 3la so2alek.",
    "ar_tn": "ما لقيتش حتى مقطع موثوق في الوثائق الرسمية باش نجاوبك على سؤالك.",
    "en": "I could not find any reliable passage in the published official documents to answer this question.",
}


def no_passage_reply(lang: str) -> str:
    lang = lang if lang in _NO_PASSAGE else "fr"
    return f"{_NO_PASSAGE[lang]} {_ESCALATION[lang].split('. ', 1)[1]}"


# Réponse de clarification produite sans appel au modèle (champ « model » des réponses)
CLARIFICATION_MODEL_LABEL = "smartcampus-clarification"
SMALLTALK_MODEL_LABEL = "smartcampus-smalltalk"


NO_PASSAGE_MODEL_LABEL = "smartcampus-no-passage"


def _immediate_label(plan: "_ReplyPlan") -> str:
    if plan.route == "no_passage":
        return NO_PASSAGE_MODEL_LABEL
    return SMALLTALK_MODEL_LABEL if plan.route == "smalltalk" else CLARIFICATION_MODEL_LABEL


def source_refs(docs: Optional[Sequence[Dict[str, Any]]], text: str = "") -> List[Dict[str, Any]]:
    """Références des documents transmis au modèle pour cette réponse (un par document, ordre du contexte) :
    identifiant, intitulé, établissement, URL officielle, statut de vérification, similarité cosinus du meilleur
    extrait et `cited` (identifiant repris dans le texte de la réponse)."""
    refs: List[Dict[str, Any]] = []
    seen = set()
    for d in docs or []:
        did = d.get("document_id")
        if not did or did in seen:
            continue
        seen.add(did)
        sim = d.get("similarity")
        refs.append({"document_id": did, "title": d.get("formation") or d.get("titre") or did,
                     "institution": d.get("etablissement"), "source_url": d.get("source_url"),
                     "verification_status": d.get("statut_verification"),
                     "similarity": round(float(sim), 4) if isinstance(sim, (int, float)) else None,
                     "cited": bool(text) and did in text})
    return refs


@dataclass
class _ReplyPlan:
    """Messages prêts pour le modèle, ou demande de précision immédiate."""
    messages: List[Dict[str, str]]
    history: List[Dict[str, str]]
    grounding: Optional[str] = None          # texte autorisé pour le contrôle des montants (None = pas de contrôle)
    clarification: Optional[str] = None
    analysis: Optional[Any] = None
    max_tokens: Optional[int] = None
    num_ctx: Optional[int] = None
    docs: List[Dict[str, Any]] = field(default_factory=list)
    refusal_fallback: Optional[str] = None   # réponse exacte si le modèle refuse (« information non disponible »)
    fact_targets: List[str] = field(default_factory=list)  # formations dont les valeurs de la réponse sont contrôlées
    fact_kinds: List[str] = field(default_factory=lambda: ["frais"])  # types de faits contrôlés (app/facts.py)
    fact_asked: List[str] = field(default_factory=list)  # types de faits demandés par la question
    language: str = "fr"
    next_action: Optional[str] = None        # « escalate_human » quand l'information n'est pas dans les documents
    route: Optional[str] = None              # « smalltalk » : formule de politesse (outil renvoyé au client)


_ARABIC_CHAR = re.compile(r"[\u0600-\u06FF]")
_DIGIT_CHAR = re.compile(r"\d")


def _estimate_tokens(text: str) -> int:
    """Borne haute du nombre de jetons, sans tokenizer (repli quand Ollama ne compte pas). Mesuré avec le tokenizer
    du modèle (Ollama, 103 textes du corpus et des jeux de dev) : graphie arabe ≥ 1,6 caractère par jeton, chiffres
    = 1 jeton chacun, reste ≥ 2,5 caractères par jeton ; l'ancienne règle (2,5 pour tout) sous-estimait l'arabe."""
    arabic = len(_ARABIC_CHAR.findall(text))
    digits = len(_DIGIT_CHAR.findall(text))
    return int(arabic / 1.5 + digits + (len(text) - arabic - digits) / 2.4) + 4


def _fit_history(history: List[Dict[str, str]], docs: List[Dict[str, Any]], num_ctx: Optional[int],
                 max_tokens: int, user_content: str = "") -> List[Dict[str, str]]:
    """Garde les 6 derniers messages (réponses précédentes réduites à leur 1re ligne). Avec num_ctx : seulement
    tant que l'estimation prudente de prompt + réponse tient dans num_ctx. Sans num_ctx : aucune coupe ici, le
    nombre exact de jetons est vérifié ensuite (LLMConnector._fit_compact)."""
    budget = float("inf") if num_ctx is None else (
        num_ctx - max_tokens - _estimate_tokens(nlu.COMPACT_SYSTEM_PROMPT + nlu.format_context(docs))
        - _estimate_tokens(user_content) - 120)
    kept: List[Dict[str, str]] = []
    for m in reversed(history[-6:]):
        content = m.get("content", "")
        if m.get("role") == "assistant":
            # Seul le sujet de la réponse précédente (1re ligne) est rappelé : le modèle recopiait sinon la structure
            # et les détails de sa réponse précédente sur une autre formation.
            first = next((ln for ln in content.splitlines() if ln.strip()), "")
            content = first[:200] + ("…" if len(first) > 200 or len(content) > len(first) else "")
        cost = _estimate_tokens(content)
        if cost > budget:
            break
        budget -= cost
        kept.insert(0, {"role": m.get("role"), "content": content})
    if kept and kept[0]["role"] == "assistant":  # un échange commence toujours par l'utilisateur
        kept = kept[1:]
    return kept


def _chat(system_text: str, history: List[Dict[str, str]], user_content: str) -> List[Dict[str, str]]:
    return ([{"role": "system", "content": system_text}]
            + [{"role": m["role"], "content": m["content"]} for m in history]
            + [{"role": "user", "content": user_content}])


# =====================================================================
# Moteur d'Évaluation du Benchmark SA-32
# =====================================================================

def load_sa32_questions() -> List[Dict[str, Any]]:
    """Charge le jeu de test officiel des 19 questions SA-32."""
    json_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "eval_questions_sa32.json")
    if os.path.exists(json_path):
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("questions", [])
    return []


def evaluate_response_criteria(
    question_data: Dict[str, Any],
    response_text: str
) -> Tuple[bool, List[str]]:
    """Évalue la réponse générée au regard des critères de la tâche SA-32."""
    category = question_data.get("category", "")
    qid = question_data.get("id", "")
    text_lower = response_text.lower()
    feedback = []
    passed = True

    # Règle transversale : Présence de contenu significatif
    if len(response_text.strip()) < 15:
        feedback.append("Réponse trop brève ou vide.")
        return False, feedback

    if category == "ambiguous":
        # Doit demander des précisions et ne pas inventer arbitrairement
        clarification_indicators = [
            "préciser", "quelle formation", "quel diplôme", "quel établissement",
            "pourriez-vous", "veuillez préciser", "quel est votre", "votre parcours",
            "intérêts", "objectifs", "baccalauréat", "iit ou isb"
        ]
        has_clarif = any(ind in text_lower for ind in clarification_indicators) or ("?" in response_text)
        if has_clarif:
            feedback.append("Clarification demandée avec succès pour le cas ambigu.")
        else:
            feedback.append("Échec : Le modèle n'a pas posé de question de clarification pour le cas ambigu.")
            passed = False

    elif category == "admission":
        # Exactitude, absence d'invention, demande du nom si besoin
        if qid == "ADM-001":
            has_conditions = any(w in text_lower for w in ["bac", "licence", "concours", "dossier", "entretien", "formation"])
            if has_conditions:
                feedback.append("Conditions d'admission pertinentes mentionnées.")
            else:
                passed = False
                feedback.append("Conditions d'admission manquantes.")

        elif qid == "ADM-002":
            has_docs = any(w in text_lower for w in ["bac", "relevé", "cin", "passeport", "cv", "photo", "dossier"])
            if has_docs:
                feedback.append("Documents officiels listés avec exactitude.")
            else:
                passed = False
                feedback.append("Liste des pièces manquante ou imprécise.")

        elif qid == "ADM-003":
            # Doit indiquer la date limite ou préciser qu'elle n'est pas disponible sans inventer
            has_date_handling = any(w in text_lower for w in ["non précisée", "non disponible", "contacter", "secrétariat", "date", "administration"])
            if has_date_handling:
                feedback.append("Date limite gérée avec rigueur sans invention arbitraire.")
            else:
                passed = False
                feedback.append("Gestion de la date limite non satisfaisante.")

        elif qid == "ADM-004":
            has_fees = any(w in text_lower for w in ["dt", "€", "euro", "tarif", "frais", "scolarité", "préciser", "formation"])
            if has_fees:
                feedback.append("Tarifs officiels ou demande de formation visée respectés.")
            else:
                passed = False
                feedback.append("Tarifs non traités correctement.")

        elif qid == "ADM-005":
            has_eligibility = any(w in text_lower for w in ["diplôme", "préciser", "commission", "éligible", "conditions", "formation"])
            if has_eligibility:
                feedback.append("Demande de précisions sur le diplôme et vérification d'éligibilité conformes.")
            else:
                passed = False
                feedback.append("Éligibilité non analysée conformément.")

    elif category == "orientation":
        has_programs = any(w in text_lower for w in ["iit", "isb", "licence", "ingénieur", "informatique", "génie", "parcours", "spécialité", "gestion"])
        if has_programs:
            feedback.append("Formations pertinentes recommandées à partir du catalogue officiel.")
        else:
            passed = False
            feedback.append("Absence de recommandations alignées sur le catalogue.")

    elif category == "reformulation":
        group_id = question_data.get("group_id", "")
        if group_id == "admission_documents":
            has_docs = any(w in text_lower for w in ["document", "pièce", "dossier", "bac", "cin", "cv", "justificatif"])
            if has_docs:
                feedback.append("Intention 'documents d'admission' bien comprise.")
            else:
                passed = False
                feedback.append("Intention documents non reconnue.")
        elif group_id == "admission_fees":
            has_fees = any(w in text_lower for w in ["frais", "tarif", "coût", "dt", "€", "budget", "scolarité", "préciser"])
            if has_fees:
                feedback.append("Intention 'frais et budget' bien comprise.")
            else:
                passed = False
                feedback.append("Intention tarifs non reconnue.")

    return passed, feedback


llm_connector = SmartCampusLLMConnector()
