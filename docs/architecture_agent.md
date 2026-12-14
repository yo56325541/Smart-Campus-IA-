# Agent SmartCampus : architectures comparées et responsabilités (tâche 7)

Ce document compare les architectures possibles pour l'agent, justifie celle qui est retenue et fixe ce qui revient au LLM, à LangGraph, au backend Python et aux personnes. Le code correspondant se trouve dans `app/agent_graph.py` (tâche 8) et dans `app/agent_config.py` avec `app/routers/agent.py` (tâche 9).

> Aucune mesure n'a été faite pour ce document : ni test, ni benchmark. Les ordres de grandeur de latence viennent des journaux déjà observés du pipeline RAG (compréhension Qwen : 3 à 7 s par question, modèle chargé). Le surcoût du routeur LLM reste **à mesurer**.

## 1. Contraintes du projet

- **Matériel** : RTX 3050 avec 4 Go de VRAM. Un seul modèle de génération tourne en mémoire : `smartcampus-derja-qwen3-4b` via Ollama, `num_ctx` 2048. Le projet n'utilise pas d'API payante.
- **Langues** : français, anglais et derja tunisienne, en arabizi ou en graphie arabe.
- **Fiabilité** : aucune information universitaire inventée ; les décisions administratives (admission, équivalence) restent humaines.
- **Données** : pas d'entraînement sur le PC, datasets versionnés inchangés.
- **Existant à réutiliser** :
  - pipeline RAG LangGraph (`app/rag_pipeline.py`) ;
  - entretiens d'orientation et de compétences ;
  - outils de rendez-vous et d'équivalence ;
  - notifications.

## 2. Architectures comparées

| Architecture | Complexité | Coût (latence, VRAM, maintenance) | Qualité de décision | Adéquation au projet |
|---|---|---|---|---|
| **A. Règles Python** (regex, mots-clés, `if`) : ancien `plan_turn` | Faible au départ ; augmente à chaque formulation nouvelle | Pas d'appel modèle, décision immédiate. Maintenance lourde : chaque variante derja ou arabizi demande une nouvelle regex | Bonne sur les formulations prévues ; échoue sur les reformulations, l'ironie et les messages mixtes | Gardée **en secours** seulement |
| **B. Graphe LangGraph + routeur LLM à sortie structurée** (retenue) | Moyenne : un graphe explicite, un schéma Pydantic, des nœuds qui appellent les services existants | Un appel court au modèle déjà chargé (prompt de quelques centaines de jetons, au plus 90 à 160 jetons en sortie). Aucune VRAM supplémentaire | Compréhension par le modèle, limitée aux outils autorisés et vérifiée par Python | **Retenue** : décisions traçables, configurables et sûres |
| **C. Agent ReAct / appel de fonctions libre** (le LLM enchaîne lui-même pensées et appels d'outils) | Élevée : boucle ouverte, analyse des appels, garde-fous à écrire | Plusieurs appels au modèle par message, donc une latence multipliée sur une carte de 4 Go. Comportement difficile à tester | Le modèle 4B fine-tuné n'est pas entraîné à l'appel d'outils : risque d'appels inventés ou d'arguments faux | Rejetée : trop coûteuse et peu fiable avec ce modèle |
| **D. Classifieur d'intention entraîné** (fine-tuning ou embeddings + k plus proches voisins) | Moyenne : jeu étiqueté à construire et à maintenir | Inférence rapide, mais un entraînement est nécessaire (interdit sur le PC). Il faut ré-étiqueter à chaque nouvel outil | Bonne sur la distribution d'entraînement ; ne tient pas compte de l'état de la conversation ni de la configuration | Rejetée pour l'instant |
| **E. Fusion routeur + compréhension RAG en un seul appel Qwen** | Moyenne : un schéma JSON plus large, à valider | Économise environ 1,5 à 2 s par question RAG | Mesurée : choix de l'outil 28/48 contre 46/48 pour B, et compréhension en léger recul | **Essayée puis retirée** (section 7) |
| **F. Multi-agents (superviseur + agents spécialisés)** | Élevée | Plusieurs modèles ou appels : impossible avec 4 Go de VRAM | Pas de gain attendu pour 5 outils | Rejetée |

**Choix : B.**
- **Ce que LangGraph apporte** : une orchestration explicite et testable (nœuds, arêtes conditionnelles), des reprises (`RetryPolicy`), une gestion d'erreur par nœud et un état partagé. Le projet l'utilise déjà pour le RAG.
- **Le LLM** apporte la compréhension des formulations libres. Sa sortie est bornée : schéma Pydantic, énumération limitée aux outils autorisés, vérification Python avant toute exécution.

## 3. Graphe de l'agent (tâche 8)

```mermaid
flowchart TD
    S([START]) --> C[context<br/>mode réel, outils autorisés,<br/>outil précédent, question d'orientation en attente]
    C -->|QCM en cours| CA[competence_answer]
    C -->|routeur llm| D[decide<br/>LLM → ToolDecision Pydantic<br/>2 essais + RetryPolicy]
    C -->|routeur rules| F[fallback<br/>règles historiques]
    D -->|sortie invalide / LLM indisponible| F
    D -->|human_handoff ou<br/>outil à validation| H[human_review<br/>agent_reviews : à examiner]
    D --> R[rag] & O[orientation] & Q[competence] & E[equivalence] & B[booking]
    D -->|aucun outil autorisé| U[unavailable]
    R & O & Q & E & B & CA & F & H -->|erreur de l'outil| X[recover → RAG]
    R & O & Q & E & B & CA & F & H --> L[record<br/>agent_decisions]
    X --> L
    U --> L
    L --> T([END])
```

- **Décision structurée** : `ToolDecision {tool, confidence, needs_human, reason}`. Le schéma JSON transmis à Ollama limite `tool` aux outils activés et autorisés pour le mode. Pydantic valide la sortie ; Python vérifie ensuite que l'outil est autorisé et que la confiance atteint au moins `AGENT_ROUTER_MIN_CONFIDENCE`. Sinon, l'outil par défaut est le RAG. `needs_human` est journalisé, mais ne déclenche pas à lui seul la validation humaine (section 7).
- **État conversationnel** :
  - QCM en cours (état en base) : il reçoit la réponse sans passer par le LLM ;
  - entretien d'orientation : la question en attente est donnée au LLM et la réponse est enregistrée par le service d'orientation ;
  - outil du tour précédent (`agent_decisions`) et dernière réponse de l'assistant.
- **Exploitation des résultats** : chaque outil renvoie un plan.
  - Réponse complète : dossier, QCM, orientation, validation humaine.
  - Post-traitement de la réponse du modèle : rappel de la question d'orientation pour un étudiant, invitation à créer un compte pour un visiteur.
  - La génération RAG, ses contrôles et ses références (`sources`) restent dans `services_llm`.
- **Erreurs et reprises** :

  | Situation | Comportement |
  |---|---|
  | Erreur réseau vers Ollama | Reprise automatique (`RetryPolicy`, 2 essais) |
  | Sortie invalide du LLM | Second essai avec plus de jetons, puis décision par règles |
  | Délai dépassé | Décision par règles |
  | Exception dans un outil | Nœud `recover` (RAG) |
  | Échec du graphe lui-même | `plan_turn_rules`. Le candidat reçoit toujours une réponse |

- **Secours par règles** : les regex de l'ancien `plan_turn` (`plan_turn_rules`) ne décident que si le LLM ne peut pas le faire, ou si `AGENT_ROUTER=rules`. Par défaut, `auto` vaut `llm` avec `NLU_ENGINE=qwen` et `rules` sinon (tests).

## 4. Configuration des outils et des sources (tâche 9)

| Table | Contenu | Défaut sans ligne |
|---|---|---|
| `agent_tools` | `enabled`, `allowed_modes` (visiteur / étudiant), `requires_validation`, `description` donnée au LLM | Catalogue de `agent_config.TOOL_CATALOG` : tout activé, aucune validation |
| `agent_sources` | Règles `kind` (`document`, `institution`, `doc_type`, `verification_status`) + `value` + `enabled` | Tout document officiel publié est autorisé |
| `agent_decisions` | Outil choisi, origine (`llm`, `garde`, `etat`, `secours`), confiance, raison, erreur, trace | — |
| `agent_reviews` | Demandes transmises à un responsable : `a_examiner` → `valide` / `refuse`, réponse | — |

**Règles d'application des sources** :
- Une règle désactivée retire les documents qu'elle désigne de quatre endroits :
  - la recherche vectorielle pgvector (`exclude_slugs`) ;
  - la recherche directe de secours ;
  - le contexte transmis au modèle ;
  - la table des faits officiels.
- Une ligne active ne fait que documenter l'autorisation.
- Les règles ne suppriment aucun document.

**API** (`app/routers/agent.py`, préfixe `/agent`) :

| Méthode et route | Rôle | Droits |
|---|---|---|
| `GET /agent/tools` | Configuration effective des outils | Personnel |
| `PATCH /agent/tools/{name}` | Activer ou désactiver, modes, validation humaine, description | Administrateur, direction |
| `DELETE /agent/tools/{name}` | Retour à la configuration par défaut | Administrateur, direction |
| `GET /agent/sources`, `GET /agent/sources/effective` | Règles ; documents avec leur autorisation effective | Personnel |
| `POST`, `PATCH`, `DELETE /agent/sources[/{id}]` | CRUD des règles de sources | Administrateur, direction, responsables académiques (leur établissement seulement) |
| `GET /agent/decisions` | Journal des décisions | Personnel |
| `GET /agent/reviews`, `PATCH /agent/reviews/{id}` | Validations humaines ; le candidat est notifié | Personnel |

## 5. Responsabilités

| Responsable | Fait | Ne fait jamais |
|---|---|---|
| **LLM** (Qwen, Ollama) | Comprendre la demande et choisir un outil parmi ceux proposés (`ToolDecision`) ; choisir `human_handoff` quand une personne doit traiter la demande. Dans le RAG : comprendre la question et rédiger la réponse à partir des passages transmis | Choisir un outil non proposé (schéma contraint, puis vérification Python) ; calculer un score, un tarif ou une équivalence ; écrire en base ; décider d'une admission ou d'une équivalence |
| **LangGraph** | Orchestrer : ordre des étapes, routage conditionnel, état du tour, reprises, détour en cas d'erreur (`recover`), passage par la validation humaine, journal de décision | Contenir de la logique métier : les nœuds appellent les services existants |
| **Backend Python** | Permissions réelles (JWT, rôle, propriétaire de la conversation, mode visiteur ou étudiant) ; filtrage des outils et des sources autorisés ; validations Pydantic ; calculs (recommandations, scores du QCM, pré-analyse d'équivalence, créneaux) ; transactions et verrous (réservation `FOR UPDATE`) ; contrôles de sortie (montants, liens, sources) ; journalisation et audit | Déléguer une permission au LLM |
| **Personnes** (responsables, direction, commission) | Configurer outils et sources ; examiner les demandes transmises (`/agent/reviews`) ; décisions finales sur les candidatures (`PATCH /applications/{id}/status`), les équivalences (`/equivalences/{id}/review`) et les documents (`/documents/{id}/verify`) ; ouverture des créneaux | — |

## 6. Limites et suites

- **Latence** : le routeur séparé ajoute un appel au modèle à chaque message : 2,8 s en p50 sur le jeu de dev de routage, 3,0 à 4,0 s observés en production. La fusion avec la compréhension (architecture E) a été essayée puis retirée : voir section 7.
- **Qualité du routeur** : elle n'a pas été évaluée. Il faudra un jeu de développement de messages étiquetés par outil, distinct des 39 questions d'évaluation finale.
- **Validation humaine** : elle est asynchrone. L'outil n'est pas exécuté et la demande attend en base. Elle n'utilise pas les interruptions LangGraph (`interrupt`) : elles demanderaient un checkpointer persistant, donc une nouvelle dépendance.
- **Liste des formations (route `catalogue` du RAG)** : elle n'applique pas encore les règles de sources.
- **Migration** : `alembic/versions/009_agent_tools_sources.py` ajoute seulement des tables. Elle est à appliquer lors du prochain déploiement.

## 7. Fusion du routeur et de la compréhension (architecture E) : essayée puis retirée, 13/12/2026

**Ce qui a été essayé** : un seul appel Qwen par message.
- Les champs `outil` et `confiance` étaient ajoutés au schéma JSON de compréhension.
- La compréhension obtenue était réutilisée par le pipeline RAG.

**Décision** : la fusion est retirée, à la demande du projet, et l'agent revient à deux appels :
1. le routeur (`agent_graph.call_router`) ;
2. la compréhension RAG (`understanding.understand`), inchangée.

Il ne reste aucun code de fusion. `understanding.py` a retrouvé sa version précédente.

**Mesures sur les jeux de développement** (même configuration). Rapports dans `reports/fusion/` et `reports/routage/`.

Choix de l'outil, sur `data/eval_dev_routing.json` : 48 messages écrits pour ce jeu, en français, derja (arabizi et arabe) et anglais, couvrant les 6 outils, en mode visiteur et étudiant.

| Routage | Exactitude | booking | equivalence | competence | human_handoff | orientation | rag | Latence p50 |
|---|---|---|---|---|---|---|---|---|
| Fusion | 28/48 | 4/8 | 1/6 | 2/5 | 3/6 | 1/6 | 17/17 | 4 425 ms (compréhension comprise) |
| **Routeur séparé (retenu)** | **46/48** | 8/8 | 5/6 | 5/5 | 6/6 | 5/6 | 17/17 | 2 821 ms (routeur seul) |

Compréhension RAG, sur `dev` (60 questions) :

| | Sans fusion | Fusion |
|---|---|---|
| Intention | 58/60 | 56/60 |
| Entités exactes | 55/60 | 54/60 |
| hit@3 | 0,955 | 0,932 |
| Compréhension p50 | 3 441 ms | 4 760 ms |

**Pourquoi la fusion a échoué** : les exemples de la consigne de compréhension ne portent que sur des questions d'information. Le modèle choisissait donc presque toujours `rag` ou `orientation`, et une demande de rendez-vous en derja partait vers un responsable. La fusion faisait gagner environ 1,5 à 2 s par question RAG, au prix du choix de l'outil et d'un léger recul de la compréhension.

**Erreurs restantes du routeur séparé** :
- r11 « n7eb na3mel mo3adla lel diplome mte3i » → `rag` au lieu de `equivalence` ;
- r27 « 3andi bac technique w n7eb el electronique, chnowa tnasa7ni ? » → `rag` au lieu d'`orientation`.

**Correction conservée** : `needs_human` seul ne mène plus à la validation humaine. Seuls l'outil `human_handoff` ou un outil configuré avec validation obligatoire y mènent, ce qui évite de transmettre une question RAG à un responsable.

## 8. Architecture « compréhension → routage », testée le 13/12/2026

**Principe** (option `AGENT_UNDERSTANDING_FIRST`, retirée après la mesure) :
1. Le nœud `understand` du graphe appelle la compréhension Qwen (`understanding.understand`), inchangée, avec l'historique de la conversation.
2. Le routeur (`decide`) reçoit le message et cette analyse : intention, langue, formations, établissement, reformulation française.
3. Si l'outil est le RAG, le pipeline réutilise cette compréhension sans rappeler Qwen. LangGraph orchestre les trois étapes, avec les mêmes reprises et la même validation humaine.

**Mesure** sur `data/eval_dev_routing.json` (48 messages, 6 outils). Rapports dans `reports/routage/`.

| Architecture | Exactitude | booking | equivalence | competence | human_handoff | orientation | rag | Vers un humain à tort | Latence p50 du choix |
|---|---|---|---|---|---|---|---|---|---|
| **Routage seul (retenu)** | **46/48** | 8/8 | 5/6 | 5/5 | 6/6 | 5/6 | 17/17 | 0 | 2,8 s |
| Compréhension → routage | 43/48 | 7/8 | 5/6 | 5/5 | 6/6 | 6/6 | 14/17 | 2 | 6,2 s (deux appels) |

**Latence par type de message** :
- **question RAG** : environ 6,2 s dans les deux architectures, car les deux appels ont lieu de toute façon ;
- **autres outils** : la compréhension ajoute environ 3,4 s avant le choix de l'outil.

**Erreurs introduites** : l'analyse oriente mal le routeur, car les intentions de la compréhension ne couvrent que les questions d'information.
- r08 « وقتاش نجم نعدي المقابلة متاع القبول ؟ » est analysé comme « conditions d'accès aux études » → `orientation` au lieu de `booking`.
- r37 « Comment se passe la préinscription en ligne ? » → `booking` au lieu de `rag`.
- r46 « قداش ؟ » (intention `imprecis`) → `human_handoff`.
- r47, une question sur les matières du test d'admission → `human_handoff`.

Le gain : `orientation` passe à 6/6 (r27, profil en arabizi).

**Conclusion** : sur ce jeu de dev, cette architecture fait moins bien que le routage seul, et elle allonge les réponses des outils autres que le RAG. Son code a été retiré (14/12/2026). L'agent fait le routage d'abord, puis la compréhension, seulement dans le RAG.

## 9. Actions sur le dossier (tâche 15), 14/12/2026

L'outil `preinscription` est ajouté au catalogue, en mode étudiant uniquement. Pour un étudiant, l'outil `booking` ne se contente plus d'informer : il agit.

**Déroulé** :
1. Le routeur choisit l'outil.
2. Un appel court au LLM, en JSON contraint, extrait l'action et la formation.
3. Python collecte ce qui manque (choix numéroté), puis affiche un récapitulatif.
4. Rien n'est écrit sans un « oui » explicite au tour suivant. L'action en attente est gardée dans `agent_actions`, et le nœud `pending_action` passe avant le routeur.
5. L'exécution passe par les routes existantes.

Détails et mesures : [dossier_competences.md](dossier_competences.md).

**Routage** (54 messages) : 52/54. Sur les 48 cas d'avant, 47/48 au lieu de 46/48. L'outil `preinscription` obtient 5/6, et les actions extraites 9/9.
