"""Reconstruit data/corpus_rag_iit_isb.json à partir de l'instantané des pages officielles IIT / ISB.

Entrées :
  - backups/corpus_avant_reextraction_20261212/corpus_rag_iit_isb.json : corpus précédent (41 fiches résumées) ;
  - data/sources_officielles/2026-12-12/ : texte extrait des pages officielles (pages/*.txt), plans d'études par
    semestre (plans.json), champs de l'encadré des pages ISB (fields.json), texte du PDF des critères d'admission.

Règles :
  - chaque fiche garde son identifiant, son URL et ses métadonnées ;
  - le résumé existant est conservé (il avait été vérifié contre les pages), sauf les 5 corrections du rapport
    docs/verification_corpus_sites.md et quelques précisions de formulation ;
  - les informations ajoutées viennent toutes des pages officielles (modules, durée, crédits, langue, dates,
    conditions d'admission, débouchés), au format « Libellé : valeur. » utilisé par app/facts.py ;
  - aucune information inventée ; statut_verification reste « non_verifie » (extraction automatique, non auditée
    par l'établissement) ; les coordonnées bancaires de la page des frais ne sont pas reprises.

Usage : python scripts/build_corpus_officiel.py [--check]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "sources_officielles" / "2026-12-12"
OLD = ROOT / "backups" / "corpus_avant_reextraction_20261212" / "corpus_rag_iit_isb.json"
OUT = ROOT / "data" / "corpus_rag_iit_isb.json"
OUT_MD = ROOT / "data" / "corpus_rag_iit_isb.md"
DATE = "2026-12-12"
EXTRACTION = "site_officiel_2026-12-12"  # colonne extraction_status : 30 caractères max


def page(name: str) -> list[str]:
    return (SRC / "pages" / f"{name}.txt").read_text(encoding="utf-8").split("\n")


def between(lines: list[str], start: str, stops: tuple[str, ...]) -> list[str]:
    out, on = [], False
    for line in lines:
        if not on:
            on = line.strip().startswith(start)
            continue
        if any(line.strip().startswith(s) for s in stops):
            break
        out.append(line.strip())
    return [x for x in out if x]


def clean(item: str) -> str:
    item = re.sub(r"^[•♦🔹\-–\s]+", "", item).strip().rstrip(".,;")
    return re.sub(r"\s+", " ", item)


def join(items) -> str:
    return ", ".join(clean(i) for i in items if clean(i))


PLANS = json.loads((SRC / "plans.json").read_text(encoding="utf-8"))
FIELDS = json.loads((SRC / "fields.json").read_text(encoding="utf-8"))


def plan_text(doc_id: str) -> str:
    parts, prev = [], None
    for head, items in PLANS.get(doc_id, []):
        n = re.search(r"\d+", head).group(0)
        items = [i for i in items if len(i) <= 120]  # texte de présentation du semestre, pas un module
        norm = [clean(i).lower().replace("professionnelle", "professionnel") for i in items]
        if prev is not None and norm == prev[1]:
            parts.append(f"Modules du semestre {n} : la page officielle affiche la même liste qu'au semestre "
                         f"{prev[0]} (probable erreur de la page, à confirmer auprès de l'ISB).")
        else:
            parts.append(f"Modules du semestre {n} : {join(items)}.")
        prev = (n, norm)
    return " ".join(parts)


def isb_box(doc_id: str) -> str:
    f = FIELDS.get(doc_id, {})
    bits = []
    if f.get("Durée"):
        bits.append(f"Durée : {f['Durée']}.")
    if f.get("Crédit"):
        bits.append(f"Crédits : {f['Crédit']} crédits.")
    if f.get("Langue") and doc_id != "mastere-droit-affaires-co-construit-isb":  # langue contradictoire : voir EXTRA
        bits.append(f"Langue d'enseignement : {f['Langue'].lower()}.")
    if f.get("Date début"):
        bits.append(f"Rentrée : {f['Date début'].lower()}.")
    deadline = f.get("Date limite d'inscription")
    if deadline:
        bits.append(f"Date limite d'inscription : {re.sub(r'^0?1 ', '1er ', deadline.lower())}.")
    return " ".join(bits)


JOBS = {
    "licence-business-administration-isb": "Chef d'entreprise (niveau local ou international), gestionnaire, chef des "
        "opérations, consultant en gestion, gestionnaire de projet, opérateur indépendant d'entreprise ; poursuite "
        "possible en mastères de comptabilité, finance, marketing ou en MBA",
    "licence-business-intelligence-isb": "Développeur, concepteur, administrateur de base de données, analyste "
        "fonctionnel, analyste de données, analyste d'affaires, gestionnaire de projet, consultant en gestion, chef "
        "d'entreprise",
    "licence-business-economics-isb": "Chargé d'études économiques, analyste en intelligence économique, responsable "
        "développement, entrepreneur / fondateur de startup, responsable RSE, business analyst, consultant en stratégie "
        "et organisation, développeur commercial",
    "master-mba-isb": "Directeur général, directeur administratif et financier, cadre supérieur bancaire, directeur des "
        "systèmes d'information, chef contrôleur de gestion, directeur des ressources humaines",
    "master-science-finance-isb": "Ingénieur financier, auditeur financier, responsable des risques financiers, analyste "
        "financier ou analyste crédit, gestionnaire de portefeuille, inspecteur bancaire, chargé d'affaires en "
        "ingénierie financière, chargé de projet en fusions-acquisitions ; avec l'expérience, directeur financier ; "
        "option finance digitale : FinTech ou création de startup",
    "master-marketing-digital-anglais-isb": "Responsable de la stratégie digitale, consultant en stratégie digitale, "
        "responsable CRM, chef de projet e-commerce ou e-business, Marketing Automation Specialist, Web Traffic "
        "Manager, Social Media Manager, Paid Ads Specialist, SEO/SEA Specialist, Media Planner",
    "mastere-marketing-digital-fr-isb": "Responsable marketing relationnel / CRM, chef de projet e-commerce, brand "
        "manager, Web Traffic Manager, SEO & SEA Specialist, Marketing Automation Specialist, Growth Marketer "
        "(AI-oriented), Social Media Manager",
    "mastere-finance-entreprise-isb": "Ingénieur financier, auditeur financier, gestionnaire des risques financiers "
        "(Risk Manager), analyste financier ou analyste crédit, gestionnaire de portefeuille, inspecteur de banque, "
        "chargé d'affaires en ingénierie financière, chargé de mission en fusions-acquisitions ; avec l'expérience, "
        "directeur financier",
    "mastere-droit-affaires-co-construit-isb": "Juriste d'entreprise, conseiller juridique, consultant en droit des "
        "affaires, juriste bancaire ou fiscaliste, Compliance Officer, Contract Manager, DPO ; avec l'expérience, "
        "responsable juridique ; avocat ou magistrat selon les conditions propres à chaque voie",
    "mastere-marketing-distribution-relation-client-isb": "Manager de la distribution, responsable marketing en "
        "magasin, merchandiser, responsable des études, responsable trade-marketing, chef de produits, chef de rayon, "
        "franchiseur, category manager, attaché commercial, chef de projet CRM, responsable des ventes à distance et des "
        "sites web marchands, responsable du service consommateurs, chef de projet fidélisation, chargé de clientèle",
    "mastere-comptabilite-isb": "", "mastere-audit-interne-isb": "Auditeur interne, auditeur en système d'information, "
        "responsable des systèmes d'information, directeur des systèmes d'information, consultant interne en gestion, "
        "conseiller en gestion",
    "licence-droit-des-affaires-isb": "Avocat d'affaires, huissier ou notaire (selon les conditions d'accès propres à "
        "chaque profession), juriste d'entreprise, fiscaliste, conseiller juridique, collaborateur en cabinet, cadre "
        "juridique en banque, assurance ou secteur public",
    "licence-droit-prive-isb": "Avocat, magistrat, huissier ou notaire (selon les conditions d'accès propres à chaque "
        "profession), juriste en entreprise, greffier ou inspecteur de la fonction publique (sur concours), assistant "
        "juridique, cadre dans le secteur public",
}


def isb_jobs(doc_id: str) -> str:
    if doc_id in JOBS:
        return f"Métiers cités par la page officielle : {JOBS[doc_id]}." if JOBS[doc_id] else ""
    items = [clean(x) for x in FIELDS.get(doc_id, {}).get("perspectives", [])]
    items = [x for x in items if x and len(x) < 110 and not x.endswith(":")]
    return f"Métiers cités par la page officielle : {join(items)}." if items else ""


# ---------------------------------------------------------------------------
# IIT : modules, débouchés et prérequis lus sur les pages et dans le PDF
# ---------------------------------------------------------------------------
_END = ("Route de tunis km 10",)


def iit_modules(name: str) -> str:
    mods = between(page(name), "Principaux modules", ("Résultat d'apprentissage", "Résultat d’apprentissage") + _END)
    return f"Principaux modules (page officielle) : {join(mods)}." if mods else ""


def iit_jobs(name: str) -> str:
    jobs = between(page(name), "Débouchés professionnels", ("Les secteurs", "Les principaux secteurs") + _END)
    jobs = [j for j in jobs if not j.startswith("Les diplômés")]
    return f"Métiers cités par la page officielle : {join(jobs)}." if jobs else ""


def pdf_licences() -> dict[str, list[str]]:
    lines = page("criteres-admission-ingenierie-iit-pdf")
    out: dict[str, list[str]] = {}
    cur = None
    for line in lines:
        m = re.match(r"^(I|II|III|IV|V) – (.+)$", line.strip())
        if m:
            cur = m.group(2).strip()
            out[cur] = []
            continue
        if cur is None or not line.strip() or line.strip() in ("-",) or line.startswith(("Avoir", "Critères", "Référence",
                                                                                         "Date :", "Révision", "Page", "/")):
            continue
        if re.fullmatch(r"\d+", line.strip()):
            continue
        out[cur].append(line.strip())
    # ligne coupée dans le PDF : « Sciences et technologies de l'information et de la » + « communication »
    for k, v in out.items():
        merged = []
        for item in v:
            if merged and merged[-1].endswith((" de la", " et de la")):
                merged[-1] = f"{merged[-1]} {item}"
            else:
                merged.append(item)
        out[k] = merged
    return out


LIC = pdf_licences()


def pdf_prereq(filiere: str, mpcpt: bool = True) -> str:
    prepa = "un diplôme du cycle préparatoire (MP/PC/PT)" if mpcpt else "un diplôme du cycle préparatoire"
    return (f"Licences acceptées selon le document officiel des critères d'admission (PDF DC-SC-17) : avoir {prepa}, "
            f"ou une licence dans l'une des spécialités suivantes : {join(LIC[filiere])}.")


FEES_IIT = ("Les frais affichés valent pour la première année (nouveaux étudiants) ; majoration de 5 % par an à partir "
            "de la deuxième année.")

# ---------------------------------------------------------------------------
# Contenu par fiche : résumé conservé (avec corrections) + informations extraites
# ---------------------------------------------------------------------------
REPLACE = {
    # Corrections du rapport (formulations du corpus absentes ou inexactes sur la page officielle)
    # Organisation du cursus (page officielle) dans la même phrase que sa durée : une seule durée de 6 ans
    "architecture-iit": [("Cursus de 6 ans menant au Diplôme National d'Architecte.",
                          "Cursus de 6 ans (premier cycle de 2 ans, deuxième cycle de 4 ans) menant au Diplôme "
                          "National d'Architecte.")],
    "mastere-comptabilite-isb": [("Débouchés : Auditeur interne, contrôleur de gestion, expert-comptable.",
                                  "Débouchés : Auditeur interne, contrôleur de gestion, conseiller fiscal, consultant "
                                  "indépendant. Le mastère prépare l'examen national d'expertise comptable ; l'accès aux "
                                  "professions d'expert-comptable et de commissaire aux comptes reste soumis aux "
                                  "conditions propres à leur exercice.")],
    "mastere-audit-interne-isb": [("Débouchés : Auditeur interne, auditeur des SI, Risk Consultant.",
                                   "Débouchés : Auditeur interne, auditeur en système d'information, consultant interne "
                                   "en gestion, conseiller en gestion.")],
    "mastere-marketing-digital-fr-isb": [("50 % d'intégration de l'IA générative dans le cursus",
                                          "plus de 50 % d'intégration de l'intelligence artificielle dans le cursus")],
    "mastere-droit-affaires-co-construit-isb": [("Co-construit avec magistrats et avocats.",
                                                 "Mastère professionnel co-construit en droit des affaires, avec "
                                                 "magistrats et avocats parmi les intervenants. Langue : la page "
                                                 "indique « Anglais » dans son encadré, mais son texte précise que "
                                                 "la formation se déroule en français, avec des enseignements en "
                                                 "arabe et en anglais juridique (à confirmer auprès de l'ISB).")],
    "licence-transport-logistique-isb": [("Économie des transports, banques et assurances, finance comportementale "
                                          "et réseaux de neurones appliqués à la finance.",
                                          "Licence en Sciences Économiques « Transport et Logistique » (titre de la "
                                          "page ISB). Attention : la page officielle liée depuis le catalogue présente "
                                          "un programme d'économie monétaire, financière et bancaire (finance "
                                          "comportementale, réseaux de neurones appliqués à la finance) ; le seul "
                                          "module lié au transport est « Logistique industrielle ». Le contenu exact "
                                          "de la formation est à confirmer auprès de l'ISB.")],
    # Précisions de formulation (vérification du 12/12/2026)
    "mastere-marketing-distribution-relation-client-isb": [
        ("Distribution omnicanale", "Distribution et marketing client multicanal"),
        ("Responsable e-commerce.", "Responsable des ventes à distance et des sites web marchands.")],
    "mastere-management-marketing-agroalimentaire-isb": [
        ("Marketing agroalimentaire, export, traçabilité,", "Marketing agroalimentaire, export,"),
        ("Chef de produit agroalimentaire", "Chef de produit")],
    "master-marketing-digital-anglais-isb": [("Growth Marketer.", "Social Media Manager.")],
    "licence-ressources-humaines-isb": [("gestion prévisionnelle des emplois et compétences",
                                         "management stratégique des RH")],
    "licence-comptabilite-isb": [("concours national de Révision Comptable (CES).",
                                  "concours national de Révision Comptable (via un mastère en comptabilité).")],
    "licence-droit-des-affaires-isb": [("avocat d'affaires.", "avocat d'affaires (selon les conditions d'accès propres "
                                                              "à chaque profession).")],
    "licence-droit-prive-isb": [("Avocat, magistrat, juriste en entreprise.",
                                 "Avocat, magistrat (selon les conditions d'accès propres à chaque profession), juriste "
                                 "en entreprise.")],
    "ingenierie-genie-civil-iit": [("Prérequis : Préparatoire ou Licence Génie Civil.",
                                    "Prérequis : Prépa (MP/PC/PT) ou Licence admise (voir la liste ci-dessous).")],
    "ingenierie-genie-informatique-iit": [("Prérequis : Préparatoire (MP/PC/PT) ou Licence scientifique.",
                                           "Prérequis : Préparatoire ou Licence admise (voir la liste ci-dessous).")],
}

EXTRA: dict[str, list[str]] = {
    "frais-et-conditions-generales-iit": [
        "Frais affichés sur les fiches des filières (non repris sur la page des frais) : Ingénierie Génie Mécanique : "
        "611 DT / 9 mois (national), 234 € / 9 mois (international). Ingénierie Génie Civil : 556 DT / 9 mois "
        "(national), 234 € / 9 mois (international).",
        "Les montants par formation proviennent des fiches de chaque formation ; la page « Procédure et frais "
        "d'inscription » donne les règles générales.",
        "Les nouveaux prix ne s'appliquent qu'aux nouveaux étudiants. La majoration annuelle de 5 % ne s'applique pas "
        "au département Architecture à partir de la 4e année et jusqu'à la 6e année (tarifs stables).",
        "En cas d'abandon en cours d'année, l'étudiant doit payer la totalité des frais de scolarité.",
        "Les étudiants internationaux paient selon le taux de change enregistré au 1er octobre de l'année en cours.",
        "Paiement par virement bancaire au compte de l'IIT (coordonnées sur la page officielle). La politique des "
        "bourses de l'IIT reste en vigueur.",
    ],
    "procedure-admission-ingenierie-iit": [
        "La candidature à toutes les filières d'ingénierie se fait par préinscription en ligne, pour les candidats "
        "tunisiens et internationaux.",
        "Pour chaque filière, la commission fait un premier tri selon les critères d'admission (document PDF des "
        "critères).",
        "Documents à présenter à l'entretien : copies certifiées conformes du bac, des diplômes, des relevés de notes "
        "de chaque année et des attestations de réussite.",
        "Objet de l'entretien : vérifier le champ et le niveau des formations antérieures du candidat.",
    ],
    "bourses-iit": [
        "La bourse n'est valable que pour l'année universitaire en cours.",
        "L'aide sociale et besoins spéciaux est accordée après avis de la commission, selon les modalités et limites "
        "fixées.",
        "Une commission nommée par le Directeur étudie les demandes et établit la liste des bénéficiaires.",
        "Formulation exacte de la page : demandes « présentées après une semaine de la date d'inscription au maximum » "
        "(délai à confirmer auprès de l'IIT).",
    ],
    "criteres-admission-ingenierie-iit-pdf": [
        "Document DC-SC-17 du 17/06/2025.",
        "Génie Civil : avoir un diplôme de préparatoire, ou une licence parmi : " + join(LIC["Génie Civil"]) + ".",
        "Génie Industriel : avoir un diplôme de préparatoire (MP/PC/PT), ou une licence parmi : "
        + join(LIC["Génie Industriel"]) + ".",
        "Génie Mécanique : avoir un diplôme de préparatoire (MP/PC/PT), ou une licence parmi : "
        + join(LIC["Génie Mécanique"]) + ".",
        "Génie des Procédés : avoir un diplôme de préparatoire (MP/PC/PT), ou une licence parmi : "
        + join(LIC["Génie des Procédés"]) + ".",
        "Génie Informatique : avoir un diplôme de préparatoire (MP/PC/PT), ou une licence parmi : "
        + join(LIC["Génie Informatique"]) + ".",
    ],
    "cycle-preparatoire-iit": [FEES_IIT],
    "licence-seier-iit": [
        "Frais international : 167 € / 9 mois. " + FEES_IIT,
        iit_modules("licence-seier-iit"), iit_jobs("licence-seier-iit"),
        "Formation orientée pratique : travaux de laboratoire, projets tutorés, stages en entreprise et PFE.",
    ],
    "licence-mecatronique-iit": [
        "Frais international : 167 € / 9 mois. " + FEES_IIT,
        iit_modules("licence-mecatronique-iit"), iit_jobs("licence-mecatronique-iit"),
        "La formation permet d'intégrer le monde professionnel ou de poursuivre en cycle ingénieur.",
    ],
    **{n: ["Prérequis : BAC (Math, Sciences, Informatique, Économie & Gestion, Technique). Frais : 667 DT / 9 mois "
           "(national), 189 € / 9 mois (international) + droit d'inscription 800 DT. " + FEES_IIT,
           "Langue d'enseignement : parcours dispensés en français ou en anglais.",
           iit_modules(n), iit_jobs(n),
           "Passerelle vers le cycle ingénieur Génie Informatique accrédité EURO-INF Master."]
       for n in ("licence-reseaux-cybersecurite-iit", "licence-systemes-embarques-iot-iit", "licence-big-data-iit",
                 "licence-genie-logiciel-iit")},
    "licence-informatique-presentation-generale-iit": [
        "Frais international : 189 € / 9 mois ; droit d'inscription 800 € pour les internationaux. " + FEES_IIT,
        "L'IIT propose aussi deux licences technologiques : Systèmes Électriques Intelligents & Énergies Renouvelables, "
        "et Mécatronique & Systèmes Intelligents.",
    ],
    "ingenierie-genie-informatique-iit": [
        "Frais international : 234 € / 9 mois. " + FEES_IIT,
        "Langue d'enseignement : français et anglais.",
        "Diplôme habilité par le ministère de l'Enseignement supérieur depuis 2012 ; accréditation ASIIN (label "
        "Euro-Inf niveau Master) depuis 2020.",
        "Métiers GLID : développeur logiciel, architecte logiciel, analyste en informatique décisionnelle, analyste de "
        "données, ingénieur Big Data, ingénieur DevOps, chef de projet informatique. Métiers ARSI : administrateur "
        "systèmes et réseaux, ingénieur réseaux, ingénieur cybersécurité, ingénieur Cloud, ingénieur DevSecOps, "
        "auditeur sécurité des SI, analyste SOC, testeur d'intrusion. Métiers SDIA : data scientist, ingénieur en "
        "apprentissage automatique, ingénieur IA, ingénieur données, ingénieur en vision par ordinateur, ingénieur "
        "MLOps.",
        pdf_prereq("Génie Informatique"),
    ],
    "ingenierie-genie-procedes-iit": [
        "Frais international : 234 € / 9 mois. " + FEES_IIT,
        "Secteurs cités par la page : chimie et pharmaceutique, industrie électrique, industrie alimentaire, plastiques, "
        "industrie pétrolière, eau et assainissement, énergie, textiles, valorisation des déchets.",
        pdf_prereq("Génie des Procédés"),
    ],
    "ingenierie-genie-industriel-iit": [
        "Frais international : 234 € / 9 mois. " + FEES_IIT,
        "Métiers cités par la page : ingénieur méthodes et procédés, ingénieur qualité, ingénieur production, ingénieur "
        "amélioration continue (Lean, Six Sigma), ingénieur logistique, ingénieur planification, responsable supply "
        "chain, ingénieur organisation hospitalière, consultant en organisation industrielle, chef de projet "
        "digitalisation industrielle, ingénieur optimisation énergétique.",
        pdf_prereq("Génie Industriel"),
    ],
    "ingenierie-genie-mecanique-iit": [
        "Frais : 611 DT / 9 mois (national), 234 € / 9 mois (international) + droit d'inscription 800 DT. " + FEES_IIT,
        "Métiers cités par la page : ingénieur en maintenance, ingénieur de production, ingénieur bureau d'études ou "
        "contrôle, ingénieur des matériaux, ingénieur en mécatronique, ingénieur R&D, ingénieur en construction "
        "métallique, ingénieur en gestion de projet, ingénieur énergie.",
        pdf_prereq("Génie Mécanique"),
    ],
    "ingenierie-genie-civil-iit": [
        "Frais : 556 DT / 9 mois (national), 234 € / 9 mois (international) + droit d'inscription 800 DT. " + FEES_IIT,
        "Langue de formation : français.",
        "Domaines d'exercice cités par la page : gestion de la construction et de projets, structures (bâtiments, ponts, "
        "barrages), environnement, urbanisme, transports, hydraulique, géotechnique, bureaux d'études, secteur public, "
        "recherche et développement.",
        pdf_prereq("Génie Civil", mpcpt=False),
        "Remarque : la liste de licences affichée sur la page web Génie Civil reprend celle du Génie Industriel ; la "
        "liste ci-dessus est celle du document PDF officiel des critères d'admission.",
    ],
    "architecture-iit": [
        "Frais international : 278 € / 9 mois. Tarifs stables de la 4e à la 6e année.",
        "Formation assurée par le département « International School of Architecture (ISA) », agréée par le ministère "
        "de l'Enseignement supérieur ; stages, séminaires et voyages d'étude.",
        "Dossier de candidature : copie de la CIN ou du passeport, copie du diplôme du baccalauréat, relevé de notes de "
        "l'année du bac, 3 enveloppes, 3 photos et règlement intérieur signé.",
    ],
    "admission-et-preinscription-isb": [
        "Les informations du formulaire sont confidentielles et protégées.",
        "Contact ISB : téléphone 74 248 222 et 70 282 610, e-mail info@isb.ens.tn, campus Technopôle, Route de Tunis "
        "Km 10, Cité El Ons, Sfax.",
        "Frais de scolarité ISB : non publiés sur le site officiel isb.tn.",
    ],
    "licence-business-administration-isb": [
        "Conditions d'admission : baccalauréat, bons résultats et bon niveau en anglais et en mathématiques ; admission "
        "soumise à la Commission d'admission du premier cycle.",
        "Unité Business Administration accréditée IACBE. Échanges universitaires possibles auprès d'établissements "
        "partenaires (sélection selon les résultats et le niveau de langue).",
    ],
    "licence-business-intelligence-isb": [
        "Conditions d'admission : baccalauréat, bon niveau en mathématiques et en anglais ; admission soumise à la "
        "Commission d'admission du premier cycle.",
        "Certifications préparées : PCEP Python, NVIDIA Generative AI, Microsoft Power BI PL-300.",
        "Poursuite d'études possible en cycle ingénieur ou en master.",
    ],
    "licence-business-economics-isb": ["Durée : trois années universitaires."],
    "licence-droit-des-affaires-isb": ["Durée : trois ans."],
    "licence-droit-prive-isb": ["Durée : trois ans."],
    "master-mba-isb": [
        "Dossier : CV détaillé, relevés de notes, diplômes, expériences, références et stages ; demande examinée par un "
        "comité d'universitaires et de professionnels.",
    ],
    "master-science-finance-isb": [
        "Admission : examen du dossier par la commission du mastère puis entretien de sélection.",
        "Partenaires de mobilité : IDRAC, YSCHOOLS, ICD, American Business School, CEFAM, EPSI, WIS ; deuxième année "
        "possible en France (ESC Clermont, Montpellier Business School, Collège de Paris) selon les conditions de chaque "
        "établissement.",
    ],
    "master-marketing-digital-anglais-isb": [
        "Admission : licence ou maîtrise en gestion ou en ingénierie (ou équivalent), maîtrise du français et de "
        "l'anglais, examen du dossier par un comité d'universitaires et de professionnels et entretien de sélection.",
    ],
    "mastere-marketing-digital-fr-isb": [
        "Admission : licence ou maîtrise en gestion ou en ingénierie (ou équivalent), maîtrise du français et de "
        "l'anglais, examen du dossier par un comité d'universitaires et de professionnels et entretien de sélection.",
    ],
    "mastere-comptabilite-isb": [
        "Admission : licence en comptabilité, examen du dossier par la commission du mastère puis entretien de "
        "sélection.",
    ],
    "mastere-finance-entreprise-isb": [
        "Intitulé complet : Mastère professionnel en finance d'entreprise et ingénierie financière, option finance "
        "digitale. Durée : 2 ans.",
        "Admission : licence ou maîtrise en gestion, finance ou comptabilité (ou équivalent), examen du dossier par la "
        "commission du mastère puis entretien de sélection.",
        "Mobilité : partenaires IDRAC, YSCHOOLS, ICD, American Business School, CEFAM, EPSI, WIS ; deuxième année possible "
        "en France (ESC Clermont, Montpellier Business School, Collège de Paris) selon les conditions de chaque "
        "établissement.",
    ],
    "mastere-droit-affaires-co-construit-isb": [
        "Admission : licence en droit privé, droit public, gestion ou économie ; critères pédagogiques et entretien de "
        "sélection ; accès possible en deuxième année après une première année de mastère équivalente.",
        "Autres certifications préparées : Contract Management, arbitrage et médiation, anglais juridique.",
    ],
    "mastere-marketing-distribution-relation-client-isb": [
        "Public visé : cadres de haut potentiel de tout horizon.",
    ],
}

# Pages officielles absentes de l'ancien corpus (liées depuis les menus des sites)
NEW_DOCS = [
    {
        "document_id": "licence-gestion-isb", "etablissement": "ISB", "niveau": "licence",
        "formation": "Licence Nationale en Gestion", "type": "programme", "langue_formation": "FR", "credits": 180,
        "duree": 3,
        "source_url": "https://isb.tn/lng/",
        "content": "Licence Nationale en Gestion (ISB), accessible après le baccalauréat. Durée : 3 ans. Crédits : 180 "
                   "crédits. Langue d'enseignement : français. Date limite d'inscription : 15 septembre. Parcours : "
                   "Comptabilité dès la deuxième année, ou tronc commun puis spécialisation en troisième année en "
                   "Finance, Marketing, Management ou Gestion des Ressources Humaines (GRH). Débouchés : assistant "
                   "comptable, analyste financier junior, assistant marketing, chargé de recrutement, assistant manager. "
                   "Admission : baccalauréat ; démarches, documents requis et calendrier auprès du service d'admission. "
                   "Mobilité internationale possible selon les partenariats (conditions à vérifier auprès du service "
                   "international).",
    },
    {
        "document_id": "mastere-industrie-4-0-iit", "etablissement": "IIT", "niveau": "master",
        "formation": "Mastère Industrie 4.0", "type": "programme", "contact": "wafa.benmesmia@iit.ens.tn",
        "source_url": "https://iit.tn/mastere/",
        "content": "Mastère Industrie 4.0 (IIT) : former des experts en informatique et nouvelles technologies pour les "
                   "usines du futur (IoT, systèmes cyber-physiques, réalité virtuelle et augmentée, cloud computing, "
                   "Big Data, informatique cognitive). Prérequis : Licence. Frais : 556 DT / 9 mois (national), 234 € / "
                   "9 mois (international). Points forts : implication des industries partenaires, programme issu d'un "
                   "besoin industriel, pédagogie active, FABLAB équipé et FABLAB mobile. Débouchés : responsable de la "
                   "transformation digitale, expert en sécurité des systèmes d'information, designer industriel, "
                   "conducteur d'installation automatisée ou robotisée, facilitateur de FabLab, développeur de logiciels "
                   "de réalité augmentée ou de simulation en réalité virtuelle. La page ne donne ni la durée ni la "
                   "liste des modules.",
    },
    {
        "document_id": "contact-et-inscription-iit", "etablissement": "IIT", "type": "contact / admission",
        "contact": "info@iit.tn",
        "source_url": "https://iit.tn/contact-3/",
        "content": "Contact IIT : e-mail info@iit.tn ; téléphones (+216) 74 46 50 20 (page contact) et (+216) 70 28 26 00 "
                   "(pied de page du site). Adresses : Route de Tunis km 10, Technopole El Ons, Sfax ; Route Mharza km "
                   "1,5, Sfax. Inscription : le dépôt d'une demande d'admission se fait par le formulaire de "
                   "préinscription en ligne du site ; la demande est étudiée par une commission pédagogique.",
    },
]


def build() -> list[dict]:
    old = json.loads(OLD.read_text(encoding="utf-8"))
    out = []
    for d in old:
        d = dict(d)
        doc_id = d["document_id"]
        content = d["content"]
        for a, b in REPLACE.get(doc_id, []):
            if a not in content:
                raise SystemExit(f"{doc_id} : texte à corriger introuvable : {a!r}")
            content = content.replace(a, b)
        parts = [content]
        if d["etablissement"] == "ISB":
            parts.append(isb_box(doc_id))
        parts += EXTRA.get(doc_id, [])
        if d["etablissement"] == "ISB":
            parts.append(plan_text(doc_id))
            parts.append(isb_jobs(doc_id))
        d["content"] = " ".join(p.strip() for p in parts if p and p.strip())
        d["date_collecte"] = DATE
        d["statut_extraction"] = EXTRACTION
        out.append(d)
    for n in NEW_DOCS:
        out.append({**n, "date_collecte": DATE, "statut_verification": "non_verifie", "statut_extraction": EXTRACTION})
    return out


def to_markdown(corpus: list[dict]) -> str:
    old = (OLD.parent / "corpus_rag_iit_isb.md").read_text(encoding="utf-8")
    rules = old[old.index("## Règles d'utilisation"):old.index("## Documents IIT")].strip().rstrip("-").strip()
    lines = ["# CORPUS RAG — IIT & ISB (Sfax)", "",
             "> **Projet :** SmartCampus AI — Orientation universitaire  ",
             "> **Sources officielles :** [https://iit.tn/](https://iit.tn/) · [https://isb.tn/](https://isb.tn/)  ",
             f"> **Date de collecte :** {DATE} (instantané : data/sources_officielles/{DATE}/)  ",
             "> **Version de préparation :** 2.0 (texte ré-extrait des pages officielles ; "
             "script : scripts/build_corpus_officiel.py ; version 1.0 dans backups/corpus_avant_reextraction_20261212/)  ",
             "", "---", "", rules, "", "---", ""]
    for inst, title in (("IIT", "Documents IIT (Institut International de Technologie)"),
                        ("ISB", "Documents ISB (International School of Business)")):
        lines += [f"## {title}", ""]
        for d in corpus:
            if d["etablissement"] != inst:
                continue
            lines += [f"### DOCUMENT : {d['document_id']}", f"- **document_id** : `{d['document_id']}`",
                      f"- **source_url** : {d['source_url']}", f"- **type** : {d.get('type', '')}",
                      f"- **statut_verification** : `{d.get('statut_verification')}` — "
                      f"**statut_extraction** : `{d.get('statut_extraction')}`"]
            for k in ("formation", "niveau", "langue_formation", "credits", "duree", "contact"):
                if d.get(k) not in (None, ""):
                    lines.append(f"- **{k}** : {d[k]}")
            lines += ["", d["content"], ""]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    corpus = build()
    if "--check" in sys.argv:
        for d in corpus:
            print(f"--- {d['document_id']} ({len(d['content'])} car.)\n{d['content']}\n")
    else:
        OUT.write_text(json.dumps(corpus, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        OUT_MD.write_text(to_markdown(corpus), encoding="utf-8")
        print(f"{len(corpus)} documents écrits dans {OUT} et {OUT_MD}")
