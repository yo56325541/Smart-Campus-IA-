"""Dataset v2.2 : v2.1 + corrections de couverture, sans aucune information universitaire inventée.

Ajouts (tous rattachés aux groupes/splits existants → aucune fuite) :
1. **Absence ciblée** (`task="absence_in_doc"`) : « la fiche de CETTE formation ne précise pas X » pour chaque
   (fiche, intention) où l'information est absente de TOUT le corpus — vérifié, pas seulement dans la fiche.
   Cas exclus car l'information existe ailleurs : frais des 4 parcours de licence informatique IIT (document
   général des frais), prérequis de ces parcours (fiche générale de la licence), matières du cycle préparatoire,
   durée de l'architecture (« Cursus de 6 ans »).
2. **Réponses inter-documents** (`origin="crossdoc_corpus"`) pour ces cas : la fiche est muette mais un autre
   document officiel répond ; la réponse cite les deux, extrait verbatim.
3. **Pièces du dossier** : scénario « information absente » (aucun document du corpus ne les liste).
4. Clarifications et hors-sujet supplémentaires (réponses du moteur de règles / politique, sans fait universitaire).
5. Contractions françaises (« de le » → « du », « à le » → « au »…) et toutes les corrections v2.1.
6. Exclusion des paraphrases proches des 19 questions SA-32 (similarité ≥ 0,6), en plus des identiques.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from .dataset_builder import (ANSWER_CLOSERS, CLARIFICATION_OPENERS, FEE_CAVEAT, ADMISSION_CAVEAT, NO_INFO_OPENERS,
                              OFFICIAL_CONTACTS, UNVERIFIED_NOTE, _stable_int)
from .dataset_v2 import OFFTOPIC_ANSWER, OFFTOPIC_OPENERS, Example, all_templates
from .dataset_v21 import Correction, correct_example
from .text_utils import LANGUAGES, normalize_for_key, split_sentences

DATASET_VERSION_V22 = "v2.2"
SA32_SIMILARITY_THRESHOLD = 0.6

# ---------------------------------------------------------------------------
# 1-2. Absences ciblées et réponses inter-documents
# ---------------------------------------------------------------------------
ABSENCE_LABELS = {
    "frais": {"fr": "les frais de scolarité", "ar": "معلومات على الفلوس (frais)", "lat": "ma3loumet 3al flous (frais)"},
    "prerequis": {"fr": "les conditions d'accès (prérequis)", "ar": "الشروط باش تدخل (prérequis)", "lat": "el chourout (prérequis)"},
    "modules": {"fr": "la liste des modules", "ar": "قائمة المواد (modules)", "lat": "la liste mta3 el modules"},
    "duree": {"fr": "la durée de la formation", "ar": "المدّة متاع القراية (durée)", "lat": "el modda (durée)"},
    "debouches": {"fr": "les débouchés", "ar": "الخدمة اللي بعدها (débouchés)", "lat": "el débouchés"},
}
ABSENCE_OPENERS = {
    "ar_tn": "الفيشة الرسمية `[{doc_id}]` ({e}) على **{about}** ما فيهاش {label_ar}.",
    "arabizi": "El fiche officielle `[{doc_id}]` ({e}) 3la **{about}** ma fihech {label_lat}.",
    "mixed": "El fiche officielle `[{doc_id}]` ({e}) 3la **{about}** ma fihech {label_fr}.",
}
CROSS_OPENERS = {
    "fr": "La fiche `[{doc_id}]` sur **{about}** ne précise pas {label_fr}, mais le document officiel `[{src_id}]` ({e}) indique :",
    "ar_tn": "الفيشة `[{doc_id}]` على **{about}** ما فيهاش {label_ar}، أما الوثيقة الرسمية `[{src_id}]` ({e}) تقول (بالفرنسية كيما في المصدر) :",
    "arabizi": "El fiche `[{doc_id}]` 3la **{about}** ma fihech {label_lat}, ama el document officiel `[{src_id}]` ({e}) y9oul :",
    "mixed": "El fiche `[{doc_id}]` 3la **{about}** ma fihech {label_fr}, ama le document officiel `[{src_id}]` ({e}) y9oul :",
}
# (fiche, intention) -> (document source, fragment identifiant la phrase verbatim)
CROSS_DOC = {
    ("licence-reseaux-cybersecurite-iit", "frais"): ("frais-et-conditions-generales-iit", "Licences informatique"),
    ("licence-systemes-embarques-iot-iit", "frais"): ("frais-et-conditions-generales-iit", "Licences informatique"),
    ("licence-big-data-iit", "frais"): ("frais-et-conditions-generales-iit", "Licences informatique"),
    ("licence-genie-logiciel-iit", "frais"): ("frais-et-conditions-generales-iit", "Licences informatique"),
    ("licence-reseaux-cybersecurite-iit", "prerequis"): ("licence-informatique-presentation-generale-iit", "Prérequis"),
    ("licence-systemes-embarques-iot-iit", "prerequis"): ("licence-informatique-presentation-generale-iit", "Prérequis"),
    ("licence-big-data-iit", "prerequis"): ("licence-informatique-presentation-generale-iit", "Prérequis"),
    ("licence-genie-logiciel-iit", "prerequis"): ("licence-informatique-presentation-generale-iit", "Prérequis"),
}
# Intention « absente » au sens des mots-clés mais présente sous une autre forme dans la MÊME fiche
SAME_DOC_ALTERNATIVES = {"modules": r"\b(matières|programme des cours|enseignements)\b", "duree": r"\b\d+\s*ans\b"}
# Absences non générées par prudence (vide : un refus ciblé « cette fiche ne précise pas X » reste vrai même si
# une autre fiche liée contient l'information ; l'exemple ne cite que la fiche consultée)
ABSENCE_SKIP: Dict[Tuple[str, str], str] = {}
# Au-delà, l'exemple inter-documents dépasse 1 024 tokens (contexte = fiche + long document général) :
# on se replie sur le refus ciblé de la fiche consultée.
CROSSDOC_MAX_CONTEXT_CHARS = 1100
ROTATING_INTENTS = {"modules", "duree"}  # 2 langues par fiche (rotation) pour ne pas sur-représenter le refus


def _absence_answer(lang: str, doc: Dict[str, Any], about: str, intent: str, intro: List[str]) -> str:
    e = doc.get("etablissement", "")
    lab = ABSENCE_LABELS[intent]
    body = [f"La fiche officielle `[{doc['document_id']}]` ({e}) sur **{about}** ne précise pas {lab['fr']} : "
            "je ne peux donc pas vous donner cette information sans risque d'erreur."]
    if intent == "modules" and intro:
        body += ["", "Voici ce que la fiche indique sur la formation :"] + [f"- {s}" for s in intro]
    body += ["", f"> ℹ️ {UNVERIFIED_NOTE}", "", f"Pour obtenir cette information, contactez : {OFFICIAL_CONTACTS[e]}",
             "", f"**Source consultée :** `[{doc['document_id']}]` — {doc.get('source_url')}"]
    text = "\n".join(body)
    if lang != "fr":
        opener = ABSENCE_OPENERS[lang].format(doc_id=doc["document_id"], e=e, about=about, label_ar=lab["ar"],
                                              label_lat=lab["lat"], label_fr=lab["fr"])
        text = f"{opener}\n\n{text}"
        if ANSWER_CLOSERS.get(lang):
            text += f"\n\n{ANSWER_CLOSERS[lang]}"
    return text


def _cross_answer(lang: str, doc: Dict[str, Any], src: Dict[str, Any], about: str, intent: str, sentence: str) -> str:
    lab = ABSENCE_LABELS[intent]
    lines = [CROSS_OPENERS[lang].format(doc_id=doc["document_id"], src_id=src["document_id"], e=src.get("etablissement"),
                                        about=about, label_fr=lab["fr"], label_ar=lab["ar"], label_lat=lab["lat"]),
             "", f"- {sentence}", ""]
    if intent == "frais":
        lines.append(f"> ⚠️ {FEE_CAVEAT}")
    if intent == "prerequis":
        lines.append(f"> {ADMISSION_CAVEAT}")
    # Réponse volontairement compacte (contexte = 2 documents, dont le long document général des frais) :
    # pas de ligne de contact (déjà dans le prompt système) ni de formule de clôture.
    lines += [f"> ℹ️ {UNVERIFIED_NOTE}", "", "**Sources :**",
              f"- `[{doc['document_id']}]` — {doc.get('source_url')}", f"- `[{src['document_id']}]` — {src.get('source_url')}"]
    return "\n".join(lines)


def _pick(templates: List[str], *key) -> str:
    return templates[_stable_int(*key) % len(templates)]


def absence_and_crossdoc(infos, split_of_doc, docs_by_id) -> Tuple[List[Tuple[Example, str]], List[str], Dict[str, Any]]:
    from .readiness import programme_doc_gaps

    corpus = list(docs_by_id.values())
    gaps = programme_doc_gaps(corpus)
    info_by_id = {i.doc["document_id"]: i for i in infos}
    out: List[Tuple[Example, str]] = []
    warnings: List[str] = []
    log: Dict[str, Any] = {"absence": {}, "crossdoc": {}, "same_doc_alternative": {}, "skipped": {}}
    for intent, doc_ids in sorted(gaps.items()):
        for k, doc_id in enumerate(sorted(doc_ids)):
            info = info_by_id.get(doc_id)
            if info is None:
                continue
            doc, split = info.doc, split_of_doc[doc_id]
            sentences = split_sentences(doc.get("content", ""))
            gid = f"doc::{doc_id}"
            common = dict(group_id=gid, stratum="doc", language="", institution=doc.get("etablissement"))
            # (a) l'information existe sous une autre forme dans la même fiche -> réponse ancrée normale
            alt = SAME_DOC_ALTERNATIVES.get(intent)
            alt_sents = [s for s in sentences if alt and re.search(alt, s, re.IGNORECASE)]
            if alt_sents:
                log["same_doc_alternative"].setdefault(intent, []).append(doc_id)
                from .dataset_builder import _render_answer
                for lang in LANGUAGES:
                    q = _pick(all_templates(intent, lang), doc_id, intent, lang, "v22").format(**info.slots)
                    out.append((Example(id=f"v22::{doc_id}::{intent}::{lang}::sameDoc", task="qa_grounded", intent=intent,
                                        origin="template_corpus", answer_source="verbatim_corpus",
                                        turns=[(q, _render_answer(lang, doc, info.about, alt_sents, intent))],
                                        context_doc_ids=[doc_id], target_doc_ids=[doc_id], distractor_ok=True,
                                        review_status="non_relu" if lang == "fr" else "à_relire_natif",
                                        **{**common, "language": lang}), split))
                continue
            # (b) un autre document répond -> réponse inter-documents (même split obligatoire)
            too_long = (doc_id, intent) in CROSS_DOC and \
                len(doc.get("content", "")) + len(docs_by_id[CROSS_DOC[(doc_id, intent)][0]].get("content", "")) > CROSSDOC_MAX_CONTEXT_CHARS
            if too_long:
                log["skipped"][f"{doc_id}:{intent}"] = "inter-documents trop long pour 1 024 tokens → refus ciblé de la fiche"
            if (doc_id, intent) in CROSS_DOC and not too_long:
                src_id, marker = CROSS_DOC[(doc_id, intent)]
                src = docs_by_id[src_id]
                if split_of_doc.get(src_id) != split:
                    warnings.append(f"inter-documents ignoré ({doc_id}, {intent}) : {src_id} est dans un autre split")
                    log["skipped"][f"{doc_id}:{intent}"] = "source dans un autre split"
                    continue
                sent = next(s for s in split_sentences(src["content"]) if marker in s)
                log["crossdoc"].setdefault(intent, []).append(doc_id)
                for lang in LANGUAGES:
                    q = _pick(all_templates(intent, lang), doc_id, intent, lang, "v22").format(**info.slots)
                    out.append((Example(id=f"v22::{doc_id}::{intent}::{lang}::crossdoc", task="qa_grounded", intent=intent,
                                        origin="crossdoc_corpus", answer_source="verbatim_corpus",
                                        turns=[(q, _cross_answer(lang, doc, src, info.about, intent, sent))],
                                        context_doc_ids=[doc_id, src_id], target_doc_ids=[doc_id, src_id],
                                        review_status="non_relu" if lang == "fr" else "à_relire_natif",
                                        **{**common, "language": lang}), split))
                continue
            if (doc_id, intent) in ABSENCE_SKIP:
                log["skipped"][f"{doc_id}:{intent}"] = ABSENCE_SKIP[(doc_id, intent)]
                continue
            # (c) absence réelle dans tout le corpus -> refus ciblé
            langs = LANGUAGES if intent not in ROTATING_INTENTS else tuple(LANGUAGES[(k + j) % 4] for j in (0, 2))
            log["absence"].setdefault(intent, []).append(doc_id)
            intro = info.intents.get("presentation", ("", []))[1]
            for lang in langs:
                q = _pick(all_templates(intent, lang), doc_id, intent, lang, "v22").format(**info.slots)
                out.append((Example(id=f"v22::{doc_id}::{intent}::{lang}::absent", task="absence_in_doc",
                                    intent=f"{intent}_absent", origin="absence_corpus", answer_source="corpus_absence",
                                    turns=[(q, _absence_answer(lang, doc, info.about, intent, intro))],
                                    # pas de distracteur : il pourrait contenir l'information (ex. document général
                                    # des frais) et contredire la réponse « la fiche ne précise pas »
                                    context_doc_ids=[doc_id], target_doc_ids=[doc_id], distractor_ok=False,
                                    review_status="non_relu" if lang == "fr" else "à_relire_natif",
                                    **{**common, "language": lang}), split))
    return out, warnings, log


# ---------------------------------------------------------------------------
# 3. Pièces du dossier (aucune source) — formulations éloignées des questions SA-32
# ---------------------------------------------------------------------------
DOSSIER_QUESTIONS = [
    {"fr": "Le dossier d'inscription à l'{e} doit contenir quoi exactement ?",
     "ar_tn": "شنوّة لازم نحطّ في الدوسي متاع التسجيل في {e}؟",
     "arabizi": "chnowa lezem n7ott fel dossier mta3 el inscription fel {e} ?",
     "mixed": "le dossier d'inscription fel {e}, chnowa lezem n7ott fih ?"},
    {"fr": "Faut-il une copie du bac ou des photos pour s'inscrire à l'{e} ?",
     "ar_tn": "يلزم نسخة من الباك ولا تصاور باش نسجّل في {e}؟",
     "arabizi": "lezem copie mta3 el bac wela tsawer bech netsajel fel {e} ?",
     "mixed": "est-ce que lezem copie du bac wela des photos bech netsajel fel {e} ?"},
]
DOSSIER_ANSWER = ("La liste des pièces à fournir pour le dossier n'est pas précisée dans les documents officiels "
                  "disponibles : je ne peux pas vous la donner sans risque d'erreur.\n\n"
                  "Merci de contacter directement le secrétariat officiel :\n"
                  + "\n".join(f"• **{k}** : {v}" for k, v in OFFICIAL_CONTACTS.items()))

EXTRA_CLARIFICATIONS_V22 = {
    "c'est combien": {"fr": "Et le prix ?", "ar_tn": "قدّاش الحق؟", "arabizi": "9adech el 7a9 ?", "mixed": "le prix 9adech ?"},
    "comment faire": {"fr": "Je fais comment pour m'inscrire ?", "ar_tn": "كيفاش نسجّل؟", "arabizi": "kifech netsajel ?",
                      "mixed": "comment netsajel, svp ?"},
    "quelle est la meilleure formation": {"fr": "Tu me conseilles quoi comme formation ?", "ar_tn": "شنوّة تنصحني نقرا؟",
                                          "arabizi": "chnowa tnasa7ni na9ra ?", "mixed": "tu me conseilles quoi, chnowa na9ra ?"},
    "est-ce que je peux y accéder": {"fr": "Je peux m'inscrire avec mon diplôme ?", "ar_tn": "بالشهادة متاعي نجّم نسجّل؟",
                                     "arabizi": "bel chahada mte3i nejjem netsajel ?", "mixed": "avec mon diplôme, nejjem netsajel ?"},
}
EXTRA_OFFTOPIC_V22 = {
    "traduction": {"fr": "Traduis-moi ce paragraphe en anglais.", "ar_tn": "ترجملي الفقرة هاذي للأنقليزية.",
                   "arabizi": "tarjemli el paragraphe hedha bel anglais", "mixed": "traduis-moi el paragraphe hedha en anglais"},
    "voyage": {"fr": "Quel hôtel me conseilles-tu à Djerba ?", "ar_tn": "شنوّة أحسن أوتيل في جربة؟",
               "arabizi": "chnowa a7sen hotel fi jerba ?", "mixed": "quel hôtel tnasa7ni fi Djerba ?"},
    "informatique_perso": {"fr": "Mon ordinateur est très lent, que faire ?", "ar_tn": "البي سي متاعي ثقيل برشا، شنوّة نعمل؟",
                           "arabizi": "el pc mte3i th9il barcha, chnowa na3mel ?", "mixed": "mon PC th9il barcha, chnowa na3mel ?"},
}


def extra_builder_v22(*, infos, split_of_doc, split_docs, docs_by_id, backend, group_split):
    out, warnings, log = absence_and_crossdoc(infos, split_of_doc, docs_by_id)
    rv = lambda lang: "non_relu" if lang == "fr" else "à_relire_natif"  # noqa: E731
    # Pièces du dossier : un groupe à part, en entraînement (l'évaluation passe par les 4 questions SA-32)
    for inst in ("IIT", "ISB"):
        for k, qs in enumerate(DOSSIER_QUESTIONS):
            for lang in LANGUAGES:
                ans = DOSSIER_ANSWER if lang == "fr" else f"{NO_INFO_OPENERS['no_info'][lang]}\n\n{DOSSIER_ANSWER}"
                out.append((Example(id=f"v22::noinfo::pieces-dossier::{inst}::{lang}::p{k}", group_id="noinfo::pieces-dossier",
                                    stratum="no_info", task="no_info", intent="no_info", language=lang,
                                    origin="absence_corpus", answer_source="backend_rules",
                                    turns=[(qs[lang].format(e=inst), ans)], institution=inst, review_status=rv(lang)), "train"))
    # Clarifications supplémentaires : même groupe (donc même split) que le motif backend correspondant
    prefix = backend["clarification_prefix"]
    for pattern, clarif in backend["ambiguous_patterns"]:
        variants = EXTRA_CLARIFICATIONS_V22.get(pattern, {})
        gid = f"clarif::{normalize_for_key(pattern)}"  # même identifiant de groupe que dataset_v2.rules_examples
        for lang, q in variants.items():
            ans = f"{prefix}{clarif}" if lang == "fr" else f"{CLARIFICATION_OPENERS[lang]} {clarif}"
            out.append((Example(id=f"v22::clarif::{gid.split('::')[1].replace(' ', '-')}::{lang}::p2", group_id=gid,
                                stratum="clarification", task="clarification", intent="ambiguous", language=lang,
                                origin="backend_rules", answer_source="backend_rules", turns=[(q, ans)],
                                review_status=rv(lang)), group_split.get(gid, "train")))
    # Hors sujet supplémentaires : nouveaux groupes, en entraînement
    for topic, qs in EXTRA_OFFTOPIC_V22.items():
        for lang, q in qs.items():
            ans = OFFTOPIC_ANSWER if lang == "fr" else f"{OFFTOPIC_OPENERS[lang]}\n\n{OFFTOPIC_ANSWER}"
            out.append((Example(id=f"v22::offtopic::{topic}::{lang}::p0", group_id=f"offtopic::{topic}", stratum="off_topic",
                                task="off_topic", intent="hors_sujet", language=lang, origin="offtopic_policy",
                                answer_source="authored_policy", turns=[(q, ans)], review_status=rv(lang)), "train"))
    extra_builder_v22.last_log = log
    return out, warnings


# ---------------------------------------------------------------------------
# 5. Corrections de texte : v2.1 + contractions françaises
# ---------------------------------------------------------------------------
V22_CORRECTIONS = [
    Correction("C27-DU", "FR-CONTRACTION", "question", ("fr", "mixed"), r"\b([Dd])e le\b", r"\1u", None, "« de le » → « du »"),
    Correction("C28-AU", "FR-CONTRACTION", "question", ("fr", "mixed"), r"\b([Àà]) le\b", lambda m: "Au" if m.group(1) == "À" else "au",
               None, "« à le » → « au »"),
    Correction("C29-DES", "FR-CONTRACTION", "question", ("fr", "mixed"), r"\b([Dd])e les\b", r"\1es", None, "« de les » → « des »"),
    Correction("C30-AUX", "FR-CONTRACTION", "question", ("fr", "mixed"), r"\b([Àà]) les\b",
               lambda m: "Aux" if m.group(1) == "À" else "aux", None, "« à les » → « aux »"),
]


def correct_example_v22(ex, docs_by_id):
    new = correct_example(ex, docs_by_id)  # toutes les corrections v2.1
    applied = list(new.corrections)
    turns = []
    for q, a in new.turns:
        for c in V22_CORRECTIONS:
            if ex.language in c.languages:
                q2 = re.sub(c.pattern, c.replacement, q)
                if q2 != q:
                    applied.append(c.id)
                    q = q2
        turns.append((q, a))
    new.turns = turns
    new.corrections = sorted(set(applied))
    return new
