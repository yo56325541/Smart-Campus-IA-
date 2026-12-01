"""Compréhension des questions (FR / derja en graphie arabe / Arabizi) et recherche documentaire pour le LLM.

Tout est déterministe et sans entraînement :
- normalisation (accents, diacritiques arabes, variantes de lettres) et lexique derja/Arabizi → termes canoniques ;
- détection de la langue, des intentions (frais, inscription, admission, durée…) et des « ancres » (formation,
  établissement) d'une question, y compris dans l'historique de la conversation ;
- question vague (« 9adech ? », « kifeh ? ») : résolue par l'historique si possible, sinon demande de précision ;
- recherche documentaire pondérée (ancres, intention, IDF) dans le corpus officiel, documents complets ;
- contrôles de sortie : sigles IIT / ISB mal développés, montants absents des documents fournis.

Ce module n'altère pas les éléments de `services_llm.py` lus par le pipeline d'entraînement (prompt système,
lexique TUNISIAN_ARABIZI_KEYWORDS, motifs ambigus du moteur de règles).
"""
from __future__ import annotations

import difflib
import math
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Normalisation
# ---------------------------------------------------------------------------
_AR_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")  # tashkil + tatweel
_AR_LETTERS = re.compile(r"[؀-ۿ]")
_AR_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي", "ڨ": "ق",
                         "گ": "ق", "پ": "ب", "ڤ": "ف", "؟": "?", "،": ","})


def normalize(text: str) -> str:
    """Minuscules, sans accents latins ni diacritiques arabes, lettres arabes unifiées, espaces réduits."""
    t = (text or "").lower().translate(_AR_MAP)
    t = _AR_DIACRITICS.sub("", t)
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c) or _AR_LETTERS.match(c))
    t = t.replace("’", "'").replace("œ", "oe")
    return re.sub(r"\s+", " ", t).strip()


def tokens(text: str) -> List[str]:
    """Jetons normalisés ; garde les chiffres collés aux lettres (Arabizi : 9adech, 3la, 7asb)."""
    return re.findall(r"[a-z0-9]+|[؀-ۿ]+", normalize(text).replace("'", " "))


def detect_language(text: str) -> str:
    """'ar_tn' (graphie arabe), 'arabizi' (dialecte en lettres latines, y compris mélange FR/Arabizi) ou 'fr'."""
    raw = text or ""
    n_ar = len(_AR_LETTERS.findall(raw))
    n_lat = len(re.findall(r"[A-Za-zÀ-ÿ]", raw))
    if n_ar and n_ar >= n_lat:
        return "ar_tn"
    toks = tokens(raw)
    if any(re.search(r"[a-z][2-9]|[2-9][a-z]", t) for t in toks) or any(t in _ARABIZI_WORDS for t in toks):
        return "arabizi"
    return "fr"


# ---------------------------------------------------------------------------
# Lexique : mots dialectaux / français → intention canonique
# ---------------------------------------------------------------------------
INTENT_LEXICON: Dict[str, Tuple[str, ...]] = {
    "frais": ("combien", "prix", "tarif", "tarifs", "frais", "cout", "coute", "coutent", "payer", "paiement", "montant",
              "9adech", "9addech", "9adeh", "b9adech", "b9adeh", "bkoddech", "kadech", "9adach", "flous", "soum",
              "قداش", "بقداش", "فلوس", "سوم", "الحق", "المعاليم", "معاليم", "الثمن", "ثمن", "نخلص"),
    "procedure": ("comment", "kifeh", "kifech", "kifach", "kifesh", "kifah", "inscrire", "inscription", "inscris",
                  "demarche", "demarches", "netsajel", "netsajjel", "nsajel", "tsajel", "tasjil", "postuler", "candidater",
                  "كيفاش", "نسجل", "التسجيل", "تسجيل", "نترشح"),
    "admission": ("admission", "admis", "condition", "conditions", "prerequis", "acces", "acceder", "chourout",
                  "chrout", "nodkhol", "nod5ol", "nodkhel", "ya9blouni", "yakblouni", "eligible", "accepte",
                  "شروط", "الشروط", "ندخل", "يقبلوني", "القبول", "قبول"),
    "duree": ("duree", "dure", "durent", "annees", "ans", "3am", "sne", "snin", "tdoum", "عام", "سنين", "تدوم"),
    "debouches": ("debouches", "debouche", "metier", "metiers", "emploi", "travail", "boulot", "5edma", "khedma",
                  "khidma", "5idma", "5dma", "khadma", "خدمه", "نخدم", "تخدم"),
    "modules": ("modules", "matieres", "programme", "cours", "mawed", "mwed", "المواد", "مواد"),
    "bourse": ("bourse", "bourses", "menha", "منحه"),
    "orientation": ("meilleure", "meilleur", "conseilles", "conseille", "choisir", "a7sen", "ahsen", "tnasa7ni",
                    "احسن", "تنصحني"),
}
_ARABIZI_WORDS = {"chnowa", "chnoua", "chkoun", "kifeh", "kifech", "nejjem", "netsajel", "n7eb", "nheb", "3andi",
                  "barcha", "ena", "enti", "inti", "fel", "mta3", "mte3", "wela", "walla", "famma", "fama", "lezem",
                  "9olli", "brabi", "chouf", "ahla", "aslema", "bech", "bch", "mech", "mouch", "kif", "w", "el"}

STOPWORDS = set("""le la les l un une des du de d a au aux et ou en dans pour par sur avec sans ce cet cette ces c est
sont suis es etre j je tu il elle nous vous ils elles me te se mon ma mes ton ta tes son sa ses notre votre leur leurs
qui que quoi qu quel quelle quels quelles y ne pas plus il s si oui non svp merci ca cela faut peut peux pouvez
m n veux voudrais aimerais souhaite souhaiterais voila bonjour salut
el l fel fil f fi 3la 3al ala w wa wala walla ena enti inti houa hiya ani rani yezzi brabi mta3 mte3 mtaa ya3ni
bech bch chnowa chnoua chnia chniya chkoun ken kenet famma fama nejjem najem tnajem n7eb nheb t7eb 3andi 3andek
lezem lezemni bel ba3d tawa mba3d mba3ed chnou chnouwa chnoua fiha fih 3leha 3lih slm salam
في على من و يا شنوه شنيه شكون انا انت هو هي متاع متاعي باش كان فما نجم نحب عندي لازم توه برشا""".split())

# Sigles et noms officiels
INSTITUTIONS = {
    "IIT": {"names": ("iit", "institut international de technologie"), "full": "Institut International de Technologie"},
    "ISB": {"names": ("isb", "international school of business"), "full": "International School of Business"},
}
WRONG_ACRONYMS = {
    "IIT": re.compile(r"(?:istituto|instituto)\s+italiano\s+di\s+tecnologia|indian\s+institute\s+of\s+technology|"
                      r"illinois\s+institute\s+of\s+technology|institut\s+indien\s+de\s+technologie|"
                      r"institut\s+(?:ind[ée]pendant|interm[ée]diaire|islamique)\s+de\s+technologie|"
                      r"institut\s+international\s+des\s+technologies",
                      re.I),
    "ISB": re.compile(r"international\s+school\s+of\s+beirut|indian\s+school\s+of\s+business|"
                      r"institut\s+sup[ée]rieur\s+de\s+(?:bizerte|business)|international\s+school\s+of\s+banking",
                      re.I),
}

# Alias de formations (en plus des mots de l'intitulé du corpus) : FR courant, Arabizi, graphie arabe.
FORMATION_ALIASES: Dict[str, Tuple[str, ...]] = {
    "licence-mecatronique-iit": ("mecatronique", "mecatro", "mecatronic", "ميكاترونيك", "ميكاترونيكس"),
    "licence-seier-iit": ("seier", "energies renouvelables", "electrique"),
    "licence-informatique-presentation-generale-iit": ("licence informatique", "licence info", "informatique",
                                                       "info", "انفورماتيك", "اعلاميه"),
    "licence-reseaux-cybersecurite-iit": ("cybersecurite", "cyber", "reseaux", "securite"),
    "licence-systemes-embarques-iot-iit": ("iot", "embarques", "systemes embarques"),
    "licence-big-data-iit": ("big data", "bigdata", "data"),
    "licence-genie-logiciel-iit": ("genie logiciel", "logiciel"),
    "ingenierie-genie-informatique-iit": ("ingenieur informatique", "genie informatique", "cycle ingenieur informatique"),
    "ingenierie-genie-procedes-iit": ("procedes", "genie des procedes"),
    "ingenierie-genie-industriel-iit": ("industriel", "genie industriel"),
    "ingenierie-genie-mecanique-iit": ("genie mecanique", "mecanique", "ميكانيك"),
    "ingenierie-genie-civil-iit": ("genie civil", "civil", "هندسه مدنيه", "مدنيه", "sivil"),
    "architecture-iit": ("architecture", "archi", "عماره", "اركيتكتور"),
    "cycle-preparatoire-iit": ("prepa", "preparatoire", "cycle preparatoire", "تحضيري", "بريبا"),
    "licence-business-administration-isb": ("business administration",),
    "licence-business-intelligence-isb": ("business intelligence",),
    "licence-management-isb": ("management",),
    "licence-comptabilite-isb": ("licence comptabilite", "comptabilite", "compta", "محاسبه"),
    "licence-finance-isb": ("licence finance", "finance", "ماليه"),
    "licence-logistique-production-isb": ("logistique et production", "logistique"),
    "licence-marketing-isb": ("licence marketing", "marketing"),
    "licence-ressources-humaines-isb": ("ressources humaines", "rh", "grh"),
    "licence-business-economics-isb": ("business economics", "economics", "economie"),
    "licence-transport-logistique-isb": ("transport",),
    "licence-droit-des-affaires-isb": ("licence droit des affaires", "droit des affaires"),
    "licence-droit-prive-isb": ("droit prive",),
    "master-mba-isb": ("mba",),
    "master-science-finance-isb": ("finance digitale", "master finance"),
    "mastere-audit-interne-isb": ("audit",),
    "mastere-management-marketing-agroalimentaire-isb": ("agroalimentaire",),
    "mastere-comptabilite-isb": ("mastere comptabilite",),
}
# Mots courants proches d'un mot du domaine : jamais « corrigés » (« informations » ≠ « informatique »)
_PROTECTED_WORDS = {"information", "informations", "informer", "formation", "formations", "format", "finances",
                    "civile", "mecanicien", "licencie", "licencies", "master", "masters", "marketing", "managers",
                    "manager", "architecte", "logiciels", "donner", "donnees"}
LEVEL_WORDS = {"licence", "license", "master", "mastere", "ingenieur", "ingenierie", "doctorat", "ليسانس", "ماستر",
               "مهندس", "هندسه"}


# ---------------------------------------------------------------------------
# Analyse d'une question
# ---------------------------------------------------------------------------
@dataclass
class QueryAnalysis:
    text: str
    language: str
    intents: List[str]
    anchors: List[str]                  # document_id de formations reconnues (ordre de pertinence)
    institution: Optional[str]          # "IIT", "ISB" ou None
    has_level: bool
    content_tokens: List[str]           # jetons hors mots vides / mots d'intention
    vague: bool = False
    resolved_from_history: bool = False
    history_anchors: List[str] = field(default_factory=list)
    history_institution: Optional[str] = None
    wanted: List[str] = field(default_factory=list)   # formation(s) que l'utilisateur dit vouloir (« je veux … »)

    @property
    def needs_clarification(self) -> bool:
        return self.vague and not self.resolved_from_history


def _contains_phrase(norm_text: str, toks: Sequence[str], phrase: str) -> bool:
    if " " in phrase:
        return re.search(rf"(?<![a-z0-9؀-ۿ]){re.escape(phrase)}(?![a-z0-9؀-ۿ])", norm_text) is not None
    return phrase in toks or any(t.startswith("ال") and t[2:] == phrase for t in toks if _AR_LETTERS.match(t))


class CorpusIndex:
    """Index léger du corpus officiel (41 documents) : alias de formations et IDF des termes."""

    def __init__(self, corpus: Sequence[Dict[str, Any]]):
        self.docs = {d["document_id"]: d for d in corpus if d.get("document_id")}
        self.aliases: Dict[str, List[str]] = {}
        for doc_id, d in self.docs.items():
            al = set(FORMATION_ALIASES.get(doc_id, ()))
            name = normalize(d.get("formation") or "")
            name = re.sub(r"\(.*?\)", "", name).replace("&", " ").strip()
            if name and len(name) > 3:
                al.add(re.sub(r"\s+", " ", name))
            self.aliases[doc_id] = sorted(al, key=len, reverse=True)
        words = {w for al in self.aliases.values() for a in al for w in a.split()} | LEVEL_WORDS |             {w for ws in INTENT_LEXICON.values() for w in ws}
        self.vocab = {w for w in words if w.isascii() and w.isalpha() and len(w) >= 4}
        self.vocab_list = sorted(self.vocab)
        self.doc_tokens = {k: set(tokens(f"{k.replace('-', ' ')} {d.get('formation', '')} {d.get('content', '')}"))
                           for k, d in self.docs.items()}
        n = max(len(self.docs), 1)
        df: Dict[str, int] = {}
        for toks in self.doc_tokens.values():
            for t in toks:
                df[t] = df.get(t, 0) + 1
        self.idf = {t: math.log(1 + n / c) for t, c in df.items()}

    def correct_typos(self, text: str) -> str:
        """Corrige les fautes de frappe sur les mots du domaine (« icence » → « licence », « infomatique » →
        « informatique »). Seuls les mots latins sans chiffre (l'Arabizi en contient) d'au moins 5 lettres, absents
        du vocabulaire, proches à plus de 85 % d'un mot du vocabulaire, sont corrigés."""
        out = []
        for tok in tokens(text):
            if (len(tok) >= 5 and tok.isalpha() and tok.isascii() and tok not in self.vocab and tok not in STOPWORDS
                    and tok not in _PROTECTED_WORDS):
                match = difflib.get_close_matches(tok, self.vocab_list, n=1, cutoff=0.85)
                tok = match[0] if match else tok
            out.append(tok)
        return " ".join(out)

    def find_anchors(self, text: str) -> List[str]:
        """Formations citées (alias le plus long d'abord ; une formation précise l'emporte sur un alias générique)."""
        norm, toks = normalize(text), tokens(text)
        hits: List[Tuple[str, str]] = []
        for doc_id, al in self.aliases.items():
            best = next((a for a in al if _contains_phrase(norm, toks, a)), None)  # alias triés du plus long
            if best:
                hits.append((best, doc_id))
        # Un alias contenu dans l'alias d'une autre formation citée est générique : « informatique » dans
        # « genie informatique » → seule la formation d'ingénieur est retenue. Deux formations citées séparément
        # (« prepa ? je veux licence info ») sont gardées toutes les deux.
        kept = [(a, d) for a, d in hits if not any(a != b and a in b for b, _ in hits)]
        kept.sort(key=lambda x: (-len(x[0]), norm.find(x[0])))
        return [d for _, d in kept]


def find_institution(text: str) -> Optional[str]:
    norm, toks = normalize(text), tokens(text)
    found = [k for k, v in INSTITUTIONS.items() if any(_contains_phrase(norm, toks, n) for n in v["names"])]
    return found[0] if len(found) == 1 else None


def find_intents(toks: Iterable[str], norm_text: str = "") -> List[str]:
    toks = list(toks)
    out = []
    for intent, words in INTENT_LEXICON.items():
        if any(w in toks or (w.startswith("ال") is False and "ال" + w in toks) for w in words):
            out.append(intent)
    # « 9adech men 3am » / « combien d'années » : durée plutôt que prix
    if "frais" in out and "duree" in out:
        out.remove("frais")
    return out


def analyze(text: str, index: CorpusIndex, history: Optional[List[Dict[str, str]]] = None) -> QueryAnalysis:
    fixed = index.correct_typos(text)
    toks = tokens(fixed)
    intents = find_intents(toks)
    anchors = index.find_anchors(fixed)
    wanted = wanted_anchors(fixed, index)
    if wanted and len(anchors) > 1:  # « prepa ? je veux licence info » : la formation souhaitée d'abord
        anchors = wanted + [d for d in anchors if d not in wanted]
    inst = find_institution(fixed)
    if not inst and anchors:
        insts = {index.docs[a].get("etablissement") for a in anchors}
        inst = insts.pop() if len(insts) == 1 else None
    intent_words = {w for ws in INTENT_LEXICON.values() for w in ws}
    content = [t for t in toks if t not in STOPWORDS and t not in intent_words and not t.isdigit()
               and not (t.startswith("ال") and t[2:] in intent_words)]
    has_level = any(t in LEVEL_WORDS for t in toks)
    a = QueryAnalysis(text=text, language=detect_language(text), intents=intents, anchors=anchors, institution=inst,
                      has_level=has_level, content_tokens=content, wanted=wanted if len(anchors) > 1 else [])
    # Vague : une intention, aucune formation / aucun établissement / aucun niveau, et (presque) rien d'autre
    generic = {"formation", "formations", "filiere", "etudes", "9raya", "القرايه", "قرايه", "fac", "ecole", "ca",
               "info", "infos", "information", "informations", "ma3loumet", "معلومات", "aide", "aider"}
    # Sujets généraux qui ont une réponse sans formation précise (procédures, conditions générales, bourses)
    answerable = {"admission", "conditions", "condition", "prerequis", "chourout", "chrout", "شروط", "الشروط",
                  "القبول", "inscription", "preinscription", "demarches", "demarche", "procedure", "التسجيل",
                  "bourse", "bourses", "menha", "منحه"}
    a.vague = bool(intents) and not anchors and not inst and not has_level and not (set(toks) & answerable) and \
        len([t for t in content if t not in generic]) <= 1 and len(toks) <= 9
    if history:
        # Ce que l'utilisateur a lui-même demandé prime sur ce que le bot a cité (le bot peut avoir répondu à côté) ;
        # les citations du bot ne servent que si aucun message utilisateur récent ne nomme une formation.
        recent = history[-6:]
        ordered = [m for m in reversed(recent) if m.get("role") == "user"] +                   [m for m in reversed(recent) if m.get("role") == "assistant"]
        for m in ordered:
            if m.get("role") == "assistant":
                # Réponse du bot : seuls les documents qu'elle cite explicitement ([document_id]) comptent ; ses
                # phrases (« Bac … Économie & Gestion ») ne désignent pas une formation demandée.
                cited = [d for d in re.findall(r"\[([a-z0-9-]+)\]", m.get("content", "")) if d in index.docs]
                ha = list(dict.fromkeys(cited))
                hi = None
            else:
                fixed_m = index.correct_typos(m.get("content", ""))
                ha = index.find_anchors(fixed_m)
                hw = wanted_anchors(fixed_m, index)
                ha = (hw or ha) if len(ha) > 1 else ha
                hi = find_institution(m.get("content", ""))
            if ha or hi:
                a.history_anchors = ha[:2] if m.get("role") == "user" or len(ha) <= 2 else []
                a.history_institution = hi or ({index.docs[x].get("etablissement") for x in ha}.pop()
                                               if ha and len({index.docs[x].get("etablissement") for x in ha}) == 1 else None)
                if a.history_anchors or a.history_institution:
                    break
        referent = bool(a.history_anchors or a.history_institution)
        # Question vague (« 9adech ? ») OU question de suivi qui demande quelque chose (frais, débouchés…) sans
        # nommer de formation (« fiha khidma mba3d w chnou tarifs ») : elle porte sur la formation de l'historique.
        follow_up = bool(intents) and not anchors and not inst and not has_level and "orientation" not in intents
        if referent and (a.vague or follow_up):
            a.resolved_from_history = True
    return a


# ---------------------------------------------------------------------------
# Réponses de clarification (sans aucun fait), dans la langue de l'utilisateur
# ---------------------------------------------------------------------------
_FR_CLARIF = {  # formulations du moteur de règles backend (services_llm) quand elles existent
    "frais": "Pourriez-vous préciser de quelle formation vous souhaitez connaître les frais de scolarité ou "
             "d'inscription (IIT ou ISB) ?",
    "admission": "Pour savoir si vous êtes éligible, pourriez-vous préciser la formation visée ainsi que votre diplôme "
                 "actuel (Baccalauréat, Licence, etc.) et votre filière ?",
    "orientation": "Il n'y a pas de formation unique meilleure dans l'absolu. Quelles sont vos matières préférées, vos "
                   "compétences et votre projet professionnel (informatique, ingénierie, gestion, finance) ?",
    "procedure": "Les démarches dépendent de la formation choisie. Quelle filière de l'IIT ou de l'ISB vous intéresse "
                 "pour que je vous détaille les étapes d'admission ?",
    "duree": "La durée dépend de la formation choisie. Quelle formation de l'IIT ou de l'ISB vous intéresse ?",
    "debouches": "Les débouchés dépendent de la filière. Quelle formation de l'IIT ou de l'ISB souhaitez-vous découvrir ?",
    "modules": "Le programme dépend de la formation. Quelle filière de l'IIT ou de l'ISB vous intéresse ?",
    "bourse": "Pourriez-vous préciser l'établissement (IIT ou ISB) et la formation visée, pour que je vous indique ce "
              "que disent les documents officiels sur les bourses ?",
}
_DIALECT_CLARIF = {
    "arabizi": {
        "frais": "9olli 3la ena formation t7eb ta3ref el frais, w fel IIT walla fel ISB ?",
        "admission": "9olli ena formation t7eb todkhelha, w chnowa el chahada mte3ek tawa (bac, licence...) ?",
        "orientation": "Ma famma 7ata formation a7sen men lo5ra fel moutla9. Chnowa el mawed elli t7ebhom w chnowa "
                       "el projet mte3ek (informatique, ingénierie, gestion, finance) ?",
        "procedure": "El démarches yetbadlou 7asb el formation. 9olli ena formation fel IIT walla fel ISB t7eb "
                     "netsajel fiha ?",
        "duree": "El modda tetbadel 7asb el formation. 9olli ena formation fel IIT walla fel ISB ?",
        "debouches": "El débouchés yetbadlou 7asb el filière. 9olli ena formation t7eb ta3ref 3leha ?",
        "modules": "El programme yetbadel 7asb el formation. 9olli ena filière fel IIT walla fel ISB ?",
        "bourse": "9olli fel IIT walla fel ISB, w ena formation, bech n9ollek chnowa mektoub fel documents officiels "
                  "3la el bourses ?",
    },
    "ar_tn": {
        "frais": "قلّي على أنا فورماسيون تحب تعرف المعاليم متاعها، وفي IIT ولا ISB ؟",
        "admission": "قلّي أنا فورماسيون تحب تدخلها، وشنوّة الشهادة اللي عندك توّا (باك، ليسانس...) ؟",
        "orientation": "ما فمّاش فورماسيون خير من لوخرى في المطلق. شنوّة المواد اللي تحبهم وشنوّة المشروع متاعك "
                       "(informatique، ingénierie، gestion، finance) ؟",
        "procedure": "الإجراءات تتبدّل حسب الفورماسيون. قلّي أنا فورماسيون في IIT ولا ISB تحب تسجّل فيها ؟",
        "duree": "المدّة تتبدّل حسب الفورماسيون. قلّي أنا فورماسيون في IIT ولا ISB ؟",
        "debouches": "الخدمة بعد القراية تتبدّل حسب الشعبة. قلّي أنا فورماسيون تحب تعرف عليها ؟",
        "modules": "البرنامج يتبدّل حسب الفورماسيون. قلّي أنا شعبة في IIT ولا ISB ؟",
        "bourse": "قلّي في IIT ولا ISB وأنا فورماسيون، باش نقلّك شنوّة مكتوب في الوثائق الرسمية على المنح ؟",
    },
}
_CLARIF_PRIORITY = ("orientation", "admission", "frais", "duree", "debouches", "modules", "bourse", "procedure")


def clarification_reply(a: QueryAnalysis, prefix: str = "Afin de vous donner une réponse exacte et officielle : ") -> str:
    intent = next((i for i in _CLARIF_PRIORITY if i in a.intents), "procedure")
    fr = f"{prefix}{_FR_CLARIF[intent]}"
    if a.language in _DIALECT_CLARIF:
        return f"{_DIALECT_CLARIF[a.language][intent]}\n\n{fr}"
    return fr


_DESIRE = re.compile(r"(?<![\w])(?:veux|voudrais|souhaite|souhaiterais|choisir|choisis|prefere|interesse|n7eb|nheb|"
                     r"nhab|n7ebb|nhebb|t7eb|bghit|نحب|نختار|بغيت)(?![\w])")


def wanted_anchors(fixed_text: str, index: CorpusIndex) -> List[str]:
    """Formations nommées après le dernier verbe de souhait (« je veux licence info », « n7eb info »)."""
    norm = normalize(fixed_text)
    last = None
    for last in _DESIRE.finditer(norm):
        pass
    return index.find_anchors(norm[last.end():]) if last else []


def multi_programme_note(a: QueryAnalysis, index: CorpusIndex) -> str:
    """Précision pour le modèle quand l'utilisateur nomme plusieurs formations dont une souhaitée."""
    if not a.wanted or len(a.anchors) < 2:
        return ""
    name = lambda d: f"{index.docs[d].get('formation') or d} ({index.docs[d].get('etablissement')})"  # noqa: E731
    others = [d for d in a.anchors if d not in a.wanted]
    return (f"formation souhaitée par l'utilisateur : {', '.join(name(d) for d in a.wanted)} ; "
            f"autre formation mentionnée : {', '.join(name(d) for d in others)}. Réponds d'abord sur la formation "
            "souhaitée, puis indique le lien avec l'autre si les documents le précisent")


def resolved_question(a: QueryAnalysis, index: CorpusIndex) -> str:
    """Question elliptique résolue par l'historique, en clair, pour le modèle et la recherche."""
    what = {"frais": "frais de scolarité", "procedure": "démarches d'inscription", "admission": "conditions d'admission",
            "duree": "durée", "debouches": "débouchés", "modules": "modules / programme", "bourse": "bourses",
            "orientation": "orientation"}
    subject = ", ".join(f"{index.docs[d].get('formation') or d} ({index.docs[d].get('etablissement')})"
                        for d in a.history_anchors) or (a.history_institution or "")
    asked = " et ".join(what[i] for i in a.intents if i in what) or "informations"
    return f"{asked} — {subject}"


# ---------------------------------------------------------------------------
# Recherche documentaire
# ---------------------------------------------------------------------------
_INTENT_DOC_HINTS = {"frais": ("frais", "dt", "inscription"), "admission": ("admission", "prerequis", "bac", "conditions"),
                     "procedure": ("procedure", "inscription", "preinscription", "admission", "dossier"),
                     "bourse": ("bourse", "bourses"), "duree": ("ans", "duree", "cursus"),
                     "debouches": ("debouches",), "modules": ("modules",)}
# Fiches détaillées d'une fiche de présentation (les débouchés de la licence informatique sont dans ses parcours)
RELATED_DOCS = {"licence-informatique-presentation-generale-iit": (
    "licence-reseaux-cybersecurite-iit", "licence-systemes-embarques-iot-iit", "licence-big-data-iit",
    "licence-genie-logiciel-iit")}
_GENERAL_DOCS = {"frais": {"IIT": "frais-et-conditions-generales-iit"},
                 "procedure": {"IIT": "procedure-admission-ingenierie-iit", "ISB": "admission-et-preinscription-isb"},
                 "admission": {"ISB": "admission-et-preinscription-isb"},
                 "bourse": {"IIT": "bourses-iit"}}


def retrieve(index: CorpusIndex, a: QueryAnalysis, limit: int = 3, extra_text: str = "") -> List[Dict[str, Any]]:
    """Documents officiels classés : formation citée (ou résolue par l'historique) > document général de
    l'intention > recouvrement pondéré par l'IDF. Filtre par établissement quand il est connu."""
    anchors = list(a.anchors or (a.history_anchors if a.resolved_from_history else []))[:2]
    inst = a.institution or (a.history_institution if a.resolved_from_history else None)
    if anchors:
        # Formation identifiée : sa fiche, complétée par le document général de l'intention si la fiche ne
        # contient pas l'information (ex. frais absents de la fiche Génie Civil → document général des frais).
        out = [index.docs[d] for d in anchors]
        text = normalize(" ".join(d.get("content", "") for d in out))
        for i in a.intents:
            hints = _INTENT_DOC_HINTS.get(i, ())
            for anchor in anchors:  # couverture évaluée fiche par fiche
                atext = normalize(index.docs[anchor].get("content", ""))
                covered = (i == "frais" and bool(amounts_in(atext))) or (i != "frais" and any(h in atext for h in hints))
                if covered:
                    continue
                g = _GENERAL_DOCS.get(i, {}).get(index.docs[anchor].get("etablissement"))
                if g and index.docs.get(g) not in out:
                    out.append(index.docs[g])
                for rel in RELATED_DOCS.get(anchor, ()):
                    rd = index.docs.get(rel)
                    if rd and rd not in out and any(h in normalize(rd.get("content", "")) for h in hints):
                        out.append(rd)
        return out[:max(limit, len(anchors) + 4)]
    q_toks = set(tokens(f"{a.text} {extra_text}")) - STOPWORDS
    for i in a.intents:
        q_toks.update(_INTENT_DOC_HINTS.get(i, ()))
    scores: Dict[str, float] = {}
    for doc_id, d in index.docs.items():
        if inst and d.get("etablissement") != inst:
            continue
        s = sum(index.idf.get(t, 0.0) for t in q_toks & index.doc_tokens[doc_id])
        for i in a.intents:
            if _GENERAL_DOCS.get(i, {}).get(d.get("etablissement")) == doc_id:
                s += 8
        if s > 0:
            scores[doc_id] = s
    ranked = sorted(scores, key=lambda k: -scores[k])
    if not ranked:
        return []
    best = scores[ranked[0]]
    kept = [k for k in ranked if scores[k] >= 0.35 * best][:limit]
    return [index.docs[k] for k in kept]


_CATALOGUE_WORDS = {"formations", "formation", "filieres", "filiere", "programmes", "specialites", "proposez", "offrez",
                    "offre", "catalogue", "licences", "masters", "masteres", "cursus", "t9arriw", "tgarriw", "شعب",
                    "الشعب", "فورماسيونات", "تقريو"}


def wants_catalogue(a: QueryAnalysis) -> bool:
    """Question générale sur l'offre (ou sur un établissement seul) : aucune formation ni intention précise."""
    toks = set(tokens(a.text))
    return not a.anchors and (bool(toks & _CATALOGUE_WORDS) or (a.institution is not None and not a.intents))


def catalogue_doc(index: CorpusIndex, institution: Optional[str] = None) -> Dict[str, Any]:
    """Pseudo-document construit uniquement à partir des métadonnées du corpus (liste des fiches officielles)."""
    names = {"IIT": INSTITUTIONS["IIT"]["full"], "ISB": INSTITUTIONS["ISB"]["full"]}
    lines = []
    for inst in ("IIT", "ISB"):
        if institution and inst != institution:
            continue
        items = [f"{d.get('formation')} [{k}]" for k, d in index.docs.items()
                 if d.get("etablissement") == inst and d.get("formation")]
        lines.append(f"{inst} ({names[inst]}, Sfax) — {len(items)} fiches de formation : " + " ; ".join(items) + ".")
    return {"document_id": "catalogue-formations-" + (institution or "iit-isb").lower(),
            "source_url": "https://iit.tn/ ; https://isb.tn/" if not institution else
            ("https://iit.tn/" if institution == "IIT" else "https://isb.tn/"),
            "statut_verification": "index_du_corpus", "content": " ".join(lines)}


def select_documents(index: CorpusIndex, a: QueryAnalysis, limit: int = 3) -> List[Dict[str, Any]]:
    """Documents donnés au modèle. Question sur l'offre ou sur un établissement seul (« chnowa ISB ? ») :
    catalogue de l'établissement d'abord ; sinon recherche ciblée, catalogue en dernier recours."""
    if wants_catalogue(a) and not a.intents and not a.resolved_from_history:
        return [catalogue_doc(index, a.institution)]
    docs = retrieve(index, a, limit=limit)
    if not docs and wants_catalogue(a):
        docs = [catalogue_doc(index, a.institution)]
    return docs


def format_context(docs: Sequence[Dict[str, Any]], max_chars: Optional[int] = None) -> str:
    """Même présentation que les données d'entraînement du modèle fine-tuné (documents complets par défaut)."""
    if not docs:
        return "Aucune information académique spécifique trouvée."
    lines = ["Extraits documentaires officiels (RAG IIT / ISB) :"]
    for d in docs:
        content = d.get("content", "")
        if max_chars and len(content) > max_chars:
            content = content[:max_chars] + "..."
        lines.append(f"- Doc [{d.get('document_id')}] ({d.get('source_url')}) "
                     f"[Statut: {d.get('statut_verification', 'non_verifie')}] :\n  {content}")
    return "\n".join(lines)


# Prompt « compact » : celui des données d'entraînement du modèle fine-tuné (notebooks/colab_training,
# dataset_builder.TRAIN_SYSTEM_PROMPT), recopié ici pour que le backend ne dépende pas du pipeline d'entraînement.
# ~1 000 caractères au lieu de ~5 000 pour le prompt de production : le modèle fine-tuné le connaît et le lit
# 3 à 4 fois plus vite.
COMPACT_SYSTEM_PROMPT = (
    "Tu es SmartCampus AI, l'assistant officiel d'orientation et d'admission de l'IIT (Institut International de "
    "Technologie) et de l'ISB (International School of Business) de Sfax, Tunisie.\nRègles :\n"
    "1. Réponds uniquement à partir du CONTEXTE DOCUMENTAIRE ci-dessous ; n'invente jamais de frais, de dates, de "
    "conditions d'admission ni de formations.\n"
    "2. Si l'information est absente du contexte, dis-le clairement et oriente vers les contacts officiels.\n"
    "3. Les données marquées non_verifie (notamment les frais) sont indicatives et doivent être revalidées auprès de "
    "l'administration.\n"
    "4. Aucune admission, équivalence ou dispense n'est automatique : seule la commission d'admission décide.\n"
    "5. Si la question est ambiguë, demande une précision.\n"
    "6. Cite l'identifiant du document [document_id] et son URL.\n"
    "7. Réponds dans la langue de l'utilisateur (français, derja tunisienne en graphie arabe ou Arabizi) ; les "
    "informations officielles peuvent rester en français.\n"
    "Contacts officiels : IIT : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/ ; ISB : "
    "contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/"
)


def compact_system_message(context_lines: str) -> str:
    return (f"{COMPACT_SYSTEM_PROMPT}\n\n--- CONTEXTE DOCUMENTAIRE ACADÉMIQUE OFFICIEL ---\n{context_lines}\n"
            "-------------------------------------------------")


# ---------------------------------------------------------------------------
# Contrôles de sortie
# ---------------------------------------------------------------------------
_AMOUNT = re.compile(r"(?<![\d.,])(\d{1,3}(?:[   .,]\d{3})+|\d+)(?:[.,]\d{1,2})?\s*(?:(?:DT|TND|dinars?|euros?|EUR)\b|€)",
                     re.I)


def amounts_in(text: str) -> set:
    return {re.sub(r"\D", "", m.group(1)) for m in _AMOUNT.finditer(text or "")}


def fix_acronyms(text: str) -> Tuple[str, List[str]]:
    """Remplace les développements erronés d'IIT / ISB par les noms officiels."""
    fixed = []
    for inst, rx in WRONG_ACRONYMS.items():
        if rx.search(text):
            text = rx.sub(INSTITUTIONS[inst]["full"], text)
            fixed.append(inst)
    return text, fixed


# Intentions dont les fiches officielles ont un champ étiqueté (« Débouchés : … ») : (étiquette, titre, mots
# indiquant que la réponse du modèle traite déjà ce point)
_INTENT_FIELDS = {
    "frais": ("Frais", "Frais (extraits des fiches officielles)", ("frais", "tarif", " dt")),
    "debouches": ("Débouchés", "Débouchés (extraits des fiches officielles)", ("debouch", "metier")),
    "admission": ("Prérequis", "Prérequis (extraits des fiches officielles)", ("prerequis", "bac ")),
    "modules": ("Modules", "Modules (extraits des fiches officielles)", ("module",)),
}


def _field_sentences(doc: Dict[str, Any], label: str) -> List[str]:
    content = doc.get("content", "")
    return [m.group(1).strip().rstrip(".") for m in
            re.finditer(rf"(?:^|\.\s+){re.escape(label)}\s*:\s*(.+?)(?=\.\s+[A-ZÉÈÀ]|\.?\s*$)",
                        content)]


def complete_missing_intents(text: str, a: QueryAnalysis, docs: Sequence[Dict[str, Any]]) -> Tuple[str, List[str]]:
    """Le modèle fine-tuné ne traite souvent qu'un seul point d'une question double (« les débouchés et les
    frais ? »). Pour chaque point demandé mais absent de la réponse, ajoute les phrases officielles correspondantes,
    mot pour mot et sourcées. Aucune phrase n'est rédigée : tout vient des documents fournis au modèle."""
    if len(a.intents) < 2:
        return text, []
    low = normalize(text)
    blocks, added = [], []
    for intent in a.intents:
        if intent not in _INTENT_FIELDS:
            continue
        label, title, cues = _INTENT_FIELDS[intent]
        if any(c in low for c in cues):
            continue
        lines = [f"- **{d.get('formation') or d.get('document_id')}** `[{d.get('document_id')}]` : {s}."
                 for d in docs for s in _field_sentences(d, label)]
        if lines:
            blocks.append(f"**{title}** :\n" + "\n".join(lines))
        else:
            blocks.append(f"**{label}** : non précisés dans les documents officiels disponibles pour cette formation "
                          "— à demander à l'administration (IIT : ameni.trigui@iit.ens.tn / ISB : contact@isb.ens.tn).")
        added.append(intent)
    if blocks:
        text = text.rstrip() + "\n\n" + "\n\n".join(blocks)
    return text, added


UNVERIFIED_AMOUNT_NOTE = ("> ⚠️ **Vérification automatique** : le(s) montant(s) {amounts} ne figure(nt) pas dans les "
                          "documents officiels fournis pour cette réponse. Merci de ne pas en tenir compte et de "
                          "vérifier auprès de l'administration : IIT : ameni.trigui@iit.ens.tn / ISB : contact@isb.ens.tn.")


UNPROVIDED_CITATION_NOTE = ("> ⚠️ **Vérification automatique** : les informations attribuées à {docs} ne proviennent pas "
                            "des documents officiels fournis pour cette question ; elles peuvent être inexactes. "
                            "Reposez la question sur cette formation pour obtenir sa fiche officielle.")


def check_citations(text: str, docs: Sequence[Dict[str, Any]]) -> Tuple[str, List[str]]:
    """Signale les fiches citées ([document_id]) qui n'étaient pas dans le contexte du modèle : leur contenu
    vient de sa mémoire ou de l'historique, pas d'un document fourni."""
    given = {d.get("document_id") for d in docs}
    cited = list(dict.fromkeys(re.findall(r"\[([a-z0-9]+(?:-[a-z0-9]+)+)\]", text)))
    foreign = [c for c in cited if c not in given]
    if foreign:
        text = f"{text}\n\n{UNPROVIDED_CITATION_NOTE.format(docs=', '.join(f'`[{c}]`' for c in foreign))}"
    return text, foreign


_URL = re.compile(r"https?://[^\s)<>`\]]+")
_OFFICIAL_ROOTS = {"iit.tn": "https://iit.tn/", "isb.tn": "https://isb.tn/"}


def _norm_url(url: str) -> str:
    return url.rstrip(".,;:!?»\"'").rstrip("/").lower().replace("://www.", "://")


def check_urls(text: str, allowed_sources: str) -> Tuple[str, List[str]]:
    """Liens inventés : toute adresse absente des documents fournis (contexte + historique) est remplacée par la
    racine du site officiel (iit.tn / isb.tn) ou retirée. Les racines des sites officiels restent autorisées."""
    allowed = {_norm_url(u) for u in _URL.findall(allowed_sources or "")}
    allowed |= {_norm_url(u) for u in _OFFICIAL_ROOTS.values()}
    invented: List[str] = []

    def repl(m: "re.Match[str]") -> str:
        raw = m.group(0)
        url = raw.rstrip(".,;:!?»\"'")
        tail = raw[len(url):]
        if _norm_url(url) in allowed:
            return raw
        invented.append(url)
        host = re.sub(r"^https?://(www\.)?", "", url.lower()).split("/")[0]
        root = next((r for d, r in _OFFICIAL_ROOTS.items() if host == d or host.endswith("." + d)), None)
        return (root + tail) if root else "(lien non disponible)" + tail

    return _URL.sub(repl, text), invented


def check_amounts(text: str, allowed_sources: str) -> Tuple[str, List[str]]:
    """Signale les montants de la réponse absents des documents donnés au modèle (contexte + historique)."""
    unsupported = sorted(amounts_in(text) - amounts_in(allowed_sources))
    if unsupported:
        shown = ", ".join(f"{u}" for u in unsupported[:5])
        text = f"{text}\n\n{UNVERIFIED_AMOUNT_NOTE.format(amounts=shown)}"
    return text, unsupported
