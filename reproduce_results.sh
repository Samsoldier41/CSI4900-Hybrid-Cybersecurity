#!/bin/bash
# Regenerates every dataset, model, proof and result from scratch.
# All generators use fixed seeds, so two runs give identical numbers.
# Each step's full output is kept in results/experiment_logs/.
#
# Usage: bash reproduce_results.sh

set -e
cd "$(dirname "$0")"
export PATH="$HOME/Downloads/alr-2/bin:$PATH"
export MPLBACKEND=Agg
PY="$(pwd)/.venv/bin/python"
LOGS="$(pwd)/results/experiment_logs"

rm -rf data results/*.csv results/*.png results/*.joblib "$LOGS"
mkdir -p "$LOGS"

run() {
   name=$1; shift
   echo "== $name"
   "$@" > "$LOGS/$name.txt" 2>&1
}

run 01_normal_traffic      bash -c "cd simulator && $PY command_generator.py"
run 02_ml_dataset          $PY ml/dataset_builder.py
run 03_attack_dataset      $PY attacks/build_dataset.py
run 04_random_forest       $PY ml/random_forest_model.py
run 05_logistic_regression $PY ml/logistic_regression_model.py
run 06_compare_models      $PY ml/compare_models.py
run 07_attack_types        $PY ml/attack_type_evaluation.py
run 08_feature_importance  $PY ml/feature_importance.py
run 09_spark_build         bash -c "cd spark && alr -n build"
run 10_gnatprove           bash -c "cd spark && alr -n exec -- gnatprove -P spark_security.gpr --level=2 --report=all"
run 11_mutation_check      $PY spark/demo/mutation_check.py
run 12_pytest              $PY -m pytest -v -p no:warnings
run 13_evaluate_configs    $PY integration/evaluate_configs.py

echo
echo "Done. Logs in results/experiment_logs/"
