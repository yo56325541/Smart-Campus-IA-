# Dossier candidat, équivalences et entretien de compétences (tâches 10, 11, 12, 15, 16, 17, 18)

Migration `010_dossier_agent_competences`. Elle ne fait que des ajouts : 4 tables et 2 colonnes nullables sur `equivalences`. Elle reprend aussi en base les 11 questions de l'entretien.

## Tâche 10 : relevés de notes

| Étape | Détail |
|---|---|
| Dépôt | Route existante `POST /applications/{id}/documents/upload`, avec `document_type=releve_notes` |
| Lecture | `POST /documents/{id}/transcript` (`app/transcripts.py`), qui crée une ligne `transcript_extractions` |
| Texte | `text_extraction` lit les PDF texte, DOCX, HTML et TXT. Une image ou un scan n'a pas de texte : aucun OCR n'est installé. Le statut devient `a_completer` et le candidat saisit ses matières |
| Matières | Lues par des règles : en-tête de tableau, ou nombres repérés par leur unité (h, ECTS, cr, /20) et leur plage. Si moins de 2 matières sont trouvées et que le moteur Qwen est actif, le modèle local relit le texte (JSON contraint) |
| Validation | Pydantic : note de 0 à 20, crédits ≤ 60, heures ≤ 600, nom lisible. Une valeur absente reste vide, jamais inventée |
| Correction | `PUT /transcripts/{id}/subjects`, par le candidat seul. Le statut devient `corrige`. La lecture automatique d'origine est conservée (`extracted_subjects`), et chaque ligne garde son origine (`regles`, `qwen` ou `candidat`) |

## Tâche 11 : comparaison matière par matière

Module `app/subject_matching.py`.

**Matières exigées** : les matières de la formation visée (table `courses`) des années qui précèdent le niveau demandé. Pour une entrée en 2e année, ce sont les semestres S1 et S2. Pour une entrée en 1re année, toutes les matières servent de référence.

**Appariement** : un à un, en partant de la meilleure similarité des intitulés.
- Avec les embeddings du RAG (`qwen3-embedding`) : seuils 0,85 (même matière) et 0,75 (matière proche). Ils ont été mesurés sur 14 paires d'intitulés : même matière de 0,87 à 0,97, matière proche de 0,79 à 0,85, sans rapport de 0,46 à 0,68.
- Sinon, recouvrement des mots : seuils 0,6 et 0,34.

**Statut de chaque matière exigée** :

| Statut | Condition |
|---|---|
| `equivalente` | Même matière, volume ≥ 80 % (heures ou crédits) et note ≥ 10 |
| `partielle` | Matière seulement proche, volume insuffisant ou inconnu, ou note < 10. La raison est indiquée |
| `manquante` | Aucune matière du relevé ne correspond |

**Taux de couverture** : crédits couverts / crédits exigés, en comptant 1 pour une matière équivalente et 0,5 pour une partielle.

**Le rapport contient** :
- la matrice complète, avec la similarité, les rapports de volume et la note ;
- les matières manquantes et partielles ;
- les matières du relevé sans correspondance ;
- les seuils utilisés et la méthode.

**Limite signalée dans chaque rapport** : la table `courses` ne compte que 1 à 8 matières par formation, et aucun document officiel n'y est rattaché. Le rapport le dit (`reference.source`, `warnings`). Il ne présente pas ce référentiel comme le programme officiel.

## Tâche 12 : rapport rattaché à la demande, états et décision

- **Lancement** : `POST /equivalences/{id}/subject-analysis` (`{transcript_id}`), par le candidat propriétaire ou par un responsable de l'établissement.
- **Rattachement** : le rapport est enregistré dans `equivalences.subject_report`, et le relevé utilisé dans `equivalences.transcript_id`.
- **Liste non relue** : si le candidat n'a pas relu la liste, un avertissement est ajouté au rapport.
- **États** : `etat` vaut `a_examiner` (statuts `pending` ou `under_review`), `valide` (`approved`) ou `refuse` (`rejected`). Après l'analyse, la demande passe en `under_review`.
- **Décision humaine** : par la route existante `PATCH /equivalences/{id}/review`. Le candidat en est maintenant notifié (`notifications`, type `decision_equivalence`). Une demande tranchée ne peut plus être réanalysée (409).

## Tâche 15 : agent relié à la préinscription et à la réservation

L'outil `preinscription` est ajouté au catalogue de l'agent, en mode étudiant uniquement. L'outil `booking` agit maintenant pour un étudiant.

**Déroulé** (`app/agent_actions.py`, nœuds `preinscription`, `booking` et `pending_action` du graphe) :
1. **Routeur** : le LLM choisit l'outil.
2. **Paramètres** : un second appel court au LLM extrait l'action (`consulter`, `creer`, `soumettre`, `reserver` ou `annuler`) et la formation citée, en JSON contraint par un schéma Pydantic. En mode règles, des mots-clés servent de secours.
3. **Collecte** : Python résout la formation dans le catalogue, et trouve le dossier en brouillon, la candidature soumise ou les créneaux libres. Il demande ce qui manque par un choix numéroté (action `collecte`).
4. **Récapitulatif** : l'agent affiche ce qui sera fait (formation, année, créneau) ; l'action passe à `a_confirmer`.
5. **Confirmation** : seul un « oui » explicite au tour suivant lance l'action (français, derja, arabe ou anglais). Un « non » l'annule. Tout autre message abandonne l'action (`expiree`) et suit le routage habituel. Une action en attente expire après 30 minutes.
6. **Exécution** : par les routes existantes (`create_application`, `submit_application`, `book_interview`, `cancel_interview`), avec les mêmes contrôles : propriétaire, statut, verrou du créneau, notifications.

Tout est journalisé dans `agent_actions` : paramètres, statut, résultat ou erreur, date de confirmation. Le candidat, le dossier et le créneau viennent toujours du JWT et de la base, jamais du modèle. Un visiteur ne peut pas se préinscrire par l'agent.

**Mesure** (`scripts/routing_benchmark.py`, 54 messages du jeu de dev `data/eval_dev_routing.json`) :

| Mesure | Résultat |
|---|---|
| Routage | 52/54 au total ; 47/48 sur les 48 cas d'avant (46/48 auparavant) |
| Outil `preinscription` | 5/6 ; raté : r50, en arabizi, envoyé au RAG |
| Actions extraites pour les étudiants | 9/9 |
| Latence p50 du routeur | 3,0 s |

## Tâches 16, 17 et 18 : entretien de compétences

**Tâche 16, banque de questions** : table `competence_questions`, avec pour chaque question :
- le code et la compétence ;
- le type (QCM ou question ouverte) ;
- les options et la bonne réponse, ou la réponse de référence et les mots attendus ;
- la difficulté, de 1 à 3 ;
- les formations concernées.

Les 11 questions existantes y sont reprises ; la banque intégrée ne sert plus que de secours si la table est vide.

**Tâche 16, critères par formation** : table `competence_criteria` (formation, compétence, score minimal, poids).
- Aucun critère n'est créé d'office : c'est à l'établissement de les fixer.
- Sans critère, le rapport compare à un seuil par défaut de 50, signalé comme tel.

**Tâche 16, API `/competence`** :

| Route | Rôle |
|---|---|
| GET, POST `/questions` | Lister, créer |
| PATCH, DELETE `/questions/{id}` | Modifier ; DELETE désactive la question, car les rapports passés la citent |
| GET, PUT `/criteria` | Lister ; PUT crée ou met à jour |
| DELETE `/criteria/{id}` | Supprimer un critère |

La lecture est ouverte au personnel. L'écriture est réservée à l'admin, au responsable des entretiens et aux responsables académiques, ces derniers pour leur établissement seulement.

**Tâche 17, choix et progression** :
- **Compétences évaluées** : celles des critères des formations demandées par le candidat (ses candidatures), par poids décroissant ; sinon, celles de son profil d'orientation.
- **Questions** : posées une à une. Les questions réservées aux formations visées passent en premier, puis celles dont la difficulté est la plus proche du niveau courant. Ce niveau monte après une bonne réponse et descend après une erreur.
- **État** : chaque question est figée dans l'état au moment où elle est posée. Une modification ultérieure de la banque ne change donc pas un entretien en cours.
- **Progression** : `GET /users/me/competence-assessment`. Un entretien commencé avant la migration reprend sans perte.

**Tâche 18, rapport** :
- scores par compétence et fiabilité (« limitée » si la compétence repose sur une seule question) ;
- comparaison aux critères de chaque formation demandée : atteint, non atteint ou non évalué, avec le taux d'adéquation pondéré ;
- synthèse rédigée par Python, sans LLM ;
- parcours des difficultés.

**Réponses non évaluables de façon fiable** : elles sont exclues des scores et listées.
- QCM : réponse non comprise deux fois de suite (la première fois, la question est reposée).
- Question ouverte : moins de 5 mots.
- La note de motivation reste « indicative (critères simples sur le texte) ».

## Ce qui n'est pas fait

- **Pas d'OCR** pour les relevés scannés : il faudrait installer Tesseract, ce qui demande ton accord. Le candidat saisit alors ses matières.
- **Référentiel incomplet** : les matières des formations (`courses`) ne viennent pas des documents officiels. Une comparaison fiable demande de saisir les maquettes officielles.
- **Lecture par Qwen non mesurée** : aucun relevé réel n'est disponible dans le dépôt pour la mesurer.
- **Aucune question n'est générée par le LLM** : l'agent choisit dans la banque validée par l'établissement, ce qui est volontaire.
