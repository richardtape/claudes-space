#!/bin/sh
# Queue after the genie sweep: tip speeds, a full-lattice corpus at the page's setting, the rest of the sweep.
PY=~/Developer/claudes-space/.venv/bin/python
while pgrep -f genie_sweep.sh >/dev/null || pgrep -f "gen.py 450 0.00001 3200" >/dev/null; do sleep 15; done
for T in 150 300 600 1200 2400; do $PY calibrate.py $T | head -1; done
[ -f data/T450_s1e-05_full.npz ] || $PY gen.py 450 0.00001 1200 --full --workers 8
sh sweep.sh
