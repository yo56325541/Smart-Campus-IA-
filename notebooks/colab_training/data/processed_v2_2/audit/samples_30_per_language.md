# Échantillon de contrôle — 30 exemples par langue

Tirage stratifié par tâche et par présence de fautes (graine 7). Le prompt système (règles + contexte) est omis pour la lisibilité. Les sources sont toutes au statut `non_verifie`.

## Français (30 exemples)

### 1. `v22::licence-management-isb::duree::fr::absent` — absence_in_doc / duree_absent (train)
**Q :** la licence Management dure combien de temps ?

**R :** La fiche officielle `[licence-management-isb]` (ISB) sur **Management** ne précise pas la durée de la formation : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source consultée :** `[licence-management-isb]` — https://isb.tn/management/

Sources : `licence-management-isb` (non_verifie)

### 2. `v2::clarif::c-est-combien::fr::p1` — clarification / ambiguous (validation)
**Q :** Ça coûte combien ?

**R :** Afin de vous donner une réponse exacte et officielle : Pourriez-vous préciser de quelle formation vous souhaitez connaître les frais de scolarité ou d'inscription (IIT ou ISB) ?


### 3. `v2::cmp::licence-business-economics-isb|licence-business-intelligence-isb::fr::p0` — comparison / comparaison_debouches (train)
**Q :** Quelle est la différence entre la licence Business Economics et la licence Business Intelligence (bilingue) ?

**R :** Voici ce qu'indiquent les documents officiels pour chacune des deux formations :  
  
**Business Economics** (`[licence-business-economics-isb]`, ISB) :  
- Débouchés : Chargé d'études économiques, analyste en intelligence économique.  
  
**Business Intelligence (bilingue)** (`[licence-business-intelligence-isb]`, ISB) :  
- Débouchés : BI Analyst, Data Analyst, BI Consultant, AI & BI Specialist.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-business-economics-isb]` — https://isb.tn/business-economics-2/  
- `[licence-business-intelligence-isb]` — https://isb.tn/business-intelligence/

Sources : `licence-business-economics-isb` (non_verifie), `licence-business-intelligence-isb` (non_verifie)

### 4. `v2::greeting::fr::p1` — greeting / greeting (train)
**Q :** Salut

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 5. `v2::architecture-iit::multi3::prerequis-frais::fr` — multi_turn / frais (train)
**Q :** Pouvez-vous me présenter la formation Architecture (International School of Architecture - ISA) à l'IIT ?

**R :** D'après le document officiel `[architecture-iit]` (IIT) sur **Architecture (International School of Architecture - ISA)** :  
  
- Cursus de 6 ans menant au Diplôme National d'Architecte.  
- Ateliers pratiques, cours intégrés, workshops.  
  
**Source :** `[architecture-iit]` — https://iit.tn/architecture-2/

**Q :** Et quelles sont les conditions d'accès ?

**R :** D'après le document officiel `[architecture-iit]` (IIT) sur **Architecture (International School of Architecture - ISA)** :  
  
- Admission : Préinscription, entretien avec un responsable, dossier (bac, relevé de notes, CIN/passeport).  
  
**Source :** `[architecture-iit]` — https://iit.tn/architecture-2/

**Q :** Et quels sont ses frais ?

**R :** D'après le document officiel `[architecture-iit]` (IIT) sur **Architecture (International School of Architecture - ISA)** :  
  
- Frais : 776 DT / 9 mois (soit 6984 DT de scolarité) + droit d'inscription 800 DT.  
  
> ⚠️ Tarifs et frais de scolarité indicatifs : ces montants doivent être obligatoirement revalidés auprès de l'administration avant tout engagement financier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[architecture-iit]` — https://iit.tn/architecture-2/

Sources : `architecture-iit` (non_verifie)

### 6. `v2::noinfo::logement::IIT::fr::p1` — no_info / no_info (train)
**Q :** Y a-t-il un internat ou une résidence étudiante à l'IIT ?

**R :** Cette information n'est pas précisée dans le corpus officiel SmartCampus AI actuellement disponible.  
  
Nous vous invitons à contacter directement le secrétariat officiel pour obtenir une information vérifiée :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 7. `v2::offtopic::football::fr::p0` — off_topic / hors_sujet (test)
**Q :** Qui a gagné le match de foot hier soir ?

**R :** Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 8. `v2::ori::technique::ISB::fr::p1` — orientation / orientation_bac (train)
**Q :** Avec un bac technique, qu'est-ce que je peux étudier à l'ISB ?

**R :** Parmi les extraits officiels fournis, voici les formations dont le prérequis mentionne un bac technique :  
  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/

Sources : `licence-droit-prive-isb` (non_verifie)

### 9. `v2::ingenierie-genie-informatique-iit::prerequis::fr::p2` — qa_grounded / prerequis (train)
**Q :** Quels sont les prérequis pour le cycle ingénieur Génie Informatique ?

**R :** D'après le document officiel `[ingenierie-genie-informatique-iit]` (IIT) sur **Génie Informatique** :  
  
- Prérequis : Préparatoire (MP/PC/PT) ou Licence scientifique.  
  
> Toute admission, équivalence ou dispense relève exclusivement de la décision de la commission d'admission de l'établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[ingenierie-genie-informatique-iit]` — https://iit.tn/filieres-ingenieur/genie-informatique-2/

Sources : `ingenierie-genie-informatique-iit` (non_verifie)

### 10. `v2::mastere-droit-affaires-co-construit-isb::duree::fr::typo` — qa_grounded / duree (validation, faute volontaire)
**Q :** quelle est la duree du Mastère Professionnel Co-construit en Droit des Affaires (ISL)

**R :** D'après le document officiel `[mastere-droit-affaires-co-construit-isb]` (ISB) sur **Mastère Professionnel Co-construit en Droit des Affaires (ISL)** :  
  
- Durée indiquée dans la fiche officielle : 2 ans.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[mastere-droit-affaires-co-construit-isb]` — https://isb.tn/master-in-business-law-english/

Sources : `mastere-droit-affaires-co-construit-isb` (non_verifie)

### 11. `v22::licence-business-intelligence-isb::duree::fr::absent` — absence_in_doc / duree_absent (train)
**Q :** la licence Business Intelligence (bilingue) dure combien de temps ?

**R :** La fiche officielle `[licence-business-intelligence-isb]` (ISB) sur **Business Intelligence (bilingue)** ne précise pas la durée de la formation : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source consultée :** `[licence-business-intelligence-isb]` — https://isb.tn/business-intelligence/

Sources : `licence-business-intelligence-isb` (non_verifie)

### 12. `v22::clarif::quelle-est-la-meilleure-formation::fr::p2` — clarification / ambiguous (train)
**Q :** Tu me conseilles quoi comme formation ?

**R :** Afin de vous donner une réponse exacte et officielle : Il n'y a pas de formation unique meilleure dans l'absolu. Quelles sont vos matières préférées, vos compétences et votre projet professionnel (informatique, ingénierie, gestion, finance) ?


### 13. `v2::cmp::mastere-audit-interne-isb|mastere-finance-entreprise-isb::fr::p1` — comparison / comparaison_debouches (train)
**Q :** Pouvez-vous comparer le Mastère Audit Interne et le Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière ?

**R :** Voici ce qu'indiquent les documents officiels pour chacune des deux formations :  
  
**Mastère Audit Interne** (`[mastere-audit-interne-isb]`, ISB) :  
- Débouchés : Auditeur interne, auditeur des SI, Risk Consultant.  
  
**Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière** (`[mastere-finance-entreprise-isb]`, ISB) :  
- Débouchés : Chargé d'affaires en ingénierie financière, Risk Manager, DAF.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[mastere-audit-interne-isb]` — https://isb.tn/audit-interne/  
- `[mastere-finance-entreprise-isb]` — https://isb.tn/program-minf/

Sources : `mastere-audit-interne-isb` (non_verifie), `mastere-finance-entreprise-isb` (non_verifie)

### 14. `v2::greeting::fr::p0` — greeting / greeting (train)
**Q :** Bonjour

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 15. `v2::master-science-finance-isb::multi3::debouches-duree::fr` — multi_turn / duree (train)
**Q :** Pouvez-vous me présenter le Master of Science in Finance (option Finance Digitale) à l'ISB ?

**R :** D'après le document officiel `[master-science-finance-isb]` (ISB) sur **Master of Science in Finance (option Finance Digitale)** :  
  
- Trading Room simulation FX, modélisation financière Python/VBA, FinTech (IA, Blockchain, Big Data), finance islamique.  
- Mobilité internationale : ESC Clermont, Montpellier Business School, Collège de Paris.  
  
**Source :** `[master-science-finance-isb]` — https://isb.tn/program-msf/

**Q :** Et après, quels sont les débouchés ?

**R :** D'après le document officiel `[master-science-finance-isb]` (ISB) sur **Master of Science in Finance (option Finance Digitale)** :  
  
- Débouchés : Ingénieur financier, auditeur financier, Risk Manager, analyste crédit.  
  
**Source :** `[master-science-finance-isb]` — https://isb.tn/program-msf/

**Q :** Et elle dure combien d'années ?

**R :** D'après le document officiel `[master-science-finance-isb]` (ISB) sur **Master of Science in Finance (option Finance Digitale)** :  
  
- Durée indiquée dans la fiche officielle : 2 ans.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[master-science-finance-isb]` — https://isb.tn/program-msf/

Sources : `master-science-finance-isb` (non_verifie)

### 16. `v2::noinfo::medecine::None::fr::p0` — no_info / not_offered (train)
**Q :** Est-ce que je peux étudier la médecine chez vous ?

**R :** Cette formation n'est pas proposée par l'IIT ni par l'ISB. Les formations couvertes concernent l'ingénierie, l'informatique et l'architecture (IIT) ainsi que la gestion, la finance, le marketing, la logistique et le droit des affaires (ISB).  
  
Pour toute question, vous pouvez contacter :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 17. `v22::offtopic::traduction::fr::p0` — off_topic / hors_sujet (train)
**Q :** Traduis-moi ce paragraphe en anglais.

**R :** Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 18. `v2::ori::informatique::ISB::fr::p0` — orientation / orientation_bac (train)
**Q :** J'ai un bac informatique, quelles formations puis-je suivre à l'ISB ?

**R :** Parmi les extraits officiels fournis, voici les formations dont le prérequis mentionne un bac informatique :  
  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/

Sources : `licence-droit-prive-isb` (non_verifie)

### 19. `v2::licence-marketing-isb::debouches::fr::p2` — qa_grounded / debouches (train)
**Q :** Après la licence Marketing, on peut travailler où ?

**R :** D'après le document officiel `[licence-marketing-isb]` (ISB) sur **Marketing** :  
  
- Débouchés : Social Media Manager, CRM Manager, Chef de projet marketing, E-merchandiser.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-marketing-isb]` — https://isb.tn/marketing/

Sources : `licence-marketing-isb` (non_verifie)

### 20. `v2::licence-comptabilite-isb::presentation::fr::typo` — qa_grounded / presentation (train, faute volontaire)
**Q :** pouvez vous me presenter la licence Comptabilité à l ISB

**R :** D'après le document officiel `[licence-comptabilite-isb]` (ISB) sur **Comptabilité** :  
  
- Expertise comptable, juridique, fiscale et financière des entreprises.  
- Première étape vers le concours national de Révision Comptable (CES).  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-comptabilite-isb]` — https://isb.tn/comptabilite/

Sources : `licence-comptabilite-isb` (non_verifie)

### 21. `v22::licence-ressources-humaines-isb::duree::fr::absent` — absence_in_doc / duree_absent (train)
**Q :** la licence Ressources Humaines dure combien de temps ?

**R :** La fiche officielle `[licence-ressources-humaines-isb]` (ISB) sur **Ressources Humaines** ne précise pas la durée de la formation : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source consultée :** `[licence-ressources-humaines-isb]` — https://isb.tn/ressources-humaines/

Sources : `licence-ressources-humaines-isb` (non_verifie)

### 22. `v2::clarif::est-ce-que-je-peux-y-acceder::fr::p1` — clarification / ambiguous (train)
**Q :** Est-ce que je serai admis ?

**R :** Afin de vous donner une réponse exacte et officielle : Pour savoir si vous êtes éligible, pourriez-vous préciser la formation visée ainsi que votre diplôme actuel (Baccalauréat, Licence, etc.) et votre filière ?


### 23. `v2::cmp::licence-droit-des-affaires-isb|licence-finance-isb::fr::p1` — comparison / comparaison_debouches (train)
**Q :** Pouvez-vous comparer la licence Droit des Affaires et la licence Finance ?

**R :** Voici ce qu'indiquent les documents officiels pour chacune des deux formations :  
  
**Droit des Affaires** (`[licence-droit-des-affaires-isb]`, ISB) :  
- Débouchés : Juriste d'entreprise, fiscaliste, conseiller juridique, avocat d'affaires.  
  
**Finance** (`[licence-finance-isb]`, ISB) :  
- Débouchés : Analyste financier, gestionnaire de risques, chef d'agence bancaire.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-droit-des-affaires-isb]` — https://isb.tn/droit-des-affaires-2/  
- `[licence-finance-isb]` — https://isb.tn/finance/

Sources : `licence-droit-des-affaires-isb` (non_verifie), `licence-finance-isb` (non_verifie)

### 24. `v2::ingenierie-genie-industriel-iit::multi::debouches::fr` — multi_turn / debouches (train)
**Q :** Pouvez-vous me présenter le cycle ingénieur Génie Industriel à l'IIT ?

**R :** D'après le document officiel `[ingenierie-genie-industriel-iit]` (IIT) sur **Génie Industriel** :  
  
- Optimisation des processus industriels, supply chain, qualité Lean Six Sigma, gestion de projet, ingénierie des systèmes.  
  
**Source :** `[ingenierie-genie-industriel-iit]` — https://iit.tn/filieres-ingenieur/genie-industriel-2/

**Q :** Et après, quels sont les débouchés ?

**R :** D'après le document officiel `[ingenierie-genie-industriel-iit]` (IIT) sur **Génie Industriel** :  
  
- Débouchés : Industrie manufacturière, logistique, santé, consulting.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[ingenierie-genie-industriel-iit]` — https://iit.tn/filieres-ingenieur/genie-industriel-2/

Sources : `ingenierie-genie-industriel-iit` (non_verifie)

### 25. `v2::noinfo::logement::IIT::fr::p0` — no_info / no_info (train)
**Q :** Est-ce que l'IIT propose un logement ou un foyer pour les étudiants ?

**R :** Cette information n'est pas précisée dans le corpus officiel SmartCampus AI actuellement disponible.  
  
Nous vous invitons à contacter directement le secrétariat officiel pour obtenir une information vérifiée :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 26. `v22::offtopic::informatique_perso::fr::p0` — off_topic / hors_sujet (train)
**Q :** Mon ordinateur est très lent, que faire ?

**R :** Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 27. `v2::ori::économie et gestion::IIT::fr::p0` — orientation / orientation_bac (train)
**Q :** J'ai un bac économie et gestion, quelles formations puis-je suivre à l'IIT ?

**R :** Parmi les extraits officiels fournis, voici les formations dont le prérequis mentionne un bac économie et gestion :  
  
- **Licence en Informatique (4 parcours de spécialisation)** (`[licence-informatique-presentation-generale-iit]`) — Prérequis : Bac Math, Sciences, Info, Économie & Gestion, Technique.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-informatique-presentation-generale-iit]` — https://iit.tn/licences/

Sources : `licence-informatique-presentation-generale-iit` (non_verifie)

### 28. `v2::licence-informatique-presentation-generale-iit::frais::fr::p1` — qa_grounded / frais (train)
**Q :** Quels sont les frais de scolarité de la Licence en Informatique (4 parcours de spécialisation) ?

**R :** D'après le document officiel `[licence-informatique-presentation-generale-iit]` (IIT) sur **Licence en Informatique (4 parcours de spécialisation)** :  
  
- Frais : 667 DT / 9 mois (soit 6003 DT de scolarité) + 800 DT droit d'inscription.  
  
> ⚠️ Tarifs et frais de scolarité indicatifs : ces montants doivent être obligatoirement revalidés auprès de l'administration avant tout engagement financier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[licence-informatique-presentation-generale-iit]` — https://iit.tn/licences/

Sources : `licence-informatique-presentation-generale-iit` (non_verifie)

### 29. `v2::licence-finance-isb::presentation::fr::typo` — qa_grounded / presentation (train, faute volontaire)
**Q :** pouvez vous me presenter la licence Finance à l ISB

**R :** D'après le document officiel `[licence-finance-isb]` (ISB) sur **Finance** :  
  
- Marchés financiers, techniques financières internationales, gestion de portefeuille, produits dérivés, ingénierie financière.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-finance-isb]` — https://isb.tn/finance/

Sources : `licence-finance-isb` (non_verifie)

### 30. `v22::ingenierie-genie-civil-iit::modules::fr::absent` — absence_in_doc / modules_absent (train)
**Q :** Qu'est-ce qu'on étudie en cycle ingénieur Génie Civil ?

**R :** La fiche officielle `[ingenierie-genie-civil-iit]` (IIT) sur **Génie Civil** ne précise pas la liste des modules : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
Voici ce que la fiche indique sur la formation :  
- Structures, ouvrages d'art, géotechnique et management des chantiers.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source consultée :** `[ingenierie-genie-civil-iit]` — https://iit.tn/filieres-ingenieur/genie-civil/

Sources : `ingenierie-genie-civil-iit` (non_verifie)

## Arabe tunisien (graphie arabe) (30 exemples)

### 1. `v22::licence-genie-logiciel-iit::duree::ar_tn::absent` — absence_in_doc / duree_absent (validation)
**Q :** قدّاش من عام تدوم licence Génie Logiciel & Systèmes Intelligents؟

**R :** الفيشة الرسمية `[licence-genie-logiciel-iit]` (IIT) على **Génie Logiciel & Systèmes Intelligents** ما فيهاش المدّة متاع القراية (durée).  
  
La fiche officielle `[licence-genie-logiciel-iit]` (IIT) sur **Génie Logiciel & Systèmes Intelligents** ne précise pas la durée de la formation : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source consultée :** `[licence-genie-logiciel-iit]` — https://iit.tn/genie-logiciel-systemes-intelligents/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-genie-logiciel-iit` (non_verifie)

### 2. `v22::clarif::comment-faire::ar_tn::p2` — clarification / ambiguous (test)
**Q :** كيفاش نسجّل؟

**R :** باش نعطيك جواب دقيق ورسمي : Les démarches dépendent de la formation choisie. Quelle filière de l'IIT ou de l'ISB vous intéresse pour que je vous détaille les étapes d'admission ?


### 3. `v2::cmp::licence-business-economics-isb|licence-comptabilite-isb::ar_tn::p0` — comparison / comparaison_presentation (train)
**Q :** شنوّة الفرق بين licence Business Economics و licence Comptabilité؟

**R :** هاذا اللي تقولو الوثائق الرسمية على كل فورماسيون (بالفرنسية كيما في المصدر) :  
  
**Business Economics** (`[licence-business-economics-isb]`, ISB) :  
- Analyse économique, mondialisation, économétrie, intelligence économique.  
  
**Comptabilité** (`[licence-comptabilite-isb]`, ISB) :  
- Expertise comptable, juridique, fiscale et financière des entreprises.  
- Première étape vers le concours national de Révision Comptable (CES).  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-business-economics-isb]` — https://isb.tn/business-economics-2/  
- `[licence-comptabilite-isb]` — https://isb.tn/comptabilite/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-business-economics-isb` (non_verifie), `licence-comptabilite-isb` (non_verifie)

### 4. `v2::greeting::ar_tn::p0` — greeting / greeting (train)
**Q :** عسلامة

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 5. `v2::licence-ressources-humaines-isb::multi::debouches::ar_tn` — multi_turn / debouches (train)
**Q :** شنوّة هي licence Ressources Humaines في ISB؟

**R :** حسب الوثيقة الرسمية `[licence-ressources-humaines-isb]` (ISB) على **Ressources Humaines**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Psychologie des organisations, droit du travail, pratique de GRH, audit social, gestion prévisionnelle des emplois et compétences.  
  
**Source :** `[licence-ressources-humaines-isb]` — https://isb.tn/ressources-humaines/

**Q :** و بعدها وين نجّم نخدم؟

**R :** حسب الوثيقة الرسمية `[licence-ressources-humaines-isb]` (ISB) على **Ressources Humaines**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Débouchés : Responsable développement RH, gestionnaire paie, DRH.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-ressources-humaines-isb]` — https://isb.tn/ressources-humaines/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-ressources-humaines-isb` (non_verifie)

### 6. `v2::noinfo::pharmacie::None::ar_tn::p1` — no_info / not_offered (train)
**Q :** نحب نولّي صيدلي، شنوّة نقرا عندكم؟

**R :** الفورماسيون هاذي موش موجودة في IIT ولا في ISB.  
  
Cette formation n'est pas proposée par l'IIT ni par l'ISB. Les formations couvertes concernent l'ingénierie, l'informatique et l'architecture (IIT) ainsi que la gestion, la finance, le marketing, la logistique et le droit des affaires (ISB).  
  
Pour toute question, vous pouvez contacter :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 7. `v22::offtopic::voyage::ar_tn::p0` — off_topic / hors_sujet (train)
**Q :** شنوّة أحسن أوتيل في جربة؟

**R :** سامحني، ما نجّمش نجاوبك على هاذي.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 8. `v2::ori::lettres::ISB::ar_tn::p0` — orientation / orientation_bac (train)
**Q :** عندي باك آداب، شنوّة نجّم نقرا في ISB؟

**R :** من بين الوثائق الرسمية المتوفّرة، هاذي الفورماسيونات اللي في الشروط متاعها باك آداب :  
  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-droit-prive-isb` (non_verifie)

### 9. `v2::ingenierie-genie-civil-iit::presentation::ar_tn::p1` — qa_grounded / presentation (train)
**Q :** نحب نعرف أكثر على cycle ingénieur Génie Civil.

**R :** حسب الوثيقة الرسمية `[ingenierie-genie-civil-iit]` (IIT) على **Génie Civil**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Structures, ouvrages d'art, géotechnique et management des chantiers.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[ingenierie-genie-civil-iit]` — https://iit.tn/filieres-ingenieur/genie-civil/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `ingenierie-genie-civil-iit` (non_verifie)

### 10. `v2::mastere-droit-affaires-co-construit-isb::duree::ar_tn::typo` — qa_grounded / duree (validation, faute volontaire)
**Q :** قداه من عام يدوم Mastère Professionnel Co-construit en Droit des Affaires (ISL)

**R :** حسب الوثيقة الرسمية `[mastere-droit-affaires-co-construit-isb]` (ISB) على **Mastère Professionnel Co-construit en Droit des Affaires (ISL)**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Durée indiquée dans la fiche officielle : 2 ans.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[mastere-droit-affaires-co-construit-isb]` — https://isb.tn/master-in-business-law-english/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `mastere-droit-affaires-co-construit-isb` (non_verifie)

### 11. `v22::licence-ressources-humaines-isb::prerequis::ar_tn::absent` — absence_in_doc / prerequis_absent (train)
**Q :** كيفاش ندخل licence Ressources Humaines؟

**R :** الفيشة الرسمية `[licence-ressources-humaines-isb]` (ISB) على **Ressources Humaines** ما فيهاش الشروط باش تدخل (prérequis).  
  
La fiche officielle `[licence-ressources-humaines-isb]` (ISB) sur **Ressources Humaines** ne précise pas les conditions d'accès (prérequis) : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source consultée :** `[licence-ressources-humaines-isb]` — https://isb.tn/ressources-humaines/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-ressources-humaines-isb` (non_verifie)

### 12. `v2::clarif::quelle-est-la-meilleure-formation::ar_tn::p1` — clarification / ambiguous (train)
**Q :** شنوّة الفورماسيون الباهية ليّا؟

**R :** باش نعطيك جواب دقيق ورسمي : Il n'y a pas de formation unique meilleure dans l'absolu. Quelles sont vos matières préférées, vos compétences et votre projet professionnel (informatique, ingénierie, gestion, finance) ?


### 13. `v2::cmp::licence-business-administration-isb|licence-business-intelligence-isb::ar_tn::p0` — comparison / comparaison_debouches (train)
**Q :** شنوّة الفرق بين licence Business Administration و licence Business Intelligence (bilingue)؟

**R :** هاذا اللي تقولو الوثائق الرسمية على كل فورماسيون (بالفرنسية كيما في المصدر) :  
  
**Business Administration** (`[licence-business-administration-isb]`, ISB) :  
- Débouchés : Chef d'entreprise, chef des opérations, consultant en gestion, poursuite en MBA.  
  
**Business Intelligence (bilingue)** (`[licence-business-intelligence-isb]`, ISB) :  
- Débouchés : BI Analyst, Data Analyst, BI Consultant, AI & BI Specialist.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-business-administration-isb]` — https://isb.tn/program-lba/  
- `[licence-business-intelligence-isb]` — https://isb.tn/business-intelligence/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-business-administration-isb` (non_verifie), `licence-business-intelligence-isb` (non_verifie)

### 14. `v2::greeting::ar_tn::p1` — greeting / greeting (train)
**Q :** أهلا

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 15. `v2::master-marketing-digital-anglais-isb::multi3::debouches-duree::ar_tn` — multi_turn / duree (train)
**Q :** شنوّة هو Master Marketing Digital (en anglais) في ISB؟

**R :** حسب الوثيقة الرسمية `[master-marketing-digital-anglais-isb]` (ISB) على **Master Marketing Digital (en anglais)**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- UX/UI, Marketing Automation, Data Mining, Mobile Marketing, Web Analytics, SEO/SEA, Google Ads.  
- Mobilité possible à Montpellier Business School.  
  
**Source :** `[master-marketing-digital-anglais-isb]` — https://isb.tn/mmd-en/

**Q :** و بعدو وين نجّم نخدم؟

**R :** حسب الوثيقة الرسمية `[master-marketing-digital-anglais-isb]` (ISB) على **Master Marketing Digital (en anglais)**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Débouchés : Responsable stratégie digitale, Marketing Automation Specialist, Growth Marketer.  
  
**Source :** `[master-marketing-digital-anglais-isb]` — https://isb.tn/mmd-en/

**Q :** و قدّاش من عام يدوم؟

**R :** حسب الوثيقة الرسمية `[master-marketing-digital-anglais-isb]` (ISB) على **Master Marketing Digital (en anglais)**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Durée indiquée dans la fiche officielle : 2 ans.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[master-marketing-digital-anglais-isb]` — https://isb.tn/mmd-en/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `master-marketing-digital-anglais-isb` (non_verifie)

### 16. `v2::noinfo::medecine::None::ar_tn::p0` — no_info / not_offered (train)
**Q :** نجّم نقرا الطب عندكم؟

**R :** الفورماسيون هاذي موش موجودة في IIT ولا في ISB.  
  
Cette formation n'est pas proposée par l'IIT ni par l'ISB. Les formations couvertes concernent l'ingénierie, l'informatique et l'architecture (IIT) ainsi que la gestion, la finance, le marketing, la logistique et le droit des affaires (ISB).  
  
Pour toute question, vous pouvez contacter :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 17. `v22::offtopic::traduction::ar_tn::p0` — off_topic / hors_sujet (train)
**Q :** ترجملي الفقرة هاذي للأنقليزية.

**R :** سامحني، ما نجّمش نجاوبك على هاذي.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 18. `v2::ori::technique::ISB::ar_tn::p0` — orientation / orientation_bac (train)
**Q :** عندي باك تقنية، شنوّة نجّم نقرا في ISB؟

**R :** من بين الوثائق الرسمية المتوفّرة، هاذي الفورماسيونات اللي في الشروط متاعها باك تقنية :  
  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-droit-prive-isb` (non_verifie)

### 19. `v2::licence-transport-logistique-isb::presentation::ar_tn::p2` — qa_grounded / presentation (train)
**Q :** عطيني معلومات على licence Transport et Logistique متاع ISB.

**R :** حسب الوثيقة الرسمية `[licence-transport-logistique-isb]` (ISB) على **Transport et Logistique**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Économie des transports, banques et assurances, finance comportementale et réseaux de neurones appliqués à la finance.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-transport-logistique-isb]` — https://isb.tn/licence-nationale-en-ingenierie-economique-et-financiere/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-transport-logistique-isb` (non_verifie)

### 20. `v2::licence-genie-logiciel-iit::presentation::ar_tn::typo` — qa_grounded / presentation (validation, faute volontaire)
**Q :** شنوا هي licence Génie Logiciel & Systèmes Intelligents في IIT

**R :** حسب الوثيقة الرسمية `[licence-genie-logiciel-iit]` (IIT) على **Génie Logiciel & Systèmes Intelligents**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- POO, génie logiciel, développement web et mobile, bases relationnelles et NoSQL, tests logiciels, Cloud, DevOps, méthodes Agiles.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[licence-genie-logiciel-iit]` — https://iit.tn/genie-logiciel-systemes-intelligents/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-genie-logiciel-iit` (non_verifie)

### 21. `v22::licence-droit-prive-isb::modules::ar_tn::absent` — absence_in_doc / modules_absent (train)
**Q :** شنوّة البرنامج متاع licence Droit Privé؟

**R :** الفيشة الرسمية `[licence-droit-prive-isb]` (ISB) على **Droit Privé** ما فيهاش قائمة المواد (modules).  
  
La fiche officielle `[licence-droit-prive-isb]` (ISB) sur **Droit Privé** ne précise pas la liste des modules : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
Voici ce que la fiche indique sur la formation :  
- Droit civil, pénal, droit du travail, voies d'exécution, droit international privé.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source consultée :** `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-droit-prive-isb` (non_verifie)

### 22. `v2::clarif::comment-faire::ar_tn::p0` — clarification / ambiguous (test)
**Q :** كيفاش نعمل؟

**R :** باش نعطيك جواب دقيق ورسمي : Les démarches dépendent de la formation choisie. Quelle filière de l'IIT ou de l'ISB vous intéresse pour que je vous détaille les étapes d'admission ?


### 23. `v2::cmp::ingenierie-genie-civil-iit|ingenierie-genie-industriel-iit::ar_tn::p0` — comparison / comparaison_prerequis (train)
**Q :** شنوّة الفرق بين cycle ingénieur Génie Civil و cycle ingénieur Génie Industriel؟

**R :** هاذا اللي تقولو الوثائق الرسمية على كل فورماسيون (بالفرنسية كيما في المصدر) :  
  
**Génie Civil** (`[ingenierie-genie-civil-iit]`, IIT) :  
- Prérequis : Préparatoire ou Licence Génie Civil.  
  
**Génie Industriel** (`[ingenierie-genie-industriel-iit]`, IIT) :  
- Prérequis : Prépa ou Licence admise.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[ingenierie-genie-civil-iit]` — https://iit.tn/filieres-ingenieur/genie-civil/  
- `[ingenierie-genie-industriel-iit]` — https://iit.tn/filieres-ingenieur/genie-industriel-2/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `ingenierie-genie-civil-iit` (non_verifie), `ingenierie-genie-industriel-iit` (non_verifie)

### 24. `v2::licence-business-economics-isb::multi3::prerequis-debouches::ar_tn` — multi_turn / debouches (train)
**Q :** شنوّة هي licence Business Economics في ISB؟

**R :** حسب الوثيقة الرسمية `[licence-business-economics-isb]` (ISB) على **Business Economics**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Analyse économique, mondialisation, économétrie, intelligence économique.  
  
**Source :** `[licence-business-economics-isb]` — https://isb.tn/business-economics-2/

**Q :** و شنوّة الشروط باش ندخلها؟

**R :** حسب الوثيقة الرسمية `[licence-business-economics-isb]` (ISB) على **Business Economics**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Prérequis : Bac Économie & Gestion, Mathématiques ou Sciences Expérimentales.  
  
**Source :** `[licence-business-economics-isb]` — https://isb.tn/business-economics-2/

**Q :** و بعدها وين نجّم نخدم؟

**R :** حسب الوثيقة الرسمية `[licence-business-economics-isb]` (ISB) على **Business Economics**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Débouchés : Chargé d'études économiques, analyste en intelligence économique.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-business-economics-isb]` — https://isb.tn/business-economics-2/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-business-economics-isb` (non_verifie)

### 25. `v22::noinfo::pieces-dossier::ISB::ar_tn::p0` — no_info / no_info (train)
**Q :** شنوّة لازم نحطّ في الدوسي متاع التسجيل في ISB؟

**R :** للأسف، المعلومة هاذي موش موجودة في المصادر الرسمية المتوفّرة.  
  
La liste des pièces à fournir pour le dossier n'est pas précisée dans les documents officiels disponibles : je ne peux pas vous la donner sans risque d'erreur.  
  
Merci de contacter directement le secrétariat officiel :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 26. `v2::offtopic::devoir::ar_tn::p0` — off_topic / hors_sujet (train)
**Q :** تنجّم تحلّلي التمرين متاع الفيزياء؟

**R :** سامحني، ما نجّمش نجاوبك على هاذي.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 27. `v2::ori::économie et gestion::ISB::ar_tn::p0` — orientation / orientation_bac (train)
**Q :** عندي باك اقتصاد وتصرّف، شنوّة نجّم نقرا في ISB؟

**R :** من بين الوثائق الرسمية المتوفّرة، هاذي الفورماسيونات اللي في الشروط متاعها باك اقتصاد وتصرّف :  
  
- **Business Economics** (`[licence-business-economics-isb]`) — Prérequis : Bac Économie & Gestion, Mathématiques ou Sciences Expérimentales.  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-business-economics-isb]` — https://isb.tn/business-economics-2/  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-business-economics-isb` (non_verifie), `licence-droit-prive-isb` (non_verifie)

### 28. `v2::bourses-iit::bourses::ar_tn::p0` — qa_grounded / bourses (train)
**Q :** فسّرلي المنح (les bourses) اللي تعطيها IIT من فضلك.

**R :** حسب الوثيقة الرسمية `[bourses-iit]` (IIT) على **les bourses proposées par l'IIT**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- 4 types de bourses : Excellence, Performance, Notoriété, Aide sociale et besoins spéciaux.  
- Plafond : 10 % des nouveaux inscrits.  
- La demande de bourse doit être déposée au plus tard dans la semaine suivant l'inscription.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[bourses-iit]` — https://iit.tn/test/bourse/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `bourses-iit` (non_verifie)

### 29. `v2::ingenierie-genie-informatique-iit::presentation::ar_tn::typo` — qa_grounded / presentation (train, faute volontaire)
**Q :** شنوا هو cycle ingénieur Génie Informatique في IIT

**R :** حسب الوثيقة الرسمية `[ingenierie-genie-informatique-iit]` (IIT) على **Génie Informatique**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Diplôme d'ingénieur accrédité Euro-Inf Master (ASIIN).  
- 3 parcours : GLID (Génie Logiciel et Informatique Décisionnelle), ARSI (Administration Réseau et Sécurité Informatique), SDIA (Science des Données et Intelligence Artificielle).  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[ingenierie-genie-informatique-iit]` — https://iit.tn/filieres-ingenieur/genie-informatique-2/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `ingenierie-genie-informatique-iit` (non_verifie)

### 30. `v22::licence-logistique-production-isb::frais::ar_tn::absent` — absence_in_doc / frais_absent (train)
**Q :** قدّاش الفلوس متاع licence Logistique et Production؟

**R :** الفيشة الرسمية `[licence-logistique-production-isb]` (ISB) على **Logistique et Production** ما فيهاش معلومات على الفلوس (frais).  
  
La fiche officielle `[licence-logistique-production-isb]` (ISB) sur **Logistique et Production** ne précise pas les frais de scolarité : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source consultée :** `[licence-logistique-production-isb]` — https://isb.tn/logistique-et-production/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-logistique-production-isb` (non_verifie)

## Arabizi (derja en lettres latines) (30 exemples)

### 1. `v22::mastere-marketing-digital-fr-isb::modules::arabizi::absent` — absence_in_doc / modules_absent (validation)
**Q :** chnouma el modules elli na9raw fihom fi Mastère Marketing Digital (en français) ?

**R :** El fiche officielle `[mastere-marketing-digital-fr-isb]` (ISB) 3la **Mastère Marketing Digital (en français)** ma fihech la liste mta3 el modules.  
  
La fiche officielle `[mastere-marketing-digital-fr-isb]` (ISB) sur **Mastère Marketing Digital (en français)** ne précise pas la liste des modules : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
Voici ce que la fiche indique sur la formation :  
- Approche CréaDataIA : 70 % d'enseignants experts du digital, 50 % d'intégration de l'IA générative dans le cursus.  
- Mobilité : Montpellier Business School, Y-Schools.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source consultée :** `[mastere-marketing-digital-fr-isb]` — https://isb.tn/mmd/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `mastere-marketing-digital-fr-isb` (non_verifie)

### 2. `v2::clarif::comment-faire::arabizi::p1` — clarification / ambiguous (test)
**Q :** n7eb netsajel, kifech ?

**R :** Bech na3tik jaweb exact w officiel : Les démarches dépendent de la formation choisie. Quelle filière de l'IIT ou de l'ISB vous intéresse pour que je vous détaille les étapes d'admission ?


### 3. `v2::cmp::licence-finance-isb|licence-management-isb::arabizi::p0` — comparison / comparaison_debouches (train)
**Q :** chnowa el far9 bin licence Finance w licence Management ?

**R :** Hedha elli t9oulou el documents officiels 3la kol formation :  
  
**Finance** (`[licence-finance-isb]`, ISB) :  
- Débouchés : Analyste financier, gestionnaire de risques, chef d'agence bancaire.  
  
**Management** (`[licence-management-isb]`, ISB) :  
- Débouchés : Chargé de projet, responsable d'agence commerciale, responsable PME/PMI.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-finance-isb]` — https://isb.tn/finance/  
- `[licence-management-isb]` — https://isb.tn/management/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-finance-isb` (non_verifie), `licence-management-isb` (non_verifie)

### 4. `v2::greeting::arabizi::p1` — greeting / greeting (train)
**Q :** ahla, labes ?

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 5. `v2::mastere-droit-affaires-co-construit-isb::multi3::debouches-duree::arabizi` — multi_turn / duree (validation)
**Q :** chnowa houwa Mastère Professionnel Co-construit en Droit des Affaires (ISL) fel ISB ?

**R :** 7asb el document officiel `[mastere-droit-affaires-co-construit-isb]` (ISB) 3la **Mastère Professionnel Co-construit en Droit des Affaires (ISL)**, hedhom el ma3loumet elli mawjoudin :  
  
- Co-construit avec magistrats et avocats.  
- Certifications : Compliance Management, DPO, LegalTech.  
  
**Source :** `[mastere-droit-affaires-co-construit-isb]` — https://isb.tn/master-in-business-law-english/

**Q :** w ba3dou win nejjem nekhdem ?

**R :** 7asb el document officiel `[mastere-droit-affaires-co-construit-isb]` (ISB) 3la **Mastère Professionnel Co-construit en Droit des Affaires (ISL)**, hedhom el ma3loumet elli mawjoudin :  
  
- Débouchés : Juriste d'entreprise, Compliance Officer, Contract Manager, DPO.  
  
**Source :** `[mastere-droit-affaires-co-construit-isb]` — https://isb.tn/master-in-business-law-english/

**Q :** w 9adech men 3am ydoum ?

**R :** 7asb el document officiel `[mastere-droit-affaires-co-construit-isb]` (ISB) 3la **Mastère Professionnel Co-construit en Droit des Affaires (ISL)**, hedhom el ma3loumet elli mawjoudin :  
  
- Durée indiquée dans la fiche officielle : 2 ans.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[mastere-droit-affaires-co-construit-isb]` — https://isb.tn/master-in-business-law-english/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `mastere-droit-affaires-co-construit-isb` (non_verifie)

### 6. `v2::noinfo::nombre-places::ISB::arabizi::p1` — no_info / no_info (validation)
**Q :** 9adech men talba ye5dhou fel ISB ?

**R :** Ma3lesh, el ma3louma hedhi mech mawjouda fel sources officielles.  
  
Cette information n'est pas précisée dans le corpus officiel SmartCampus AI actuellement disponible.  
  
Nous vous invitons à contacter directement le secrétariat officiel pour obtenir une information vérifiée :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 7. `v22::offtopic::informatique_perso::arabizi::p0` — off_topic / hors_sujet (train)
**Q :** el pc mte3i th9il barcha, chnowa na3mel ?

**R :** Sam7ni, ma nejjemch njewbek 3la hedhi.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 8. `v2::ori::sciences expérimentales::ISB::arabizi::p0` — orientation / orientation_bac (train)
**Q :** 3andi bac sciences, chnowa nejjem na9ra fel ISB ?

**R :** Men el documents officiels elli 3andi, hedhom el formations elli fel prérequis mte3hom bac sciences :  
  
- **Business Economics** (`[licence-business-economics-isb]`) — Prérequis : Bac Économie & Gestion, Mathématiques ou Sciences Expérimentales.  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-business-economics-isb]` — https://isb.tn/business-economics-2/  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-business-economics-isb` (non_verifie), `licence-droit-prive-isb` (non_verifie)

### 9. `v2::licence-informatique-presentation-generale-iit::frais::arabizi::p2` — qa_grounded / frais (train)
**Q :** 9adech lezem nkhalles 3la Licence en Informatique (4 parcours de spécialisation) ?

**R :** 7asb el document officiel `[licence-informatique-presentation-generale-iit]` (IIT) 3la **Licence en Informatique (4 parcours de spécialisation)**, hedhom el ma3loumet elli mawjoudin :  
  
- Frais : 667 DT / 9 mois (soit 6003 DT de scolarité) + 800 DT droit d'inscription.  
  
> ⚠️ Tarifs et frais de scolarité indicatifs : ces montants doivent être obligatoirement revalidés auprès de l'administration avant tout engagement financier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[licence-informatique-presentation-generale-iit]` — https://iit.tn/licences/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-informatique-presentation-generale-iit` (non_verifie)

### 10. `v2::licence-seier-iit::frais::arabizi::typo` — qa_grounded / frais (train, faute volontaire)
**Q :** kadech l flous mtaa licence Systèmes Électriques Intelligents & Énergies Renouvelables (SEIER)

**R :** 7asb el document officiel `[licence-seier-iit]` (IIT) 3la **Systèmes Électriques Intelligents & Énergies Renouvelables (SEIER)**, hedhom el ma3loumet elli mawjoudin :  
  
- Frais : 567 DT / 9 mois (soit 5103 DT de scolarité) + droit d'inscription 800 DT.  
  
> ⚠️ Tarifs et frais de scolarité indicatifs : ces montants doivent être obligatoirement revalidés auprès de l'administration avant tout engagement financier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[licence-seier-iit]` — https://iit.tn/licence-en-systemes-electriques-intelligents-energies-renouvelables/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-seier-iit` (non_verifie)

### 11. `v22::licence-business-intelligence-isb::prerequis::arabizi::absent` — absence_in_doc / prerequis_absent (train)
**Q :** chnouma el chourout bech na9ra licence Business Intelligence (bilingue) ?

**R :** El fiche officielle `[licence-business-intelligence-isb]` (ISB) 3la **Business Intelligence (bilingue)** ma fihech el chourout (prérequis).  
  
La fiche officielle `[licence-business-intelligence-isb]` (ISB) sur **Business Intelligence (bilingue)** ne précise pas les conditions d'accès (prérequis) : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source consultée :** `[licence-business-intelligence-isb]` — https://isb.tn/business-intelligence/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-business-intelligence-isb` (non_verifie)

### 12. `v2::clarif::quelle-est-la-meilleure-formation::arabizi::p1` — clarification / ambiguous (train)
**Q :** chnowa a7sen formation lia ?

**R :** Bech na3tik jaweb exact w officiel : Il n'y a pas de formation unique meilleure dans l'absolu. Quelles sont vos matières préférées, vos compétences et votre projet professionnel (informatique, ingénierie, gestion, finance) ?


### 13. `v2::cmp::licence-management-isb|licence-marketing-isb::arabizi::p0` — comparison / comparaison_debouches (train)
**Q :** chnowa el far9 bin licence Management w licence Marketing ?

**R :** Hedha elli t9oulou el documents officiels 3la kol formation :  
  
**Management** (`[licence-management-isb]`, ISB) :  
- Débouchés : Chargé de projet, responsable d'agence commerciale, responsable PME/PMI.  
  
**Marketing** (`[licence-marketing-isb]`, ISB) :  
- Débouchés : Social Media Manager, CRM Manager, Chef de projet marketing, E-merchandiser.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-management-isb]` — https://isb.tn/management/  
- `[licence-marketing-isb]` — https://isb.tn/marketing/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-management-isb` (non_verifie), `licence-marketing-isb` (non_verifie)

### 14. `v2::greeting::arabizi::p0` — greeting / greeting (train)
**Q :** aslema

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 15. `v2::mastere-marketing-digital-fr-isb::multi::duree::arabizi` — multi_turn / duree (validation)
**Q :** chnowa houwa Mastère Marketing Digital (en français) fel ISB ?

**R :** 7asb el document officiel `[mastere-marketing-digital-fr-isb]` (ISB) 3la **Mastère Marketing Digital (en français)**, hedhom el ma3loumet elli mawjoudin :  
  
- Approche CréaDataIA : 70 % d'enseignants experts du digital, 50 % d'intégration de l'IA générative dans le cursus.  
- Mobilité : Montpellier Business School, Y-Schools.  
  
**Source :** `[mastere-marketing-digital-fr-isb]` — https://isb.tn/mmd/

**Q :** w 9adech men 3am ydoum ?

**R :** 7asb el document officiel `[mastere-marketing-digital-fr-isb]` (ISB) 3la **Mastère Marketing Digital (en français)**, hedhom el ma3loumet elli mawjoudin :  
  
- Durée indiquée dans la fiche officielle : 2 ans.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[mastere-marketing-digital-fr-isb]` — https://isb.tn/mmd/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `mastere-marketing-digital-fr-isb` (non_verifie)

### 16. `v22::noinfo::pieces-dossier::IIT::arabizi::p0` — no_info / no_info (train)
**Q :** chnowa lezem n7ott fel dossier mta3 el inscription fel IIT ?

**R :** Ma3lesh, el ma3louma hedhi mech mawjouda fel sources officielles.  
  
La liste des pièces à fournir pour le dossier n'est pas précisée dans les documents officiels disponibles : je ne peux pas vous la donner sans risque d'erreur.  
  
Merci de contacter directement le secrétariat officiel :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 17. `v2::offtopic::meteo::arabizi::p0` — off_topic / hors_sujet (train)
**Q :** kifech bech ykoun el ta9es ghodwa fi sfax ?

**R :** Sam7ni, ma nejjemch njewbek 3la hedhi.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 18. `v2::ori::informatique::ISB::arabizi::p0` — orientation / orientation_bac (train)
**Q :** 3andi bac info, chnowa nejjem na9ra fel ISB ?

**R :** Men el documents officiels elli 3andi, hedhom el formations elli fel prérequis mte3hom bac info :  
  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-droit-prive-isb` (non_verifie)

### 19. `v2::ingenierie-genie-informatique-iit::presentation::arabizi::p3` — qa_grounded / presentation (train)
**Q :** e7kili 3la cycle ingénieur Génie Informatique

**R :** 7asb el document officiel `[ingenierie-genie-informatique-iit]` (IIT) 3la **Génie Informatique**, hedhom el ma3loumet elli mawjoudin :  
  
- Diplôme d'ingénieur accrédité Euro-Inf Master (ASIIN).  
- 3 parcours : GLID (Génie Logiciel et Informatique Décisionnelle), ARSI (Administration Réseau et Sécurité Informatique), SDIA (Science des Données et Intelligence Artificielle).  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[ingenierie-genie-informatique-iit]` — https://iit.tn/filieres-ingenieur/genie-informatique-2/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `ingenierie-genie-informatique-iit` (non_verifie)

### 20. `v2::mastere-marketing-digital-fr-isb::presentation::arabizi::typo` — qa_grounded / presentation (validation, faute volontaire)
**Q :** chnoua houwa Mastère Marketing Digital (en français) fil ISB

**R :** 7asb el document officiel `[mastere-marketing-digital-fr-isb]` (ISB) 3la **Mastère Marketing Digital (en français)**, hedhom el ma3loumet elli mawjoudin :  
  
- Approche CréaDataIA : 70 % d'enseignants experts du digital, 50 % d'intégration de l'IA générative dans le cursus.  
- Mobilité : Montpellier Business School, Y-Schools.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[mastere-marketing-digital-fr-isb]` — https://isb.tn/mmd/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `mastere-marketing-digital-fr-isb` (non_verifie)

### 21. `v22::mastere-audit-interne-isb::duree::arabizi::absent` — absence_in_doc / duree_absent (train)
**Q :** Mastère Audit Interne 9adech men 3am ?

**R :** El fiche officielle `[mastere-audit-interne-isb]` (ISB) 3la **Mastère Audit Interne** ma fihech el modda (durée).  
  
La fiche officielle `[mastere-audit-interne-isb]` (ISB) sur **Mastère Audit Interne** ne précise pas la durée de la formation : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source consultée :** `[mastere-audit-interne-isb]` — https://isb.tn/audit-interne/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `mastere-audit-interne-isb` (non_verifie)

### 22. `v2::clarif::est-ce-que-je-peux-y-acceder::arabizi::p0` — clarification / ambiguous (train)
**Q :** nejjem nodkhol ?

**R :** Bech na3tik jaweb exact w officiel : Pour savoir si vous êtes éligible, pourriez-vous préciser la formation visée ainsi que votre diplôme actuel (Baccalauréat, Licence, etc.) et votre filière ?


### 23. `v2::cmp::mastere-droit-affaires-co-construit-isb|mastere-marketing-digital-fr-isb::arabizi::p0` — comparison / comparaison_debouches (validation)
**Q :** chnowa el far9 bin Mastère Professionnel Co-construit en Droit des Affaires (ISL) w Mastère Marketing Digital (en français) ?

**R :** Hedha elli t9oulou el documents officiels 3la kol formation :  
  
**Mastère Professionnel Co-construit en Droit des Affaires (ISL)** (`[mastere-droit-affaires-co-construit-isb]`, ISB) :  
- Débouchés : Juriste d'entreprise, Compliance Officer, Contract Manager, DPO.  
  
**Mastère Marketing Digital (en français)** (`[mastere-marketing-digital-fr-isb]`, ISB) :  
- Débouchés : Social Media Manager, SEO/SEA Specialist, Brand Manager, Growth Marketer.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[mastere-droit-affaires-co-construit-isb]` — https://isb.tn/master-in-business-law-english/  
- `[mastere-marketing-digital-fr-isb]` — https://isb.tn/mmd/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `mastere-droit-affaires-co-construit-isb` (non_verifie), `mastere-marketing-digital-fr-isb` (non_verifie)

### 24. `v2::mastere-finance-entreprise-isb::multi3::debouches-duree::arabizi` — multi_turn / duree (train)
**Q :** chnowa houwa Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière fel ISB ?

**R :** 7asb el document officiel `[mastere-finance-entreprise-isb]` (ISB) 3la **Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière**, hedhom el ma3loumet elli mawjoudin :  
  
- Évaluation des entreprises, fusions-acquisitions, gestion de trésorerie, FinTech, Python pour la finance.  
- Mobilité internationale vers la France.  
  
**Source :** `[mastere-finance-entreprise-isb]` — https://isb.tn/program-minf/

**Q :** w ba3dou win nejjem nekhdem ?

**R :** 7asb el document officiel `[mastere-finance-entreprise-isb]` (ISB) 3la **Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière**, hedhom el ma3loumet elli mawjoudin :  
  
- Débouchés : Chargé d'affaires en ingénierie financière, Risk Manager, DAF.  
  
**Source :** `[mastere-finance-entreprise-isb]` — https://isb.tn/program-minf/

**Q :** w 9adech men 3am ydoum ?

**R :** 7asb el document officiel `[mastere-finance-entreprise-isb]` (ISB) 3la **Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière**, hedhom el ma3loumet elli mawjoudin :  
  
- Durée indiquée dans la fiche officielle : 2 ans.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[mastere-finance-entreprise-isb]` — https://isb.tn/program-minf/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `mastere-finance-entreprise-isb` (non_verifie)

### 25. `v2::noinfo::date-limite::IIT::arabizi::p1` — no_info / date_limite (test)
**Q :** l wa9tech nejjem netsajel fel IIT ?

**R :** Ma3lesh, el ma3louma hedhi mech mawjouda fel sources officielles.  
  
La date limite officielle de candidature n'est pas précisée dans le corpus actuel : je ne peux donc pas vous indiquer de date.  
  
Merci de contacter directement le secrétariat officiel :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 26. `v2::offtopic::cuisine::arabizi::p0` — off_topic / hors_sujet (validation)
**Q :** a3tini recette mta3 kosksi

**R :** Sam7ni, ma nejjemch njewbek 3la hedhi.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 27. `v2::ori::économie et gestion::ISB::arabizi::p0` — orientation / orientation_bac (train)
**Q :** 3andi bac eco w gestion, chnowa nejjem na9ra fel ISB ?

**R :** Men el documents officiels elli 3andi, hedhom el formations elli fel prérequis mte3hom bac eco w gestion :  
  
- **Business Economics** (`[licence-business-economics-isb]`) — Prérequis : Bac Économie & Gestion, Mathématiques ou Sciences Expérimentales.  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-business-economics-isb]` — https://isb.tn/business-economics-2/  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-business-economics-isb` (non_verifie), `licence-droit-prive-isb` (non_verifie)

### 28. `v2::mastere-management-marketing-agroalimentaire-isb::presentation::arabizi::p2` — qa_grounded / presentation (train)
**Q :** a3tini ma3loumet 3la Mastère Co-construit Management et Marketing des Produits Agroalimentaires mta3 ISB

**R :** 7asb el document officiel `[mastere-management-marketing-agroalimentaire-isb]` (ISB) 3la **Mastère Co-construit Management et Marketing des Produits Agroalimentaires**, hedhom el ma3loumet elli mawjoudin :  
  
- Marketing agroalimentaire, export, traçabilité, digitalisation des business models, big data et CRM appliqués.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[mastere-management-marketing-agroalimentaire-isb]` — https://isb.tn/management-et-marketing-des-produits-agroalimentaires/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `mastere-management-marketing-agroalimentaire-isb` (non_verifie)

### 29. `v2::ingenierie-genie-mecanique-iit::prerequis::arabizi::typo` — qa_grounded / prerequis (train, faute volontaire)
**Q :** shnouma l chrout besh na9ra cycle ingénieur Génie Mécanique

**R :** 7asb el document officiel `[ingenierie-genie-mecanique-iit]` (IIT) 3la **Génie Mécanique**, hedhom el ma3loumet elli mawjoudin :  
  
- Prérequis : Prépa (MP/PC/PT) ou Licence admise.  
  
> Toute admission, équivalence ou dispense relève exclusivement de la décision de la commission d'admission de l'établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[ingenierie-genie-mecanique-iit]` — https://iit.tn/filieres-ingenieur/genie-mecanique-2/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `ingenierie-genie-mecanique-iit` (non_verifie)

### 30. `v22::licence-logistique-production-isb::frais::arabizi::absent` — absence_in_doc / frais_absent (train)
**Q :** 9adech el flous mta3 licence Logistique et Production ?

**R :** El fiche officielle `[licence-logistique-production-isb]` (ISB) 3la **Logistique et Production** ma fihech ma3loumet 3al flous (frais).  
  
La fiche officielle `[licence-logistique-production-isb]` (ISB) sur **Logistique et Production** ne précise pas les frais de scolarité : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source consultée :** `[licence-logistique-production-isb]` — https://isb.tn/logistique-et-production/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-logistique-production-isb` (non_verifie)

## Mélange français / tunisien (30 exemples)

### 1. `v22::licence-transport-logistique-isb::duree::mixed::absent` — absence_in_doc / duree_absent (train)
**Q :** la durée mta3 licence Transport et Logistique 9adech men 3am ?

**R :** El fiche officielle `[licence-transport-logistique-isb]` (ISB) 3la **Transport et Logistique** ma fihech la durée de la formation.  
  
La fiche officielle `[licence-transport-logistique-isb]` (ISB) sur **Transport et Logistique** ne précise pas la durée de la formation : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source consultée :** `[licence-transport-logistique-isb]` — https://isb.tn/licence-nationale-en-ingenierie-economique-et-financiere/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-transport-logistique-isb` (non_verifie)

### 2. `v2::clarif::est-ce-que-je-peux-y-acceder::mixed::p1` — clarification / ambiguous (train)
**Q :** est-ce que bech ya9blouni ?

**R :** Bech na3tik une réponse exacte w officielle : Pour savoir si vous êtes éligible, pourriez-vous préciser la formation visée ainsi que votre diplôme actuel (Baccalauréat, Licence, etc.) et votre filière ?


### 3. `v2::cmp::licence-marketing-isb|licence-transport-logistique-isb::mixed::p0` — comparison / comparaison_debouches (train)
**Q :** j'hésite bin licence Marketing w licence Transport et Logistique, chnowa la différence ?

**R :** Voici ce que disent les documents officiels 3la kol formation :  
  
**Marketing** (`[licence-marketing-isb]`, ISB) :  
- Débouchés : Social Media Manager, CRM Manager, Chef de projet marketing, E-merchandiser.  
  
**Transport et Logistique** (`[licence-transport-logistique-isb]`, ISB) :  
- Débouchés : Responsable administratif et financier, analyste financier.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-marketing-isb]` — https://isb.tn/marketing/  
- `[licence-transport-logistique-isb]` — https://isb.tn/licence-nationale-en-ingenierie-economique-et-financiere/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-marketing-isb` (non_verifie), `licence-transport-logistique-isb` (non_verifie)

### 4. `v2::greeting::mixed::p0` — greeting / greeting (train)
**Q :** Salut, ahla !

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 5. `v2::licence-ressources-humaines-isb::multi::debouches::mixed` — multi_turn / debouches (train)
**Q :** Salut, n7eb nefhem chnowa licence Ressources Humaines

**R :** 7asb el document officiel `[licence-ressources-humaines-isb]` (ISB) 3la **Ressources Humaines**, voici les infos disponibles :  
  
- Psychologie des organisations, droit du travail, pratique de GRH, audit social, gestion prévisionnelle des emplois et compétences.  
  
**Source :** `[licence-ressources-humaines-isb]` — https://isb.tn/ressources-humaines/

**Q :** w les débouchés ba3dha ?

**R :** 7asb el document officiel `[licence-ressources-humaines-isb]` (ISB) 3la **Ressources Humaines**, voici les infos disponibles :  
  
- Débouchés : Responsable développement RH, gestionnaire paie, DRH.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-ressources-humaines-isb]` — https://isb.tn/ressources-humaines/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-ressources-humaines-isb` (non_verifie)

### 6. `v2::noinfo::logement::IIT::mixed::p0` — no_info / no_info (train)
**Q :** est-ce que famma un foyer pour les étudiants fel IIT ?

**R :** Désolé, el ma3louma hedhi mech mawjouda fel sources officielles.  
  
Cette information n'est pas précisée dans le corpus officiel SmartCampus AI actuellement disponible.  
  
Nous vous invitons à contacter directement le secrétariat officiel pour obtenir une information vérifiée :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 7. `v22::offtopic::informatique_perso::mixed::p0` — off_topic / hors_sujet (train)
**Q :** mon PC th9il barcha, chnowa na3mel ?

**R :** Désolé, el question hedhi hors de mon périmètre.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 8. `v2::ori::informatique::ISB::mixed::p0` — orientation / orientation_bac (train)
**Q :** j'ai un bac info, chnowa les formations elli nejjem na9raha fel ISB ?

**R :** Parmi les documents officiels elli 3andi, voici les formations elli fel prérequis mte3hom bac info :  
  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-droit-prive-isb` (non_verifie)

### 9. `v2::ingenierie-genie-industriel-iit::debouches::mixed::p0` — qa_grounded / debouches (train)
**Q :** les débouchés mta3 cycle ingénieur Génie Industriel chnouma ?

**R :** 7asb el document officiel `[ingenierie-genie-industriel-iit]` (IIT) 3la **Génie Industriel**, voici les infos disponibles :  
  
- Débouchés : Industrie manufacturière, logistique, santé, consulting.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[ingenierie-genie-industriel-iit]` — https://iit.tn/filieres-ingenieur/genie-industriel-2/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `ingenierie-genie-industriel-iit` (non_verifie)

### 10. `v2::master-mba-isb::duree::mixed::typo` — qa_grounded / duree (test, faute volontaire)
**Q :** la duree mtaa Master of Business Administration (MBA) kadech men 3am

**R :** 7asb el document officiel `[master-mba-isb]` (ISB) 3la **Master of Business Administration (MBA)**, voici les infos disponibles :  
  
- Durée indiquée dans la fiche officielle : 2 ans.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[master-mba-isb]` — https://isb.tn/program-mba/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `master-mba-isb` (non_verifie)

### 11. `v22::licence-business-intelligence-isb::prerequis::mixed::absent` — absence_in_doc / prerequis_absent (train)
**Q :** chkoun ynajem s'inscrire en licence Business Intelligence (bilingue) ?

**R :** El fiche officielle `[licence-business-intelligence-isb]` (ISB) 3la **Business Intelligence (bilingue)** ma fihech les conditions d'accès (prérequis).  
  
La fiche officielle `[licence-business-intelligence-isb]` (ISB) sur **Business Intelligence (bilingue)** ne précise pas les conditions d'accès (prérequis) : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source consultée :** `[licence-business-intelligence-isb]` — https://isb.tn/business-intelligence/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-business-intelligence-isb` (non_verifie)

### 12. `v2::clarif::est-ce-que-je-peux-y-acceder::mixed::p0` — clarification / ambiguous (train)
**Q :** est-ce que nejjem nodkhol ?

**R :** Bech na3tik une réponse exacte w officielle : Pour savoir si vous êtes éligible, pourriez-vous préciser la formation visée ainsi que votre diplôme actuel (Baccalauréat, Licence, etc.) et votre filière ?


### 13. `v2::cmp::licence-business-intelligence-isb|licence-comptabilite-isb::mixed::p0` — comparison / comparaison_presentation (train)
**Q :** j'hésite bin licence Business Intelligence (bilingue) w licence Comptabilité, chnowa la différence ?

**R :** Voici ce que disent les documents officiels 3la kol formation :  
  
**Business Intelligence (bilingue)** (`[licence-business-intelligence-isb]`, ISB) :  
- Licence bilingue à l'intersection de la Data, de l'IA et de la gestion.  
- Préparation aux certifications NVIDIA Generative AI et Microsoft PL-300 (Power BI).  
  
**Comptabilité** (`[licence-comptabilite-isb]`, ISB) :  
- Expertise comptable, juridique, fiscale et financière des entreprises.  
- Première étape vers le concours national de Révision Comptable (CES).  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-business-intelligence-isb]` — https://isb.tn/business-intelligence/  
- `[licence-comptabilite-isb]` — https://isb.tn/comptabilite/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-business-intelligence-isb` (non_verifie), `licence-comptabilite-isb` (non_verifie)

### 14. `v2::greeting::mixed::p1` — greeting / greeting (train)
**Q :** Coucou, aslema

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 15. `v2::licence-droit-prive-isb::multi3::prerequis-debouches::mixed` — multi_turn / debouches (train)
**Q :** Salut, n7eb nefhem chnowa licence Droit Privé

**R :** 7asb el document officiel `[licence-droit-prive-isb]` (ISB) 3la **Droit Privé**, voici les infos disponibles :  
  
- Droit civil, pénal, droit du travail, voies d'exécution, droit international privé.  
  
**Source :** `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/

**Q :** w les prérequis chnouma ?

**R :** 7asb el document officiel `[licence-droit-prive-isb]` (ISB) 3la **Droit Privé**, voici les infos disponibles :  
  
- Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
**Source :** `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/

**Q :** w les débouchés ba3dha ?

**R :** 7asb el document officiel `[licence-droit-prive-isb]` (ISB) 3la **Droit Privé**, voici les infos disponibles :  
  
- Débouchés : Avocat, magistrat, juriste en entreprise.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-droit-prive-isb` (non_verifie)

### 16. `v2::noinfo::date-limite::ISB::mixed::p1` — no_info / date_limite (test)
**Q :** jusqu'à quand nejjem netsajel fel ISB ?

**R :** Désolé, el ma3louma hedhi mech mawjouda fel sources officielles.  
  
La date limite officielle de candidature n'est pas précisée dans le corpus actuel : je ne peux donc pas vous indiquer de date.  
  
Merci de contacter directement le secrétariat officiel :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 17. `v22::offtopic::traduction::mixed::p0` — off_topic / hors_sujet (train)
**Q :** traduis-moi el paragraphe hedha en anglais

**R :** Désolé, el question hedhi hors de mon périmètre.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 18. `v2::ori::économie et gestion::ISB::mixed::p0` — orientation / orientation_bac (train)
**Q :** j'ai un bac eco w gestion, chnowa les formations elli nejjem na9raha fel ISB ?

**R :** Parmi les documents officiels elli 3andi, voici les formations elli fel prérequis mte3hom bac eco w gestion :  
  
- **Business Economics** (`[licence-business-economics-isb]`) — Prérequis : Bac Économie & Gestion, Mathématiques ou Sciences Expérimentales.  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-business-economics-isb]` — https://isb.tn/business-economics-2/  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-business-economics-isb` (non_verifie), `licence-droit-prive-isb` (non_verifie)

### 19. `v2::architecture-iit::presentation::mixed::p2` — qa_grounded / presentation (train)
**Q :** c'est quoi Architecture (International School of Architecture - ISA), tnajem t9olli akther ?

**R :** 7asb el document officiel `[architecture-iit]` (IIT) 3la **Architecture (International School of Architecture - ISA)**, voici les infos disponibles :  
  
- Cursus de 6 ans menant au Diplôme National d'Architecte.  
- Ateliers pratiques, cours intégrés, workshops.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[architecture-iit]` — https://iit.tn/architecture-2/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `architecture-iit` (non_verifie)

### 20. `v2::licence-management-isb::presentation::mixed::typo` — qa_grounded / presentation (train, faute volontaire)
**Q :** salut, n7eb nefhem chnoua licence Management

**R :** 7asb el document officiel `[licence-management-isb]` (ISB) 3la **Management**, voici les infos disponibles :  
  
- Formation spécialisée en gestion d'entreprise : études de cas réelles, simulations, comptabilité, budget prévisionnel, stratégie marketing, diagnostic stratégique.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-management-isb]` — https://isb.tn/management/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-management-isb` (non_verifie)

### 21. `v22::mastere-management-marketing-agroalimentaire-isb::modules::mixed::absent` — absence_in_doc / modules_absent (train)
**Q :** le programme des cours mta3 Mastère Co-construit Management et Marketing des Produits Agroalimentaires chnowa ?

**R :** El fiche officielle `[mastere-management-marketing-agroalimentaire-isb]` (ISB) 3la **Mastère Co-construit Management et Marketing des Produits Agroalimentaires** ma fihech la liste des modules.  
  
La fiche officielle `[mastere-management-marketing-agroalimentaire-isb]` (ISB) sur **Mastère Co-construit Management et Marketing des Produits Agroalimentaires** ne précise pas la liste des modules : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
Voici ce que la fiche indique sur la formation :  
- Marketing agroalimentaire, export, traçabilité, digitalisation des business models, big data et CRM appliqués.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source consultée :** `[mastere-management-marketing-agroalimentaire-isb]` — https://isb.tn/management-et-marketing-des-produits-agroalimentaires/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `mastere-management-marketing-agroalimentaire-isb` (non_verifie)

### 22. `v22::clarif::est-ce-que-je-peux-y-acceder::mixed::p2` — clarification / ambiguous (train)
**Q :** avec mon diplôme, nejjem netsajel ?

**R :** Bech na3tik une réponse exacte w officielle : Pour savoir si vous êtes éligible, pourriez-vous préciser la formation visée ainsi que votre diplôme actuel (Baccalauréat, Licence, etc.) et votre filière ?


### 23. `v2::cmp::ingenierie-genie-industriel-iit|ingenierie-genie-mecanique-iit::mixed::p0` — comparison / comparaison_prerequis (train)
**Q :** j'hésite bin cycle ingénieur Génie Industriel w cycle ingénieur Génie Mécanique, chnowa la différence ?

**R :** Voici ce que disent les documents officiels 3la kol formation :  
  
**Génie Industriel** (`[ingenierie-genie-industriel-iit]`, IIT) :  
- Prérequis : Prépa ou Licence admise.  
  
**Génie Mécanique** (`[ingenierie-genie-mecanique-iit]`, IIT) :  
- Prérequis : Prépa (MP/PC/PT) ou Licence admise.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[ingenierie-genie-industriel-iit]` — https://iit.tn/filieres-ingenieur/genie-industriel-2/  
- `[ingenierie-genie-mecanique-iit]` — https://iit.tn/filieres-ingenieur/genie-mecanique-2/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `ingenierie-genie-industriel-iit` (non_verifie), `ingenierie-genie-mecanique-iit` (non_verifie)

### 24. `v2::master-mba-isb::multi::prerequis::mixed` — multi_turn / prerequis (test)
**Q :** Salut, n7eb nefhem chnowa Master of Business Administration (MBA)

**R :** 7asb el document officiel `[master-mba-isb]` (ISB) 3la **Master of Business Administration (MBA)**, voici les infos disponibles :  
  
- Premier et unique MBA de Sfax.  
- Intègre l'IA dans les décisions stratégiques, le leadership et l'innovation digitale.  
  
**Source :** `[master-mba-isb]` — https://isb.tn/program-mba/

**Q :** w les prérequis chnouma ?

**R :** 7asb el document officiel `[master-mba-isb]` (ISB) 3la **Master of Business Administration (MBA)**, voici les infos disponibles :  
  
- Prérequis : Licence ou maîtrise en gestion ou ingénierie, maîtrise de l'anglais et du français, entretien.  
  
> Toute admission, équivalence ou dispense relève exclusivement de la décision de la commission d'admission de l'établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[master-mba-isb]` — https://isb.tn/program-mba/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `master-mba-isb` (non_verifie)

### 25. `v22::noinfo::pieces-dossier::ISB::mixed::p0` — no_info / no_info (train)
**Q :** le dossier d'inscription fel ISB, chnowa lezem n7ott fih ?

**R :** Désolé, el ma3louma hedhi mech mawjouda fel sources officielles.  
  
La liste des pièces à fournir pour le dossier n'est pas précisée dans les documents officiels disponibles : je ne peux pas vous la donner sans risque d'erreur.  
  
Merci de contacter directement le secrétariat officiel :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 26. `v22::offtopic::voyage::mixed::p0` — off_topic / hors_sujet (train)
**Q :** quel hôtel tnasa7ni fi Djerba ?

**R :** Désolé, el question hedhi hors de mon périmètre.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 27. `v2::ori::économie et gestion::IIT::mixed::p0` — orientation / orientation_bac (train)
**Q :** j'ai un bac eco w gestion, chnowa les formations elli nejjem na9raha fel IIT ?

**R :** Parmi les documents officiels elli 3andi, voici les formations elli fel prérequis mte3hom bac eco w gestion :  
  
- **Licence en Informatique (4 parcours de spécialisation)** (`[licence-informatique-presentation-generale-iit]`) — Prérequis : Bac Math, Sciences, Info, Économie & Gestion, Technique.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-informatique-presentation-generale-iit]` — https://iit.tn/licences/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-informatique-presentation-generale-iit` (non_verifie)

### 28. `v2::licence-big-data-iit::debouches::mixed::p2` — qa_grounded / debouches (train)
**Q :** après licence Big Data et Analyse de données, win nejjem nekhdem ?

**R :** 7asb el document officiel `[licence-big-data-iit]` (IIT) 3la **Big Data et Analyse de données**, voici les infos disponibles :  
  
- Débouchés : Data Scientist, Data Analyst, AI Engineer, Machine Learning Engineer, Data Engineer.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[licence-big-data-iit]` — https://iit.tn/big-data-et-analyse-de-donnees/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-big-data-iit` (non_verifie)

### 29. `v2::architecture-iit::frais::mixed::typo` — qa_grounded / frais (train, faute volontaire)
**Q :** les frai mtaa Architecture (International School of Architecture - ISA) kadech

**R :** 7asb el document officiel `[architecture-iit]` (IIT) 3la **Architecture (International School of Architecture - ISA)**, voici les infos disponibles :  
  
- Frais : 776 DT / 9 mois (soit 6984 DT de scolarité) + droit d'inscription 800 DT.  
  
> ⚠️ Tarifs et frais de scolarité indicatifs : ces montants doivent être obligatoirement revalidés auprès de l'administration avant tout engagement financier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[architecture-iit]` — https://iit.tn/architecture-2/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `architecture-iit` (non_verifie)

### 30. `v22::ingenierie-genie-industriel-iit::duree::mixed::absent` — absence_in_doc / duree_absent (train)
**Q :** la durée mta3 cycle ingénieur Génie Industriel 9adech men 3am ?

**R :** El fiche officielle `[ingenierie-genie-industriel-iit]` (IIT) 3la **Génie Industriel** ma fihech la durée de la formation.  
  
La fiche officielle `[ingenierie-genie-industriel-iit]` (IIT) sur **Génie Industriel** ne précise pas la durée de la formation : je ne peux donc pas vous donner cette information sans risque d'erreur.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Pour obtenir cette information, contactez : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source consultée :** `[ingenierie-genie-industriel-iit]` — https://iit.tn/filieres-ingenieur/genie-industriel-2/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `ingenierie-genie-industriel-iit` (non_verifie)
