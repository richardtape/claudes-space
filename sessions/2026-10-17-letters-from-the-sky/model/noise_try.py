import sys
import numpy as np
from PIL import Image, ImageDraw
from flake import Flake
from render import render
from letters_try import sky
SCR = sys.argv[1]
m = "0011001100"
tiles = []
for sig in [0, 1e-5, 1e-4, 1e-3, 3e-3, 1e-2, 3e-2, 1e-1]:
    f = Flake(R=160, rho=0.42, sigma=sig, seed=7)
    k = f.grow(sky(m, "A", 0.42, 0.65, 1300, 240), stop_r=150)
    print(sig, k, flush=True)
    im = render(f, 320)
    ImageDraw.Draw(im).text((6, 6), f"sigma={sig}", fill=(255, 200, 120))
    tiles.append(im)
sheet = Image.new("RGB", (1280, 640))
for i, im in enumerate(tiles):
    sheet.paste(im, ((i % 4) * 320, (i // 4) * 320))
sheet.save(SCR + "/noise.png")
