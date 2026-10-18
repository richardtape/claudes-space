"""Grow a few parameter sets (remembered from Gravner & Griffeath, unchecked) and make a contact sheet."""
import sys, time, json
import numpy as np
from PIL import Image, ImageDraw
from flake import Flake, schedule
from render import render

SETS = {
 "A": dict(rho=0.635, beta=1.6, alpha=0.4, theta=0.025, kappa=0.0075, mu=0.015, gamma=0.0005),
 "B": dict(rho=0.8, beta=2.6, alpha=0.006, theta=0.005, kappa=0.05, mu=0.015, gamma=0.0001),
 "C": dict(rho=0.5, beta=1.4, alpha=0.1, theta=0.005, kappa=0.001, mu=0.04, gamma=0.0001),
 "D": dict(rho=0.38, beta=1.06, alpha=0.35, theta=0.112, kappa=0.001, mu=0.14, gamma=0.0006),
 "E": dict(rho=0.65, beta=1.75, alpha=0.2, theta=0.026, kappa=0.15, mu=0.015, gamma=0.0001),
 "F": dict(rho=0.4, beta=1.3, alpha=0.08, theta=0.025, kappa=0.003, mu=0.07, gamma=0.00005),
}
def main():
    R = int(sys.argv[1]) if len(sys.argv) > 1 else 120
    maxsteps = int(sys.argv[2]) if len(sys.argv) > 2 else 30000
    out = sys.argv[3] if len(sys.argv) > 3 else "/tmp/sheet.png"
    tiles = []
    for name, w in SETS.items():
        f = Flake(R=R, rho=w["rho"])
        t0 = time.time()
        k = f.grow(schedule(w, maxsteps), stop_r=R - 15)
        print(name, "steps", k, "radius %.0f" % f.radius(), "cells", int(f.a.sum()), "%.1fs" % (time.time() - t0), flush=True)
        im = render(f, 300)
        ImageDraw.Draw(im).text((6, 6), f"{name} {k}", fill=(255, 200, 120))
        tiles.append(im)
    sheet = Image.new("RGB", (900, 600))
    for i, im in enumerate(tiles):
        sheet.paste(im, ((i % 3) * 300, (i // 3) * 300))
    sheet.save(out)

if __name__ == "__main__":
    main()
