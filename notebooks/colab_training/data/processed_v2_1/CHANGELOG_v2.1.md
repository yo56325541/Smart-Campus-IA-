# Dataset v2.1 — journal des corrections

Généré par `build_dataset_v21.py`. Le dataset v2 (`processed_v2/`) et le v1 (`processed/`) sont inchangés.

## Ce qui change

- **479 exemples sur 2656** ont au moins une correction (champ `corrections_applied`).
- Seuls des **énoncés rédigés** changent : questions utilisateur, formules d'introduction des réponses d'orientation et des réponses hors sujet. Les extraits officiels (puces verbatim), les sources, les contacts et les réserves ne changent pas (vérifié par test).
- Mêmes groupes, mêmes splits et mêmes contextes que v2 : les deux versions sont comparables exemple par exemple.
- `review_status` reste `à_relire_natif` : **ces corrections ne remplacent pas une relecture par un locuteur tunisien.**

## Règles appliquées

| Règle | Code d'audit | Genre | Exemples | Justification | Exemple corrigé |
|---|---|---|---|---|---|
| C01-YDOUM | AZ-TODHOM | m | 12 | « todhom » n'existe pas ; « يدوم » (masculin : cycle, master). | `v2::master-science-finance-isb::multi::duree::arabizi` |
| C02-TDOUM | AZ-TODHOM | f | 0 | « todhom » n'existe pas ; « تدوم » (féminin : licence, formation). | `—` |
| C03-HEDHI | MX-HAD | — | 5 | « had » n'est pas tunisien. | `v2::offtopic::meteo::mixed::p0` |
| C04-HOU-AR | AR-GENRE-HIA | m | 70 | « هو » pour cycle / master / mastère. | `v2::cycle-preparatoire-iit::presentation::ar_tn::p0` |
| C05-HOUWA | AZ-GENRE-HIYA | m | 72 | « houwa » pour cycle / master / mastère. | `v2::cycle-preparatoire-iit::presentation::arabizi::p0` |
| C06-MTE3OU | GENRE-SUIVI | m | 6 | accord masculin | `v2::cycle-preparatoire-iit::multi::frais::arabizi` |
| C07-NODKHLOU | GENRE-SUIVI | m | 12 | accord masculin | `v2::cycle-preparatoire-iit::multi::prerequis::arabizi` |
| C08-BA3DOU | GENRE-SUIVI | m | 38 | accord masculin | `v2::ingenierie-genie-procedes-iit::multi::debouches::arabizi` |
| C09-FIH | GENRE-SUIVI | m | 44 | accord masculin | `v2::cycle-preparatoire-iit::presentation::arabizi::p4` |
| C10-AR-MASC | GENRE-SUIVI | m | 6 | accord masculin | `v2::cycle-preparatoire-iit::multi::frais::ar_tn` |
| C11-AR-MASC | GENRE-SUIVI | m | 12 | accord masculin | `v2::cycle-preparatoire-iit::multi::prerequis::ar_tn` |
| C12-AR-MASC | GENRE-SUIVI | m | 19 | accord masculin | `v2::ingenierie-genie-procedes-iit::multi::debouches::ar_tn` |
| C13-AR-MASC | GENRE-SUIVI | m | 16 | accord masculin | `v2::cycle-preparatoire-iit::presentation::ar_tn::p4` |
| C14-AR-MASC | GENRE-SUIVI | m | 26 | accord masculin | `v2::master-science-finance-isb::duree::ar_tn::p0` |
| C15-AR-KHEDMA | AR-LITTERAL | — | 28 | calque du français remplacé par une tournure orale | `v2::licence-seier-iit::debouches::ar_tn::p1` |
| C16-MX-KIFECH | MX-KIFECH-NOM | — | 4 | « kifech + nom » sans verbe | `v2::bourses-iit::bourses::mixed::p0` |
| C17-MX-REDONDANT | MX-REDONDANT | — | 1 | redondance FR/derja | `v2::clarif::comment-faire::mixed::p0` |
| C18-AR-FOYER | AR-FOYER | — | 2 | transcription inhabituelle | `v2::noinfo::logement::IIT::ar_tn::p0` |
| C19-PROGRAMME | Q-PROGRAMME | — | 145 | « programme » réservé à l'intention modules (y compris variante fautive) | `v2::cycle-preparatoire-iit::presentation::mixed::p0` |
| C20-T9OLLI | AZ-T9OLI | — | 36 | orthographe (l doublé) | `v2::cycle-preparatoire-iit::presentation::mixed::p2` |
| C21-3AM | AZ-SNA | — | 7 | « 3am » plus courant pour une durée d'études | `v2::master-science-finance-isb::duree::arabizi::p1` |
| C22-3AM-MX | AZ-SNA | — | 7 | « 3am » plus courant | `v2::master-science-finance-isb::duree::mixed::p1` |
| C23-ORIENT-AZ | AZ-REGISTRE | — | 12 | « yodhkor » = arabe standard | `v2::ori::informatique::ISB::arabizi::p0` |
| C24-ORIENT-AR | AR-REGISTRE | — | 6 | « تذكر » = arabe standard | `v2::ori::informatique::ISB::ar_tn::p0` |
| C25-OFFTOPIC-AZ | AZ-REGISTRE | — | 5 | « ikhtisas » = arabe standard | `v2::offtopic::meteo::arabizi::p0` |
| C26-OFFTOPIC-AR | AR-REGISTRE | — | 5 | registre littéraire | `v2::offtopic::meteo::ar_tn::p0` |

Genre : `m` = appliqué aux formations masculines uniquement (cycle, cycle ingénieur, master, mastère) ; `f` = féminines (licence, formation).

## Volontairement non corrigé (à trancher en relecture native)

- Registre : « القبول », « إجراءات القبول », « شروط القبول » dans les intitulés de sujets (10 exemples restants signalés AR-REGISTRE) : courant à l'écrit, à confirmer à l'oral.
- Réponses en derja ou Arabizi dont le corps reste en français (choix de conception : pas de traduction des extraits officiels).
- Les 1 700 formulations distinctes listées dans `audit/human_validation_required.csv`.
