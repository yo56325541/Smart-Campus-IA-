"""Deux modes du chatbot SmartCampus AI.

- Mode visiteur (aucun compte candidat sur la conversation) : réponse normale (RAG + modèle), puis courte invitation à
  créer un compte. Aucune question sur le parcours académique n'est posée : les questions de profil que le modèle
  ajouterait lui-même (« quelle est ta moyenne ? ») sont retirées de la réponse.
- Mode étudiant (candidat connecté, conversation rattachée à son compte) : entretien d'orientation progressif, une
  question à la fois, réponses enregistrées dans le profil académique (AcademicProfile), puis 2 à 3 licences
  recommandées avec justification et informations des fiches publiées (corpus RAG), jamais inventées.

Les réponses de l'entretien sont analysées de façon déterministe (FR, Arabizi, arabe tunisien), sans appel au modèle.
Une vraie question posée pendant l'entretien est traitée normalement par le modèle, puis la question en attente est
rappelée.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import llm_nlu as nlu
from .models import AcademicProfile, Conversation, Message, MessageRole, Program, User

logger = logging.getLogger(__name__)

ORIENTATION_MODEL_LABEL = "smartcampus-orientation"

# ---------------------------------------------------------------------------
# Blocs ajoutés aux réponses (retirés de la mémoire donnée au modèle)
# ---------------------------------------------------------------------------
APPENDIX_SEPARATOR = "\n\n---\n"
_APPENDIX_RE = re.compile(r"\n*---\n(?:💡|↩️).*\Z", re.S)

SIGNUP_PROMPTS = {
    "fr": "💡 *Envie d'une orientation personnalisée ? Crée ton compte gratuitement : je te poserai quelques "
          "questions sur ton parcours et je te recommanderai les licences qui te correspondent.*",
    "arabizi": "💡 *T7eb orientation personnalisée ? A3mel compte gratuit : nseelek chwaya as2ila 3la parcours "
               "mte3ek w n9tare7lek les licences elli ynasbouk.*",
    "ar_tn": "💡 *تحب توجيه شخصي؟ اعمل حساب مجاني: نسألك شوية أسئلة على مسارك ونقترحلك الإجازات اللي تناسبك.*",
}


def strip_appendix(text: str) -> str:
    """Retire l'invitation visiteur ou le rappel d'orientation ajoutés en fin de réponse."""
    return _APPENDIX_RE.sub("", text or "").rstrip()


# ---------------------------------------------------------------------------
# Mode visiteur
# ---------------------------------------------------------------------------
_PROFILE_TOPIC = re.compile(r"\bbac\b|baccalaur|moyenne|m3adel|\bsection\b|معدل|باك|شعب", re.I)
_SECOND_PERSON = re.compile(
    r"\b(ton|ta|tes|votre|vos|tu|vous|mte3ek|mta3ek|3andek|chnou\w*|quel\w*|9adech|kadech)\b|متاعك|عندك|شنو|قداش",
    re.I)


def remove_profile_questions(text: str) -> str:
    """Retire les phrases interrogatives qui demandent au visiteur son bac, sa section ou sa moyenne."""
    out_lines = []
    for line in (text or "").split("\n"):
        if "?" not in line and "؟" not in line:
            out_lines.append(line)
            continue
        parts = re.split(r"(?<=[?؟.!])\s+", line)
        kept = [p for p in parts if not (("?" in p or "؟" in p) and _PROFILE_TOPIC.search(nlu.normalize(p))
                                          and _SECOND_PERSON.search(nlu.normalize(p)))]
        if kept:
            out_lines.append(" ".join(kept))
        elif line.strip():
            continue
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out_lines)).strip()


def visitor_reply(text: str, user_text: str) -> str:
    """Réponse visiteur : sans question de profil, suivie d'une courte invitation à créer un compte."""
    body = remove_profile_questions(text) or text.strip()
    lang = nlu.detect_language(user_text)
    return body + APPENDIX_SEPARATOR + SIGNUP_PROMPTS.get(lang, SIGNUP_PROMPTS["fr"])


# ---------------------------------------------------------------------------
# Entretien d'orientation : questions
# ---------------------------------------------------------------------------
STEPS = ("bac_type", "bac_section", "bac_year", "bac_average", "previous_studies", "favorite_subjects",
         "career_goals")

QUESTIONS: Dict[str, Dict[str, str]] = {
    "bac_type": {
        "fr": "As-tu déjà obtenu ton bac, ou le passes-tu cette année ? (bac tunisien ou étranger)",
        "arabizi": "3andek el bac walla bech t3addih el 3am hedha ? (bac tounsi walla men barra)",
        "ar_tn": "عندك الباك ولا باش تعدّيه العام هذا؟ (باك تونسي ولا من برّا)",
    },
    "bac_section": {
        "fr": "Quelle est ta section (spécialité) au bac ? Par exemple : Mathématiques, Sciences expérimentales, "
              "Sciences techniques, Informatique, Économie et gestion, Lettres.",
        "arabizi": "Chnoua section mte3ek fil bac ? (Math, Sciences exp, Technique, Info, Éco-gestion, Lettres...)",
        "ar_tn": "شنوّة الشعبة متاعك في الباك؟ (رياضيات، علوم تجريبية، تقنية، إعلامية، اقتصاد وتصرف، آداب...)",
    },
    "bac_year": {
        "fr": "En quelle année as-tu obtenu ton bac ?",
        "arabizi": "Fi ama 3am khdit el bac ?",
        "ar_tn": "في أنا عام خذيت الباك؟",
    },
    "bac_average": {
        "fr": "Quelle est ta moyenne au bac (sur 20) ?",
        "arabizi": "9adech el moyenne mte3ek fil bac (3la 20) ?",
        "ar_tn": "قدّاش المعدّل متاعك في الباك (على 20)؟",
    },
    "bac_average_ongoing": {
        "fr": "Quelle est ta moyenne générale cette année (sur 20, même approximative) ?",
        "arabizi": "9adech el moyenne mte3ek el 3am hedha (3la 20, ta9riban) ?",
        "ar_tn": "قدّاش معدّلك العام هذا (على 20، تقريبًا)؟",
    },
    "previous_studies": {
        "fr": "As-tu déjà fait des études après le bac ? Si oui, lesquelles (diplôme, établissement) ? "
              "Sinon, réponds simplement « non ».",
        "arabizi": "9rit 7aja ba3d el bac ? Ken ey, chnoua (diplôme, établissement) ? Ken lé, 9olli « non ».",
        "ar_tn": "قريت حاجة بعد الباك؟ كان إيه، شنوّة (الشهادة والمؤسسة)؟ كان لا، قلّي «لا».",
    },
    "favorite_subjects": {
        "fr": "Quelles sont tes matières préférées ? (ex. maths, informatique, physique, économie, langues, droit…)",
        "arabizi": "Chnouma el matières elli t7ebhom akther ? (math, info, physique, éco, langues, droit...)",
        "ar_tn": "شنوّة المواد اللي تحبّها أكثر؟ (رياضيات، إعلامية، فيزياء، اقتصاد، لغات، قانون...)",
    },
    "career_goals": {
        "fr": "Dernière question : quel métier ou quel domaine aimerais-tu exercer plus tard ?",
        "arabizi": "Akher sou2el : chnoua el métier walla el domaine elli t7eb tekhdem fih ba3d ?",
        "ar_tn": "آخر سؤال: شنوّة الخدمة ولا المجال اللي تحب تخدم فيه من بعد؟",
    },
}

INTRO = {
    "fr": "Bienvenue{name} 👋 Je vais t'aider à choisir ta licence. Je te pose quelques questions courtes sur ton "
          "parcours, une à la fois. Tu peux aussi me poser une question sur les formations à tout moment.",
    "arabizi": "Mar7ba bik{name} 👋 Bech n3awnek tekhtar el licence mte3ek. Nseelek chwaya as2ila 9sar 3la "
               "parcours mte3ek, wa7da wa7da. Tnajjem zeda tseelni 3la les formations wa9t ma t7eb.",
    "ar_tn": "مرحبا بيك{name} 👋 باش نعاونك تختار الإجازة متاعك. نسألك شوية أسئلة قصار على مسارك، وحدة وحدة. "
             "تنجم زادة تسألني على التكوينات وقت ما تحب.",
}
RESUME = {"fr": "Reprenons ton orientation 🙂", "arabizi": "Nkamlou el orientation mte3ek 🙂",
          "ar_tn": "نكمّلو التوجيه متاعك 🙂"}
ACK = {"fr": "Merci, c'est noté ✅", "arabizi": "Mer9i, sajjaltha ✅", "ar_tn": "يعيشك، سجّلتها ✅"}
REMINDER = {
    "fr": "↩️ Pour continuer ton orientation : {q}",
    "arabizi": "↩️ Bech nkamlou el orientation : {q}",
    "ar_tn": "↩️ باش نكمّلو التوجيه: {q}",
}
REASK = {
    "bac_type": {
        "fr": "Je n'ai pas bien compris. Réponds par exemple « oui, bac tunisien » ou « je le passe cette année ».",
        "arabizi": "Ma fhemtekch mli7. Jaweb mathalan « ey, bac tounsi » walla « bech n3addih el 3am hedha ».",
        "ar_tn": "ما فهمتكش مليح. جاوب مثلا «إيه، باك تونسي» ولا «باش نعدّيه العام هذا».",
    },
    "bac_section": {
        "fr": "Je n'ai pas reconnu la section. Indique-la simplement (ex. « Mathématiques » ou « Éco-gestion »), "
              "ou réponds « je ne sais pas ».",
        "arabizi": "Ma 3raftech el section. Ktebha (mathalan « Math » walla « Éco-gestion »), walla « ma na3rafch ».",
        "ar_tn": "ما عرفتش الشعبة. اكتبها (مثلا «رياضيات» ولا «اقتصاد وتصرف»)، ولا «ما نعرفش».",
    },
    "bac_year": {
        "fr": "Je n'ai pas compris l'année. Écris-la en chiffres, par exemple 2025 (ou « je ne sais pas »).",
        "arabizi": "Ma fhemtech el 3am. Ktebou b les chiffres, mathalan 2025 (walla « ma na3rafch »).",
        "ar_tn": "ما فهمتش العام. اكتبو بالأرقام، مثلا 2025 (ولا «ما نعرفش»).",
    },
    "bac_average": {
        "fr": "Je n'ai pas compris ta moyenne. Écris un nombre sur 20, par exemple 13,5 (ou « je ne sais pas »).",
        "arabizi": "Ma fhemtech el moyenne. Ekteb noumrou 3la 20, mathalan 13,5 (walla « ma na3rafch »).",
        "ar_tn": "ما فهمتش المعدّل. اكتب رقم على 20، مثلا 13,5 (ولا «ما نعرفش»).",
    },
}
_GENERIC_REASK = {
    "fr": "Peux-tu préciser en quelques mots ?",
    "arabizi": "Tnajjem tfasserli b chwaya klem ?",
    "ar_tn": "تنجم تفسّرلي بشوية كلام؟",
}
INCOMPLETE_FOR_RECO = {
    "fr": "Pour te recommander des licences adaptées, il me reste {n} question(s) à te poser.",
    "arabizi": "Bech nrecommandilek licences ynasbouk, mazelli {n} sou2el.",
    "ar_tn": "باش نقترحلك إجازات تناسبك، مازالّي {n} سؤال.",
}

# ---------------------------------------------------------------------------
# Analyse des réponses (texte normalisé par nlu.normalize)
# ---------------------------------------------------------------------------
_SKIP = re.compile(r"je (ne )?sais pas|sais pas|aucune idee|pas d'idee|ma na3rafch|man3rafch|ma3reftech|"
                   r"ma na3rech|na3rafch|\bpasser\b|\bskip\b|\bsuivant\b|ما نعرفش|مانعرفش|ما نعرف ش")
_QUESTION_WORDS = re.compile(
    r"\b(quel|quelle|quels|quelles|combien|comment|pourquoi|est ce que|est-ce|ou se|chnou|chnoua|chneya|chniya|"
    r"chnouma|9adech|kadech|kifech|kifeh|kifach|win|wa9tech|chkoun|3lech|alech|what|how|which|where)\b"
    r"|علاش|شنو|شنية|قداش|كيفاش|وين|وقتاش")
_GREETING = re.compile(r"^(slm|salam|salut|bonjour|bonsoir|hello|hi|ahla|aslema|cc|coucou|marhba|السلام|عسلامة|"
                       r"اهلا|مرحبا)\b")
_RECO_REQUEST = re.compile(r"recommand|recommend|conseill|ynes?bni|ynas?bni|tnasbni|yesl[ae]7li|tansa7ni|"
                           r"quelle licence|quelle formation (choisir|pour moi)|يناسبني|تنصحني|انصحني|توجيه")

SECTIONS: Sequence[Tuple[str, re.Pattern]] = (
    ("Sciences expérimentales", re.compile(r"sc(iences?)?\.? ?exp|experimental|علوم تجريبي|تجريبية")),
    ("Sciences de l'informatique", re.compile(r"\binfo\b|informatique|sciences? de l'?info|اعلامية|إعلامية")),
    ("Sciences techniques", re.compile(r"\btech\b|techniques?|technique|تقنية|تقني")),
    ("Économie et gestion", re.compile(r"\beco\b|economie|eco[- ]?gestion|gestion|اقتصاد|تصرف")),
    ("Mathématiques", re.compile(r"\bmaths?\b|mathematique|riadh?iyat|رياضيات")),
    ("Lettres", re.compile(r"lettres?|adab|ادب|آداب|اداب")),
    ("Sport", re.compile(r"\bsport\b|رياضة")),
    # « bac science(s) » tout court : section Sciences expérimentales
    ("Sciences expérimentales", re.compile(r"\bsciences?\b|علوم")),
)
_SECTION_CONTEXT = re.compile(r"\bbac\b|baccalaur|section|bachelier|شعبة|باك")
_BAC_ONGOING = re.compile(r"cette annee|cet ?annee|had l3am|el 3am hedha|l3am hedha|hedhi l3am|this year|terminale|"
                          r"en cours|pas encore|mazel|mazelt|bech n3addih|bech n3adih|n3addih|nepasse|je le passe|"
                          r"je passe|العام هذا|مازلت|باش نعد")
_BAC_DONE = re.compile(r"^(oui|ouais|ey|eyh|eh|ih|na3m|yes|yep)\b|obtenu|\bj'?ai\b|3andi|ndit|khdit|bachelier|"
                       r"عندي|خذيت|ايه|نعم")
_BAC_FOREIGN = re.compile(r"etranger|francais|international|men barra|bara|ibac|\bib\b|من برا|أجنبي|اجنبي")
_BAC_TUNISIAN = re.compile(r"tunisien|tounsi|tunisie|تونسي")
_NO = re.compile(r"^(non|nn|no|la|le|lé|walou|aucun|aucune|rien|jamais|juste le bac|seulement le bac|lala)\b|"
                 r"^لا\b|ما قريتش|لا لا")
_AVG_CONTEXT = re.compile(r"moyenne|moy\b|m3adel|معدل|/ ?20|sur 20")
_NUMBER = re.compile(r"(?<![\d.,])(\d{1,2}(?:[.,]\d{1,2})?)(?![\d.,]*\d{3})")
_YEAR = re.compile(r"(?<!\d)(19[7-9]\d|20\d\d)(?!\d)")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _bac_session_year(now: Optional[datetime] = None) -> int:
    """Session du bac « de cette année » : juin de l'année scolaire en cours."""
    now = now or _now()
    return now.year + (1 if now.month >= 9 else 0)


def parse_section(norm: str) -> Optional[str]:
    for label, pat in SECTIONS:
        if pat.search(norm):
            return label
    return None


def bac_section_in(norm: str) -> Optional[str]:
    """Section citée juste après « bac » (« ena bac science w n7eb math » → Sciences expérimentales, pas Maths)."""
    m = re.search(r"(?:\bbac\w*|باك\w*|بكالوريا)\s+((?:\S+\s*){1,3})", norm)
    if m:
        found = parse_section(m.group(1))
        if found:
            return found
    return parse_section(norm) if _SECTION_CONTEXT.search(norm) else None


def parse_average(norm: str) -> Optional[Decimal]:
    cleaned = _YEAR.sub(" ", norm)
    for m in _NUMBER.finditer(cleaned):
        try:
            value = Decimal(m.group(1).replace(",", "."))
        except InvalidOperation:
            continue
        if Decimal("0") < value <= Decimal("20"):
            return value.quantize(Decimal("0.01"))
    return None


def parse_year(norm: str, ongoing: bool = False) -> Optional[int]:
    now = _now()
    m = _YEAR.search(norm)
    if m and 1970 <= int(m.group(1)) <= now.year + 1:
        return int(m.group(1))
    if re.search(r"annee derniere|l'?an dernier|l3am elli fet|l3am lfet|el 3am elli fet|العام اللي فات", norm):
        return now.year - 1
    if _BAC_ONGOING.search(norm):
        return _bac_session_year(now) if ongoing else now.year
    return None


def parse_bac_type(norm: str) -> Optional[str]:
    ongoing = bool(_BAC_ONGOING.search(norm))
    done = bool(_BAC_DONE.search(norm)) and not ongoing
    origin = "étranger" if _BAC_FOREIGN.search(norm) else ("tunisien" if _BAC_TUNISIAN.search(norm) else "")
    if not (ongoing or done or origin):
        if _NO.search(norm):
            ongoing = True
        else:
            return None
    status = "en cours (cette année)" if ongoing else "obtenu"
    return f"Bac {origin} — {status}".replace("Bac  —", "Bac —")


def is_question(text: str) -> bool:
    norm = nlu.normalize(text)
    return "?" in text or "؟" in text or bool(_QUESTION_WORDS.search(norm))


def is_greeting(text: str) -> bool:
    norm = nlu.normalize(text)
    return bool(_GREETING.search(norm)) and len(norm.split()) <= 4


def topical(text: str, strict: bool = False) -> bool:
    """Le message parle d'une formation ou exprime un projet (et n'est pas qu'une réponse à l'entretien).
    strict : seulement un projet explicite (parcours terminé + formation visée, cycle ingénieur souhaité) ou une
    question sur une formation — « n7eb informatique » reste une réponse sur les matières préférées."""
    from .services_llm import nlu_index
    a = nlu.analyze(text, nlu_index(), [])
    norm = nlu.normalize(text)
    explicit = bool(a.wanted and a.completed) or bool(nlu._DESIRE.search(norm) and nlu._ENGINEERING_GENERIC.search(norm))
    if strict:
        return explicit or bool(a.anchors and a.intents)
    return explicit or bool(a.wanted or a.completed or (a.anchors and (a.intents or nlu._DESIRE.search(norm))))


def post_bac_studies(text: str) -> bool:
    """Études après le bac citées (prépa, licence, cycle ingénieur, master terminés ou en cours)."""
    from .rag_pipeline import _CURRENT
    from .services_llm import nlu_index
    norm = nlu.normalize(text)
    if not (nlu._COMPLETED.search(norm) or _CURRENT.search(norm)):
        return False
    return any(not d.startswith(("frais-", "bourses-", "procedure-", "criteres-", "admission-"))
               for d in nlu_index().find_anchors(norm))


def wants_recommendations(text: str) -> bool:
    return bool(_RECO_REQUEST.search(nlu.normalize(text)))


# ---------------------------------------------------------------------------
# Profil et état de l'entretien
# ---------------------------------------------------------------------------
def _state(prof: AcademicProfile) -> Dict[str, Any]:
    st = dict(prof.orientation_state or {})
    st.setdefault("answers", {})
    return st


def _save_state(prof: AcademicProfile, st: Dict[str, Any]) -> None:
    prof.orientation_state = {**st, "answers": dict(st.get("answers", {}))}  # nouvel objet : modification détectée
    prof.updated_at = _now()


def get_profile(db: Session, user: User, lock: bool = False) -> AcademicProfile:
    stmt = select(AcademicProfile).where(AcademicProfile.user_id == user.id)
    if lock and db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    prof = db.scalar(stmt)
    if prof is None:
        # Deux requêtes simultanées (ouverture de la page juste après l'inscription) peuvent créer le profil
        # en même temps : la perdante relit celui de l'autre au lieu d'échouer (contrainte d'unicité user_id).
        try:
            with db.begin_nested():
                prof = AcademicProfile(user_id=user.id, orientation_state={"answers": {}})
                db.add(prof)
                db.flush()
        except IntegrityError:
            prof = db.scalar(stmt)
    return prof


def is_answered(prof: AcademicProfile, st: Dict[str, Any], step: str) -> bool:
    if step in st.get("answers", {}):
        return True
    return {
        "bac_type": bool((prof.bac_type or "").strip()),
        "bac_section": bool((prof.bac_section or "").strip()),
        "bac_year": prof.bac_year is not None,
        "bac_average": prof.bac_average is not None,
        "previous_studies": bool((prof.highest_diploma or "").strip()),
        "favorite_subjects": bool((prof.favorite_subjects or "").strip()),
        "career_goals": bool((prof.career_goals or "").strip()),
    }[step]


def pending_steps(prof: AcademicProfile, st: Optional[Dict[str, Any]] = None) -> List[str]:
    st = st if st is not None else _state(prof)
    return [s for s in STEPS if not is_answered(prof, st, s)]


def _bac_ongoing(prof: AcademicProfile) -> bool:
    return "en cours" in (prof.bac_type or "")


def question_text(step: str, lang: str, prof: Optional[AcademicProfile] = None) -> str:
    key = "bac_average_ongoing" if step == "bac_average" and prof is not None and _bac_ongoing(prof) else step
    return QUESTIONS[key].get(lang, QUESTIONS[key]["fr"])


def _record(prof: AcademicProfile, st: Dict[str, Any], step: str, value: Any, raw: str) -> None:
    """Enregistre une réponse dans le profil (colonne correspondante) et dans l'état (réponse brute)."""
    if step == "bac_type" and value:
        prof.bac_type = str(value)[:100]
    elif step == "bac_section" and value:
        prof.bac_section = str(value)[:100]
    elif step == "bac_year" and value:
        prof.bac_year = int(value)
    elif step == "bac_average" and value is not None:
        prof.bac_average = value
    elif step == "previous_studies" and value:
        prof.highest_diploma = str(value)[:150]
    elif step == "favorite_subjects" and value:
        prof.favorite_subjects = str(value)[:2000]
    elif step == "career_goals" and value:
        prof.career_goals = str(value)[:2000]
    st["answers"][step] = raw[:500]


def _extract(text: str, step: str, prof: AcademicProfile, st: Dict[str, Any]) -> List[str]:
    """Analyse la réponse à la question `step` et, au passage, les informations sûres données en plus
    (« bac math 2024 avec 14,5 »). Retourne les étapes renseignées."""
    norm = nlu.normalize(text)
    raw = text.strip()
    filled: List[str] = []
    skip = bool(_SKIP.search(norm))

    def take(s: str, value: Any) -> None:
        if not is_answered(prof, st, s):
            _record(prof, st, s, value, raw)
            filled.append(s)

    # Une question (« quels sont les frais de la licence informatique ? ») n'est jamais une réponse
    if is_question(text):
        return filled

    # 1. Réponse à la question posée
    if step == "bac_type":
        value = parse_bac_type(norm)
        if value or skip:
            take("bac_type", value)
        elif post_bac_studies(text):
            # « ena kamalt prepa », « je suis en licence » : le bac est forcément obtenu ; le parcours est gardé
            take("bac_type", "Bac — obtenu")
            take("previous_studies", raw)
    elif step == "bac_section":
        value = parse_section(norm)
        if value or skip:
            take("bac_section", value)
    elif step == "bac_year":
        value = parse_year(norm, ongoing=_bac_ongoing(prof))
        if value or skip:
            take("bac_year", value)
    elif step == "bac_average":
        value = parse_average(norm)
        if value is not None or skip:
            take("bac_average", value)
    elif step == "previous_studies":
        if skip or _NO.search(norm):
            take("previous_studies", "Aucune (bac seulement)")
        elif not is_question(text) and not is_greeting(text) and len(norm) >= 2:
            take("previous_studies", raw)
    elif step in ("favorite_subjects", "career_goals"):
        if skip:
            take(step, None)
        elif not is_question(text) and not is_greeting(text) and len(norm) >= 2:
            take(step, raw)

    if step not in filled:
        return filled

    # 2. Informations sûres données en plus (jamais pour les réponses libres)
    if step in ("bac_type", "bac_section", "bac_year", "bac_average"):
        if step != "bac_section" and _SECTION_CONTEXT.search(norm):
            section = bac_section_in(norm)
            if section:
                take("bac_section", section)
        if step != "bac_year" and _YEAR.search(norm):
            take("bac_year", parse_year(norm, ongoing=_bac_ongoing(prof)))
        if step != "bac_average" and _AVG_CONTEXT.search(norm):
            avg = parse_average(norm)
            if avg is not None:
                take("bac_average", avg)
    # Bac en cours : l'année de session est connue et il n'y a pas d'études après le bac
    if _bac_ongoing(prof):
        if not is_answered(prof, st, "bac_year"):
            _record(prof, st, "bac_year", _bac_session_year(), "(déduit : bac en cours)")
            filled.append("bac_year")
        if not is_answered(prof, st, "previous_studies"):
            _record(prof, st, "previous_studies", "Aucune (élève de terminale)", "(déduit : bac en cours)")
            filled.append("previous_studies")
    return filled


def _lang_for(text: str, st: Dict[str, Any]) -> str:
    # Une réponse courte (« sciences exp », « 14 ») ne fait pas changer la langue de l'entretien
    words = re.findall(r"[^\W\d_]{2,}", text or "")
    detected = nlu.detect_language(text)
    if detected != "fr" or len(words) >= 3 or "lang" not in st:
        st["lang"] = detected
    return st.get("lang", "fr")


def _first_name(user: User) -> str:
    name = (user.full_name or "").strip().split()
    return f" {name[0]}" if name else ""


# ---------------------------------------------------------------------------
# Recommandations (corpus RAG + catalogue des programmes)
# ---------------------------------------------------------------------------
TAG_WORDS: Dict[str, Tuple[str, ...]] = {
    "prog": ("programm", "coder", "code", "developp", "dev", "logiciel", "web", "mobile", "application", "appli",
             "informatique", "info", "ordinateur", "software", "computer", "برمجة", "اعلامية"),
    "data": ("data", "donnee", "statisti", "stat", "ia", "intelligence artificielle", "machine learning", "ai",
             "analyste", "analyse de donnees", "bi", "power bi", "chiffre"),
    "cyber": ("cyber", "securite", "hack", r"reseau(?!x? sociaux)", "cloud", "systeme", "admin sys"),
    "electro": ("electroni", "electri", "iot", "embarque", "industri", "physique", "فيزياء"),
    "energy": ("energie", "renouvelable", "solaire", "eolien", "electricite", "smart grid", "طاقة"),
    "robotics": ("robot", "automati", "mecani", "mecatroni", "drone", "machine"),
    "math": ("math", "رياضيات", "calcul", "algebre"),
    "business": ("gestion", "management", "manager", "entreprise", "entrepreneur", "business", "commerce",
                 "startup", "administration", "projet", "chef", "direction"),
    "finance": ("finance", "banque", "bancaire", "bourse", "comptab", "fiscal", "audit", "investiss", "assurance",
                "argent", "trader"),
    "marketing": ("marketing", "publicite", "pub", "communication", "reseaux sociaux", "social media", "digital",
                  "e-commerce", "vente", "client", "crm", "community"),
    "eco": ("economi", "econometr", "mondialisation", "اقتصاد"),
    "logistics": ("logisti", "transport", "supply", "stock", "douane", "production", "flux"),
    "law": ("droit", "juridi", "juriste", "avocat", "loi", "justice", "magistrat", "notaire", "juge", "قانون"),
    "hr": ("ressources humaines", "rh", "recrut", "psycholog", "paie", "humain"),
    "language": ("anglais", "english", "langue"),
}

LICENCES: Tuple[Dict[str, Any], ...] = (
    {"doc": "licence-informatique-presentation-generale-iit", "slug": "iit-licence-informatique",
     "tags": {"prog": 3, "data": 2, "cyber": 3, "math": 1, "electro": 1}, "scientific": True,
     "parcours": (("licence-big-data-iit", "Big Data & Analyse de données", ("data", "math")),
                  ("licence-genie-logiciel-iit", "Génie Logiciel & Systèmes Intelligents", ("prog",)),
                  ("licence-reseaux-cybersecurite-iit", "Réseaux & Cybersécurité", ("cyber",)),
                  ("licence-systemes-embarques-iot-iit", "Systèmes Embarqués & IoT", ("electro",)))},
    {"doc": "licence-seier-iit", "slug": "iit-licence-seier", "tags": {"energy": 3, "electro": 2, "math": 1},
     "scientific": True},
    {"doc": "licence-mecatronique-iit", "slug": "iit-licence-mecatronique",
     "tags": {"robotics": 3, "electro": 2, "prog": 1, "math": 1}, "scientific": True},
    {"doc": "licence-business-administration-isb", "slug": "isb-licence-business-administration",
     "tags": {"business": 3, "language": 2, "finance": 1, "eco": 1}},
    {"doc": "licence-business-intelligence-isb", "slug": "isb-licence-business-intelligence",
     "tags": {"data": 3, "prog": 2, "business": 1, "math": 1}, "scientific": True},
    {"doc": "licence-management-isb", "slug": "isb-licence-management", "tags": {"business": 3, "marketing": 1, "finance": 1}},
    {"doc": "licence-comptabilite-isb", "slug": "isb-licence-comptabilite", "tags": {"finance": 3, "law": 1, "math": 1}},
    {"doc": "licence-finance-isb", "slug": "isb-licence-finance", "tags": {"finance": 3, "math": 2, "eco": 1}},
    {"doc": "licence-logistique-production-isb", "slug": "isb-licence-logistique-production",
     "tags": {"logistics": 3, "business": 1}},
    {"doc": "licence-marketing-isb", "slug": "isb-licence-marketing", "tags": {"marketing": 3, "business": 1, "language": 1}},
    {"doc": "licence-ressources-humaines-isb", "slug": "isb-licence-ressources-humaines",
     "tags": {"hr": 3, "law": 1, "business": 1}},
    {"doc": "licence-business-economics-isb", "slug": "isb-licence-business-economics",
     "tags": {"eco": 3, "math": 1, "language": 1, "finance": 1}},
    {"doc": "licence-transport-logistique-isb", "slug": "isb-licence-transport-logistique",
     "tags": {"logistics": 2, "finance": 2, "eco": 1}},
    {"doc": "licence-droit-des-affaires-isb", "slug": "isb-licence-droit-affaires", "tags": {"law": 3, "business": 1, "finance": 1}},
    {"doc": "licence-droit-prive-isb", "slug": "isb-licence-droit-prive", "tags": {"law": 3}},
)

# Noms affichés si le programme n'est pas (encore) dans le catalogue de la base
# Cycle préparatoire IIT : proposé à côté des licences (2 ans, puis cycle ingénieur)
PREPA: Dict[str, Any] = {"doc": "cycle-preparatoire-iit", "slug": "iit-cycle-preparatoire",
                         "tags": {"math": 3, "electro": 2, "prog": 1}, "scientific": True, "prepa": True}

_FALLBACK_NAMES = {
    "iit-cycle-preparatoire": "Cycle préparatoire aux études d'ingénieur",
    "iit-licence-informatique": "Licence en Informatique", "iit-licence-seier":
    "Licence en Systèmes Électriques Intelligents & Énergies Renouvelables (SEIER)",
    "iit-licence-mecatronique": "Licence en Mécatronique & Systèmes Intelligents",
    "isb-licence-business-administration": "Licence en Business Administration",
    "isb-licence-business-intelligence": "Licence en Business Intelligence",
    "isb-licence-management": "Licence en Management", "isb-licence-comptabilite": "Licence en Comptabilité",
    "isb-licence-finance": "Licence en Finance", "isb-licence-logistique-production":
    "Licence en Logistique & Production", "isb-licence-marketing": "Licence en Marketing",
    "isb-licence-ressources-humaines": "Licence en Ressources Humaines",
    "isb-licence-business-economics": "Licence en Business Economics",
    "isb-licence-transport-logistique": "Licence en Transport & Logistique",
    "isb-licence-droit-affaires": "Licence en Droit des Affaires", "isb-licence-droit-prive": "Licence en Droit Privé",
}

# Mots des conditions d'admission désignant chaque section du bac
_SECTION_IN_CONDITIONS = {
    "Mathématiques": ("math", "scientifique"),
    "Sciences expérimentales": ("sciences experimentales", "sciences", "scientifique"),
    "Sciences techniques": ("technique", "tech", "scientifique"),
    "Sciences de l'informatique": ("informatique", "info", "scientifique"),
    "Économie et gestion": ("economi", "eco"),
    "Lettres": ("lettres",),
    "Sport": ("sport",),
}
_ALL_SECTIONS = re.compile(r"toutes? (les )?(sections?|filieres|options)|tout bac|toute section")
_SCIENTIFIC_SECTIONS = {"Mathématiques", "Sciences expérimentales", "Sciences techniques", "Sciences de l'informatique"}
_SECTION_AFFINITY = {
    "Mathématiques": ("math", "prog", "data", "finance", "electro"),
    "Sciences de l'informatique": ("prog", "data", "cyber"),
    "Sciences techniques": ("electro", "prog", "logistics"),
    "Sciences expérimentales": ("data", "electro", "business"),
    "Économie et gestion": ("business", "finance", "eco", "marketing", "logistics"),
    "Lettres": ("law", "hr", "marketing", "language"),
    "Sport": ("business", "marketing", "hr"),
}

DISCLAIMER = ("> ℹ️ Ces informations proviennent des fiches publiées sur iit.tn / isb.tn (documents non encore "
              "vérifiés par l'administration). Confirme les frais et conditions auprès du secrétariat — IIT : "
              "ameni.trigui@iit.ens.tn · ISB : contact@isb.ens.tn.")
RECO_HEADER = {
    "fr": "Ton profil est complet ✅ Voici les licences qui te correspondent le mieux :",
    "arabizi": "Profil mte3ek kmel ✅ Hedhom les licences elli ynasbouk akther :",
    "ar_tn": "البروفيل متاعك كمل ✅ هاذوما الإجازات اللي تناسبك أكثر:",
}
RECO_FOOTER = {
    "fr": "Tu veux plus de détails sur l'une de ces licences (modules, frais, admission) ? Pose-moi ta question. "
          "Tu peux aussi écrire « test de compétences » pour passer un court entretien et recevoir ton rapport.",
    "arabizi": "T7eb tafasil 3la wa7da men hedhom (modules, frais, admission) ? Iseelni.",
    "ar_tn": "تحب تفاصيل على وحدة منهم (المواد، المعاليم، القبول)؟ اسألني.",
}


def _tags_in(text: str) -> Dict[str, List[str]]:
    norm = f" {nlu.normalize(text)} "
    found: Dict[str, List[str]] = {}
    for tag, words in TAG_WORDS.items():
        for w in words:
            if re.search(rf"(?<![a-z]){w}", norm):  # entrées = motifs regex (ex. « réseau » ≠ « réseaux sociaux »)
                found.setdefault(tag, []).append(w)
    return found


def _field(doc: Optional[Dict[str, Any]], label: str) -> Optional[str]:
    if not doc:
        return None
    found = nlu._field_sentences(doc, label)
    return found[0] if found else None


def _presentation(doc: Optional[Dict[str, Any]]) -> str:
    """Première phrase de la fiche (description du programme), mot pour mot."""
    content = (doc or {}).get("content", "")
    first = re.split(r"(?<=\.)\s+(?=[A-ZÉÈÀ])", content, maxsplit=1)[0].strip()
    return first if len(first) <= 220 else first[:217].rsplit(" ", 1)[0] + "…"


def _section_status(section: Optional[str], program: Optional[Program], doc: Optional[Dict[str, Any]],
                    scientific: bool) -> Optional[bool]:
    """True / False si la section est (in)compatible d'après les conditions d'admission, None si inconnu."""
    if not section:
        return None
    texts = []
    if program is not None:
        texts += [f"{c.title} {c.description}" for c in program.conditions]
    if not texts:
        prereq = _field(doc, "Prérequis")
        if prereq:
            texts.append(prereq)
    if not texts:
        return section in _SCIENTIFIC_SECTIONS if scientific else None
    blob = nlu.normalize(" ".join(texts))
    if _ALL_SECTIONS.search(blob):
        return True
    words = _SECTION_IN_CONDITIONS.get(section, ())
    return any(re.search(rf"(?<![a-z]){re.escape(w)}", blob) for w in words)


def _short(text: Optional[str], limit: int = 80) -> str:
    t = " ".join((text or "").split())
    return t if len(t) <= limit else t[:limit - 1].rsplit(" ", 1)[0] + "…"


def _num(d: Decimal) -> str:
    return f"{float(d):g}".replace(".", ",")


def _catalogue_prereq(program: Optional[Program]) -> Optional[str]:
    if program is None:
        return None
    texts = [c.description.strip().rstrip(".") for c in program.conditions
             if c.description and re.search(r"bac", c.description, re.I)]
    return texts[0] if texts else None


def _catalogue_fees(program: Optional[Program]) -> Optional[str]:
    if program is None or not program.tariffs:
        return None
    t = max(program.tariffs, key=lambda x: x.academic_year)
    amount = f"{float(t.amount):,.0f}".replace(",", " ")
    return f"{amount} {('DT' if t.currency == 'TND' else t.currency)} (année {t.academic_year})"


def _min_average(program: Optional[Program]) -> Optional[Decimal]:
    if program is None:
        return None
    values = [c.min_average for c in program.conditions if c.min_average is not None]
    return max(values) if values else None


@dataclass
class Recommendation:
    licence: Dict[str, Any]
    name: str
    institution: str
    score: float
    reasons: List[str]
    parcours: Optional[Tuple[str, str]] = None
    program: Optional[Program] = None


def recommend(db: Session, prof: AcademicProfile, limit: int = 3,
              include_prepa: bool = False) -> List[Recommendation]:
    """Classe les licences du corpus (et, si demandé, le cycle préparatoire) selon la section (conditions
    d'admission), la moyenne (minimum indiqué), les matières préférées et l'objectif professionnel.
    Retourne 2 à 3 formations."""
    from .services_llm import nlu_index  # import tardif : services_llm importe ce module
    idx = nlu_index()
    programs = {p.slug: p for p in db.scalars(select(Program).where(Program.is_active.is_(True))).all()}
    interests = _tags_in(f"{prof.favorite_subjects or ''} {prof.career_goals or ''}")
    goal_tags = _tags_in(prof.career_goals or "")
    subject_tags = _tags_in(prof.favorite_subjects or "")
    section = prof.bac_section or None
    avg = prof.bac_average
    out: List[Recommendation] = []
    for lic in LICENCES + ((PREPA,) if include_prepa else ()):
        doc = idx.docs.get(lic["doc"])
        if doc is None:
            continue
        program = programs.get(lic["slug"])
        name = program.name if program is not None else _FALLBACK_NAMES.get(lic["slug"], lic["doc"])
        institution = "IIT" if lic["doc"].endswith("-iit") else "ISB"
        score, reasons = 0.0, []
        compat = _section_status(section, program, doc, lic.get("scientific", False))
        if compat is False:
            continue
        if compat:
            score += 2
            reasons.append(f"Ta section ({section}) fait partie des bacs admis.")
        matched = [t for t in lic["tags"] if t in interests]
        for t in matched:
            score += lic["tags"][t] * (1.5 if t in goal_tags else 1)
        if matched:
            said = []
            if any(t in subject_tags for t in matched):
                said.append(f"tes matières préférées (« {_short(prof.favorite_subjects)} »)")
            if any(t in goal_tags for t in matched):
                said.append(f"ton objectif (« {_short(prof.career_goals)} »)")
            sentence = " et ".join(said)
            verb = "rejoignent" if len(said) > 1 else "rejoint"
            reasons.append(f"{sentence[0].upper()}{sentence[1:]} {verb} ce programme : « {_presentation(doc)} »")
        if section:
            score += 0.5 * sum(1 for t in _SECTION_AFFINITY.get(section, ()) if t in lic["tags"])
        minimum = _min_average(program)
        if minimum is not None and avg is not None:
            if avg >= minimum:
                score += 0.5
                reasons.append(f"Ta moyenne ({_num(avg)}/20) atteint le minimum indiqué dans le catalogue "
                               f"({_num(minimum)}/20).")
            else:
                score -= 3
                reasons.append(f"Attention : le catalogue indique une moyenne minimale de {_num(minimum)}/20.")
        parcours = None
        for pdoc, plabel, ptags in lic.get("parcours", ()):
            if any(t in interests for t in ptags):
                parcours = (pdoc, plabel)
                break
        out.append(Recommendation(lic, name, institution, score, reasons, parcours, program))
    out.sort(key=lambda r: -r.score)
    best = [r for r in out if r.score > 0][:limit]
    if len(best) < 2:
        best = out[:max(2, len(best))]
    return best


def format_recommendations(recos: Sequence[Recommendation], lang: str) -> str:
    from .services_llm import nlu_index
    idx = nlu_index()
    lines = [RECO_HEADER.get(lang, RECO_HEADER["fr"]), ""]
    if not recos:
        return ("Je n'ai trouvé aucune licence compatible avec ta section dans les fiches disponibles. "
                "Contacte le secrétariat — IIT : ameni.trigui@iit.ens.tn · ISB : contact@isb.ens.tn.")
    for i, r in enumerate(recos, 1):
        doc = idx.docs.get(r.licence["doc"])
        pdoc = idx.docs.get(r.parcours[0]) if r.parcours else None
        title = f"### {i}. {r.name} — {r.institution}"
        if r.parcours:
            title += f" (parcours conseillé : {r.parcours[1]})"
        lines.append(title)
        reasons = r.reasons or ["Programme compatible avec ton profil d'après les conditions d'admission."]
        lines.append("**Pourquoi :**")
        lines += [f"- {x}" for x in reasons]
        lines.append("**Infos des fiches publiées :**")
        prereq = _field(doc, "Prérequis")
        fees = _field(doc, "Frais")
        outcomes = _field(pdoc, "Débouchés") or _field(doc, "Débouchés")
        cat_prereq, cat_fees = _catalogue_prereq(r.program), _catalogue_fees(r.program)
        if prereq:
            lines.append(f"- Prérequis : {prereq}")
        elif cat_prereq:
            lines.append(f"- Prérequis (catalogue SmartCampus) : {cat_prereq}")
        else:
            lines.append("- Prérequis : non précisés dans la fiche")
        if fees:
            lines.append(f"- Frais : {fees}")
        elif cat_fees:
            lines.append(f"- Frais (catalogue SmartCampus) : {cat_fees}")
        else:
            lines.append("- Frais : non précisés dans la fiche — à demander au secrétariat")
        if outcomes:
            lines.append(f"- Débouchés : {outcomes}")
        sources = [r.licence["doc"]] + ([r.parcours[0]] if r.parcours else [])
        lines.append("Sources : " + " ".join(f"[{s}]" for s in sources))
        lines.append("")
    lines.append(DISCLAIMER)
    lines.append("")
    lines.append(RECO_FOOTER.get(lang, RECO_FOOTER["fr"]))
    return "\n".join(lines).strip()


def _complete(db: Session, prof: AcademicProfile, st: Dict[str, Any], lang: str) -> str:
    recos = recommend(db, prof)
    st["recommendations"] = [r.licence["slug"] for r in recos]
    st["asked"] = None
    prof.orientation_completed_at = _now()
    text = format_recommendations(recos, lang)
    note = prepa_note(db, prof)
    if note:
        text = text.replace(f"\n\n{DISCLAIMER}", f"\n\n{note}\n\n{DISCLAIMER}", 1)
    return text


def prepa_note(db: Session, prof: AcademicProfile) -> Optional[str]:
    """« Autre piste » : le cycle préparatoire, s'il fait partie des meilleures options pour ce profil."""
    ranked = recommend(db, prof, include_prepa=True)
    if not any(r.licence is PREPA for r in ranked):
        return None
    from .services_llm import nlu_index
    doc = nlu_index().docs.get(PREPA["doc"])
    fees = _field(doc, "Frais")
    return (f"**Autre piste : cycle préparatoire (IIT)** — « {_presentation(doc)} »"
            + (f" Frais : {fees}." if fees else "") + f" [{PREPA['doc']}]")


# ---------------------------------------------------------------------------
# Mode visiteur : le visiteur décrit son profil (« ena bac science w n7eb physique w math »)
# ---------------------------------------------------------------------------
_DESIRE_SUBJECT = re.compile(r"n7eb|nheb|n7ib|nhib|j['\s]?aime|j['\s]?adore|je prefere|t3ejbni|ta3jebni|passionn|"
                             r"interess|fort en|bon en|نحب|يعجبني|تعجبني")
_ORIENTATION_ASK = re.compile(r"quelle? (formation|licence|filiere|specialite)|quoi (etudier|choisir)|"
                              r"chnou n9ra|chnowa n9ra|chnoua n9ra|ach n9ra|nakhtar|choisir|orientation|"
                              r"ynes?bni|ynas?bni|yesle7li|yesla7li|conseill|recommand|نقرا|نختار|يناسبني|تنصحني")
TAG_LABELS = {"prog": "informatique", "data": "data / IA", "cyber": "réseaux / sécurité",
              "electro": "physique / électronique", "energy": "énergie", "robotics": "robotique / mécanique",
              "math": "maths", "business": "gestion", "finance": "finance", "marketing": "marketing",
              "eco": "économie", "logistics": "logistique", "law": "droit", "hr": "ressources humaines",
              "language": "langues"}
SUGGEST_HEADER = {
    "fr": "D'après ce que tu me dis ({bits}), voici les formations qui peuvent te correspondre :",
    "arabizi": "7asb elli 9oltli ({bits}), hedhom les formations elli ynajmou ynasbouk :",
    "ar_tn": "حسب اللي قلتلي ({bits})، هاذوما التكوينات اللي ينجمو يناسبوك:",
}


def describe_profile(text: str) -> Optional[Tuple[Optional[str], Dict[str, List[str]]]]:
    """Section du bac et centres d'intérêt si le message décrit le profil de l'utilisateur plutôt qu'une
    question sur une formation précise. None sinon."""
    norm = nlu.normalize(text)
    section = bac_section_in(norm)
    interests = _tags_in(text) if _DESIRE_SUBJECT.search(norm) else {}
    asks = bool(_ORIENTATION_ASK.search(norm))
    if not (section or asks) or not (section or interests):
        return None
    from .services_llm import nlu_index
    a = nlu.analyze(text, nlu_index(), [])
    if a.intents or a.wanted:  # frais, admission, modules… d'une formation précise : réponse normale (RAG)
        return None
    if nlu._ENGINEERING_GENERIC.search(norm):  # « bac math, najem nod5el ingenieur ? » : question d'accès (RAG)
        return None
    return section, interests


def profile_suggestions(db: Session, text: str) -> Optional[str]:
    """Réponse directe (sans aucune question) à un visiteur qui décrit son profil : 2 à 3 formations classées par
    le même moteur que l'entretien, avec les informations des fiches. None si le message n'en est pas une."""
    found = describe_profile(text)
    if found is None:
        return None
    section, interests = found
    lang = nlu.detect_language(text)
    prof = AcademicProfile(bac_section=section or "",
                           favorite_subjects=" ".join(w for ws in interests.values() for w in ws))
    recos = recommend(db, prof, include_prepa=True)
    if not recos:
        return None
    from .services_llm import nlu_index
    idx = nlu_index()
    bits = ([f"bac {section}"] if section else []) + (
        [", ".join(TAG_LABELS.get(t, t) for t in interests)] if interests else [])
    lines = [SUGGEST_HEADER.get(lang, SUGGEST_HEADER["fr"]).format(bits=" · ".join(bits)), ""]
    for i, r in enumerate(recos, 1):
        doc = idx.docs.get(r.licence["doc"])
        title = f"**{i}. {r.name} — {r.institution}**"
        if r.parcours:
            title += f" (parcours {r.parcours[1]})"
        lines.append(title)
        lines.append(f"- {_presentation(doc)}")
        why = []
        if section and any(x.startswith("Ta section") for x in r.reasons):
            why.append(f"bac {section} admis")
        matched = [TAG_LABELS.get(t, t) for t in r.licence["tags"] if t in interests]
        if matched:
            why.append("en lien avec : " + ", ".join(matched))
        if why:
            lines.append("- Pourquoi : " + " · ".join(why))
        catalogue = _catalogue_fees(r.program)
        fees = _field(doc, "Frais") or (f"{catalogue} (catalogue SmartCampus)" if catalogue else None)
        if fees:
            lines.append(f"- Frais : {fees}")
        sources = [r.licence["doc"]] + ([r.parcours[0]] if r.parcours else [])
        lines.append("- Source : " + " ".join(f"[{x}]" for x in sources))
        lines.append("")
    lines.append("> ℹ️ Fiches publiées sur iit.tn / isb.tn, non encore vérifiées par l'administration : "
                 "confirme les frais et conditions auprès du secrétariat.")
    return "\n".join(lines).strip()


# ---------------------------------------------------------------------------
# Tour de conversation (mode étudiant)
# ---------------------------------------------------------------------------
@dataclass
class Turn:
    """reply : réponse complète sans appel au modèle ; sinon le modèle répond et `suffix` est ajouté."""
    reply: Optional[str] = None
    suffix: Optional[str] = None


def is_student(user: Optional[User], conv: Conversation) -> bool:
    from .models import Role
    return bool(user is not None and user.role == Role.candidat and conv.user_id == user.id)


def handle_message(db: Session, user: User, text: str) -> Turn:
    """Fait avancer l'entretien d'orientation d'un candidat connecté."""
    prof = get_profile(db, user, lock=True)
    st = _state(prof)
    lang = _lang_for(text, st)
    todo = pending_steps(prof, st)
    try:
        if not todo:
            if wants_recommendations(text):
                return Turn(reply=_complete(db, prof, st, lang))
            return Turn()
        asked = st.get("asked")
        if asked not in todo:
            # Entretien pas encore commencé (ex. conversation visiteur rattachée à l'inscription)
            st["asked"] = todo[0]
            intro = INTRO.get(lang, INTRO["fr"]).format(name=_first_name(user))
            return Turn(suffix=f"{intro}\n\n**{question_text(todo[0], lang, prof)}**")
        filled = _extract(text, asked, prof, st)
        if asked in filled:
            todo = pending_steps(prof, st)
            if not todo:
                return Turn(reply=f"{ACK.get(lang, ACK['fr'])}\n\n" + _complete(db, prof, st, lang))
            st["asked"] = todo[0]
            if topical(text, strict=True):  # réponse + demande (« kamalt prepa w n7eb cycle ingenieur ») : on répond aussi
                return Turn(suffix=REMINDER.get(lang, REMINDER["fr"]).format(q=question_text(todo[0], lang, prof)))
            return Turn(reply=f"{ACK.get(lang, ACK['fr'])}\n\n**{question_text(todo[0], lang, prof)}**")
        if topical(text):
            # Vraie question ou projet (« n7eb na3mil cycle ingenieur ») : le modèle y répond, la question
            # d'orientation en attente est rappelée à la suite (au lieu de « je n'ai pas compris »)
            return Turn(suffix=REMINDER.get(lang, REMINDER["fr"]).format(q=question_text(asked, lang, prof)))
        if wants_recommendations(text):
            n = len(todo)
            return Turn(reply=INCOMPLETE_FOR_RECO.get(lang, INCOMPLETE_FOR_RECO["fr"]).format(n=n)
                        + f"\n\n**{question_text(asked, lang, prof)}**")
        if is_question(text) or is_greeting(text):
            return Turn(suffix=REMINDER.get(lang, REMINDER["fr"]).format(q=question_text(asked, lang, prof)))
        hint = REASK.get(asked, {}).get(lang) or _GENERIC_REASK.get(lang, _GENERIC_REASK["fr"])
        return Turn(reply=f"{hint}\n\n**{question_text(asked, lang, prof)}**")
    finally:
        _save_state(prof, st)
        db.commit()


def pending_reminder(db: Session, user: User) -> Optional[str]:
    """Rappel de la question d'orientation en attente, sans modifier l'entretien (None s'il n'y en a pas)."""
    prof = db.scalar(select(AcademicProfile).where(AcademicProfile.user_id == user.id))
    if prof is None:
        return None
    st = _state(prof)
    todo = pending_steps(prof, st)
    asked = st.get("asked")
    if not todo or asked not in todo:
        return None
    lang = st.get("lang", "fr")
    return REMINDER.get(lang, REMINDER["fr"]).format(q=question_text(asked, lang, prof))


def with_suffix(text: str, suffix: Optional[str]) -> str:
    return f"{text.rstrip()}{APPENDIX_SEPARATOR}{suffix}" if suffix else text


def opening_message(db: Session, user: User, conv: Conversation) -> Optional[Message]:
    """Premier message de l'entretien dans la conversation d'un candidat dont le profil est incomplet
    (idempotent : rien si la question en attente est déjà le dernier message de l'assistant)."""
    if not is_student(user, conv):
        return None
    prof = get_profile(db, user, lock=True)
    st = _state(prof)
    todo = pending_steps(prof, st)
    if not todo:
        db.commit()
        return None
    step = st.get("asked") if st.get("asked") in todo else todo[0]
    lang = st.get("lang", "fr")
    question = question_text(step, lang, prof)
    last = db.scalar(select(Message).where(Message.conversation_id == conv.id,
                                           Message.role == MessageRole.assistant)
                     .order_by(Message.created_at.desc()).limit(1))
    if last is not None and question in last.content:
        db.commit()
        return None
    started = bool(st.get("answers"))
    if started:
        text = RESUME.get(lang, RESUME["fr"]) + f"\n\n**{question}**"
    else:
        text = INTRO.get(lang, INTRO["fr"]).format(name=_first_name(user)) + f"\n\n**{question}**"
    st["asked"] = step
    _save_state(prof, st)
    msg = Message(conversation_id=conv.id, role=MessageRole.assistant, content=text)
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def status(db: Session, user: User) -> Dict[str, Any]:
    prof = db.scalar(select(AcademicProfile).where(AcademicProfile.user_id == user.id))
    if prof is None:
        return {"completed": False, "answered": 0, "total": len(STEPS), "pending_step": STEPS[0],
                "recommendations": []}
    st = _state(prof)
    todo = pending_steps(prof, st)
    return {"completed": not todo, "answered": len(STEPS) - len(todo), "total": len(STEPS),
            "pending_step": todo[0] if todo else None,
            "recommendations": list(st.get("recommendations", []))}


# ---------------------------------------------------------------------------
# Flux (SSE) : texte final transformé
# ---------------------------------------------------------------------------
def immediate_events(text: str) -> Iterator[Dict[str, Any]]:
    return iter([{"type": "token", "content": text},
                 {"type": "done", "response": text, "model": ORIENTATION_MODEL_LABEL, "latency_ms": 0.0,
                  "ttft_ms": None, "fallback_used": False,
                  "sources_cited": re.findall(r"\[([a-z0-9-]+)\]", text), "sources": []}])


def transform_events(events: Iterator[Dict[str, Any]], transform) -> Iterator[Dict[str, Any]]:
    """Applique `transform` au texte final ; la partie ajoutée en fin est aussi diffusée en jeton."""
    for ev in events:
        if ev.get("type") == "done":
            original = ev.get("response", "")
            final = transform(original)
            if final.startswith(original) and len(final) > len(original):
                yield {"type": "token", "content": final[len(original):]}
            ev = {**ev, "response": final}
        yield ev
