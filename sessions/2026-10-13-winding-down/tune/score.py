"""The tune: a waltz in F major, written for a music box.

Each bar is `chord | melody`. Melody notes are NAME:BEATS (3 beats a bar);
`r` is a rest. The accompaniment is generated from the chord symbol, the
bass note and the section's pattern, so the harmony is written once.

Form: A (1-8) half cadence, A' (9-16) full cadence, B (17-24) a turn through
D minor over a falling bass, A'' (25-31) ending deceptively on D minor, and a
coda (32-35) that goes home by way of B-flat minor.
"""

SCORE = """
# --- A: two sighs, a higher sigh, then a half close
1  F     F3   waltz | A4:1 C5:1 F5:1
2  Dm    D3   waltz | E5:2 D5:1
3  Bb    Bb2  waltz | Bb4:1 D5:1 G5:1
4  C     C3   waltz | F5:2 E5:1
5  F     F3   waltz | A4:1 C5:1 F5:1
6  Gm7   G2   waltz | A5:2 G5:1
7  C7    C3   waltz | Bb5:1 A5:1 G5:1
8  C     C3   waltz | E5:2 C5:1
# --- A': the same opening, climbing to C6, closing home
9  F     F3   arp   | A4:1 C5:1 F5:1
10 Dm    D3   arp   | E5:2 D5:1
11 Bb    Bb2  arp   | D5:1 F5:1 Bb5:1
12 Gm7   G2   arp   | C6:2 Bb5:1
13 F/C   C3   arp   | A5:2 F5:1
14 C7    C3   arp   | G5:2 E5:1
15 F     F3   arp   | F5:3
16 F     F3   arp   | r:1 F5:1 G5:1
# --- B: falling bass D C Bb A G, then A7 to D minor
17 Dm    D3   arp   | A5:1.5 G5:0.5 F5:1
18 Am/C  C3   arp   | E5:1.5 D5:0.5 C5:1
19 Bb    Bb2  arp   | D5:1 F5:1 Bb5:1
20 F/A   A2   arp   | A5:3
21 Gm    G2   arp   | Bb5:1.5 A5:0.5 G5:1
22 A7    A2   arp   | G5:1.5 E5:0.5 C#5:1
23 Dm    D3   arp   | D5:3
24 C7    C3   arp   | G5:1 E5:1 C5:1
# --- A'': as A', but the last cadence lands on D minor instead of home
25 F     F3   arp   | A4:1 C5:1 F5:1
26 Dm    D3   arp   | E5:2 D5:1
27 Bb    Bb2  arp   | D5:1 F5:1 Bb5:1
28 Gm7   G2   arp   | C6:2 Bb5:1
29 F/C   C3   arp   | A5:2 F5:1
30 C7    C3   arp   | G5:2 E5:1
31 Dm    D3   arp   | F5:3
# --- coda: the opening shape on B-flat, then B-flat minor, then home
32 Bb    Bb2  waltz | D5:1 F5:1 Bb5:1
33 Bbm   Bb2  waltz | Db5:1 F5:1 Bb5:1
34 F     F3   waltz | A4:1 C5:1 F5:1
35 F     F3   roll  | A5:3
"""

TEMPO = 84            # quarter notes per minute at the governor's speed
RIT_FROM_BAR = 33     # the spring gives out: tempo eases from here
RIT_END = 0.62        # ...to this fraction of TEMPO by the last bar

# Chord tones (pitch classes, root first) and the upper voicing used by the patterns.
CHORDS = {
    "F":    (["F", "A", "C"],        ["A3", "C4", "F4"]),
    "Dm":   (["D", "F", "A"],        ["A3", "D4", "F4"]),
    "Bb":   (["Bb", "D", "F"],       ["F3", "Bb3", "D4"]),
    "C":    (["C", "E", "G"],        ["G3", "C4", "E4"]),
    "C7":   (["C", "E", "G", "Bb"],  ["G3", "Bb3", "E4"]),
    "Gm":   (["G", "Bb", "D"],       ["Bb3", "D4", "G4"]),
    "Gm7":  (["G", "Bb", "D", "F"],  ["Bb3", "D4", "F4"]),
    "F/C":  (["F", "A", "C"],        ["A3", "C4", "F4"]),
    "Am/C": (["A", "C", "E"],        ["A3", "C4", "E4"]),
    "F/A":  (["F", "A", "C"],        ["A3", "C4", "F4"]),
    "A7":   (["A", "C#", "E", "G"],  ["G3", "C#4", "E4"]),
    "Bbm":  (["Bb", "Db", "F"],      ["F3", "Bb3", "Db4"]),
}

# Waltz dyads (beats 2 and 3), chosen for smooth motion from bar to bar.
WALTZ = {
    "F": ["C4", "F4"], "Dm": ["D4", "F4"], "Bb": ["Bb3", "F4"], "C": ["C4", "G4"],
    "Gm7": ["D4", "F4"], "C7": ["E4", "Bb4"], "Bbm": ["Db4", "F4"],
}
