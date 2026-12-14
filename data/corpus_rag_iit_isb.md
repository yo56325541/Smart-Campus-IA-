# CORPUS RAG — IIT & ISB (Sfax)

> **Projet :** SmartCampus AI — Orientation universitaire  
> **Sources officielles :** [https://iit.tn/](https://iit.tn/) · [https://isb.tn/](https://isb.tn/)  
> **Date de collecte :** 2026-12-12 (instantané : data/sources_officielles/2026-12-12/)  
> **Version de préparation :** 2.0 (texte ré-extrait des pages officielles ; script : scripts/build_corpus_officiel.py ; version 1.0 dans backups/corpus_avant_reextraction_20261212/)  

---

## Règles d'utilisation pour le RAG
1. Chaque bloc `DOCUMENT` constitue une unité documentaire source.
2. Conserver `document_id`, `etablissement`, `source_url`, `type` et `statut_verification` dans les métadonnées de chaque chunk.
3. Ne jamais présenter une information marquée `non_verifie`, `à confirmer`, `partielle` ou `manquante` comme une information officielle confirmée.
4. En cas d'information absente, répondre qu'elle n'est pas précisée dans le corpus et orienter vers le contact officiel si disponible.
5. Les frais, dates limites, campagnes d'admission et coordonnées doivent être revalidés avant toute réponse engageante.
6. Les réponses générées doivent citer le nom du document et son `source_url`.
7. Ne pas déduire une équivalence de diplôme, une admissibilité ou une décision d'admission à partir d'une simple proximité de spécialité.

---

## Documents IIT (Institut International de Technologie)

### DOCUMENT : frais-et-conditions-generales-iit
- **document_id** : `frais-et-conditions-generales-iit`
- **source_url** : https://iit.tn/test/procedure-et-frais-dinscription/
- **type** : frais / admission
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`

Frais de scolarité (indicatifs, 1ère année) : Cycle préparatoire : 556 DT / 9 mois (national), 234 € / 9 mois (international). Licences SEIER et Mécatronique : 567 DT / 9 mois (national), 167 € / 9 mois (international). Licences informatique (Réseaux & Cybersécurité, Embarqués & IoT, Big Data, Génie Logiciel) : 667 DT / 9 mois (national), 189 € / 9 mois (international). Ingénierie Génie Informatique : 778 DT / 9 mois (national), 234 € / 9 mois (international). Ingénierie Génie des Procédés et Génie Industriel : 611 DT / 9 mois (national), 234 € / 9 mois (international). Architecture : 776 DT / 9 mois (national), 278 € / 9 mois (international). Conditions générales : Droit d'inscription : 800 DT (tunisiens) ou 800 € (internationaux), en supplément des frais de scolarité. Les frais indiqués sont donnés à titre indicatif ; contacter l'IIT pour les montants à jour. Majoration annuelle de 5 % à partir de la deuxième année. Réduction de 5 % en cas de paiement total à l'inscription. L'inscription est ferme et définitive, sans remboursement. Frais affichés sur les fiches des filières (non repris sur la page des frais) : Ingénierie Génie Mécanique : 611 DT / 9 mois (national), 234 € / 9 mois (international). Ingénierie Génie Civil : 556 DT / 9 mois (national), 234 € / 9 mois (international). Les montants par formation proviennent des fiches de chaque formation ; la page « Procédure et frais d'inscription » donne les règles générales. Les nouveaux prix ne s'appliquent qu'aux nouveaux étudiants. La majoration annuelle de 5 % ne s'applique pas au département Architecture à partir de la 4e année et jusqu'à la 6e année (tarifs stables). En cas d'abandon en cours d'année, l'étudiant doit payer la totalité des frais de scolarité. Les étudiants internationaux paient selon le taux de change enregistré au 1er octobre de l'année en cours. Paiement par virement bancaire au compte de l'IIT (coordonnées sur la page officielle). La politique des bourses de l'IIT reste en vigueur.

### DOCUMENT : procedure-admission-ingenierie-iit
- **document_id** : `procedure-admission-ingenierie-iit`
- **source_url** : https://iit.tn/test/procedure-et-frais-dinscription/
- **type** : admission
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **niveau** : ingenierie

Admission en cycle ingénieur par concours sur dossier, entretien de validation et test d'admission. La commission d'admission comprend au moins trois enseignants. Résultat possible : accepté, refusé ou liste d'attente. La candidature à toutes les filières d'ingénierie se fait par préinscription en ligne, pour les candidats tunisiens et internationaux. Pour chaque filière, la commission fait un premier tri selon les critères d'admission (document PDF des critères). Documents à présenter à l'entretien : copies certifiées conformes du bac, des diplômes, des relevés de notes de chaque année et des attestations de réussite. Objet de l'entretien : vérifier le champ et le niveau des formations antérieures du candidat.

### DOCUMENT : bourses-iit
- **document_id** : `bourses-iit`
- **source_url** : https://iit.tn/test/bourse/
- **type** : bourse
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`

4 types de bourses : Excellence, Performance, Notoriété, Aide sociale et besoins spéciaux. Plafond : 10 % des nouveaux inscrits. La demande de bourse doit être déposée au plus tard dans la semaine suivant l'inscription. La bourse n'est valable que pour l'année universitaire en cours. L'aide sociale et besoins spéciaux est accordée après avis de la commission, selon les modalités et limites fixées. Une commission nommée par le Directeur étudie les demandes et établit la liste des bénéficiaires. Formulation exacte de la page : demandes « présentées après une semaine de la date d'inscription au maximum » (délai à confirmer auprès de l'IIT).

### DOCUMENT : criteres-admission-ingenierie-iit-pdf
- **document_id** : `criteres-admission-ingenierie-iit-pdf`
- **source_url** : https://iit.tn/wp-content/uploads/2026/10/Criteres_d_admission.pdf
- **type** : admission
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **niveau** : ingenierie

Pour être admis en cycle ingénieur, le candidat doit remplir l'une des deux conditions selon la filière : (1) avoir un diplôme de préparatoire (MP/PC/PT), ou (2) avoir une licence dans une des spécialités listées par filière. Le PDF couvre 5 filières : Génie Civil, Génie Industriel, Génie Mécanique, Génie des Procédés, Génie Informatique. Document DC-SC-17 du 17/06/2025. Génie Civil : avoir un diplôme de préparatoire, ou une licence parmi : Génie civil, Construction, Construction métallique, Planification et gestion des travaux, Infrastructures, Travaux publics, Ponts et routes, Gestion des chantiers. Génie Industriel : avoir un diplôme de préparatoire (MP/PC/PT), ou une licence parmi : Maintenance industrielle, Maîtrise et gestion de la qualité, Gestion des systèmes industriels, Optimisation et recherche opérationnelle, Logistique industrielle, Mathématiques et informatique, Mathématiques, Industries des plastiques, Mathématiques appliquées, Conception et fabrication mécaniques, Physique et chimie, Mécanique et informatique industrielle, Physique, Énergie et environnement, Logistique des opérations internationales, Logistique de la distribution. Génie Mécanique : avoir un diplôme de préparatoire (MP/PC/PT), ou une licence parmi : Maintenance industrielle, Électromécanique, Conception et fabrication mécaniques, Conception et production intégrées, Construction mécanique et fabrication, Industrie des plastiques, Mécatronique, Construction métallique, Sciences et ingénierie des matériaux, Hydroélectromécanique, Structures métalliques et forge, Énergie, Entretien automobile, Mécanique industrielle. Génie des Procédés : avoir un diplôme de préparatoire (MP/PC/PT), ou une licence parmi : Génie des procédés industriels, Génie chimique, Procédés biotechnologiques, Chimie industrielle, Génie des procédés chimiques, Génie des procédés alimentaires. Génie Informatique : avoir un diplôme de préparatoire (MP/PC/PT), ou une licence parmi : Sciences de l’information, Ingénierie des systèmes d’information, Technologies de l’information, Automatisation et informatique industrielle, Systèmes automatisés et réseaux industriels, Ingénierie de l’information, Informatique de gestion, Mathématiques, Mathématiques appliquées, Sciences et technologies de l’information et de la communication, Électronique et électrotechnique, Informatique de précision et appareils mobiles, Informatique et multimédia, Ingénierie logicielle et systèmes d’information, Ingénierie des réseaux et des systèmes, Systèmes mobiles et Internet des objets, Développement des systèmes d’information, Systèmes portables et mobiles, Réseaux et services informatiques, Multimédia et développement web, Intelligence d’affaires, Services électroniques dans le monde des affaires, Systèmes d’information dans le monde des affaires, Mathématiques et informatique.

### DOCUMENT : cycle-preparatoire-iit
- **document_id** : `cycle-preparatoire-iit`
- **source_url** : https://iit.tn/prepa/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Cycle préparatoire aux grandes écoles d'ingénieurs
- **niveau** : prepa
- **langue_formation** : FR
- **contact** : ameni.trigui@iit.ens.tn

Cycle préparatoire aux grandes écoles d'ingénieur, accessible à partir d'un baccalauréat scientifique (mathématiques, sciences expérimentales, informatique ou technique). Matières MP1 et MP2 : Physique, Analyse, Algèbre, Chimie, Informatique, S.T.A, Anglais, Français. Frais : 556 DT / 9 mois (national, soit 5004 DT de scolarité), 234 € / 9 mois (international). Droit d'inscription : 800 DT / 800 €. Les frais affichés valent pour la première année (nouveaux étudiants) ; majoration de 5 % par an à partir de la deuxième année.

### DOCUMENT : licence-seier-iit
- **document_id** : `licence-seier-iit`
- **source_url** : https://iit.tn/licence-en-systemes-electriques-intelligents-energies-renouvelables/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Systèmes Électriques Intelligents & Énergies Renouvelables (SEIER)
- **niveau** : licence
- **langue_formation** : FR / EN
- **contact** : amira.bouaziz@iit.ens.tn

Licence en systèmes électriques intelligents, Smart Grids, énergies renouvelables (solaire photovoltaïque, éolien, stockage), IA et IoT. Prérequis : Bac scientifique (Math, Sciences, Info, Technique). Frais : 567 DT / 9 mois (soit 5103 DT de scolarité) + droit d'inscription 800 DT. Modules : Sciences fondamentales, Énergie et réseaux électriques, Énergies renouvelables, Automatisation et numérique (API/PLC, SCADA, IoT, IA appliquée), PFE. Débouchés : Ingénieur systèmes électriques intelligents, ingénieur Smart Grids, consultant transition énergétique. Frais international : 167 € / 9 mois. Les frais affichés valent pour la première année (nouveaux étudiants) ; majoration de 5 % par an à partir de la deuxième année. Principaux modules (page officielle) : Sciences fondamentales, Mathématiques, Physique appliquée, Électrotechnique, Électronique de puissance, Énergie et réseaux électriques, Réseaux électriques, Smart Grids, Production d’énergie électrique, Distribution et qualité de l’énergie, Énergies renouvelables, Énergie solaire photovoltaïque, Énergie éolienne, Stockage de l’énergie, Gestion énergétique, Automatisation et numérique, Automatique, Automates programmables industriels (API/PLC), Supervision industrielle (SCADA), Internet des Objets (IoT), Intelligence Artificielle appliquée à l’énergie, Professionnalisation, Projets tutorés, Travaux pratiques en laboratoire, Stage en entreprise, Projet de fin d’études (PFE). Métiers cités par la page officielle : Ingénieur en systèmes électriques intelligents, Ingénieur en énergies renouvelables, Ingénieur Smart Grids et réseaux électriques, Ingénieur en automatisme et contrôle industriel, Responsable efficacité énergétique, Consultant en transition énergétique, Chef de projet en énergie, Ingénieur exploitation et maintenance des installations électriques, Chargé d’études en bureaux d’ingénierie, Expert en gestion énergétique des bâtiments et des industries. Formation orientée pratique : travaux de laboratoire, projets tutorés, stages en entreprise et PFE.

### DOCUMENT : licence-mecatronique-iit
- **document_id** : `licence-mecatronique-iit`
- **source_url** : https://iit.tn/licence-en-mecatronique-systemes-intelligents/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Mécatronique & Systèmes Intelligents
- **niveau** : licence
- **langue_formation** : FR / EN
- **contact** : amira.bouaziz@iit.ens.tn

Parcours combinant robotique, intelligence artificielle, systèmes embarqués et automatisation industrielle 4.0. Prérequis : Bac scientifique. Frais : 567 DT / 9 mois (5103 DT) + 800 DT inscription. Modules : Informatique & IA (Python, POO, vision industrielle), Robotique mobile et drones, Automatisation & embarqué (microcontrôleurs, IoT industriel, Edge Computing), Industrie 4.0 (fabrication additive, maintenance prédictive). Débouchés : Ingénieur mécatronique, robotique, systèmes embarqués, IoT industriel. Frais international : 167 € / 9 mois. Les frais affichés valent pour la première année (nouveaux étudiants) ; majoration de 5 % par an à partir de la deuxième année. Principaux modules (page officielle) : Fondamentaux scientifiques, Mathématiques, Physique, Électronique analogique et numérique, Circuits électriques, Matériaux pour l’ingénieur, Informatique & Intelligence Artificielle, Algorithmique et programmation Python, Programmation orientée objet, Intelligence Artificielle, Vision industrielle et traitement d’images, Mécatronique & Robotique, Introduction à la robotique, Robotique mobile et drones, Cinématique et dynamique des robots, Systèmes mécatroniques, Automatisation & Systèmes embarqués, Microcontrôleurs, Architecture et programmation embarquée, Systèmes temps réel, IoT industriel & Edge Computing, Automatique et régulation, Commande numérique, Industrie 4.0, Fabrication additive (Impression 3D), Simulation industrielle, Maintenance prédictive 4.0, Cybersécurité des systèmes industriels, Professionnalisation, Développement personnel et professionnel, Entrepreneuriat et innovation, Stages en entreprise, Projet de Fin d’Études (PFE). Métiers cités par la page officielle : Ingénieur en mécatronique, Ingénieur robotique, Ingénieur en automatisme et contrôle, Ingénieur systèmes embarqués, Ingénieur IoT industriel, Ingénieur en vision industrielle, Ingénieur en Intelligence Artificielle appliquée à l’industrie, Ingénieur maintenance 4.0, Chef de projet en automatisation industrielle, Consultant en transformation digitale industrielle, Ingénieur R&D, Entrepreneur dans les technologies innovantes. La formation permet d'intégrer le monde professionnel ou de poursuivre en cycle ingénieur.

### DOCUMENT : licence-informatique-presentation-generale-iit
- **document_id** : `licence-informatique-presentation-generale-iit`
- **source_url** : https://iit.tn/licences/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Licence en Informatique (4 parcours de spécialisation)
- **niveau** : licence
- **langue_formation** : FR / EN
- **contact** : Omar.Khrouf@iit.ens.tn

Licence en Informatique déclinée en 4 parcours : Réseaux & Cybersécurité, Systèmes Embarqués & IoT, Big Data & Analyse de données, Génie Logiciel & Systèmes Intelligents. Prérequis : Bac Math, Sciences, Info, Économie & Gestion, Technique. Frais : 667 DT / 9 mois (soit 6003 DT de scolarité) + 800 DT droit d'inscription. Passerelle naturelle vers le Cycle Ingénieur accrédité EURO-INF Master. Frais international : 189 € / 9 mois ; droit d'inscription 800 € pour les internationaux. Les frais affichés valent pour la première année (nouveaux étudiants) ; majoration de 5 % par an à partir de la deuxième année. L'IIT propose aussi deux licences technologiques : Systèmes Électriques Intelligents & Énergies Renouvelables, et Mécatronique & Systèmes Intelligents.

### DOCUMENT : licence-reseaux-cybersecurite-iit
- **document_id** : `licence-reseaux-cybersecurite-iit`
- **source_url** : https://iit.tn/reseaux-et-cybersecurite/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Réseaux et Cybersécurité
- **niveau** : licence
- **langue_formation** : FR / EN

Infrastructures informatiques, cybersécurité, audit des réseaux, sécurité des données, Cloud & virtualisation, DevSecOps, sécurité IoT, architectures modernes de l'IA. Débouchés : Cybersecurity Analyst, Administrateur Réseaux/Systèmes, Consultant Cybersécurité, DevSecOps Engineer. Prérequis : BAC (Math, Sciences, Informatique, Économie & Gestion, Technique). Frais : 667 DT / 9 mois (national), 189 € / 9 mois (international) + droit d'inscription 800 DT. Les frais affichés valent pour la première année (nouveaux étudiants) ; majoration de 5 % par an à partir de la deuxième année. Langue d'enseignement : parcours dispensés en français ou en anglais. Principaux modules (page officielle) : Réseaux informatiques, Administration systèmes, Sécurité informatique, Audit des réseaux, Sécurité des données, Cyber Sécurité, Sécurité des réseaux, Virtualisation & Cloud, DevSecOps, Sécurité IoT, Architectures modernes de l’IA. Métiers cités par la page officielle : Cybersecurity Analyst, Administrateur Réseaux, Administrateur Systèmes, Security Engineer, Consultant Cybersécurité, Auditeur Sécurité, Cloud Security Engineer, DevSecOps Engineer. Passerelle vers le cycle ingénieur Génie Informatique accrédité EURO-INF Master.

### DOCUMENT : licence-systemes-embarques-iot-iit
- **document_id** : `licence-systemes-embarques-iot-iit`
- **source_url** : https://iit.tn/systemes-embarques-internet-des-objets-iot/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Systèmes Embarqués & Internet des Objets (IoT)
- **niveau** : licence
- **langue_formation** : FR / EN

Électronique numérique, systèmes embarqués, RTOS, SoC, réseaux industriels et sans fil, sécurité IoT, virtualisation & Cloud, IA embarquée (Edge AI) pour l'Industrie 4.0. Débouchés : Embedded Systems Engineer, IoT Engineer, Firmware Developer. Prérequis : BAC (Math, Sciences, Informatique, Économie & Gestion, Technique). Frais : 667 DT / 9 mois (national), 189 € / 9 mois (international) + droit d'inscription 800 DT. Les frais affichés valent pour la première année (nouveaux étudiants) ; majoration de 5 % par an à partir de la deuxième année. Langue d'enseignement : parcours dispensés en français ou en anglais. Principaux modules (page officielle) : Électronique numérique, Traitement du signal, Réseaux industriels, Architecture IoT, Systèmes embarqués, Systèmes Temps Réel (RTOS), Système sur Puce (SoC), Réseaux sans fil, Sécurité IoT, Virtualisation & Cloud, Big Data, Architectures modernes de l’IA. Métiers cités par la page officielle : Embedded Systems Engineer, IoT Engineer, Firmware Developer, Ingénieur Electronique Embarquée, Automaticien, Ingénieur Industrie 4.0, Edge AI Engineer, Consultant IoT. Passerelle vers le cycle ingénieur Génie Informatique accrédité EURO-INF Master.

### DOCUMENT : licence-big-data-iit
- **document_id** : `licence-big-data-iit`
- **source_url** : https://iit.tn/big-data-et-analyse-de-donnees/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Big Data et Analyse de données
- **niveau** : licence
- **langue_formation** : FR / EN

Python, Machine Learning, Deep Learning, Computer Vision, Big Data Technologies, Business Intelligence, MLOps, architectures modernes de l'IA. Débouchés : Data Scientist, Data Analyst, AI Engineer, Machine Learning Engineer, Data Engineer. Prérequis : BAC (Math, Sciences, Informatique, Économie & Gestion, Technique). Frais : 667 DT / 9 mois (national), 189 € / 9 mois (international) + droit d'inscription 800 DT. Les frais affichés valent pour la première année (nouveaux étudiants) ; majoration de 5 % par an à partir de la deuxième année. Langue d'enseignement : parcours dispensés en français ou en anglais. Principaux modules (page officielle) : Algorithmique & Programmation, Python, Bases de données, Data Engineering, Data Mining, Machine Learning, Deep Learning, Computer Vision, Big Data Technologies, Business Intelligence, Virtualisation & Cloud, MLOps, Architectures modernes de l’IA. Métiers cités par la page officielle : Data Scientist, Data Analyst, AI Engineer, Machine Learning Engineer, Data Engineer, Business Intelligence Developer, Computer Vision Engineer, Consultant en Intelligence Artificielle. Passerelle vers le cycle ingénieur Génie Informatique accrédité EURO-INF Master.

### DOCUMENT : licence-genie-logiciel-iit
- **document_id** : `licence-genie-logiciel-iit`
- **source_url** : https://iit.tn/genie-logiciel-systemes-intelligents/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Génie Logiciel & Systèmes Intelligents
- **niveau** : licence
- **langue_formation** : FR / EN

POO, génie logiciel, développement web et mobile, bases relationnelles et NoSQL, tests logiciels, Cloud, DevOps, méthodes Agiles. Débouchés : Software Engineer, Full Stack Developer, Ingénieur DevOps, Chef de projet informatique. Prérequis : BAC (Math, Sciences, Informatique, Économie & Gestion, Technique). Frais : 667 DT / 9 mois (national), 189 € / 9 mois (international) + droit d'inscription 800 DT. Les frais affichés valent pour la première année (nouveaux étudiants) ; majoration de 5 % par an à partir de la deuxième année. Langue d'enseignement : parcours dispensés en français ou en anglais. Principaux modules (page officielle) : Programmation Orientée Objet, Génie Logiciel, Développement Web, Développement Mobile, Bases de données, Tests logiciels, Services Réseaux, Big Data, Business Intelligence, Virtualisation & Cloud, DevOps, Développement d’applications intelligentes. Métiers cités par la page officielle : Software Engineer, Full Stack Developer, Développeur Web, Développeur Mobile, Ingénieur DevOps, Analyste fonctionnel, Chef de projet informatique, Consultant en transformation digitale. Passerelle vers le cycle ingénieur Génie Informatique accrédité EURO-INF Master.

### DOCUMENT : ingenierie-genie-informatique-iit
- **document_id** : `ingenierie-genie-informatique-iit`
- **source_url** : https://iit.tn/filieres-ingenieur/genie-informatique-2/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Génie Informatique
- **niveau** : ingenierie
- **langue_formation** : FR / EN
- **contact** : dep.tic@iit.ens.tn

Diplôme d'ingénieur accrédité Euro-Inf Master (ASIIN). 3 parcours : GLID (Génie Logiciel et Informatique Décisionnelle), ARSI (Administration Réseau et Sécurité Informatique), SDIA (Science des Données et Intelligence Artificielle). Prérequis : Préparatoire ou Licence admise (voir la liste ci-dessous). Frais : 778 DT / 9 mois (soit 7002 DT) + droit d'inscription 800 DT. Frais international : 234 € / 9 mois. Les frais affichés valent pour la première année (nouveaux étudiants) ; majoration de 5 % par an à partir de la deuxième année. Langue d'enseignement : français et anglais. Diplôme habilité par le ministère de l'Enseignement supérieur depuis 2012 ; accréditation ASIIN (label Euro-Inf niveau Master) depuis 2020. Métiers GLID : développeur logiciel, architecte logiciel, analyste en informatique décisionnelle, analyste de données, ingénieur Big Data, ingénieur DevOps, chef de projet informatique. Métiers ARSI : administrateur systèmes et réseaux, ingénieur réseaux, ingénieur cybersécurité, ingénieur Cloud, ingénieur DevSecOps, auditeur sécurité des SI, analyste SOC, testeur d'intrusion. Métiers SDIA : data scientist, ingénieur en apprentissage automatique, ingénieur IA, ingénieur données, ingénieur en vision par ordinateur, ingénieur MLOps. Licences acceptées selon le document officiel des critères d'admission (PDF DC-SC-17) : avoir un diplôme du cycle préparatoire (MP/PC/PT), ou une licence dans l'une des spécialités suivantes : Sciences de l’information, Ingénierie des systèmes d’information, Technologies de l’information, Automatisation et informatique industrielle, Systèmes automatisés et réseaux industriels, Ingénierie de l’information, Informatique de gestion, Mathématiques, Mathématiques appliquées, Sciences et technologies de l’information et de la communication, Électronique et électrotechnique, Informatique de précision et appareils mobiles, Informatique et multimédia, Ingénierie logicielle et systèmes d’information, Ingénierie des réseaux et des systèmes, Systèmes mobiles et Internet des objets, Développement des systèmes d’information, Systèmes portables et mobiles, Réseaux et services informatiques, Multimédia et développement web, Intelligence d’affaires, Services électroniques dans le monde des affaires, Systèmes d’information dans le monde des affaires, Mathématiques et informatique.

### DOCUMENT : ingenierie-genie-procedes-iit
- **document_id** : `ingenierie-genie-procedes-iit`
- **source_url** : https://iit.tn/genie-des-procedes/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Génie des Procédés
- **niveau** : ingenierie
- **langue_formation** : FR
- **contact** : dep.procedes@iit.ens.tn

Transformation industrielle des matériaux, gestion énergétique, limitation des risques environnementaux. Prérequis : Prépa (MP/PC/PT) ou Licence en génie des procédés, chimie, biotechnologie. Frais : 611 DT / 9 mois (soit 5499 DT) + 800 DT inscription. Débouchés : Industries chimique, pharmaceutique, agroalimentaire, pétrolière, énergie. Frais international : 234 € / 9 mois. Les frais affichés valent pour la première année (nouveaux étudiants) ; majoration de 5 % par an à partir de la deuxième année. Secteurs cités par la page : chimie et pharmaceutique, industrie électrique, industrie alimentaire, plastiques, industrie pétrolière, eau et assainissement, énergie, textiles, valorisation des déchets. Licences acceptées selon le document officiel des critères d'admission (PDF DC-SC-17) : avoir un diplôme du cycle préparatoire (MP/PC/PT), ou une licence dans l'une des spécialités suivantes : Génie des procédés industriels, Génie chimique, Procédés biotechnologiques, Chimie industrielle, Génie des procédés chimiques, Génie des procédés alimentaires.

### DOCUMENT : ingenierie-genie-industriel-iit
- **document_id** : `ingenierie-genie-industriel-iit`
- **source_url** : https://iit.tn/filieres-ingenieur/genie-industriel-2/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Génie Industriel
- **niveau** : ingenierie
- **langue_formation** : FR
- **contact** : Dep.industriel@iit.ens.tn

Optimisation des processus industriels, supply chain, qualité Lean Six Sigma, gestion de projet, ingénierie des systèmes. Prérequis : Prépa ou Licence admise. Frais : 611 DT / 9 mois (5499 DT) + 800 DT inscription. Débouchés : Industrie manufacturière, logistique, santé, consulting. Frais international : 234 € / 9 mois. Les frais affichés valent pour la première année (nouveaux étudiants) ; majoration de 5 % par an à partir de la deuxième année. Métiers cités par la page : ingénieur méthodes et procédés, ingénieur qualité, ingénieur production, ingénieur amélioration continue (Lean, Six Sigma), ingénieur logistique, ingénieur planification, responsable supply chain, ingénieur organisation hospitalière, consultant en organisation industrielle, chef de projet digitalisation industrielle, ingénieur optimisation énergétique. Licences acceptées selon le document officiel des critères d'admission (PDF DC-SC-17) : avoir un diplôme du cycle préparatoire (MP/PC/PT), ou une licence dans l'une des spécialités suivantes : Maintenance industrielle, Maîtrise et gestion de la qualité, Gestion des systèmes industriels, Optimisation et recherche opérationnelle, Logistique industrielle, Mathématiques et informatique, Mathématiques, Industries des plastiques, Mathématiques appliquées, Conception et fabrication mécaniques, Physique et chimie, Mécanique et informatique industrielle, Physique, Énergie et environnement, Logistique des opérations internationales, Logistique de la distribution.

### DOCUMENT : ingenierie-genie-mecanique-iit
- **document_id** : `ingenierie-genie-mecanique-iit`
- **source_url** : https://iit.tn/filieres-ingenieur/genie-mecanique-2/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Génie Mécanique
- **niveau** : ingenierie

Conception et production de systèmes et dispositifs mécaniques, modélisation et simulation industrielle. Prérequis : Prépa (MP/PC/PT) ou Licence admise. Frais : 611 DT / 9 mois (national), 234 € / 9 mois (international) + droit d'inscription 800 DT. Les frais affichés valent pour la première année (nouveaux étudiants) ; majoration de 5 % par an à partir de la deuxième année. Métiers cités par la page : ingénieur en maintenance, ingénieur de production, ingénieur bureau d'études ou contrôle, ingénieur des matériaux, ingénieur en mécatronique, ingénieur R&D, ingénieur en construction métallique, ingénieur en gestion de projet, ingénieur énergie. Licences acceptées selon le document officiel des critères d'admission (PDF DC-SC-17) : avoir un diplôme du cycle préparatoire (MP/PC/PT), ou une licence dans l'une des spécialités suivantes : Maintenance industrielle, Électromécanique, Conception et fabrication mécaniques, Conception et production intégrées, Construction mécanique et fabrication, Industrie des plastiques, Mécatronique, Construction métallique, Sciences et ingénierie des matériaux, Hydroélectromécanique, Structures métalliques et forge, Énergie, Entretien automobile, Mécanique industrielle.

### DOCUMENT : ingenierie-genie-civil-iit
- **document_id** : `ingenierie-genie-civil-iit`
- **source_url** : https://iit.tn/filieres-ingenieur/genie-civil/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Génie Civil
- **niveau** : ingenierie

Structures, ouvrages d'art, géotechnique et management des chantiers. Prérequis : Prépa (MP/PC/PT) ou Licence admise (voir la liste ci-dessous). Frais : 556 DT / 9 mois (national), 234 € / 9 mois (international) + droit d'inscription 800 DT. Les frais affichés valent pour la première année (nouveaux étudiants) ; majoration de 5 % par an à partir de la deuxième année. Langue de formation : français. Domaines d'exercice cités par la page : gestion de la construction et de projets, structures (bâtiments, ponts, barrages), environnement, urbanisme, transports, hydraulique, géotechnique, bureaux d'études, secteur public, recherche et développement. Licences acceptées selon le document officiel des critères d'admission (PDF DC-SC-17) : avoir un diplôme du cycle préparatoire, ou une licence dans l'une des spécialités suivantes : Génie civil, Construction, Construction métallique, Planification et gestion des travaux, Infrastructures, Travaux publics, Ponts et routes, Gestion des chantiers. Remarque : la liste de licences affichée sur la page web Génie Civil reprend celle du Génie Industriel ; la liste ci-dessus est celle du document PDF officiel des critères d'admission.

### DOCUMENT : architecture-iit
- **document_id** : `architecture-iit`
- **source_url** : https://iit.tn/architecture-2/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Architecture (International School of Architecture - ISA)
- **niveau** : architecture
- **langue_formation** : FR
- **contact** : hager.bejaoui@iit.ens.tn

Cursus de 6 ans (premier cycle de 2 ans, deuxième cycle de 4 ans) menant au Diplôme National d'Architecte. Ateliers pratiques, cours intégrés, workshops. Frais : 776 DT / 9 mois (soit 6984 DT de scolarité) + droit d'inscription 800 DT. Admission : Préinscription, entretien avec un responsable, dossier (bac, relevé de notes, CIN/passeport). Frais international : 278 € / 9 mois. Tarifs stables de la 4e à la 6e année. Formation assurée par le département « International School of Architecture (ISA) », agréée par le ministère de l'Enseignement supérieur ; stages, séminaires et voyages d'étude. Dossier de candidature : copie de la CIN ou du passeport, copie du diplôme du baccalauréat, relevé de notes de l'année du bac, 3 enveloppes, 3 photos et règlement intérieur signé.

### DOCUMENT : mastere-industrie-4-0-iit
- **document_id** : `mastere-industrie-4-0-iit`
- **source_url** : https://iit.tn/mastere/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Mastère Industrie 4.0
- **niveau** : master
- **contact** : wafa.benmesmia@iit.ens.tn

Mastère Industrie 4.0 (IIT) : former des experts en informatique et nouvelles technologies pour les usines du futur (IoT, systèmes cyber-physiques, réalité virtuelle et augmentée, cloud computing, Big Data, informatique cognitive). Prérequis : Licence. Frais : 556 DT / 9 mois (national), 234 € / 9 mois (international). Points forts : implication des industries partenaires, programme issu d'un besoin industriel, pédagogie active, FABLAB équipé et FABLAB mobile. Débouchés : responsable de la transformation digitale, expert en sécurité des systèmes d'information, designer industriel, conducteur d'installation automatisée ou robotisée, facilitateur de FabLab, développeur de logiciels de réalité augmentée ou de simulation en réalité virtuelle. La page ne donne ni la durée ni la liste des modules.

### DOCUMENT : contact-et-inscription-iit
- **document_id** : `contact-et-inscription-iit`
- **source_url** : https://iit.tn/contact-3/
- **type** : contact / admission
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **contact** : info@iit.tn

Contact IIT : e-mail info@iit.tn ; téléphones (+216) 74 46 50 20 (page contact) et (+216) 70 28 26 00 (pied de page du site). Adresses : Route de Tunis km 10, Technopole El Ons, Sfax ; Route Mharza km 1,5, Sfax. Inscription : le dépôt d'une demande d'admission se fait par le formulaire de préinscription en ligne du site ; la demande est étudiée par une commission pédagogique.

## Documents ISB (International School of Business)

### DOCUMENT : admission-et-preinscription-isb
- **document_id** : `admission-et-preinscription-isb`
- **source_url** : https://isb.tn/pre-inscription/
- **type** : admission
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **contact** : info@isb.ens.tn, Tél : +216 74 248 222

Préinscription en ligne sur https://inscription.isb.tn/ étudiée par une commission pédagogique. Note : la page affiche 2025-2026 alors que l'année est 2026-2027 (à confirmer avec l'administration). Les informations du formulaire sont confidentielles et protégées. Contact ISB : téléphone 74 248 222 et 70 282 610, e-mail info@isb.ens.tn, campus Technopôle, Route de Tunis Km 10, Cité El Ons, Sfax. Frais de scolarité ISB : non publiés sur le site officiel isb.tn.

### DOCUMENT : licence-business-administration-isb
- **document_id** : `licence-business-administration-isb`
- **source_url** : https://isb.tn/program-lba/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Business Administration
- **niveau** : licence
- **langue_formation** : EN
- **credits** : 180

Licence en administration des affaires 100% en anglais. 51 cours / 180 crédits. Prérequis : Bac avec bons résultats en anglais et mathématiques. Programme : Management, Financial Accounting, Microeconomics, Taxation, Project Management, Strategy. Débouchés : Chef d'entreprise, chef des opérations, consultant en gestion, poursuite en MBA. Durée : 3 ans. Crédits : 180 crédits. Langue d'enseignement : anglais. Rentrée : septembre. Date limite d'inscription : 15 septembre. Conditions d'admission : baccalauréat, bons résultats et bon niveau en anglais et en mathématiques ; admission soumise à la Commission d'admission du premier cycle. Unité Business Administration accréditée IACBE. Échanges universitaires possibles auprès d'établissements partenaires (sélection selon les résultats et le niveau de langue). Modules du semestre 1 : Principles of Management I, Financial Accounting I, Microeconomics, Mathematics I, Introduction to law, Financial mathematics, Professional French I, Study Skills, Digital Skills I. Modules du semestre 2 : Principles of Management 2, Financial Accounting 2, Mathematics 2, Descriptive Statistics and Probability, Macroeconomics, Business Law, English, Computer Science II. Modules du semestre 3 : Fundamentals of Management, Managerial Accounting, Fundamentals of Marketing, Practical activities, English, Personal Development Planning, Taxation, Inductive Statistics. Modules du semestre 4 : Fundamentals of HRM, Financial diagnosis, Production Management, Methodology of Elaboration of an Internship report, English, Professional Integration, Operations research, Business Economics. Modules du semestre 5 : Theory of organizations, Quantitative and qualitative Analysis, Project Management, Quality Management and Certification, Internship Defense, English, Leadership et Direction Skills, Knowledge Management, Work Law. Modules du semestre 6 : Innovation Management and Entrepreneurship, Management of digital transformation and MIS, Strategic Management, Management Control, Project, English, Management software packages, Internationalization Strategic, Business Strategy Games. Métiers cités par la page officielle : Chef d'entreprise (niveau local ou international), gestionnaire, chef des opérations, consultant en gestion, gestionnaire de projet, opérateur indépendant d'entreprise ; poursuite possible en mastères de comptabilité, finance, marketing ou en MBA.

### DOCUMENT : licence-business-intelligence-isb
- **document_id** : `licence-business-intelligence-isb`
- **source_url** : https://isb.tn/business-intelligence/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Business Intelligence (bilingue)
- **niveau** : licence
- **langue_formation** : FR / EN
- **credits** : 180

Licence bilingue à l'intersection de la Data, de l'IA et de la gestion. Préparation aux certifications NVIDIA Generative AI et Microsoft PL-300 (Power BI). Programme : Algorithmique, C#, stats, BDD, IA, marketing digital, Data Mining, Big Data, Cloud, ERP, blockchain. Débouchés : BI Analyst, Data Analyst, BI Consultant, AI & BI Specialist. Durée : 3 ans. Crédits : 180 crédits. Langue d'enseignement : bilingue. Rentrée : septembre. Date limite d'inscription : 15 septembre. Conditions d'admission : baccalauréat, bon niveau en mathématiques et en anglais ; admission soumise à la Commission d'admission du premier cycle. Certifications préparées : PCEP Python, NVIDIA Generative AI, Microsoft Power BI PL-300. Poursuite d'études possible en cycle ingénieur ou en master. Modules du semestre 1 : Algorithmes et Structures de Données 1, Systèmes Logiques et Architecture des Ordinateurs, Systèmes d’Exploitation, Analyse, Statistiques et Probabilités, Principes de gestion, Comptabilité générale, Français pro 1, Etudier à l’université, Entreprenariat (clé)1, Préparation à la certification Python, Travail Collaboratif. Modules du semestre 2 : Algorithmes et Structures de Données 2, Fondamentaux des Réseaux, Introduction aux Systèmes d’information, Algèbre, Logique Mathématique, Gestion Financière, Systèmes d’Information comptable, Apprendre à apprendre, Français pro 2, Anglais 1, Stratégies de résolution de problèmes – Problem Solving, Programmation évènementielle c#. Modules du semestre 3 : Programmation Orientée Objet, Programmation Web 1, Base de Données, Conception OO des Systèmes d’Information (uml), Statistiques Inférentielles, Fondamentaux de l’Intelligence Artificielle, Marketing Digital, Économie Numérique, Français pro 3, Anglais 2, Projet professionnel personnalisé, Software project management, IOT. Modules du semestre 4 : Analyse et fouille de données, Programmation Web 2, Théorie des Graphes et Recherche Opérationnelle, Atelier d’Ingénierie Logicielle, Architecture Logicielle, Modélisation Multidimensionnelle et Entrepôt de Données, SGBD, Développement des compétences personnelles et professionnelles, Anglais 2, Digital 1, Préparation à la certification Generative IA (NVIDIA), Réseaux Informatiques. Modules du semestre 5 : Fondamentaux de la Théorie de la Décision, Techniques de Prévision, Introduction aux Big Data et au Cloud, Développement mobile, Fondamentaux de la Sécurité Informatique, Gestion des Technologies de l’Information (ERP…), Les fondements de la sécurité IT, Langages de Programmation BI Avancés, Conception TB et scoring, Préparation à la vie professionnelle et personal branding, Digital 2, Blockchain, Préparation à la certification PL-300. Modules du semestre 6 : Séminaires de Méthodologie. Métiers cités par la page officielle : Développeur, concepteur, administrateur de base de données, analyste fonctionnel, analyste de données, analyste d'affaires, gestionnaire de projet, consultant en gestion, chef d'entreprise.

### DOCUMENT : licence-management-isb
- **document_id** : `licence-management-isb`
- **source_url** : https://isb.tn/management/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Management
- **niveau** : licence
- **langue_formation** : FR
- **credits** : 180

Formation spécialisée en gestion d'entreprise : études de cas réelles, simulations, comptabilité, budget prévisionnel, stratégie marketing, diagnostic stratégique. Débouchés : Chargé de projet, responsable d'agence commerciale, responsable PME/PMI. Modules du semestre 1 : Principes de gestion 1, Comptabilité Financière I, Microéconomie, Mathématique 1, Introduction au Droit, Mathématiques Financières, Français 1, Introduction à l’informatique. Modules du semestre 2 : Principe de Gestion 2, Comptabilité Financière II, Mathématique 2, Statistique Descriptive et Calculs de Probabilité, Macroéconomie, Droit des Sociétés Commerciales, Français 2, Certificat en Informatique et Internet (C2I). Modules du semestre 3 : Fondamentaux du Management, Comptabilité de gestion, Fondamentaux du Marketing, Activités Pratiques, Anglais 1, Développement personnel, Fiscalité, Statistique Inférentielle. Modules du semestre 4 : Fondamentaux de la GRH, Diagnostic Financier, Gestion de la Production, Méthodologie d’Elaboration d’un Rapport de Stage, Anglais 2, Insertion à la vie professionnelle, Recherche opérationnelle, Economie des affaires. Modules du semestre 5 : Théorie des organisations, Analyses quantitatives et qualitatives, Management de projet, Management de la Qualité et Certification, Elaboration et validation du Rapport de Stage, Anglais 3, Leadership et Habiletés de Direction, Knowledge Management, Droit du travail. Modules du semestre 6 : Management de l’innovation et entrepreneuriat, Management de la transformation digitale et système d’information, Management stratégique, Contrôle de gestion, Projet tutoré, Anglais 4, Utilisation des progiciels de gestion, Stratégie d’internationalisation, Jeux interactifs pour management d’entreprises. Métiers cités par la page officielle : Chargé / Chargée de projet d’affaires en industrie, Chef de projet d’affaires d’ingénierie industrielle, Responsable d’affaires en industrie, Directeur / Directrice d’un groupe de filiales, Directeur général / Directrice générale d’établissement public à caractère non Administratif -EPNA-, Directeur général / Directrice générale de grande entreprise, Directeur général/Directrice générale d’établissement public, Directeur/Directrice d’Etablissement Public Administratif, Directeur/Directrice d’Etablissement Public et Commercial, Dirigeant / Dirigeante d’entreprise privée, Président Directeur Général/Présidente Directrice Générale, Chef de bureau de l’emploi et du travail indépendant, Directeur / Directrice d’unité de services au public, Responsable d’agence commerciale, Responsable d’agence de voyages, Responsable de Petite ou Moyenne Entreprise –PME/PMI.

### DOCUMENT : licence-comptabilite-isb
- **document_id** : `licence-comptabilite-isb`
- **source_url** : https://isb.tn/comptabilite/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Comptabilité
- **niveau** : licence
- **langue_formation** : FR
- **credits** : 180

Expertise comptable, juridique, fiscale et financière des entreprises. Première étape vers le concours national de Révision Comptable (via un mastère en comptabilité). Modules du semestre 1 : Principes de gestion 1, Comptabilité Financière I, Microéconomie, Mathématique 1, Introduction au Droit, Mathématiques Financières, Français 1, Introduction à l’informatique. Modules du semestre 2 : Principe de Gestion 2, Comptabilité Financière II, Mathématique 2, Statistique Descriptive et Calculs de Probabilité, Macroéconomie, Droit des Sociétés Commerciales, Français 2, Certificat en Informatique et Internet (C2I). Modules du semestre 3 : Comptabilité intermédiaire 1, Comptabilité de gestion, IRPP/IS, Activités Pratiques, Anglais 1, Développement personnel, Droit des sociétés commerciales2, Statistique Inférentielle. Modules du semestre 4 : Comptabilité intermédiaire 2, Contrôle interne, TVA et droit de consommation, Méthodologie d’Elaboration d’un Rapport de Stage, Anglais 2, Insertion à la vie professionnelle, Diagnostic financier, Droit des instruments de paiement et de crédit. Modules du semestre 5 : Comptabilité avancée, Cadre conceptuel et présentation des états financiers, Contrôle de gestion, Elaboration et validation du Rapport de Stage, Anglais 3, Entreprenariat, Audit interne, Evaluation et fusion des sociétés. Modules du semestre 6 : Comptabilité internationale : IFRS, Audit, Décisions financières, Projet Tutoré, Anglais 4, Logiciels comptables, Avantages fiscaux, Comptabilité de groupe. Métiers cités par la page officielle : Comptable, Assistant comptable et budgétaire, Assistant de cabinet comptable, Comptable -caissier, Chef de service administratif, Chef de service Financier, Directeur administratif et financier, Responsable administratif, comptable et financier, Responsable des services généraux.

### DOCUMENT : licence-finance-isb
- **document_id** : `licence-finance-isb`
- **source_url** : https://isb.tn/finance/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Finance
- **niveau** : licence
- **langue_formation** : FR
- **credits** : 180

Marchés financiers, techniques financières internationales, gestion de portefeuille, produits dérivés, ingénierie financière. Débouchés : Analyste financier, gestionnaire de risques, chef d'agence bancaire. Modules du semestre 1 : Principes de gestion 1, Comptabilité Financière I, Microéconomie, Mathématique 1, Introduction au Droit, Mathématiques Financières, Français 1, Introduction à l’informatique. Modules du semestre 2 : Principe de Gestion 2, Comptabilité Financière II, Mathématique 2, Statistique Descriptive et Calculs de Probabilité, Macroéconomie, Droit des Sociétés Commerciales, Français 2, Certificat en Informatique et Internet (C2I). Modules du semestre 3 : Fondamentaux du Management, Comptabilité de gestion, Fondamentaux du Marketing, Activités Pratiques, Anglais 1, Développement personnel, Fiscalité, Statistique Inférentielle. Modules du semestre 4 : Fondamentaux de la GRH, Diagnostic Financier, Gestion de la Production, Méthodologie d’Elaboration d’un Rapport de Stage, Anglais 2, Insertion à la vie professionnelle, Recherche opérationnelle, Business intelligence. Modules du semestre 5 : Gestion Financière Internationale, Gestion des Institutions Financières, Econométrie Appliquée à la Finance, Gestion de Portefeuille, Etude de cas en Finance, Anglais 3, Entreprenariat, Produits dérivés et risques financiers, Analyse quantitative et qualitative. Modules du semestre 6 : Ingénierie Financière et Montages Financiers, Politiques Financières de l’entreprise, Contrôle de Gestion, Projet fin d’études, Anglais 4, Utilisation des progiciels de gestion, Marché de capitaux, Communication des affaires. Métiers cités par la page officielle : Analyste financier, Gestionnaire de risques financiers, Chef d’agence bancaire, Responsable d’agence en assurances, Conseiller en fusion/acquisition, Responsable financement de projet, Adjoint de direction bancaire, Responsable de délégation régionale en assurances, Agent technique de banque.

### DOCUMENT : licence-logistique-production-isb
- **document_id** : `licence-logistique-production-isb`
- **source_url** : https://isb.tn/logistique-et-production/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Logistique et Production
- **niveau** : licence
- **langue_formation** : FR
- **credits** : 180

Supply Chain Management, pilotage des flux par ERP/WMS/MES, Lean Manufacturing, GPAO. Débouchés : Analyste logistique, chef de projet logistique, gestionnaire de flux de production. Modules du semestre 1 : Principes de gestion 1, Comptabilité Financière I, Microéconomie, Mathématique 1, Introduction au Droit, Mathématiques Financières, Français 1, Introduction à l’informatique. Modules du semestre 2 : Principe de Gestion 2, Comptabilité Financière II, Mathématique 2, Statistique Descriptive et Calculs de Probabilité, Macroéconomie, Droit des Sociétés Commerciales, Français 2, Certificat en Informatique et Internet (C2I). Modules du semestre 3 : Fondamentaux du Management, Comptabilité de gestion, Fondamentaux du Marketing, Activités Pratiques, Anglais 1, Développement personnel, Fiscalité, Statistique Inférentielle. Modules du semestre 4 : Fondamentaux de la GRH, Diagnostic Financier, Gestion de la Production, Méthodologie d’Elaboration d’un Rapport de Stage, Anglais 2, Insertion à la vie professionnelle, E-Commerce, Economie des affaires. Modules du semestre 5 : Supply Chain Management, Qualité, Hygiène, Sécurité et Environnement, Modélisation, analyse et optimisation, Maitrise statistique des procédés, Elaboration et validation du Rapport de Stage, Anglais 3, Entreprenariat, Management de la performance des processus logistiques, Gestion des Transports et logistique durable. Modules du semestre 6 : Gestion des opérations, Optimisation des réseaux logistiques, Management de Projet, Contrôle de Gestion, Projet Tutoré, Anglais 4, Utilisation des progiciels de gestion : GPAO, Lean Manufacturing, Business Game. Métiers cités par la page officielle : Analyste logistique, Chef de projet logistique, Directeur des services logistiques, Ingénieur logistique, Supply chain manager, Chef de service logistique, Chef magasinier, Gestionnaire de flux de production, Gestionnaire d’ordonnancement.

### DOCUMENT : licence-marketing-isb
- **document_id** : `licence-marketing-isb`
- **source_url** : https://isb.tn/marketing/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Marketing
- **niveau** : licence
- **langue_formation** : FR
- **credits** : 180

Marketing opérationnel et digital, CRM, e-commerce, réseaux sociaux, préparation TOEIC. Débouchés : Social Media Manager, CRM Manager, Chef de projet marketing, E-merchandiser. Modules du semestre 1 : Principes de gestion 1, Comptabilité Financière I, Microéconomie, Mathématique 1, Introduction au Droit, Mathématiques Financières, Français 1, Introduction à l’informatique. Modules du semestre 2 : Principe de Gestion, Comptabilité Financière II, Mathématique 2, Statistique Descriptive et Calculs de Probabilité, Macroéconomie, Droit des Sociétés Commerciales, Français 2, C2i. Modules du semestre 3 : Fondamentaux du Management, Comptabilité de gestion, Fondamentaux du Marketing, Activités pratiques, Anglais 1, Développement personnel, Fiscalité, Statistique Inférentielle. Modules du semestre 4 : Fondamentaux de la GRH, Diagnostic Financier, Gestion de la Production, Méthodologie d’Elaboration d’un Rapport de Stage – MERS, Anglais 2, Insertion à la vie professionnel, Recherche opérationnelle, Economie des affaires. Modules du semestre 5 : la page officielle affiche la même liste qu'au semestre 4 (probable erreur de la page, à confirmer auprès de l'ISB). Modules du semestre 6 : Stratégies de distribution, Communication marketing, Analyse des données marketing, Projet Tutoré, Anglais 4, Utilisation de progiciel de gestion intégré, Marketing international, Thèmes spéciaux en marketing. Métiers cités par la page officielle : E-merchandiser, Community manager, Responsable évènement, Responsable de l’administration des ventes, Directeur / Directrice du planning stratégique, Customer Relationship Manager (CRM), Responsable gestion relation clientèle, Assistant / Assistante marketing, Chargé / Chargée de projet marketing, Consultant / Consultante marketing, Responsable marketing / marketing digital, Chargé / Chargée de communication, Social media manager – Responsable des médias sociaux, Agent / Agente de promotion des ventes.

### DOCUMENT : licence-ressources-humaines-isb
- **document_id** : `licence-ressources-humaines-isb`
- **source_url** : https://isb.tn/ressources-humaines/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Ressources Humaines
- **niveau** : licence
- **langue_formation** : FR
- **credits** : 180

Psychologie des organisations, droit du travail, pratique de GRH, audit social, management stratégique des RH. Débouchés : Responsable développement RH, gestionnaire paie, DRH. Modules du semestre 1 : Principes de gestion 1, Comptabilité Financière I, Microéconomie, Mathématique 1, Introduction au Droit, Mathématiques Financières, Français 1, Introduction à l’informatique. Modules du semestre 2 : Principe de Gestion 2, Comptabilité Financière II, Mathématique 2, Statistique Descriptive et Calculs de Probabilité, Macroéconomie, Droit des Sociétés Commerciales, Français 2, Certificat en Informatique et Internet (C2I). Modules du semestre 3 : Fondamentaux du Management, Comptabilité de gestion, Fondamentaux du Marketing, Activités Pratiques, Anglais 1, Développement personnel, Fiscalité, Statistique Inférentielle. Modules du semestre 4 : Fondamentaux de la GRH, Diagnostic Financier, Gestion de la Production, Méthodologie d’Élaboration d’un Rapport de Stage, Anglais 2, Insertion à la vie professionnelle, Recherche opérationnelle, Economie des affaires. Modules du semestre 5 : Théorie des organisations, Psychologie des organisations, Droit du travail, Management de la qualité et certification, Élaboration et validation du Rapport de Stage, Anglais 3, Entrepreneuriat, Leadership et habilités de direction, Analyse quantitative et qualitative. Modules du semestre 6 : Pratique de GRH, Management stratégique des RH, Droit de la sécurité sociale, Système d’information, Projet tutoré, Anglais 4, Utilisation de progiciel de gestion, Audit social, Stratégie jeux d’entreprises. Métiers cités par la page officielle : Assistant / Assistante de gestion en ressources humaines, Assistant / Assistante de service formation, Gestionnaire paie et administration du personnel, Chargé / Chargée des compétences et de la mobilité professionnelle, Chargé / Chargée de formation en entreprise, Chargé / Chargée de l’emploi et des compétences, Coach en développement des compétences, Conseiller / Conseillère en recrutement, Consultant / Consultante en gestion des ressources humaines, Responsable du développement des ressources humaines, Responsable formation communication en entreprise, Responsable gestion des carrières et affaires sociales, Directeur / Directrice des Ressources Humaines -DRH-, Responsable administratif / administrative du personnel, Responsable de la gestion des Ressources Humaines.

### DOCUMENT : licence-business-economics-isb
- **document_id** : `licence-business-economics-isb`
- **source_url** : https://isb.tn/business-economics-2/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Business Economics
- **niveau** : licence
- **langue_formation** : FR
- **credits** : 180

Analyse économique, mondialisation, économétrie, intelligence économique. Prérequis : Bac Économie & Gestion, Mathématiques ou Sciences Expérimentales. Débouchés : Chargé d'études économiques, analyste en intelligence économique. Crédits : 180 crédits. Langue d'enseignement : français. Date limite d'inscription : 15 septembre. Durée : trois années universitaires. Modules du semestre 1 : Principes d’économie, Principes de gestion, Comptabilité financière 1, Analyse, Statistique descriptive et Probabilités, Anglais1, Français1, Introduction à l’informatique. Modules du semestre 2 : Microéconomie 1, Macroéconomie 1, Comptabilité financière 2, Algèbre, Principes de droit, Anglais2, Français2, Certificat en Informatique et Internet (C2I). Modules du semestre 3 : Microéconomie 2, Macroéconomie 2, Histoire des faits et de la pensée économique, Conférences carrières, Les métiers de l’économiste, Anglais3, Français3, Culture entrepreneuriale, Stratégies compétitives des entreprises, Logistique industrielle. Modules du semestre 4 : Economie internationale, Economie industrielle, Economie monétaire, Statistique inférentielle, Communication skills, Méthodologie de préparation de PFE, Anglais4, Business model, Analyse des données, Stratégies d’investissement sur les marchés financiers. Modules du semestre 5 : Initiation à l’économétrie, Economie des connaissances, Intelligence économique, Innovation et compétitivité, Soutenance du rapport de stage, Gestion de carrière et technique de recherche d’emploi, Business English, Développement personnel, Gestion des risques, Franchise. Modules du semestre 6 : Enquête et sondage, Stratégies et politique économiques, Microéconomie3, Projet de Fin d’Etudes, Business English, Analyse et évaluation des projets, Economie des affaires, Veille commerciale et technologique. Métiers cités par la page officielle : Chargé d'études économiques, analyste en intelligence économique, responsable développement, entrepreneur / fondateur de startup, responsable RSE, business analyst, consultant en stratégie et organisation, développeur commercial.

### DOCUMENT : licence-transport-logistique-isb
- **document_id** : `licence-transport-logistique-isb`
- **source_url** : https://isb.tn/licence-nationale-en-ingenierie-economique-et-financiere/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Transport et Logistique
- **niveau** : licence
- **langue_formation** : FR
- **credits** : 180

Licence en Sciences Économiques « Transport et Logistique » (titre de la page ISB). Attention : la page officielle liée depuis le catalogue présente un programme d'économie monétaire, financière et bancaire (finance comportementale, réseaux de neurones appliqués à la finance) ; le seul module lié au transport est « Logistique industrielle ». Le contenu exact de la formation est à confirmer auprès de l'ISB. Débouchés : Responsable administratif et financier, analyste financier. Modules du semestre 1 : Principes d’économie, Principes de gestion, Comptabilité financière 1, Analyse, Statistique descriptive et Probabilités, Anglais1, Français1, Introduction à l’informatique. Modules du semestre 2 : Microéconomie 1, Macroéconomie 1, Comptabilité financière 2, Algèbre, Principes de droit, Anglais2, Français2, Certificat en Informatique et Internet (C2I). Modules du semestre 3 : Microéconomie 2, Macroéconomie 2, Histoire des faits et de la pensée économique, Conférences carrières, Les métiers de l’économiste, Anglais3, Français3, Culture entrepreneuriale, Stratégies compétitives des entreprises, Logistique industrielle. Modules du semestre 4 : Economie internationale, Economie industrielle, Economie monétaire, Statistique inférentielle, Communication skills, Méthodologie de préparation de PFE, Anglais4, Business model, Analyse des données, Stratégies d’investissement sur les marchés financiers. Modules du semestre 5 : Initiation à l’économétrie, Economie des connaissances, Intelligence économique, Innovation et compétitivité, Soutenance du rapport de stage, Gestion de carrière et technique de recherche d’emploi, Business English, Développement personnel, Analyse des données appliquée à la finance, Finance comportementale. Modules du semestre 6 : Enquête et sondage, Analyse de la conjoncture, Méthodes de gestion des risques, Projet de Fin d’Etudes, étude de cas, Business English, Analyse et évaluation des projets, Economie financière, Les réseaux de neurones appliqués à la finance. Métiers cités par la page officielle : Responsable adminisratif et financier dans un établissement financier, Responsable d’agence en assurances, Responsable d’agence bancaire, Management en exploitation bancaire, Direction d’exploitation en assurances, Gestion en banque et assurance, Analyste financier, Consultant financier spécialisé, Agent administratif des opérations bancaires, Chargé d’analyse et d’ingénierie financière.

### DOCUMENT : licence-droit-des-affaires-isb
- **document_id** : `licence-droit-des-affaires-isb`
- **source_url** : https://isb.tn/droit-des-affaires-2/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Droit des Affaires
- **niveau** : licence
- **langue_formation** : FR
- **credits** : 180

Droit commercial, droit des sociétés, fiscalité de l'entreprise, marchés financiers, propriété intellectuelle. Débouchés : Juriste d'entreprise, fiscaliste, conseiller juridique, avocat d'affaires (selon les conditions d'accès propres à chaque profession). Crédits : 180 crédits. Langue d'enseignement : français. Date limite d'inscription : 15 septembre. Durée : trois ans. Modules du semestre 1 : Droit constitutionnel : Théorie générale, Introduction à l’étude du droit objectif, Théorie générale du droit subjectif, Français juridique, Anglais juridique, Informatique, Méthodologie juridique, Droits de l’homme, Introduction au droit musulman. Modules du semestre 2 : Droit constitutionnel : systèmes politiques, Organisation administrative, Droit des biens, Français juridique, Anglais juridique, Informatique, Sociologie politique, Droit pénal général, Organisation juridictionnelle en Tunisie. Modules du semestre 3 : Finances publiques, Activité administrative, Théorie générale de l’obligation : le contrat, Français juridique, Anglais juridique, Informatique, Droit du développement durable, Droit commercial. Modules du semestre 4 : Contentieux administratif, Théorie générale de l’obligation : la responsabilité, Droit de la famille, Français juridique, Anglais juridique, Informatique, Droit parlementaire, Procédure civile, Introduction à la comptabilité générale. Modules du semestre 5 : Droit commercial, Droit pénal spécial, Droit du travail, Droit international des affaires, Contrats commerciaux, Introduction au droit bancaire, Français juridique, Création d’entreprise. Modules du semestre 6 : Droit des sociétés, Droit des procédures collectives, Droit des effets de commerce et des instruments de paiement, Techniques de communication et développement personnel, Droit des marchés financiers, Droit de la propriété intellectuelle, Fiscalité de l’entreprise. Métiers cités par la page officielle : Avocat d'affaires, huissier ou notaire (selon les conditions d'accès propres à chaque profession), juriste d'entreprise, fiscaliste, conseiller juridique, collaborateur en cabinet, cadre juridique en banque, assurance ou secteur public.

### DOCUMENT : licence-droit-prive-isb
- **document_id** : `licence-droit-prive-isb`
- **source_url** : https://isb.tn/droit-prive-2/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Droit Privé
- **niveau** : licence
- **langue_formation** : FR
- **credits** : 180

Droit civil, pénal, droit du travail, voies d'exécution, droit international privé. Prérequis : Bac Sciences, Maths, Tech, Éco-Gestion, Lettres, Info. Débouchés : Avocat, magistrat (selon les conditions d'accès propres à chaque profession), juriste en entreprise. Crédits : 180 crédits. Langue d'enseignement : français. Date limite d'inscription : 15 septembre. Durée : trois ans. Modules du semestre 1 : Droit constitutionnel : Théorie générale, Introduction à l’étude du droit objectif, Théorie générale du droit subjectif, Français juridique, Anglais juridique, Informatique, Méthodologie juridique, Droits de l’homme, Introduction au droit musulman. Modules du semestre 2 : Droit constitutionnel : systèmes politiques, Organisation administrative, Droit des biens, Français juridique, Anglais juridique, Informatique, Sociologie politique, Droit pénal général. Modules du semestre 3 : Finances publiques, Activité administrative, Théorie générale de l’obligation : le contrat, Français juridique, Anglais juridique, Informatique, Droit du développement durable, Droit commercial. Modules du semestre 4 : Contentieux administratif, Théorie générale de l’obligation : la responsabilité, Droit de la famille, Français juridique, Anglais juridique, Informatique, Droit parlementaire, Procédure civile, Introduction à la comptabilité générale. Modules du semestre 5 : Droit commercial, Droit des contrats spéciaux, Droit international privé, Droit du travail, Droit pénal spécial, Voies d’exécution, Français juridique, Création d’entreprises. Modules du semestre 6 : Droit des suretés, Droit des sociétés, Droit des procédures collectives, Français juridique, Techniques de communication et développement personnel, Effets de commerce et moyens de paiement, Droit du transport et assurances. Métiers cités par la page officielle : Avocat, magistrat, huissier ou notaire (selon les conditions d'accès propres à chaque profession), juriste en entreprise, greffier ou inspecteur de la fonction publique (sur concours), assistant juridique, cadre dans le secteur public.

### DOCUMENT : master-mba-isb
- **document_id** : `master-mba-isb`
- **source_url** : https://isb.tn/program-mba/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Master of Business Administration (MBA)
- **niveau** : master
- **langue_formation** : EN
- **credits** : 120
- **duree** : 2

Premier et unique MBA de Sfax. Intègre l'IA dans les décisions stratégiques, le leadership et l'innovation digitale. Prérequis : Licence ou maîtrise en gestion ou ingénierie, maîtrise de l'anglais et du français, entretien. Débouchés : Directeur général, DAF, cadre dirigeant multinational. Durée : 2 ans. Crédits : 120 crédits. Langue d'enseignement : anglais. Rentrée : octobre. Date limite d'inscription : 1er octobre. Dossier : CV détaillé, relevés de notes, diplômes, expériences, références et stages ; demande examinée par un comité d'universitaires et de professionnels. Modules du semestre 1 : Business Foundations, Business English, Business Economics, Financial Accounting, Financial Management, Business Statistics, Marketing Management, Conflict Management and Negotiations. Modules du semestre 2 : Managerial Accounting, Operations & Supply Chain Management, Management Information Systems, Project Management, Human Resources Management, Change Management & Leadership, Crisis and Risk Management, Marketing Communications. Modules du semestre 3 : Strategic Management, Global Marketing, Quality Management, Organizational Behavior, Multinational Business Finance, Business Strategy Game, Business Intelligence, Research Methodology. Modules du semestre 4 : Internship. Métiers cités par la page officielle : Directeur général, directeur administratif et financier, cadre supérieur bancaire, directeur des systèmes d'information, chef contrôleur de gestion, directeur des ressources humaines.

### DOCUMENT : master-science-finance-isb
- **document_id** : `master-science-finance-isb`
- **source_url** : https://isb.tn/program-msf/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Master of Science in Finance (option Finance Digitale)
- **niveau** : master
- **langue_formation** : EN
- **credits** : 120
- **duree** : 2

Trading Room simulation FX, modélisation financière Python/VBA, FinTech (IA, Blockchain, Big Data), finance islamique. Mobilité internationale : ESC Clermont, Montpellier Business School, Collège de Paris. Débouchés : Ingénieur financier, auditeur financier, Risk Manager, analyste crédit. Durée : 2 ans. Crédits : 120 crédits. Langue d'enseignement : anglais. Rentrée : octobre. Date limite d'inscription : 1er octobre. Admission : examen du dossier par la commission du mastère puis entretien de sélection. Partenaires de mobilité : IDRAC, YSCHOOLS, ICD, American Business School, CEFAM, EPSI, WIS ; deuxième année possible en France (ESC Clermont, Montpellier Business School, Collège de Paris) selon les conditions de chaque établissement. Modules du semestre 1 : Contemporary Economy, Business Law, Taxation of Financial Instruments, Business English 1, Business Communication 1, Investment And Financing Decision, Financial Diagnosis and Cash Management, Management Control, Market Microstructure, International Trade Finance. Modules du semestre 2 : International Finance, Portfolio Management, Stock Market Analysis, Business English 2, Business Communication 2, Foreign Exchange Trading Room Simulation, Financial Modeling: VBA Excel, Applied Statistics in Finance, Islamic Finance, Insurance, Company Evaluation. Modules du semestre 3 : Financial Risk Management, Derivatives Management, Financial Engineering, Banking Management, Financial Modeling: Python for Finance, Fintech: Big Data, Artificial Intelligence, Blockchain, Leadership, Research Methodology, Financial Business Plan. Modules du semestre 4 : End-of-study internship dissertation. Métiers cités par la page officielle : Ingénieur financier, auditeur financier, responsable des risques financiers, analyste financier ou analyste crédit, gestionnaire de portefeuille, inspecteur bancaire, chargé d'affaires en ingénierie financière, chargé de projet en fusions-acquisitions ; avec l'expérience, directeur financier ; option finance digitale : FinTech ou création de startup.

### DOCUMENT : master-marketing-digital-anglais-isb
- **document_id** : `master-marketing-digital-anglais-isb`
- **source_url** : https://isb.tn/mmd-en/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Master Marketing Digital (en anglais)
- **niveau** : master
- **langue_formation** : EN
- **credits** : 120
- **duree** : 2

UX/UI, Marketing Automation, Data Mining, Mobile Marketing, Web Analytics, SEO/SEA, Google Ads. Mobilité possible à Montpellier Business School. Débouchés : Responsable stratégie digitale, Marketing Automation Specialist, Social Media Manager. Durée : 2 ans. Crédits : 120 crédits. Langue d'enseignement : anglais. Rentrée : octobre. Date limite d'inscription : 1er octobre. Admission : licence ou maîtrise en gestion ou en ingénierie (ou équivalent), maîtrise du français et de l'anglais, examen du dossier par un comité d'universitaires et de professionnels et entretien de sélection. Modules du semestre 1 : Introduction au Marketing Digital, Branding: Image de marque, Anglais des affaires 1, Création et animation graphique, E-CRM, Media Planning Digital (Création publicitaire), Marketing direct et e-mailing, Analyse des outils quantitatifs en Marketing, Marketing international. Modules du semestre 2 : Conception des systèmes d’information, Algorithme et structure de données, Tableau de bord, Droit d’internet et de commerce électronique, Stratégie Marketing Digital, Atelier Web Mastering I, Analyse du comportement du consommateur digital (Marketing Automation), Anglais des affaires 2, Référencement et indexation des sites web, Web Analytics et Traffic Management, Marketing Mobile (UX / UI design). Modules du semestre 3 : Techniques Qualitatives en Marketing (Google Ads), Data Mining et Big Data, Marketing viral et Buzz Marketing, Social Media Marketing, E-commerce et paiement électronique, Atelier Web Mastering II (E-commerce), Gestion des projets, Business Games, Anglais des affaires 3, Mini Projet. Modules du semestre 4 : Mémoire et soutenance de stage. Métiers cités par la page officielle : Responsable de la stratégie digitale, consultant en stratégie digitale, responsable CRM, chef de projet e-commerce ou e-business, Marketing Automation Specialist, Web Traffic Manager, Social Media Manager, Paid Ads Specialist, SEO/SEA Specialist, Media Planner.

### DOCUMENT : mastere-marketing-digital-fr-isb
- **document_id** : `mastere-marketing-digital-fr-isb`
- **source_url** : https://isb.tn/mmd/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Mastère Marketing Digital (en français)
- **niveau** : master
- **langue_formation** : FR
- **credits** : 120
- **duree** : 2

Approche CréaDataIA : 70 % d'enseignants experts du digital, plus de 50 % d'intégration de l'intelligence artificielle dans le cursus. Mobilité : Montpellier Business School, Y-Schools. Débouchés : Social Media Manager, SEO/SEA Specialist, Brand Manager, Growth Marketer. Durée : 2 ans. Crédits : 120 crédits. Langue d'enseignement : français. Rentrée : octobre. Date limite d'inscription : 1er octobre. Admission : licence ou maîtrise en gestion ou en ingénierie (ou équivalent), maîtrise du français et de l'anglais, examen du dossier par un comité d'universitaires et de professionnels et entretien de sélection. Modules du semestre 1 : Introduction au Marketing Digital, Branding: Image de marque, Anglais des affaires 1, Création et animation graphique, E-CRM, Media Planning Digital (Création publicitaire), Marketing direct et e-mailing, Analyse des outils quantitatifs en Marketing, Marketing international. Modules du semestre 2 : Conception des systèmes d’information, Algorithme et structure de données, Tableau de bord, Droit d’internet et de commerce électronique, Stratégie Marketing Digital, Atelier Web Mastering I, Analyse du comportement du consommateur digital (Marketing Automation), Anglais des affaires 2, Référencement et indexation des sites web, Web Analytics et Traffic Management, Marketing Mobile (UX / UI design). Modules du semestre 3 : Techniques Qualitatives en Marketing (Google Ads), Data Mining et Big Data, Marketing viral et Buzz Marketing, Social Media Marketing, E-commerce et paiement électronique, Atelier Web Mastering II (E-commerce), Gestion des projets, Business Games, Anglais des affaires 3, Mini Projet. Modules du semestre 4 : Mémoire et soutenance de stage. Métiers cités par la page officielle : Responsable marketing relationnel / CRM, chef de projet e-commerce, brand manager, Web Traffic Manager, SEO & SEA Specialist, Marketing Automation Specialist, Growth Marketer (AI-oriented), Social Media Manager.

### DOCUMENT : mastere-comptabilite-isb
- **document_id** : `mastere-comptabilite-isb`
- **source_url** : https://isb.tn/program-mpc/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Mastère Professionnel en Comptabilité
- **niveau** : master
- **langue_formation** : FR
- **credits** : 120
- **duree** : 2

Préparation au CES de révision comptable (concours national). Normes IFRS, fiscalité des sociétés, audit financier et organisationnel. Prérequis : Licence en comptabilité. Débouchés : Auditeur interne, contrôleur de gestion, conseiller fiscal, consultant indépendant. Le mastère prépare l'examen national d'expertise comptable ; l'accès aux professions d'expert-comptable et de commissaire aux comptes reste soumis aux conditions propres à leur exercice. Durée : 2 ans. Crédits : 120 crédits. Langue d'enseignement : français. Rentrée : octobre. Date limite d'inscription : 16 septembre. Admission : licence en comptabilité, examen du dossier par la commission du mastère puis entretien de sélection. Modules du semestre 1 : Normes internationales d’information financière -1-, Évaluation et regroupements d’entreprises, Droit des sociétés commerciales approfondi, Fiscalité approfondie, Marchés financiers et évaluation des actifs, Contrôle de gestion (approfondi et stratégique), Économie internationale, Anglais des affaires. Modules du semestre 2 : Normes internationales d’information financière -2-, Audit financier et éthique professionnelle -1-, Droit des procédures collectives, Expertise judiciaire et arbitrage, Les avantages fiscaux, Ingénierie financière, Finance d’entreprise. Modules du semestre 3 : Consolidation des états financiers, Audit financier et éthique professionnelle -2-, Commissariat (aux comptes et aux apports), Droit pénal des affaires, Fiscalité internationale, Contrôle et contentieux en matière fiscale, Finance internationale, Stratégie de l’entreprise. Modules du semestre 4 : Soutenance de mémoire de stage, PFE, Rapport de stage.

### DOCUMENT : mastere-finance-entreprise-isb
- **document_id** : `mastere-finance-entreprise-isb`
- **source_url** : https://isb.tn/program-minf/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Mastère Professionnel en Finance d'Entreprise et Ingénierie Financière
- **niveau** : master
- **langue_formation** : FR
- **credits** : 120
- **duree** : 2

Évaluation des entreprises, fusions-acquisitions, gestion de trésorerie, FinTech, Python pour la finance. Mobilité internationale vers la France. Débouchés : Chargé d'affaires en ingénierie financière, Risk Manager, DAF. Crédits : 120 crédits. Langue d'enseignement : français. Date limite d'inscription : 16 septembre. Intitulé complet : Mastère professionnel en finance d'entreprise et ingénierie financière, option finance digitale. Durée : 2 ans. Admission : licence ou maîtrise en gestion, finance ou comptabilité (ou équivalent), examen du dossier par la commission du mastère puis entretien de sélection. Mobilité : partenaires IDRAC, YSCHOOLS, ICD, American Business School, CEFAM, EPSI, WIS ; deuxième année possible en France (ESC Clermont, Montpellier Business School, Collège de Paris) selon les conditions de chaque établissement. Modules du semestre 1 : Économie contemporaine*, Droit des affaires, Fiscalité des instruments financiers, Anglais des affaires 1*, Communication des affaires 1*, Décision d’investissement et de financement, Diagnostic financier et Gestion de trésorerie, Management et CG, Microstructure et organisation des marchés financiers, Financement des opérations du commerce international. Modules du semestre 2 : Finance internationale, Gestion de portefeuille, Analyse boursière, Anglais des affaires 2*, Communication des affaires 2*, Simulation en salle de marché de change*, Modélisation financière : VBA Excel*, Progiciels statistiques appliqués à la finance*, Finance islamique, Assurance, Évaluation des entreprises. Modules du semestre 3 : Gestion des risques financiers, Gestion des produits dérivés, Ingénierie financière, Gestion bancaire, Modélisation financière : PYTHON pour finance*, FINTECH : Big data, Artificial Intelligence, Blockchain*, Leadership*, Méthodologie de recherche*, Financial Business Plan*. Modules du semestre 4 : Cas de synthèse en Comptabilité, Audit financier et éthique professionnelle, Commissariat aux comptes, Gestion et management des systèmes d’information, Droit des affaires, Fiscalité, Finance. Métiers cités par la page officielle : Ingénieur financier, auditeur financier, gestionnaire des risques financiers (Risk Manager), analyste financier ou analyste crédit, gestionnaire de portefeuille, inspecteur de banque, chargé d'affaires en ingénierie financière, chargé de mission en fusions-acquisitions ; avec l'expérience, directeur financier.

### DOCUMENT : mastere-droit-affaires-co-construit-isb
- **document_id** : `mastere-droit-affaires-co-construit-isb`
- **source_url** : https://isb.tn/master-in-business-law-english/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Mastère Professionnel Co-construit en Droit des Affaires (ISL)
- **niveau** : master
- **langue_formation** : FR
- **credits** : 120
- **duree** : 2

Mastère professionnel co-construit en droit des affaires, avec magistrats et avocats parmi les intervenants. Langue : la page indique « Anglais » dans son encadré, mais son texte précise que la formation se déroule en français, avec des enseignements en arabe et en anglais juridique (à confirmer auprès de l'ISB). Certifications : Compliance Management, DPO, LegalTech. Débouchés : Juriste d'entreprise, Compliance Officer, Contract Manager, DPO. Durée : 2 ans. Crédits : 120 crédits. Rentrée : octobre. Date limite d'inscription : 1er octobre. Admission : licence en droit privé, droit public, gestion ou économie ; critères pédagogiques et entretien de sélection ; accès possible en deuxième année après une première année de mastère équivalente. Autres certifications préparées : Contract Management, arbitrage et médiation, anglais juridique. Modules du semestre 1 : Droit commercial I : Les règles communes des sociétés, Fiscalité de l’entreprise individuelle, Droit pénal des affaires, Droit de l’investissement et incitations financières, Droit de la propriété intellectuelle, Contrôle et contentieux fiscaux, Droit du travail, Droit du commerce électronique, Responsabilité professionnelle, Anglais des affaires I. Modules du semestre 2 : Droit fiscal des sociétés, Droit du marché financier I, Droit bancaire I : Institutions bancaires et financières, Droit commercial II : SA et SARL, Arbitrage commercial, Droit de la sécurité sociale, Droit de la concurrence, Droit du commerce maritime, Création d’entreprise, Anglais des affaires II, Communication Interculturelle (C2I). Modules du semestre 3 : Incitations fiscales à l’investissement, Droit du marché financier II, Contrats commerciaux spéciaux, Droit bancaire II : Les opérations bancaires, Droit des procédures collectives, Droit des assurances, Voies d’exécution, Finance islamique, Gestion des conflits, Projet tutoré. Modules du semestre 4 : Immersion professionnelle, Stage professionnel, Séminaires de méthodologie, Mémoire professionnel, Projet de Fin d’Études, Soutenance devant un jury composé d’universitaires et de professionnels. Métiers cités par la page officielle : Juriste d'entreprise, conseiller juridique, consultant en droit des affaires, juriste bancaire ou fiscaliste, Compliance Officer, Contract Manager, DPO ; avec l'expérience, responsable juridique ; avocat ou magistrat selon les conditions propres à chaque voie.

### DOCUMENT : mastere-marketing-distribution-relation-client-isb
- **document_id** : `mastere-marketing-distribution-relation-client-isb`
- **source_url** : https://isb.tn/marketing-distribution-et-relation-client/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Mastère Professionnel Marketing : Distribution et Relation Client
- **niveau** : master
- **langue_formation** : FR

Distribution et marketing client multicanal, e-commerce, CRM, fidélisation client, outils SPSS/SAS. Débouchés : Category Manager, Chef de projet CRM, Responsable des ventes à distance et des sites web marchands. Public visé : cadres de haut potentiel de tout horizon. Modules du semestre 1 : Stratégies des distributeurs, Merchandising, Marketing stratégique, Communication en entreprise, Gestion des conflits, Statistiques appliquée, Etude et Recherche en Marketing, Négociation Commerciale, Anglais des Affaires. Modules du semestre 2 : Gestion de la Relation Client (CRM), Promotion des Ventes, Marketing Interactif, Marketing Client Multicanal, Systèmes d’Information Organisationnel, Tableau de bord et Progiciels de gestion, Développement des compétences comportementales, Gestion de stress, Statistiques décisionnelles en Marketing, Logiciels de simulation en marketing : Easicrm MARKETING/E-DEAL MARKETING, Utilisation informatique des logiciels SPSS / SAS en pratique. Modules du semestre 3 : Marketing International, Techniques de Négociation Internationale, Gestion de la force de vente, Travail en équipe, Droit du Travail, Conception et gestion de chaines logistiques, Gestion des marques de distributeurs, Pratique de résolution de problème de gestion, Gestion de projets, Gestion de la qualité, Jeux d’entreprise, Séminaires professionnels. Modules du semestre 4 : Stage. Métiers cités par la page officielle : Manager de la distribution, responsable marketing en magasin, merchandiser, responsable des études, responsable trade-marketing, chef de produits, chef de rayon, franchiseur, category manager, attaché commercial, chef de projet CRM, responsable des ventes à distance et des sites web marchands, responsable du service consommateurs, chef de projet fidélisation, chargé de clientèle.

### DOCUMENT : mastere-management-marketing-agroalimentaire-isb
- **document_id** : `mastere-management-marketing-agroalimentaire-isb`
- **source_url** : https://isb.tn/management-et-marketing-des-produits-agroalimentaires/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Mastère Co-construit Management et Marketing des Produits Agroalimentaires
- **niveau** : master
- **langue_formation** : FR

Marketing agroalimentaire, export, digitalisation des business models, big data et CRM appliqués. Débouchés : Chef de produit, responsable digital business agroalimentaire. Modules du semestre 1 : Management des organisations, Système d’information organisationnel, Marketing stratégique, Marketing des produits agroalimentaires, Anglais, Economie et filières agro-alimentaires, Évaluation des professionnels (certification) et des pratiques professionnelles, Application au Système de Gestion Intégré (ERP CRM), Utilisation informatique des logiciels SPSS / SAS en pratique, Droit économique et droit des sociétés agro-alimentaires, Droit de la concurrence appliqué à l’industrie agro-alimentaire. Modules du semestre 2 : la page officielle affiche la même liste qu'au semestre 1 (probable erreur de la page, à confirmer auprès de l'ISB). Modules du semestre 3 : Conservation et techniques d’emballage des aliments, Normes d’étiquetage et additifs alimentaires, Etude de marché de l’industrie agro-alimentaire, La segmentation marchés/clients, Espagnol, Management de Projets, Logiciel de traitement et analyse des données biostatistiques, Droit pénal des affaires, Droit de brevets et propriété industrielle, Séminaires professionnels sur les filières agro-alimentaires ciblées, Projet tutoré. Modules du semestre 4 : Stage : Séminaires de Méthodologie. Métiers cités par la page officielle : Chef de produit, Responsable marketing/ consultant marketing alimentaire et marketing digital, Responsable études de marché, Commercial(e) en produits alimentaires secs en gros (ROME), Manager / Manageuse rayon alimentaire (ROME), Responsable de rayon produits alimentaires (ROME), Chef de département alimentaire (ROME), Chef de secteur produits alimentaires (ROME), Technicien / Technicienne de recherche alimentaire (ROME), Responsable marketing vente – chef de produit, Responsable amélioration des performances industrielles, Contrôleur de gestion industrielle, Responsable digital business agroalimentaire.

### DOCUMENT : mastere-audit-interne-isb
- **document_id** : `mastere-audit-interne-isb`
- **source_url** : https://isb.tn/audit-interne/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Mastère Audit Interne
- **niveau** : master
- **langue_formation** : FR

Préparation aux certifications internationales CIA (Certified Internal Auditor) et CISA (Certified Information Systems Auditor). Audit des SI, IFRS, diagnostic et contrôle interne. Débouchés : Auditeur interne, auditeur en système d'information, consultant interne en gestion, conseiller en gestion. Modules du semestre 1 : Contrôle de gestion approfondi, Management stratégique, Droit des affaires, Anglais des affaires 1, Logiciels de statistiques appliquées, Normes de présentation IFRS : Divulgation en XBRL, Essentiel des normes IFRS, CAC et audit externe. Modules du semestre 2 : Anglais des affaires 2, Fiscalité de l’entreprise, Diagnostic et évaluation des entreprises, Finance d’entreprise, Normes IFRS et difficultés comptables, Consolidation, Gestion des risques et le contrôle interne, Gestion de projets, Communication en entreprise, Systèmes d’information de gestion. Modules du semestre 3 : Audit informatique (ISA, ITIL, ISO), Normes et processus d’audit des SI, Cas de synthèse en audit des SI, Cas de synthèse en audit interne, Cas de synthèse en conseil, Progiciels métiers, Droit des entreprises en difficultés, Compétences de base en relations interpersonnelles, Séminaires professionnels. Modules du semestre 4 : Stage. Métiers cités par la page officielle : Auditeur interne, auditeur en système d'information, responsable des systèmes d'information, directeur des systèmes d'information, consultant interne en gestion, conseiller en gestion.

### DOCUMENT : licence-gestion-isb
- **document_id** : `licence-gestion-isb`
- **source_url** : https://isb.tn/lng/
- **type** : programme
- **statut_verification** : `non_verifie` — **statut_extraction** : `site_officiel_2026-12-12`
- **formation** : Licence Nationale en Gestion
- **niveau** : licence
- **langue_formation** : FR
- **credits** : 180
- **duree** : 3

Licence Nationale en Gestion (ISB), accessible après le baccalauréat. Durée : 3 ans. Crédits : 180 crédits. Langue d'enseignement : français. Date limite d'inscription : 15 septembre. Parcours : Comptabilité dès la deuxième année, ou tronc commun puis spécialisation en troisième année en Finance, Marketing, Management ou Gestion des Ressources Humaines (GRH). Débouchés : assistant comptable, analyste financier junior, assistant marketing, chargé de recrutement, assistant manager. Admission : baccalauréat ; démarches, documents requis et calendrier auprès du service d'admission. Mobilité internationale possible selon les partenariats (conditions à vérifier auprès du service international).

