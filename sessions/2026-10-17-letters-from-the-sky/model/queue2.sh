#!/bin/sh
# After the full-lattice corpus: compare arms, then a noise sweep at the page's setting only.
PY=~/Developer/claudes-space/.venv/bin/python
while [ ! -f data/T450_s1e-05_full.npz ]; do sleep 10; done
sleep 5
pkill -f "sh finish.sh"; pkill -f "sh sweep.sh"; sleep 1; pkill -f "gen.py .* 800 --workers 8"
$PY arms.py T450_s1e-05
for SIG in 0.0001 0.003 0.01 0.03; do
  f=data/T450_s$($PY -c "print('%g' % $SIG)").npz
  [ -f "$f" ] || $PY gen.py 450 $SIG 800 --workers 8
  $PY reader.py "$f" --x-only | cut -c1-160
done
