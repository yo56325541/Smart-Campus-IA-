"""Dataset v2 (≥ 2 000 exemples) — mêmes garanties que v1, couverture élargie.

Nouveautés par rapport à v1 (`dataset_builder.py`, conservé tel quel) :
- toutes les paraphrases d'une même question (au lieu d'une seule par langue) ;
- variantes avec fautes d'orthographe fréquentes (FR, Arabizi, graphie arabe) ;
- conversations multi-tours avec questions de suivi anaphoriques (« w les frais ? ») ;
- comparaisons entre deux spécialités (deux extraits officiels côte à côte) ;
- orientation selon le type de bac (correspondance LITTÉRALE avec la phrase de prérequis citée) ;
- questions hors sujet, plus de clarifications et de cas « information absente ».

Règles inchangées : chaque réponse universitaire est un extrait VERBATIM d'un document présent dans
le contexte du modèle ; seules les questions et les formules d'introduction sont rédigées (et marquées).
Aucun exemple n'est fabriqué pour atteindre un volume : un intent absent d'un document n'est pas généré.

Anti-fuite : chaque groupe (document, paire comparée, profil d'orientation, scénario) appartient à
un seul split ; toutes les paraphrases, fautes et conversations d'un groupe restent ensemble ; les
documents du contexte sont pris dans le split du groupe ; aucune question normalisée identique
ne peut apparaître dans deux splits.
"""
from __future__ import annotations

import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from .dataset_builder import (ADMISSION_CAVEAT, ANSWER_CLOSERS, CLARIFICATION_OPENERS, CLARIFICATION_VARIANTS,
                              FEE_CAVEAT, NO_INFO_OPENERS, NO_INFO_SCENARIOS, OFFICIAL_CONTACTS, QUESTION_TEMPLATES,
                              SPLITS, TOPIC_LABELS, UNVERIFIED_NOTE, _INTENT_KEYWORDS, _formation_labels,
                              _no_info_answer, _render_answer, _stable_int, build_system_message,
                              deduplicate_and_check, format_context_lines, load_user_examples)
from .text_utils import LANGUAGES, detect_language, normalize_for_key, split_sentences

DATASET_VERSION = "v2"
TARGET_RATIOS = {"train": 0.8, "validation": 0.1, "test": 0.1}
MAX_EXAMPLE_CHARS = 3300  # ≈ 1 024 tokens Qwen : vérifié par test avec le vrai tokenizer

# ---------------------------------------------------------------------------
# Paraphrases supplémentaires (ajoutées aux gabarits v1)
# ---------------------------------------------------------------------------
EXTRA_TEMPLATES: Dict[str, Dict[str, List[str]]] = {
    "presentation": {
        "fr": ["Parlez-moi de {f}.", "Que propose {f} ?", "C'est quoi {f} exactement ?"],
        "ar_tn": ["حكيلي على {fb}.", "{fb} شنوّة فيها؟"],
        "arabizi": ["e7kili 3la {fb}", "{fb} chnowa fiha ?"],
        "mixed": ["parle-moi 3la {fb} svp", "{fb} c'est quoi exactement, chnowa fiha ?"],
    },
    "prerequis": {
        "fr": ["Qui peut s'inscrire en {fb} ?", "Quelles conditions faut-il remplir pour entrer en {fb} ?"],
        "ar_tn": ["شكون ينجّم يسجّل في {fb}؟", "كيفاش ندخل {fb}؟"],
        "arabizi": ["chkoun ynajem yetsajel fi {fb} ?", "kifech nodkhol {fb} ?"],
        "mixed": ["les conditions bech nodkhol {fb} chnouma ?", "chkoun ynajem s'inscrire en {fb} ?"],
    },
    "frais": {
        "fr": ["Quel est le prix de {f} ?", "Combien faut-il payer pour {f} ?"],
        "ar_tn": ["بقدّاش {fb}؟", "قدّاش لازم نخلّص على {fb}؟"],
        "arabizi": ["9adech lezem nkhalles 3la {fb} ?", "el prix mta3 {fb} 9adech ?"],
        "mixed": ["le prix mta3 {fb} b9adech ?", "combien nkhalles pour {fb} ?"],
    },
    "debouches": {
        "fr": ["Après {f}, on peut travailler où ?", "Quelles carrières sont possibles après {f} ?"],
        "ar_tn": ["بعد {fb} وين نجّم نخدم؟"],
        "arabizi": ["ba3d {fb} win nejjem nekhdem ?"],
        "mixed": ["après {fb}, win nejjem nekhdem ?"],
    },
    "modules": {
        "fr": ["Quel est le programme des cours de {f} ?"],
        "ar_tn": ["شنوّة البرنامج متاع {fb}؟"],
        "arabizi": ["chnowa el programme mta3 el cours fi {fb} ?"],
        "mixed": ["le programme des cours mta3 {fb} chnowa ?"],
    },
    "duree": {
        "fr": ["{f} dure combien de temps ?"],
        "ar_tn": ["{fb} قدّاش تاخو من عام؟"],
        "arabizi": ["9adech men sna {fb} ?"],
        "mixed": ["{fb} dure combien, 9adech men sna ?"],
    },
    "frais_general": {
        "fr": ["Quel est le coût des formations à l'{e} ?"],
        "ar_tn": ["قدّاش تكلّف القراية في {e}؟"],
        "arabizi": ["el 9raya fel {e} b9adech ?"],
        "mixed": ["les études fel {e} b9adech ?"],
    },
    "topic": {
        "fr": ["Que faut-il savoir sur {t} ?"],
        "ar_tn": ["شنوّة لازم نعرف على {ta}؟"],
        "arabizi": ["chnowa lezem na3ref 3la {tl} ?"],
        "mixed": ["chnowa lezem na3ref sur {t} ?"],
    },
}


def all_templates(key: str, lang: str) -> List[str]:
    seen, out = set(), []
    for t in QUESTION_TEMPLATES[key][lang] + EXTRA_TEMPLATES.get(key, {}).get(lang, []):
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


# Questions de suivi (sans nommer la formation : résolution d'anaphore par l'historique)
FOLLOW_UPS = {
    "frais": {"fr": "Et quels sont ses frais ?", "ar_tn": "و قدّاش الفلوس متاعها؟",
              "arabizi": "w 9adech el flous mte3ha ?", "mixed": "w les frais 9adech ?"},
    "prerequis": {"fr": "Et quelles sont les conditions d'accès ?", "ar_tn": "و شنوّة الشروط باش ندخلها؟",
                  "arabizi": "w chnouma el chourout bech nodkholha ?", "mixed": "w les prérequis chnouma ?"},
    "debouches": {"fr": "Et après, quels sont les débouchés ?", "ar_tn": "و بعدها وين نجّم نخدم؟",
                  "arabizi": "w ba3dha win nejjem nekhdem ?", "mixed": "w les débouchés ba3dha ?"},
    "modules": {"fr": "Et quels modules y étudie-t-on ?", "ar_tn": "و شنوّة المواد اللي فيها؟",
                "arabizi": "w chnouma el modules elli fiha ?", "mixed": "w les modules chnouma ?"},
    "duree": {"fr": "Et elle dure combien d'années ?", "ar_tn": "و قدّاش من عام تدوم؟",
              "arabizi": "w 9adech men 3am todhom ?", "mixed": "w la durée 9adech ?"},
}

COMPARE_TEMPLATES = {
    "fr": ["Quelle est la différence entre {f1} et {f2} ?", "Pouvez-vous comparer {f1} et {f2} ?"],
    "ar_tn": ["شنوّة الفرق بين {fb1} و {fb2}؟"],
    "arabizi": ["chnowa el far9 bin {fb1} w {fb2} ?"],
    "mixed": ["j'hésite bin {fb1} w {fb2}, chnowa la différence ?"],
}
COMPARE_OPENERS = {
    "fr": "Voici ce qu'indiquent les documents officiels pour chacune des deux formations :",
    "ar_tn": "هاذا اللي تقولو الوثائق الرسمية على كل فورماسيون (بالفرنسية كيما في المصدر) :",
    "arabizi": "Hedha elli t9oulou el documents officiels 3la kol formation :",
    "mixed": "Voici ce que disent les documents officiels 3la kol formation :",
}
COMPARE_CLOSING = ("> Le choix dépend de votre profil et de votre projet professionnel ; "
                   "l'admission relève de la commission de chaque établissement.")

# Orientation : libellé du bac -> motifs recherchés LITTÉRALEMENT dans une phrase contenant « bac »
BAC_PROFILES = {
    "mathématiques": {"patterns": [r"\bmaths?\b", r"mathématiques"], "ar": "رياضيات", "lat": "math"},
    "sciences expérimentales": {"patterns": [r"\bsciences\b"], "ar": "علوم تجريبية", "lat": "sciences"},
    "informatique": {"patterns": [r"\binfo\b"], "ar": "إعلامية", "lat": "info"},
    "technique": {"patterns": [r"\btech(nique)?\b"], "ar": "تقنية", "lat": "technique"},
    "économie et gestion": {"patterns": [r"économie\s*&\s*gestion", r"éco-gestion"], "ar": "اقتصاد وتصرّف",
                            "lat": "eco w gestion"},
    "lettres": {"patterns": [r"\blettres\b"], "ar": "آداب", "lat": "lettres"},
}
ORIENT_TEMPLATES = {
    "fr": ["J'ai un bac {bac}, quelles formations puis-je suivre à l'{e} ?",
           "Avec un bac {bac}, qu'est-ce que je peux étudier à l'{e} ?"],
    "ar_tn": ["عندي باك {bac_ar}، شنوّة نجّم نقرا في {e}؟"],
    "arabizi": ["3andi bac {bac_lat}, chnowa nejjem na9ra fel {e} ?"],
    "mixed": ["j'ai un bac {bac_lat}, chnowa les formations elli nejjem na9raha fel {e} ?"],
}
ORIENT_OPENERS = {
    "fr": "Parmi les extraits officiels fournis, voici les formations dont le prérequis mentionne un bac {bac} :",
    "ar_tn": "من بين الوثائق الرسمية المتوفّرة، هاذي الفورماسيونات اللي الشروط متاعها تذكر باك {bac_ar} :",
    "arabizi": "Men el documents officiels elli 3andi, hedhom el formations elli el prérequis mte3hom yodhkor bac {bac_lat} :",
    "mixed": "Parmi les documents officiels elli 3andi, voici les formations elli el prérequis mte3hom yodhkor bac {bac_lat} :",
}
ORIENT_CLOSING = ("> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : "
                  "la commission de l'établissement statue après étude du dossier.")

OFFTOPIC_SCENARIOS = {
    "meteo": {"fr": ["Quel temps fera-t-il demain à Sfax ?"], "ar_tn": ["كيفاش باش يكون الطقس غدوة في صفاقس؟"],
              "arabizi": ["kifech bech ykoun el ta9es ghodwa fi sfax ?"], "mixed": ["la météo ghodwa fi Sfax kifech ?"]},
    "football": {"fr": ["Qui a gagné le match de foot hier soir ?"], "ar_tn": ["شكون ربح الماتش البارح؟"],
                 "arabizi": ["chkoun reb7 el match lbare7 ?"], "mixed": ["chkoun gagné le match lbare7 ?"]},
    "cuisine": {"fr": ["Donne-moi une recette de couscous."], "ar_tn": ["عطيني روسات كسكسي."],
                "arabizi": ["a3tini recette mta3 kosksi"], "mixed": ["donne-moi une recette mta3 kosksi"]},
    "devoir": {"fr": ["Peux-tu résoudre mon exercice de physique ?"], "ar_tn": ["تنجّم تحلّلي التمرين متاع الفيزياء؟"],
               "arabizi": ["tnajem t7elli l'exercice mta3 el physique ?"], "mixed": ["tnajem résoudre mon exercice de physique ?"]},
    "autre_universite": {"fr": ["Quels sont les frais de la faculté de médecine de Sfax ?"],
                         "ar_tn": ["قدّاش الفلوس في كلية الطب بصفاقس؟"],
                         "arabizi": ["9adech el flous fi kolliyet el tib b sfax ?"],
                         "mixed": ["les frais mta3 la fac de médecine de Sfax 9adech ?"]},
}
OFFTOPIC_ANSWER = ("Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre "
                   "et je ne peux pas y répondre de manière fiable.\n\nJe peux en revanche vous renseigner sur les "
                   "formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, "
                   "à partir des documents officiels.")
OFFTOPIC_OPENERS = {"ar_tn": "سامحني، السؤال هذا خارج على الاختصاص متاعي.",
                    "arabizi": "Sam7ni, el so2el hedha kharej 3la el ikhtisas mte3i.",
                    "mixed": "Désolé, had el question hors de mon périmètre."}

EXTRA_CLARIFICATIONS = {
    "c'est combien": {"fr": "Ça coûte combien ?", "ar_tn": "بقدّاش؟", "arabizi": "9adech ?", "mixed": "ça coûte 9adech ?"},
    "comment faire": {"fr": "Je veux m'inscrire, comment faire ?", "ar_tn": "نحب نسجّل، كيفاش؟",
                      "arabizi": "n7eb netsajel, kifech ?", "mixed": "je veux m'inscrire, kifech ?"},
    "quelle est la meilleure formation": {"fr": "Quelle formation est la meilleure pour moi ?",
                                          "ar_tn": "شنوّة الفورماسيون الباهية ليّا؟", "arabizi": "chnowa a7sen formation lia ?",
                                          "mixed": "chnowa la meilleure formation pour moi ?"},
    "est-ce que je peux y accéder": {"fr": "Est-ce que je serai admis ?", "ar_tn": "باش يقبلوني؟",
                                     "arabizi": "bech ya9blouni ?", "mixed": "est-ce que bech ya9blouni ?"},
}
EXTRA_NO_INFO_QUESTIONS = {
    "date-limite": {"fr": "Jusqu'à quand peut-on déposer une candidature à l'{e} ?", "ar_tn": "لوقتاش نجّم نسجّل في {e}؟",
                    "arabizi": "l wa9tech nejjem netsajel fel {e} ?", "mixed": "jusqu'à quand nejjem netsajel fel {e} ?"},
    "logement": {"fr": "Y a-t-il un internat ou une résidence étudiante à l'{e} ?", "ar_tn": "فمّا مبيت للطلبة في {e}؟",
                 "arabizi": "famma mabit lel tolba fel {e} ?", "mixed": "famma une résidence étudiante fel {e} ?"},
    "nombre-places": {"fr": "Quelle est la capacité d'accueil de l'{e} cette année ?", "ar_tn": "قدّاش من طالب ياخذو في {e}؟",
                      "arabizi": "9adech men talba ye5dhou fel {e} ?", "mixed": "la capacité d'accueil fel {e} 9adech ?"},
    "medecine": {"fr": "Avez-vous une faculté de médecine ?", "ar_tn": "عندكم كلية طب؟",
                 "arabizi": "3andkom kolliyet tib ?", "mixed": "vous avez une fac de médecine, walla le ?"},
    "pharmacie": {"fr": "Je veux devenir pharmacien, quelle formation chez vous ?", "ar_tn": "نحب نولّي صيدلي، شنوّة نقرا عندكم؟",
                  "arabizi": "n7eb nwalli pharmacien, chnowa na9ra 3andkom ?", "mixed": "je veux devenir pharmacien, chnowa na9ra 3andkom ?"},
}
EXTRA_GREETINGS = {"fr": "Salut", "ar_tn": "أهلا", "arabizi": "ahla, labes ?", "mixed": "Coucou, aslema"}

# ---------------------------------------------------------------------------
# Fautes d'orthographe fréquentes (déterministes, documentées)
# ---------------------------------------------------------------------------
TYPO_RULES = {
    "fr": [("pouvez-vous", "pouvez vous"), ("qu'est-ce qu'on", "keske on"), ("c'est", "cest"), ("combien", "conbien"),
           ("formation", "formasion"), ("conditions", "condition"), ("prérequis", "prerequis"), ("débouchés", "debouchés"),
           ("quels", "kels"), ("quelles", "quel"), ("baccalauréat", "bacalaureat"), ("scolarité", "scolarite"),
           ("ingénieur", "ingenieur"), ("métiers", "metier"), ("présenter", "presenter"), ("durée", "duree"),
           ("années", "anné"), ("frais", "frai"), ("l'", "l "), ("d'", "d ")],
    "arabizi": [("9adech", "kadech"), ("chnowa", "chnoua"), ("chnouma", "shnouma"), ("3la", "ala"), ("n7eb", "nheb"),
                ("mta3", "mtaa"), ("fel", "fil"), ("bech", "besh"), ("chourout", "chrout"), ("nejjem", "najem"),
                ("na3ref", "naaref"), ("b9adech", "bkadech"), ("el ", "l "), ("kifech", "kifesh")],
    "ar_tn": [("ّ", ""), ("شنوة", "شنوا"), ("ة", "ه"), ("أ", "ا"), ("متاع", "متع"), ("قداش", "قداه"), ("؟", "")],
}
TYPO_RULES["mixed"] = TYPO_RULES["arabizi"] + [r for r in TYPO_RULES["fr"] if r[0] not in ("l'", "d'")]


def apply_typos(text: str, lang: str) -> Optional[str]:
    """Applique les substitutions de la langue ; None si la phrase ne change pas."""
    out = text
    for src, dst in TYPO_RULES[lang]:
        out = out.replace(src, dst).replace(src.capitalize(), dst)
    out = out.rstrip(" ?.") if lang != "ar_tn" else out
    out = out[:1].lower() + out[1:] if lang in ("fr", "mixed") else out
    return out if out != text else None


# ---------------------------------------------------------------------------
@dataclass
class Example:
    id: str
    group_id: str
    stratum: str
    task: str
    intent: str
    language: str
    origin: str
    answer_source: str
    turns: List[Tuple[str, str]]                    # [(question, réponse)] ; seule la dernière réponse est supervisée
    context_doc_ids: List[str] = field(default_factory=list)
    target_doc_ids: List[str] = field(default_factory=list)
    institution: Optional[str] = None
    noise: str = "none"
    synthetic_question: bool = True
    review_status: str = "à_relire_natif"
    distractor_ok: bool = False
    given_messages: Optional[List[Dict[str, str]]] = None


@dataclass
class DocInfo:
    doc: Dict[str, Any]
    about: str
    slots: Dict[str, str]
    intents: Dict[str, Tuple[str, List[str]]]       # intent -> (clé de gabarit, phrases verbatim)


def analyze_doc(doc: Dict[str, Any]) -> Optional[DocInfo]:
    doc_id, e = doc["document_id"], doc.get("etablissement", "")
    sentences = split_sentences(doc.get("content", ""))
    if not sentences:
        return None
    intents: Dict[str, Tuple[str, List[str]]] = {}
    if doc.get("type") == "programme" and doc.get("formation"):
        f, fb = _formation_labels(doc)
        tagged = {k: [s for s in sentences if any(w in f" {s.lower()}" for w in kws)] for k, kws in _INTENT_KEYWORDS.items()}
        used = {s for v in tagged.values() for s in v}
        intents["presentation"] = ("presentation", [s for s in sentences if s not in used][:2] or sentences[:1])
        for k in ("prerequis", "frais", "debouches", "modules"):
            if tagged[k]:
                intents[k] = (k, tagged[k])
        if doc.get("duree"):
            intents["duree"] = ("duree", [f"Durée indiquée dans la fiche officielle : {doc['duree']} ans."])
        return DocInfo(doc, doc["formation"], {"f": f, "fb": fb, "e": e}, intents)
    if doc.get("type") == "frais / admission":
        return DocInfo(doc, f"les frais de scolarité de l'{e}", {"e": e}, {"frais_general": ("frais_general", sentences)})
    if doc_id in TOPIC_LABELS:
        lab = TOPIC_LABELS[doc_id]
        return DocInfo(doc, lab["t"], {"t": lab["t"], "ta": lab["ta"], "tl": lab["tl"], "e": e},
                       {lab["intent"]: ("topic", sentences)})
    return None


def history_answer(lang: str, doc: Dict[str, Any], about: str, sentences: List[str]) -> str:
    """Réponse condensée pour les tours PRÉCÉDENTS d'une conversation (non supervisés) :
    mêmes extraits verbatim et même source, sans les mentions répétées (contacts, réserves)."""
    from .dataset_builder import ANSWER_OPENERS

    lines = [ANSWER_OPENERS[lang].format(doc_id=doc["document_id"], e=doc.get("etablissement", ""), about=about), ""]
    lines += [f"- {s}" for s in sentences]
    lines += ["", f"**Source :** `[{doc['document_id']}]` — {doc.get('source_url')}"]
    return "\n".join(lines)


def doc_examples(info: DocInfo) -> List[Example]:
    doc = info.doc
    doc_id, e = doc["document_id"], doc.get("etablissement")
    gid = f"doc::{doc_id}"
    out: List[Example] = []
    answers = {(intent, lang): _render_answer(lang, doc, info.about, sents, intent)
               for intent, (_, sents) in info.intents.items() for lang in LANGUAGES}
    for intent, (tkey, _) in info.intents.items():
        for lang in LANGUAGES:
            ans = answers[(intent, lang)]
            for k, tpl in enumerate(all_templates(tkey, lang)):
                q = tpl.format(**info.slots)
                common = dict(group_id=gid, stratum="doc", task="qa_grounded", intent=intent, language=lang,
                              answer_source="verbatim_corpus", context_doc_ids=[doc_id], target_doc_ids=[doc_id],
                              institution=e, distractor_ok=True,
                              review_status="non_relu" if lang == "fr" else "à_relire_natif")
                out.append(Example(id=f"v2::{doc_id}::{intent}::{lang}::p{k}", origin="template_corpus",
                                   turns=[(q, ans)], **common))
                if k == 0:  # une variante fautive par (intent, langue), dérivée de la 1re paraphrase
                    noisy = apply_typos(q, lang)
                    if noisy:
                        out.append(Example(id=f"v2::{doc_id}::{intent}::{lang}::typo", origin="template_corpus_typo",
                                           noise="typo", turns=[(noisy, ans)], **common))
    # Multi-tours : présentation puis suivi(s) anaphorique(s)
    if "presentation" in info.intents:
        follow = [i for i in ("prerequis", "frais", "debouches", "modules", "duree") if i in info.intents]
        for lang in LANGUAGES:
            first_q = all_templates("presentation", lang)[0].format(**info.slots)
            first_a = history_answer(lang, doc, info.about, info.intents["presentation"][1])
            short = {i: history_answer(lang, doc, info.about, info.intents[i][1]) for i in follow}
            for intent in follow:
                out.append(Example(
                    id=f"v2::{doc_id}::multi::{intent}::{lang}", group_id=gid, stratum="doc", task="multi_turn",
                    intent=intent, language=lang, origin="multi_turn_corpus", answer_source="verbatim_corpus",
                    turns=[(first_q, first_a), (FOLLOW_UPS[intent][lang], answers[(intent, lang)])],
                    context_doc_ids=[doc_id], target_doc_ids=[doc_id], institution=e,
                    review_status="non_relu" if lang == "fr" else "à_relire_natif"))
            if len(follow) >= 2:
                a, b = follow[0], follow[1]
                out.append(Example(
                    id=f"v2::{doc_id}::multi3::{a}-{b}::{lang}", group_id=gid, stratum="doc", task="multi_turn",
                    intent=b, language=lang, origin="multi_turn_corpus", answer_source="verbatim_corpus",
                    turns=[(first_q, first_a), (FOLLOW_UPS[a][lang], short[a]),
                           (FOLLOW_UPS[b][lang], answers[(b, lang)])],
                    context_doc_ids=[doc_id], target_doc_ids=[doc_id], institution=e,
                    review_status="non_relu" if lang == "fr" else "à_relire_natif"))
    return out


def _compare_answer(lang: str, d1: DocInfo, d2: DocInfo, aspect: str) -> str:
    lines = [COMPARE_OPENERS[lang], ""]
    for d in (d1, d2):
        lines.append(f"**{d.about}** (`[{d.doc['document_id']}]`, {d.doc.get('etablissement')}) :")
        lines += [f"- {s}" for s in d.intents[aspect][1]]
        lines.append("")
    notes = [COMPARE_CLOSING]
    if aspect == "frais":
        notes.insert(0, f"> ⚠️ {FEE_CAVEAT}")
    notes.append(f"> ℹ️ {UNVERIFIED_NOTE}")
    lines += notes + ["", "**Sources :**"]
    lines += [f"- `[{d.doc['document_id']}]` — {d.doc.get('source_url')}" for d in (d1, d2)]
    if ANSWER_CLOSERS.get(lang):
        lines += ["", ANSWER_CLOSERS[lang]]
    return "\n".join(lines).strip()


def comparison_examples(infos: List[DocInfo], split: str, max_partners: int = 2) -> List[Example]:
    progs = sorted([i for i in infos if "f" in i.slots], key=lambda i: i.doc["document_id"])
    by_key: Dict[Tuple[str, str], List[DocInfo]] = defaultdict(list)
    for i in progs:
        by_key[(i.doc.get("etablissement"), i.doc.get("niveau"))].append(i)
    out = []
    for members in by_key.values():
        for a_idx, d1 in enumerate(members):
            for d2 in members[a_idx + 1: a_idx + 1 + max_partners]:
                aspects = [x for x in ("frais", "prerequis", "debouches", "presentation")
                           if x in d1.intents and x in d2.intents]
                aspect = aspects[0]
                pair = f"{d1.doc['document_id']}|{d2.doc['document_id']}"
                for lang in LANGUAGES:
                    for k, tpl in enumerate(COMPARE_TEMPLATES[lang]):
                        q = tpl.format(f1=d1.slots["f"], f2=d2.slots["f"], fb1=d1.slots["fb"], fb2=d2.slots["fb"])
                        out.append(Example(
                            id=f"v2::cmp::{pair}::{lang}::p{k}", group_id=f"cmp::{pair}", stratum="comparison",
                            task="comparison", intent=f"comparaison_{aspect}", language=lang,
                            origin="comparison_corpus", answer_source="verbatim_corpus",
                            turns=[(q, _compare_answer(lang, d1, d2, aspect))],
                            context_doc_ids=[d1.doc["document_id"], d2.doc["document_id"]],
                            target_doc_ids=[d1.doc["document_id"], d2.doc["document_id"]],
                            institution=d1.doc.get("etablissement"),
                            review_status="non_relu" if lang == "fr" else "à_relire_natif"))
    return out


def bac_sentences(doc: Dict[str, Any]) -> List[str]:
    return [s for s in split_sentences(doc.get("content", "")) if re.search(r"\bbac", s, re.IGNORECASE)]


def orientation_examples(bac: str, inst: str, docs: List[Dict[str, Any]], max_docs: int = 4) -> List[Example]:
    prof = BAC_PROFILES[bac]
    matches = []
    for d in sorted(docs, key=lambda d: d["document_id"]):
        if d.get("etablissement") != inst or not d.get("formation"):
            continue
        hits = [s for s in bac_sentences(d) if any(re.search(p, s, re.IGNORECASE) for p in prof["patterns"])]
        if hits:
            matches.append((d, hits[0]))
    matches = matches[:max_docs]
    if not matches:
        return []
    gid = f"ori::{bac}::{inst}"
    out = []
    for lang in LANGUAGES:
        slots = {"bac": bac, "bac_ar": prof["ar"], "bac_lat": prof["lat"], "e": inst}
        lines = [ORIENT_OPENERS[lang].format(**slots), ""]
        lines += [f"- **{d['formation']}** (`[{d['document_id']}]`) — {s}" for d, s in matches]
        lines += ["", ORIENT_CLOSING, f"> ℹ️ {UNVERIFIED_NOTE}", "", "**Sources :**"]
        lines += [f"- `[{d['document_id']}]` — {d.get('source_url')}" for d, _ in matches]
        if ANSWER_CLOSERS.get(lang):
            lines += ["", ANSWER_CLOSERS[lang]]
        answer = "\n".join(lines)
        for k, tpl in enumerate(ORIENT_TEMPLATES[lang]):
            out.append(Example(
                id=f"v2::ori::{bac}::{inst}::{lang}::p{k}", group_id=gid, stratum="orientation", task="orientation",
                intent="orientation_bac", language=lang, origin="orientation_corpus", answer_source="verbatim_corpus",
                turns=[(tpl.format(**slots), answer)], context_doc_ids=[d["document_id"] for d, _ in matches],
                target_doc_ids=[d["document_id"] for d, _ in matches], institution=inst,
                review_status="non_relu" if lang == "fr" else "à_relire_natif"))
    return out


def rules_examples(backend: Dict[str, Any], corpus_text: str) -> Tuple[List[Example], List[str]]:
    out: List[Example] = []
    warnings: List[str] = []
    low = corpus_text.lower()
    for sc in NO_INFO_SCENARIOS:
        if any(k in low for k in sc["keywords"]):
            warnings.append(f"Scénario '{sc['id']}' ignoré : mot-clé présent dans le corpus.")
            continue
        variants = [sc["q"], EXTRA_NO_INFO_QUESTIONS.get(sc["id"], {})]
        for inst in sc["institutions"]:
            for lang in LANGUAGES:
                for k, qs in enumerate(variants):
                    if lang not in qs:
                        continue
                    out.append(Example(
                        id=f"v2::noinfo::{sc['id']}::{inst}::{lang}::p{k}", group_id=f"noinfo::{sc['id']}",
                        stratum="no_info", task="no_info", intent=sc["kind"], language=lang, origin="backend_rules",
                        answer_source="backend_rules", turns=[(qs[lang].format(e=inst or ""),
                                                               _no_info_answer(sc["kind"], lang, backend, inst))],
                        institution=inst, review_status="non_relu" if lang == "fr" else "à_relire_natif"))
    prefix = backend["clarification_prefix"]
    for pattern, clarif in backend["ambiguous_patterns"]:
        for k, variants in enumerate([CLARIFICATION_VARIANTS.get(pattern, {}), EXTRA_CLARIFICATIONS.get(pattern, {})]):
            for lang, q in variants.items():
                ans = f"{prefix}{clarif}" if lang == "fr" else f"{CLARIFICATION_OPENERS[lang]} {clarif}"
                out.append(Example(
                    id=f"v2::clarif::{normalize_for_key(pattern).replace(' ', '-')}::{lang}::p{k}",
                    group_id=f"clarif::{normalize_for_key(pattern)}", stratum="clarification", task="clarification",
                    intent="ambiguous", language=lang, origin="backend_rules", answer_source="backend_rules",
                    turns=[(q, ans)], review_status="non_relu" if lang == "fr" else "à_relire_natif"))
    for topic, qs in OFFTOPIC_SCENARIOS.items():
        for lang, questions in qs.items():
            ans = OFFTOPIC_ANSWER if lang == "fr" else f"{OFFTOPIC_OPENERS[lang]}\n\n{OFFTOPIC_ANSWER}"
            for k, q in enumerate(questions):
                out.append(Example(
                    id=f"v2::offtopic::{topic}::{lang}::p{k}", group_id=f"offtopic::{topic}", stratum="off_topic",
                    task="off_topic", intent="hors_sujet", language=lang, origin="offtopic_policy",
                    answer_source="authored_policy", turns=[(q, ans)],
                    review_status="non_relu" if lang == "fr" else "à_relire_natif"))
    from .dataset_builder import GREETING_QUERIES
    for k, greet in enumerate([GREETING_QUERIES, EXTRA_GREETINGS]):
        for lang, q in greet.items():
            out.append(Example(
                id=f"v2::greeting::{lang}::p{k}", group_id="greeting", stratum="greeting", task="greeting",
                intent="greeting", language=lang, origin="backend_rules", answer_source="backend_rules",
                turns=[(q, backend["greeting_reply"])], review_status="non_relu" if lang == "fr" else "à_relire_natif"))
    return out, warnings


# ---------------------------------------------------------------------------
# Répartition 80/10/10 par groupes (glouton pondéré par la taille des groupes)
# ---------------------------------------------------------------------------
def greedy_group_split(group_sizes: Dict[str, int], seed: Any, ratios=TARGET_RATIOS,
                       min_eval_groups: int = 3) -> Dict[str, str]:
    groups = sorted(group_sizes)
    random.Random(f"{seed}").shuffle(groups)
    if len(groups) < min_eval_groups:
        return {g: "train" for g in groups}
    total = sum(group_sizes.values())
    target = {s: r * total for s, r in ratios.items()}
    filled = {s: 0 for s in ratios}
    assign: Dict[str, str] = {}
    # garantir au moins un groupe en validation et en test
    for s, g in zip(("test", "validation"), groups[:2]):
        assign[g] = s
        filled[s] += group_sizes[g]
    for g in groups[2:]:
        s = max(ratios, key=lambda k: (target[k] - filled[k]) / max(target[k], 1))
        assign[g] = s
        filled[s] += group_sizes[g]
    return assign


def render(ex: Example, split: str, split_docs: List[Dict[str, Any]], docs_by_id: Dict[str, Dict[str, Any]],
           seed: int, version: str = DATASET_VERSION) -> Dict[str, Any]:
    rng = random.Random(_stable_int(seed, ex.id))
    if ex.given_messages is not None:
        messages = ex.given_messages
        ctx_ids: List[str] = []
    else:
        ctx_docs = [docs_by_id[i] for i in ex.context_doc_ids]
        if ex.distractor_ok:
            pool = [d for d in split_docs if d["document_id"] not in ex.context_doc_ids]
            if pool and rng.random() < 0.5:
                ctx_docs.append(rng.choice(pool))
                rng.shuffle(ctx_docs)
        elif ex.stratum == "no_info" and split_docs:
            pool = [d for d in split_docs if not ex.institution or d.get("etablissement") == ex.institution] or split_docs
            ctx_docs = [rng.choice(pool)]
        ctx_ids = [d["document_id"] for d in ctx_docs]
        messages = [{"role": "system", "content": build_system_message(format_context_lines(ctx_docs))}]
        for q, a in ex.turns:
            messages += [{"role": "user", "content": q}, {"role": "assistant", "content": a}]
    refs = [{"document_id": i, "source_url": docs_by_id[i].get("source_url"),
             "statut_verification": docs_by_id[i].get("statut_verification")} for i in ex.target_doc_ids if i in docs_by_id]
    out = {
        "id": ex.id, "dataset_version": version, "split": split, "group_id": ex.group_id, "stratum": ex.stratum,
        "task": ex.task, "intent": ex.intent, "language": ex.language, "origin": ex.origin,
        "answer_source": ex.answer_source, "synthetic_question": ex.synthetic_question, "noise": ex.noise,
        "review_status": ex.review_status, "n_user_turns": sum(1 for m in messages if m["role"] == "user"),
        "institution": ex.institution, "target_doc_ids": ex.target_doc_ids, "context_doc_ids": ctx_ids,
        "source_refs": refs, "messages": messages,
    }
    corrections = getattr(ex, "corrections", None)  # v2.1+ uniquement (v2 reste octet pour octet identique)
    if corrections is not None:
        out["corrections_applied"] = corrections
    return out


@dataclass
class BuildV2:
    splits: Dict[str, List[Dict[str, Any]]]
    quality: Dict[str, Any]
    analysis: Dict[str, Any]


def _user_questions(ex: Dict[str, Any]) -> List[str]:
    return [normalize_for_key(m["content"]) for m in ex["messages"] if m["role"] == "user"]


def check_leakage_v2(splits: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    groups = {k: {e["group_id"] for e in v} for k, v in splits.items()}
    # Clé = toutes les questions utilisateur de la conversation (une question de suivi générique
    # comme « w les frais ? » n'est pas une fuite si l'historique diffère).
    final_q = {k: {" || ".join(_user_questions(e)) for e in v} for k, v in splits.items()}
    targets = {k: {d for e in v for d in e["target_doc_ids"]} for k, v in splits.items()}
    ctx = {k: {d for e in v for d in e["context_doc_ids"]} for k, v in splits.items()}
    res = {"group_overlap": [], "question_overlap": [], "eval_doc_in_train_context": []}
    for a, b in (("train", "validation"), ("train", "test"), ("validation", "test")):
        res["group_overlap"] += sorted(groups[a] & groups[b])
        res["question_overlap"] += [f"{a}/{b}: {q}" for q in sorted(final_q[a] & final_q[b])]
    res["eval_doc_in_train_context"] = sorted((targets["validation"] | targets["test"] | ctx["validation"] | ctx["test"])
                                              & ctx["train"])
    return res


def build_dataset_v2(corpus: List[Dict[str, Any]], backend: Dict[str, Any], *, sa32_queries: Sequence[str] = (),
                     user_files=(), seed: int = 42, version: str = DATASET_VERSION,
                     transform: Optional[Callable[[Example, Dict[str, Dict[str, Any]]], Example]] = None,
                     extra_builder: Optional[Callable[..., Tuple[List[Tuple[Example, str]], List[str]]]] = None,
                     sa32_similarity_threshold: Optional[float] = None) -> BuildV2:
    """`transform` (v2.1+) corrige le texte rédigé APRÈS l'affectation aux splits : les groupes, les splits et
    les tirages de distracteurs restent identiques à v2 ; seuls des énoncés rédigés changent."""
    for inst, contact in OFFICIAL_CONTACTS.items():
        if contact.split(" / ")[0] not in backend["system_prompt_template"]:
            raise ValueError(f"Contact {inst} absent du prompt backend.")
    docs_by_id = {d["document_id"]: d for d in corpus}
    infos = [i for i in (analyze_doc(d) for d in corpus) if i]
    unhandled = sorted(set(docs_by_id) - {i.doc["document_id"] for i in infos})

    # 1. Documents -> split (pondéré par le nombre d'exemples générés)
    per_doc = {i.doc["document_id"]: doc_examples(i) for i in infos}
    doc_split = greedy_group_split({f"doc::{k}": len(v) for k, v in per_doc.items()}, f"{seed}:doc")
    split_of_doc = {k[5:]: s for k, s in doc_split.items()}
    split_docs = {s: [d for d in corpus if split_of_doc.get(d["document_id"]) == s] for s in SPLITS}

    examples: List[Tuple[Example, str]] = []
    for doc_id, exs in per_doc.items():
        examples += [(e, split_of_doc[doc_id]) for e in exs]
    # 2. Comparaisons : uniquement entre documents du même split
    for s in SPLITS:
        examples += [(e, s) for e in comparison_examples([i for i in infos if split_of_doc[i.doc["document_id"]] == s], s)]
    # 3. Orientation : un profil (bac, établissement) = un groupe affecté à un seul split
    #    On réserve un profil au test et un à la validation PARMI ceux qui ont des documents
    #    correspondants dans ce split ; les autres vont en train.
    ori_groups = [(bac, inst) for bac in BAC_PROFILES for inst in ("IIT", "ISB")]
    random.Random(f"{seed}:ori").shuffle(ori_groups)
    candidates = {g: {s: orientation_examples(g[0], g[1], split_docs[s]) for s in SPLITS} for g in ori_groups}
    reserved_ori: Dict[Tuple[str, str], str] = {}
    for s in ("test", "validation"):
        g = next((g for g in ori_groups if g not in reserved_ori and candidates[g][s]), None)
        if g:
            reserved_ori[g] = s
    for g in ori_groups:
        s = reserved_ori.get(g, "train")
        examples += [(e, s) for e in candidates[g][s]]
    # 4. Règles backend, hors sujet, salutations : un split par scénario, stratifié par strate
    rule_exs, warnings = rules_examples(backend, " ".join(d.get("content", "") for d in corpus))
    by_stratum: Dict[str, Dict[str, int]] = defaultdict(Counter)
    for e in rule_exs:
        by_stratum[e.stratum][e.group_id] += 1
    rule_split = {}
    for stratum, sizes in by_stratum.items():
        rule_split.update(greedy_group_split(dict(sizes), f"{seed}:{stratum}",
                                             min_eval_groups=99 if stratum == "greeting" else 3))
    examples += [(e, rule_split[e.group_id]) for e in rule_exs]
    # 5. Données réelles éventuelles
    for s in load_user_examples(user_files)[0]:
        ue = Example(id=s.id, group_id=s.group_id, stratum="user", task=s.task, intent=s.intent, language=s.language,
                     origin="user_provided", answer_source="user", turns=[], synthetic_question=False,
                     review_status="réel", given_messages=s.given_messages)
        examples.append((ue, greedy_group_split({s.group_id: 1}, s.group_id, min_eval_groups=99)[s.group_id]))
    # 6. (v2.2+) exemples supplémentaires rattachés aux groupes/splits EXISTANTS (aucune fuite)
    if extra_builder is not None:
        group_split = {e.group_id: sp for e, sp in examples}
        extra, extra_warn = extra_builder(infos=infos, split_of_doc=split_of_doc, split_docs=split_docs,
                                          docs_by_id=docs_by_id, backend=backend, group_split=group_split)
        examples += extra
        warnings += extra_warn

    # Réservation SA-32 : aucune question utilisateur identique
    reserved = {normalize_for_key(q) for q in sa32_queries}
    if transform is not None:
        examples = [(transform(e, docs_by_id), s) for e, s in examples]
    excluded_sa32 = [e.id for e, _ in examples if any(normalize_for_key(q) in reserved for q, _ in e.turns)]
    if sa32_similarity_threshold is not None:  # (v2.2+) exclut aussi les paraphrases proches des questions SA-32
        from .audit_v2 import _jaccard, _shingles

        sa_sh = [_shingles(q) for q in sa32_queries]
        excluded_sa32 += [e.id for e, _ in examples if e.id not in set(excluded_sa32) and any(
            _jaccard(_shingles(q), sh) >= sa32_similarity_threshold for q, _ in e.turns for sh in sa_sh)]
    examples = [(e, s) for e, s in examples if e.id not in set(excluded_sa32)]

    rendered = [render(e, s, split_docs[s], docs_by_id, seed, version) for e, s in examples]
    too_long = [r["id"] for r in rendered if sum(len(m["content"]) for m in r["messages"]) > MAX_EXAMPLE_CHARS]
    rendered = [r for r in rendered if r["id"] not in set(too_long)]
    clean, quality = deduplicate_and_check(rendered)
    splits = {s: [r for r in clean if r["split"] == s] for s in SPLITS}
    leakage = check_leakage_v2(splits)
    if any(leakage.values()):
        raise AssertionError(f"Fuite détectée : {leakage}")
    quality.update(excluded_sa32_overlap=excluded_sa32, dropped_too_long=too_long, warnings=warnings,
                   leakage=leakage, unhandled_documents=unhandled)
    analysis = {"coverage": coverage_gaps(infos, corpus), "split_of_doc": split_of_doc}
    return BuildV2(splits=splits, quality=quality, analysis=analysis)


def coverage_gaps(infos: List[DocInfo], corpus: List[Dict[str, Any]]) -> Dict[str, Any]:
    expected = ("presentation", "prerequis", "frais", "debouches", "modules")
    missing = {}
    for i in infos:
        if "f" in i.slots:
            gaps = [x for x in expected if x not in i.intents]
            if gaps:
                missing[i.doc["document_id"]] = gaps
    counts = Counter(x for v in missing.values() for x in v)
    return {"programme_docs": sum(1 for i in infos if "f" in i.slots), "missing_by_doc": missing,
            "missing_counts": dict(counts),
            "unverified_docs": sum(1 for d in corpus if str(d.get("statut_verification", "")).startswith("non"))}


# ---------------------------------------------------------------------------
# Jeu d'évaluation SA-32 indépendant
# ---------------------------------------------------------------------------
UNANSWERABLE_HINTS = {
    "date limite": "Aucune date limite dans le corpus (règle backend : ne jamais en inventer).",
    "documents": "Aucun document du corpus ne liste les pièces du dossier (la liste du moteur de règles n'est pas sourcée).",
    "pièces": "Aucun document du corpus ne liste les pièces du dossier.",
    "justificatifs": "Aucun document du corpus ne liste les justificatifs.",
    "cette formation": "Formation non précisée : clarification attendue.",
    "c'est combien": "Formation non précisée : clarification attendue.",
    "y accéder": "Formation et diplôme non précisés : clarification attendue.",
    "meilleure formation": "Question subjective : demander le profil.",
    "comment faire": "Formation visée non précisée : clarification attendue.",
    "mon diplôme actuel": "Diplôme et formation non précisés : clarification attendue.",
}


def build_sa32_eval(questions: Sequence[Dict[str, Any]], corpus, keywords, production_template: Optional[str] = None):
    from .evaluation import retrieve_like_backend

    out = []
    for q in questions:
        docs = retrieve_like_backend(q["query"], corpus, keywords)
        ql = q["query"].lower()
        hints = [v for k, v in UNANSWERABLE_HINTS.items() if k in ql]
        answerability = ("sans_reponse_verifiable" if any("Aucun" in h for h in hints) else
                         "clarification_attendue" if hints else
                         "partielle_via_rag" if docs else "aucun_document_recupere")
        out.append({
            "id": q["id"], "dataset_version": DATASET_VERSION, "split": "evaluation_sa32", "group_id": q.get("group_id"),
            "task": q.get("category"), "intent": q.get("category"), "language": q.get("language", "fr"),
            "origin": "sa32_official_eval", "expected_behavior": q.get("expected_behavior"),
            "evaluation_criteria": q.get("evaluation_criteria"), "answerability": answerability, "notes": hints,
            "target_doc_ids": [], "context_doc_ids": [d["document_id"] for d in docs],
            "messages": [{"role": "system", "content": build_system_message(format_context_lines(docs, max_chars=300),
                                                                            production_template)},
                         {"role": "user", "content": q["query"]}],
        })
    return out
