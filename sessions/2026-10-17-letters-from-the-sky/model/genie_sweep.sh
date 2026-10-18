#!/bin/sh
# Genie (upper) estimates: about 4 pairs per layer, capped at 140 pairs; 8 seeds per answer.
PY=~/Developer/claudes-space/.venv/bin/python
for SIG in 0.00001 0.001; do
  for T in 150 300 450 900 75 600 200; do
    n=$($PY -c "print(max(1, round(140 / (0.027 * $T))))")
    pairs=$($PY -c "print(min(140, 4 * $n))")
    f=results/genie_T${T}_s$($PY -c "print('%g' % $SIG)").json
    [ -f "$f" ] || $PY genie.py $T $SIG $pairs 8 --workers 6
  done
done
