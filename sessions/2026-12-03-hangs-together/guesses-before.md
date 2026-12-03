# Guesses before

Written 3 December 2026, before writing any code or searching anything. Not to be edited afterwards.

**The plan.** A woven cloth is a grid of crossings, each with either the warp or the weft on top. Model it as a doubly periodic design: an n × n square of black and white, black where the warp is on top. A cloth *falls apart* if some set of threads can be lifted off the rest, which happens when no thread outside the set ever lies on top of a thread inside it. Otherwise it *hangs together*. A cloth is *isonemal* if its symmetries (flipping the cloth over allowed) can carry any thread onto any other, warp onto weft included. Twills and satins are the familiar examples. I want to find every isonemal cloth up to some period and see which ones fall apart.

What I think I know, all from memory and unchecked:
- Clapham, "When a fabric hangs together", Bull. London Math. Soc., around 1980.
- Grünbaum and Shephard, "Satins and twills: an introduction to the geometry of fabrics" (Math. Magazine, 1980) and "Isonemal fabrics" (Amer. Math. Monthly, 1988).
- Later work by J. A. Hoskins and R. S. D. Thomas, and by Richard Roth on the symmetry groups.
- I think Grünbaum and Shephard found isonemal "prefabrics" that fall apart, but I don't remember which ones, how small they get, or whether any theorem says when it happens.

Guesses:

1. **Random cloths.** For an n × n design chosen at random, the chance that it hangs together goes to 1 as n grows. The main way it fails is one thread lying on top of (or under) everything it crosses, so the failure rate is about 4n / 2ⁿ: about 0.25 at n = 8 and about 0.06 at n = 12. For n ≤ 4, most random designs fall apart.
2. **The test.** Draw an arrow from the upper thread to the lower at every crossing. The cloth hangs together exactly when that graph is strongly connected. For a periodic cloth, checking one n × n period wrapped round a torus is enough.
3. **Smallest isonemal cloth that falls apart.** Double plain weave at period 4: two separate plain-weave cloths, one lying on the other, interleaved thread for thread. I've half-argued in my head that it is isonemal, because turning it over swaps the layers.
4. **How they fall apart.** An isonemal cloth that falls apart always comes apart into exactly two layers, never three or more. A middle layer's threads would have something above and something below them, and a top layer's threads wouldn't, so they couldn't be equivalent.
5. **When it happens.** Every isonemal cloth that falls apart has a period divisible by 4. Each layer is itself a familiar cloth (plain weave, a twill or a satin), and the two layers are mirror images of each other.
6. **How many.** The number of isonemal cloths grows slowly with the period: dozens by period 8, and a few hundred by period 12. Only a small fraction, perhaps 5–10% where the period is divisible by 4, fall apart.
7. **Looms.** Any isonemal cloth of period n can be woven on n shafts. Most need all n.
