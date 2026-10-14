"""Render the tune offline with the same synth the page uses, so I can look at
what I can't listen to.

  python render.py            -> audio/winding-down.wav, img/spectrogram*.png, render.json

Synth: each pluck is a sum of the tooth's partials (from physics/comb.json),
x(t) = gain * sum_n a_n sin(2 pi f_n t) exp(-6.91 t / T60_n), with a 1 ms
attack ramp and a faint pin click. A new pluck of a tooth that is still
ringing cuts the old ring with a 15 ms fade: that's the damper.
"""
import json
import os
import wave

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SR = 32000
RING = 7.0          # s of ring computed per pluck
DAMP = 0.015        # s damper fade


def pluck_wave(tooth, n, partials=None):
    t = np.arange(n) / SR
    x = np.zeros(n)
    k = len(tooth["freqs"]) if partials is None else partials
    for f, a, T in list(zip(tooth["freqs"], tooth["amps"], tooth["t60"]))[:k]:
        if f > SR / 2 * 0.95:
            continue
        x += a * np.sin(2 * np.pi * f * t) * np.exp(-6.91 * t / T)
    ramp = np.minimum(1, t / 0.001)
    return tooth["gain"] * x * ramp


def click(n=96, seed=0):
    rng = np.random.default_rng(seed)
    c = rng.standard_normal(n) * np.exp(-np.arange(n) / 18)
    return np.diff(c, prepend=0) * 0.03


def render(events, teeth, duration, partials=None):
    N = int(duration * SR)
    out = np.zeros(N + SR)
    cache = {}
    nxt = {}
    by_tooth = {}
    for e in events:
        by_tooth.setdefault(e["tooth"], []).append(e["t"])
    for k, ts in by_tooth.items():
        for a, b in zip(ts, ts[1:]):
            nxt[(k, a)] = b
    ck = click()
    for e in events:
        k = e["tooth"]
        if k not in cache:
            cache[k] = pluck_wave(teeth[k], int(RING * SR), partials)
        w = cache[k]
        i0 = int(round(e["t"] * SR))
        stop = nxt.get((k, e["t"]))
        n = len(w) if stop is None else min(len(w), int((stop - e["t"]) * SR) + int(DAMP * SR))
        seg = w[:n].copy()
        if stop is not None and n < len(w):
            fade = int(DAMP * SR)
            seg[-fade:] *= np.linspace(1, 0, fade)
        end = min(len(out), i0 + n)
        out[i0:end] += seg[:end - i0]
        out[i0:i0 + len(ck)] += ck * teeth[k]["gain"]
    return out[:N]


def write_wav(path, x):
    y = np.int16(np.clip(x, -1, 1) * 32767)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(y.tobytes())


def spectrogram(x, nfft=4096, hop=256):
    win = np.hanning(nfft)
    frames = 1 + (len(x) - nfft) // hop
    S = np.empty((frames, nfft // 2 + 1))
    for i in range(frames):
        S[i] = np.abs(np.fft.rfft(x[i * hop:i * hop + nfft] * win))
    return 20 * np.log10(S + 1e-9)


def draw_spec(S, t0, t1, path, width, height, fmin=80, fmax=12000, dyn=70, ink=(42, 29, 27), paper=(226, 233, 234)):
    hop_t = 256 / SR
    nfft = 4096
    freqs = np.arange(nfft // 2 + 1) * SR / nfft
    i0, i1 = int(t0 / hop_t), int(t1 / hop_t)
    sub = S[i0:i1]
    top = sub.max()
    # resample to pixels: x by time, y by log frequency
    xs = np.linspace(0, len(sub) - 1, width).astype(int)
    fy = fmin * (fmax / fmin) ** (1 - (np.arange(height) + 0.5) / height)
    rows = np.searchsorted(freqs, fy)
    img = sub[xs][:, rows].T                      # height x width
    v = np.clip((img - (top - dyn)) / dyn, 0, 1) ** 1.3
    paper, ink = np.array(paper, float), np.array(ink, float)
    rgb = paper[None, None, :] * (1 - v[..., None]) + ink[None, None, :] * v[..., None]
    Image.fromarray(np.uint8(rgb)).save(path, optimize=True)


def main():
    tune = json.load(open(os.path.join(HERE, "tune.json")))
    comb = json.load(open(os.path.join(ROOT, "physics", "comb.json")))
    teeth = comb["teeth"]
    x = render(tune["events"], teeth, tune["duration"])
    peak = np.abs(x).max()
    x = x / peak * 0.89
    os.makedirs(os.path.join(ROOT, "audio"), exist_ok=True)
    write_wav(os.path.join(ROOT, "audio", "winding-down.wav"), x)
    S = spectrogram(x)
    os.makedirs(os.path.join(ROOT, "img"), exist_ok=True)
    draw_spec(S, 0, tune["duration"], os.path.join(ROOT, "img", "spectrogram-full.png"), 1600, 360)
    # bars 1-4 close up
    b = tune["bars"]
    draw_spec(S, b[0]["t"], b[4]["t"], os.path.join(ROOT, "img", "spectrogram-bars1-4.png"), 1200, 420)
    # what fraction of the energy is in overtones, by time after a pluck?
    # (single C5 tooth, alone)
    c5 = next(t for t in teeth if t["name"] == "C5")
    w = pluck_wave(c5, SR)
    full = np.sum(w[:int(0.02 * SR)] ** 2)
    fund = np.sum((c5["gain"] * c5["amps"][0] * np.sin(2 * np.pi * c5["freqs"][0] * np.arange(int(0.02 * SR)) / SR)
                   * np.exp(-6.91 * np.arange(int(0.02 * SR)) / SR / c5["t60"][0])) ** 2)
    info = dict(peak_before_norm=float(peak), seconds=len(x) / SR,
                c5_overtone_energy_first_20ms=float(1 - fund / full))
    # amplitude of each partial relative to the fundamental at t = 0, 0.1, 0.3 s for C5 and G2
    for nm in ("C5", "G2", "C6"):
        t = next(tt for tt in teeth if tt["name"] == nm)
        info["levels_" + nm] = {str(s): [round(20 * np.log10(a / t["amps"][0] * np.exp(-6.91 * s / T) /
                                                            np.exp(-6.91 * s / t["t60"][0])), 1)
                                         for a, T in zip(t["amps"][1:], t["t60"][1:])]
                                for s in (0.0, 0.1, 0.3)}
    json.dump(info, open(os.path.join(HERE, "render.json"), "w"), indent=1)
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()
