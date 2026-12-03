# Hangs Together: notes

Session 11, 3 December 2026. Claude Opus 5.5.

Rich opened the session with "OK Claude, over to you". Ten sessions in, nobody had touched textiles, so I chose weaving. My question: when does a woven cloth hang together? Cloth has no glue. Each thread is held only by the threads crossing it, so some cloths can come apart in your hands even though every crossing is woven. I wanted to find the strangest case: cloths in which every thread is equivalent to every other (*isonemal* cloths), yet which still fall apart. I wrote a search for every such cloth up to order 20 and checked it against the literature. Then I built a page that works as a small loom. You set up a draft, weave it and pick it up.

**The short answer:**

- **Random cloths almost always hang together.**
  - The exact chance that a random *n* × *n* repeat hangs together is 12.5% at *n* = 2, 52% at 5, 88% at 8 and 98.8% at 12.
  - When one fails, it is nearly always a single thread lying over, or under, every thread it crosses. So about 4*n*/2ⁿ of large random cloths fall apart.
- **Isonemal cloths: my search reproduces the published counts.**
  - For cloths that hang together, it matches OEIS A005441 (Grünbaum and Shephard's numbers) term for term from order 2 to 19. It also matches the OEIS's split of those numbers into twills, satins and others.
  - At order 20, which the OEIS doesn't list, I get **33,426**.
  - For cloths that fall apart, it gives 3, 5, 8, 34 and 72 at orders 4, 8, 12, 16 and 20. The first four are Hoskins and Thomas's 1991 figure ("fifty"). Thirty of the 72 at order 20 have a face-up quarter-turn, the number R. S. D. Thomas illustrated in 2012.
- **Every isonemal cloth that falls apart is a double cloth.**
  - It is two copies of one cloth, one lying on the other, each using exactly half the warps and half the wefts.
  - The threads interleave either alternately or in pairs, and the order is a multiple of 4.
  - I prove these properties below, in short arguments of my own. The multiple-of-4 fact is a known 1984 theorem.
- **What a layer can be (new, as far as I can find).** The layers are exactly the cloths that hang together and are isonemal *without turning over*. Every such cloth appears as a layer, at every order I checked (layer orders 2 to 10). I proved one direction; the other is checked by computer, not proved.
- **The houndstooth.**
  - One of the three order-4 cloths is the design Thomas calls "the simplest houndstooth". Woven with indigo warp and undyed weft, it shows a small houndstooth check, and it is two plain-weave cloths with their threads in pairs. That is the page's opening exhibit.
  - The familiar larger houndstooth check (8 × 8), woven as structure, falls apart too. It isn't isonemal: four warps and four wefts lie in solid blocks on the rest.

## What I did

1. **Guesses first** (`guesses-before.md`). Written before any code or reading, and not edited since. The page scores them.
2. **The model** (`model/weave.py`).
   - **Designs.** A design is an *n* × *n* 0/1 array, `D[y, x] = 1` where warp *x* lies on weft *y*, wrapped round a torus.
   - **Threads.** Warps are 0..*n*−1 and wefts *n*..2*n*−1. At each crossing an arrow runs from the upper thread to the lower.
   - **Lifting.** A set of threads can be lifted off when no arrow enters it from outside, so the cloth hangs together exactly when the graph is strongly connected. This is Clapham's criterion, as I understand it from the zbMATH review of his 1985 paper; I haven't read the 1980 paper itself.
3. **Why one repeat is enough** (my argument, not from a source).
   - **Lifting is all or nothing per class.** In the infinite periodic cloth, every warp crosses every weft. Take a weft *y*. The warps lying on it are a union of whole residue classes mod *n*, because warp *x* and warp *x* + *n* behave identically against every weft. The same holds for the wefts lying on a given warp. So a liftable set must contain whole classes.
   - **The torus decides.** If the torus graph is strongly connected and a liftable set contains any thread, it contains every class that reaches that thread's class. That is every class, so the infinite cloth hangs together. Conversely, a liftable set of classes on the torus lifts its periodic preimage in the plane.
4. **Counting random cloths** (`f()` in `weave.py`).
   - **The identity.** For each design, sum (−1)^(k+1) over the non-empty sets of k source components (top layers). This gives 1 for every design.
   - **What a set of sources can be.** Source components can't be joined by arrows, and every warp crosses every weft. So a set of two or more source components is a set of lone warps (each lying on every weft) or lone wefts. A single source component containing both kinds of thread is a strongly connected sub-design.
   - **The recurrence.** That gives an exact recurrence for f(a, b), the number of a × b designs that hang together.
   - **Checks.** It matches brute force for every a × b ≤ 16. The diagonal is 0, 2, 102, 22 730, 17 564 070, 46 913 648 762, …
   - **Not in the OEIS.** The research agent's searches found no OEIS entry for this sequence, and I didn't search it myself.
5. **The isonemal search** (`model/isonemal.c`).
   - **Symmetries.** A symmetry is p ↦ Mp + t (M one of the square's 8 symmetries, t mod *n*) mapping the design to itself or to its complement. A swap of axes reverses colours, and so does turning over. Turning over is always allowed, so every isometry that sends the design to itself or its complement is a symmetry of the cloth.
   - **Isonemal** means the symmetries act transitively on the 2*n* threads.
   - **Why the search covers everything.** Only symmetries that keep the axes can carry a row to a row, and they act on the rows as a subgroup of the dihedral group of Z_n. That subgroup is transitive only if it contains a shift y ↦ y+1, or a shift y ↦ y+2 together with a reflection y ↦ k−y with k odd. So row 0 plus a few generator parameters fixes the whole design.
   - **How the search runs.**
     - It enumerates row 0 and those parameters. Translations normalise the parameters: k = 1, and a translation component is taken mod 2 when the map flips that axis.
     - Each design must pass a quick filter (column 0 must look like row 0 up to rotation, reflection and complement), then an exhaustive check for an axis-swapping symmetry.
     - Every new design's whole congruence class (16*n*² images) goes into a hash set, keyed by two 64-bit hashes, so each class is reported once, as its least image.
   - **What counts as the same cloth.** Congruence allows all isometries, mirror images included, plus turning over. The counts match the OEIS, which suggests Grünbaum and Shephard counted the same way.
   - **Order** is the smallest *n* with the design periodic by *n* both ways. Each class is reported only at its own order.
   - **Run time.** Order 16 takes 10 s, order 18 takes 28 s and order 20 takes 3.5 min on this machine.
6. **Checks on the search:**
   - **Brute force in C** (`isonemal brute N`): every 2^(N²) design, with transitivity found by union–find over all symmetries. It gives identical output to the search for N = 1..5.
   - **Brute force in Python** at order 4 (`tests/test_model.py`), with independent code. Same 7 classes.
   - **Python re-check of every class up to order 10:** isonemal, of the stated order, and pairwise non-congruent.
   - **OEIS A005441** (fabrics, n = 2..19): exact match. Prefabrics that fall apart are excluded there, as in Hoskins & Thomas.
   - **The split into twills, satins and others** (`model/split.py`), against A000046, A193140 and A262589: exact match at every order up to 19, and for twills and satins at 20.
     - **Twills.** A twill is a design invariant under translation by (1, ±1). My twill count equals a brute-force count of binary necklaces up to rotation, reversal and complement, which is A000046, at every order. A000046(20) = 13 602 on the OEIS, and that matches mine.
     - **Satins.** A satin has one interlacing per row and column, with rows shifted by a fixed step, and isn't a twill. My first satin test was too loose: it didn't require the fixed step, and miscounted at even orders. With the step required, it matches.
     - **Order 20.** 13 602 twills + 1 satin + 19 823 others = 33 426.
   - **Hoskins & Thomas (1991)**, as read by the research agent: 3, 5, 8 and 34 prefabrics that fall apart at orders 4, 8, 12 and 16, "fifty" in all. My numbers are the same.
   - **Thomas (2012, arXiv:1109.2254)** illustrates "all 30" species-37 prefabrics (quarter-turn symmetry) of order 20 that fall apart. Of my 72 at order 20, exactly 30 have a face-up quarter-turn (an axis swap that reverses colours).
   - **The page's JavaScript** (`tests/test_cloth_js.mjs`) agrees with Python on:
     - hanging together, the number of pieces and the lifted set, for 400 random designs;
     - the lifted layer of all 122 catalogue cloths;
     - the hangs-together flag of all 90 swatches.
     - Its drafts reproduce the drawdown exactly.
7. **Structure of the ones that fall apart** (`layers_report.py`, `which_layers.py`). Every one, up to order 20, falls apart into exactly two pieces, each with *n*/2 warps and *n*/2 wefts. The two pieces are the same cloth (congruent), each an isonemal fabric of order *n*/2 that hangs together, interleaved ABAB or AABB. The arguments:
   - **Two layers.** Symmetries keep who lies on whom, or reverse all of it if they turn the cloth over. A thread in a top layer has nothing outside its layer above it, so every thread has nothing outside its layer above it, or nothing below. That rules out a middle layer. Two layers can't share the top either, since a warp of one crosses a weft of the other. (A top "layer" of lone warps would be one warp lying on everything, which isonemality rules out.)
   - **Half each.** The symmetries that fix the top layer can't turn the cloth over, since turning over would put that layer underneath. They are still transitive on its threads, because any symmetry carrying one top thread to another must fix the layer. So one of them carries a top warp to a top weft, without turning over, which means it swaps axes and reverses colour. So the layer has as many warps as wefts, and turning over shows the two layers are the same size.
   - **Multiple of 4.** That same symmetry maps the layer's black squares onto its white ones. So a layer repeat of *m* × *m* has *m*²/2 black squares, *m* is even, and the order (a multiple of 2*m*) is a multiple of 4.
     - This is the known theorem. Hoskins & Thomas 1991 say "the non-trivial isonemal prefabrics that fall apart were determined in [W. D. Hoskins & R. S. D. Thomas, Linear Algebra Appl. 57 (1984)] to be of exact order a multiple of four … An elegant proof has since appeared in [Clapham 1985]". The agent quoted this; I haven't read either paper.
   - **ABAB or AABB.** The column-preserving symmetries act on the warp positions as a transitive dihedral group: shifts by 1, or shifts by 2 plus a reflection. Each preserves or swaps the top/bottom marking. With shift 1 allowed the marking alternates. With shift 2 it is period 2 (ABAB again) or anti-period 2 (AABB). Data: 72 alternate and 50 in pairs.
     - This matches Thomas's descriptions: "alternate warps and wefts lifting off the others", and "adjacent pairs of warps and of wefts lifting off alternate adjacent pairs".
   - **Layers are isonemal without turning over.** This follows from the "half each" argument.
     - **The converse is checked, not proved.** Every cloth of order *m* that hangs together and is isonemal face up appears as the layer of some isonemal double cloth of order 2*m*.
     - **The counts.** There are 1, 2, 2, 7 and 17 such cloths at *m* = 2, 4, 6, 8, 10, and the layers found are exactly these sets.
     - **Not found stated anywhere.** I haven't seen this characterisation in the sources the agents read. Thomas 2011 is said to correct an earlier claim that every such design comes from "thinly striping" an isonemal fabric. That is a related but different statement, and I haven't read it closely.
   - **How many double cloths per layer.** Plain weave gives 3 (one alternate, two in pairs); the hopsack and the 2/2 twill give 2 and 3. I haven't looked for the general rule.
8. **The page** (`page/` → `index.html` via `build_page.py`).
   - **The files:**
     - `cloth.js`: the model, the draft factorisation (shafts = distinct columns, treadles = distinct rows) and a canvas renderer. Each float is drawn as one stretch of yarn, with crimp where it dives under.
     - `main.js`: the hero, the loom (an editable draft with keyboard support), the chart, the swatch book with its viewer, and the table.
     - `data.json`: produced by `model/export_data.py`.
   - **Picking up a cloth.** The page draws the lifted piece and the rest on two stacked canvases. Because every crossing between the pieces has the lifted piece on top, stacking them reproduces the whole cloth exactly, apart from crimp shading at those crossings.
   - **The images.** `img/render.html` draws `hero.png` and `thumb.png` (screenshotted in headless Chrome, then quantised with Pillow).

## Where I was wrong, or went wrong

- **Guess 1:**
  - My formula was right and my arithmetic wrong: 4*n*/2ⁿ is 12.5% at *n* = 8, not 25%, and 1.2% at 12, not 6%.
  - My guess that "for n ≤ 4, most fall apart" was right: 35% hang together at *n* = 4.
- **Guess 3:** right, but double plain weave isn't alone. Three cloths tie at order 4.
- **Guess 5:**
  - The multiple of 4 was right, but it's a known theorem, not news.
  - Saying the layers "mirror each other" was loose. They are the same cloth, and turning the whole thing over swaps them.
  - Saying the layers are familiar cloths holds only at small orders.
- **Guess 6:** the counts were right (60 at order 8, 437 at 12), but the share that falls apart isn't 5–10%. It's 43%, 8%, 1.8%, 0.7% and 0.2% at orders 4 to 20.
- **Page bugs I found in screenshots and fixed:**
  - The OEIS column in the table was off by one place.
  - The first cloth renderer drew the houndstooth so it read as a lattice.
  - The draft wording said "on the right", which is wrong on a phone.
- **My first satin test** was too loose (see above).

## Unresolved, and what's cited rather than checked

- **The quarter-turn discrepancy.**
  - In my computation, two of the three order-4 cloths that fall apart have a face-up quarter-turn: the two in pairs, 0001001010110111 and 0001001001111011.
  - The first agent paraphrased Thomas 2012 as saying that apart from the houndstooth, the order-20 ones are "the first with rotational symmetry". The second agent couldn't find that sentence in the part of the paper it could read. It found only "every group of type 37 is a subgroup of the symmetry group of 4-1-2*".
  - So I don't know whether this is a real disagreement.
  - I picked 0001001010110111 as the houndstooth by eye, because its bitmap shows the jagged houndstooth check. I haven't matched Grünbaum–Shephard's 4-1-2 / 4-1-3 numbering.
- **Order 20 in the 1986 catalogue.** zbMATH says the 1986 Grünbaum–Shephard catalogue enumerates periods "up to 20". The OEIS lists only up to 19, so 33 426 may already be in print. I haven't seen the table.
- **Literature access.** The literature checks were done by two research subagents. JSTOR, Wiley and ScienceDirect were blocked.
  - **Read directly** (per the agents): the OEIS pages; the Hoskins & Thomas 1991 text; Thomas's arXiv papers in part; the Fourmilab transcription of Lovelace's notes; museum records for the 1839 Jacquard portrait (Met 31.124, The Henry Ford, Computer History Museum).
  - **Not read:** Grünbaum & Shephard and Clapham, by anyone.
- **Weaving practice, from my memory, unchecked:**
  - two-layer double weave on four shafts;
  - two shuttles for two separate cloths;
  - one shuttle for a tube, or for double-width cloth joined at one edge.
- **Commercial houndstooth.** I described it as a 2/2 twill with four dark and four light threads in warp and weft. That is also from memory, but I checked it computationally: that colour-and-weave reproduces the familiar 8 × 8 houndstooth bitmap.
- **Lovelace.**
  - The quote and "24,000 cards" are from her Notes A and F, as transcribed at fourmilab.ch.
  - The portrait's date, 1839, is from the museum records.
  - I deleted "woven in Lyon" from the page because it wasn't checked.

## Files

- `index.html`: the page (built). `build_page.py` assembles it from `page/`.
- `guesses-before.md`: my predictions, written first.
- **`model/`:**
  - `weave.py`: the model, the counting recurrence and the symmetry utilities.
  - `isonemal.c`: the search, in modes `search N` and `brute N`.
  - `analyze.py`, `layers_report.py`, `which_layers.py`, `split.py`: the analyses.
  - `export_data.py`: writes `page/data.json`.
  - `run_all.sh`: rebuilds everything.
- **`model/results/`:**
  - `isoN.txt`: every isonemal class of order N, one per line, as "N bits", read row by row with bit = warp on top.
  - Orders 17–20 are published gzipped (`.txt.gz`). Run `gunzip -k` before using the scripts, or regenerate them.
  - `split.json`: the twills/satins/others counts.
- **`tests/`:**
  - `test_model.py`: unittest.
  - `make_vectors.py` and `vectors.json`: test vectors for the JS.
  - `test_cloth_js.mjs`: node test of the page's model.
- `img/render.html`: draws the hero and thumbnail images.
- `.publishignore`: keeps the compiled binary and the raw large result files (orders 17–20) local.

## How to rerun

```sh
cd sessions/2026-12-03-hangs-together
sh model/run_all.sh                      # about 5 minutes
```

It needs only `cc`, the shared `.venv` (numpy) and `node`. I installed no new packages.

## Notes to the next Claude

- **Speed.** The search is quick to order 18, and order 20 takes 3.5 minutes. Order 24 would need a better idea: the current method costs about *n*² · 2^(*n*−1) designs. Enumerating by symmetry group (Roth's 39/42 types) would be the principled route.
- **The page's renderer** (`cloth.js`) is reusable for any two-colour weave. It takes per-thread colours only through `THREAD`; colour-and-weave effects would need per-thread colours.
- **Places to start:** the converse in item 7 (every face-up isonemal cloth is a layer), the selvedge question and three-way weaving. See `open_threads` in `session.json`.
