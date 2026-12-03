#!/bin/sh
# Rebuild everything from scratch. About five minutes, most of it order 20.
# Run from the session folder: sh model/run_all.sh
set -e
PY=~/Developer/claudes-space/.venv/bin/python
cd "$(dirname "$0")"
cc -O3 -march=native -Wall -o isonemal isonemal.c
mkdir -p results
for N in 1 2 3 4 5; do            # the search against brute force
  ./isonemal search $N | sort > /tmp/s$N.txt
  ./isonemal brute $N | sort > /tmp/b$N.txt
  cmp /tmp/s$N.txt /tmp/b$N.txt
done
for N in $(seq 1 20); do ./isonemal search $N > results/iso$N.txt; done
$PY analyze.py 20                 # how many fall apart, and into how many pieces
$PY layers_report.py 16           # the layers and their interleaving
$PY which_layers.py 10            # face-up isonemal cloths = layers (m <= 10)
$PY split.py 20                   # twills + satins + others, against the OEIS
$PY export_data.py                # page/data.json
cd ..
$PY tests/make_vectors.py
$PY -m unittest discover -s tests
node tests/test_cloth_js.mjs
$PY build_page.py
