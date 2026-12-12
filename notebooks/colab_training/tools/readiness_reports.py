"""Génère les rapports de préparation à partir des fichiers réels (lecture seule sur les datasets).

    python notebooks/colab_training/tools/readiness_reports.py

Sorties dans notebooks/colab_training/reports/ :
FINAL_DATASET_AUDIT.md, QUESTION_COVERAGE_MATRIX.csv, LANGUAGE_QUALITY_REPORT.md, SA32_CHECK.csv,
dataset_preview_v2_1.html, COLAB_T4_COMPATIBILITY_REPORT.md, notebook_static_check.json.
Les rapports rédigés à la main (TRAINING_READINESS_REPORT.md, COLAB_EXECUTION_GUIDE.md) citent ces fichiers.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

PIPE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPE))

from smartcampus_ft.audit_v2 import (linguistic_summary, render_html, run_audit, stratified_samples,  # noqa: E402
                                     verdict, write_human_validation)
from smartcampus_ft.config import PipelineConfig  # noqa: E402
from smartcampus_ft.gpu import estimate_qlora_memory, max_seq_len_for_vram  # noqa: E402
from smartcampus_ft.notebook_check import check_all  # noqa: E402
from smartcampus_ft.readiness import (coverage_matrix, programme_doc_gaps, sa32_check,  # noqa: E402
                                      write_coverage_csv)
from smartcampus_ft.text_utils import LANGUAGE_LABELS, LANGUAGES  # noqa: E402

DATA = PIPE / "data" / "processed_v2_1"
SRC = PIPE / "data" / "processed" / "sources"
OUT = PIPE / "reports"


def table(rows, header):
    return "\n".join(["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] +
                     ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def main(argv=None):
    import argparse

    global DATA
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", default="processed_v2_2", help="processed_v2_1 ou processed_v2_2")
    args = ap.parse_args(argv)
    DATA = PIPE / "data" / args.data
    label = "v2.2" if args.data.endswith("v2_2") else ("v2.1" if args.data.endswith("v2_1") else "v2")
    OUT.mkdir(exist_ok=True)
    corpus = json.loads((SRC / "corpus_rag_iit_isb.json").read_text(encoding="utf-8"))
    sa32_src = json.loads((SRC / "eval_questions_sa32.json").read_text(encoding="utf-8"))["questions"]
    stats = json.loads((DATA / "dataset_stats.json").read_text(encoding="utf-8"))
    audit = run_audit(DATA, corpus, [q["id"] for q in sa32_src])
    splits = audit["splits"]
    allx = [e for s in ("train", "validation", "test") for e in splits[s]]

    # --- Couverture -----------------------------------------------------------------------------
    cov = coverage_matrix(splits, corpus)
    write_coverage_csv(cov, OUT / "QUESTION_COVERAGE_MATRIX.csv")
    gaps = programme_doc_gaps(corpus)

    # --- SA-32 ----------------------------------------------------------------------------------
    sa = sa32_check(DATA / "evaluation.jsonl", splits, sa32_src)
    with (OUT / "SA32_CHECK.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(sa["rows"][0].keys()))
        w.writeheader()
        w.writerows(sa["rows"])

    # --- Notebooks ------------------------------------------------------------------------------
    nb = check_all(PIPE)
    (OUT / "notebook_static_check.json").write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")

    # --- FINAL_DATASET_AUDIT.md -----------------------------------------------------------------
    status, reasons = verdict(audit, n_human=0)
    lk = audit["leakage"]
    n = audit["total"]
    tasks = Counter(e["task"] for e in allx)
    turns = Counter(e["n_user_turns"] for e in allx)
    refs_total = sum(len(e["source_refs"]) for e in allx)
    weak = [r for r in cov if r["etat"] in ("ABSENT", "INSUFFISANT")]
    high_risk = [r for r in cov if r["risque_invention"].startswith("ÉLEVÉ")]
    L = [f"# Audit final du dataset {label} — SmartCampus AI", "",
         f"Chiffres calculés par `tools/readiness_reports.py` depuis `data/{args.data}/`. Aucune donnée n'a été modifiée. "
         f"Les {len(corpus)} documents du corpus sont tous `non_verifie` : aucune réponse n'est une information officielle vérifiée.", "",
         "## Verdict dataset", "",
         f"- **Technique : {status.split(' — ')[0]}** (structure, sources, fuites, doublons).",
         f"- **Couverture : {len(weak)} catégories absentes ou insuffisantes**, **{len(high_risk)} catégories à risque élevé d'invention** (§3).",
         "- **Linguistique : aucune relecture par un locuteur natif** (voir LANGUAGE_QUALITY_REPORT.md).",
         ("- ⇒ Utilisable pour un **smoke test technique** sur Colab ; **pas prêt pour l'entraînement complet** "
          "(catégories à risque élevé d'invention)." if high_risk or audit["severity_counts"].get("haute") else
          "- ⇒ Aucune catégorie à risque élevé, aucun problème grave : **prêt pour le smoke test** ; l'entraînement complet "
          "reste conditionné au smoke test réussi et, pour la qualité derja / Arabizi, à la relecture native "
          "(fortement recommandée, non bloquante techniquement)."), "",
         "## 1. Fichiers et volumes", "",
         table([[s, len(splits[s]), f"{len(splits[s]) / n:.1%}", stats["groups_by_split"][s]] for s in splits] +
               [["total", n, "100 %", sum(stats["groups_by_split"].values())]], ["Split", "Exemples", "Part", "Groupes"]), "",
         f"`dataset_full.jsonl` : {n} lignes (= somme des splits). `evaluation.jsonl` : {sa['count']} questions SA-32.", "",
         table([[LANGUAGE_LABELS[l]] + [audit["lang_split"][s].get(l, 0) for s in splits] +
                [sum(audit["lang_split"][s].get(l, 0) for s in splits)] for l in LANGUAGES],
               ["Langue", "train", "validation", "test", "total"]), "",
         "## 2. Contrôles", "",
         table([
             ["Identifiants uniques", "oui" if audit["unique_ids"] else "NON"],
             ["Doublons exacts", audit["exact_duplicates"]],
             ["Paires très similaires entre splits (Jaccard ≥ 0,9)", len(audit["near_duplicates_cross_split"])],
             ["Réponses distinctes / réutilisation max.", f"{audit['unique_answers']} / ×{audit['answer_reuse_max']}"],
             ["Groupes partagés entre splits", len(lk["groupes_partages"])],
             ["Conversations identiques entre splits", lk["conversations_identiques"]],
             ["Documents d'éval. présents dans un contexte train", len(lk["docs_eval_dans_contexte_train"])],
             ["SA-32 dans l'entraînement", len(lk["sa32_dans_train"])],
             ["source_refs vérifiées (doc, URL, statut)", f"{refs_total} références, {audit['issue_codes'].get('SOURCE', 0)} invalide(s)"],
             ["Nombres absents du prompt", audit["issue_codes"].get("NOMBRE", 0)],
             ["Réponses se disant « vérifiées »", audit["issue_codes"].get("VERIFIE", 0)],
             ["Problèmes graves / moyens / mineurs", f"{audit['severity_counts'].get('haute', 0)} / "
                                                     f"{audit['severity_counts'].get('moyenne', 0)} / {audit['severity_counts'].get('basse', 0)}"],
             ["Conversations multi-tours (2 / 3 tours)", f"{turns.get(2, 0)} / {turns.get(3, 0)}"],
             ["Variantes avec fautes d'orthographe", stats["typo_variants"]],
             ["Comparaisons / orientation / clarification / info absente / hors sujet",
              f"{tasks['comparison']} / {tasks['orientation']} / {tasks['clarification']} / {tasks['no_info']} / {tasks['off_topic']}"],
             ["Tokens (p50 / p95 / max, ≤ 1 024)", f"{stats['tokens']['p50']} / {stats['tokens']['p95']} / {stats['tokens']['max']}, "
                                                   f"{stats['tokens']['share_le_1024']:.1%}"],
         ], ["Contrôle", "Résultat"]), "",
         "## 3. Matrice de couverture des questions", "",
         "Détail complet (langues, splits, documents, risques) : `QUESTION_COVERAGE_MATRIX.csv`.", "",
         table([[r["categorie"], r["exemples"], f"{r['lang_fr']}/{r['lang_ar_tn']}/{r['lang_arabizi']}/{r['lang_mixed']}",
                 f"{r['train']}/{r['validation']}/{r['test']}", r["etat"], r["actions"]] for r in cov],
               ["Catégorie", "Exemples", "fr/ar_tn/arabizi/mixed", "train/val/test", "État", "Actions nécessaires"]), "",
         "Règle d'état : 0 = ABSENT ; < 40 exemples ou une langue manquante = INSUFFISANT ; < 150 ou absent du test = "
         "ACCEPTABLE ; sinon SUFFISANT. Les variantes orthographiques sont une dimension transversale (déjà comptées dans "
         "leur catégorie).", "",
         "### Risques d'invention", ""]
    L += [f"- **{r['categorie']}** — {r['risque_invention']}" for r in cov if r["risque_invention"]]
    L += ["", "### Informations absentes du corpus (fiches de formation)", "",
          table([[k, len(v), ", ".join(v[:6]) + (" …" if len(v) > 6 else "")] for k, v in sorted(gaps.items())],
                ["Intention", "Fiches sans l'information", "Exemples"]), "",
          (f"Ces cas sont couverts par {tasks['absence_in_doc']} exemples de refus ciblé « cette fiche ne précise pas X » "
           "(absence vérifiée dans tout le corpus) et par des réponses inter-documents : voir `CHANGELOG_v2.2.md`."
           if tasks.get("absence_in_doc") else
           "Pour ces cas, le dataset ne contient **aucun** exemple ciblé « cette fiche ne précise pas X » : c'est la "
           "principale correction à apporter (v2.2) avant l'entraînement complet, sans créer d'information universitaire."), "",
          "## 4. Questions SA-32 (jeu indépendant)", "",
          f"- {sa['count']} questions, ordre et identifiants identiques à la source : {'oui' if sa['ids_match_source'] else 'NON'}.",
          f"- Présentes dans l'entraînement (exactes) : {'OUI' if sa['any_in_train'] else 'aucune'} ; similarité maximale avec une "
          f"question d'entraînement : {sa['max_similarity']} (Jaccard trigrammes).",
          f"- Répondabilité estimée : {sa['answerability']}.",
          "- Paraphrases probables présentes en entraînement (similarité ≥ 0,6) : "
          + (", ".join(f"**{r['id']}** ↔ « {r['question_train_la_plus_proche']} » ({r['similarite_max_train']})"
                       for r in sa["rows"] if r["similarite_max_train"] >= 0.6) or "aucune")
          + (" — le score de ces questions sera optimiste." if any(r["similarite_max_train"] >= 0.6 for r in sa["rows"])
             else "."), "",
          table([[r["id"], r["repondabilite"], r["similarite_max_train"], r["note_relecture"] or "—"] for r in sa["rows"]],
                ["Question", "Répondabilité", "Similarité max. train", "Note de relecture"]), "",
          "Les classements de `evaluation.jsonl` ne sont pas modifiés. Les notes signalent 3 cas où un autre comportement "
          "serait aussi légitime ; en lire les résultats avec prudence plutôt que de changer l'attendu.", ""]
    (OUT / "FINAL_DATASET_AUDIT.md").write_text("\n".join(L), encoding="utf-8")

    # --- LANGUAGE_QUALITY_REPORT.md --------------------------------------------------------------
    n_human = write_human_validation(audit, OUT / f"human_validation_required_{args.data.replace('processed_', '')}.csv")
    hv = list(csv.DictReader((OUT / f"human_validation_required_{args.data.replace('processed_', '')}.csv").open(encoding="utf-8-sig")))
    prio = Counter((r["langue"], r["priorité"]) for r in hv)
    ling = linguistic_summary(audit)
    corr = json.loads((DATA / "dataset_stats.json").read_text(encoding="utf-8"))["corrections"]
    det = stats["language_detector_agreement"]
    LQ = [f"# Rapport de qualité linguistique — dataset {label}", "",
          "**Aucune validation par un locuteur natif n'a été réalisée.** Les contrôles ci-dessous sont automatiques "
          "(règles écrites par l'auteur du pipeline) et ne remplacent pas une relecture humaine.", "",
          f"## 1. Ce qui a déjà été corrigé (v2 → {label})", "",
          f"{corr['examples_corrected']} exemples corrigés par {len(corr['by_rule'])} règles (détail : "
          f"`data/{args.data}/corrections.csv`) : « todhom » inexistant, « had » non tunisien, accords de genre "
          "(cycle / master masculins), calques (« وين توصّل في الخدمة »), registre littéraire des formules rédigées, "
          "question « programme » associée à une présentation"
          + (", contractions françaises (« de le » → « du », « à le » → « au »)." if label == "v2.2" else "."), "",
          "## 2. Signalements restants", ""]
    LQ += [table([[r["code"], r["severity"], r["category"], r["count"], r["example"]] for r in ling],
                 ["Règle", "Gravité", "Catégorie", "Exemples", "Repéré"])] if ling else ["Aucune règle déclenchée."]
    LQ += ["", f"- Réponses sans marqueur de l'intention demandée (réponse hors sujet) : {audit['issue_codes'].get('INTENT', 0)}.",
           f"- Accord du détecteur de langue heuristique avec l'étiquette : {det:.1%} (désaccords = tournures très "
           "mélangées ou noms de formation en français ; ce n'est pas une mesure de qualité).",
           f"- Extraits officiels très courts (< 35 caractères) : {audit['issue_codes'].get('COURT', 0)} (verbatim, conservés).", "",
           "## 3. Points de conception à valider humainement", "",
           "- Les réponses aux questions en derja / Arabizi / mixte ont une **introduction en derja** et un **corps en "
           "français** (extraits officiels non traduits). Le modèle apprendra donc à répondre surtout en français.",
           "- Les questions sont des **gabarits rédigés** : aucune vraie question d'étudiant n'est encore présente "
           "(`user_provided` = 0). Ajouter des questions réelles anonymisées est la meilleure amélioration possible.",
           "- Code-switching : les noms de formation restent en français dans les phrases en graphie arabe (naturel), "
           "mais l'article (« la licence », « le cycle ») est parfois absent.", "",
           "## 4. Exemples à faire relire", "",
           f"`reports/human_validation_required_{args.data.replace('processed_', '')}.csv` : **{n_human} formulations distinctes** (une ligne chacune, "
           "colonnes de verdict à remplir), triées par priorité.", "",
           table([[LANGUAGE_LABELS[l]] + [prio.get((l, p), 0) for p in ("1", "2", "3", "4")] for l in ("ar_tn", "arabizi", "mixed")],
                 ["Langue", "Priorité 1", "Priorité 2", "Priorité 3", "Priorité 4 (aucune règle)"]), "",
           "Méthode conseillée : relire d'abord les priorités 1–2, puis les 40 formulations les plus fréquentes par langue "
           "(colonne `nb_exemples`) qui pèsent le plus sur l'entraînement :", ""]
    for lang in ("ar_tn", "arabizi", "mixed"):
        top = sorted((r for r in hv if r["langue"] == lang), key=lambda r: -int(r["nb_exemples"]))[:8]
        LQ.append(f"**{LANGUAGE_LABELS[lang]}** — 8 plus fréquentes :")
        LQ += [f"- `{r['formulation']}` (×{r['nb_exemples']})" for r in top]
        LQ.append("")
    (OUT / "LANGUAGE_QUALITY_REPORT.md").write_text("\n".join(LQ), encoding="utf-8")

    # --- Aperçu HTML -----------------------------------------------------------------------------
    samples = stratified_samples(splits, 30)
    html = render_html(audit, samples, ling, n_human).replace("Audit du dataset v2", f"Aperçu du dataset {label}") \
        .replace("<title>Audit dataset v2</title>", f"<title>Dataset {label}</title>")
    (OUT / f"dataset_preview_{args.data.replace('processed_', '')}.html").write_text(html, encoding="utf-8")

    # --- COLAB_T4_COMPATIBILITY_REPORT.md --------------------------------------------------------
    snap_path = OUT / "qwen3_8b_hub_snapshot.json"
    snap = json.loads(snap_path.read_text(encoding="utf-8")) if snap_path.exists() else None
    cfgd = PipelineConfig()
    C = ["# Compatibilité Qwen3-8B / QLoRA / Colab T4 16 Go", ""]
    if snap:
        c = snap["config"]
        mcfg = {k: c[k] for k in ("hidden_size", "num_hidden_layers", "num_attention_heads", "num_key_value_heads",
                                  "head_dim", "intermediate_size", "vocab_size", "tie_word_embeddings")}
        est = {s: estimate_qlora_memory(mcfg, s, cfgd.lora_r) for s in (512, 1024, 2048)}
        C += [f"Vérifié sur le Hub le {snap['checked_at']} (métadonnées uniquement : `reports/qwen3_8b_hub_snapshot.json`).", "",
              table([["Dépôt", f"`{snap['repo']}` révision `{snap['sha'][:12]}`"],
                     ["Accès", f"public, gated={snap['gated']}"],
                     ["Licence", snap["license"]],
                     ["Architecture", f"{c['architectures'][0]} ({c['model_type']}), {c['num_hidden_layers']} couches, "
                                      f"{c['num_attention_heads']} têtes / {c['num_key_value_heads']} KV (GQA), vocab {c['vocab_size']}"],
                     ["Poids", f"{snap['weights_total_gb']} Go en {c['torch_dtype']} (5 shards safetensors)"],
                     ["Version minimale de transformers", c["transformers_version"]],
                     ["Tokenizer", f"{snap['tokenizer']['tokenizer_class']}, eos {snap['tokenizer']['eos_token']}, pad {snap['tokenizer']['pad_token']}"],
                     ["Chat template", f"présent, `enable_thinking` géré : {snap['chat_template']['supports_enable_thinking']}"],
                     ["Embeddings liés", c["tie_word_embeddings"]]], ["Point", "Constat"]), ""]
        C += ["## Estimation mémoire (calcul, pas mesure)", "",
              table([[s, e["weights_4bit"], e["embeddings_fp16"], e["lora_params_grads_optim"], e["logits_and_grad"], e["total"]]
                     for s, e in est.items()], ["Séquence", "Poids 4-bit", "Embeddings fp16", "LoRA+optim", "Logits", "Total estimé (Go)"]),
              "", f"Paramètres LoRA entraînables (r={cfgd.lora_r}, 7 projections) : {est[1024]['lora_params_millions']} M. "
              f"Longueur maximale estimée pour 14,5 Go libres : {max_seq_len_for_vram(mcfg, 14.5)} ; plafond retenu : 1 024.", ""]
    C += ["## Compatibilité logicielle", "",
          table([["Transformers", "Qwen3ForCausalLM depuis 4.51 ; code compatible 4.56+ et 5.x (argument `dtype`, `eval_strategy`) ; "
                                  "testé localement avec 5.20.1 (petit modèle, CPU)"],
                 ["PEFT", "LoRA sur q/k/v/o/gate/up/down_proj, `prepare_model_for_kbit_training` ; testé avec 0.21.2"],
                 ["BitsAndBytes", "NF4 + double quantification + compute FP16, `paged_adamw_8bit` : nécessite CUDA → "
                                  "**non testable sur le PC**, vérifié par le notebook 01 (vraie couche 4-bit) puis 03"],
                 ["TRL", "installé mais non utilisé : `transformers.Trainer` + masquage explicite (indépendant des changements d'API TRL)"],
                 ["QLoRA", "oui : base 4-bit gelée, adaptateur LoRA fp32 entraînable (`ADAPTER_STRATEGY = \"fresh\"`)"]],
                ["Composant", "État"]), "",
          "## Contraintes T4", "",
          "- Compute capability 7.5 : **pas de BF16** ; le modèle a été entraîné en BF16 → risque de débordement FP16. "
          "Le notebook 03 et le notebook 04 font un forward réel sur des exemples du dataset et **s'arrêtent** si la loss "
          "n'est pas finie (jamais de FP16 forcé). Pendant l'entraînement, un garde-fou NaN arrête le run.",
          "- Alternative si l'échec FP16 se confirme : `Qwen/Qwen3-4B` (même famille, Apache-2.0) ou un GPU BF16 "
          "(L4/A100) — **à choisir manuellement**, jamais appliqué automatiquement.",
          "- Mémoire : contrôle de la VRAM **libre** avant chaque chargement (notebooks 03 et 04).",
          "- Durée : inconnue tant que le smoke test n'a pas mesuré les secondes par étape.", "",
          "**Ce document ne prouve pas que le 8B s'entraîne sur T4** : seuls les notebooks 03 et 04 (smoke test) exécutés "
          "sur Colab peuvent l'établir.", ""]
    (OUT / "COLAB_T4_COMPATIBILITY_REPORT.md").write_text("\n".join(C), encoding="utf-8")

    print("Rapports écrits dans", OUT)
    for r in cov:
        print(f"{r['categorie']:42s} {r['exemples']:5d}  {r['etat']:12s} {r['langues_disponibles']}")
    print("SA-32 :", {k: sa[k] for k in ("count", "ids_match_source", "any_in_train", "max_similarity", "answerability")})
    print("Notebooks :", {x["notebook"]: len(x["problems"]) for x in nb})
    print("Formulations à relire :", n_human)


if __name__ == "__main__":
    main()
