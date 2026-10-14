"""Which notes are still ringing, a semitone (or minor ninth / major seventh)
away, when a new note is plucked? A music box has no pedal to lift: a tooth
rings until it dies or its own damper touches it before the next pluck.

Run after arrange.py and physics/comb.py. Prints every clash above -24 dB
(level of the old note relative to its own onset).
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]


def nm(m):
    return NAMES[m % 12] + str(m // 12 - 1)


def find(events, teeth, floor=-24.0):
    last = {}
    out = []
    for e in sorted(events, key=lambda e: e["t"]):
        for k, (t0, m) in list(last.items()):
            if k == e["tooth"]:
                continue
            lvl = -60 * (e["t"] - t0) / teeth[k]["t60"][0]
            if lvl > floor and abs(e["midi"] - m) in (1, 11, 13):
                out.append(dict(bar=e["bar"], new=nm(e["midi"]), ringing=nm(m), db=round(lvl, 1),
                                voice=e["voice"]))
        last[e["tooth"]] = (e["t"], e["midi"])
    return out


def vertical(events):
    """Seconds, sevenths and ninths between a melody note and any accompaniment
    note plucked while it is the current melody note. This is the check that
    caught bar 4's suspended F over an E already sounding (fixed by opening the
    C dyad to C4-G4); what remains is listed for reading, not failed."""
    mel = sorted([e for e in events if e["voice"] in ("melody", "both")], key=lambda e: e["beat"])
    acc = [e for e in events if e["voice"] == "accomp"]
    out = []
    for i, m in enumerate(mel):
        end = mel[i + 1]["beat"] if i + 1 < len(mel) else m["beat"] + 3
        for a in acc:
            if m["beat"] - 1e-9 <= a["beat"] < end:
                iv = m["midi"] - a["midi"]
                if (iv % 12 in (1, 2, 10, 11) and abs(iv) <= 14) or abs(iv) <= 2:
                    out.append(dict(bar=m["bar"], melody=nm(m["midi"]), accomp=nm(a["midi"]), semitones=iv))
    return out


def main():
    tune = json.load(open(os.path.join(HERE, "tune.json")))
    for v in vertical(tune["events"]):
        print("bar %2d  melody %-4s over %-4s (%d semitones)" % (v["bar"], v["melody"], v["accomp"], v["semitones"]))
    print("minor ninths (13) against the melody:", sum(v["semitones"] == 13 for v in vertical(tune["events"])))
    teeth = json.load(open(os.path.join(HERE, "..", "physics", "comb.json")))["teeth"]
    cl = find(tune["events"], teeth)
    for c in cl:
        print("bar %2d  %-4s plucked while %-4s rings at %6.1f dB" % (c["bar"], c["new"], c["ringing"], c["db"]))
    print(len(cl), "clashes above -24 dB;", sum(c["db"] > -12 for c in cl), "above -12 dB")
    json.dump(cl, open(os.path.join(HERE, "clashes.json"), "w"), indent=0)


if __name__ == "__main__":
    main()
