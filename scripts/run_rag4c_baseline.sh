#!/bin/bash
# Run the earlier RAG4C pipeline (tag rag4c-baseline) on one benchmark input.
#
#   scripts/run_rag4c_baseline.sh <input_dir> <output_dir>
#
# Setup once: git worktree add ../RAG4C-baseline rag4c-baseline, and a
# config.yaml in the worktree (its config.example.yaml with the steps cleaning,
# vectorization, observable, synonym, ontology, normalization, consistency).
# The worktree's code is imported with this project's virtualenv; then convert
# the result with scripts/rag4c_to_report.py and score it with score_benchmark.py.
# RAG4C_BASELINE_CONFIG=<path> uses another config (e.g. configs/rag4c-baseline-kit-*.yaml).
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WT="${RAG4C_BASELINE:-$ROOT/../RAG4C-baseline}"
PY="$(cd "$ROOT" && poetry env info -p)/bin/python"
IN="$(cd "$1" && pwd)"; mkdir -p "$2"; OUT="$(cd "$2" && pwd)"
CFG="${RAG4C_BASELINE_CONFIG:-$WT/config.yaml}"; CFG="$(cd "$(dirname "$CFG")" && pwd)/$(basename "$CFG")"
cd "$WT"
PYTHONPATH="$WT/src" "$PY" -c 'import sys; from rag4c.rag4c_cli import main; main()' run -i "$IN" -o "$OUT" -c "$CFG"
