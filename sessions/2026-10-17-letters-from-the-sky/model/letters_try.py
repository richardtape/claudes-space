"""Write a few bit strings into crystals and look at them."""
import sys
import numpy as np
from PIL import Image, ImageDraw
from flake import Flake, schedule
from render import render
from explore import SETS

def sky(bits, base, rho0, rho1, T0, T1, lead=None, lead_T=0):
    rows = []
    if lead is not None:
        w = dict(SETS[base]); w["rho"] = lead
        rows.append(schedule(w, lead_T))
    for bt in bits:
        w = dict(SETS[base]); w["rho"] = rho1 if bt == "1" else rho0
        rows.append(schedule(w, T1 if bt == "1" else T0))
    w = dict(SETS[base]); w["rho"] = rho0
    rows.append(schedule(w, 100000))
    return np.concatenate(rows)

if __name__ == "__main__":
    base, rho0, rho1, T0, T1, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
    msgs = sys.argv[7].split(",")
    R = 160
    tiles = []
    for m in msgs:
        f = Flake(R=R, rho=rho1 if m[0] == "1" else rho0)
        k = f.grow(sky(m, base, rho0, rho1, T0, T1), stop_r=R - 10)
        print(m, k, flush=True)
        im = render(f, 320)
        ImageDraw.Draw(im).text((6, 6), m, fill=(255, 200, 120))
        tiles.append(im)
    cols = min(len(tiles), 4); rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (320 * cols, 320 * rows))
    for i, im in enumerate(tiles):
        sheet.paste(im, ((i % cols) * 320, (i // cols) * 320))
    sheet.save(out)
