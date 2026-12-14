"""Formules de politesse (salutation, remerciement, au revoir, accord) : réponse immédiate, sans recherche ni modèle.

Sans ce traitement, « slm » ou « merci » partaient dans le RAG : la recherche ramenait des fiches sans
rapport et le modèle répondait « information non disponible » (ou répétait la réponse précédente).
"""
from __future__ import annotations

import re
from typing import Optional

from . import llm_nlu as nlu

_KINDS = {
    "greeting": ("slm", "salam", "salem", "aslema", "asslema", "3aslema", "ahla", "ahlan", "marhba", "bonjour",
                 "bonsoir", "salut", "hello", "hi", "hey", "coucou", "cc", "sba7", "sbah", "khir", "el", "lkhir",
                 "alaykom", "alikom", "3likom", "السلام", "سلام", "عليكم", "عسلامة", "اهلا", "مرحبا", "صباح", "الخير"),
    "thanks": ("merci", "mercii", "beaucoup", "barcha", "choukran", "chokran", "shukran", "y3aychek", "yaatik",
               "ya3tik", "sa7a", "saha", "thanks", "thank", "you", "شكرا", "يعطيك", "الصحة", "يعيشك", "برشا"),
    "bye": ("bye", "bslema", "beslema", "besslema", "au", "revoir", "a", "bientot", "ciao", "bonne", "journee",
            "soiree", "بالسلامة", "تصبح", "على"),
    "ok": ("ok", "okay", "oki", "d", "accord", "dac", "behi", "bhi", "mrigel", "c", "bon", "parfait", "super",
           "nice", "يزي", "باهي", "مريقل"),
}
_FILLER = {"ya", "yaa", "sidi", "madame", "monsieur", "chat", "chatbot", "bot", "smartcampus", "ai", "ena", "w", "et",
           "و", "!", "a", "tous"}
# Mots normalisés comme les messages (ة → ه, accents retirés…)
_KINDS = {k: tuple(dict.fromkeys(nlu.normalize(w) for w in ws)) for k, ws in _KINDS.items()}
_ALL = {w for ws in _KINDS.values() for w in ws}

REPLIES = {
    "greeting": {
        "fr": "Bonjour ! Je suis SmartCampus AI, l'assistant d'orientation de l'IIT et de l'ISB (Sfax). Pose-moi ta question sur une "
              "formation, les conditions d'admission, les frais ou l'inscription — par exemple « quels sont les frais "
              "de la licence informatique ? » ou « j'ai fini la prépa, comment entrer en cycle ingénieur ? ».",
        "arabizi": "Ahla bik ! Ena SmartCampus AI, l'assistant d'orientation mta3 IIT w ISB (Sfax). Es2elni 3la formation, chourout "
                   "el admission, el frais walla kifeh tetsajel — mathalan « 9adech frais licence info ? » walla "
                   "« kamalt prepa, kifeh nod5el cycle ingenieur ? ».",
        "ar_tn": "أهلا بيك ! أنا SmartCampus AI، مساعد التوجيه متاع IIT و ISB (صفاقس). اسألني على فورماسيون، شروط القبول، المعاليم "
                 "ولا كيفاش تتسجّل — مثلا « قدّاش معاليم ليسانس انفورماتيك ؟ ».",
        "en": "Hello! I'm SmartCampus AI, the guidance assistant of IIT and ISB (Sfax). Ask me about a program, "
              "admission requirements, fees or registration — for example « What are the fees of the computer "
              "science degree? ».",
    },
    "thanks": {
        "fr": "Avec plaisir ! Si tu as une autre question sur les formations de l'IIT ou de l'ISB, je suis là.",
        "arabizi": "Bla jmil ! Ken 3andek so2el e5er 3la les formations mta3 IIT walla ISB, ena hna.",
        "ar_tn": "بلا جميل ! كان عندك سؤال آخر على الفورماسيونات متاع IIT ولا ISB، أنا هنا.",
        "en": "You're welcome! If you have another question about IIT or ISB programs, I'm here.",
    },
    "bye": {
        "fr": "Au revoir et bonne continuation dans ton orientation !",
        "arabizi": "Bslema, w bon courage fel orientation mte3ek !",
        "ar_tn": "بالسلامة، وبالتوفيق في التوجيه متاعك !",
        "en": "Goodbye, and good luck with your studies!",
    },
    "ok": {
        "fr": "Très bien. Pose-moi ta prochaine question quand tu veux.",
        "arabizi": "Behi. Es2elni wa9t elli t7eb.",
        "ar_tn": "باهي. اسألني وقتلي تحب.",
        "en": "All right. Ask me your next question whenever you like.",
    },
}

# Réponse au salam : on rend le salut avant la présentation
_SALAM = re.compile(r"السلام عليكم|سلام عليكم|\bsalam(?:ou)? (?:3|a)l(?:a)?(?:i|y)?(?:kou?m)\b|\bas+alamou? ?3alaykoum\b")
_SALAM_BACK = {"ar_tn": "وعليكم السلام ! ", "arabizi": "W 3alikom essalam ! ", "fr": "Wa alaykoum salam ! ",
               "en": "Wa alaykum salam! "}
_KIND_HINTS = {"thanks": re.compile(r"merci|thank|شكر|يعطيك|يعيشك|y3aychek|ya3tik|barak"),
               "bye": re.compile(r"revoir|bye|bslema|بالسلامة|نهارك|bonne (?:journee|soiree)|good ?night"),
               "ok": re.compile(r"^\W*(?:ok|okay|behi|bhi|باهي|مريقل|d'accord)\W*$")}


def polite_reply(text: str, lang: str, hint: str = "") -> str:
    """Réponse de politesse fixe et relue, dans la langue comprise (Qwen) : jamais de texte généré librement (les
    formulations générées en arabe étaient parfois maladroites). « hint » : reformulation française du modèle."""
    lang = lang if lang in ("fr", "arabizi", "ar_tn", "en") else "fr"
    kind = kind_of(text)
    if kind is None:
        low = f"{nlu.normalize(text)} {nlu.normalize(hint)}"
        kind = next((k for k, rx in _KIND_HINTS.items() if rx.search(low)), "greeting")
    out = REPLIES[kind].get(lang, REPLIES[kind]["fr"])
    if kind == "greeting" and _SALAM.search(nlu.normalize(text)):
        out = _SALAM_BACK[lang] + out
    return out


def kind_of(text: str) -> Optional[str]:
    """Type de formule si le message n'est QUE de la politesse (« slm », « merci barcha », « bslema »)."""
    toks = [t for t in nlu.tokens(text) if t not in _FILLER]
    if not toks or len(toks) > 6 or "?" in text and not set(toks) <= set(_KINDS["greeting"]):
        return None
    if not all(t in _ALL for t in toks):
        return None
    for kind in ("thanks", "bye", "greeting", "ok"):
        if any(t in _KINDS[kind] and t not in {"a", "c", "d", "el", "you", "على", "au", "bon"} for t in toks):
            return kind
    return None


# « chkoun enti ? », « qui es-tu ? », « شكون انت ؟ » : présentation de l'assistant
_IDENTITY = re.compile(
    r"^\W*(?:(?:w|et|و)\s+)?(?:chkoun|chkon|chkoune|qui|شكون|من)\s+(?:enti|inti|ent|es[- ]?tu|etes[- ]?vous|t'es|"
    r"انت|إنت|انتي)\W*$|^\W*(?:enti|inti)\s+chkoun\W*$|"
    r"^\W*(?:chnowa|chnoua|chnou|شنوة|شنو)\s+(?:esmek|ismek|asmek|اسمك)\W*$|"
    r"^\W*(?:tu es qui|c'est quoi (?:ce|ton) (?:chat|bot|nom)|comment tu t'appelles)\W*$")


def reply(text: str) -> Optional[str]:
    if _IDENTITY.search(nlu.normalize(text)):
        lang = nlu.detect_language(text)
        return REPLIES["greeting"].get(lang, REPLIES["greeting"]["fr"])
    kind = kind_of(text)
    if kind is None:
        return None
    lang = nlu.detect_language(text)
    return REPLIES[kind].get(lang, REPLIES[kind]["fr"])

