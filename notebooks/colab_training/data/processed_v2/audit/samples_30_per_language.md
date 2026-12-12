# Échantillon de contrôle — 30 exemples par langue

Tirage stratifié par tâche et par présence de fautes (graine 7). Le prompt système (règles + contexte) est omis pour la lisibilité. Les sources sont toutes au statut `non_verifie`.

## Français (30 exemples)

### 1. `v2::clarif::quelle-est-la-meilleure-formation::fr::p1` — clarification / ambiguous (train)
**Q :** Quelle formation est la meilleure pour moi ?

**R :** Afin de vous donner une réponse exacte et officielle : Il n'y a pas de formation unique meilleure dans l'absolu. Quelles sont vos matières préférées, vos compétences et votre projet professionnel (informatique, ingénierie, gestion, finance) ?


### 2. `v2::cmp::licence-business-economics-isb|licence-business-intelligence-isb::fr::p1` — comparison / comparaison_debouches (train)
**Q :** Pouvez-vous comparer la licence Business Economics et la licence Business Intelligence (bilingue) ?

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

### 3. `v2::greeting::fr::p1` — greeting / greeting (train)
**Q :** Salut

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 4. `v2::mastere-finance-entreprise-isb::multi3::debouches-duree::fr` — multi_turn / duree (train)
**Q :** Pouvez-vous me présenter le Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière à l'ISB ?

**R :** D'après le document officiel `[mastere-finance-entreprise-isb]` (ISB) sur **Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière** :  
  
- Évaluation des entreprises, fusions-acquisitions, gestion de trésorerie, FinTech, Python pour la finance.  
- Mobilité internationale vers la France.  
  
**Source :** `[mastere-finance-entreprise-isb]` — https://isb.tn/program-minf/

**Q :** Et après, quels sont les débouchés ?

**R :** D'après le document officiel `[mastere-finance-entreprise-isb]` (ISB) sur **Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière** :  
  
- Débouchés : Chargé d'affaires en ingénierie financière, Risk Manager, DAF.  
  
**Source :** `[mastere-finance-entreprise-isb]` — https://isb.tn/program-minf/

**Q :** Et elle dure combien d'années ?

**R :** D'après le document officiel `[mastere-finance-entreprise-isb]` (ISB) sur **Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière** :  
  
- Durée indiquée dans la fiche officielle : 2 ans.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[mastere-finance-entreprise-isb]` — https://isb.tn/program-minf/

Sources : `mastere-finance-entreprise-isb` (non_verifie)

### 5. `v2::noinfo::pharmacie::None::fr::p0` — no_info / not_offered (train)
**Q :** Proposez-vous une formation en pharmacie ?

**R :** Cette formation n'est pas proposée par l'IIT ni par l'ISB. Les formations couvertes concernent l'ingénierie, l'informatique et l'architecture (IIT) ainsi que la gestion, la finance, le marketing, la logistique et le droit des affaires (ISB).  
  
Pour toute question, vous pouvez contacter :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 6. `v2::offtopic::devoir::fr::p0` — off_topic / hors_sujet (train)
**Q :** Peux-tu résoudre mon exercice de physique ?

**R :** Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 7. `v2::ori::informatique::ISB::fr::p1` — orientation / orientation_bac (train)
**Q :** Avec un bac informatique, qu'est-ce que je peux étudier à l'ISB ?

**R :** Parmi les extraits officiels fournis, voici les formations dont le prérequis mentionne un bac informatique :  
  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/

Sources : `licence-droit-prive-isb` (non_verifie)

### 8. `v2::licence-droit-des-affaires-isb::debouches::fr::p0` — qa_grounded / debouches (train)
**Q :** Quels sont les débouchés après la licence Droit des Affaires ?

**R :** D'après le document officiel `[licence-droit-des-affaires-isb]` (ISB) sur **Droit des Affaires** :  
  
- Débouchés : Juriste d'entreprise, fiscaliste, conseiller juridique, avocat d'affaires.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-droit-des-affaires-isb]` — https://isb.tn/droit-des-affaires-2/

Sources : `licence-droit-des-affaires-isb` (non_verifie)

### 9. `v2::master-mba-isb::duree::fr::typo` — qa_grounded / duree (test, faute volontaire)
**Q :** quelle est la duree de le Master of Business Administration (MBA)

**R :** D'après le document officiel `[master-mba-isb]` (ISB) sur **Master of Business Administration (MBA)** :  
  
- Durée indiquée dans la fiche officielle : 2 ans.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[master-mba-isb]` — https://isb.tn/program-mba/

Sources : `master-mba-isb` (non_verifie)

### 10. `v2::clarif::comment-faire::fr::p0` — clarification / ambiguous (test)
**Q :** Comment faire ?

**R :** Afin de vous donner une réponse exacte et officielle : Les démarches dépendent de la formation choisie. Quelle filière de l'IIT ou de l'ISB vous intéresse pour que je vous détaille les étapes d'admission ?


### 11. `v2::cmp::licence-droit-prive-isb|licence-logistique-production-isb::fr::p0` — comparison / comparaison_debouches (train)
**Q :** Quelle est la différence entre la licence Droit Privé et la licence Logistique et Production ?

**R :** Voici ce qu'indiquent les documents officiels pour chacune des deux formations :  
  
**Droit Privé** (`[licence-droit-prive-isb]`, ISB) :  
- Débouchés : Avocat, magistrat, juriste en entreprise.  
  
**Logistique et Production** (`[licence-logistique-production-isb]`, ISB) :  
- Débouchés : Analyste logistique, chef de projet logistique, gestionnaire de flux de production.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
- `[licence-logistique-production-isb]` — https://isb.tn/logistique-et-production/

Sources : `licence-droit-prive-isb` (non_verifie), `licence-logistique-production-isb` (non_verifie)

### 12. `v2::greeting::fr::p0` — greeting / greeting (train)
**Q :** Bonjour

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 13. `v2::licence-transport-logistique-isb::multi::debouches::fr` — multi_turn / debouches (train)
**Q :** Pouvez-vous me présenter la licence Transport et Logistique à l'ISB ?

**R :** D'après le document officiel `[licence-transport-logistique-isb]` (ISB) sur **Transport et Logistique** :  
  
- Économie des transports, banques et assurances, finance comportementale et réseaux de neurones appliqués à la finance.  
  
**Source :** `[licence-transport-logistique-isb]` — https://isb.tn/licence-nationale-en-ingenierie-economique-et-financiere/

**Q :** Et après, quels sont les débouchés ?

**R :** D'après le document officiel `[licence-transport-logistique-isb]` (ISB) sur **Transport et Logistique** :  
  
- Débouchés : Responsable administratif et financier, analyste financier.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-transport-logistique-isb]` — https://isb.tn/licence-nationale-en-ingenierie-economique-et-financiere/

Sources : `licence-transport-logistique-isb` (non_verifie)

### 14. `v2::noinfo::logement::ISB::fr::p1` — no_info / no_info (train)
**Q :** Y a-t-il un internat ou une résidence étudiante à l'ISB ?

**R :** Cette information n'est pas précisée dans le corpus officiel SmartCampus AI actuellement disponible.  
  
Nous vous invitons à contacter directement le secrétariat officiel pour obtenir une information vérifiée :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 15. `v2::offtopic::football::fr::p0` — off_topic / hors_sujet (test)
**Q :** Qui a gagné le match de foot hier soir ?

**R :** Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 16. `v2::ori::économie et gestion::IIT::fr::p1` — orientation / orientation_bac (train)
**Q :** Avec un bac économie et gestion, qu'est-ce que je peux étudier à l'IIT ?

**R :** Parmi les extraits officiels fournis, voici les formations dont le prérequis mentionne un bac économie et gestion :  
  
- **Licence en Informatique (4 parcours de spécialisation)** (`[licence-informatique-presentation-generale-iit]`) — Prérequis : Bac Math, Sciences, Info, Économie & Gestion, Technique.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-informatique-presentation-generale-iit]` — https://iit.tn/licences/

Sources : `licence-informatique-presentation-generale-iit` (non_verifie)

### 17. `v2::ingenierie-genie-informatique-iit::presentation::fr::p1` — qa_grounded / presentation (train)
**Q :** Je voudrais des informations sur le cycle ingénieur Génie Informatique.

**R :** D'après le document officiel `[ingenierie-genie-informatique-iit]` (IIT) sur **Génie Informatique** :  
  
- Diplôme d'ingénieur accrédité Euro-Inf Master (ASIIN).  
- 3 parcours : GLID (Génie Logiciel et Informatique Décisionnelle), ARSI (Administration Réseau et Sécurité Informatique), SDIA (Science des Données et Intelligence Artificielle).  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[ingenierie-genie-informatique-iit]` — https://iit.tn/filieres-ingenieur/genie-informatique-2/

Sources : `ingenierie-genie-informatique-iit` (non_verifie)

### 18. `v2::ingenierie-genie-civil-iit::presentation::fr::typo` — qa_grounded / presentation (train, faute volontaire)
**Q :** pouvez vous me presenter le cycle ingenieur Génie Civil à l IIT

**R :** D'après le document officiel `[ingenierie-genie-civil-iit]` (IIT) sur **Génie Civil** :  
  
- Structures, ouvrages d'art, géotechnique et management des chantiers.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[ingenierie-genie-civil-iit]` — https://iit.tn/filieres-ingenieur/genie-civil/

Sources : `ingenierie-genie-civil-iit` (non_verifie)

### 19. `v2::clarif::est-ce-que-je-peux-y-acceder::fr::p1` — clarification / ambiguous (train)
**Q :** Est-ce que je serai admis ?

**R :** Afin de vous donner une réponse exacte et officielle : Pour savoir si vous êtes éligible, pourriez-vous préciser la formation visée ainsi que votre diplôme actuel (Baccalauréat, Licence, etc.) et votre filière ?


### 20. `v2::cmp::mastere-finance-entreprise-isb|mastere-marketing-distribution-relation-client-isb::fr::p1` — comparison / comparaison_debouches (train)
**Q :** Pouvez-vous comparer le Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière et le Mastère Professionnel Marketing : Distribution et Relation Client ?

**R :** Voici ce qu'indiquent les documents officiels pour chacune des deux formations :  
  
**Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière** (`[mastere-finance-entreprise-isb]`, ISB) :  
- Débouchés : Chargé d'affaires en ingénierie financière, Risk Manager, DAF.  
  
**Mastère Professionnel Marketing : Distribution et Relation Client** (`[mastere-marketing-distribution-relation-client-isb]`, ISB) :  
- Débouchés : Category Manager, Chef de projet CRM, Responsable e-commerce.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[mastere-finance-entreprise-isb]` — https://isb.tn/program-minf/  
- `[mastere-marketing-distribution-relation-client-isb]` — https://isb.tn/marketing-distribution-et-relation-client/

Sources : `mastere-finance-entreprise-isb` (non_verifie), `mastere-marketing-distribution-relation-client-isb` (non_verifie)

### 21. `v2::mastere-comptabilite-isb::multi::duree::fr` — multi_turn / duree (validation)
**Q :** Pouvez-vous me présenter le Mastère Professionnel en Comptabilité à l'ISB ?

**R :** D'après le document officiel `[mastere-comptabilite-isb]` (ISB) sur **Mastère Professionnel en Comptabilité** :  
  
- Préparation au CES de révision comptable (concours national).  
- Normes IFRS, fiscalité des sociétés, audit financier et organisationnel.  
  
**Source :** `[mastere-comptabilite-isb]` — https://isb.tn/program-mpc/

**Q :** Et elle dure combien d'années ?

**R :** D'après le document officiel `[mastere-comptabilite-isb]` (ISB) sur **Mastère Professionnel en Comptabilité** :  
  
- Durée indiquée dans la fiche officielle : 2 ans.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[mastere-comptabilite-isb]` — https://isb.tn/program-mpc/

Sources : `mastere-comptabilite-isb` (non_verifie)

### 22. `v2::noinfo::nombre-places::ISB::fr::p0` — no_info / no_info (validation)
**Q :** Combien de places sont disponibles cette année à l'ISB ?

**R :** Cette information n'est pas précisée dans le corpus officiel SmartCampus AI actuellement disponible.  
  
Nous vous invitons à contacter directement le secrétariat officiel pour obtenir une information vérifiée :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 23. `v2::offtopic::autre_universite::fr::p0` — off_topic / hors_sujet (train)
**Q :** Quels sont les frais de la faculté de médecine de Sfax ?

**R :** Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 24. `v2::ori::économie et gestion::ISB::fr::p1` — orientation / orientation_bac (train)
**Q :** Avec un bac économie et gestion, qu'est-ce que je peux étudier à l'ISB ?

**R :** Parmi les extraits officiels fournis, voici les formations dont le prérequis mentionne un bac économie et gestion :  
  
- **Business Economics** (`[licence-business-economics-isb]`) — Prérequis : Bac Économie & Gestion, Mathématiques ou Sciences Expérimentales.  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-business-economics-isb]` — https://isb.tn/business-economics-2/  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/

Sources : `licence-business-economics-isb` (non_verifie), `licence-droit-prive-isb` (non_verifie)

### 25. `v2::licence-genie-logiciel-iit::debouches::fr::p2` — qa_grounded / debouches (validation)
**Q :** Après la licence Génie Logiciel & Systèmes Intelligents, on peut travailler où ?

**R :** D'après le document officiel `[licence-genie-logiciel-iit]` (IIT) sur **Génie Logiciel & Systèmes Intelligents** :  
  
- Débouchés : Software Engineer, Full Stack Developer, Ingénieur DevOps, Chef de projet informatique.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[licence-genie-logiciel-iit]` — https://iit.tn/genie-logiciel-systemes-intelligents/

Sources : `licence-genie-logiciel-iit` (non_verifie)

### 26. `v2::ingenierie-genie-informatique-iit::prerequis::fr::typo` — qa_grounded / prerequis (train, faute volontaire)
**Q :** quel sont les condition d accès à le cycle ingenieur Génie Informatique

**R :** D'après le document officiel `[ingenierie-genie-informatique-iit]` (IIT) sur **Génie Informatique** :  
  
- Prérequis : Préparatoire (MP/PC/PT) ou Licence scientifique.  
  
> Toute admission, équivalence ou dispense relève exclusivement de la décision de la commission d'admission de l'établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[ingenierie-genie-informatique-iit]` — https://iit.tn/filieres-ingenieur/genie-informatique-2/

Sources : `ingenierie-genie-informatique-iit` (non_verifie)

### 27. `v2::clarif::c-est-combien::fr::p1` — clarification / ambiguous (validation)
**Q :** Ça coûte combien ?

**R :** Afin de vous donner une réponse exacte et officielle : Pourriez-vous préciser de quelle formation vous souhaitez connaître les frais de scolarité ou d'inscription (IIT ou ISB) ?


### 28. `v2::cmp::licence-business-economics-isb|licence-business-intelligence-isb::fr::p0` — comparison / comparaison_debouches (train)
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

### 29. `v2::licence-mecatronique-iit::multi::debouches::fr` — multi_turn / debouches (test)
**Q :** Pouvez-vous me présenter la licence Mécatronique & Systèmes Intelligents à l'IIT ?

**R :** D'après le document officiel `[licence-mecatronique-iit]` (IIT) sur **Mécatronique & Systèmes Intelligents** :  
  
- Parcours combinant robotique, intelligence artificielle, systèmes embarqués et automatisation industrielle 4.0.  
  
**Source :** `[licence-mecatronique-iit]` — https://iit.tn/licence-en-mecatronique-systemes-intelligents/

**Q :** Et après, quels sont les débouchés ?

**R :** D'après le document officiel `[licence-mecatronique-iit]` (IIT) sur **Mécatronique & Systèmes Intelligents** :  
  
- Débouchés : Ingénieur mécatronique, robotique, systèmes embarqués, IoT industriel.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[licence-mecatronique-iit]` — https://iit.tn/licence-en-mecatronique-systemes-intelligents/

Sources : `licence-mecatronique-iit` (non_verifie)

### 30. `v2::noinfo::date-limite::IIT::fr::p1` — no_info / date_limite (test)
**Q :** Jusqu'à quand peut-on déposer une candidature à l'IIT ?

**R :** La date limite officielle de candidature n'est pas précisée dans le corpus actuel : je ne peux donc pas vous indiquer de date.  
  
Merci de contacter directement le secrétariat officiel :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


## Arabe tunisien (graphie arabe) (30 exemples)

### 1. `v2::clarif::comment-faire::ar_tn::p0` — clarification / ambiguous (test)
**Q :** كيفاش نعمل؟

**R :** باش نعطيك جواب دقيق ورسمي : Les démarches dépendent de la formation choisie. Quelle filière de l'IIT ou de l'ISB vous intéresse pour que je vous détaille les étapes d'admission ?


### 2. `v2::cmp::licence-business-intelligence-isb|licence-droit-des-affaires-isb::ar_tn::p0` — comparison / comparaison_debouches (train)
**Q :** شنوّة الفرق بين licence Business Intelligence (bilingue) و licence Droit des Affaires؟

**R :** هاذا اللي تقولو الوثائق الرسمية على كل فورماسيون (بالفرنسية كيما في المصدر) :  
  
**Business Intelligence (bilingue)** (`[licence-business-intelligence-isb]`, ISB) :  
- Débouchés : BI Analyst, Data Analyst, BI Consultant, AI & BI Specialist.  
  
**Droit des Affaires** (`[licence-droit-des-affaires-isb]`, ISB) :  
- Débouchés : Juriste d'entreprise, fiscaliste, conseiller juridique, avocat d'affaires.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-business-intelligence-isb]` — https://isb.tn/business-intelligence/  
- `[licence-droit-des-affaires-isb]` — https://isb.tn/droit-des-affaires-2/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-business-intelligence-isb` (non_verifie), `licence-droit-des-affaires-isb` (non_verifie)

### 3. `v2::greeting::ar_tn::p0` — greeting / greeting (train)
**Q :** عسلامة

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 4. `v2::licence-informatique-presentation-generale-iit::multi::prerequis::ar_tn` — multi_turn / prerequis (train)
**Q :** شنوّة هي Licence en Informatique (4 parcours de spécialisation) في IIT؟

**R :** حسب الوثيقة الرسمية `[licence-informatique-presentation-generale-iit]` (IIT) على **Licence en Informatique (4 parcours de spécialisation)**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Licence en Informatique déclinée en 4 parcours : Réseaux & Cybersécurité, Systèmes Embarqués & IoT, Big Data & Analyse de données, Génie Logiciel & Systèmes Intelligents.  
- Passerelle naturelle vers le Cycle Ingénieur accrédité EURO-INF Master.  
  
**Source :** `[licence-informatique-presentation-generale-iit]` — https://iit.tn/licences/

**Q :** و شنوّة الشروط باش ندخلها؟

**R :** حسب الوثيقة الرسمية `[licence-informatique-presentation-generale-iit]` (IIT) على **Licence en Informatique (4 parcours de spécialisation)**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Prérequis : Bac Math, Sciences, Info, Économie & Gestion, Technique.  
  
> Toute admission, équivalence ou dispense relève exclusivement de la décision de la commission d'admission de l'établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[licence-informatique-presentation-generale-iit]` — https://iit.tn/licences/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-informatique-presentation-generale-iit` (non_verifie)

### 5. `v2::noinfo::nombre-places::ISB::ar_tn::p0` — no_info / no_info (validation)
**Q :** قدّاش من بلاصة فمّا العام هذا في ISB؟

**R :** للأسف، المعلومة هاذي موش موجودة في المصادر الرسمية المتوفّرة.  
  
Cette information n'est pas précisée dans le corpus officiel SmartCampus AI actuellement disponible.  
  
Nous vous invitons à contacter directement le secrétariat officiel pour obtenir une information vérifiée :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 6. `v2::offtopic::cuisine::ar_tn::p0` — off_topic / hors_sujet (validation)
**Q :** عطيني روسات كسكسي.

**R :** سامحني، السؤال هذا خارج على الاختصاص متاعي.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 7. `v2::ori::technique::ISB::ar_tn::p0` — orientation / orientation_bac (train)
**Q :** عندي باك تقنية، شنوّة نجّم نقرا في ISB؟

**R :** من بين الوثائق الرسمية المتوفّرة، هاذي الفورماسيونات اللي الشروط متاعها تذكر باك تقنية :  
  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-droit-prive-isb` (non_verifie)

### 8. `v2::licence-business-economics-isb::debouches::ar_tn::p2` — qa_grounded / debouches (train)
**Q :** بعد licence Business Economics وين نجّم نخدم؟

**R :** حسب الوثيقة الرسمية `[licence-business-economics-isb]` (ISB) على **Business Economics**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Débouchés : Chargé d'études économiques, analyste en intelligence économique.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-business-economics-isb]` — https://isb.tn/business-economics-2/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-business-economics-isb` (non_verifie)

### 9. `v2::licence-systemes-embarques-iot-iit::presentation::ar_tn::typo` — qa_grounded / presentation (train, faute volontaire)
**Q :** شنوا هي licence Systèmes Embarqués & Internet des Objets (IoT) في IIT

**R :** حسب الوثيقة الرسمية `[licence-systemes-embarques-iot-iit]` (IIT) على **Systèmes Embarqués & Internet des Objets (IoT)**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Électronique numérique, systèmes embarqués, RTOS, SoC, réseaux industriels et sans fil, sécurité IoT, virtualisation & Cloud, IA embarquée (Edge AI) pour l'Industrie 4.0.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[licence-systemes-embarques-iot-iit]` — https://iit.tn/systemes-embarques-internet-des-objets-iot/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-systemes-embarques-iot-iit` (non_verifie)

### 10. `v2::clarif::est-ce-que-je-peux-y-acceder::ar_tn::p0` — clarification / ambiguous (train)
**Q :** نجّم ندخل؟

**R :** باش نعطيك جواب دقيق ورسمي : Pour savoir si vous êtes éligible, pourriez-vous préciser la formation visée ainsi que votre diplôme actuel (Baccalauréat, Licence, etc.) et votre filière ?


### 11. `v2::cmp::licence-finance-isb|licence-logistique-production-isb::ar_tn::p0` — comparison / comparaison_debouches (train)
**Q :** شنوّة الفرق بين licence Finance و licence Logistique et Production؟

**R :** هاذا اللي تقولو الوثائق الرسمية على كل فورماسيون (بالفرنسية كيما في المصدر) :  
  
**Finance** (`[licence-finance-isb]`, ISB) :  
- Débouchés : Analyste financier, gestionnaire de risques, chef d'agence bancaire.  
  
**Logistique et Production** (`[licence-logistique-production-isb]`, ISB) :  
- Débouchés : Analyste logistique, chef de projet logistique, gestionnaire de flux de production.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-finance-isb]` — https://isb.tn/finance/  
- `[licence-logistique-production-isb]` — https://isb.tn/logistique-et-production/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-finance-isb` (non_verifie), `licence-logistique-production-isb` (non_verifie)

### 12. `v2::greeting::ar_tn::p1` — greeting / greeting (train)
**Q :** أهلا

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 13. `v2::cycle-preparatoire-iit::multi::prerequis::ar_tn` — multi_turn / prerequis (train)
**Q :** شنوّة هي Cycle préparatoire aux grandes écoles d'ingénieurs في IIT؟

**R :** حسب الوثيقة الرسمية `[cycle-preparatoire-iit]` (IIT) على **Cycle préparatoire aux grandes écoles d'ingénieurs**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Matières MP1 et MP2 : Physique, Analyse, Algèbre, Chimie, Informatique, S.T.A, Anglais, Français.  
  
**Source :** `[cycle-preparatoire-iit]` — https://iit.tn/prepa/

**Q :** و شنوّة الشروط باش ندخلها؟

**R :** حسب الوثيقة الرسمية `[cycle-preparatoire-iit]` (IIT) على **Cycle préparatoire aux grandes écoles d'ingénieurs**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Cycle préparatoire aux grandes écoles d'ingénieur, accessible à partir d'un baccalauréat scientifique (mathématiques, sciences expérimentales, informatique ou technique).  
  
> Toute admission, équivalence ou dispense relève exclusivement de la décision de la commission d'admission de l'établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[cycle-preparatoire-iit]` — https://iit.tn/prepa/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `cycle-preparatoire-iit` (non_verifie)

### 14. `v2::noinfo::medecine::None::ar_tn::p1` — no_info / not_offered (train)
**Q :** عندكم كلية طب؟

**R :** الفورماسيون هاذي موش موجودة في IIT ولا في ISB.  
  
Cette formation n'est pas proposée par l'IIT ni par l'ISB. Les formations couvertes concernent l'ingénierie, l'informatique et l'architecture (IIT) ainsi que la gestion, la finance, le marketing, la logistique et le droit des affaires (ISB).  
  
Pour toute question, vous pouvez contacter :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 15. `v2::offtopic::autre_universite::ar_tn::p0` — off_topic / hors_sujet (train)
**Q :** قدّاش الفلوس في كلية الطب بصفاقس؟

**R :** سامحني، السؤال هذا خارج على الاختصاص متاعي.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 16. `v2::ori::lettres::ISB::ar_tn::p0` — orientation / orientation_bac (train)
**Q :** عندي باك آداب، شنوّة نجّم نقرا في ISB؟

**R :** من بين الوثائق الرسمية المتوفّرة، هاذي الفورماسيونات اللي الشروط متاعها تذكر باك آداب :  
  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-droit-prive-isb` (non_verifie)

### 17. `v2::licence-seier-iit::modules::ar_tn::p0` — qa_grounded / modules (train)
**Q :** شنوّة المواد اللي نقراوها في licence Systèmes Électriques Intelligents & Énergies Renouvelables (SEIER)؟

**R :** حسب الوثيقة الرسمية `[licence-seier-iit]` (IIT) على **Systèmes Électriques Intelligents & Énergies Renouvelables (SEIER)**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Modules : Sciences fondamentales, Énergie et réseaux électriques, Énergies renouvelables, Automatisation et numérique (API/PLC, SCADA, IoT, IA appliquée), PFE.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[licence-seier-iit]` — https://iit.tn/licence-en-systemes-electriques-intelligents-energies-renouvelables/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-seier-iit` (non_verifie)

### 18. `v2::licence-business-administration-isb::prerequis::ar_tn::typo` — qa_grounded / prerequis (train, faute volontaire)
**Q :** شنوا الشروط باش نقرا licence Business Administration

**R :** حسب الوثيقة الرسمية `[licence-business-administration-isb]` (ISB) على **Business Administration**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Prérequis : Bac avec bons résultats en anglais et mathématiques.  
  
> Toute admission, équivalence ou dispense relève exclusivement de la décision de la commission d'admission de l'établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-business-administration-isb]` — https://isb.tn/program-lba/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-business-administration-isb` (non_verifie)

### 19. `v2::clarif::c-est-combien::ar_tn::p1` — clarification / ambiguous (validation)
**Q :** بقدّاش؟

**R :** باش نعطيك جواب دقيق ورسمي : Pourriez-vous préciser de quelle formation vous souhaitez connaître les frais de scolarité ou d'inscription (IIT ou ISB) ?


### 20. `v2::cmp::licence-business-administration-isb|licence-business-intelligence-isb::ar_tn::p0` — comparison / comparaison_debouches (train)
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

### 21. `v2::licence-droit-prive-isb::multi3::prerequis-debouches::ar_tn` — multi_turn / debouches (train)
**Q :** شنوّة هي licence Droit Privé في ISB؟

**R :** حسب الوثيقة الرسمية `[licence-droit-prive-isb]` (ISB) على **Droit Privé**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Droit civil, pénal, droit du travail, voies d'exécution, droit international privé.  
  
**Source :** `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/

**Q :** و شنوّة الشروط باش ندخلها؟

**R :** حسب الوثيقة الرسمية `[licence-droit-prive-isb]` (ISB) على **Droit Privé**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
**Source :** `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/

**Q :** و بعدها وين نجّم نخدم؟

**R :** حسب الوثيقة الرسمية `[licence-droit-prive-isb]` (ISB) على **Droit Privé**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Débouchés : Avocat, magistrat, juriste en entreprise.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-droit-prive-isb` (non_verifie)

### 22. `v2::noinfo::logement::ISB::ar_tn::p1` — no_info / no_info (train)
**Q :** فمّا مبيت للطلبة في ISB؟

**R :** للأسف، المعلومة هاذي موش موجودة في المصادر الرسمية المتوفّرة.  
  
Cette information n'est pas précisée dans le corpus officiel SmartCampus AI actuellement disponible.  
  
Nous vous invitons à contacter directement le secrétariat officiel pour obtenir une information vérifiée :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 23. `v2::offtopic::football::ar_tn::p0` — off_topic / hors_sujet (test)
**Q :** شكون ربح الماتش البارح؟

**R :** سامحني، السؤال هذا خارج على الاختصاص متاعي.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 24. `v2::ori::économie et gestion::ISB::ar_tn::p0` — orientation / orientation_bac (train)
**Q :** عندي باك اقتصاد وتصرّف، شنوّة نجّم نقرا في ISB؟

**R :** من بين الوثائق الرسمية المتوفّرة، هاذي الفورماسيونات اللي الشروط متاعها تذكر باك اقتصاد وتصرّف :  
  
- **Business Economics** (`[licence-business-economics-isb]`) — Prérequis : Bac Économie & Gestion, Mathématiques ou Sciences Expérimentales.  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-business-economics-isb]` — https://isb.tn/business-economics-2/  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-business-economics-isb` (non_verifie), `licence-droit-prive-isb` (non_verifie)

### 25. `v2::licence-seier-iit::debouches::ar_tn::p1` — qa_grounded / debouches (train)
**Q :** licence Systèmes Électriques Intelligents & Énergies Renouvelables (SEIER) وين توصّل في الخدمة؟

**R :** حسب الوثيقة الرسمية `[licence-seier-iit]` (IIT) على **Systèmes Électriques Intelligents & Énergies Renouvelables (SEIER)**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Débouchés : Ingénieur systèmes électriques intelligents, ingénieur Smart Grids, consultant transition énergétique.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[licence-seier-iit]` — https://iit.tn/licence-en-systemes-electriques-intelligents-energies-renouvelables/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-seier-iit` (non_verifie)

### 26. `v2::licence-marketing-isb::presentation::ar_tn::typo` — qa_grounded / presentation (train, faute volontaire)
**Q :** شنوا هي licence Marketing في ISB

**R :** حسب الوثيقة الرسمية `[licence-marketing-isb]` (ISB) على **Marketing**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Marketing opérationnel et digital, CRM, e-commerce, réseaux sociaux, préparation TOEIC.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-marketing-isb]` — https://isb.tn/marketing/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `licence-marketing-isb` (non_verifie)

### 27. `v2::clarif::c-est-combien::ar_tn::p0` — clarification / ambiguous (validation)
**Q :** قدّاش؟

**R :** باش نعطيك جواب دقيق ورسمي : Pourriez-vous préciser de quelle formation vous souhaitez connaître les frais de scolarité ou d'inscription (IIT ou ISB) ?


### 28. `v2::cmp::ingenierie-genie-industriel-iit|ingenierie-genie-informatique-iit::ar_tn::p0` — comparison / comparaison_frais (train)
**Q :** شنوّة الفرق بين cycle ingénieur Génie Industriel و cycle ingénieur Génie Informatique؟

**R :** هاذا اللي تقولو الوثائق الرسمية على كل فورماسيون (بالفرنسية كيما في المصدر) :  
  
**Génie Industriel** (`[ingenierie-genie-industriel-iit]`, IIT) :  
- Frais : 611 DT / 9 mois (5499 DT) + 800 DT inscription.  
  
**Génie Informatique** (`[ingenierie-genie-informatique-iit]`, IIT) :  
- Frais : 778 DT / 9 mois (soit 7002 DT) + droit d'inscription 800 DT.  
  
> ⚠️ Tarifs et frais de scolarité indicatifs : ces montants doivent être obligatoirement revalidés auprès de l'administration avant tout engagement financier.  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[ingenierie-genie-industriel-iit]` — https://iit.tn/filieres-ingenieur/genie-industriel-2/  
- `[ingenierie-genie-informatique-iit]` — https://iit.tn/filieres-ingenieur/genie-informatique-2/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `ingenierie-genie-industriel-iit` (non_verifie), `ingenierie-genie-informatique-iit` (non_verifie)

### 29. `v2::architecture-iit::multi::frais::ar_tn` — multi_turn / frais (train)
**Q :** شنوّة هي Architecture (International School of Architecture - ISA) في IIT؟

**R :** حسب الوثيقة الرسمية `[architecture-iit]` (IIT) على **Architecture (International School of Architecture - ISA)**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Cursus de 6 ans menant au Diplôme National d'Architecte.  
- Ateliers pratiques, cours intégrés, workshops.  
  
**Source :** `[architecture-iit]` — https://iit.tn/architecture-2/

**Q :** و قدّاش الفلوس متاعها؟

**R :** حسب الوثيقة الرسمية `[architecture-iit]` (IIT) على **Architecture (International School of Architecture - ISA)**، هاذي المعلومات المتوفّرة (بالفرنسية كيما في المصدر) :  
  
- Frais : 776 DT / 9 mois (soit 6984 DT de scolarité) + droit d'inscription 800 DT.  
  
> ⚠️ Tarifs et frais de scolarité indicatifs : ces montants doivent être obligatoirement revalidés auprès de l'administration avant tout engagement financier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[architecture-iit]` — https://iit.tn/architecture-2/  
  
إذا تحب تفاصيل أكثر، اتّصل بالإدارة مباشرة.

Sources : `architecture-iit` (non_verifie)

### 30. `v2::noinfo::medecine::None::ar_tn::p0` — no_info / not_offered (train)
**Q :** نجّم نقرا الطب عندكم؟

**R :** الفورماسيون هاذي موش موجودة في IIT ولا في ISB.  
  
Cette formation n'est pas proposée par l'IIT ni par l'ISB. Les formations couvertes concernent l'ingénierie, l'informatique et l'architecture (IIT) ainsi que la gestion, la finance, le marketing, la logistique et le droit des affaires (ISB).  
  
Pour toute question, vous pouvez contacter :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


## Arabizi (derja en lettres latines) (30 exemples)

### 1. `v2::clarif::quelle-est-la-meilleure-formation::arabizi::p0` — clarification / ambiguous (train)
**Q :** chnowa a7sen formation ?

**R :** Bech na3tik jaweb exact w officiel : Il n'y a pas de formation unique meilleure dans l'absolu. Quelles sont vos matières préférées, vos compétences et votre projet professionnel (informatique, ingénierie, gestion, finance) ?


### 2. `v2::cmp::licence-logistique-production-isb|licence-marketing-isb::arabizi::p0` — comparison / comparaison_debouches (train)
**Q :** chnowa el far9 bin licence Logistique et Production w licence Marketing ?

**R :** Hedha elli t9oulou el documents officiels 3la kol formation :  
  
**Logistique et Production** (`[licence-logistique-production-isb]`, ISB) :  
- Débouchés : Analyste logistique, chef de projet logistique, gestionnaire de flux de production.  
  
**Marketing** (`[licence-marketing-isb]`, ISB) :  
- Débouchés : Social Media Manager, CRM Manager, Chef de projet marketing, E-merchandiser.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-logistique-production-isb]` — https://isb.tn/logistique-et-production/  
- `[licence-marketing-isb]` — https://isb.tn/marketing/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-logistique-production-isb` (non_verifie), `licence-marketing-isb` (non_verifie)

### 3. `v2::greeting::arabizi::p1` — greeting / greeting (train)
**Q :** ahla, labes ?

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 4. `v2::master-science-finance-isb::multi3::debouches-duree::arabizi` — multi_turn / duree (train)
**Q :** chnowa hiya Master of Science in Finance (option Finance Digitale) fel ISB ?

**R :** 7asb el document officiel `[master-science-finance-isb]` (ISB) 3la **Master of Science in Finance (option Finance Digitale)**, hedhom el ma3loumet elli mawjoudin :  
  
- Trading Room simulation FX, modélisation financière Python/VBA, FinTech (IA, Blockchain, Big Data), finance islamique.  
- Mobilité internationale : ESC Clermont, Montpellier Business School, Collège de Paris.  
  
**Source :** `[master-science-finance-isb]` — https://isb.tn/program-msf/

**Q :** w ba3dha win nejjem nekhdem ?

**R :** 7asb el document officiel `[master-science-finance-isb]` (ISB) 3la **Master of Science in Finance (option Finance Digitale)**, hedhom el ma3loumet elli mawjoudin :  
  
- Débouchés : Ingénieur financier, auditeur financier, Risk Manager, analyste crédit.  
  
**Source :** `[master-science-finance-isb]` — https://isb.tn/program-msf/

**Q :** w 9adech men 3am todhom ?

**R :** 7asb el document officiel `[master-science-finance-isb]` (ISB) 3la **Master of Science in Finance (option Finance Digitale)**, hedhom el ma3loumet elli mawjoudin :  
  
- Durée indiquée dans la fiche officielle : 2 ans.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[master-science-finance-isb]` — https://isb.tn/program-msf/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `master-science-finance-isb` (non_verifie)

### 5. `v2::noinfo::date-limite::IIT::arabizi::p0` — no_info / date_limite (test)
**Q :** wa9tech e5er ajel bech n7ott el dossier mte3i fel IIT ?

**R :** Ma3lesh, el ma3louma hedhi mech mawjouda fel sources officielles.  
  
La date limite officielle de candidature n'est pas précisée dans le corpus actuel : je ne peux donc pas vous indiquer de date.  
  
Merci de contacter directement le secrétariat officiel :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 6. `v2::offtopic::cuisine::arabizi::p0` — off_topic / hors_sujet (validation)
**Q :** a3tini recette mta3 kosksi

**R :** Sam7ni, el so2el hedha kharej 3la el ikhtisas mte3i.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 7. `v2::ori::informatique::ISB::arabizi::p0` — orientation / orientation_bac (train)
**Q :** 3andi bac info, chnowa nejjem na9ra fel ISB ?

**R :** Men el documents officiels elli 3andi, hedhom el formations elli el prérequis mte3hom yodhkor bac info :  
  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-droit-prive-isb` (non_verifie)

### 8. `v2::ingenierie-genie-procedes-iit::presentation::arabizi::p2` — qa_grounded / presentation (train)
**Q :** a3tini ma3loumet 3la cycle ingénieur Génie des Procédés mta3 IIT

**R :** 7asb el document officiel `[ingenierie-genie-procedes-iit]` (IIT) 3la **Génie des Procédés**, hedhom el ma3loumet elli mawjoudin :  
  
- Transformation industrielle des matériaux, gestion énergétique, limitation des risques environnementaux.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[ingenierie-genie-procedes-iit]` — https://iit.tn/genie-des-procedes/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `ingenierie-genie-procedes-iit` (non_verifie)

### 9. `v2::mastere-marketing-digital-fr-isb::duree::arabizi::typo` — qa_grounded / duree (validation, faute volontaire)
**Q :** Mastère Marketing Digital (en français) kadech men 3am

**R :** 7asb el document officiel `[mastere-marketing-digital-fr-isb]` (ISB) 3la **Mastère Marketing Digital (en français)**, hedhom el ma3loumet elli mawjoudin :  
  
- Durée indiquée dans la fiche officielle : 2 ans.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[mastere-marketing-digital-fr-isb]` — https://isb.tn/mmd/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `mastere-marketing-digital-fr-isb` (non_verifie)

### 10. `v2::clarif::comment-faire::arabizi::p1` — clarification / ambiguous (test)
**Q :** n7eb netsajel, kifech ?

**R :** Bech na3tik jaweb exact w officiel : Les démarches dépendent de la formation choisie. Quelle filière de l'IIT ou de l'ISB vous intéresse pour que je vous détaille les étapes d'admission ?


### 11. `v2::cmp::mastere-finance-entreprise-isb|mastere-management-marketing-agroalimentaire-isb::arabizi::p0` — comparison / comparaison_debouches (train)
**Q :** chnowa el far9 bin Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière w Mastère Co-construit Management et Marketing des Produits Agroalimentaires ?

**R :** Hedha elli t9oulou el documents officiels 3la kol formation :  
  
**Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière** (`[mastere-finance-entreprise-isb]`, ISB) :  
- Débouchés : Chargé d'affaires en ingénierie financière, Risk Manager, DAF.  
  
**Mastère Co-construit Management et Marketing des Produits Agroalimentaires** (`[mastere-management-marketing-agroalimentaire-isb]`, ISB) :  
- Débouchés : Chef de produit agroalimentaire, responsable digital business agroalimentaire.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[mastere-finance-entreprise-isb]` — https://isb.tn/program-minf/  
- `[mastere-management-marketing-agroalimentaire-isb]` — https://isb.tn/management-et-marketing-des-produits-agroalimentaires/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `mastere-finance-entreprise-isb` (non_verifie), `mastere-management-marketing-agroalimentaire-isb` (non_verifie)

### 12. `v2::greeting::arabizi::p0` — greeting / greeting (train)
**Q :** aslema

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 13. `v2::master-mba-isb::multi::duree::arabizi` — multi_turn / duree (test)
**Q :** chnowa hiya Master of Business Administration (MBA) fel ISB ?

**R :** 7asb el document officiel `[master-mba-isb]` (ISB) 3la **Master of Business Administration (MBA)**, hedhom el ma3loumet elli mawjoudin :  
  
- Premier et unique MBA de Sfax.  
- Intègre l'IA dans les décisions stratégiques, le leadership et l'innovation digitale.  
  
**Source :** `[master-mba-isb]` — https://isb.tn/program-mba/

**Q :** w 9adech men 3am todhom ?

**R :** 7asb el document officiel `[master-mba-isb]` (ISB) 3la **Master of Business Administration (MBA)**, hedhom el ma3loumet elli mawjoudin :  
  
- Durée indiquée dans la fiche officielle : 2 ans.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[master-mba-isb]` — https://isb.tn/program-mba/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `master-mba-isb` (non_verifie)

### 14. `v2::noinfo::nombre-places::ISB::arabizi::p0` — no_info / no_info (validation)
**Q :** 9adech men blasa famma el 3am hedha fel ISB ?

**R :** Ma3lesh, el ma3louma hedhi mech mawjouda fel sources officielles.  
  
Cette information n'est pas précisée dans le corpus officiel SmartCampus AI actuellement disponible.  
  
Nous vous invitons à contacter directement le secrétariat officiel pour obtenir une information vérifiée :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 15. `v2::offtopic::devoir::arabizi::p0` — off_topic / hors_sujet (train)
**Q :** tnajem t7elli l'exercice mta3 el physique ?

**R :** Sam7ni, el so2el hedha kharej 3la el ikhtisas mte3i.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 16. `v2::ori::économie et gestion::IIT::arabizi::p0` — orientation / orientation_bac (train)
**Q :** 3andi bac eco w gestion, chnowa nejjem na9ra fel IIT ?

**R :** Men el documents officiels elli 3andi, hedhom el formations elli el prérequis mte3hom yodhkor bac eco w gestion :  
  
- **Licence en Informatique (4 parcours de spécialisation)** (`[licence-informatique-presentation-generale-iit]`) — Prérequis : Bac Math, Sciences, Info, Économie & Gestion, Technique.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-informatique-presentation-generale-iit]` — https://iit.tn/licences/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-informatique-presentation-generale-iit` (non_verifie)

### 17. `v2::licence-seier-iit::debouches::arabizi::p2` — qa_grounded / debouches (train)
**Q :** ba3d licence Systèmes Électriques Intelligents & Énergies Renouvelables (SEIER) win nejjem nekhdem ?

**R :** 7asb el document officiel `[licence-seier-iit]` (IIT) 3la **Systèmes Électriques Intelligents & Énergies Renouvelables (SEIER)**, hedhom el ma3loumet elli mawjoudin :  
  
- Débouchés : Ingénieur systèmes électriques intelligents, ingénieur Smart Grids, consultant transition énergétique.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[licence-seier-iit]` — https://iit.tn/licence-en-systemes-electriques-intelligents-energies-renouvelables/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-seier-iit` (non_verifie)

### 18. `v2::ingenierie-genie-industriel-iit::debouches::arabizi::typo` — qa_grounded / debouches (train, faute volontaire)
**Q :** ba3d cycle ingénieur Génie Industril chnoua najem nekhdem

**R :** 7asb el document officiel `[ingenierie-genie-industriel-iit]` (IIT) 3la **Génie Industriel**, hedhom el ma3loumet elli mawjoudin :  
  
- Débouchés : Industrie manufacturière, logistique, santé, consulting.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[ingenierie-genie-industriel-iit]` — https://iit.tn/filieres-ingenieur/genie-industriel-2/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `ingenierie-genie-industriel-iit` (non_verifie)

### 19. `v2::clarif::c-est-combien::arabizi::p0` — clarification / ambiguous (validation)
**Q :** b9adech ?

**R :** Bech na3tik jaweb exact w officiel : Pourriez-vous préciser de quelle formation vous souhaitez connaître les frais de scolarité ou d'inscription (IIT ou ISB) ?


### 20. `v2::cmp::licence-droit-des-affaires-isb|licence-finance-isb::arabizi::p0` — comparison / comparaison_debouches (train)
**Q :** chnowa el far9 bin licence Droit des Affaires w licence Finance ?

**R :** Hedha elli t9oulou el documents officiels 3la kol formation :  
  
**Droit des Affaires** (`[licence-droit-des-affaires-isb]`, ISB) :  
- Débouchés : Juriste d'entreprise, fiscaliste, conseiller juridique, avocat d'affaires.  
  
**Finance** (`[licence-finance-isb]`, ISB) :  
- Débouchés : Analyste financier, gestionnaire de risques, chef d'agence bancaire.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-droit-des-affaires-isb]` — https://isb.tn/droit-des-affaires-2/  
- `[licence-finance-isb]` — https://isb.tn/finance/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-droit-des-affaires-isb` (non_verifie), `licence-finance-isb` (non_verifie)

### 21. `v2::licence-finance-isb::multi::debouches::arabizi` — multi_turn / debouches (train)
**Q :** chnowa hiya licence Finance fel ISB ?

**R :** 7asb el document officiel `[licence-finance-isb]` (ISB) 3la **Finance**, hedhom el ma3loumet elli mawjoudin :  
  
- Marchés financiers, techniques financières internationales, gestion de portefeuille, produits dérivés, ingénierie financière.  
  
**Source :** `[licence-finance-isb]` — https://isb.tn/finance/

**Q :** w ba3dha win nejjem nekhdem ?

**R :** 7asb el document officiel `[licence-finance-isb]` (ISB) 3la **Finance**, hedhom el ma3loumet elli mawjoudin :  
  
- Débouchés : Analyste financier, gestionnaire de risques, chef d'agence bancaire.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-finance-isb]` — https://isb.tn/finance/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-finance-isb` (non_verifie)

### 22. `v2::noinfo::nombre-places::IIT::arabizi::p1` — no_info / no_info (validation)
**Q :** 9adech men talba ye5dhou fel IIT ?

**R :** Ma3lesh, el ma3louma hedhi mech mawjouda fel sources officielles.  
  
Cette information n'est pas précisée dans le corpus officiel SmartCampus AI actuellement disponible.  
  
Nous vous invitons à contacter directement le secrétariat officiel pour obtenir une information vérifiée :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 23. `v2::offtopic::meteo::arabizi::p0` — off_topic / hors_sujet (train)
**Q :** kifech bech ykoun el ta9es ghodwa fi sfax ?

**R :** Sam7ni, el so2el hedha kharej 3la el ikhtisas mte3i.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 24. `v2::ori::sciences expérimentales::ISB::arabizi::p0` — orientation / orientation_bac (train)
**Q :** 3andi bac sciences, chnowa nejjem na9ra fel ISB ?

**R :** Men el documents officiels elli 3andi, hedhom el formations elli el prérequis mte3hom yodhkor bac sciences :  
  
- **Business Economics** (`[licence-business-economics-isb]`) — Prérequis : Bac Économie & Gestion, Mathématiques ou Sciences Expérimentales.  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-business-economics-isb]` — https://isb.tn/business-economics-2/  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-business-economics-isb` (non_verifie), `licence-droit-prive-isb` (non_verifie)

### 25. `v2::licence-marketing-isb::presentation::arabizi::p3` — qa_grounded / presentation (train)
**Q :** e7kili 3la licence Marketing

**R :** 7asb el document officiel `[licence-marketing-isb]` (ISB) 3la **Marketing**, hedhom el ma3loumet elli mawjoudin :  
  
- Marketing opérationnel et digital, CRM, e-commerce, réseaux sociaux, préparation TOEIC.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-marketing-isb]` — https://isb.tn/marketing/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-marketing-isb` (non_verifie)

### 26. `v2::licence-mecatronique-iit::modules::arabizi::typo` — qa_grounded / modules (test, faute volontaire)
**Q :** shnouma l modules elli na9raw fihom fi licence Mécatronique & Systèmes Intelligents

**R :** 7asb el document officiel `[licence-mecatronique-iit]` (IIT) 3la **Mécatronique & Systèmes Intelligents**, hedhom el ma3loumet elli mawjoudin :  
  
- Modules : Informatique & IA (Python, POO, vision industrielle), Robotique mobile et drones, Automatisation & embarqué (microcontrôleurs, IoT industriel, Edge Computing), Industrie 4.0 (fabrication additive, maintenance prédictive).  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[licence-mecatronique-iit]` — https://iit.tn/licence-en-mecatronique-systemes-intelligents/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `licence-mecatronique-iit` (non_verifie)

### 27. `v2::clarif::est-ce-que-je-peux-y-acceder::arabizi::p1` — clarification / ambiguous (train)
**Q :** bech ya9blouni ?

**R :** Bech na3tik jaweb exact w officiel : Pour savoir si vous êtes éligible, pourriez-vous préciser la formation visée ainsi que votre diplôme actuel (Baccalauréat, Licence, etc.) et votre filière ?


### 28. `v2::cmp::ingenierie-genie-mecanique-iit|ingenierie-genie-procedes-iit::arabizi::p0` — comparison / comparaison_prerequis (train)
**Q :** chnowa el far9 bin cycle ingénieur Génie Mécanique w cycle ingénieur Génie des Procédés ?

**R :** Hedha elli t9oulou el documents officiels 3la kol formation :  
  
**Génie Mécanique** (`[ingenierie-genie-mecanique-iit]`, IIT) :  
- Prérequis : Prépa (MP/PC/PT) ou Licence admise.  
  
**Génie des Procédés** (`[ingenierie-genie-procedes-iit]`, IIT) :  
- Prérequis : Prépa (MP/PC/PT) ou Licence en génie des procédés, chimie, biotechnologie.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[ingenierie-genie-mecanique-iit]` — https://iit.tn/filieres-ingenieur/genie-mecanique-2/  
- `[ingenierie-genie-procedes-iit]` — https://iit.tn/genie-des-procedes/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `ingenierie-genie-mecanique-iit` (non_verifie), `ingenierie-genie-procedes-iit` (non_verifie)

### 29. `v2::mastere-marketing-digital-fr-isb::multi::debouches::arabizi` — multi_turn / debouches (validation)
**Q :** chnowa hiya Mastère Marketing Digital (en français) fel ISB ?

**R :** 7asb el document officiel `[mastere-marketing-digital-fr-isb]` (ISB) 3la **Mastère Marketing Digital (en français)**, hedhom el ma3loumet elli mawjoudin :  
  
- Approche CréaDataIA : 70 % d'enseignants experts du digital, 50 % d'intégration de l'IA générative dans le cursus.  
- Mobilité : Montpellier Business School, Y-Schools.  
  
**Source :** `[mastere-marketing-digital-fr-isb]` — https://isb.tn/mmd/

**Q :** w ba3dha win nejjem nekhdem ?

**R :** 7asb el document officiel `[mastere-marketing-digital-fr-isb]` (ISB) 3la **Mastère Marketing Digital (en français)**, hedhom el ma3loumet elli mawjoudin :  
  
- Débouchés : Social Media Manager, SEO/SEA Specialist, Brand Manager, Growth Marketer.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[mastere-marketing-digital-fr-isb]` — https://isb.tn/mmd/  
  
Ken t7eb tafasil akther, ettasel bel administration directement.

Sources : `mastere-marketing-digital-fr-isb` (non_verifie)

### 30. `v2::noinfo::pharmacie::None::arabizi::p0` — no_info / not_offered (train)
**Q :** 3andkom formation fel pharmacie ?

**R :** El formation hedhi mech mawjouda fel IIT wala fel ISB.  
  
Cette formation n'est pas proposée par l'IIT ni par l'ISB. Les formations couvertes concernent l'ingénierie, l'informatique et l'architecture (IIT) ainsi que la gestion, la finance, le marketing, la logistique et le droit des affaires (ISB).  
  
Pour toute question, vous pouvez contacter :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


## Mélange français / tunisien (30 exemples)

### 1. `v2::clarif::comment-faire::mixed::p0` — clarification / ambiguous (test)
**Q :** comment faire, kifech ?

**R :** Bech na3tik une réponse exacte w officielle : Les démarches dépendent de la formation choisie. Quelle filière de l'IIT ou de l'ISB vous intéresse pour que je vous détaille les étapes d'admission ?


### 2. `v2::cmp::licence-business-intelligence-isb|licence-droit-des-affaires-isb::mixed::p0` — comparison / comparaison_debouches (train)
**Q :** j'hésite bin licence Business Intelligence (bilingue) w licence Droit des Affaires, chnowa la différence ?

**R :** Voici ce que disent les documents officiels 3la kol formation :  
  
**Business Intelligence (bilingue)** (`[licence-business-intelligence-isb]`, ISB) :  
- Débouchés : BI Analyst, Data Analyst, BI Consultant, AI & BI Specialist.  
  
**Droit des Affaires** (`[licence-droit-des-affaires-isb]`, ISB) :  
- Débouchés : Juriste d'entreprise, fiscaliste, conseiller juridique, avocat d'affaires.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-business-intelligence-isb]` — https://isb.tn/business-intelligence/  
- `[licence-droit-des-affaires-isb]` — https://isb.tn/droit-des-affaires-2/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-business-intelligence-isb` (non_verifie), `licence-droit-des-affaires-isb` (non_verifie)

### 3. `v2::greeting::mixed::p0` — greeting / greeting (train)
**Q :** Salut, ahla !

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 4. `v2::licence-finance-isb::multi::debouches::mixed` — multi_turn / debouches (train)
**Q :** Salut, chnowa le programme mta3 licence Finance ?

**R :** 7asb el document officiel `[licence-finance-isb]` (ISB) 3la **Finance**, voici les infos disponibles :  
  
- Marchés financiers, techniques financières internationales, gestion de portefeuille, produits dérivés, ingénierie financière.  
  
**Source :** `[licence-finance-isb]` — https://isb.tn/finance/

**Q :** w les débouchés ba3dha ?

**R :** 7asb el document officiel `[licence-finance-isb]` (ISB) 3la **Finance**, voici les infos disponibles :  
  
- Débouchés : Analyste financier, gestionnaire de risques, chef d'agence bancaire.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-finance-isb]` — https://isb.tn/finance/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-finance-isb` (non_verifie)

### 5. `v2::noinfo::logement::IIT::mixed::p1` — no_info / no_info (train)
**Q :** famma une résidence étudiante fel IIT ?

**R :** Désolé, el ma3louma hedhi mech mawjouda fel sources officielles.  
  
Cette information n'est pas précisée dans le corpus officiel SmartCampus AI actuellement disponible.  
  
Nous vous invitons à contacter directement le secrétariat officiel pour obtenir une information vérifiée :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 6. `v2::offtopic::devoir::mixed::p0` — off_topic / hors_sujet (train)
**Q :** tnajem résoudre mon exercice de physique ?

**R :** Désolé, had el question hors de mon périmètre.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 7. `v2::ori::sciences expérimentales::ISB::mixed::p0` — orientation / orientation_bac (train)
**Q :** j'ai un bac sciences, chnowa les formations elli nejjem na9raha fel ISB ?

**R :** Parmi les documents officiels elli 3andi, voici les formations elli el prérequis mte3hom yodhkor bac sciences :  
  
- **Business Economics** (`[licence-business-economics-isb]`) — Prérequis : Bac Économie & Gestion, Mathématiques ou Sciences Expérimentales.  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-business-economics-isb]` — https://isb.tn/business-economics-2/  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-business-economics-isb` (non_verifie), `licence-droit-prive-isb` (non_verifie)

### 8. `v2::mastere-comptabilite-isb::debouches::mixed::p1` — qa_grounded / debouches (validation)
**Q :** après le Mastère Professionnel en Comptabilité, chnowa les métiers elli nejjem na3malhom ?

**R :** 7asb el document officiel `[mastere-comptabilite-isb]` (ISB) 3la **Mastère Professionnel en Comptabilité**, voici les infos disponibles :  
  
- Débouchés : Auditeur interne, contrôleur de gestion, expert-comptable.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[mastere-comptabilite-isb]` — https://isb.tn/program-mpc/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `mastere-comptabilite-isb` (non_verifie)

### 9. `v2::licence-business-administration-isb::debouches::mixed::typo` — qa_grounded / debouches (train, faute volontaire)
**Q :** les debouchés mtaa licence Business Administration shnouma

**R :** 7asb el document officiel `[licence-business-administration-isb]` (ISB) 3la **Business Administration**, voici les infos disponibles :  
  
- Débouchés : Chef d'entreprise, chef des opérations, consultant en gestion, poursuite en MBA.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[licence-business-administration-isb]` — https://isb.tn/program-lba/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-business-administration-isb` (non_verifie)

### 10. `v2::clarif::quelle-est-la-meilleure-formation::mixed::p0` — clarification / ambiguous (train)
**Q :** chnowa la meilleure formation ?

**R :** Bech na3tik une réponse exacte w officielle : Il n'y a pas de formation unique meilleure dans l'absolu. Quelles sont vos matières préférées, vos compétences et votre projet professionnel (informatique, ingénierie, gestion, finance) ?


### 11. `v2::cmp::mastere-finance-entreprise-isb|mastere-marketing-distribution-relation-client-isb::mixed::p0` — comparison / comparaison_debouches (train)
**Q :** j'hésite bin Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière w Mastère Professionnel Marketing : Distribution et Relation Client, chnowa la différence ?

**R :** Voici ce que disent les documents officiels 3la kol formation :  
  
**Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière** (`[mastere-finance-entreprise-isb]`, ISB) :  
- Débouchés : Chargé d'affaires en ingénierie financière, Risk Manager, DAF.  
  
**Mastère Professionnel Marketing : Distribution et Relation Client** (`[mastere-marketing-distribution-relation-client-isb]`, ISB) :  
- Débouchés : Category Manager, Chef de projet CRM, Responsable e-commerce.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[mastere-finance-entreprise-isb]` — https://isb.tn/program-minf/  
- `[mastere-marketing-distribution-relation-client-isb]` — https://isb.tn/marketing-distribution-et-relation-client/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `mastere-finance-entreprise-isb` (non_verifie), `mastere-marketing-distribution-relation-client-isb` (non_verifie)

### 12. `v2::greeting::mixed::p1` — greeting / greeting (train)
**Q :** Coucou, aslema

**R :** Marhba bik fi SmartCampus AI ! 🎓  
  
Je suis votre assistant pour vous orienter sur les filières officielles de l'**IIT** (Institut International de Technologie) et de l'**ISB** (International School of Business).  
Je peux vous renseigner sur les programmes d'études, les conditions d'admission, les bourses et les tarifs indicatifs.  
  
Comment puis-je vous aider aujourd'hui ?


### 13. `v2::mastere-comptabilite-isb::multi::duree::mixed` — multi_turn / duree (validation)
**Q :** Salut, chnowa le programme mta3 Mastère Professionnel en Comptabilité ?

**R :** 7asb el document officiel `[mastere-comptabilite-isb]` (ISB) 3la **Mastère Professionnel en Comptabilité**, voici les infos disponibles :  
  
- Préparation au CES de révision comptable (concours national).  
- Normes IFRS, fiscalité des sociétés, audit financier et organisationnel.  
  
**Source :** `[mastere-comptabilite-isb]` — https://isb.tn/program-mpc/

**Q :** w la durée 9adech ?

**R :** 7asb el document officiel `[mastere-comptabilite-isb]` (ISB) 3la **Mastère Professionnel en Comptabilité**, voici les infos disponibles :  
  
- Durée indiquée dans la fiche officielle : 2 ans.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[mastere-comptabilite-isb]` — https://isb.tn/program-mpc/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `mastere-comptabilite-isb` (non_verifie)

### 14. `v2::noinfo::nombre-places::IIT::mixed::p1` — no_info / no_info (validation)
**Q :** la capacité d'accueil fel IIT 9adech ?

**R :** Désolé, el ma3louma hedhi mech mawjouda fel sources officielles.  
  
Cette information n'est pas précisée dans le corpus officiel SmartCampus AI actuellement disponible.  
  
Nous vous invitons à contacter directement le secrétariat officiel pour obtenir une information vérifiée :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 15. `v2::offtopic::football::mixed::p0` — off_topic / hors_sujet (test)
**Q :** chkoun gagné le match lbare7 ?

**R :** Désolé, had el question hors de mon périmètre.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 16. `v2::ori::informatique::ISB::mixed::p0` — orientation / orientation_bac (train)
**Q :** j'ai un bac info, chnowa les formations elli nejjem na9raha fel ISB ?

**R :** Parmi les documents officiels elli 3andi, voici les formations elli el prérequis mte3hom yodhkor bac info :  
  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-droit-prive-isb` (non_verifie)

### 17. `v2::master-mba-isb::prerequis::mixed::p2` — qa_grounded / prerequis (test)
**Q :** les conditions bech nodkhol Master of Business Administration (MBA) chnouma ?

**R :** 7asb el document officiel `[master-mba-isb]` (ISB) 3la **Master of Business Administration (MBA)**, voici les infos disponibles :  
  
- Prérequis : Licence ou maîtrise en gestion ou ingénierie, maîtrise de l'anglais et du français, entretien.  
  
> Toute admission, équivalence ou dispense relève exclusivement de la décision de la commission d'admission de l'établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[master-mba-isb]` — https://isb.tn/program-mba/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `master-mba-isb` (non_verifie)

### 18. `v2::master-marketing-digital-anglais-isb::presentation::mixed::typo` — qa_grounded / presentation (train, faute volontaire)
**Q :** salut, chnoua le programme mtaa Master Marketing Digital (en anglais)

**R :** 7asb el document officiel `[master-marketing-digital-anglais-isb]` (ISB) 3la **Master Marketing Digital (en anglais)**, voici les infos disponibles :  
  
- UX/UI, Marketing Automation, Data Mining, Mobile Marketing, Web Analytics, SEO/SEA, Google Ads.  
- Mobilité possible à Montpellier Business School.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/  
  
**Source :** `[master-marketing-digital-anglais-isb]` — https://isb.tn/mmd-en/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `master-marketing-digital-anglais-isb` (non_verifie)

### 19. `v2::clarif::c-est-combien::mixed::p1` — clarification / ambiguous (validation)
**Q :** ça coûte 9adech ?

**R :** Bech na3tik une réponse exacte w officielle : Pourriez-vous préciser de quelle formation vous souhaitez connaître les frais de scolarité ou d'inscription (IIT ou ISB) ?


### 20. `v2::cmp::ingenierie-genie-informatique-iit|ingenierie-genie-procedes-iit::mixed::p0` — comparison / comparaison_frais (train)
**Q :** j'hésite bin cycle ingénieur Génie Informatique w cycle ingénieur Génie des Procédés, chnowa la différence ?

**R :** Voici ce que disent les documents officiels 3la kol formation :  
  
**Génie Informatique** (`[ingenierie-genie-informatique-iit]`, IIT) :  
- Frais : 778 DT / 9 mois (soit 7002 DT) + droit d'inscription 800 DT.  
  
**Génie des Procédés** (`[ingenierie-genie-procedes-iit]`, IIT) :  
- Frais : 611 DT / 9 mois (soit 5499 DT) + 800 DT inscription.  
  
> ⚠️ Tarifs et frais de scolarité indicatifs : ces montants doivent être obligatoirement revalidés auprès de l'administration avant tout engagement financier.  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[ingenierie-genie-informatique-iit]` — https://iit.tn/filieres-ingenieur/genie-informatique-2/  
- `[ingenierie-genie-procedes-iit]` — https://iit.tn/genie-des-procedes/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `ingenierie-genie-informatique-iit` (non_verifie), `ingenierie-genie-procedes-iit` (non_verifie)

### 21. `v2::ingenierie-genie-procedes-iit::multi::debouches::mixed` — multi_turn / debouches (train)
**Q :** Salut, chnowa le programme mta3 cycle ingénieur Génie des Procédés ?

**R :** 7asb el document officiel `[ingenierie-genie-procedes-iit]` (IIT) 3la **Génie des Procédés**, voici les infos disponibles :  
  
- Transformation industrielle des matériaux, gestion énergétique, limitation des risques environnementaux.  
  
**Source :** `[ingenierie-genie-procedes-iit]` — https://iit.tn/genie-des-procedes/

**Q :** w les débouchés ba3dha ?

**R :** 7asb el document officiel `[ingenierie-genie-procedes-iit]` (IIT) 3la **Génie des Procédés**, voici les infos disponibles :  
  
- Débouchés : Industries chimique, pharmaceutique, agroalimentaire, pétrolière, énergie.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[ingenierie-genie-procedes-iit]` — https://iit.tn/genie-des-procedes/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `ingenierie-genie-procedes-iit` (non_verifie)

### 22. `v2::noinfo::pharmacie::None::mixed::p1` — no_info / not_offered (train)
**Q :** je veux devenir pharmacien, chnowa na9ra 3andkom ?

**R :** Désolé, cette formation mech mawjouda fel IIT wala fel ISB.  
  
Cette formation n'est pas proposée par l'IIT ni par l'ISB. Les formations couvertes concernent l'ingénierie, l'informatique et l'architecture (IIT) ainsi que la gestion, la finance, le marketing, la logistique et le droit des affaires (ISB).  
  
Pour toute question, vous pouvez contacter :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/


### 23. `v2::offtopic::meteo::mixed::p0` — off_topic / hors_sujet (train)
**Q :** la météo ghodwa fi Sfax kifech ?

**R :** Désolé, had el question hors de mon périmètre.  
  
Je suis l'assistant d'orientation de l'IIT et de l'ISB : cette question sort de mon périmètre et je ne peux pas y répondre de manière fiable.  
  
Je peux en revanche vous renseigner sur les formations de l'IIT et de l'ISB, leurs conditions d'admission, les bourses et les frais indicatifs, à partir des documents officiels.


### 24. `v2::ori::technique::ISB::mixed::p0` — orientation / orientation_bac (train)
**Q :** j'ai un bac technique, chnowa les formations elli nejjem na9raha fel ISB ?

**R :** Parmi les documents officiels elli 3andi, voici les formations elli el prérequis mte3hom yodhkor bac technique :  
  
- **Droit Privé** (`[licence-droit-prive-isb]`) — Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info.  
  
> Cette liste se limite aux extraits fournis et ne vaut pas décision d'admission : la commission de l'établissement statue après étude du dossier.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[licence-droit-prive-isb]` — https://isb.tn/droit-prive-2/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-droit-prive-isb` (non_verifie)

### 25. `v2::architecture-iit::prerequis::mixed::p0` — qa_grounded / prerequis (train)
**Q :** les prérequis mta3 Architecture (International School of Architecture - ISA) chnouma ?

**R :** 7asb el document officiel `[architecture-iit]` (IIT) 3la **Architecture (International School of Architecture - ISA)**, voici les infos disponibles :  
  
- Admission : Préinscription, entretien avec un responsable, dossier (bac, relevé de notes, CIN/passeport).  
  
> Toute admission, équivalence ou dispense relève exclusivement de la décision de la commission d'admission de l'établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[architecture-iit]` — https://iit.tn/architecture-2/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `architecture-iit` (non_verifie)

### 26. `v2::licence-seier-iit::debouches::mixed::typo` — qa_grounded / debouches (train, faute volontaire)
**Q :** les debouchés mtaa licence Systèmes Électriques Intelligents & Énergies Renouvelables (SEIER) shnouma

**R :** 7asb el document officiel `[licence-seier-iit]` (IIT) 3la **Systèmes Électriques Intelligents & Énergies Renouvelables (SEIER)**, voici les infos disponibles :  
  
- Débouchés : Ingénieur systèmes électriques intelligents, ingénieur Smart Grids, consultant transition énergétique.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[licence-seier-iit]` — https://iit.tn/licence-en-systemes-electriques-intelligents-energies-renouvelables/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-seier-iit` (non_verifie)

### 27. `v2::clarif::est-ce-que-je-peux-y-acceder::mixed::p0` — clarification / ambiguous (train)
**Q :** est-ce que nejjem nodkhol ?

**R :** Bech na3tik une réponse exacte w officielle : Pour savoir si vous êtes éligible, pourriez-vous préciser la formation visée ainsi que votre diplôme actuel (Baccalauréat, Licence, etc.) et votre filière ?


### 28. `v2::cmp::mastere-finance-entreprise-isb|mastere-management-marketing-agroalimentaire-isb::mixed::p0` — comparison / comparaison_debouches (train)
**Q :** j'hésite bin Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière w Mastère Co-construit Management et Marketing des Produits Agroalimentaires, chnowa la différence ?

**R :** Voici ce que disent les documents officiels 3la kol formation :  
  
**Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière** (`[mastere-finance-entreprise-isb]`, ISB) :  
- Débouchés : Chargé d'affaires en ingénierie financière, Risk Manager, DAF.  
  
**Mastère Co-construit Management et Marketing des Produits Agroalimentaires** (`[mastere-management-marketing-agroalimentaire-isb]`, ISB) :  
- Débouchés : Chef de produit agroalimentaire, responsable digital business agroalimentaire.  
  
> Le choix dépend de votre profil et de votre projet professionnel ; l'admission relève de la commission de chaque établissement.  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
**Sources :**  
- `[mastere-finance-entreprise-isb]` — https://isb.tn/program-minf/  
- `[mastere-management-marketing-agroalimentaire-isb]` — https://isb.tn/management-et-marketing-des-produits-agroalimentaires/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `mastere-finance-entreprise-isb` (non_verifie), `mastere-management-marketing-agroalimentaire-isb` (non_verifie)

### 29. `v2::licence-systemes-embarques-iot-iit::multi::debouches::mixed` — multi_turn / debouches (train)
**Q :** Salut, chnowa le programme mta3 licence Systèmes Embarqués & Internet des Objets (IoT) ?

**R :** 7asb el document officiel `[licence-systemes-embarques-iot-iit]` (IIT) 3la **Systèmes Embarqués & Internet des Objets (IoT)**, voici les infos disponibles :  
  
- Électronique numérique, systèmes embarqués, RTOS, SoC, réseaux industriels et sans fil, sécurité IoT, virtualisation & Cloud, IA embarquée (Edge AI) pour l'Industrie 4.0.  
  
**Source :** `[licence-systemes-embarques-iot-iit]` — https://iit.tn/systemes-embarques-internet-des-objets-iot/

**Q :** w les débouchés ba3dha ?

**R :** 7asb el document officiel `[licence-systemes-embarques-iot-iit]` (IIT) 3la **Systèmes Embarqués & Internet des Objets (IoT)**, voici les infos disponibles :  
  
- Débouchés : Embedded Systems Engineer, IoT Engineer, Firmware Developer.  
  
> ℹ️ Statut du document : non vérifié — information à confirmer auprès de l'établissement.  
  
Contact : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
  
**Source :** `[licence-systemes-embarques-iot-iit]` — https://iit.tn/systemes-embarques-internet-des-objets-iot/  
  
Ken t7eb plus de détails, contacti l'administration directement.

Sources : `licence-systemes-embarques-iot-iit` (non_verifie)

### 30. `v2::noinfo::medecine::None::mixed::p1` — no_info / not_offered (train)
**Q :** vous avez une fac de médecine, walla le ?

**R :** Désolé, cette formation mech mawjouda fel IIT wala fel ISB.  
  
Cette formation n'est pas proposée par l'IIT ni par l'ISB. Les formations couvertes concernent l'ingénierie, l'informatique et l'architecture (IIT) ainsi que la gestion, la finance, le marketing, la logistique et le droit des affaires (ISB).  
  
Pour toute question, vous pouvez contacter :  
• **IIT** : ameni.trigui@iit.ens.tn / (+216) 74 465 020 / https://iit.tn/  
• **ISB** : contact@isb.ens.tn / scolarite@isb.ens.tn / (+216) 74 465 020 / https://isb.tn/

