# Rapport de qualité linguistique — dataset v2.2

**Aucune validation par un locuteur natif n'a été réalisée.** Les contrôles ci-dessous sont automatiques (règles écrites par l'auteur du pipeline) et ne remplacent pas une relecture humaine.

## 1. Ce qui a déjà été corrigé (v2 → v2.2)

575 exemples corrigés par 27 règles (détail : `data/processed_v2_2/corrections.csv`) : « todhom » inexistant, « had » non tunisien, accords de genre (cycle / master masculins), calques (« وين توصّل في الخدمة »), registre littéraire des formules rédigées, question « programme » associée à une présentation, contractions françaises (« de le » → « du », « à le » → « au »).

## 2. Signalements restants

| Règle | Gravité | Catégorie | Exemples | Repéré |
|---|---|---|---|---|
| AR-REGISTRE | moyenne | registre littéraire (arabe standard) | 10 | القبول |

- Réponses sans marqueur de l'intention demandée (réponse hors sujet) : 0.
- Accord du détecteur de langue heuristique avec l'étiquette : 71.5% (désaccords = tournures très mélangées ou noms de formation en français ; ce n'est pas une mesure de qualité).
- Extraits officiels très courts (< 35 caractères) : 25 (verbatim, conservés).

## 3. Points de conception à valider humainement

- Les réponses aux questions en derja / Arabizi / mixte ont une **introduction en derja** et un **corps en français** (extraits officiels non traduits). Le modèle apprendra donc à répondre surtout en français.
- Les questions sont des **gabarits rédigés** : aucune vraie question d'étudiant n'est encore présente (`user_provided` = 0). Ajouter des questions réelles anonymisées est la meilleure amélioration possible.
- Code-switching : les noms de formation restent en français dans les phrases en graphie arabe (naturel), mais l'article (« la licence », « le cycle ») est parfois absent.

## 4. Exemples à faire relire

`reports/human_validation_required_v2_2.csv` : **1994 formulations distinctes** (une ligne chacune, colonnes de verdict à remplir), triées par priorité.

| Langue | Priorité 1 | Priorité 2 | Priorité 3 | Priorité 4 (aucune règle) |
|---|---|---|---|---|
| Arabe tunisien (graphie arabe) | 0 | 10 | 0 | 655 |
| Arabizi (derja en lettres latines) | 0 | 0 | 0 | 662 |
| Mélange français / tunisien | 0 | 0 | 0 | 667 |

Méthode conseillée : relire d'abord les priorités 1–2, puis les 40 formulations les plus fréquentes par langue (colonne `nb_exemples`) qui pèsent le plus sur l'entraînement :

**Arabe tunisien (graphie arabe)** — 8 plus fréquentes :
- `و بعدها وين نجّم نخدم؟` (×20)
- `و بعدو وين نجّم نخدم؟` (×19)
- `و شنوّة الشروط باش ندخلو؟` (×12)
- `و قدّاش من عام يدوم؟` (×12)
- `و شنوّة الشروط باش ندخلها؟` (×11)
- `و قدّاش الفلوس متاعو؟` (×6)
- `شنوّة هو Master of Business Administration (MBA) في ISB؟` (×5)
- `شنوّة هو Mastère Professionnel en Comptabilité في ISB؟` (×5)

**Arabizi (derja en lettres latines)** — 8 plus fréquentes :
- `w ba3dha win nejjem nekhdem ?` (×20)
- `w ba3dou win nejjem nekhdem ?` (×19)
- `w 9adech men 3am ydoum ?` (×12)
- `w chnouma el chourout bech nodkhlou ?` (×12)
- `w chnouma el chourout bech nodkholha ?` (×11)
- `w 9adech el flous mte3ou ?` (×6)
- `chnowa hiya licence Mécatronique & Systèmes Intelligents fel IIT ?` (×5)
- `chnowa hiya licence Systèmes Électriques Intelligents & Énergies Renouvelables (SEIER) fel IIT ?` (×5)

**Mélange français / tunisien** — 8 plus fréquentes :
- `w les prérequis chnouma ?` (×23)
- `w les débouchés ba3dha ?` (×20)
- `w les débouchés ba3dou ?` (×19)
- `w la durée 9adech ?` (×12)
- `w les frais 9adech ?` (×11)
- `Salut, n7eb nefhem chnowa Master of Business Administration (MBA)` (×5)
- `Salut, n7eb nefhem chnowa Mastère Professionnel en Comptabilité` (×5)
- `Salut, n7eb nefhem chnowa cycle ingénieur Génie Industriel` (×5)
