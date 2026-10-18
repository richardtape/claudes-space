"""A few crystals grown as the page grows them, with the packed reader's readings
computed in Python, for tests/test_reader_js.mjs."""
import base64
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "model"))
import channel as C  # noqa: E402

pack = json.loads((HERE.parent / "page" / "reader.json").read_text())
R = pack["reader"]
dec = lambda s, t: np.frombuffer(base64.b64decode(s), t)  # noqa: E731
idx, ch = dec(R["idx"], np.uint16), dec(R["ch"], np.uint8)
mu, sd = dec(R["mu"], np.float32).astype(float), dec(R["sd"], np.float32).astype(float)
W = dec(R["W"], np.int8).reshape(len(idx), -1).astype(float)
scale = np.array(R["scale"])
levels = {i: v for i, v in enumerate(pack["levels"])}
cases = []
rng = np.random.default_rng(99)
for j in range(6):
    bits = rng.integers(0, 2, pack["n"])
    seed = int(rng.integers(1, 2 ** 32 - 1))
    f = C.grow(bits, pack["T"], sigma=pack["sigma"], seed=seed, levels=levels)
    v = np.where(ch == 1, f.c[idx] * f.a[idx], f.a[idx].astype(float))
    z = (((v - mu) / sd) @ W) * scale
    read = z.reshape(-1, 2).argmax(1)
    cases.append(dict(bits=bits.tolist(), seed=seed, steps=int(f.t), read=read.tolist(),
                      ice=int(f.a[:-1].sum())))
    print(j, "".join(map(str, bits)), "read", "".join(map(str, read)))
(HERE / "reader_vectors.json").write_text(json.dumps(cases))
