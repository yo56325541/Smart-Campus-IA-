"""Construction du dataset conversationnel SmartCampus AI (FR / Derja arabe / Arabizi / mixte).

Sources réutilisées (aucune donnée inventée présentée comme réelle) :
1. `data/corpus_rag_iit_isb.json` — corpus officiel IIT / ISB (41 documents) :
   les RÉPONSES sont des extraits VERBATIM du document ; seules les QUESTIONS sont
   des gabarits rédigés à la main en 4 variantes linguistiques (champ `origin="template_corpus"`).
2. Moteur de règles du backend (`app/services_llm.py`) : réponses de salutation,
   de clarification et d'information absente reprises à l'identique (`origin="backend_rules"`).
3. Données réelles optionnelles fournies par l'utilisateur (JSONL, `origin="user_provided"`).

Les 19 questions SA-32 (`data/eval_questions_sa32.json`) sont RÉSERVÉES à l'évaluation :
toute question d'entraînement identique (après normalisation) est exclue.

Contrôles : validation de structure, exemples vides, doublons, contradictions,
découpage train/validation/test PAR GROUPE (document source / scénario) pour éviter
toute fuite, stratifié par tâche, avec vérification des proportions linguistiques.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .text_utils import LANGUAGES, detect_language, normalize_for_key, split_sentences

SPLITS = ("train", "validation", "test")

# ---------------------------------------------------------------------------
# Prompt système d'entraînement (compact) — résumé fidèle des règles du backend.
# Le prompt de production complet (~1 300 tokens) dépasserait max_seq_len=512 ;
# il reste utilisable à l'évaluation (eval_use_production_prompt=True).
# ---------------------------------------------------------------------------
TRAIN_SYSTEM_PROMPT = (
    "Tu es SmartCampus AI, l'assistant officiel d'orientation et d'admission de l'IIT "
    "(Institut International de Technologie) et de l'ISB (International School of Business) de Sfax, Tunisie.\n"
    "Règles :\n"
    "1. Réponds uniquement à partir du CONTEXTE DOCUMENTAIRE ci-dessous ; n'invente jamais de frais, de dates, "
    "de conditions d'admission ni de formations.\n"
    "2. Si l'information est absente du contexte, dis-le clairement et oriente vers les contacts officiels.\n"
    "3. Les données marquées non_verifie (notamment les frais) sont indicatives et doivent être revalidées "
    "auprès de l'administration.\n"
    "4. Aucune admission, équivalence ou dispense n'est automatique : seule la commission d'admission décide.\n"
    "5. Si la question est ambiguë, demande une précision.\n"
    "6. Cite l'identifiant du document [document_id] et son URL.\n"
    "7. Réponds dans la langue de l'utilisateur (français, derja tunisienne en graphie arabe ou Arabizi) ; "
    "les informations officielles peuvent rester en français.\n"
    "Contacts officiels : IIT : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/ ; "
    "ISB : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/"
)
CONTEXT_HEADER = "--- CONTEXTE DOCUMENTAIRE ACADÉMIQUE OFFICIEL ---"
CONTEXT_FOOTER = "-------------------------------------------------"
NO_CONTEXT_TEXT = "Aucune information académique spécifique trouvée."  # chaîne identique au backend

# Coordonnées officielles : identiques au prompt système du backend (vérifié au build).
OFFICIAL_CONTACTS = {
    "IIT": "ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/",
    "ISB": "contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/",
}
FEE_CAVEAT = ("Tarifs et frais de scolarité indicatifs : ces montants doivent être obligatoirement "
              "revalidés auprès de l'administration avant tout engagement financier.")
ADMISSION_CAVEAT = ("Toute admission, équivalence ou dispense relève exclusivement de la décision "
                    "de la commission d'admission de l'établissement.")
UNVERIFIED_NOTE = "Statut du document : non vérifié — information à confirmer auprès de l'établissement."

# ---------------------------------------------------------------------------
# Gabarits de questions (rédigés à la main — à faire relire par un locuteur natif)
#   {f}  : nom de formation avec article français   {fb} : nom nu   {e} : IIT / ISB
#   {t}/{ta}/{tl} : sujet (documents non-programme) en FR / graphie arabe / latin
# ---------------------------------------------------------------------------
QUESTION_TEMPLATES: Dict[str, Dict[str, List[str]]] = {
    "presentation": {
        "fr": ["Pouvez-vous me présenter {f} à l'{e} ?", "Je voudrais des informations sur {f}.", "En quoi consiste {f} ?"],
        "ar_tn": ["شنوّة هي {fb} في {e}؟", "نحب نعرف أكثر على {fb}.", "عطيني معلومات على {fb} متاع {e}."],
        "arabizi": ["chnowa hiya {fb} fel {e} ?", "n7eb na3ref akther 3la {fb}", "a3tini ma3loumet 3la {fb} mta3 {e}"],
        "mixed": ["Salut, chnowa le programme mta3 {fb} ?", "n7eb des informations 3la {f} svp", "c'est quoi {fb}, tnajem t9oli akther ?"],
    },
    "prerequis": {
        "fr": ["Quelles sont les conditions d'accès à {f} ?", "Quel baccalauréat faut-il pour intégrer {f} ?", "Quels sont les prérequis pour {f} ?"],
        "ar_tn": ["شنوّة الشروط باش نقرا {fb}؟", "شنوّة الباك اللي يلزم باش ندخل {fb}؟"],
        "arabizi": ["chnouma el chourout bech na9ra {fb} ?", "ama bac lezem bech nodkhol {fb} ?"],
        "mixed": ["les prérequis mta3 {fb} chnouma ?", "quel bac lezem pour {f} ?"],
    },
    "frais": {
        "fr": ["Combien coûte {f} ?", "Quels sont les frais de scolarité de {f} ?"],
        "ar_tn": ["قدّاش الفلوس متاع {fb}؟", "قدّاش تكلّف {fb}؟"],
        "arabizi": ["9adech el flous mta3 {fb} ?", "b9adech {fb} fel {e} ?"],
        "mixed": ["les frais mta3 {fb} 9adech ?", "c'est combien les frais de {fb} fel {e} ?"],
    },
    "debouches": {
        "fr": ["Quels sont les débouchés après {f} ?", "Quels métiers peut-on exercer après {f} ?"],
        "ar_tn": ["شنوّة الخدمة اللي نجّم نخدمها بعد {fb}؟", "{fb} وين توصّل في الخدمة؟"],
        "arabizi": ["ba3d {fb} chnowa nejjem nekhdem ?", "{fb} fiha khedma ba3d ?"],
        "mixed": ["les débouchés mta3 {fb} chnouma ?", "après {f}, chnowa les métiers elli nejjem na3malhom ?"],
    },
    "modules": {
        "fr": ["Quels modules sont enseignés dans {f} ?", "Qu'est-ce qu'on étudie en {fb} ?"],
        "ar_tn": ["شنوّة المواد اللي نقراوها في {fb}؟"],
        "arabizi": ["chnouma el modules elli na9raw fihom fi {fb} ?"],
        "mixed": ["chnouma les matières mta3 {fb} ?"],
    },
    "duree": {
        "fr": ["Quelle est la durée de {f} ?", "Combien d'années dure {f} ?"],
        "ar_tn": ["قدّاش من عام تدوم {fb}؟"],
        "arabizi": ["{fb} 9adech men 3am ?"],
        "mixed": ["la durée mta3 {fb} 9adech men 3am ?"],
    },
    "frais_general": {
        "fr": ["Quels sont les frais de scolarité à l'{e} ?", "Combien coûtent les études à l'{e} ?"],
        "ar_tn": ["قدّاش الفلوس متاع القراية في {e}؟"],
        "arabizi": ["9adech el flous mta3 el 9raya fel {e} ?"],
        "mixed": ["les frais de scolarité fel {e} 9adech ?"],
    },
    "topic": {
        "fr": ["Pouvez-vous m'expliquer {t} ?", "J'aimerais connaître {t}."],
        "ar_tn": ["فسّرلي {ta} من فضلك.", "نحب نعرف {ta}."],
        "arabizi": ["fasserli {tl} 3aychek", "n7eb na3ref {tl}"],
        "mixed": ["svp, kifech {t} ?", "n7eb des infos 3la {t}"],
    },
}

# Libellés des documents non-programme (sujet de la question). Clé = document_id.
TOPIC_LABELS = {
    "procedure-admission-ingenierie-iit": {
        "t": "la procédure d'admission en cycle ingénieur à l'IIT",
        "ta": "إجراءات القبول في cycle ingénieur بالـ IIT",
        "tl": "el procédure mta3 l'admission fi cycle ingénieur IIT",
        "intent": "admission",
    },
    "criteres-admission-ingenierie-iit-pdf": {
        "t": "les critères d'admission en cycle ingénieur à l'IIT",
        "ta": "شروط القبول في cycle ingénieur بالـ IIT",
        "tl": "el chourout mta3 el admission fi cycle ingénieur IIT",
        "intent": "admission",
    },
    "bourses-iit": {
        "t": "les bourses proposées par l'IIT",
        "ta": "المنح (les bourses) اللي تعطيها IIT",
        "tl": "el bourset elli ta3tihom IIT",
        "intent": "bourses",
    },
    "admission-et-preinscription-isb": {
        "t": "la préinscription à l'ISB",
        "ta": "التسجيل المسبق (préinscription) في ISB",
        "tl": "el préinscription fel ISB",
        "intent": "admission",
    },
}

ANSWER_OPENERS = {
    "fr": "D'après le document officiel `[{doc_id}]` ({e}) sur **{about}** :",
    "ar_tn": "حسب الوثيقة الرسمية `[{doc_id}]` ({e}) على **{about}**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :",
    "arabizi": "7asb el document officiel `[{doc_id}]` ({e}) 3la **{about}**, hedhom el ma3loumet elli mawjoudin :",
    "mixed": "7asb el document officiel `[{doc_id}]` ({e}) 3la **{about}**, voici les infos disponibles :",
}
ANSWER_CLOSERS = {
    "fr": "",
    "ar_tn": "إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.",
    "arabizi": "Ken t7eb tafasil akther, ettasel bel administration directement.",
    "mixed": "Ken t7eb plus de détails, contacti l'administration directement.",
}

# Scénarios « information absente » : vérifiés absents du corpus au moment du build.
NO_INFO_SCENARIOS = [
    {
        "id": "date-limite", "kind": "date_limite", "keywords": ["date limite", "deadline"], "institutions": ["IIT", "ISB"],
        "q": {"fr": "Quelle est la date limite pour déposer mon dossier de candidature à l'{e} ?",
              "ar_tn": "وقتاش آخر أجل باش نحطّ الدوسي متاعي في {e}؟",
              "arabizi": "wa9tech e5er ajel bech n7ott el dossier mte3i fel {e} ?",
              "mixed": "la date limite mta3 el candidature fel {e} wa9tech ?"},
    },
    {
        "id": "logement", "kind": "no_info", "keywords": ["logement", "foyer", "hébergement"], "institutions": ["IIT", "ISB"],
        "q": {"fr": "Est-ce que l'{e} propose un logement ou un foyer pour les étudiants ?",
              "ar_tn": "فمّا فواييه (foyer) للطلبة في {e}؟",
              "arabizi": "famma foyer lel etudiants fel {e} ?",
              "mixed": "est-ce que famma un foyer pour les étudiants fel {e} ?"},
    },
    {
        "id": "nombre-places", "kind": "no_info", "keywords": ["nombre de places", "places disponibles"], "institutions": ["IIT", "ISB"],
        "q": {"fr": "Combien de places sont disponibles cette année à l'{e} ?",
              "ar_tn": "قدّاش من بلاصة فمّا العام هذا في {e}؟",
              "arabizi": "9adech men blasa famma el 3am hedha fel {e} ?",
              "mixed": "combien de places famma cette année fel {e} ?"},
    },
    {
        "id": "medecine", "kind": "not_offered", "keywords": ["médecine", "medecine"], "institutions": [None],
        "q": {"fr": "Est-ce que je peux étudier la médecine chez vous ?",
              "ar_tn": "نجّم نقرا الطب عندكم؟",
              "arabizi": "nejjem na9ra el médecine 3andkom ?",
              "mixed": "est-ce que nejjem étudier la médecine 3andkom ?"},
    },
    {
        "id": "pharmacie", "kind": "not_offered", "keywords": ["pharmacie"], "institutions": [None],
        "q": {"fr": "Proposez-vous une formation en pharmacie ?",
              "ar_tn": "عندكم فورماسيون في الفارماسي؟",
              "arabizi": "3andkom formation fel pharmacie ?",
              "mixed": "vous avez une formation en pharmacie, walla le ?"},
    },
]
NO_INFO_OPENERS = {
    "no_info": {"ar_tn": "للأسف، المعلومة هاذي موش موجودة في المصادر الرسمية المتوفّرة.",
                "arabizi": "Ma3lesh, el ma3louma hedhi mech mawjouda fel sources officielles.",
                "mixed": "Désolé, el ma3louma hedhi mech mawjouda fel sources officielles."},
    "not_offered": {"ar_tn": "الفورماسيون هاذي موش موجودة في IIT ولا في ISB.",
                    "arabizi": "El formation hedhi mech mawjouda fel IIT wala fel ISB.",
                    "mixed": "Désolé, cette formation mech mawjouda fel IIT wala fel ISB."},
}

# Variantes linguistiques des requêtes ambiguës du moteur de règles (clé = motif backend).
CLARIFICATION_VARIANTS = {
    "c'est combien": {"fr": "C'est combien ?", "ar_tn": "قدّاش؟", "arabizi": "b9adech ?", "mixed": "les frais 9adech ?"},
    "est-ce que je peux y accéder": {"fr": "Est-ce que je peux y accéder ?", "ar_tn": "نجّم ندخل؟",
                                     "arabizi": "nejjem nodkhol ?", "mixed": "est-ce que nejjem nodkhol ?"},
    "quelle est la meilleure formation": {"fr": "Quelle est la meilleure formation ?", "ar_tn": "شنوّة أحسن فورماسيون؟",
                                          "arabizi": "chnowa a7sen formation ?", "mixed": "chnowa la meilleure formation ?"},
    "comment faire": {"fr": "Comment faire ?", "ar_tn": "كيفاش نعمل؟", "arabizi": "kifech na3mel ?",
                      "mixed": "comment faire, kifech ?"},
}
CLARIFICATION_OPENERS = {"ar_tn": "باش نعطيك جواب دقيق ورسمي :", "arabizi": "Bech na3tik jaweb exact w officiel :",
                         "mixed": "Bech na3tik une réponse exacte w officielle :"}
GREETING_QUERIES = {"fr": "Bonjour", "ar_tn": "عسلامة", "arabizi": "aslema", "mixed": "Salut, ahla !"}

_INTENT_KEYWORDS = {
    "prerequis": ("prérequis", "admission", "accès", "conditions", "accessible"),
    "frais": ("frais", " dt", "€"),
    "debouches": ("débouchés",),
    "modules": ("modules",),
}


def _stable_int(*parts: Any) -> int:
    return int(hashlib.sha256("||".join(map(str, parts)).encode("utf-8")).hexdigest()[:12], 16)


@dataclass
class Seed:
    """Exemple avant rendu du contexte (le contexte dépend du split, cf. anti-fuite)."""
    id: str
    group_id: str
    task: str
    intent: str
    language: str
    origin: str
    question: str
    answer: str
    institution: Optional[str] = None
    target_doc_ids: List[str] = field(default_factory=list)
    context_policy: str = "target"   # target | same_institution | none | given
    given_messages: Optional[List[Dict[str, str]]] = None  # données utilisateur déjà complètes


# ---------------------------------------------------------------------------
# Formatage du contexte (même gabarit que find_relevant_academic_context du backend)
# ---------------------------------------------------------------------------
def format_context_lines(docs: Sequence[Dict[str, Any]], max_chars: Optional[int] = None) -> str:
    if not docs:
        return NO_CONTEXT_TEXT
    lines = ["Extraits documentaires officiels (RAG IIT / ISB) :"]
    for d in docs:
        content = d.get("content", "")
        if max_chars:
            content = content[:max_chars] + "..."
        lines.append(f"- Doc [{d.get('document_id')}] ({d.get('source_url')}) "
                     f"[Statut: {d.get('statut_verification', 'non_verifie')}] :\n  {content}")
    return "\n".join(lines)


def build_system_message(context_lines: str, production_template: Optional[str] = None) -> str:
    if production_template:
        return production_template.format(academic_context=context_lines)
    return f"{TRAIN_SYSTEM_PROMPT}\n\n{CONTEXT_HEADER}\n{context_lines}\n{CONTEXT_FOOTER}"


# ---------------------------------------------------------------------------
# Génération des seeds depuis le corpus et les règles backend
# ---------------------------------------------------------------------------
def _formation_labels(doc: Dict[str, Any]) -> Tuple[str, str]:
    name = (doc.get("formation") or "").strip()
    niveau = (doc.get("niveau") or "").lower()
    low = name.lower()
    if niveau == "licence" and not low.startswith("licence"):
        bare = f"licence {name}"
        return f"la {bare}", bare
    if niveau == "ingenierie" and "ingénieur" not in low:
        bare = f"cycle ingénieur {name}"
        return f"le {bare}", bare
    if low.startswith(("master", "mastère")):
        return f"le {name}", name
    if low.startswith(("licence", "cycle")):
        return f"le {name}" if low.startswith("cycle") else f"la {name}", name
    return f"la formation {name}", name


def _pick(templates: List[str], *key: Any) -> str:
    return templates[_stable_int(*key) % len(templates)]


def _render_answer(lang: str, doc: Dict[str, Any], about: str, sentences: List[str], intent: str) -> str:
    e = doc.get("etablissement", "")
    lines = [ANSWER_OPENERS[lang].format(doc_id=doc["document_id"], e=e, about=about), ""]
    lines += [f"- {s}" for s in sentences]
    notes = []
    joined = " ".join(sentences).lower()
    if intent in ("frais", "frais_general") or " dt" in joined or "€" in joined:
        notes.append(f"> ⚠️ {FEE_CAVEAT}")
    if intent in ("prerequis", "admission"):
        notes.append(f"> {ADMISSION_CAVEAT}")
    if str(doc.get("statut_verification", "")).startswith("non_verifie"):
        notes.append(f"> ℹ️ {UNVERIFIED_NOTE}")
    if notes:
        lines += [""] + notes
    # Uniquement les coordonnées présentes dans le prompt système : le champ `contact` propre
    # au document n'apparaît pas dans le contexte vu par le modèle (l'utiliser lui apprendrait à inventer).
    contact = OFFICIAL_CONTACTS.get(e)
    if contact:
        lines += ["", f"Contact : {contact}"]
    lines += ["", f"**Source :** `[{doc['document_id']}]` — {doc.get('source_url')}"]
    closer = ANSWER_CLOSERS.get(lang)
    if closer:
        lines += ["", closer]
    return "\n".join(lines).strip()


def seeds_from_corpus(corpus: List[Dict[str, Any]]) -> Tuple[List[Seed], List[str]]:
    seeds: List[Seed] = []
    warnings: List[str] = []
    for doc in corpus:
        doc_id = doc["document_id"]
        e = doc.get("etablissement", "")
        sentences = split_sentences(doc.get("content", ""))
        if not sentences:
            warnings.append(f"{doc_id} : contenu vide, ignoré")
            continue

        plans: List[Tuple[str, str, List[str], Dict[str, str]]] = []  # (intent, template_key, sentences, slots)
        if doc.get("type") == "programme" and doc.get("formation"):
            f, fb = _formation_labels(doc)
            slots = {"f": f, "fb": fb, "e": e}
            about = doc["formation"]
            tagged = {k: [s for s in sentences if any(w in f" {s.lower()}" for w in kws)]
                      for k, kws in _INTENT_KEYWORDS.items()}
            used = {s for v in tagged.values() for s in v}
            intro = [s for s in sentences if s not in used][:2] or sentences[:1]
            plans.append(("presentation", "presentation", intro, slots))
            for intent in ("prerequis", "frais", "debouches", "modules"):
                if tagged[intent]:
                    plans.append((intent, intent, tagged[intent], slots))
            if doc.get("duree"):
                plans.append(("duree", "duree", [f"Durée indiquée dans la fiche officielle : {doc['duree']} ans."], slots))
        elif doc.get("type") == "frais / admission":
            about = f"les frais de scolarité de l'{e}"
            plans.append(("frais_general", "frais_general", sentences, {"e": e}))
        elif doc_id in TOPIC_LABELS:
            lab = TOPIC_LABELS[doc_id]
            about = lab["t"]
            plans.append((lab["intent"], "topic", sentences, {"t": lab["t"], "ta": lab["ta"], "tl": lab["tl"], "e": e}))
        else:
            warnings.append(f"{doc_id} : type '{doc.get('type')}' sans gabarit de question, ignoré (ajouter TOPIC_LABELS)")
            continue

        for intent, tkey, sents, slots in plans:
            for lang in LANGUAGES:
                tpl = _pick(QUESTION_TEMPLATES[tkey][lang], doc_id, intent, lang)
                question = tpl.format(**slots)
                answer = _render_answer(lang, doc, about, sents, intent)
                seeds.append(Seed(
                    id=f"corpus::{doc_id}::{intent}::{lang}", group_id=f"doc::{doc_id}", task="qa_grounded",
                    intent=intent, language=lang, origin="template_corpus", question=question, answer=answer,
                    institution=e, target_doc_ids=[doc_id], context_policy="target",
                ))
    return seeds, warnings


def _no_info_answer(kind: str, lang: str, backend: Dict[str, Any], institution: Optional[str]) -> str:
    contacts = "\n".join(f"• **{k}** : {v}" for k, v in OFFICIAL_CONTACTS.items())
    if kind == "date_limite":
        body = ("La date limite officielle de candidature n'est pas précisée dans le corpus actuel : "
                "je ne peux donc pas vous indiquer de date.\n\n"
                f"Merci de contacter directement le secrétariat officiel :\n{contacts}")
    elif kind == "not_offered":
        body = ("Cette formation n'est pas proposée par l'IIT ni par l'ISB. Les formations couvertes concernent "
                "l'ingénierie, l'informatique et l'architecture (IIT) ainsi que la gestion, la finance, le marketing, "
                "la logistique et le droit des affaires (ISB).\n\n"
                f"Pour toute question, vous pouvez contacter :\n{contacts}")
    else:
        body = backend["no_info_reply"]  # texte exact du moteur de règles
    if lang == "fr":
        return body
    opener_kind = "not_offered" if kind == "not_offered" else "no_info"
    return f"{NO_INFO_OPENERS[opener_kind][lang]}\n\n{body}"


def seeds_from_backend_rules(backend: Dict[str, Any], corpus_text: str) -> Tuple[List[Seed], List[str]]:
    seeds: List[Seed] = []
    warnings: List[str] = []
    corpus_low = corpus_text.lower()

    for sc in NO_INFO_SCENARIOS:
        if any(k in corpus_low for k in sc["keywords"]):
            warnings.append(f"Scénario '{sc['id']}' ignoré : un mot-clé apparaît dans le corpus.")
            continue
        for inst in sc["institutions"]:
            for lang in LANGUAGES:
                q = sc["q"][lang].format(e=inst or "")
                seeds.append(Seed(
                    id=f"rules::noinfo::{sc['id']}::{inst}::{lang}", group_id=f"noinfo::{sc['id']}", task="no_info",
                    intent=sc["kind"], language=lang, origin="backend_rules", question=q,
                    answer=_no_info_answer(sc["kind"], lang, backend, inst), institution=inst,
                    context_policy="same_institution",
                ))

    prefix = backend["clarification_prefix"]
    for pattern, clarif in backend["ambiguous_patterns"]:
        variants = CLARIFICATION_VARIANTS.get(pattern)
        if not variants:
            warnings.append(f"Motif ambigu '{pattern}' sans variantes linguistiques : seule la version FR est utilisée.")
            variants = {"fr": pattern.capitalize() + " ?"}
        for lang, q in variants.items():
            fr_answer = f"{prefix}{clarif}"
            answer = fr_answer if lang == "fr" else f"{CLARIFICATION_OPENERS[lang]} {clarif}"
            seeds.append(Seed(
                id=f"rules::clarif::{normalize_for_key(pattern).replace(' ', '-')}::{lang}",
                group_id=f"clarif::{normalize_for_key(pattern)}", task="clarification", intent="ambiguous",
                language=lang, origin="backend_rules", question=q, answer=answer, context_policy="none",
            ))

    for lang, q in GREETING_QUERIES.items():
        seeds.append(Seed(
            id=f"rules::greeting::{lang}", group_id="greeting", task="greeting", intent="greeting", language=lang,
            origin="backend_rules", question=q, answer=backend["greeting_reply"], context_policy="none",
        ))
    return seeds, warnings


def load_user_examples(paths: Iterable[Path]) -> Tuple[List[Seed], List[str]]:
    """JSONL réel fourni par l'utilisateur. Formats acceptés par ligne :
    {"messages": [{"role": ..., "content": ...}, ...], "language"?: ..., "group_id"?: ..., "task"?: ...}
    {"question": "...", "answer": "...", "context"?: "...", "language"?: ..., "group_id"?: ...}
    """
    seeds: List[Seed] = []
    warnings: List[str] = []
    for path in paths:
        path = Path(path)
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                warnings.append(f"{path.name}:{lineno} JSON invalide ({exc.msg}) — ligne ignorée")
                continue
            if "messages" in rec:
                msgs = rec["messages"]
                users = [m.get("content", "") for m in msgs if isinstance(m, dict) and m.get("role") == "user"]
                question = users[-1] if users else ""
                answer = msgs[-1].get("content", "") if msgs and isinstance(msgs[-1], dict) else ""
                given = msgs
            else:
                question, answer = rec.get("question", ""), rec.get("answer", "")
                ctx = rec.get("context")
                given = [{"role": "system", "content": build_system_message(ctx or NO_CONTEXT_TEXT)},
                         {"role": "user", "content": question}, {"role": "assistant", "content": answer}]
            lang = rec.get("language") or detect_language(question)
            sid = f"user::{path.stem}::{lineno}"
            seeds.append(Seed(
                id=sid, group_id=str(rec.get("group_id") or sid), task=rec.get("task", "user_dialogue"),
                intent=rec.get("intent", "user"), language=lang, origin="user_provided", question=question,
                answer=answer, context_policy="given", given_messages=given,
            ))
    return seeds, warnings


# ---------------------------------------------------------------------------
# Validation, doublons, contradictions
# ---------------------------------------------------------------------------
_PLACEHOLDER = re.compile(r"\{[a-z_]{1,12}\}")


def validate_messages(messages: Any) -> List[str]:
    errors = []
    if not isinstance(messages, list) or len(messages) < 2:
        return ["messages doit être une liste d'au moins 2 tours"]
    roles = []
    for i, m in enumerate(messages):
        if not isinstance(m, dict) or m.get("role") not in ("system", "user", "assistant"):
            errors.append(f"tour {i} : rôle invalide")
            continue
        content = m.get("content")
        if not isinstance(content, str) or not content.strip():
            errors.append(f"tour {i} ({m.get('role')}) : contenu vide")
        elif _PLACEHOLDER.search(content):
            errors.append(f"tour {i} : gabarit non résolu {_PLACEHOLDER.search(content).group(0)}")
        elif len(content) > 12000:
            errors.append(f"tour {i} : contenu trop long ({len(content)} caractères)")
        roles.append(m.get("role"))
    if roles and roles[-1] != "assistant":
        errors.append("le dernier tour doit être une réponse assistant")
    if "user" not in roles:
        errors.append("aucun tour utilisateur")
    if any(r == "system" for r in roles[1:]):
        errors.append("message system ailleurs qu'en première position")
    last = messages[-1].get("content", "") if isinstance(messages[-1], dict) else ""
    if isinstance(last, str) and "<think>" in last:
        errors.append("la réponse contient une balise <think> (le modèle est entraîné en mode non-thinking)")
    return errors


def _prompt_key(messages: List[Dict[str, str]]) -> str:
    return normalize_for_key(" || ".join(m["content"] for m in messages[:-1]))


def _full_key(messages: List[Dict[str, str]]) -> str:
    return normalize_for_key(" || ".join(f"{m['role']}:{m['content']}" for m in messages))


def deduplicate_and_check(examples: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    report: Dict[str, Any] = {"invalid": [], "duplicates": [], "contradictions": []}
    valid = []
    for ex in examples:
        errs = validate_messages(ex.get("messages"))
        if errs:
            report["invalid"].append({"id": ex.get("id"), "errors": errs})
        else:
            valid.append(ex)

    seen: Dict[str, str] = {}
    unique = []
    for ex in valid:
        k = _full_key(ex["messages"])
        if k in seen:
            report["duplicates"].append({"id": ex["id"], "duplicate_of": seen[k]})
            continue
        seen[k] = ex["id"]
        unique.append(ex)

    by_prompt: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for ex in unique:
        by_prompt[_prompt_key(ex["messages"])].append(ex)
    conflicted = set()
    for group in by_prompt.values():
        answers = {normalize_for_key(ex["messages"][-1]["content"]) for ex in group}
        if len(answers) > 1:
            ids = [ex["id"] for ex in group]
            report["contradictions"].append({"ids": ids, "reason": "même entrée, réponses différentes"})
            conflicted.update(ids)
    clean = [ex for ex in unique if ex["id"] not in conflicted]
    report["counts"] = {"input": len(examples), "invalid": len(report["invalid"]),
                        "duplicates": len(report["duplicates"]), "contradiction_removed": len(conflicted),
                        "kept": len(clean)}
    return clean, report


# ---------------------------------------------------------------------------
# Découpage par groupe, stratifié par tâche
# ---------------------------------------------------------------------------
def assign_group_splits(seeds: List[Seed], val_ratio: float, test_ratio: float, seed: int) -> Dict[str, str]:
    task_of_group: Dict[str, str] = {}
    for s in seeds:
        task_of_group.setdefault(s.group_id, s.task)
    groups_by_task: Dict[str, List[str]] = defaultdict(list)
    for g, t in task_of_group.items():
        groups_by_task[t].append(g)

    assignment: Dict[str, str] = {}
    for task in sorted(groups_by_task):
        groups = sorted(groups_by_task[task])
        random.Random(f"{seed}:{task}").shuffle(groups)
        n = len(groups)
        if n < 3 or task == "greeting":
            n_test = n_val = 0
        else:
            n_test = max(1, round(n * test_ratio))
            n_val = max(1, round(n * val_ratio))
        for i, g in enumerate(groups):
            assignment[g] = "test" if i < n_test else ("validation" if i < n_test + n_val else "train")
    return assignment


def _render_seed(seed: Seed, split_docs: List[Dict[str, Any]], docs_by_id: Dict[str, Dict[str, Any]],
                 rng_seed: int) -> Dict[str, Any]:
    rng = random.Random(_stable_int(rng_seed, seed.id))
    if seed.context_policy == "given":
        messages = seed.given_messages
        context_ids: List[str] = []
    else:
        if seed.context_policy == "target":
            ctx = [docs_by_id[d] for d in seed.target_doc_ids]
            pool = [d for d in split_docs if d["document_id"] not in seed.target_doc_ids]
            if pool and rng.random() < 0.5:  # distracteur (même split -> pas de fuite)
                ctx.append(rng.choice(pool))
                rng.shuffle(ctx)
        elif seed.context_policy == "same_institution":
            pool = [d for d in split_docs if not seed.institution or d.get("etablissement") == seed.institution]
            pool = pool or split_docs
            ctx = [rng.choice(pool)] if pool else []
        else:
            ctx = []
        context_ids = [d["document_id"] for d in ctx]
        messages = [
            {"role": "system", "content": build_system_message(format_context_lines(ctx))},
            {"role": "user", "content": seed.question},
            {"role": "assistant", "content": seed.answer},
        ]
    return {
        "id": seed.id, "group_id": seed.group_id, "task": seed.task, "intent": seed.intent,
        "language": seed.language, "origin": seed.origin, "synthetic_question": seed.origin == "template_corpus",
        "institution": seed.institution, "target_doc_ids": seed.target_doc_ids, "context_doc_ids": context_ids,
        "messages": messages,
    }


@dataclass
class BuildResult:
    splits: Dict[str, List[Dict[str, Any]]]
    stats: Dict[str, Any]
    quality_report: Dict[str, Any]


def build_dataset(corpus: List[Dict[str, Any]], backend: Dict[str, Any], *,
                  sa32_queries: Sequence[str] = (), user_files: Sequence[Path] = (),
                  val_ratio: float = 0.1, test_ratio: float = 0.1, seed: int = 42) -> BuildResult:
    # Cohérence avec le backend : les contacts utilisés doivent figurer dans son prompt système
    for inst, contact in OFFICIAL_CONTACTS.items():
        first = contact.split(" / ")[0]
        if first not in backend["system_prompt_template"]:
            raise ValueError(f"Contact {inst} '{first}' absent du prompt backend : mettre à jour OFFICIAL_CONTACTS.")

    warnings: List[str] = []
    s1, w1 = seeds_from_corpus(corpus)
    s2, w2 = seeds_from_backend_rules(backend, " ".join(d.get("content", "") for d in corpus))
    s3, w3 = load_user_examples(user_files)
    warnings += w1 + w2 + w3
    seeds = s1 + s2 + s3

    reserved = {normalize_for_key(q) for q in sa32_queries}
    excluded_sa32 = [s.id for s in seeds if normalize_for_key(s.question) in reserved]
    seeds = [s for s in seeds if normalize_for_key(s.question) not in reserved]

    assignment = assign_group_splits(seeds, val_ratio, test_ratio, seed)
    docs_by_id = {d["document_id"]: d for d in corpus}
    split_docs: Dict[str, List[Dict[str, Any]]] = {k: [] for k in SPLITS}
    for d in corpus:
        split_docs[assignment.get(f"doc::{d['document_id']}", "train")].append(d)

    rendered = [dict(_render_seed(s, split_docs[assignment[s.group_id]], docs_by_id, seed), split=assignment[s.group_id])
                for s in seeds]
    clean, quality = deduplicate_and_check(rendered)
    quality["excluded_sa32_overlap"] = excluded_sa32
    quality["warnings"] = warnings

    splits = {k: [ex for ex in clean if ex["split"] == k] for k in SPLITS}
    leakage = check_leakage(splits)
    quality["leakage"] = leakage
    if leakage["group_overlap"] or leakage["prompt_overlap"] or leakage["test_doc_in_train_context"]:
        raise AssertionError(f"Fuite détectée entre splits : {leakage}")
    stats = compute_stats(splits)
    return BuildResult(splits=splits, stats=stats, quality_report=quality)


def check_leakage(splits: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    groups = {k: {ex["group_id"] for ex in v} for k, v in splits.items()}
    prompts = {k: {_prompt_key(ex["messages"]) for ex in v} for k, v in splits.items()}
    overlap_g, overlap_p = [], []
    for a, b in (("train", "validation"), ("train", "test"), ("validation", "test")):
        overlap_g += sorted(groups[a] & groups[b])
        overlap_p += [f"{a}/{b}"] * len(prompts[a] & prompts[b])
    test_targets = {d for ex in splits["test"] for d in ex["target_doc_ids"]}
    val_targets = {d for ex in splits["validation"] for d in ex["target_doc_ids"]}
    train_ctx = {d for ex in splits["train"] for d in ex["context_doc_ids"]}
    return {
        "group_overlap": overlap_g,
        "prompt_overlap": overlap_p,
        "test_doc_in_train_context": sorted(test_targets & train_ctx),
        "validation_doc_in_train_context": sorted(val_targets & train_ctx),
    }


def compute_stats(splits: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    stats: Dict[str, Any] = {"total": sum(len(v) for v in splits.values()), "splits": {}}
    overall_lang = Counter(ex["language"] for v in splits.values() for ex in v)
    stats["language_overall"] = dict(overall_lang)
    for name, exs in splits.items():
        lang = Counter(ex["language"] for ex in exs)
        n = len(exs) or 1
        det = Counter(detect_language(ex["messages"][-2]["content"]) == ex["language"] for ex in exs
                      if ex["origin"] != "user_provided")
        stats["splits"][name] = {
            "examples": len(exs),
            "groups": len({ex["group_id"] for ex in exs}),
            "by_language": dict(lang),
            "language_share": {k: round(v / n, 3) for k, v in sorted(lang.items())},
            "by_task": dict(Counter(ex["task"] for ex in exs)),
            "by_intent": dict(Counter(ex["intent"] for ex in exs)),
            "by_origin": dict(Counter(ex["origin"] for ex in exs)),
            "by_institution": dict(Counter(str(ex["institution"]) for ex in exs)),
            "avg_chars": {
                "system": round(sum(len(ex["messages"][0]["content"]) for ex in exs) / n),
                "user": round(sum(len(ex["messages"][-2]["content"]) for ex in exs) / n),
                "assistant": round(sum(len(ex["messages"][-1]["content"]) for ex in exs) / n),
            },
            "language_detector_agreement": round(det[True] / max(1, sum(det.values())), 3),
        }
    total = stats["total"] or 1
    stats["language_share_overall"] = {k: round(v / total, 3) for k, v in sorted(overall_lang.items())}
    stats["max_language_share_deviation"] = round(max(
        (abs(stats["splits"][s]["language_share"].get(l, 0) - stats["language_share_overall"][l])
         for s in SPLITS if stats["splits"][s]["examples"] for l in stats["language_share_overall"]), default=0.0), 3)
    return stats


def write_dataset(result: BuildResult, out_dir: Path) -> Dict[str, str]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, exs in result.splits.items():
        p = out_dir / f"{name}.jsonl"
        with p.open("w", encoding="utf-8", newline="\n") as fh:
            for ex in exs:
                fh.write(json.dumps(ex, ensure_ascii=False) + "\n")
        paths[name] = str(p)
    (out_dir / "dataset_stats.json").write_text(json.dumps(result.stats, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "quality_report.json").write_text(json.dumps(result.quality_report, ensure_ascii=False, indent=2),
                                                 encoding="utf-8")
    return paths


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    with Path(path).open(encoding="utf-8") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def format_stats_table(stats: Dict[str, Any]) -> str:
    rows = ["| Split | Exemples | Groupes | fr | ar_tn | arabizi | mixed |", "|---|---|---|---|---|---|---|"]
    for name in SPLITS:
        s = stats["splits"].get(name, {})
        lang = s.get("by_language", {})
        rows.append(f"| {name} | {s.get('examples', 0)} | {s.get('groups', 0)} | "
                    + " | ".join(str(lang.get(l, 0)) for l in LANGUAGES) + " |")
    return "\n".join(rows)
