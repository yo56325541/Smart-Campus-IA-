"""Pipeline RAG dense orchestré par LangGraph.

    understand (Qwen, JSON structuré, formations reliées aux fiches) ─┐   [NLU_ENGINE=qwen, par défaut]
    rules_nlu ──(règles sûres)──────────────┐                        │   [NLU_ENGINE=rules : secours, tests]
        └──(formulation complexe)── llm_nlu ┤
                                            ▼
                                         validate (entités contrôlées + query builder)
          ┌───────────┬──────────┬─────────┴──┬───────────────┐
       clarify   smalltalk   catalogue   out_of_scope   retrieve (recherche vectorielle dense, pgvector)
        (fin)      (fin)       (fin)        (fin)             ▼
                                                     rerank : extraits regroupés par document (fin)

- Recherche exclusivement dense : la question est encodée par le même modèle d'embeddings que les extraits
  (qwen3-embedding), puis les extraits les plus proches sont trouvés par similarité cosinus dans PostgreSQL
  (pgvector). Ni BM25, ni recherche lexicale, ni fusion ou combinaison de scores.
- Filtre de métadonnées : quand la compréhension identifie une formation, la recherche vectorielle est restreinte à
  sa fiche et aux documents généraux de l'intention (frais, procédure, bourses) ; l'établissement connu filtre aussi.
- Les passages retrouvés sont transmis au modèle (services_llm) avec leurs sources officielles ; les contrôles de
  sortie (faits, montants) sont inchangés.
"""
from __future__ import annotations

import json
import dataclasses
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, TypedDict

import httpx

from . import llm_nlu as nlu
from .config import settings

logger = logging.getLogger(__name__)

# Recherche vectorielle : (texte, k, documents autorisés, établissement) → extraits (Passage) par similarité cosinus
SemanticSearch = Callable[..., List[Any]]

# ---------------------------------------------------------------------------
# 1. NLU par règles : parcours actuel / antérieur et cible générique
# ---------------------------------------------------------------------------
# « je suis en prépa », « ena fi prepa », « actuellement en licence », « نقرا في البريبا »
_CURRENT = re.compile(r"(?<![\w])(?:je suis en|je suis actuellement en|actuellement en|en cours de|ena fi|ena f|"
                      r"9a3ed n9ra|9a3da n9ra|na9ra fi|nakra fi|n9ra fi|نقرا في|توا في|انا في)(?![\w])")
# « après la prépa », « ba3d el prepa », « بعد البريبا » : parcours antérieur s'il est suivi d'une formation
_AFTER = re.compile(r"(?<![\w])(?:apres|ba3d|baad|بعد)(?![\w])")
_BAC = re.compile(r"(?<![\w])(?:bac|baccalaureat|باك|الباك|بكالوريا)(?![\w])")
_COMPARE = re.compile(r"(?<![\w])(?:difference|differences|far9|fer9|فرق|compar\w*|versus|vs|walla|ou bien|wala|ولا|الفرق)(?![\w])")


def _segment_anchors(norm: str, pattern: "re.Pattern[str]", index: nlu.CorpusIndex, span: int = 60) -> List[str]:
    out: List[str] = []
    for m in pattern.finditer(norm):
        seg = norm[m.end():m.end() + span]
        nxt = nlu._DESIRE.search(seg)
        seg = seg[:nxt.start()] if nxt else seg
        out += [d for d in index.find_anchors(seg)[:1] if d not in out]  # la formation qui suit immédiatement
    return out


def _generic_targets(norm: str, anchors: Sequence[str], index: nlu.CorpusIndex) -> List[str]:
    """Cycle ingénieur cité sans spécialité, hors du nom d'une formation déjà reconnue."""
    if any(d.startswith("ingenierie-") for d in anchors):
        return []
    rest = norm
    for d in anchors:
        for alias in index.aliases.get(d, ()):
            rest = rest.replace(alias, " ")
    if nlu._ENGINEERING_GENERIC.search(rest):
        # « école d'ingénieur en informatique » : le domaine cité désigne la filière d'ingénieur correspondante
        same = [ENGINEERING_EQUIVALENT[d] for d in anchors if d in ENGINEERING_EQUIVALENT]
        if same:
            return [d for d in dict.fromkeys(same) if d in index.docs]
        return [d for d in nlu.ENGINEERING_ADMISSION_DOCS if d in index.docs]
    return []


# Domaine d'une licence → filière d'ingénieur du même domaine
ENGINEERING_EQUIVALENT = {d: "ingenierie-genie-informatique-iit" for d in (
    "licence-informatique-presentation-generale-iit", "licence-genie-logiciel-iit", "licence-big-data-iit")}
# Alias d'un seul mot courant (« réseaux sociaux », « la bourse », « industrie ») : une formation reconnue par
# l'un d'eux seulement, sans niveau d'études cité, est un indice de classement et non une certitude.
WEAK_ALIASES = {"reseaux", "securite", "data", "info", "informatique", "industriel", "civil", "mecanique",
                "management", "finance", "economie", "economics", "transport", "audit", "marketing", "logistique",
                "electrique", "logiciel", "procedes", "embarques"}


def matched_alias(index: nlu.CorpusIndex, doc_id: str, text: str) -> Optional[str]:
    norm, toks = nlu.normalize(text), nlu.tokens(text)
    return next((al for al in index.aliases.get(doc_id, ()) if nlu._contains_phrase(norm, toks, al)), None)


def weak_anchor(index: nlu.CorpusIndex, a: nlu.QueryAnalysis, doc_id: str) -> bool:
    if a.has_level:
        return False
    alias = matched_alias(index, doc_id, index.correct_typos(a.text))
    return alias is not None and alias in WEAK_ALIASES


@dataclass
class Entities:
    completed: List[str] = field(default_factory=list)   # parcours terminé
    current: List[str] = field(default_factory=list)     # parcours en cours
    wanted: List[str] = field(default_factory=list)      # formation(s) visée(s)
    institution: Optional[str] = None
    intents: List[str] = field(default_factory=list)
    source: str = "rules"


def rule_entities(a: nlu.QueryAnalysis, index: nlu.CorpusIndex) -> Entities:
    norm = nlu.normalize(index.correct_typos(a.text))
    current = _segment_anchors(norm, _CURRENT, index)
    completed = list(dict.fromkeys(list(a.completed) + _segment_anchors(norm, nlu._COMPLETED, index)))
    wanted = list(a.wanted) if a.wanted else []
    if not wanted and (completed or current):
        # « 5lest licence info, nnajem nod5el cycle ingenieur informatique ? » : l'autre formation citée est visée
        wanted = [d for d in a.anchors if d not in completed and d not in current]
    if not wanted:
        wanted = _generic_targets(norm, [d for d in a.anchors if d not in completed + current], index)
        if (wanted and set(wanted) <= set(nlu.ENGINEERING_ADMISSION_DOCS) and not completed and not current
                and _BAC.search(norm) and "cycle-preparatoire-iit" in index.docs):
            # « bac math, najem nod5el ingenieur ? » : après le bac, l'accès passe par la prépa (ou une licence)
            wanted = wanted[:1] + ["cycle-preparatoire-iit"]
    # « après la prépa … cycle ingénieur » : parcours antérieur seulement si une formation visée existe
    after = _segment_anchors(norm, _AFTER, index) if wanted else []
    background = [d for d in dict.fromkeys(completed + after) if d not in wanted]
    return Entities(completed=background, current=[d for d in current if d not in wanted], wanted=wanted,
                    institution=a.institution, intents=list(a.intents))


def rules_confident(a: nlu.QueryAnalysis, e: Entities) -> bool:
    """Les règles suffisent : pas d'appel au LLM (cas de loin le plus fréquent)."""
    if a.needs_clarification or a.resolved_from_history:
        return True
    background = e.completed or e.current
    if background and not e.wanted:
        return False  # « ena fi prepa w … » : parcours cité, formation visée non reconnue
    # Plusieurs formations sans souhait : la recherche vectorielle tranche, sans LLM (mesure : l'appel au LLM sur ces
    # questions n'améliorait pas le classement et coûtait 0,8 à 8 s)
    return True


# ---------------------------------------------------------------------------
# 2. NLU par LLM (formulations complexes) — sortie JSON contrôlée
# ---------------------------------------------------------------------------
_LLM_NLU_PROMPT = (
    "Tu extrais des informations d'une question d'étudiant (français, arabe tunisien ou Arabizi) sur les "
    "formations de l'IIT et de l'ISB (Sfax). Réponds UNIQUEMENT en JSON avec les clés : "
    '"intents" (liste parmi frais, admission, procedure, duree, debouches, modules, bourse, orientation), '
    '"completed" (formation déjà terminée, texte court ou null), "current" (formation suivie actuellement ou null), '
    '"wanted" (formation visée ou null ; « cycle ingénieur » si aucune spécialité), "institution" (IIT, ISB ou null). '
    "N'invente rien : null si l'information n'est pas dans la question.")


def llm_entities(text: str) -> Optional[Dict[str, Any]]:
    """Appel court au modèle déjà chargé (format JSON, température 0). None en cas d'erreur ou de délai dépassé."""
    from .services_llm import resolve_active_model_name
    payload = {"model": settings.nlu_llm_model or resolve_active_model_name(), "stream": False, "format": "json",
               "think": False,
               "messages": [{"role": "system", "content": _LLM_NLU_PROMPT}, {"role": "user", "content": text}],
               # même num_ctx que la génération : une autre valeur ferait recharger le modèle par Ollama (plusieurs s)
               "options": {"temperature": 0, "num_predict": 120, "num_ctx": settings.llm_compact_num_ctx},
               **({"keep_alive": settings.ollama_keep_alive} if settings.ollama_keep_alive else {})}
    try:
        with httpx.Client(timeout=settings.nlu_llm_timeout_seconds) as client:
            r = client.post(f"{settings.ollama_base_url.rstrip('/')}/api/chat", json=payload)
            r.raise_for_status()
            content = (r.json().get("message") or {}).get("content") or ""
        data = json.loads(content[content.find("{"):content.rfind("}") + 1])
        return data if isinstance(data, dict) else None
    except Exception as exc:  # LLM indisponible, délai dépassé, JSON invalide : les règles restent la référence
        logger.info(f"NLU LLM ignorée : {exc}")
        return None


def validate_llm_entities(data: Dict[str, Any], index: nlu.CorpusIndex) -> Entities:
    """Seules les valeurs vérifiables sont gardées : intentions connues, formations présentes dans le corpus."""
    _INST_OF.update({d: doc.get("etablissement") for d, doc in index.docs.items()})
    def docs_for(value: Any) -> List[str]:
        if not isinstance(value, str) or not value.strip():
            return []
        norm = nlu.normalize(index.correct_typos(value))
        found = index.find_anchors(norm)
        return found or _generic_targets(norm, found, index)

    intents = [i for i in (data.get("intents") or []) if isinstance(i, str) and i in nlu.INTENT_LEXICON]
    if len(intents) > 3:  # liste du schéma recopiée : aucune intention fiable
        intents = []
    inst = data.get("institution") if data.get("institution") in ("IIT", "ISB") else None
    wanted = docs_for(data.get("wanted"))
    completed = [d for d in docs_for(data.get("completed")) if d not in wanted]
    current = [d for d in docs_for(data.get("current")) if d not in wanted]
    return Entities(completed=completed, current=current, wanted=wanted, institution=inst, intents=intents,
                    source="llm")


_INST_OF: Dict[str, Optional[str]] = {}


def llm_background_institutions(background: Sequence[str]) -> set:
    return {_INST_OF.get(d) for d in background if _INST_OF.get(d)}


def merge_entities(rules: Entities, llm: Optional[Entities]) -> Entities:
    """Les règles priment ; le LLM complète ce qu'elles n'ont pas trouvé."""
    if llm is None:
        return rules
    background = rules.completed + rules.current
    if background:
        # Cohérence avec le parcours : la suite proposée et l'établissement doivent être ceux du parcours cité
        # (évite une « suite » inventée dans l'autre établissement)
        insts = {index_inst for index_inst in llm_background_institutions(background)}
        llm.wanted = [d for d in llm.wanted if _INST_OF.get(d) in insts]
        if llm.institution and llm.institution not in insts:
            llm.institution = None
    wanted = rules.wanted or llm.wanted
    return Entities(
        completed=[d for d in dict.fromkeys(rules.completed + llm.completed) if d not in wanted],
        current=[d for d in dict.fromkeys(rules.current + llm.current) if d not in wanted],
        wanted=wanted, institution=rules.institution or llm.institution,
        intents=rules.intents or llm.intents, source="rules+llm")


# ---------------------------------------------------------------------------
# 3. Query builder
# ---------------------------------------------------------------------------
@dataclass
class BuiltQuery:
    analysis: nlu.QueryAnalysis
    targets: List[str]            # fiches visées (ordre de priorité)
    background: List[str]         # parcours terminé / actuel : exclus des documents
    institution: Optional[str]
    search_text: str              # texte encodé pour la recherche vectorielle


def build_query(a: nlu.QueryAnalysis, e: Entities, index: nlu.CorpusIndex) -> BuiltQuery:
    background = [d for d in dict.fromkeys(e.completed + e.current) if d not in e.wanted]
    if e.wanted and background:
        # Le parcours est un contexte : la réponse porte sur la formation visée
        a.anchors = list(e.wanted) + [d for d in a.anchors if d not in e.wanted and d not in background]
        a.wanted, a.completed = list(e.wanted), background
    elif background and not e.wanted:
        # Parcours cité sans formation visée reconnue : il n'est pas le sujet ; la recherche vectorielle cherche la suite
        a.anchors = [d for d in a.anchors if d not in background]
        a.completed = background
    elif e.wanted and e.wanted != a.anchors[:len(e.wanted)]:
        # Cible déduite (« cycle ingénieur », « école d'ingénieur en informatique ») : elle passe en premier ; la
        # licence qui n'a servi qu'à désigner le domaine est retirée
        mapped = {d for d in a.anchors if ENGINEERING_EQUIVALENT.get(d) in e.wanted}
        if _COMPARE.search(nlu.normalize(a.text)):
            mapped = set()  # « far9 bin licence info w cycle ingenieur » : les deux formations sont comparées
        a.anchors = list(e.wanted) + [d for d in a.anchors if d not in e.wanted and d not in mapped]
        a.wanted = list(e.wanted)
    if not a.intents and e.intents:
        a.intents = list(e.intents)
    inst = a.institution or e.institution
    if not inst and a.anchors:
        insts = {index.docs[d].get("etablissement") for d in a.anchors if d in index.docs}
        inst = insts.pop() if len(insts) == 1 else None
    a.institution = inst
    # Texte de recherche : question corrigée + intitulé des formations visées (les mots d'intention ne sont pas
    # ajoutés : ils attireraient les documents généraux d'admission sur des questions de contenu)
    names = " ".join(str(index.docs[d].get("formation") or "") for d in a.anchors[:2] if d in index.docs)
    search = " ".join(x for x in (index.correct_typos(a.text), names) if x).strip()
    return BuiltQuery(a, list(a.anchors), background, inst, search)


# ---------------------------------------------------------------------------
# 4. Recherche vectorielle dense (pgvector) et filtre de métadonnées
# ---------------------------------------------------------------------------
@dataclass
class Passage:
    """Extrait retrouvé par la recherche vectorielle."""
    slug: str
    chunk_index: int
    text: str
    score: float  # similarité cosinus


def metadata_filter(index: nlu.CorpusIndex, a: nlu.QueryAnalysis,
                    background: Sequence[str]) -> Tuple[List[str], List[str]]:
    """Filtre de métadonnées quand une formation est identifiée (aucun score) :
    - documents autorisés : sa fiche, les documents généraux de l'intention pour son établissement (frais,
      procédure, admission, bourses) et les fiches rattachées ;
    - documents sujets, toujours transmis au modèle : la fiche ; le document général de l'intention et les fiches
      rattachées qui en parlent, si la fiche ne contient pas l'information (frais, débouchés…).
    Seule la recherche vectorielle classe les extraits de ces documents."""
    anchors = list(a.anchors or (a.history_anchors if a.resolved_from_history else []))[:2]
    allowed: List[str] = []
    subjects: List[str] = []
    for d in anchors:
        if d not in index.docs:
            continue
        allowed.append(d)
        subjects.append(d)
        inst = index.docs[d].get("etablissement")
        text = nlu.normalize(index.docs[d].get("content", ""))
        related = [r for r in nlu.RELATED_DOCS.get(d, ()) if r in index.docs]
        for i in a.intents:
            g = nlu._GENERAL_DOCS.get(i, {}).get(inst)
            if g and g in index.docs:
                allowed.append(g)
            # même règle que nlu.retrieve : le document général de l'intention (et les fiches rattachées qui en
            # parlent) ne sont des sujets que si la fiche ne contient pas l'information
            hints = nlu._INTENT_DOC_HINTS.get(i, ())
            if (nlu.amounts_in(text) if i == "frais" else any(h in text for h in hints)):
                continue
            if g and g in index.docs:
                subjects.append(g)
            subjects += [r for r in related if any(h in nlu.normalize(index.docs[r].get("content", "")) for h in hints)]
        allowed += related
    keep = lambda ds: [d for d in dict.fromkeys(ds) if d not in background]  # noqa: E731
    return keep(allowed), keep(subjects)


def db_semantic_search(db) -> Optional[SemanticSearch]:
    """Recherche vectorielle dans PostgreSQL (pgvector) ; None sans base."""
    if db is None:
        return None
    from .agent_config import blocked_slugs
    blocked = blocked_slugs(db)  # sources retirées de l'agent (configuration, tâche 9)

    def search(text: str, k: int = 8, slugs: Optional[Sequence[str]] = None,
               institution: Optional[str] = None) -> List[Passage]:
        from .vector_store import search as vsearch
        return [Passage(h.slug, h.chunk_index, h.text, h.score)
                for h in vsearch(db, text, k=k, institution=institution, slugs=slugs, exclude_slugs=blocked)]
    return search


_MEMORY_SEARCH: Dict[Tuple[int, str], Any] = {}


def memory_semantic_search(index: nlu.CorpusIndex) -> SemanticSearch:
    """Même recherche dense sans base de données (tests, scripts hors ligne) : extraits découpés et encodés comme dans
    pgvector, similarité cosinus exacte en mémoire. En production, la recherche passe toujours par pgvector."""
    import numpy as np

    from .embeddings import chunk_text, get_embedder
    embedder = get_embedder()
    key = (id(index), embedder.name)
    if key not in _MEMORY_SEARCH:
        _MEMORY_SEARCH.clear()
        meta: List[Tuple[str, int, str, str]] = []
        for doc_id, d in index.docs.items():
            title = str(d.get("formation") or doc_id.replace("-", " "))
            for i, ch in enumerate(chunk_text(d.get("content", ""), title=title)):
                meta.append((doc_id, i, ch, str(d.get("etablissement") or "")))
        matrix = embedder.embed_documents([m[2] for m in meta]) if meta else np.zeros((0, 1), dtype=np.float32)
        _MEMORY_SEARCH[key] = (matrix, meta)
    matrix, meta = _MEMORY_SEARCH[key]

    def search(text: str, k: int = 8, slugs: Optional[Sequence[str]] = None,
               institution: Optional[str] = None) -> List[Passage]:
        if not meta:
            return []
        scores = matrix @ embedder.embed_queries([text])[0]
        allowed = set(slugs) if slugs is not None else None
        out: List[Passage] = []
        for i in np.argsort(-scores):
            slug, ci, ch, inst = meta[i]
            if (allowed is not None and slug not in allowed) or (institution and inst.upper() != institution.upper()):
                continue
            out.append(Passage(slug, ci, ch, round(float(scores[i]), 4)))
            if len(out) >= k:
                break
        return out
    return search


def _first_sentences(text: str, size: int, minimum: int = 150) -> str:
    """Début d'un extrait coupé à la fin d'une phrase, au plus `size` caractères ; vide sous `minimum`."""
    if len(text) <= size:
        return text
    cut = max(text.rfind(". ", 0, size), text.rfind(".\n", 0, size))
    return text[:cut + 1] if cut + 1 >= minimum else ""


def passages_to_docs(passages: Sequence[Passage], index: nlu.CorpusIndex, limit: int,
                     subjects: Sequence[str] = (), fiches: Sequence[str] = ()) -> List[Dict[str, Any]]:
    """Regroupe les extraits retrouvés par document, avec les métadonnées de la source officielle.
    Ordre : documents sujets du filtre (formation identifiée, document général de l'intention, fiches de parcours
    entre elles par similarité), puis les autres par similarité cosinus décroissante. Contenu transmis : le résumé
    (1er extrait) et les extraits retrouvés d'une fiche identifiée, le résumé d'une fiche de parcours, le meilleur
    extrait des autres documents. Les documents sujets sont toujours transmis (une seule fiche de parcours hors
    budget) ; les autres dans le budget settings.rag_context_chars, réduits au besoin à leurs premières phrases
    entières (le modèle tourne avec num_ctx = 2048 ; l'historique est ensuite réduit pour que le tout tienne,
    services_llm._fit_history)."""
    best: Dict[str, float] = {}
    chunks: Dict[str, Dict[int, Tuple[str, float]]] = {}
    for p in passages:
        if p.slug not in index.docs:
            continue
        best[p.slug] = max(best.get(p.slug, -1.0), p.score)
        chunks.setdefault(p.slug, {})[p.chunk_index] = (p.text, p.score)
    ranked = sorted(best, key=lambda s: -best[s])
    parcours = [d for d in ranked if d in subjects and d not in fiches and (index.docs.get(d) or {}).get("formation")]
    for slug in list(fiches) + parcours:
        # 1er extrait (résumé : prérequis, frais, débouchés), même découpage que l'indexation, même s'il n'a pas été
        # retrouvé : transmis avec les extraits retrouvés d'une fiche identifiée, seul pour une fiche de parcours
        if slug in chunks and 0 not in chunks[slug]:
            from .embeddings import chunk_text
            d = index.docs[slug]
            first = chunk_text(d.get("content", ""), title=str(d.get("formation") or slug.replace("-", " ")
                                                                .strip().capitalize()))[:1]
            if first:
                chunks[slug][0] = (first[0], best[slug])
    order: List[str] = []
    for d in subjects:
        if d in best and d not in order:
            order += [x for x in parcours if x not in order] if d in parcours else [d]
    order += [d for d in ranked if d not in order]
    out: List[Dict[str, Any]] = []
    used = 0
    for slug in order:
        if len(out) >= max(limit, len([d for d in subjects if d in best])):
            break
        if slug in fiches:
            kept = chunks[slug]
        elif slug in parcours:
            kept = {0: chunks[slug][0]} if 0 in chunks[slug] else dict([max(chunks[slug].items(), key=lambda kv: kv[1][1])])
        else:
            kept = dict([max(chunks[slug].items(), key=lambda kv: kv[1][1])])
        content = "\n".join(kept[i][0] for i in sorted(kept))
        # documents sujets toujours transmis, sauf les fiches de parcours au-delà de la première (dans le budget)
        required = slug in subjects and not (slug in parcours and slug != parcours[0])
        if out and not required and used + len(content) > settings.rag_context_chars:
            # extrait long : ses premières phrases entières qui tiennent dans le reste du budget
            content = _first_sentences(content, settings.rag_context_chars - used)
        if out and not required and (not content or used + len(content) > settings.rag_context_chars):
            continue  # budget du contexte atteint : document suivant (plus court) s'il tient
        doc = dict(index.docs[slug])
        doc["content"] = content
        doc["similarity"] = round(best[slug], 4)
        if len(kept) > 1:  # extraits et similarités : la réduction du prompt retire d'abord le moins similaire
            doc["chunk_scores"] = [(kept[i][0], -1.0 if i == 0 else kept[i][1]) for i in sorted(kept)]
        out.append(doc)
        used += len(content)
    return out


# ---------------------------------------------------------------------------
# Réponse directe « catalogue » (sans modèle : liste exacte des fiches officielles)
# ---------------------------------------------------------------------------
_LEVELS = (("cycle-preparatoire", "prepa"), ("licence-", "licence"), ("ingenierie-", "ingenieur"),
           ("architecture", "architecture"), ("master-", "master"), ("mastere-", "master"))
_LEVEL_LABEL = {
    "fr": {"prepa": "Cycle préparatoire", "licence": "Licences", "ingenieur": "Cycle ingénieur",
           "architecture": "Architecture", "master": "Masters et mastères"},
    "arabizi": {"prepa": "Prépa", "licence": "Licences", "ingenieur": "Cycle ingénieur",
                "architecture": "Architecture", "master": "Masters / mastères"},
    "ar_tn": {"prepa": "التحضيري (Prépa)", "licence": "الإجازات (Licences)", "ingenieur": "الهندسة (Cycle ingénieur)",
              "architecture": "الهندسة المعمارية", "master": "الماستر"},
}
_CATALOGUE_HEAD = {"fr": "Voici les formations présentées dans les fiches officielles :",
                   "arabizi": "Hedhom les formations elli mawjoudin fel fiches officielles :",
                   "ar_tn": "هاذوما الفورماسيونات اللي موجودين في الوثائق الرسمية :"}
_CATALOGUE_TAIL = {"fr": "Dis-moi laquelle t'intéresse : je te donne ses conditions d'admission, ses frais et ses "
                         "débouchés.",
                   "arabizi": "9olli ena wa7da t7ebha : n3atik chourout el admission, el frais w el khidma ba3dha.",
                   "ar_tn": "قلّي أنا وحدة تحبها : نعطيك شروط القبول، المعاليم والخدمة بعدها."}


def catalogue_reply(index: nlu.CorpusIndex, institution: Optional[str], lang: str) -> str:
    """Liste des formations par établissement et par niveau, construite uniquement à partir des fiches."""
    labels = _LEVEL_LABEL.get(lang, _LEVEL_LABEL["fr"])
    lines = [_CATALOGUE_HEAD.get(lang, _CATALOGUE_HEAD["fr"]), ""]
    for inst in ("IIT", "ISB"):
        if institution and inst != institution:
            continue
        groups: Dict[str, List[str]] = {}
        for doc_id, d in index.docs.items():
            if d.get("etablissement") != inst or not d.get("formation") or "-demo-" in doc_id:
                continue
            level = next((lv for prefix, lv in _LEVELS if doc_id.startswith(prefix)), None)
            if level:
                groups.setdefault(level, []).append(str(d["formation"]))
        if not groups:
            continue
        lines.append(f"**{inst}** — {nlu.INSTITUTIONS[inst]['full']} (Sfax)")
        for level in ("prepa", "licence", "ingenieur", "architecture", "master"):
            if level in groups:
                lines.append(f"- **{labels[level]}** : " + " ; ".join(sorted(groups[level])))
        lines.append("")
    lines.append(_CATALOGUE_TAIL.get(lang, _CATALOGUE_TAIL["fr"]))
    return "\n".join(lines).strip()


# ---------------------------------------------------------------------------
# 5. Graphe LangGraph
# ---------------------------------------------------------------------------
class PipelineState(TypedDict, total=False):
    query: str
    history: List[Dict[str, str]]
    index: Any
    semantic_search: Any
    limit: int
    analysis: Any
    entities: Any
    llm_calls: int
    built: Any
    route: str
    passages: List[Any]
    subjects: List[str]
    fiches: List[str]
    docs: List[Dict[str, Any]]
    trace: List[str]
    understanding: Any


def _t(state: PipelineState, step: str) -> List[str]:
    return list(state.get("trace") or []) + [step]


def node_rules_nlu(state: PipelineState) -> PipelineState:
    idx = state["index"]
    a = nlu.analyze(state["query"], idx, state.get("history") or [])
    e = rule_entities(a, idx)
    return {"analysis": a, "entities": e, "llm_calls": 0,
            "trace": _t(state, f"rules_nlu(anchors={a.anchors[:2]}, intents={a.intents})")}


def node_understand(state: PipelineState) -> PipelineState:
    """Compréhension par Qwen (sortie JSON structurée, formations reliées aux fiches) ; règles en secours."""
    from . import understanding as und
    idx, history = state["index"], state.get("history") or []
    u = und.understand(state["query"], history, idx)
    a = und.to_analysis(u, state["query"], history, idx)
    e = Entities(completed=list(u.completed), current=list(u.current),
                 wanted=list(u.targets) if u.intent == "parcours" else [], institution=u.institution,
                 intents=list(a.intents), source=u.source)
    return {"analysis": a, "entities": e, "understanding": u, "llm_calls": 1 if u.source == "qwen" else 0,
            "trace": _t(state, f"understand[{u.source}, {u.ms:.0f} ms](intent={u.intent}, lang={u.language}, "
                               f"targets={u.targets[:2]}, completed={u.completed}, unlinked={u.unlinked})")}


def route_start(state: PipelineState) -> str:
    return "understand" if (settings.nlu_engine or "").lower() == "qwen" else "rules_nlu"


def route_after_rules(state: PipelineState) -> str:
    mode = (settings.nlu_llm_mode or "auto").lower()
    if mode == "off":
        return "validate"
    if mode == "always" and not state["analysis"].needs_clarification:
        return "llm_nlu"
    return "validate" if rules_confident(state["analysis"], state["entities"]) else "llm_nlu"


def node_llm_nlu(state: PipelineState) -> PipelineState:
    data = llm_entities(state["query"])
    llm = validate_llm_entities(data, state["index"]) if data else None
    merged = merge_entities(state["entities"], llm)
    return {"entities": merged, "llm_calls": state.get("llm_calls", 0) + 1,
            "trace": _t(state, f"llm_nlu({'ok' if llm else 'ignorée'})")}


# Intention comprise par Qwen → branche du graphe (les autres intentions passent par la recherche)
INTENT_ROUTES = {"politesse": "smalltalk", "imprecis": "clarify", "catalogue": "catalogue",
                 "hors_offre": "out_of_scope"}


def node_validate(state: PipelineState) -> PipelineState:
    a, idx = state["analysis"], state["index"]
    built = build_query(a, state["entities"], idx)
    u = state.get("understanding")
    if u is not None:
        route = INTENT_ROUTES.get(u.intent, "retrieve")
        if route in ("catalogue", "out_of_scope", "clarify") and built.targets:
            route = "retrieve"  # une formation est reliée à une fiche : la question porte sur elle
        if u.query_fr:  # recherche : question reformulée en français (fiches en français) + message d'origine
            built.search_text = f"{u.query_fr} {built.search_text}"
        return {"built": built, "route": route,
                "trace": _t(state, f"validate(targets={built.targets[:2]}, background={built.background}, "
                                   f"route={route})")}
    if a.out_of_offer and not built.targets:
        route = "out_of_scope"  # discipline absente de l'offre IIT/ISB : le dire, puis proposer l'existant
    elif a.needs_clarification:
        route = "clarify"
    elif nlu.wants_catalogue(a) and not a.intents and not a.resolved_from_history and not built.background:
        route = "catalogue"
    else:
        route = "retrieve"
    return {"built": built, "route": route,
            "trace": _t(state, f"validate(targets={built.targets[:2]}, background={built.background}, route={route})")}


def node_clarify(state: PipelineState) -> PipelineState:
    return {"docs": [], "trace": _t(state, "clarify")}


def node_smalltalk(state: PipelineState) -> PipelineState:
    return {"docs": [], "trace": _t(state, "smalltalk")}


def node_out_of_scope(state: PipelineState) -> PipelineState:
    """Formation non proposée : la liste officielle est donnée au modèle pour qu'il le dise et oriente, avec les fiches
    les plus proches de la discipline demandée (recherche sémantique sur les fiches de formation)."""
    idx = state["index"]
    docs = [nlu.catalogue_doc(idx, state["built"].institution)]
    asked = state["analysis"].out_of_offer
    search = state.get("semantic_search")
    if asked and search is not None:
        try:
            near = list(dict.fromkeys(p.slug for p in search(asked, 8) if p.slug in idx.docs
                                      and idx.docs[p.slug].get("formation") and p.score >= NEAR_MIN_SCORE))[:2]
        except Exception as exc:
            logger.warning(f"Recherche sémantique indisponible : {exc}")
            near = []
        docs += [idx.docs[d] for d in near]
    return {"docs": docs, "trace": _t(state, f"hors_offre({asked}, proches={[d['document_id'] for d in docs[1:]]})")}


# Score sémantique minimal d'une fiche « proche » d'une discipline hors offre (sinon : seule la liste officielle)
NEAR_MIN_SCORE = 0.5


def node_catalogue(state: PipelineState) -> PipelineState:
    return {"docs": [nlu.catalogue_doc(state["index"], state["built"].institution)],
            "trace": _t(state, "catalogue")}


def node_retrieve(state: PipelineState) -> PipelineState:
    """Recherche vectorielle dense : la question (et sa reformulation par Qwen) est encodée par le modèle
    d'embeddings, puis comparée par similarité cosinus aux extraits stockés dans pgvector."""
    q: BuiltQuery = state["built"]
    idx, a = state["index"], q.analysis
    entities: Entities = state["entities"]
    weak = bool(a.anchors) and not entities.wanted and all(weak_anchor(idx, a, d) for d in a.anchors)
    targeted = (bool(a.anchors) and not weak) or (not a.anchors and a.resolved_from_history and bool(a.history_anchors))
    if weak:  # formation désignée par un mot ambigu (« réseaux sociaux » ≠ licence Réseaux) : pas de filtre ; copie
        # locale : l'analyse partagée garde la formation (contrôle des faits et des montants après génération)
        a = dataclasses.replace(a, anchors=[])
    allowed, subjects = metadata_filter(idx, a, q.background) if targeted else (None, [])
    search = state.get("semantic_search")
    u = state.get("understanding")
    queries = [q.search_text] + ([state["query"]] if u is not None and u.query_fr else [])
    k = max(settings.rag_candidates_k, 2 * len(allowed or ()))
    passages: Dict[Tuple[str, int], Passage] = {}
    if search is not None:
        try:
            for text in dict.fromkeys(x for x in queries if x):
                for p in search(text, k, allowed, None if targeted else q.institution):
                    key = (p.slug, p.chunk_index)
                    if key not in passages or p.score > passages[key].score:
                        passages[key] = p
            # Les fiches longues remplissent les k extraits : chaque document sujet du filtre (formation demandée,
            # document général de l'intention) garde au moins son meilleur extrait (même recherche dense, filtrée)
            have = {p.slug for p in passages.values()}
            for slug in [s for s in subjects if s not in have]:
                for p in search(queries[0], 1, [slug], None):
                    passages[(p.slug, p.chunk_index)] = p
        except Exception as exc:
            logger.warning(f"Recherche vectorielle indisponible : {exc}")
    found = [p for p in passages.values() if p.slug not in q.background]
    fiches = list(a.anchors or (a.history_anchors if a.resolved_from_history else []))[:2] if targeted else []
    return {"passages": found, "subjects": subjects, "fiches": fiches,
            "trace": _t(state, f"retrieve(dense, filtre={allowed if allowed is not None else q.institution or '-'}, "
                               f"extraits={len(found)})")}


def node_rerank(state: PipelineState) -> PipelineState:
    """Aucun score ajouté : les extraits sont regroupés par document dans l'ordre de similarité cosinus."""
    idx, limit = state["index"], state.get("limit") or 3
    docs = passages_to_docs(state.get("passages") or [], idx, limit, state.get("subjects") or [],
                            state.get("fiches") or [])
    return {"docs": docs, "trace": _t(state, f"rerank({[(d['document_id'], d['similarity']) for d in docs]})")}


def route_after_validate(state: PipelineState) -> str:
    return state["route"]


def route_after_retrieve(state: PipelineState) -> str:
    return "rerank"


_GRAPH = None


def build_graph():
    from langgraph.graph import END, START, StateGraph
    g = StateGraph(PipelineState)
    g.add_node("understand", node_understand)
    g.add_node("rules_nlu", node_rules_nlu)
    g.add_node("llm_nlu", node_llm_nlu)
    g.add_node("validate", node_validate)
    g.add_node("clarify", node_clarify)
    g.add_node("smalltalk", node_smalltalk)
    g.add_node("catalogue", node_catalogue)
    g.add_node("out_of_scope", node_out_of_scope)
    g.add_node("retrieve", node_retrieve)
    g.add_node("rerank", node_rerank)
    g.add_conditional_edges(START, route_start, {"understand": "understand", "rules_nlu": "rules_nlu"})
    g.add_edge("understand", "validate")
    g.add_conditional_edges("rules_nlu", route_after_rules, {"llm_nlu": "llm_nlu", "validate": "validate"})
    g.add_edge("llm_nlu", "validate")
    g.add_conditional_edges("validate", route_after_validate,
                            {"clarify": "clarify", "smalltalk": "smalltalk", "catalogue": "catalogue",
                             "out_of_scope": "out_of_scope", "retrieve": "retrieve"})
    g.add_conditional_edges("retrieve", route_after_retrieve, {"rerank": "rerank", "end": END})
    for node in ("clarify", "smalltalk", "catalogue", "out_of_scope", "rerank"):
        g.add_edge(node, END)
    return g.compile()


def _run_sequential(state: PipelineState) -> PipelineState:
    """Même graphe sans LangGraph (dépendance absente) : mêmes nœuds, mêmes routes."""
    if route_start(state) == "understand":
        state.update(node_understand(state))
    else:
        state.update(node_rules_nlu(state))
        if route_after_rules(state) == "llm_nlu":
            state.update(node_llm_nlu(state))
    state.update(node_validate(state))
    node = {"clarify": node_clarify, "smalltalk": node_smalltalk, "catalogue": node_catalogue,
            "out_of_scope": node_out_of_scope, "retrieve": node_retrieve}[state["route"]]
    state.update(node(state))
    if state["route"] == "retrieve" and route_after_retrieve(state) == "rerank":
        state.update(node_rerank(state))
    return state


@dataclass
class PipelineResult:
    route: str
    analysis: nlu.QueryAnalysis
    docs: List[Dict[str, Any]]
    llm_calls: int
    trace: List[str]
    ms: float
    understanding: Any = None

    @property
    def clarify(self) -> bool:
        return self.route == "clarify"


def run_pipeline(query: str, history: Optional[List[Dict[str, str]]] = None, *, index: nlu.CorpusIndex,
                 db=None, semantic_search: Optional[SemanticSearch] = None, limit: int = 3) -> PipelineResult:
    global _GRAPH
    t0 = time.perf_counter()
    state: PipelineState = {"query": query, "history": history or [], "index": index, "limit": limit,
                            "semantic_search": semantic_search or db_semantic_search(db)
                            or memory_semantic_search(index), "trace": []}
    try:
        if _GRAPH is None:
            _GRAPH = build_graph()
        out = _GRAPH.invoke(state)
    except ImportError:
        out = _run_sequential(state)
    return PipelineResult(route=out.get("route", "retrieve"), analysis=out["analysis"], docs=out.get("docs") or [],
                          llm_calls=out.get("llm_calls", 0), trace=out.get("trace", []),
                          ms=round((time.perf_counter() - t0) * 1000, 2), understanding=out.get("understanding"))
