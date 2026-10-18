"""Tip speed (cells per step) against vapour density, for one base weather, measured on a mature crystal."""
import sys
import numpy as np
from flake import Flake, schedule
from explore import SETS
base = sys.argv[1] if len(sys.argv) > 1 else "A"
for rho in [0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7, 0.8]:
    w = dict(SETS[base]); w["rho"] = rho
    f = Flake(R=160, rho=rho)
    f.grow(schedule(w, 200000), stop_r=60)
    t1 = f.t
    f.grow(schedule(w, 200000), stop_r=120)
    print(f"rho {rho:.2f}  steps to 60: {t1:6d}   60->120: {f.t - t1:6d}   speed {60 / (f.t - t1):.4f}", flush=True)
