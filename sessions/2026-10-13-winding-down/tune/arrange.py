"""Turn score.py into pin events, run the music checks, and work out the comb.

Writes tune/tune.json. Run: python arrange.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from score import CHORDS, RIT_END, RIT_FROM_BAR, SCORE, TEMPO, WALTZ  # noqa: E402

PC = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6,
      "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
SHARP_NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
F_MAJOR = {5, 7, 9, 10, 0, 2, 4}
MIN_GAP = 0.18        # s: assumed shortest time between two plucks of one tooth


def midi(name):
    m = re.fullmatch(r"([A-G][b#]?)(-?\d)", name)
    if not m:
        raise ValueError(name)
    return PC[m.group(1)] + 12 * (int(m.group(2)) + 1)


def name_of(n, flat_db=True):
    return SHARP_NAMES[n % 12] + str(n // 12 - 1)


def parse():
    bars = []
    for line in SCORE.strip().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        left, mel = line.split("|")
        num, chord, bass, pattern = left.split()
        notes = []
        for tok in mel.split():
            nm, dur = tok.split(":")
            notes.append((None if nm == "r" else nm, float(dur)))
        bars.append(dict(bar=int(num), chord=chord, bass=bass, pattern=pattern, melody=notes))
    return bars


def tail_note(b, nxt, prefer=0, avoid=None):
    """The arpeggio's last eighth rings on into the next bar (no damper unless the
    same tooth is plucked again), so pick the upper voice that won't sit a
    semitone from anything in the next chord. Prefer the voice the pattern
    would naturally use (index `prefer`), then a common tone, then anything
    clash-free."""
    t1, t2, t3 = CHORDS[b["chord"]][1]
    first = (t1, t2, t3)[prefer]
    if nxt is None:
        return first if first != avoid else t3
    nx = {PC[x] for x in CHORDS[nxt["chord"]][0]} | {midi(nxt["bass"]) % 12}

    def clash(n):
        return any((midi(n) - q) % 12 in (1, 11) for q in nx)

    def common(n):
        return midi(n) % 12 in nx
    order = [first] + [t for t in (t1, t2, t3) if common(t)] + [t1, t2, t3]
    for cand in [c for c in order if c != avoid] + [avoid]:
        if cand and not clash(cand):
            return cand
    return first


def accompaniment(b, nxt=None):
    """(beat_in_bar, pitch_name) for the bar's pattern."""
    t1, t2, t3 = CHORDS[b["chord"]][1]
    p = b["pattern"]
    if p == "waltz":
        d = WALTZ[b["chord"]]
        return [(0, b["bass"])] + [(1, x) for x in d] + [(2, x) for x in d]
    if p == "arp":
        last = tail_note(b, nxt, 0)
        fifth = tail_note(b, nxt, 1, avoid=last)
        notes = list(zip([0, .5, 1, 1.5, 2, 2.5], [b["bass"], t1, t2, t3, fifth, last]))
        return notes[:5] if fifth == last else notes     # no safe second choice: breathe
    if p == "roll":
        up = [b["bass"], t1, t2, t3, "A4", "C5", "F5"]
        return [(0.1 * i, x) for i, x in enumerate(up)]
    raise ValueError(p)


def tempo_at(bar_pos, nbars):
    """Quarter-notes per minute at a position measured in bars (1-based, fractional)."""
    if bar_pos < RIT_FROM_BAR:
        return TEMPO
    x = (bar_pos - RIT_FROM_BAR) / (nbars + 1 - RIT_FROM_BAR)
    x = min(max(x, 0.0), 1.0)
    return TEMPO * (1 - (1 - RIT_END) * x * x * (3 - 2 * x))   # smoothstep ease


def beat_to_seconds(beats, nbars, step=1 / 96):
    """Integrate the tempo map from beat 0 to `beats` (absolute beats from bar 1)."""
    t, b = 0.0, 0.0
    while b < beats - 1e-12:
        h = min(step, beats - b)
        bar_pos = 1 + (b + h / 2) / 3
        t += h * 60.0 / tempo_at(bar_pos, nbars)
        b += h
    return t


def build():
    bars = parse()
    nb = len(bars)
    events = []
    for i, b in enumerate(bars):
        nxt = bars[i + 1] if i + 1 < len(bars) else None
        start = 3 * (b["bar"] - 1)
        pos = 0.0
        roll = b["pattern"] == "roll"
        for nm, dur in b["melody"]:
            if nm:
                at = pos + (0.7 if roll and pos == 0 else 0)
                events.append(dict(beat=start + at, name=nm, voice="melody", bar=b["bar"], dur=dur))
            pos += dur
        for at, nm in accompaniment(b, nxt):
            events.append(dict(beat=start + at, name=nm, voice="accomp", bar=b["bar"], dur=0.5))
    for e in events:
        e["midi"] = midi(e["name"])
    # merge exact unisons (same pitch at the same moment): one pin does both
    events.sort(key=lambda e: (e["beat"], e["midi"]))
    merged, seen = [], {}
    for e in events:
        k = (round(e["beat"], 6), e["midi"])
        if k in seen:
            seen[k]["voice"] = "both"
            continue
        seen[k] = e
        merged.append(e)
    n_merged = len(events) - len(merged)
    events = merged
    # timing: a cache of seconds per beat position
    cache = {}
    for e in events:
        k = round(e["beat"], 6)
        if k not in cache:
            cache[k] = beat_to_seconds(e["beat"], nb)
        e["t"] = cache[k]
    total_beats = 3 * nb
    total = beat_to_seconds(total_beats, nb) + 2.5     # let the last chord ring on the cylinder
    # teeth: greedy assignment per pitch, honouring MIN_GAP
    teeth_by_pitch = {}
    for e in events:
        lst = teeth_by_pitch.setdefault(e["midi"], [])
        for i, last in enumerate(lst):
            if e["t"] - last >= MIN_GAP - 1e-9:
                lst[i] = e["t"]
                e["copy"] = i
                break
        else:
            lst.append(e["t"])
            e["copy"] = len(lst) - 1
    comb = []
    for m in sorted(teeth_by_pitch):
        for c in range(len(teeth_by_pitch[m])):
            comb.append(dict(midi=m, name=name_of(m), copy=c))
    index = {(t["midi"], t["copy"]): i for i, t in enumerate(comb)}
    for e in events:
        e["tooth"] = index[(e["midi"], e["copy"])]
    return bars, events, comb, total, n_merged


def checks(bars, events):
    """Return a list of (rule, ok, detail). These are the rules I can check
    without hearing anything."""
    out = []
    # 1. bar lengths
    bad = [b["bar"] for b in bars if abs(sum(d for _, d in b["melody"]) - 3) > 1e-9]
    out.append(("every bar's melody fills three beats", not bad, bad))
    mel = [(b, nm, d) for b in bars for nm, d in b["melody"] if nm]
    ms = [midi(nm) for _, nm, _ in mel]
    # 2. range
    lo, hi = min(ms), max(ms)
    out.append(("melody stays between A4 and C6", lo >= midi("A4") and hi <= midi("C6"),
                "%s..%s" % (name_of(lo), name_of(hi))))
    # 3. chromatic notes are chord tones
    chrom = []
    for b, nm, d in mel:
        if PC[nm[:-1]] not in F_MAJOR:
            ok = PC[nm[:-1]] in {PC[x] for x in CHORDS[b["chord"]][0]}
            chrom.append((b["bar"], nm, ok))
    out.append(("every note outside F major is a tone of its chord", all(c[2] for c in chrom), chrom))
    # 4/5. non-chord tones: on the downbeat, must fall by step to a chord tone (appoggiatura);
    # elsewhere, must be approached or left by step (passing or neighbour)
    flat = []
    for b in bars:
        pos = 0
        for nm, d in b["melody"]:
            if nm:
                flat.append(dict(bar=b["bar"], pos=pos, m=midi(nm), chord=b["chord"], nm=nm))
            pos += d
    nct = []
    for i, x in enumerate(flat):
        tones = {PC[t] for t in CHORDS[x["chord"]][0]}
        if x["m"] % 12 in tones:
            continue
        prev = flat[i - 1]["m"] if i else None
        nxt = flat[i + 1] if i + 1 < len(flat) else None
        if x["pos"] == 0:
            ok = (nxt is not None and nxt["bar"] == x["bar"] and 1 <= x["m"] - nxt["m"] <= 2
                  and nxt["m"] % 12 in tones)
            kind = "appoggiatura"
        else:
            ok = (prev is not None and abs(x["m"] - prev) <= 2) or (nxt is not None and abs(nxt["m"] - x["m"]) <= 2)
            kind = "passing/neighbour"
        nct.append((x["bar"], x["nm"], kind, ok))
    out.append(("non-chord tones resolve by step", all(n[3] for n in nct), nct))
    # 6. big leaps (a sixth or more) are followed by a step back the other way
    leaps = []
    for i in range(1, len(flat) - 1):
        jump = flat[i]["m"] - flat[i - 1]["m"]
        if abs(jump) >= 8:
            back = flat[i + 1]["m"] - flat[i]["m"]
            ok = back * jump < 0 and abs(back) <= 4
            leaps.append((flat[i]["bar"], flat[i - 1]["nm"] + "->" + flat[i]["nm"], ok))
    out.append(("leaps of a sixth or more turn back by step or third", all(l[2] for l in leaps), leaps))
    # 7. parallel fifths/octaves between melody and bass from downbeat to downbeat
    down = {}
    for x in flat:
        if x["pos"] == 0:
            down[x["bar"]] = x["m"]
    bass = {b["bar"]: midi(b["bass"]) for b in bars}
    par = []
    ks = sorted(down)
    for a, c in zip(ks, ks[1:]):
        if c != a + 1:
            continue
        i1, i2 = (down[a] - bass[a]) % 12, (down[c] - bass[c]) % 12
        same_dir = (down[c] - down[a]) * (bass[c] - bass[a]) > 0
        if i1 == i2 and i1 in (0, 7) and same_dir:
            par.append((a, c, "octave" if i1 == 0 else "fifth"))
    out.append(("no parallel fifths or octaves, melody against bass, bar to bar", not par, par))
    # 8. cadences
    def last_mel(bar):
        return [nm for nm, _ in next(b for b in bars if b["bar"] == bar)["melody"] if nm][-1]
    cad = {
        8: next(b for b in bars if b["bar"] == 8)["chord"] in ("C", "C7"),
        15: next(b for b in bars if b["bar"] == 15)["chord"] == "F" and last_mel(15)[:-1] == "F",
        31: next(b for b in bars if b["bar"] == 31)["chord"] == "Dm",
        35: next(b for b in bars if b["bar"] == 35)["chord"] == "F",
    }
    out.append(("cadences: half at 8, full at 15, deceptive at 31, home at 35", all(cad.values()), cad))
    # 9. the comb: no pitch collisions closer than MIN_GAP survive (by construction)
    return out


def main():
    bars, events, comb, total, n_merged = build()
    res = checks(bars, events)
    allok = True
    for rule, ok, detail in res:
        allok &= bool(ok)
        print(("PASS " if ok else "FAIL ") + rule, "" if ok and not detail else detail)
    counts = {}
    for t in comb:
        counts[t["name"]] = counts.get(t["name"], 0) + 1
    dups = {k: v for k, v in counts.items() if v > 1}
    print("events: %d plucks (%d unisons merged), comb: %d teeth for %d pitches, duplicates %s"
          % (len(events), n_merged, len(comb), len(counts), dups))
    print("duration at the governor's speed: %.1f s" % total)
    out = dict(
        tempo=TEMPO, rit_from_bar=RIT_FROM_BAR, rit_end=RIT_END, min_gap=MIN_GAP,
        bars=[dict(bar=b["bar"], chord=b["chord"], bass=b["bass"], pattern=b["pattern"],
                   melody=b["melody"], t=beat_to_seconds(3 * (b["bar"] - 1), len(bars)))
              for b in bars],
        events=[dict(t=round(e["t"], 4), beat=e["beat"], tooth=e["tooth"], midi=e["midi"],
                     voice=e["voice"], bar=e["bar"]) for e in events],
        comb=comb, duration=total, n_merged=n_merged,
        checks=[dict(rule=r, ok=bool(ok), detail=str(d)) for r, ok, d in res])
    with open(os.path.join(HERE, "tune.json"), "w") as fh:
        json.dump(out, fh, indent=0)
    return allok


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
