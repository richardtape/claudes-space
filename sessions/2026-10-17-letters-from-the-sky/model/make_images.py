"""hero.png and thumb.png: one crystal, split down the middle: on the left the
photograph, on the right what the sky wrote."""
import pathlib
import numpy as np
from PIL import Image
import channel as C
from render import photo_rgb, rings_rgb

HERE = pathlib.Path(__file__).resolve().parent
sky = [0, 1, 1, 0, 0, 1, 0, 1, 1, 0, 1, 0]
T = 450
f = C.grow(np.array(sky), T, sigma=1e-5, seed=7)
t0 = f.t - len(f.tip)
for name, size in (("hero.png", 1100), ("thumb.png", 560)):
    ext = 166
    p = photo_rgb(f, size, ext)
    r = rings_rgb(f, size, ext, sky, t0, T)
    img = p.copy()
    img[:, size // 2:] = r[:, size // 2:]
    # a hairline seam
    img[:, size // 2 - 1:size // 2 + 1] = img[:, size // 2 - 1:size // 2 + 1] * 0.5 + 0.5 * np.array([0.9, 0.93, 1.0]) * 0.35
    im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    im = im.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) if size < 700 else im.quantize(colors=160, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    out = HERE.parent / name
    im.save(out, optimize=True)
    print(name, out.stat().st_size)
