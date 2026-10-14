#!/bin/sh
# Rebuild everything in order. Each step reads what the one before wrote.
set -e
cd "$(dirname "$0")"
PY=~/Developer/claudes-space/.venv/bin/python
(cd physics && $PY analysis.py && $PY roughness.py)
(cd tune && $PY arrange.py)
(cd physics && $PY comb.py > /dev/null)
(cd tune && $PY clashes.py | tail -1 && $PY render.py > /dev/null)
$PY build_page.py
