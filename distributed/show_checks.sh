#!/bin/bash
# Prints the real output of GNATprove (proofs) or pytest (tests).
#   bash distributed/show_checks.sh gnatprove
#   bash distributed/show_checks.sh pytest
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="$HOME/Downloads/alr-2/bin:$PATH"
case "$1" in
   gnatprove)
      echo "\$ gnatprove -P spark_security.gpr --level=2 --report=all"
      cd "$ROOT/spark" && alr -n exec -- gnatprove -P spark_security.gpr --level=2 --report=all 2>&1 | tail -22 ;;
   pytest)
      echo "\$ python -m pytest -v"
      cd "$ROOT" && .venv/bin/python -m pytest -v -p no:warnings 2>&1 | grep -E "PASSED|FAILED|passed|failed" | sed 's/ *\[ *[0-9]*%\]//' | tail -24 ;;
esac
