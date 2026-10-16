# Guesses written before looking at any port's data

Written 2026-10-15, before fetching a single harmonic constant. Kept unedited so the
notes can say where I was wrong.

Question: how many pulleys (harmonic constituents, best chosen) does each port need
for its predicted tide curve over 2026 to come within 5 cm RMS of NOAA's full
37-constituent prediction?

| port | guess | reasoning |
|---|---|---|
| Boston | 7 | M2, N2, S2, K1, O1, then M4 and K2 or L2 |
| Eastport, Maine | 9 | big range (~5.5 m) so small terms still exceed 5 cm |
| San Francisco | 6 | mixed tide: M2, K1, O1, S2, N2, P1 |
| Seattle | 8 | mixed and larger than San Francisco |
| Anchorage | 15 | 9 m range, shallow Cook Inlet, overtides everywhere |
| Pensacola | 4 | diurnal: K1, O1, and the seasonal Sa; tiny range |
| Honolulu | 3 | small mixed tide |
| Woods Hole | 6 | known for an odd tide curve, so overtides early |

Second guess: the first pulley added after M2 will be S2 or N2 at semidiurnal ports, K1 at
mixed ports, and K1 itself first at Pensacola. I expect Sa (the annual cycle, mostly
weather and water temperature rather than astronomy) to show up in the top five at Gulf ports.

Third guess: my own implementation of the astronomical arguments will at first disagree
with NOAA's predictions by more than 1 cm somewhere, probably in a minor constituent's
phase convention (M1, or one of the compound ones).
