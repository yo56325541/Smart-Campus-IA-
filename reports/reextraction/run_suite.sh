#!/usr/bin/env bash
# Série de mesures identique avant / après la reconstruction du corpus. Usage : bash run_suite.sh avant|apres
set -u
P=$1; R=reports/reextraction; cd /d/backend
run() { echo "=== $(date +%T) $*"; "$@"; }
run python -X utf8 -m pytest -q -x -p no:cacheprovider > $R/${P}_pytest.txt 2>&1; tail -3 $R/${P}_pytest.txt
run python -X utf8 scripts/rag_pipeline_benchmark.py --json $R/${P}_rag_pipeline.json > $R/${P}_rag_pipeline.txt 2>&1
for ds in dev nlu2 cible; do
  run python -X utf8 scripts/understanding_benchmark.py --system qwen --dataset $ds --json $R/${P}_understanding_$ds.json > $R/${P}_understanding_$ds.txt 2>&1
done
run python -X utf8 scripts/facts_benchmark.py --engine qwen --json $R/${P}_facts.json > $R/${P}_facts.txt 2>&1
run python -X utf8 scripts/corpus_coverage_benchmark.py --json $R/${P}_couverture.json > $R/${P}_couverture.txt 2>&1
run python -X utf8 C:/Users/HP/AppData/Local/Temp/claude/s/156851488433/scratchpad/live_heldout_apres.py $R/${P}_heldout39.json > $R/${P}_heldout39.txt 2>&1
echo "=== $(date +%T) fin"
