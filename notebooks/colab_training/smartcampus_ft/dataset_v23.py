"""Dataset v2.3 : v2.2 + clarifications et hors-sujet supplémentaires (constat du benchmark du 2026-11-28).

Constat : le modèle fine-tuné sur v2.2 ne demande une précision que dans 23 % des questions ambiguës (il répond
souvent par le gabarit « information absente ») et refuse 62 % des questions hors sujet. Le train v2.2 ne contient
que 2 motifs ambigus (21 exemples) et 6 sujets hors périmètre.

Règles (identiques à v2.2) :
- **Aucune information universitaire créée** : les réponses ajoutées sont des demandes de précision (aucun fait) ou
  la réponse de politique hors sujet existante.
- **Validation et test v2.2 inchangés** : tous les ajouts sont de NOUVEAUX groupes, affectés à l'entraînement ; les
  motifs ambigus déjà présents en validation/test (« c'est combien », « comment faire ») ne sont pas paraphrasés.
- Questions en derja / arabizi / mixte rédigées ici : `review_status = à_relire_natif`.
"""
from __future__ import annotations

from typing import Dict

from .dataset_builder import CLARIFICATION_OPENERS
from .dataset_v2 import OFFTOPIC_ANSWER, OFFTOPIC_OPENERS, Example
from .dataset_v22 import extra_builder_v22
from .text_utils import normalize_for_key

DATASET_VERSION_V23 = "v2.3"

# Variantes supplémentaires des deux motifs backend dont le groupe est déjà en entraînement.
EXTRA_CLARIFICATIONS_V23: Dict[str, list] = {
    "est-ce que je peux y accéder": [
        {"fr": "Mon profil est-il accepté ?", "ar_tn": "البروفيل متاعي يتقبل؟",
         "arabizi": "el profil mte3i yet9bel ?", "mixed": "mon profil yet9bel walla le ?"},
        {"fr": "J'ai des chances d'être pris ?", "ar_tn": "عندي شانس يقبلوني؟",
         "arabizi": "3andi chance ya9blouni ?", "mixed": "3andi des chances bech ya9blouni ?"},
    ],
    "quelle est la meilleure formation": [
        {"fr": "Qu'est-ce que je devrais étudier ?", "ar_tn": "شنوّة لازمني نقرا؟",
         "arabizi": "chnowa lezemni na9ra ?", "mixed": "qu'est-ce que lezemni na9ra ?"},
        {"fr": "Aide-moi à choisir ma filière.", "ar_tn": "عاوني نختار الشعبة متاعي.",
         "arabizi": "3aweni nekhtar el cho3ba mte3i", "mixed": "aide-moi nekhtar ma filière"},
    ],
}

# Nouveaux motifs ambigus (nouveaux groupes, entraînement) : la réponse demande la formation visée, sans aucun fait.
NEW_AMBIGUOUS_V23: Dict[str, dict] = {
    "duree": {
        "clarif": "La durée dépend de la formation choisie. Quelle formation de l'IIT ou de l'ISB vous intéresse ?",
        "questions": [
            {"fr": "Ça dure combien d'années ?", "ar_tn": "قدّاش من عام تدوم القراية؟",
             "arabizi": "9adech men 3am tdoum el 9raya ?", "mixed": "ça dure 9adech men 3am ?"},
            {"fr": "Les études durent combien de temps ?", "ar_tn": "القراية قدّاش تاخو وقت؟",
             "arabizi": "el 9raya 9adech te5ou wa9t ?", "mixed": "les études 9adech te5ou wa9t ?"},
        ]},
    "debouches": {
        "clarif": "Les débouchés dépendent de la filière. Quelle formation de l'IIT ou de l'ISB souhaitez-vous découvrir ?",
        "questions": [
            {"fr": "Quels sont les débouchés ?", "ar_tn": "شنوّة الخدمة اللي نجّم نلقاها بعد؟",
             "arabizi": "chnowa el 5edma elli nejjem nal9aha ba3d ?", "mixed": "les débouchés chnowa ?"},
            {"fr": "Ça mène à quel métier ?", "ar_tn": "توصّل لأنا خدمة؟",
             "arabizi": "twassel l ena 5edma ?", "mixed": "ça mène l ena métier ?"},
        ]},
    "programme": {
        "clarif": "Le programme dépend de la formation. Quelle filière de l'IIT ou de l'ISB vous intéresse ?",
        "questions": [
            {"fr": "Quelles sont les matières étudiées ?", "ar_tn": "شنوّة المواد اللي نقراوها؟",
             "arabizi": "chnowa el mawed elli na9rawha ?", "mixed": "les matières elli na9rawha chnowa ?"},
            {"fr": "On étudie quoi exactement ?", "ar_tn": "شنوّة نقراو بالضبط؟",
             "arabizi": "chnowa na9raw bel dhabt ?", "mixed": "on étudie chnowa exactement ?"},
        ]},
    "concours": {
        "clarif": ("Les modalités d'accès varient selon la formation. Quelle formation de l'IIT ou de l'ISB visez-vous, "
                   "et avec quel diplôme (Baccalauréat, Licence, etc.) ?"),
        "questions": [
            {"fr": "Il y a un concours d'entrée ?", "ar_tn": "فمّا كونكور باش ندخل؟",
             "arabizi": "famma concours bech nodkhol ?", "mixed": "famma un concours d'entrée ?"},
            {"fr": "Il faut passer un test ?", "ar_tn": "لازم نعدّي تاست؟",
             "arabizi": "lezem n3addi test ?", "mixed": "lezem passer un test ?"},
        ]},
    "infos": {
        "clarif": ("Avec plaisir. Sur quel sujet souhaitez-vous des informations (une formation précise, les conditions "
                   "d'admission, les bourses ou les frais indicatifs), et pour quel établissement : IIT ou ISB ?"),
        "questions": [
            {"fr": "Je veux des informations.", "ar_tn": "نحب معلومات.",
             "arabizi": "n7eb ma3loumet", "mixed": "je veux des ma3loumet"},
            {"fr": "Vous pouvez m'aider ?", "ar_tn": "تنجّم تعاوني؟",
             "arabizi": "tnajem t3aweni ?", "mixed": "vous pouvez t3aweni ?"},
        ]},
}

# Nouveaux sujets hors périmètre (nouveaux groupes, entraînement) : réponse de politique existante.
EXTRA_OFFTOPIC_V23: Dict[str, list] = {
    "politique": [
        {"fr": "Que penses-tu du gouvernement actuel ?", "ar_tn": "شنوّة رايك في الحكومة؟",
         "arabizi": "chnowa rayek fel 7kouma ?", "mixed": "chnowa ton avis 3al gouvernement ?"},
        {"fr": "Pour qui faut-il voter ?", "ar_tn": "على شكون لازم نصوّت؟",
         "arabizi": "3la chkoun lezem nsawet ?", "mixed": "lezem nvoti 3la chkoun ?"},
    ],
    "sante": [
        {"fr": "J'ai mal à la tête, quel médicament prendre ?", "ar_tn": "راسي يوجع فيّ، شنوّة الدوا اللي نشرب؟",
         "arabizi": "rasi youja3 fia, chnowa el dwa elli nochreb ?", "mixed": "j'ai mal à la tête, chnowa el dwa ?"},
        {"fr": "Comment perdre du poids rapidement ?", "ar_tn": "كيفاش نضعف بالزربة؟",
         "arabizi": "kifech nedh3af bel zerba ?", "mixed": "comment nedh3af rapidement ?"},
    ],
    "crypto": [
        {"fr": "Est-ce que je dois acheter du bitcoin ?", "ar_tn": "نشري بيتكوين ولا لا؟",
         "arabizi": "nechri bitcoin walla le ?", "mixed": "j'achète du bitcoin walla le ?"},
        {"fr": "Quelle action va monter en bourse ?", "ar_tn": "أنا سهم باش يطلع في البورصة؟",
         "arabizi": "ena action bech titla3 fel bourse ?", "mixed": "ena action bech titla3 en bourse ?"},
    ],
    "programmation": [
        {"fr": "Écris-moi un programme Python qui trie une liste.", "ar_tn": "اكتبلي برنامج بايثون يرتّب ليستة.",
         "arabizi": "ektebli programme python yrateb liste", "mixed": "écris-moi un programme python yrateb liste"},
        {"fr": "Corrige le bug de mon code JavaScript.", "ar_tn": "صلّحلي البوغ في الكود متاعي.",
         "arabizi": "sala7li el bug fel code mte3i", "mixed": "corrige el bug fel code JavaScript mte3i"},
    ],
    "divertissement": [
        {"fr": "Raconte-moi une blague.", "ar_tn": "احكيلي نكتة.",
         "arabizi": "a7kili nokta", "mixed": "raconte-moi une nokta"},
        {"fr": "Quel film me conseilles-tu ce soir ?", "ar_tn": "شنوّة الفيلم اللي تنصحني بيه الليلة؟",
         "arabizi": "chnowa el film elli tnasa7ni bih ellila ?", "mixed": "quel film tnasa7ni bih ellila ?"},
    ],
    "emploi_externe": [
        {"fr": "Peux-tu me trouver un travail à Tunis ?", "ar_tn": "تنجّم تلقالي خدمة في تونس؟",
         "arabizi": "tnajem tal9ali 5edma fi tounes ?", "mixed": "tnajem tal9ali un travail fi Tunis ?"},
        {"fr": "Rédige ma lettre de démission.", "ar_tn": "اكتبلي جواب الاستقالة متاعي.",
         "arabizi": "ektebli lettre de démission mte3i", "mixed": "rédige el lettre de démission mte3i"},
    ],
}


def _rv(lang: str) -> str:
    return "non_relu" if lang == "fr" else "à_relire_natif"


def _clarif_answer(prefix: str, clarif: str, lang: str) -> str:
    return f"{prefix}{clarif}" if lang == "fr" else f"{CLARIFICATION_OPENERS[lang]} {clarif}"


def v23_additions(backend, group_split):
    """Exemples ajoutés par v2.3, chacun avec son split. Les groupes existants gardent leur split v2.2 ; aucun
    ajout dans un groupe de validation ou de test (vérifié)."""
    out = []
    prefix = backend["clarification_prefix"]
    patterns = dict(backend["ambiguous_patterns"])
    for pattern, variants_list in EXTRA_CLARIFICATIONS_V23.items():
        gid = f"clarif::{normalize_for_key(pattern)}"
        split = group_split.get(gid, "train")
        if split != "train":
            raise AssertionError(f"Groupe {gid} hors entraînement ({split}) : ajout refusé pour préserver l'évaluation.")
        for k, variants in enumerate(variants_list, start=3):
            for lang, q in variants.items():
                out.append((Example(id=f"v23::clarif::{gid.split('::')[1].replace(' ', '-')}::{lang}::p{k}", group_id=gid,
                                    stratum="clarification", task="clarification", intent="ambiguous", language=lang,
                                    origin="backend_rules", answer_source="backend_rules",
                                    turns=[(q, _clarif_answer(prefix, patterns[pattern], lang))],
                                    review_status=_rv(lang)), "train"))
    for name, spec in NEW_AMBIGUOUS_V23.items():
        gid = f"clarif::v23-{name}"
        for k, variants in enumerate(spec["questions"]):
            for lang, q in variants.items():
                out.append((Example(id=f"v23::clarif::{name}::{lang}::p{k}", group_id=gid, stratum="clarification",
                                    task="clarification", intent="ambiguous", language=lang, origin="clarification_policy",
                                    answer_source="authored_policy",
                                    turns=[(q, _clarif_answer(prefix, spec["clarif"], lang))],
                                    review_status=_rv(lang)), "train"))
    for topic, variants_list in EXTRA_OFFTOPIC_V23.items():
        for k, variants in enumerate(variants_list):
            for lang, q in variants.items():
                ans = OFFTOPIC_ANSWER if lang == "fr" else f"{OFFTOPIC_OPENERS[lang]}\n\n{OFFTOPIC_ANSWER}"
                out.append((Example(id=f"v23::offtopic::{topic}::{lang}::p{k}", group_id=f"offtopic::v23-{topic}",
                                    stratum="off_topic", task="off_topic", intent="hors_sujet", language=lang,
                                    origin="offtopic_policy", answer_source="authored_policy", turns=[(q, ans)],
                                    review_status=_rv(lang)), "train"))
    return out


def extra_builder_v23(*, infos, split_of_doc, split_docs, docs_by_id, backend, group_split):
    out, warnings = extra_builder_v22(infos=infos, split_of_doc=split_of_doc, split_docs=split_docs,
                                      docs_by_id=docs_by_id, backend=backend, group_split=group_split)
    extra_builder_v23.last_log = extra_builder_v22.last_log
    return out + v23_additions(backend, group_split), warnings
