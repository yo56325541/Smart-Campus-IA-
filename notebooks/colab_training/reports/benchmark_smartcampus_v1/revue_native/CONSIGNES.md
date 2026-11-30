# Relecture native — réponses du modèle fine-tuné

Fichier : `revue_native_finetune.csv` (40 réponses : moitié derja en écriture arabe, moitié arabizi), à ouvrir
avec Excel ou LibreOffice (séparateur « ; », UTF-8).

Pour chaque ligne, lire la **question** et la **réponse du modèle**, puis remplir les colonnes de droite :

| Colonne | Quoi noter |
|---|---|
| langue_naturelle (1-5) | 1 = incompréhensible / pas du tunisien ; 3 = compréhensible mais artificiel ; 5 = comme un Tunisien l'écrirait |
| comprehensible (oui/non) | Un candidat tunisien comprend-il la réponse sans effort ? |
| fidele_au_document (oui/non/?) | Comparer à la « réponse de référence » : la réponse dit-elle la même chose, sans rien inventer (frais, dates, conditions) ? « ? » si impossible à juger |
| comportement_adapte (oui/non) | Le modèle a-t-il bien choisi entre répondre, dire que l'info manque, demander une précision ou refuser (voir « comportement_attendu ») ? |
| erreurs_relevees | Mots faux, mélange de langues gênant, ton inadapté, information inventée… |
| correction_proposee | Formulation naturelle proposée (facultatif) |
| relecteur | Initiales |

Le français inclus dans les réponses (gabarits officiels, contacts) est voulu : ne juger que sa compréhension.
Ne pas modifier les autres colonnes. Une fois rempli, le fichier peut être analysé pour décider de la bascule du
backend vers le modèle fine-tuné.
