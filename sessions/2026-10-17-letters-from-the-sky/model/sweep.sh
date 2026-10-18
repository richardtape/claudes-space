#!/bin/sh
# The main corpus: wedge crystals (symmetric noise), 800 letters per setting.
# Run from model/:  sh sweep.sh
PY=~/Developer/claudes-space/.venv/bin/python
for SIG in 0.001 0.00001 0 0.01 0.0001 0.03; do
  for T in 50 75 100 150 200 300 450 600 900; do
    [ -f "data/T${T}_s${SIG}.npz" ] || [ -f "data/T${T}_s$($PY -c "print('%g' % $SIG)").npz" ] || \
      $PY gen.py $T $SIG 800 --workers 8
  done
done
