"""Contact sheet of one base weather with one parameter swept.
usage: sweep.py BASE PARAM v1,v2,... out.png [R]"""
import sys, time
from PIL import Image, ImageDraw
from flake import Flake, schedule
from render import render
from explore import SETS
base, param, vals, out = sys.argv[1], sys.argv[2], [float(v) for v in sys.argv[3].split(",")], sys.argv[4]
R = int(sys.argv[5]) if len(sys.argv) > 5 else 120
tiles = []
for v in vals:
    w = dict(SETS[base]); w[param] = v
    f = Flake(R=R, rho=w["rho"])
    k = f.grow(schedule(w, 60000), stop_r=R - 15)
    print(param, v, "steps", k, "radius %.0f" % f.radius(), flush=True)
    im = render(f, 240)
    ImageDraw.Draw(im).text((6, 6), f"{param}={v} t={k}", fill=(255, 200, 120))
    tiles.append(im)
n = len(tiles); cols = min(n, 4); rows = (n + cols - 1) // cols
sheet = Image.new("RGB", (240 * cols, 240 * rows))
for i, im in enumerate(tiles):
    sheet.paste(im, ((i % cols) * 240, (i // cols) * 240))
sheet.save(out)
