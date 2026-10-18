# Guesses before

Written 17 October 2026, before writing any code or growing a single crystal. Not to be edited afterwards.

The plan: grow 2D snow crystals with Gravner and Griffeath's 2008 mesoscopic lattice model (parameters and update rules from memory, so unchecked), change the "sky" during growth to write bits, then read the bits back from the finished crystal alone.

1. **Can a crystal be read at all?** Yes. The arms are histories: whatever the tip met at time t is frozen in at the radius it had reached by then.
2. **Capacity.** For a crystal about 300 cells across, with two kinds of weather (plate-making and branch-making) and some noise in the vapour, I guess a careful reader gets **about 8 to 15 bits** out reliably. Not hundreds: each change of weather needs time to show (a new branch or a new facet takes tens of cells to form), and the tip only travels about 150 cells in all.
3. **What limits it.** Mostly lag: the arm takes a while to respond to a change, so short symbols smear into their neighbours. My second guess is overwriting, where later growth fills in the gaps beside the arm and erases the record of earlier weather.
4. **Six arms.** With noise, the six arms carry six slightly different copies of the same letter, and majority voting across them should help a little. I guess it buys **less than one extra bit per symbol length**, because the arms share the same weather and so make the same mistakes.
5. **Which end reads best.** The centre is the hardest part to read, because early growth is slow and faceted whatever the weather, so the first symbol or two will be the least reliable.
6. **Nakaya.** Taken literally, his "letters" are short ones: a telegram, not a letter.
