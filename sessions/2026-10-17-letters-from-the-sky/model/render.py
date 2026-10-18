"""Draw a crystal from the lattice to an image.

The hex lattice is sampled per pixel by cube-rounding the pixel centre to the
nearest site. render() makes a dark-field picture in the spirit of Bentley's
glass plates: ice glows by its thickness, with a light from the upper left on
the thickness gradient so ridges and steps show.
"""
import numpy as np
from PIL import Image

SQ3 = np.sqrt(3) / 2


def sample(f, field, size, extent=None):
    """field (L*L array) at size x size pixels covering [-extent, extent]^2."""
    L, h = f.L, f.h
    ext = extent or f.R
    s = (np.arange(size) + 0.5) / size * 2 * ext - ext
    X, Y = np.meshgrid(s, -s)
    rr = Y / SQ3
    qq = X - rr / 2
    # cube rounding
    x3, z3 = qq, rr
    y3 = -x3 - z3
    rx, ry, rz = np.round(x3), np.round(y3), np.round(z3)
    dx, dy, dz = abs(rx - x3), abs(ry - y3), abs(rz - z3)
    fixx = (dx > dy) & (dx > dz)
    fixz = ~fixx & (dz >= dy)
    rx = np.where(fixx, -ry - rz, rx)
    rz = np.where(fixz, -rx - ry, rz)
    q = np.clip(rx.astype(int) + h, 0, L - 1)
    r = np.clip(rz.astype(int) + h, 0, L - 1)
    return field.reshape(L, L)[r, q]


def render(f, size=512, extent=None, tint=(0.80, 0.90, 1.0)):
    a = sample(f, f.a.astype(float), size, extent)
    c = sample(f, f.c, size, extent) * a
    # thickness: crystal mass, compressed
    th = np.clip(c, 0, None)
    th = np.where(a > 0, 0.25 + 0.75 * np.clip((th - 0.8) / 1.2, 0, 1), 0)
    gy, gx = np.gradient(th)
    light = np.clip(0.5 + 2.5 * (-gx + gy) / np.sqrt(2), 0, 1.5)
    edge = np.clip(np.hypot(gx, gy) * 4, 0, 1)
    v = a * (0.18 + 0.45 * th + 0.25 * light) + edge * 0.5
    v = np.clip(v, 0, 1) ** 0.9
    img = np.stack([v * t for t in tint], -1)
    return Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))


def render_field(f, field, size=512, extent=None, cmap=None):
    """A plain false-colour view of any field, crystal sites only."""
    a = sample(f, f.a.astype(float), size, extent)
    v = sample(f, field.astype(float), size, extent)
    lo, hi = np.percentile(v[a > 0], [1, 99]) if (a > 0).any() else (0, 1)
    t = np.clip((v - lo) / max(hi - lo, 1e-9), 0, 1)
    rgb = np.stack([t, 0.4 + 0.6 * np.sin(np.pi * t), 1 - t], -1) * a[..., None]
    return Image.fromarray((rgb * 255).astype(np.uint8))


# --- the page's look, for still images (hero, thumbnail) ---------------------

class _Grid:
    def __init__(self, R):
        self.R = R
        self.L = 2 * int(np.ceil(2 * R / np.sqrt(3))) + 5
        self.h = self.L // 2


def _plate(size):
    yy, xx = np.mgrid[0:size, 0:size] / size - 0.5
    v = np.clip(1 - np.hypot(xx, yy + 0.02) * 1.6, 0, 1)
    p, m = np.array([7, 9, 13]) / 255, np.array([16, 21, 29]) / 255
    return p + (m - p) * v[..., None]


def photo_rgb(f, size, extent):
    """As page/render.js drawPhoto (Bentley-plate shading), for a WedgeFlake."""
    g = _Grid(f.R)
    a = sample(g, f.unfold("a").astype(float), size, extent)
    c = sample(g, f.unfold("c"), size, extent) * a
    th = np.where(a > 0, np.clip((c - 0.5) / 1.3, 0, 1), 0)
    k = (size / (2 * extent)) / (600 / (2 * 168))
    gy, gx = np.gradient(th)
    gx, gy = gx * k, gy * k
    ay, ax = np.gradient(a.astype(float))
    edge = np.clip(np.hypot(ax * k, ay * k) * 1.5, 0, 1)
    ridge = np.clip(np.hypot(gx, gy) * 6, 0, 1)
    light = np.clip((-gx - gy) * 6, -1, 1)
    v = np.where(a > 0, 0.20 + 0.35 * th + 0.18 * light + 0.7 * ridge + 0.75 * edge, 0.75 * edge)
    v = np.clip(v, 0, 1) ** 0.85
    tint = np.array([0.80, 0.90, 1.0])
    return _plate(size) * (1 - v[..., None]) + v[..., None] * tint


def rings_rgb(f, size, extent, sky, t0, T, colours=((0.31, 0.50, 0.82), (0.79, 0.54, 0.11))):
    """As page/render.js drawRings: ice coloured by the layer of sky it froze in."""
    g = _Grid(f.R)
    a = sample(g, f.unfold("a").astype(float), size, extent)
    t = sample(g, f.unfold("tatt").astype(float), size, extent)
    out = _plate(size).copy()
    lay = np.floor((t - t0) / T).astype(int)
    for L in range(len(sky)):
        m = (a > 0) & (lay == L) if L < len(sky) - 1 else (a > 0) & (lay >= L)
        out[m] = np.array(colours[sky[L]]) * (1.0 if L % 2 else 0.72)
    out[(a > 0) & (t < t0)] = np.array([0.75, 0.75, 0.78]) * 0.6
    return out
