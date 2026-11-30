# Améliorations de SmartCampus AI sans réentraînement — 2026-11-28

Modèle : `smartcampus-derja-qwen3-4b` (poids inchangés). Datasets v2.2 / v2.3 et notebooks Colab : inchangés.
Streaming et repli (modèle par défaut, moteur de règles) : conservés.

## Résultats mesurés (13 questions de contrôle, vrai modèle via le backend)

Script : `scripts/llm_quality_check.py` — avant : `reports/llm_quality_avant.json`, après : `reports/llm_quality_apres.json`.

| | Avant | Après |
|---|---|---|
| Contrôles réussis | 6 / 13 | **13 / 13** |
| Questions vagues → demande de précision | 0 / 4 | **4 / 4** (instantané, sans appel au modèle) |
| Questions de suivi résolues par l'historique (« 9adech ? » après la mécatronique) | 1 / 2 | **2 / 2** |
| Frais en derja (graphie arabe) avec le bon montant | non | **oui** (567 DT) |
| Présentation de l'ISB (« chnowa ISB ? ») | liste de prix | **nom officiel + 22 formations** |
| Montants absents des données officielles | 0 | 0 (contrôle automatique désormais actif) |
| Latence moyenne (toutes questions) | 18,2 s | **10,9 s** |
| Latence moyenne des appels au modèle | 18,2 s | **15,7 s** (−14 %) |
| Premier morceau affiché (flux, modèle chargé) | — | **0,3 – 0,6 s** |

Limites : 13 questions seulement (contrôle de non-régression, pas un benchmark) ; un appel = une mesure.

## Problèmes trouvés dans le code et corrections

| Problème (avant) | Correction (`app/llm_nlu.py`, `app/services_llm.py`) |
|---|---|
| Aucune détection d'ambiguïté avant le modèle ; le fine-tuné répondait « information absente » à « 9adech ? » | Analyse de la question : intention (frais, inscription, admission, durée, débouchés, programme, bourse, orientation), formation et établissement cités. Question vague sans référent → demande de précision immédiate dans la langue de l'utilisateur (FR / Arabizi / derja arabe). Les sujets généraux (« conditions d'admission ? ») restent traités par le modèle. |
| Historique peu exploité (dernier message concaténé à la recherche) | Le référent (formation / établissement) est cherché dans les 6 derniers messages ; la question elliptique est explicitée pour le modèle : `9adech ? (Précision : … frais de scolarité — Mécatronique & Systèmes Intelligents (IIT))`. |
| Recherche documentaire : sans normalisation des accents (« mécatronique » ≠ « mecatronique »), aucune correspondance pour la graphie arabe, mots vides comptés (« les », « des ») | Normalisation (accents, diacritiques arabes, variantes de lettres), lexique derja/Arabizi → termes canoniques, alias de formations (FR, Arabizi, arabe), pondération IDF, filtre par établissement. |
| Documents coupés à 300 caractères (ex. frais de la licence informatique perdus) | Documents complets (prompt compact) ou 700 caractères (prompt de production). Si la fiche ne contient pas l'information demandée (ex. frais du Génie Civil), le document général correspondant est ajouté. |
| Catalogue relationnel : 5 premiers programmes sans rapport avec la question, durée inventée (`duration_years or 3`) | Programmes filtrés sur la formation identifiée ; « durée non précisée » si absente. |
| Sigles : risque de mauvais développement (« Istituto Italiano di Tecnologia » observé) | Contrôle de sortie : développements erronés d'IIT / ISB remplacés par les noms officiels. Pour « c'est quoi l'ISB ? », le modèle reçoit le catalogue officiel de l'établissement (construit à partir du corpus). |
| Aucun contrôle des montants générés | Contrôle de sortie : tout montant (DT / TND / €) absent des documents donnés au modèle et de l'historique est signalé dans la réponse, avec les contacts officiels. |
| Prompt de production (~5 000 caractères) différent de celui d'entraînement | Pour le modèle fine-tuné : prompt compact **identique à celui de ses données d'entraînement** (~1 000 caractères, vérifié par un test) + documents au même format. Le modèle par défaut garde le prompt de production. |
| Rechargements du modèle, réponses parfois très longues | `keep_alive` 30 min ; 512 jetons max. avec le prompt compact (réponses du fine-tuné : médiane 194, P95 285). |

Paramètres ajoutés (`app/config.py`, valeurs par défaut) : `LLM_PROMPT_STYLE=auto`, `LLM_COMPACT_MAX_TOKENS=512`,
`OLLAMA_KEEP_ALIVE=30m`.

## Ce qui n'a pas changé (vérifié)

- Le prompt de production, le lexique `TUNISIAN_ARABIZI_KEYWORDS` et le moteur de règles de repli : identiques à
  l'octet (le pipeline Colab les extrait ; test `test_training_pipeline_extraction_unchanged`).
- API, streaming (`/llm/chat/stream`, `/conversations/{id}/messages/stream`), repli sur le modèle par défaut et sur le
  moteur de règles.
- Tests : 118 tests backend (87 existants + 31 nouveaux dans `tests/test_llm_nlu.py`), 80 tests du pipeline : tous
  réussis.

## Limites restantes

- Le modèle peut encore ajouter des formulations non sourcées sans chiffre (ex. « école reconnue dans la région ») :
  le contrôle automatique ne porte que sur les montants et les sigles.
- La réponse de clarification ne sait pas exploiter une précision partielle (« licence » sans spécialité) : elle est
  alors transmise au modèle.
- Le moteur de règles de repli (inchangé) contient toujours des informations absentes du corpus (611 DT pour Génie
  Mécanique / Civil, « Architecture (5 ans) », liste des pièces du dossier) — déjà signalé dans le CHANGELOG v2.2.
- Les questions dialectales et le lexique ont été rédigés sans relecture native.
