"""Compréhension des questions par Qwen (sortie JSON structurée) et liaison des formations aux fiches officielles.

Un seul appel au modèle de conversation déjà chargé (pas de second modèle en VRAM) : le schéma JSON est imposé par
Ollama (« format »), la réflexion de Qwen3 est désactivée, la température est nulle. Le modèle renvoie la langue,
l'intention, l'établissement cité, les formations citées avec leur rôle, s'il s'agit d'une suite de conversation,
et la question reformulée en français (les fiches officielles sont en français).

Le modèle ne choisit jamais un identifiant de fiche : chaque formation qu'il nomme est reliée au corpus par les noms
officiels des fiches (correspondance exacte, puis similarité d'embeddings). L'établissement est celui de la fiche
reliée. En cas d'erreur, de délai dépassé ou de JSON inutilisable, l'analyse par règles (app/llm_nlu.py) prend le
relais : elle ne sert plus qu'en secours.
"""
from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import httpx
import numpy as np

from . import llm_nlu as nlu
from .config import settings

logger = logging.getLogger(__name__)

INTENTS = ("catalogue", "frais", "bourse", "admission", "procedure", "debouches", "contenu", "duree", "comparaison",
           "orientation", "parcours", "politesse", "hors_offre", "imprecis", "autre")
ROLES = ("cible", "fait", "encours", "compare")   # visée / déjà obtenue / suivie actuellement / comparée
LANGS = ("fr", "arabizi", "ar_tn", "en")

# Intention → intentions documentaires de l'analyse historique (contrôles et compléments de réponse existants)
DOC_INTENTS = {"frais": ["frais"], "bourse": ["bourse"], "admission": ["admission"], "procedure": ["procedure"],
               "debouches": ["debouches"], "contenu": ["modules"], "duree": ["duree"], "parcours": ["admission"]}

# Clés courtes : sur la RTX 3050 (4 Go), une partie de Qwen tourne sur le CPU (~15 jetons/s) ; chaque jeton de
# sortie compte (sortie mesurée : ~100 jetons avec des clés longues, ~40 avec ce schéma)
SCHEMA = {
    "type": "object",
    "properties": {
        "but": {"type": "string", "enum": list(INTENTS)},
        "langue": {"type": "string", "enum": list(LANGS)},
        "etab": {"type": "string", "enum": ["IIT", "ISB", "-"]},
        "form": {"type": "array", "maxItems": 2, "items": {
            "type": "object",
            "properties": {"nom": {"type": "string", "maxLength": 40}, "role": {"type": "string", "enum": list(ROLES)}},
            "required": ["nom", "role"]}},
        "suite": {"type": "boolean"},
        "fr": {"type": "string", "maxLength": 70},
    },
    "required": ["but", "etab", "form", "fr", "langue", "suite"],
}

_SYSTEM = """Analyse le message envoyé à l'assistant d'orientation de l'IIT et de l'ISB (Sfax), écrit en français, \
anglais, arabe tunisien (écriture arabe) ou Arabizi (tunisien en lettres latines, chiffres 3=ع 5=خ 7=ح 9=ق). \
Réponds uniquement par le JSON.

but = l'intention principale ; indices (fr / Arabizi / arabe / anglais) :
- frais : prix, coût, payer, frais / 9adech, b9adech, yetkallef, nkhalles, flous / قداش، بقداش، نخلص، معاليم، يتكلف / fee, tuition, cost, how much
- duree : nombre d'années / 9adech men 3am, sne, snin, tdoum / قداش من عام، سنين، يدوم / how many years, how long
- contenu : matières, programme, présentation, langue des cours / mawed, na9raw, fiha / مواد، نقراو، يقراو، فيها / what is taught
- admission : conditions d'accès, qui peut entrer / chourout, lazem, yelzem, ynajem yod5el / شروط، ينجم يدخل، يلزم / requirements, eligible
- procedure : comment s'inscrire, préinscription, dossier, concours / kifeh netsajel / كيفاش نسجل / how to apply, register
- bourse : bourse, aide sociale, réduction des frais pour les meilleurs / menha / منحة، إعانة، تخفيض / scholarship, discount
- debouches : métiers après la formation / khedma ba3d, win nekhdem / الخدمة بعد / jobs, careers
- catalogue : liste des formations proposées
- comparaison : différence entre deux formations / far9 bin, chnowa el far9 / الفرق بين / difference, vs
- parcours : a déjà obtenu ou suit un diplôme (kamalt, 5lest, 3andi, كملت، عندي، I finished, j'ai) et demande la suite
- orientation : centres d'intérêt ou métier souhaité (n7eb nekhdem fel…, نحب نخدم في…) sans formation nommée
- hors_offre : discipline que l'IIT et l'ISB ne proposent pas : médecine, dentaire, pharmacie, soins infirmiers \
(tamridh), kinésithérapie, vétérinaire, aviation/pilote, psychologie, journalisme, sport, beaux-arts, musique, \
agronomie, biologie, traduction. L'offre couvre l'ingénierie, l'informatique, l'architecture, la gestion, \
l'économie, la finance, la comptabilité, le marketing, la logistique et le droit.
- politesse : salutation, remerciement, au revoir, sans autre demande
- autre : question sur l'établissement ou la vie étudiante hors formations (logement, foyer, restaurant, \
transport, parking, clubs, dates de rentrée ou d'examens — quand, wa9tech, وقتاش، امتى —, salaires…) : ni \
politesse ni imprecis
- imprecis : demande (prix, durée, conditions, débouchés…) sans formation nommée et sans échange précédent qui la \
précise (« 9adech ? », « شنوة الشروط ؟ », « et les métiers ? ») ; ne jamais deviner la formation
Une question de coût (9adech / قداش + payer, frais, معاليم) est frais, pas admission ; « 9adech men 3am » est duree ;
une réduction ou exonération des frais (mérite, excellence, aide sociale, تخفيض، إعفاء) est bourse, pas frais.

form : formations écrites dans le message, ou reprises de l'échange précédent ; [] sinon. Jamais de formation \
absente des deux. « cycle ingénieur » sans spécialité, « prépa » et « architecture » sont des formations (nom : \
Cycle ingénieur, Cycle préparatoire, Architecture). nom court en français (2 à 5 mots), niveau compris (Licence, Master, Mastère, Génie = cycle \
ingénieur : « هندسة » = Génie…, « ليسانس » = Licence…). role : cible (sujet), fait (déjà obtenue), encours (suivie \
actuellement), compare (comparaison).
suite : true si le message prolonge l'échange précédent. Suite elliptique (« et pour X ? », « w el X ? », \
« and X? », « و X ؟ ») : même but que la question précédente de l'utilisateur, sur la formation X seule.
etab : IIT ou ISB seulement s'il est écrit dans le message, sinon -.
langue : fr, en, ar_tn (écriture arabe) ou arabizi.
fr : mots-clés de la demande en français (3 à 8 mots)."""

_EXAMPLES_FILE = Path(__file__).resolve().parent.parent / "data" / "nlu_examples.json"
N_EXAMPLES = 8   # exemples les plus proches de la question (sur 49)


def _load_examples() -> List[Dict[str, Any]]:
    try:
        return json.loads(_EXAMPLES_FILE.read_text(encoding="utf-8"))["examples"]
    except (OSError, ValueError, KeyError):
        return []


EXAMPLES: List[Dict[str, Any]] = _load_examples()
_EX_MATRIX: Dict[str, Any] = {}


def _example_text(ex: Dict[str, Any]) -> str:
    return f"Contexte (échange précédent) :\n{ex['ctx']}\n\nMessage : {ex['q']}" if ex.get("ctx") else ex["q"]


def select_examples(query: str, k: int = N_EXAMPLES) -> List[Dict[str, Any]]:
    """Exemples de la banque les plus proches de la question (similarité d'embeddings) ; sans embeddings, un
    exemple par intention."""
    if not EXAMPLES:
        return []
    try:
        from .embeddings import get_embedder
        emb = get_embedder()
        if _EX_MATRIX.get("name") != emb.name:
            _EX_MATRIX.update(name=emb.name, m=emb.embed_documents([ex["q"] for ex in EXAMPLES]))
        q = emb.embed_documents([query])[0]
        order = np.argsort(-(_EX_MATRIX["m"] @ q))[:k]
        chosen = [EXAMPLES[int(i)] for i in order]
    except Exception as exc:
        logger.info(f"Sélection d'exemples par embeddings indisponible ({exc}) : exemples fixes.")
        seen, chosen = set(), []
        for ex in EXAMPLES:
            if ex["out"]["but"] not in seen:
                seen.add(ex["out"]["but"])
                chosen.append(ex)
        chosen = chosen[:k]
    return list(reversed(chosen))  # le plus proche juste avant la question


@dataclass
class Understanding:
    language: str
    intent: str
    institution: Optional[str]
    targets: List[str] = field(default_factory=list)      # fiches visées (cible ou comparée), dans l'ordre cité
    compared: List[str] = field(default_factory=list)
    completed: List[str] = field(default_factory=list)    # parcours terminé : contexte, jamais le sujet
    current: List[str] = field(default_factory=list)      # parcours en cours
    follow_up: bool = False
    query_fr: str = ""
    mentions: List[Dict[str, str]] = field(default_factory=list)
    unlinked: List[str] = field(default_factory=list)     # formations nommées sans fiche correspondante
    source: str = "qwen"                                  # "qwen" ou "rules" (secours)
    ms: float = 0.0
    json_ok: Optional[bool] = None                        # sortie de Qwen valide (JSON + schéma) ; None : pas d'appel


# ---------------------------------------------------------------------------
# Appel au modèle
# ---------------------------------------------------------------------------
def _catalogue_text(index: nlu.CorpusIndex) -> str:
    lines = []
    for inst in ("IIT", "ISB"):
        names = [str(d["formation"]) for k, d in index.docs.items()
                 if d.get("etablissement") == inst and d.get("formation") and "-demo-" not in k]
        lines.append(f"{inst} : " + " ; ".join(names))
    return "\n".join(lines)


def _user_message(query: str, history: Sequence[Dict[str, str]]) -> str:
    recent = [m for m in history if m.get("role") in ("user", "assistant") and m.get("content")][-2:]
    if not recent:
        return query
    ctx = "\n".join(f"{'utilisateur' if m['role'] == 'user' else 'assistant'} : {m["content"][:160]}" for m in recent)
    return f"Contexte (échange précédent) :\n{ctx}\n\nMessage : {query}"


def build_messages(query: str, history: Sequence[Dict[str, str]], index: nlu.CorpusIndex) -> List[Dict[str, str]]:
    # Pas de liste des formations dans le prompt : le modèle la recopiait (formations inventées) ; la liaison aux
    # fiches est faite par ProgrammeLinker. Exemples choisis selon la question (prompt plus court : ~1 000 jetons).
    msgs = [{"role": "system", "content": _SYSTEM}]
    for ex in select_examples(query):
        msgs += [{"role": "user", "content": _example_text(ex)},
                 {"role": "assistant", "content": json.dumps(ex["out"], ensure_ascii=False, sort_keys=True,
                                                             separators=(",", ":"))}]
    msgs.append({"role": "user", "content": _user_message(query, history)})
    return msgs


def _model_loaded(model: str) -> Optional[bool]:
    """Le modèle est-il déjà en mémoire dans Ollama ? (None : impossible à savoir)"""
    try:
        with httpx.Client(timeout=2.0) as client:
            r = client.get(f"{settings.ollama_base_url.rstrip('/')}/api/ps")
            r.raise_for_status()
        names = {m.get("name") for m in r.json().get("models") or []} | \
                {m.get("model") for m in r.json().get("models") or []}
        return model in names or f"{model}:latest" in names
    except Exception:
        return None


# Dernier échec de l'appel (cause journalisée et exposée aux mesures)
LAST_ERROR: Dict[str, str] = {}


def valid_output(data: Any) -> bool:
    """Sortie conforme au schéma : clés obligatoires, valeurs dans les listes fermées, formations bien formées."""
    if not isinstance(data, dict) or any(k not in data for k in SCHEMA["required"]):
        return False
    if data.get("but") not in INTENTS or data.get("langue") not in LANGS or data.get("etab") not in ("IIT", "ISB", "-"):
        return False
    forms = data.get("form")
    return isinstance(forms, list) and all(isinstance(f, dict) and isinstance(f.get("nom"), str)
                                           and f.get("role") in ROLES for f in forms)


def call_qwen(messages: List[Dict[str, str]]) -> Optional[Dict[str, Any]]:
    """Appel au modèle déjà chargé. Même num_ctx que la génération (sinon Ollama recharge le modèle).

    - Modèle pas encore en mémoire (après keep_alive) : le délai court ferait abandonner l'appel PENDANT le
      chargement (~70 s sur cette machine), ce qui annule aussi le chargement ; le délai est alors allongé (le
      chargement profite ensuite à la génération de la réponse).
    - Sortie tronquée ou hors schéma : un second essai avec plus de jetons, puis secours par règles."""
    from .services_llm import resolve_active_model_name
    model = settings.nlu_llm_model or resolve_active_model_name()
    loaded = _model_loaded(model)
    timeout = settings.nlu_llm_timeout_seconds if loaded is not False else max(settings.nlu_llm_timeout_seconds, 180.0)
    LAST_ERROR.clear()
    for attempt, num_predict in enumerate((120, 200)):
        payload = {"model": model, "stream": False, "format": SCHEMA, "think": False, "messages": messages,
                   "options": {"temperature": 0, "num_predict": num_predict, "num_ctx": settings.llm_compact_num_ctx},
                   **({"keep_alive": settings.ollama_keep_alive} if settings.ollama_keep_alive else {})}
        try:
            with httpx.Client(timeout=timeout) as client:
                r = client.post(f"{settings.ollama_base_url.rstrip('/')}/api/chat", json=payload)
                r.raise_for_status()
                content = (r.json().get("message") or {}).get("content") or ""
        except Exception as exc:  # modèle indisponible, délai dépassé → analyse par règles
            LAST_ERROR["cause"] = f"{type(exc).__name__}: {exc}"
            logger.warning(f"Compréhension par Qwen indisponible ({LAST_ERROR['cause']}, modèle chargé={loaded}) : "
                           f"analyse par règles.")
            return None
        try:
            data = json.loads(content)
        except ValueError:
            data = None
        if valid_output(data):
            return data
        LAST_ERROR["cause"] = f"sortie invalide (essai {attempt + 1}) : {content[:120]!r}"
        logger.warning(f"Compréhension par Qwen : {LAST_ERROR['cause']}")
    return None


# ---------------------------------------------------------------------------
# Liaison des formations nommées aux fiches
# ---------------------------------------------------------------------------
def doc_level(doc_id: str) -> Optional[str]:
    for prefix, level in (("licence-", "licence"), ("ingenierie-", "ingenieur"), ("master-", "master"),
                          ("mastere-", "master"), ("cycle-preparatoire", "prepa"), ("architecture", "architecture")):
        if doc_id.startswith(prefix):
            return level
    return None


_LEVEL_WORDS = {"licence": "licence", "license": "licence", "bachelor": "licence", "master": "master",
                "mastere": "master", "masters": "master", "mba": "master", "ingenieur": "ingenieur",
                "ingenierie": "ingenieur", "prepa": "prepa", "preparatoire": "prepa"}


def name_level(name: str) -> Optional[str]:
    """Niveau d'études écrit dans le nom renvoyé par le modèle (« Mastère Droit des Affaires » → master)."""
    return next((_LEVEL_WORDS[t] for t in nlu.tokens(name) if t in _LEVEL_WORDS), None)


class ProgrammeLinker:
    """Relie un nom de formation aux fiches : noms officiels (correspondance exacte), puis similarité d'embeddings
    avec l'intitulé et le début de chaque fiche. Le niveau écrit dans le nom (licence, master…) est respecté ; deux
    fiches presque à égalité du même niveau sont gardées toutes les deux (« Master Marketing Digital » : versions
    anglaise et française)."""

    MIN_SCORE = 0.55     # seuils calibrés sur data/eval_dev_understanding.json
    MARGIN = 0.03        # écart minimal avec la 2e fiche (niveau différent) pour une liaison par embeddings seuls
    TIE = 0.05           # 2e fiche du même niveau gardée si elle est à moins de TIE de la 1re

    def __init__(self, index: nlu.CorpusIndex):
        self.index = index
        self.ids = [k for k, d in index.docs.items() if d.get("formation") and "-demo-" not in k]
        self._matrix: Optional[np.ndarray] = None
        self._embedder = None

    def _titles(self) -> List[str]:
        out = []
        for k in self.ids:
            d = self.index.docs[k]
            level = {"licence": "Licence", "ingenieur": "Cycle ingénieur", "master": "Master",
                     "prepa": "Cycle préparatoire"}.get(doc_level(k) or "", "")
            out.append(f"{level} {d.get('formation')} ({d.get('etablissement')}) : {d.get('content', '')[:160]}".strip())
        return out

    def _embed(self, texts: Sequence[str], query: bool) -> Optional[np.ndarray]:
        try:
            if self._embedder is None:
                from .embeddings import get_embedder
                self._embedder = get_embedder()
            return self._embedder.embed_queries(texts) if query else self._embedder.embed_documents(texts)
        except Exception as exc:
            logger.info(f"Liaison par embeddings indisponible : {exc}")
            return None

    def scores(self, name: str) -> List[Tuple[str, float]]:
        if self._matrix is None:
            self._matrix = self._embed(self._titles(), query=False)
        q = self._embed([name], query=True)
        if self._matrix is None or q is None:
            return []
        s = self._matrix @ q[0]
        return [(self.ids[int(i)], float(s[i])) for i in np.argsort(-s)]

    def _words(self, name: str) -> set:
        return {w for w in nlu.tokens(name) if w not in _LEVEL_WORDS and w not in nlu.STOPWORDS}

    def _named(self, doc_id: str, words: set) -> bool:
        return bool(words) and words <= set(nlu.tokens(str(self.index.docs[doc_id].get("formation") or "")))

    def link(self, name: str) -> Tuple[List[str], float]:
        """Fiches désignées par le nom (plusieurs pour « cycle ingénieur » sans spécialité) et score de confiance.
        Le niveau écrit (licence, master…) départage des fiches de même nom ; il ne force jamais une fiche d'un
        autre domaine (le modèle écrit parfois « Licence Génie Industriel »)."""
        fixed = self.index.correct_typos(name)
        level, words = name_level(fixed), self._words(fixed)
        exact = self.index.find_anchors(fixed)
        if exact:
            same = [d for d in exact if doc_level(d) == level] if level else []
            best = same[0] if same else exact[0]
            if level and not same:
                # « Mastère Droit des Affaires » : nom exact d'une licence, mais une fiche du niveau écrit porte ce nom
                other = [d for d in self.ids if doc_level(d) == level and self._named(d, words)]
                best = other[0] if other else best
            twin = [d for d in self.ids if d != best and doc_level(d) == doc_level(best) and self._named(d, words)]
            return [best] + twin[:1], 1.0
        generic = _generic_engineering(fixed, self.index)
        if generic:
            return generic, 1.0
        ranked = self.scores(name)
        if not ranked:
            return [], 0.0
        best, top = ranked[0]
        if level:  # fiche du niveau écrit si elle est presque aussi proche que la meilleure
            lv = next(((d, s) for d, s in ranked[:4] if doc_level(d) == level and s >= top - self.TIE), None)
            best, top = lv or (best, top)
        second = next((s for d, s in ranked if d != best), 0.0)
        if top < self.MIN_SCORE or (top - second < self.MARGIN and
                                    doc_level(next(d for d, s in ranked if d != best)) != doc_level(best)):
            return [], top
        twin = [d for d, s in ranked[:3] if d != best and doc_level(d) == doc_level(best) and s >= top - self.TIE
                and self._named(d, words)]
        return [best] + twin[:1], top


def _generic_engineering(norm_name: str, index: nlu.CorpusIndex) -> List[str]:
    """« Cycle ingénieur » sans spécialité : documents généraux d'admission en cycle ingénieur."""
    if nlu._ENGINEERING_GENERIC.search(nlu.normalize(norm_name)):
        return [d for d in nlu.ENGINEERING_ADMISSION_DOCS if d in index.docs]
    return []


_LINKERS: Dict[int, ProgrammeLinker] = {}


def linker_for(index: nlu.CorpusIndex) -> ProgrammeLinker:
    key = id(index)
    if key not in _LINKERS:
        _LINKERS.clear()
        _LINKERS[key] = ProgrammeLinker(index)
    return _LINKERS[key]


# Mots de niveau trop généraux pour prouver qu'une formation est citée (« prepa » reste une preuve : c'est un nom)
_GENERIC_WORDS = {"licence", "license", "bachelor", "master", "mastere", "masters", "ingenieur", "ingenierie", "cycle",
                  "formation", "iit", "isb"}

# Intentions qui n'ont de sens qu'avec une formation précise
_NEEDS_PROGRAMME = {"frais", "debouches", "contenu", "duree", "comparaison"}

_DOC_REF = re.compile(r"\[([a-z0-9-]+)\]")


_QUESTION_WORDS = {"metier", "metiers", "job", "jobs", "career", "careers", "work", "travail", "emploi", "possible",
                   "chez", "vous", "3andkom", "fama", "famma", "عندكم", "فما", "kifeh", "comment", "quel", "quelle",
                   "quels", "quelles", "what", "which", "chnowa", "chnia", "شنوة", "شنية", "est", "ce", "que", "qui"}


# « et après ? » : la suite du parcours (ba3d, ba3dha, après, بعد, after, next)
_AFTER = re.compile(r"(?<![\w])(?:ba3d|ba3dha|ba3dou|ba3do|apres|بعد|بعدها|after|next)(?![\w])")
_NOW = re.compile(r"(?<![\w])(?:tawa|taw|actuellement|maintenant|توا|now|currently)(?![\w])")


def domain_words(query: str, index: nlu.CorpusIndex) -> List[str]:
    """Mots de contenu d'une question (domaine, centre d'intérêt) : ni mots vides, ni mots d'intention, ni mots de
    niveau ou génériques. « et les débouchés ? » → [] ; « un métier dans la gestion des entrepôts » → 2 mots."""
    intent_words = {w for ws in nlu.INTENT_LEXICON.values() for w in ws}
    return [w for w in nlu.tokens(index.correct_typos(query))
            if w not in nlu.STOPWORDS and w not in intent_words and w not in _GENERIC_WORDS
            and w not in _QUESTION_WORDS and not w.isdigit() and len(w) > 2]


def history_targets(history: Sequence[Dict[str, str]], index: nlu.CorpusIndex) -> List[str]:
    """Formations de l'échange précédent : fiches citées par l'assistant, sinon formations nommées par l'utilisateur."""
    for m in reversed(list(history)[-4:]):
        content = m.get("content") or ""
        cited = [d for d in dict.fromkeys(_DOC_REF.findall(content)) if d in index.docs]
        if m.get("role") == "assistant" and cited:
            return cited[:2]
        found = index.find_anchors(index.correct_typos(content))
        if found:
            return found[:2]
    return []


# ---------------------------------------------------------------------------
# Analyse complète
# ---------------------------------------------------------------------------
def from_llm(data: Dict[str, Any], query: str, history: Sequence[Dict[str, str]],
             index: nlu.CorpusIndex) -> Optional[Understanding]:
    """Validation de la sortie du modèle : valeurs hors schéma refusées, formations reliées aux fiches."""
    intent, lang = data.get("but"), data.get("langue")
    if intent not in INTENTS or lang not in LANGS:
        return None
    arabic = any("\u0600" <= ch <= "\u06ff" for ch in query)
    if (lang == "ar_tn") != arabic:
        # La langue doit correspondre à l'écriture : ar_tn = écriture arabe ; sinon fr, en ou arabizi
        lang = "ar_tn" if arabic else ("arabizi" if nlu.detect_language(query) == "arabizi" else
                                       lang if lang in ("fr", "en") else "fr")
    linker = linker_for(index)
    u = Understanding(language=lang, intent=intent,
                      institution=data.get("etab") if data.get("etab") in ("IIT", "ISB") else None,
                      follow_up=bool(data.get("suite")), query_fr=str(data.get("fr") or "").strip())
    for f in (data.get("form") or [])[:3]:
        if not isinstance(f, dict) or not str(f.get("nom") or "").strip() or f.get("role") not in ROLES:
            continue
        name, role = str(f["nom"]).strip(), f["role"]
        u.mentions.append({"nom": name, "role": role})
        docs, _ = linker.link(name)
        if not docs:
            u.unlinked.append(name)
            continue
        bucket = {"cible": u.targets, "compare": u.targets, "fait": u.completed, "encours": u.current}[role]
        for d in docs:
            if d not in bucket:
                bucket.append(d)
            if role == "compare" and d not in u.compared:
                u.compared.append(d)
    # Formations écrites dans le message, retrouvées dans le dictionnaire multilingue des fiches (alias fr, en, arabe,
    # Arabizi ; règle de niveau) : preuve plus sûre que le nom traduit par le modèle (« الهندسة الصناعية » rendu
    # « Génie des Procédés », « MBA » rendu « Master Management et Marketing »). Le modèle garde le choix des rôles.
    written = [d for d in index.find_anchors(index.correct_typos(query)) if d in linker.ids]
    generic = _generic_engineering(index.correct_typos(query), index) if not written else []
    if generic and not u.completed and not u.current:
        # « cycle ingénieur » sans spécialité : documents généraux d'admission (et non une spécialité devinée)
        u.targets, u.compared = generic, []
    if written:
        u.completed = [d for d in u.completed if d in written] or \
            ([d for d in written if d not in u.targets][:1] if u.completed and len(written) > 1 else [])
        u.current = [d for d in u.current if d in written]
        done = set(u.completed) | set(u.current)
        if u.targets and not set(u.targets) & set(written):
            u.targets = [d for d in written if d not in done][:2]
        elif not u.targets and not done:
            u.targets = written[:2]
        elif u.targets:
            # une fiche du même domaine mais d'un autre niveau que la fiche écrite est écartée ; la fiche jumelle
            # (même niveau, autre langue : Master Marketing Digital fr / en) est gardée
            u.targets = [d for d in u.targets if d in written or not _same_domain(d, written, index)
                         or any(doc_level(d) == doc_level(w) for w in written)] or u.targets
        if u.intent == "comparaison" and len(written) >= 2:
            u.targets = [d for d in written if d not in done][:2]
        u.compared = [d for d in u.compared if d in u.targets] or (u.targets[:2] if u.intent == "comparaison" else [])
        if u.follow_up and history:
            # « et pour le génie mécanique ? » : la formation nommée remplace celle de l'échange précédent
            u.targets = [d for d in u.targets if d in written] or u.targets
    # Passage licence → cycle ingénieur (« j'ai une licence info, je peux entrer en cycle ingénieur ? ») : la licence
    # est le parcours fait, jamais la cible ; la cible est la spécialité d'ingénieur écrite, sinon les documents
    # généraux d'admission en cycle ingénieur
    eng_generic = _generic_engineering(index.correct_typos(query), index)
    if eng_generic and u.intent != "comparaison":
        named = list(dict.fromkeys(written + u.targets + u.completed + u.current))
        licences = [d for d in named if doc_level(d) == "licence"]
        engineering = [d for d in named if doc_level(d) == "ingenieur"]
        if licences:
            u.completed, u.current = licences[:1], []
            # spécialité écrite (« … nod5el ingenieur informatique ») : elle seule ; sinon documents d'admission
            u.targets = engineering[:1] or list(eng_generic)
            u.compared, u.intent = [], "parcours"
    if lang in ("fr", "arabizi") and (u.targets or u.completed or u.current) and not written:
        # Formation sans aucun mot dans le message ni dans l'échange précédent : reprise d'un exemple du prompt ou
        # invention → écartée (vérification possible pour les messages en lettres latines seulement)
        evidence = set(nlu.tokens(index.correct_typos(" ".join([query] + [m.get("content", "") for m in history[-2:]]))))
        def grounded(d: str) -> bool:
            words = set(nlu.tokens(f"{index.docs[d].get('formation') or ''} {d.replace('-', ' ')} "
                                   f"{' '.join(index.aliases.get(d, ()))}")) - nlu.STOPWORDS - _GENERIC_WORDS
            names = {w for m in u.mentions for w in nlu.tokens(m["nom"])} - nlu.STOPWORDS - _GENERIC_WORDS
            return bool(evidence & words) or (bool(evidence & names) and d in linker.link(
                next((m["nom"] for m in u.mentions if set(nlu.tokens(m["nom"])) & evidence), ""))[0])
        before = len(u.targets) + len(u.completed) + len(u.current)
        u.targets = [d for d in u.targets if grounded(d) or d in nlu.ENGINEERING_ADMISSION_DOCS]
        u.compared = [d for d in u.compared if d in u.targets]
        u.completed = [d for d in u.completed if grounded(d)]
        u.current = [d for d in u.current if grounded(d)]
        if before and not (u.targets or u.completed or u.current):
            # tout était inventé : la reformulation l'est aussi, et la question reste sans formation
            u.query_fr = ""
            if u.intent in _NEEDS_PROGRAMME and not history:
                u.intent = "imprecis"
    if u.intent == "hors_offre" and not u.targets and u.query_fr:
        # « law degree at ISB » : le modèle ignore la liste des fiches ; une fiche qui correspond à la demande
        # reformulée montre que la formation est proposée
        docs, score = linker.link(u.query_fr)
        if docs and score >= 0.63:
            u.targets, u.intent = docs, "contenu"
    if not history and u.follow_up:
        # « Suite » sans échange précédent : contexte imaginé par le modèle → seules les formations dont un mot
        # figure dans le message sont gardées
        words = set(nlu.tokens(index.correct_typos(query)))
        keep = {d for d in u.targets + u.completed + u.current
                if words & set(nlu.tokens(str(index.docs[d].get("formation") or "") + " " + d.replace("-", " ")))}
        u.targets, u.compared = [d for d in u.targets if d in keep], [d for d in u.compared if d in keep]
        u.completed, u.current = [d for d in u.completed if d in keep], [d for d in u.current if d in keep]
        u.follow_up = False
    if u.intent == "hors_offre" and u.targets:
        u.intent = "contenu"  # une fiche correspond : la formation est proposée
    # Une même fiche ne peut pas être à la fois le parcours fait et la cible
    u.completed = [d for d in u.completed if d not in u.targets]
    u.current = [d for d in u.current if d not in u.targets]
    if u.follow_up and not u.targets:
        u.targets = history_targets(history, index)
    if _AFTER.search(nlu.normalize(query)) and u.targets and u.intent in ("orientation", "contenu", "imprecis") \
            and all(doc_level(d) in ("prepa", "licence") for d in u.targets):
        # « w chnowa elli ba3dha ? » après la prépa, « ena fel prepa tawa, ba3d chnowa ? » : la formation citée est le
        # point de départ, et la question porte sur la suite du parcours
        now = _NOW.search(nlu.normalize(query))
        (u.current if now else u.completed).extend(d for d in u.targets if d not in u.completed + u.current)
        u.targets, u.intent = [], "parcours"
    if u.intent == "imprecis" and u.targets:
        u.intent = "contenu"  # la formation est connue (message ou échange précédent) : la question n'est plus vague
    if u.intent in ("catalogue", "orientation", "hors_offre") and u.unlinked and not u.targets:
        pass  # formation inconnue citée : la recherche et la consigne de génération s'en chargent
    if (u.intent in _NEEDS_PROGRAMME or u.intent == "imprecis") and not u.targets and not history and \
            not (u.intent == "frais" and u.institution):
        # « et les débouchés ? » sans formation ni échange précédent : on ne devine pas la formation. Mais une
        # demande qui décrit un domaine (« un métier dans la gestion des entrepôts ») est une orientation : au moins
        # deux mots de contenu, hors mots vides, mots d'intention et mots génériques
        u.intent = "orientation" if len(domain_words(query, index)) >= 2 else "imprecis"
    if u.intent in ("imprecis", "duree") and not u.targets and nlu.asks_calendar(query):
        # « وقتاش تبدا القراية ؟ » : une date du calendrier, ni une durée ni une question vague (réponse : non
        # indiqué dans les documents + conseiller)
        u.intent = "autre"
    if not u.institution:
        insts = {index.docs[d].get("etablissement") for d in u.targets if d in index.docs}
        u.institution = insts.pop() if len(insts) == 1 else None
    return u


def _same_domain(doc: str, others: Sequence[str], index: nlu.CorpusIndex) -> bool:
    """La fiche partage-t-elle un mot de domaine avec l'une des fiches écrites ? (même formation, autre niveau)"""
    words = lambda d: set(nlu.tokens(f"{index.docs[d].get('formation') or ''}")) - nlu.STOPWORDS - _GENERIC_WORDS  # noqa: E731
    return any(words(doc) & words(o) for o in others)


def from_rules(query: str, history: Sequence[Dict[str, str]], index: nlu.CorpusIndex) -> Understanding:
    """Secours : analyse par règles ramenée au même format."""
    from . import smalltalk
    a = nlu.analyze(query, index, list(history))
    if smalltalk.reply(query) is not None:
        intent = "politesse"
    elif a.needs_clarification:
        intent = "imprecis"
    elif a.completed and (a.wanted or a.anchors):
        intent = "parcours"
    elif nlu.wants_catalogue(a) and not a.intents:
        intent = "catalogue"
    elif a.intents:
        intent = {"modules": "contenu"}.get(a.intents[0], a.intents[0])
    else:
        intent = "contenu" if a.anchors else "orientation"
    targets = list(a.anchors) or (list(a.history_anchors) if a.resolved_from_history else [])
    return Understanding(language=a.language, intent=intent,
                         institution=a.institution or (a.history_institution if a.resolved_from_history else None),
                         targets=[d for d in targets if d not in a.completed], completed=list(a.completed),
                         follow_up=a.resolved_from_history, query_fr=query, source="rules")


def understand(query: str, history: Optional[Sequence[Dict[str, str]]], index: nlu.CorpusIndex) -> Understanding:
    t0 = time.perf_counter()
    history = list(history or [])
    data = call_qwen(build_messages(query, history, index))
    u = from_llm(data, query, history, index) if data else None
    json_ok = u is not None
    if u is None:
        u = from_rules(query, history, index)
    elif u.targets and u.intent in ("catalogue", "hors_offre", "imprecis"):
        # Formation reliée mais intention non documentaire : l'intention lexicale (règles) sert de secours ; une
        # question sur l'offre sans formation écrite ni intention précise reste « catalogue » (formations recopiées)
        fixed = index.correct_typos(query)
        rules = nlu.find_intents(nlu.tokens(fixed))
        if rules:
            u.intent = {"modules": "contenu"}.get(rules[0], rules[0])
        elif index.find_anchors(fixed) or u.intent != "catalogue":
            u.intent = "contenu"
        else:
            u.targets, u.compared = [], []
    u.json_ok = json_ok
    u.ms = round((time.perf_counter() - t0) * 1000, 1)
    return u


def to_analysis(u: Understanding, query: str, history: Sequence[Dict[str, str]],
                index: nlu.CorpusIndex) -> nlu.QueryAnalysis:
    """Analyse au format historique (utilisée par la génération et les contrôles de sortie existants)."""
    a = nlu.analyze(query, index, list(history))
    a.language = u.language if u.language != "en" else "fr"  # réponses en anglais : consigne de génération dédiée
    a.intents = list(DOC_INTENTS.get(u.intent, []))
    a.anchors = list(u.targets)
    a.wanted = list(u.targets) if u.intent == "parcours" else []
    a.completed = list(u.completed) + list(u.current)
    a.institution = u.institution
    a.vague = u.intent == "imprecis"
    if u.follow_up and u.targets:
        a.resolved_from_history, a.history_anchors = False, []  # formations déjà explicites dans l'analyse
    else:
        a.resolved_from_history = False
    return a


# ---------------------------------------------------------------------------
# Consignes de génération selon l'intention
# ---------------------------------------------------------------------------
LANG_NAMES = {"fr": "français", "en": "anglais", "arabizi": "Arabizi (tunisien en lettres latines)",
              "ar_tn": "arabe tunisien"}


def generation_instruction(u: Understanding, index: nlu.CorpusIndex) -> str:
    """Consigne ajoutée à la question pour le modèle de réponse (une ligne, selon l'intention comprise)."""
    name = lambda d: f"{index.docs[d].get('formation') or d} ({index.docs[d].get('etablissement')})"  # noqa: E731
    parts: List[str] = []
    if u.intent == "catalogue" and not u.targets:
        parts.append("liste les formations du contexte, regroupées par niveau, sans en ajouter ni en retirer")
    elif u.intent == "hors_offre":
        asked = ", ".join(u.unlinked) or u.query_fr or "cette formation"
        parts.append(f"la formation demandée ({asked}) n'est pas proposée par l'IIT ni par l'ISB : dis-le clairement "
                     "en une phrase, cite au plus deux formations proches du contexte si elles existent, puis les contacts")
    elif u.intent == "orientation" and not u.targets:
        parts.append("propose une à trois formations du contexte qui correspondent à la demande, en expliquant le "
                     "lien d'après les fiches ; ne cite aucune formation absente du contexte")
    elif u.intent == "comparaison" and len(u.targets) >= 2:
        parts.append(f"compare {' et '.join(name(d) for d in u.targets[:2])} point par point (niveau, prérequis, "
                     "contenu, débouchés, frais) d'après les documents fournis")
    elif u.intent == "parcours" and u.completed:
        done = ", ".join(name(d) for d in u.completed)
        parts.append(f"l'utilisateur a déjà {'suivi' if not u.targets else 'obtenu'} : {done} ; ne décris pas ce "
                     "parcours : réponds sur la suite possible (conditions d'accès, procédure) d'après les documents")
    elif u.intent == "frais":
        parts.append("donne chaque montant avec la formation à laquelle il s'applique et sa source entre crochets ; "
                     "n'attribue jamais à une formation le montant d'une autre")
    if u.language == "en":
        parts.append("réponds en anglais")
    return " ; ".join(parts)


SMALLTALK_SYSTEM = ("Tu es SmartCampus AI, l'assistant d'orientation de l'IIT (Institut International de Technologie) "
                    "et de l'ISB (International School of Business), à Sfax. Le message est une formule de politesse. "
                    "Réponds en une ou deux phrases courtes, en {langue}, puis propose ton aide sur les formations, "
                    "les conditions d'admission, les frais ou les bourses. Ne donne aucune information chiffrée.")
