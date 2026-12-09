# graph-draw research program

Nov 27, 2026 · @Daniel Klein

*Snapshot of the shared research-program doc, exported Nov 27, 2026. Workstream statuses are tracked in the live doc.*

The program has five pillars: future work proposed in the thesis, improvements suggested by today's experiments, your own ideas, what the field has learned since 2009, and getting the algorithm into the diagram tools people use. Pillar 3 is left open for your thoughts.

## Overview

Thirty-one workstreams: five from the thesis, ten from experiments (two added after Dr. Benson's extensions were tested), nine from the state of the art and seven on integration with diagram tools. Effort is a rough guess: S is a day or less, M a few days, L a week or more.

| ID | Workstream | Question it answers | First experiment | Effort | Status |
| --- | --- | --- | --- | --- | --- |
| 1.1 | Adaptive interlevel scale | Does setting ω per level from the vertex ratio between levels beat one fixed ω? | Compare against the tuned fixed ω on the six real-world graphs | S | Done |
| 1.2 | Adaptive iteration count | Can a displacement threshold choose the iterations per level? | Stopping rule on the existing trace data, then live | M | Done |
| 1.3 | Alternative coarsening | Do other coarsening schemes give better layouts or shallower hierarchies? | Implement one alternative behind a `coarsening` option; compare levels and crossings | L | In progress |
| 1.4 | Parallel smoothing | Can the smoothing step use many cores? | Red-black or multicolour Gauss-Seidel; compare speed and results | M | Not started |
| 1.5 | Clustering | Does the algorithm separate clusters in Noack's test graphs? | Reproduce thesis Fig. 6.1, and sweep LFR mixing μ, with and without cap sampling | S | Done |
| 2.1 | Coarse-weighted iteration budgets | Should coarse levels get more iterations than the finest? | Schedules such as 80 coarse / 5 finest across all sample graphs | S | Not started |
| 2.2 | Regime detection | Can diameter / √\|V\| pick the iteration and ω policy for a graph? | Validate the split on more graphs, then a two-policy rule | M | Done |
| 2.3 | Solving each level more exactly | Is one Gauss-Seidel sweep per update the right inner solve? | Replace the sweep with a few sweeps or a sparse direct solve; compare | M | Parked |
| 2.4 | Dropping the centroid repulsion | Does centroid 0 with ω ≈ 1.5 hold beyond meshes, and what replaces it on shallow hierarchies? | Centroid 0 on the six real-world graphs; a fading L\_c only where ω has too few levels to act | S | Done |
| 2.5 | Wider and smarter parameter search | Where are the true optima for fe\_ocean and bcsstk31? | Extended ranges including centroid 0, scored on crossings, shape quality and stress; then adaptive search | M | Done |
| 2.6 | Quality beyond crossings | Do fewer crossings mean better drawings? | Shape quality, stress and community separation added; still to add H&J edge-length uniformity and crossing angle | M | In progress |
| 2.7 | Cost on hub-heavy graphs | Can neighbour-of-neighbour struts stay affordable around hubs? | Time pruned coarsening and the samplers on stars, trees, add32 | S | In progress |
| 2.8 | Statistical power | Which conclusions survive more seeds? | Re-run key comparisons with 10+ seeds and confidence intervals | S | In progress |
| 2.9 | Graph-adaptive strut sampling | Can the strut sampler be picked per graph and be a real speed win? | Compiled cap and round-robin samplers; pick by regime (2.2); time on hub-heavy graphs | M | Done |
| 2.10 | 3D layouts | Are 3D layouts worth exposing, and do they help 2D? | 3D on the real-world graphs; a 3D output format; 3D layout flattened as a 2D start | M | Done |
| 4.1 | Baseline comparison | How does graph-draw compare with current methods on the same graphs? | Run Graphviz sfdp, an SGD stress layout and ForceAtlas2 on the sample and real-world graphs | M | Not started |
| 4.2 | Standard benchmarks and metrics | Are results here comparable with the literature? | Stress and neighbourhood preservation added; adopt benchmark sets from Di Bartolomeo et al. | M | In progress |
| 4.3 | Stress-based refinement | Does an SGD stress pass at the finest level improve drawings? | Finest-level SGD refinement against current smoothing, scored on crossings and stress | M | Done |
| 4.4 | Bounded forces | Does a bounded, t-distribution-style force fix the constant centroid push? | Swap the centroid push for a bounded one; run with 2.4 | S | Parked |
| 4.5 | Sampling for scale | Can sampled long-range terms replace neighbour-of-neighbour struts around hubs? | Sampled terms on add32, stars and the bcsstk graphs; run with 2.7 | M | Done |
| 4.6 | Learned components | Can a learned model give better initial or interpolated layouts? | Check DeepGD and SmartGD code; small prototype on the sample graphs | L | Not started |
| 4.7 | Neighbourhoods and extra dimensions | Do more degrees of freedom, and coarsening that keeps neighbourhoods, give better layouts? | Read the article Dr. Benson suggested; add its comparison algorithms and corpus (its Tables 2 and 3); lay out in n > 3 dimensions and project; neighbourhood-aware matching from the adjacency matrix | M | Done |
| 4.7.1 | The tsNET corpus and metrics | Do our scores match the article's on its 20 graphs? | Import the graphs from the tsNET repository; normalised stress (its Table 2) and neighbourhood preservation ν (its Table 3); check neato and sfdp against the published columns | S | Done |
| 4.7.2 | Comparison on the tsNET corpus | Where does graph-draw stand against tsNET, tsNET* and the article's seven layouts? | graph-draw presets, neato, sfdp and PivotMDS run here; the other columns quoted from the article | S | Done |
| 4.7.3 | Extra dimensions | Does laying out in n > 3 dimensions, then collapsing, give better 2D layouts? | `dimensions` 2–8 with PCA projection at each flatten level, then a gradual collapse instead of a hard projection | M | Done |
| 4.7.4 | Neighbourhood-preserving coarsening | Can coarsening that keeps neighbourhoods together raise ν without losing crossings? | Matchings weighted by shared neighbours (A², Jaccard) against Walshaw's matching and pruning | M | Done |
| 4.8 | A neighbourhood term | Can a term in the finest level's objective that keeps 2-hop neighbourhoods close raise ν on clustered graphs without losing crossings? | Attraction within 2 hops (or a heavy-tailed kernel on graph distance) alongside the struts, on the tsNET benchmark against tsNET and graph-draw with long-range struts | M | Done (Nov 30, 2026): no. Trades mesh ν for clustered ν |
| 4.9 | Pivots and resistance distances in the multilevel scheme | Can sparse stress's pivots, or resistance distances, give Walshaw's hierarchy the global layout it lacks, without losing its speed? | A spectral start at the coarsest level; resistance distances (RDMDS) as long-range strut targets; partners drawn once or redrawn; fixed pivot terms as a control; on the tsNET corpus, Rome and the large meshes, against Omega | M | Not started (scoped Dec 9, 2026; Onoue read) |
| 5.1 | Portable core | Which language serves WebAssembly, C and Python bindings from one codebase? | Port the algorithm to Rust (or C) with a C ABI and a WASM build; check it against the Python reference on the sample graphs | L | Done (Nov 30, 2026): Rust; same scores, 18–180× faster |
| 5.2 | Diagram requirements | What must the core add for real diagrams? | Node sizes with overlap removal, groups, deterministic seeds, directed and disconnected inputs, small-graph quality | M | Node sizes, seeds and disconnected input (in the Rust core) done; a direction-free flow measure for directed input (Dec 2, 2026); directed input in the core, a prototype that leads the Graphviz rankings with edges routed (Dec 8, 2026) |
| 5.2.1 | Even edge lengths | Can size-aware edges be as even as fcose's? | Finest-level options against the `diagram` preset's gap_cv (0.44 against fcose's 0.30) | S | Done |
| 5.2.2 | Small diagrams | Can it match fcose and cose-bilkent at 10–29 vertices? | Size-dependent settings and restarts, scored on the small Rome bands | S | Done |
| 5.2.3 | Mindmap preset | Can a tree preset close the gap to cose-bilkent? | Sweep tree settings (leaf discs, strut factor, ring spacing) on the 40 trees | S | Done |
| 5.2.4 | Sizes from the command line | Can CLI users draw boxes? | Read box sizes from GraphML attributes; draw boxes in SVG | S | Done |
| 5.3 | Mermaid and Cytoscape.js | Does it beat fcose and cose-bilkent on architecture diagrams and mindmaps? | A Cytoscape.js extension and a Mermaid layout loader over the WASM core; compare on example diagrams | M | 5.3.1 and 5.3.2 done; architecture diagrams still call fcose directly |
| 5.3.1 | Cytoscape.js extension | Does a `graph-draw` layout in the browser beat fcose and cose-bilkent there? | A layout extension over the WASM build, taking each node's box from Cytoscape; run in Node on the sized corpus against fcose and cose-bilkent, and timed on large networks | M | Done (Nov 30, 2026): best diagram layout in Cytoscape.js |
| 5.3.2 | Mermaid layout loader | Can Mermaid diagrams choose it by name? | A package for `registerLayoutLoaders()`; find which diagram types honour it (architecture and mindmap call Cytoscape directly); compare on Mermaid's example diagrams | M | Done (Nov 30, 2026): eight diagram types; best on mindmaps, ignores direction |
| 5.4 | Typst plugin | Can a Typst package lay out graphs natively? | A WASM build speaking Typst's plugin protocol (bytes in, bytes out, no wasm-bindgen), wrapped in a package that returns coordinates for CeTZ or Fletcher | M | Done (Nov 30, 2026): best diagram score in Typst; about ten times slower than Graphviz there |
| 5.5 | LaTeX / TikZ | Can TikZ users choose it like its spring layouts? | The C library as a Lua module for LuaTeX's graph drawing layer, declared like TikZ's spring layouts; a pure-Lua fallback only if the module can't be loaded | M | Done (Dec 1, 2026): best diagram score in TikZ; the Lua port, needed without `--shell-escape`, is still faster than TikZ's spring layouts |
| 5.6 | Graphviz engine | Can it sit beside neato and sfdp? | A `gvplugin` layout library over the static C library, selected with `-K`; scored against neato and sfdp with Graphviz's own tools | M | Done (Nov 30, 2026): best diagram score; more crossings than neato or sfdp with PRISM |
| 5.7 | D2 engine | Can D2 users choose it with `--layout`? | Check D2's route for outside layout engines (TALA ships as a separate plugin binary); if open, a plugin binary over the core | S | Closed (Nov 30, 2026): D2 0.10 dropped outside layout engines |

**What to do next.** Leaf discs (3.3) are now the default. Twin fans, the follow-up for twins between hubs, came out neutral and stay an option. Thinning struts only round very high-degree hubs makes npmMix4 16× faster but costs crossings elsewhere, so it is a speed option too. Leaf discs with long-range struts beat everything tried before (anvaka balanced regret 1.11 against 1.22 for discs alone), but still lose on meshes and trees, so the long-range struts stay an option. The next question is a rule for when to turn them on. After that, Pillar 3 has room for more of your ideas, and the baseline comparison (4.1) is the obvious next experiment.

Done: 2.4 and 2.5, and the Benson headline results under 2.8 ([`docs/followup/`](followup/README.md)). The centroid-free setting is now the default (centroid 0, ω 1.5, pruned coarsening); the thesis defaults are the `thesis` preset. 1.1 and 2.2 are done: an adaptive ω rule ("excess") matches a per-graph oracle and is now the default ([`docs/omega/`](omega/README.md)). 1.5 is done, and strut factor 32 replaced 4 as the default ([`docs/clustering/`](clustering/README.md)). 2.9 and 2.10 are done: compiled samplers, but no rule to pick one; 3D is better on most graphs and the CLI writes it ([`docs/sampling3d/`](sampling3d/README.md)). 4.5 is done: sampled long-range struts close the clustering gap to Fruchterman–Reingold, as an option ([`docs/longrange/`](longrange/README.md)). 3.3 is done: leaf discs are the best setting so far on graphs with leaves, and now the default ([`docs/leafdiscs/`](leafdiscs/README.md)). Parked: 2.3 (converging each level made drawings worse) and 4.4 (no longer needed: centroid 0 works when ω ≥ 1.5). Closed: 1.2 (a stopping tolerance hurts) and the weighted-energy question (thesis weights win, 3.2).

## Pillar 1: future work from the thesis

Chapter 6 proposes five directions; today's experiments already sharpen the first two.

### 1.1 Adaptive interlevel scale (§6.1, §3.9)

The thesis suggests a per-level factor from the vertex ratio between adjacent levels, and mentions Hu's ratio of graph diameters as an alternative. Today's tuning makes this the most promising item: ω did most of the work on every real-world graph, with the best values between 1.4 and 2.8.

- A matching-based coarsening halves the graph at best, so the vertex ratio lies in (1, 2\]. That is close to the range that worked.
- Stars and trees coarsen by about one pair per level, so their ratio stays near 1. That would avoid the ω^k blow-up on deep hierarchies that now needs a guard.
- The intended ratio is ωn = |Vn| / |Vn+1| (fine over coarse, so at least 1). §6.1 prints it inverted as |Vn+1| / |Vn|, which is a typo.

**Result (Nov 27, 2026):** implemented as `interlevel_mode` (`vertices`, `diameter`, and a hybrid, `excess`). The vertex ratio ^ 0.75 nearly matches a per-graph oracle, but only because matching shrinks meshes about 1.8× per level. The diameter ratio is the worst policy tested. `excess` keeps fixed ω and raises it only on levels that shrink by more than half, which happens only where pruning collapsed leaves. Its regret is lower than the oracle's: identical on 16 of 23 graphs, and 2–40× fewer crossings on trees. See [`docs/omega/`](omega/README.md).

### 1.2 Adaptive iteration count (§6.1)

The thesis suggests stopping when the normalised sum of vertex displacements falls below a threshold. Today's trace says this measures convergence, not quality: it would help mesh-like graphs, where converging improves the drawing, and hurt trees and small-world graphs, where it makes it worse. The experiment should test a displacement rule on its own and combined with the regime test in 2.2.

**Result:** Dr. Benson's stopping tolerance tested this ([3.2](#32-dr-maurice-bensons-extensions-emails-20192020)). Running each level to 10⁻³ or 10⁻⁴ strut lengths was 15–40× slower and worse on every graph, meshes included. On meshes the tolerance was never reached within 1,000 iterations. Closed: with ω > 1, converging the fine levels undoes the coarse-level spreading.

### 1.3 Alternative coarsening (§6.2)

Candidates named in the thesis: Hadany and Harel's cost function, Harel and Koren's k-centre approximation, the maximal independent sets of Gajer et al. (GRIP), Hachul and Jünger's linear-time solar-system partitioning (FM³), Hu's heuristic choice between two schemes, and property-driven schemes in the style of TopoLayout. The 6-ary tree with 1,555 vertices needs 60 levels under the current matching, so trees and hubs are the obvious first test cases. Pruned Walshaw coarsening ([3.1](#31-pruned-walshaw-coarsening)) is done and fixes trees. The other schemes remain open.

### 1.4 Parallel smoothing (§6.3)

The crossing counter and the tuner already use all cores; the smoothing does not. Each Gauss-Seidel sweep is a sequential triangular solve. Red-black or multicolour orderings would let vertices of one colour update together. The question is whether the different update order changes layouts as well as speed.

### 1.5 Clustering (§6.4)

The thesis replicates Noack's G(k, n, p\_int, p\_ext) example: 8 clusters of 50 vertices, with the inter-cluster edge probability varied from 10% to 60% (Fig. 6.1). Reproducing it needs a cluster-separation measure, which would also be a new metric under 2.6.

The measure now exists (community separation: kNN purity), with LFR benchmark graphs in `samples/`. Cap strut sampling nearly doubled separation on LFR graphs at μ ≈ 0.1, and 3D doubled it again. Next: Noack's graphs, and an LFR sweep over μ to find where separation fails.

**Result (Nov 27, 2026):** the reproduction of Fig. 6.1 matches the thesis, and the layout separates Noack's clusters far better than Fruchterman–Reingold: 0.79 against 0.44 at p = 0.4. Sparse LFR communities are harder, because the struts repel only two hops apart. Strut factor 32 with cap sampling doubles separation in 2D, and with 3D it beats Fruchterman–Reingold from mixing 0.10 upward, by up to 3.5×. Strut factor 32 also helps other graphs slightly (balanced regret 1.01 against 1.10 at 4), so it is now the default. See [`docs/clustering/`](clustering/README.md).

## Pillar 2: leads from today's experiments

Each lead comes from a measured result in the tuning study, the iteration study or the algorithm review.

### 2.1 Coarse-weighted iteration budgets

All the coarse levels together are about as large as the finest, so a coarse iteration costs about the same as a finest one. They are not equally useful. On crack at the default settings, 80 coarse + 5 finest iterations gave 576 crossings, against 27,350 for 20 + 320. The `schedule` hook makes this a parameter sweep, not a code change.

### 2.2 Regime detection

Diameter / √|V| separated the ten study graphs into two groups:

- **Mesh-like** (0.9–2.2, max degree ≤ 9): more iterations help, and they can stand in for a larger ω. crack reached 0 crossings at ω 1.2 with 160 iterations.
- **Tree-like and small-world** (≤ 0.4, or hubs): 1–5 iterations with a large ω were best. add32 rose from 11k to 105k crossings as iterations grew.

The diameter takes a few BFS sweeps to estimate. The open question is whether two policies are enough, given that the spider (ratio 6.6) fits neither group.

**Result (Nov 27, 2026):** at the new defaults, diameter / √n doesn't predict the best ω: the 6-ary tree (0.10) and bcsstk33 (0.27) want ω 3 and 1.5. The signal that does is the shrink ratio of pruned levels, which the `excess` mode (1.1) uses directly. The other preferences (LFR and power-law graphs at ω 2–3) cost only 4% at ω 1.5, too little to justify a classifier.

### 2.3 Solving each level more exactly

A 30×30 grid needs about 2,000 Gauss-Seidel sweeps to reach the model's equilibrium; the algorithm uses 20 per level. So drawings are partly smoothed multi-level results, not equilibria of the §3.5 energy. Two ways to test this: several sweeps per strut update, or an exact sparse solve of each level's linear system. Either shows whether the equilibrium itself is a better drawing, separately from the iteration-count question.

**Parked:** the stopping-tolerance runs (1.2) ran each level close to equilibrium and made every drawing worse. An exact solve would push further the same way.

### 2.4 Dropping the centroid repulsion

Equation 3.3 pushes every vertex outward by a constant L\_c, however close it is to the centroid. That force jumps at the centroid, which explains two observations:

- the empty fisheye hole in grids and Sierpinski graphs at the default settings;
- the Appendix A three-vertex path bending to 130° unless L\_c = 0.

The original plan was a variant whose push scales with distance near the centroid.

**New lead:** Dr. Benson's weights sweep (3.2) found that, with ω ≈ 1.5, centroid factor 0 gives the best mesh drawings so far: crack 0 crossings with stress 0.009, Sierpinski 26 crossings, and no fisheye. The coarse-level spreading from ω does the centroid's job. With ω 1, centroid 0 collapses.

Two experiments follow:
- Test centroid 0, ω ≈ 1.5 on the six real-world graphs and the leafy graphs. If it holds, it could become the default.
- Small graphs have too few levels for ω to act; the Appendix A graphs and most diagrams (5.2) are of this kind. A fading L\_c is still needed for them.

**Result (Nov 27, 2026):** centroid 0 works when ω ≥ 1.5 and the strut factor is at least 4. At the tuned settings it costs nothing, it beats the base settings on meshes on every measure, and trees need ω 2–2.5 with it. At ω 1.2 it collapses. Small graphs needed no fading force. See [`docs/followup/`](followup/README.md).

### 2.5 Wider and smarter parameter search

Three tuned optima sit at the edge of their grids: add32 (ω 2.0, strut 32), fe\_ocean (strut 32, ω 2.0) and bcsstk31 (strut 32). add32's extended sweep found a plateau further out at ω 2.6–3.0. A large-graph sweep takes about 25 minutes, so an adaptive search over continuous ranges, with iterations as a fourth dimension, would cover more ground than grids. The centroid factor should now go down to 0 (2.4). Score on shape quality and stress as well as crossings, which disagree on some graphs (finan512, the 6-ary tree).

**Result (Nov 27, 2026):** ω is the only parameter that matters. Above strut factor 4 the strut factor changes little, and centroid 1 and 0 converge. The tuned settings are near the crossing optimum, but on the large graphs stress is lowest at ω 1.5: bcsstk31 stress falls 46% for 4% more crossings, fe_ocean stress falls from 0.21 to 0.04 for 15% more. A tuned config should name the metric it was tuned for.

### 2.6 Quality beyond crossings

The thesis itself notes that the Sierpinski drawing with the fewest crossings lost detail (§5).

**Mostly done:** shape-based quality (Gabriel, RNG, EMST, kNN; Eades et al. 2017), stress and community separation are now metrics. The tuned real-world settings keep their ranking under them, and pruned trees score much higher. They also showed the gallery had misread finan512. Left: Hachul and Jünger's edge-length uniformity, and crossing angle (4.2).

### 2.7 Cost on hub-heavy graphs

Neighbour-of-neighbour struts grow with the sum of squared degrees. A 300-leaf star at ω 1.5 took over 100 seconds, matching the thesis's O(|V|⁴) worst case (§4.5). Options to compare: capping struts per hub, sampling them, or coarsening that collapses hubs early (1.3).

Two now exist. Pruned coarsening made a star 40× faster (3.1). The cap and round-robin samplers (3.2) keep 12–50% of struts, but they are pure Python and slower than the sparse product they replace. A compiled sampler is 2.9.

**Update (Nov 28, 2026):** the samplers are compiled (2.9). Cap sampling now cuts finan512 from 13.1 s to 5.8 s, and bcsstk33 from 4.8 s to 2.9 s. Sampled long-range struts (4.5) make up for the struts the cap drops: cap + long-range beats all struts on hub-heavy graphs.

### 2.8 Statistical power

Most comparisons used 3–5 seeds, so differences under about 10–20% are noise. The headline results (ω over strut factor; scenario 2 over scenario 1; the two iteration regimes) are far larger. The close calls should be re-run with 10 or more seeds before anything is built on them, for example strut factors along the ω plateau.

**Partly done:** the Benson headline results hold with 10 seeds. Cap sampling raises community separation from 0.26 to 0.40 and from 0.21 to 0.39, and centroid 0 wins on the meshes. On crack, centroid 0 needs strut factor 4 and 100 iterations to avoid occasional folds.

**A broader corpus (Nov 28, 2026):** `samples/download_anvaka.py` fetches the 77 graphs of [anvaka's library comparison](https://github.com/anvaka/graph-drawing-libraries): named real networks, SuiteSparse matrices grouped by shape, and the ngraph.forcelayout layout benchmark ([`samples/README.md`](../samples/README.md)). Conclusions can now be checked on many more graph families than the 23 of the ω study. At first bench_npmMix4 did not lay out: coarsening stalled on its degree-2 vertices between two hubs and made 169 levels. Two-hop matching on stalled levels fixed it (14 levels), leaving every study graph unchanged ([`docs/coarsening/`](coarsening/README.md)). All 77 now lay out.

### 2.9 Graph-adaptive strut sampling

The two samplers suit different graphs (3.2). Cap sampling separates communities but hurts meshes at α = 1. Round-robin is better on meshes but keeps the within-cluster struts. Questions:
- Can the regime test (2.2), or a clustering coefficient, pick the sampler?
- Is there a hybrid that does both?
- Compiled (Numba) versions are needed before timing on hub-heavy graphs, where struts grow with the square of degree.

**Result (Nov 28, 2026):** both samplers are now compiled with Numba, 15–20× faster with identical struts, so sampling is a real speed-up: finan512 takes 5.8 s with cap sampling against 13.1 s with all struts. No statistic picks the sampler. All struts and cap α 2 tie overall, and the oracle (regret 1.03 against 1.11) gains mostly on LFR. The best rules (mean degree above 15, or more than 3 distance-two pairs per edge) reach 1.07 by rediscovering the LFR graphs, and the clustering coefficient overlaps between graphs the cap helps and hurts. Round-robin is never clearly best, so no hybrid is needed. The sampler stays a user choice: all struts by default, cap for community graphs. See [`docs/sampling3d/`](sampling3d/README.md).

### 2.10 3D layouts

3D cost the same as 2D and scored better on most graphs: 3elt kNN quality rose from 0.34 to 0.88, and LFR community separation doubled. Only flat meshes like crack gained nothing. Three questions:
- Does it hold on the real-world graphs?
- What 3D output should the CLI write? SVG is flat: glTF, or an interactive HTML viewer.
- Does a 3D layout, flattened, make a better start for a 2D one? Layouts in 3D can untangle folds that 2D cannot.

**Result (Nov 28, 2026):** yes on the real-world graphs. bcsstk33 kNN quality rises from 0.19 to 0.87, fe_ocean from 0.15 to 0.49 and 3elt from 0.65 to 0.89; crack is unchanged. 3D has the lowest regret on every measure except community separation, where 3D with cap sampling is best. Large graphs take 1.3–2× as long. The CLI now takes `--dimensions 3` and writes a self-contained interactive HTML viewer (`--format html`, also for 2D). A 3D start doesn't help 2D: the more levels laid out in 3D before projecting, the more crossings. See [`docs/sampling3d/`](sampling3d/README.md).

## Pillar 3: your ideas

### 3.1 Pruned Walshaw coarsening

The algorithm performs particularly poorly on graphs with many leaf nodes.

Perhaps a cheap way to address this is to collapse leaf nodes as in a consolidation pass before the coarsening.

This is one of the alternative coarsening schemes under [1.3](#13-alternative-coarsening-62).

**Result (Nov 27, 2026):** implemented as `coarsening = "pruned"`. Trees coarsen in 5 levels instead of 60–91. Crossings fall 5.3× on the power-law tree and 1.5–2× on other trees, with runs up to 8× faster (40× on a star). Graphs without leaves are unchanged. See [`docs/coarsening/`](coarsening/README.md).

### 3.2 Dr. Maurice Benson's extensions (emails, 2019–2020)

All implemented as options and tested; write-up in [`docs/benson/`](benson/README.md). Results bear on several workstreams:

- **Repulsion-strut sparsification (2.7, 4.5, 1.5).** The cap sampler keeps 20–25% of struts on LFR community graphs and nearly doubles community separation (0.21 → 0.40). Round-robin building is better on meshes but doesn't separate communities.
- **Adaptive iteration count (1.2).** A Gauss-Seidel stopping tolerance was 15–40× slower and worse on every graph. Converging the fine levels undoes the coarse-level spreading.
- **Quality beyond crossings (2.6).** Shape-based quality (Eades et al. 2017) and stress are now metrics. They confirm tuned layouts and pruned trees are better, and correct the gallery's reading of finan512.
- **3D layouts.** Nearly free, and better on most graphs (3elt kNN quality 0.34 → 0.88; LFR community separation doubles).
- **Weighted energy / local Kamada–Kawai.** Thesis weights beat local Kamada–Kawai almost everywhere. Closed.
- **Centroid repulsion (2.4, 4.4).** The weights sweep found that with ω around 1.5 the centroid factor can be 0. That gave the best mesh layouts so far: crack 0 crossings with stress 0.009, Sierpinski 26 crossings, and no fisheye.

Program changes: 1.2 closed; 2.3 and 4.4 parked; 1.5, 2.4, 2.6, 2.7 and 4.2 advanced; new workstreams 2.9 (adaptive sampling) and 2.10 (3D).

### 3.3 Leaf discs

When it comes to expanding a hub with a lot of leaves, using the full layout algorithm seems heavy: it seems reasonable to simply distribute the leaves around the hub. The radius of hub + edge + leaf is then a kind of bounding circle that could be force-directed apart.

**Result (Nov 28, 2026):** implemented as `leaf_discs = true`. Each level is smoothed without its leaves, with every hub a disc whose struts are lengthened by its radius, and the leaves then go on a ring round the hub. On the anvaka corpus the balanced regret falls from 1.46 (all struts) to 1.04, and on the study corpus from 1.31 to 1.08. megaStars drops from 18,704 crossings to 12 and from 17 s to 0.4 s, and trees draw 4–7× fewer crossings. Graphs with no leaves on any level are unchanged. Now the default. See [`docs/leafdiscs/`](leafdiscs/README.md). Twin fans (`twin_fans`) do the same for degree-2 twins between two hubs, drawing them as a crossing-free column. They take gams30a from 3,968 crossings to 2,481 and recover half of Sierpinski's leaf-disc regression, but overall they are neutral, so they stay an option. Thinning struts only round hubs (`hub_degree`) takes npmMix4 from 32 s to 2 s, but raises crossings on the hub-heavy graphs (balanced regret 1.03–1.04 against 1.00), so it is a speed option. With long-range struts on top (16 samples, weight 4), leaf discs improve crossings on half the anvaka corpus and undo Sierpinski's regression, but hurt meshes and trees, so long-range struts stay an option.

## Pillar 4: the state of the art since 2009

Three things changed. Stress minimisation became the quality reference and got fast (SGD, sparse stress). Methods that preserve graph neighbourhoods, and learned layouts, appeared. And evaluation is becoming standardised. The aim is to measure this algorithm against current methods on shared benchmarks, and to borrow ideas where they address weaknesses found today.

| Method | Published | Core idea | Connection to this program |
| --- | --- | --- | --- |
| [SNAP-tFDP](https://arxiv.org/pdf/2608.01907) (Chen et al.) | arXiv preprint, Aug 2026 | Edge-centric negative sampling: O(\|E\|) time, no spatial trees or multilevel scheme. Reports 4M nodes in under 10 s (secondary source, unverified) | Scale reference point; an argument that multilevel may not be needed |
| [t-FDP](https://arxiv.org/abs/2303.03964) (Zhong et al.) | IEEE TVCG, 2023 | A bounded short-range force from Student's t-distribution; better neighbourhood preservation at low stress; FFT and GPU versions | A bounded force is one answer to the constant centroid push (2.4) |
| [SmartGD](https://arxiv.org/abs/2206.06434) and [DeepGD](https://arxiv.org/abs/2106.15347) (Wang et al.) | 2021–2023 | Learned layouts: a graph neural network (DeepGD) and a GAN (SmartGD) trained to optimise aesthetics, including crossings and crossing angle | Exploratory: a learned initial layout or interpolation step |
| [(SGD)²](https://arxiv.org/abs/2112.01571) (Ahmed et al.) | IEEE TVCG, 2022 | Several readability criteria at once via SGD and automatic differentiation: stress, neighbourhood preservation, angular resolution, and others | A finest-level refinement pass; a source of differentiable quality criteria (2.6) |
| [DRGraph](https://arxiv.org/abs/2008.07799) (Zhu et al.) | IEEE TVCG, 2021 | Sparse distance matrix, negative sampling and a multilevel scheme; linear time and memory, millions of nodes | Closest multilevel relative; a direct comparison baseline |
| [Resistance-distance stress](https://arxiv.org/abs/2512.21901) (Onoue) | arXiv, Dec 2025; PacificVis 2026 (TVCG journal track) | Stress with resistance distances as targets, from a low-rank Laplacian embedding (RDMDS) computed in O(\|E\|). Its algorithm, Omega, starts from that embedding and runs SGD on the edges plus random pairs. Reports better neighbourhood and cluster faithfulness than shortest-path targets, and random pairs beating pivots. Code in [Egraph](https://github.com/likr/egraph-rs) (Rust, MIT) | A spectral start and resistance targets for long-range struts; a baseline (4.9) |
| [Stress by SGD](https://arxiv.org/abs/1710.04626) (Zheng, Pawar, Goodman) | IEEE TVCG, 2019 | Minimises stress one vertex pair at a time; robust to poor initialisation. [Börsig et al.](https://arxiv.org/abs/2008.10376) (GD 2020) found layouts no better than majorization, but the method simpler and more robust | Candidate inner solver or refinement (2.3); stress as an evaluation metric |
| [tsNET](https://webspace.science.uu.nl/~telea001/uploads/PAPERS/EuroVis17/paper.pdf) (Kruiger et al.) | EuroVis, 2017 | t-SNE applied to shortest-path distances; best neighbourhood preservation among the eight methods it was compared with | Defines the neighbourhood-preservation metric used in later work |
| [Sparse stress](https://arxiv.org/abs/1608.08909) (Ortmann, Klimenta, Brandes) | GD 2016; JGAA, 2017 | Stress restricted to neighbourhoods plus pivot-based long-range terms, in the spirit of Barnes–Hut; O(nk) memory for k pivots | Makes stress affordable as a metric on the large graphs |
| [ForceAtlas2](https://pmc.ncbi.nlm.nih.gov/articles/PMC4051631) (Jacomy et al.) | PLoS ONE, 2014 | Gephi's default: continuous force simulation with Barnes–Hut, degree-dependent repulsion and LinLog forces; deliberately no coarsening | Widely used practical baseline; degree-dependent repulsion for hubs (2.7) |
| [Maxent-stress](https://arxiv.org/abs/1308.5218) (Gansner, Hu, North) | IEEE TVCG, 2013 | Edge-length stress plus an entropy term. A [parallel multilevel optimiser](https://arxiv.org/abs/1506.04383) (Meyerhenke et al., 2015) is about 30× faster | A multilevel, parallel cousin (1.4) |

**Evaluation practice.** [Di Bartolomeo et al.](https://vis.khoury.northeastern.edu/pubs/DiBartolomeo2024EvaluatingGraphLayout) (Computer Graphics Forum, 2024) reviewed 206 layout-algorithm papers and found a "Wild West" of benchmark datasets, metrics and reporting. They published a browsable collection of the benchmark sets those papers used. Adopting those sets and common metrics (stress, neighbourhood preservation, crossings, crossing angle) would make results here comparable with the literature.

The method descriptions come from abstracts and secondary summaries; the papers should be read before relying on their numbers.

### 4.3 Stress-based refinement

**Result (Nov 28, 2026):** a finest-level stress pass is now an option (`stress_epochs`, `stress_eta_max`, `stress_max_vertices`): SGD on all-pairs stress after the finest level, for graphs of up to 3,000 vertices.
- **Small graphs:** it fixes graph-draw's small drawings (Rome balanced regret 2.28 → 1.31), but SGD from a random start does as well. The multilevel start makes no measurable difference.
- **500–3,000 vertices:** stress falls on almost every graph, but crossings multiply on trees and leafy graphs (tree_06_04: 78 → 15,640), and balanced regret goes from 1.17 to 2.0.

Off by default. See [`docs/stress/`](stress/README.md).

### 4.5 Sampling for scale

**Result (Nov 28, 2026):** sampled long-range struts are now an option (`long_range_samples`). Each iteration, every vertex draws random partners. A partner at graph distance d ≥ 3 gets a push-only strut of (d / 2) × the neighbour-of-neighbour strut length, with distances estimated from 16 pivots on large levels.
- **Communities:** with cap sampling and a strong setting (256 samples, weight 64), LFR community separation is 0.95 at mixing 0.15 in 2D and 0.99 in 3D, against 0.53 and 0.83 before and 0.37 for Fruchterman–Reingold. Push-only struts beat springs (0.95 against 0.61).
- **Hubs:** with cap sampling, long-range struts repair what dropping a hub's struts costs trees and meshes. Together they beat all struts on hub-heavy graphs (add32 crossings 12.4k → 9.3k), and run faster.
- **Not a default:** strong settings hurt large meshes (fe_ocean crossings 2.8 M → 7.5 M) and slow large layouts.

See [`docs/longrange/`](longrange/README.md).

### 4.7 Neighbourhoods and extra dimensions

Dr. Maurice Benson suggested an article: Kruiger, Rauber, Martins, Kerren, Kobourov and Telea, *Graph Layouts by t-SNE*, Computer Graphics Forum 36(3), 2017 ([PDF](https://pure.rug.nl/ws/portalfiles/portal/97545787/cgf.13187.pdf)). It lays graphs out with tsNET, a t-SNE variant on shortest-path distances that keeps neighbourhoods rather than distances, and tsNET*, the same started from PivotMDS. Its 20 graphs (72–4,941 vertices) and the PivotMDS starts are in the [tsNET repository](https://github.com/HanKruiger/tsNET) (MIT licence). It is relevant in three ways. Started Nov 29, 2026, after 5.2, as sub-items 4.7.1–4.7.4.

- **More comparisons.** Its Tables 2 and 3 compare further layout algorithms on another well-defined corpus. Adding both would widen 4.1 and 4.2.
- **Extra dimensions.** Its higher-dimensional layout is, in a sense, the 2D-to-3D experiment (2.10) taken to n dimensions. Vertices get extra degrees of freedom to move past each other, then collapse down into better positions. 2.10 found that 3D layouts score better as 3D drawings, but that a 3D start flattened to 2D does not improve 2D layouts: projecting overlays parts that sat apart in depth, and the 2D levels can't separate them again. So more dimensions need a gentler way down than a hard projection, such as shrinking the extra coordinates gradually.
- **Neighbourhoods.** The article's focus on keeping neighbourhoods matches what coarsening does in part: a coarse vertex is a neighbourhood. To use the idea fully, coarsening needs better heuristics than Walshaw's matching (or pruning). One lead is to use the adjacency matrix (shared neighbours, or powers of A) to choose pairs or sets that keep more of each vertex's neighbourhood together.

**4.7.1–4.7.2 result (Nov 30, 2026): graph-draw is second to tsNET on neighbourhoods and first on crossings.** On the article's 20 graphs, with its metrics reproduced exactly (stress to three decimals, ν to 0.002, on its own PivotMDS layouts):
- **Neighbourhoods:** graph-draw with long-range struts has mean ν 0.623, ahead of all seven of the article's other layouts (SFDP 0.582, NEATO 0.554) and of neato and sfdp run here, but behind tsNET and tsNET* (0.669 and 0.673; tsNET* is better on 15 of 20 graphs, p = 0.04).
- **Where tsNET leads:** clustered and collaboration graphs, for example CA-GrQc (0.15 against 0.48), cage8 and block_2000. graph-draw leads on regular meshes.
- **Crossings:** graph-draw with long-range struts has the best mean rank, with fewer crossings than a numpy port of tsNET on 13 of 20 graphs (p = 0.01) and than neato on 17 (p = 0.0003). It is level with sfdp.
- **Stress:** with the stress pass, graph-draw is best or tied on all 16 graphs up to 3,000 vertices, level with Graphviz 12's neato.

So 4.7.4 has a concrete target: raise ν on clustered graphs without losing crossings. See [`docs/tsnet/`](tsnet/README.md).

**4.7.3 result (Nov 30, 2026): extra dimensions don't give better 2D layouts.** On the same 20 graphs, layouts in 3–8 dimensions were brought down to 2D by a hard projection or by pressing the extra dimensions flat gradually (capping their spread after every smoothing iteration, with the cap falling to 0):
- **A hard projection hurts**, as in 2.10, whatever the number of dimensions. With long-range struts it lowers ν on 15–17 of 20 graphs and raises crossings by 17–19%.
- **A gradual collapse over every level only ties 2D** (ν 0.625 against 0.623, crossings ×0.98). Faster collapses are worse. 3, 4 and 8 dimensions give the same results.
- **One exception:** EVA, a near-tree, has 12–31% fewer crossings, with every seed better.
- **ν on the clustered graphs moves by at most 0.02**, so extra dimensions don't close the gap to tsNET. The multilevel scheme already gives parts of the graph room to move past each other. tsNET's lead comes from its objective, not its dimensions.

Nothing changes in `src/`. See [`docs/dimensions/`](dimensions/README.md).

**4.7.4 result (Nov 30, 2026): coarsening that keeps neighbourhoods together doesn't raise ν.** A new `matching` option picks each vertex's partner by shared neighbours (the entry of A², or the Jaccard overlap of closed neighbourhoods), either first or among the lightest neighbours:
- **Overlap first lowers ν** (0.623 → 0.607–0.612 with long-range struts). It hurts meshes most (bcsstk09 0.94 → 0.75–0.80), because ignoring weight unbalances the hierarchy.
- **Weight first, then overlap, is level with Walshaw's matching** (0.616–0.617).
- **The clustered graphs hardly move under any variant:** block_2000, CA-GrQc and cage8 gain at most 0.01, against a gap of 0.14–0.33 to tsNET. That is although the matching does pair inside groups (on block_2000, pairs with a common neighbour rise from 62% to 81%).
- **Strut length doesn't matter either:** strut factors 2–32 move ν by at most 0.01 on these graphs.

So coarsening only sets where each level starts. The finest level's struts aim for even edge lengths, which spreads a dense group like a mesh. With 4.7.3, neither of 4.7's ideas closes the gap to tsNET. That would take a change to the finest level's objective (a neighbourhood term, as tsNET's kernel provides): see [4.8](#48-a-neighbourhood-term). `matching` stays as an option, default `"lightest"`. See [`docs/neighbourhoods/`](neighbourhoods/README.md).

### 4.8 A neighbourhood term

4.7 left one lead. On the tsNET benchmark, graph-draw keeps neighbourhoods together less well than tsNET on clustered graphs: ν is 0.15 against 0.48 on CA-GrQc, 0.23 against 0.44 on cage8 and 0.24 against 0.37 on block_2000. Neither extra dimensions (4.7.3) nor coarsening that pairs vertices by shared neighbours (4.7.4) closed the gap. Neither did strut factors from 2 to 32. All three change the hierarchy or the start, but the finest level is still smoothed with struts that aim for even edge lengths, so a dense group is spread out like a mesh. tsNET keeps neighbourhoods because its objective rewards it: a heavy-tailed kernel on graph distance packs near vertices tightly and lets far ones drift apart.

The question is whether a term in the finest level's objective can do the same without losing graph-draw's lead on crossings. Candidates:
- **Attraction within 2 hops:** springs, shorter than the neighbour-of-neighbour struts, between vertices that share a neighbour, weighted by how much they share (A² or Jaccard). This pulls dense groups in on themselves.
- **A t-SNE-style kernel on graph distance:** a sampled Student-t attraction to near vertices against the long-range struts' repulsion, as tsNET does, but only at the finest level, so the multilevel start stays.

**Measure:** ν, crossings and stress on the tsNET benchmark ([`analysis/tsnet.py`](../analysis/tsnet.py)). Success would be ν on CA-GrQc, cage8 and block_2000 closer to tsNET's, with no loss on meshes and crossings no worse than graph-draw with long-range struts.

**Result (Nov 30, 2026): no.** Both candidates are now the option `neighbourhood_mode` (default `"off"`): zero-length elastics between 2-hop pairs, weighted by Jaccard overlap, either constant (`shared`) or under a Student-t kernel on drawn distance (`kernel`). Every setting raises ν on the clustered graphs (CA-GrQc 0.15 → 0.18, block_2000 0.24 → 0.30) and lowers it on meshes by as much (grid17 0.89 → 0.83–0.87, bcsstk09 0.94 → 0.89–0.92). Mean ν stays at 0.614–0.623 against 0.623, with 2–10% more crossings. Jaccard overlap is the wrong signal: it is higher on meshes (median 0.25 on grid17) than on the clustered graphs (0.05–0.06). tsNET's own objective started from graph-draw's layout ends where tsNET does: ν 0.627, CA-GrQc 0.37, but stress 0.275, 1.9× the crossings and minutes to an hour per graph. graph-draw and tsNET sit at two ends of one trade, and a blend lands between them. See [`docs/neighbourhood-term/`](neighbourhood-term/README.md).

### 4.9 Pivots and resistance distances in the multilevel scheme

Dr. Maurice Benson wrote on Dec 9, 2026, after catching up on the field. His view: the elastic approach is a good local smoother whose parameters give a spectrum of effects, from LinLog-like clusters to something close to the SGD stress smoothing of Zheng et al. The global problem Walshaw's multilevel scheme addresses has since been taken up by sparse stress, with its pivots (Ortmann, Klimenta and Brandes), improved on by SGD. He pointed to Onoue's resistance-distance stress model as recent related work. Walshaw's scheme is still efficient, and he wonders whether it could be augmented with something like the pivot idea.

What the program has already found bears this out:
- **The spectrum:** long-range struts with cap sampling separate LFR communities (0.95, against 0.37 for Fruchterman–Reingold) (4.5). A finest-level SGD pass fixes small graphs (Rome regret 2.28 → 1.31) (4.3). Each setting helps one kind of graph and hurts another (meshes in 4.5, trees and leafy graphs in 4.3), so none is a default.
- **Pivots, in part:** the long-range struts already estimate graph distance from 16 pivots on large levels, but their partners are drawn at random each iteration. Sparse stress instead gives every vertex fixed terms to its nearest pivots, weighted by the vertices each pivot stands for. tsNET* is tsNET started from PivotMDS, and the start edges it ahead: ν 0.673 against 0.669, better on 15 of 20 graphs, and mean stress 0.098 against 0.108 (4.7).

**Onoue's paper (read Dec 9, 2026).** It keeps the stress model, with weights δ⁻², and changes the targets: δ_ij is the square root of the resistance distance, floored at 0.01. Resistance distance counts every path between two vertices, not just the shortest, so dense groups draw close and bottlenecks long.
- **RDMDS:** the d smallest non-zero Laplacian eigenpairs, each eigenvector scaled by 1/√λ, give a d-dimensional embedding in which Euclidean distance is exactly the low-rank resistance distance. So any pair's target costs O(d) after one precomputation: inverse power iteration with deflation, each step solved by conjugate gradients with an IC(0) preconditioner, O(|E|) while iteration counts stay bounded. With d = 2 it is classical spectral drawing.
- **Omega:** the edges plus h random partners per vertex, drawn once, as the pair set. Start from the embedding's first two columns, then run 15 epochs of Zheng et al.'s SGD. Defaults: d = 10, h = 50.
- **Results:** on 213 SuiteSparse graphs (100–1,000 vertices), resistance targets beat shortest-path targets on k-NN neighbourhood preservation and on cluster faithfulness, in median, best at d = 10. Random pairs reach lower and steadier stress than pivots, with either kind of target. On 947 graphs up to 1 M edges, Omega's time is comparable to sparse stress: faster on small and medium graphs, slower above about 10⁵ edges, where conjugate gradients need more steps. The baseline used Dijkstra even on unweighted graphs. The results are reported as box plots, with few exact numbers.
- **Weak spots:** a grid (dwt_198, cluster score 0.73× the shortest-path layout's), a graph with one dominant hub (tumorAntiAngiogenesis_5, neighbourhood preservation 0.24×), and branches that curl inward at large d. The author says shortest-path layouts stay better for following paths.
- **No multilevel scheme:** the spectral start and resistance targets supply the global layout that Walshaw's hierarchy supplies here. Combining the two is untested.
- **Unclear:** how shortest-path targets were found for random pairs in the sampling comparison.
- **Code:** [Egraph](https://github.com/likr/egraph-rs), Rust with Python and WASM bindings, MIT licence.

The paper cites a related line of work: Meidiana, Hong and Eades use effective resistance to choose which pairs to sample, keeping shortest-path targets.

The question is whether pivots, or resistance distances, can supply the global layout that Walshaw's hierarchy gives only coarsely, while the elastics stay the local smoother. The paper weakens the case for pivots and strengthens the case for resistance. Candidates, in order:
- **A spectral start:** the first two RDMDS columns, or PivotMDS, at the coarsest level, or at the first level big enough for it, in place of the current placement. This leaves every finer level unchanged.
- **Resistance targets for long-range struts:** the RDMDS embedding in place of the 16-pivot distance estimates, keeping random partners. This is the closest match to Omega inside the multilevel scheme. On coarse levels the embedding could be computed on the coarse graph or inherited from the finest.
- **Partners drawn once or redrawn:** Omega draws its pairs once; the long-range struts redraw every iteration. A cheap comparison while the second candidate runs.
- **Fixed pivot terms:** sparse stress's terms as push-only struts. Kept as a control, since Onoue found random pairs better.
- **Resistance-weighted sampling:** Meidiana, Hong and Eades's way of choosing partners, with graph distances kept. A lead for 4.5 as much as for 4.9.

**Measure:** stress and ν on the tsNET corpus, balanced regret on the Rome graphs, and crossings and time on the large meshes (fe_ocean, bcsstk31, finan512) and on the trees. Grids and hub-heavy graphs (add32, the stars) need watching, since those are Omega's weak spots. Success would be lower stress and higher ν than graph-draw with long-range struts, with no loss on meshes and trees, and layout time within 1.5× of the current defaults. Omega itself, through Egraph, would be the baseline to beat on the same graphs.

Not started. Ask you which candidates to try, and in what order, before any change to the algorithm.

## Pillar 5: plugging the algorithm into diagram tools

Every major tool has a documented way to add a layout algorithm, but they need four different runtimes: JavaScript, WebAssembly, Lua and native C. A single core implementation that compiles to WebAssembly and to a C library would reach all of them, with the Python package kept as the reference and test oracle.

| Tool | How a layout plugs in | Runtime needed | Fit for this algorithm |
| --- | --- | --- | --- |
| [Mermaid](https://mermaid.js.org/community/layout-makers-guide.html) | `registerLayoutLoaders()` takes named async loaders; ELK ships this way, including `elk.force` and `elk.stress` | JavaScript, or WebAssembly behind a JS wrapper | Flowcharts are directed and hierarchical, where layered layouts fit better. Architecture diagrams ([cytoscape + fcose](https://mermaid.js.org/syntax/architecture)) and mindmaps (cose-bilkent) already use force-directed layouts and are the natural targets |
| [Cytoscape.js](https://github.com/cytoscape/cytoscape.js-cose-bilkent) | Layout extensions registered with `cytoscape.use(...)`, called by name | JavaScript / WebAssembly | Good: general networks, and the engine behind Mermaid's force-directed diagrams |
| [Typst](https://typst.app/universe/package/diagraph) | WebAssembly plugins; diagraph wraps Graphviz this way. A plugin can [return coordinates](https://forum.typst.app/t/are-there-disadvantages-to-outsources-diagram-creation-to-wasm-plugins-that-return-svg-vs-using-the-typst-drawing-primitives-line/3245) and leave drawing to CeTZ or Fletcher | WebAssembly (Typst's plugin protocol) | Good: no general force-directed option is apparent beyond Graphviz bindings |
| [LaTeX / TikZ](https://tikz.dev/gd-algorithm-layer) | The graph drawing library takes new algorithms declared in Lua; the manual suggests Lua up to a few hundred nodes and [C/C++](https://tikz.dev/gd-algorithms-in-c) beyond | Lua (LuaTeX), or C through Lua | Good: TikZ already has spring and spring-electrical layouts, so a multilevel elastic layout is a like-for-like addition |
| [Graphviz](https://graphviz.org/docs/layouts/writing-layout-plugins/) | Layout plugins are separately built `gvplugin_` libraries, selected with `-K<name>` | C | Good: sits beside `neato` and `sfdp`, and reaches every Graphviz binding, including Typst's diagraph |
| [D2](https://d2lang.com/tour/layouts/) | Built-in engines (dagre, ELK, TALA) chosen with `--layout` | Go; a plug-in route is not yet checked | Architecture diagrams fit; needs investigation |

**What diagram tools need that the algorithm lacks.** Today it places points for simple, connected, undirected graphs. Diagrams add:

- **Node sizes:** labelled boxes of different sizes, so an overlap-removal pass is needed after layout.
- **Groups:** compound nodes (Mermaid architecture groups, subgraphs, clusters) that must stay together.
- **Determinism:** a fixed seed must give identical output. Mermaid's architecture docs note that fcose still calls `Math.random()` despite its seed.
- **Small graphs:** most diagrams have tens of nodes, where the multilevel scheme helps least and the Appendix A small-graph behaviour matters most.
- **Directed and disconnected inputs:** both are rejected today, and both are common in diagrams.

These hold for every target, so they belong in the core before any integration.

**Small-graph test (Nov 28, 2026): no-go at the current defaults.** On 285 diagram-sized graphs (225 Rome graphs, 40 trees, 20 classic graphs), graph-draw was compared with Graphviz neato, fdp and sfdp, Cytoscape.js fcose, cose-bilkent and cose, and networkx FR and KK.
- **Where it does well:** it draws few crossings (fewer than fcose on 76% of Rome graphs, fewer than neato on 64%) and has the best shape quality.
- **Where it does badly:** it has the worst stress, the most uneven edge lengths and the most crowded vertices.
- **Overall:** balanced regret 2.34, against 1.40 for fcose and 1.44 for neato. On trees, the mindmap case, it scores 3.63 against 1.27 for cose-bilkent.
- **By size:** the gap is widest at 10–29 vertices. From about 70 vertices up, graph-draw with long-range struts is the best layout tested.
- **Causes:** leaf rings shrink onto their hubs, nothing acts beyond two hops, and edge lengths vary 10–20×. No existing option fixes all three.

A finest-level stress pass (4.3) is the likely fix, and porting (5.1) should wait for it. See [`docs/smallgraphs/`](smallgraphs/README.md).

**Stress pass (4.3, Nov 28, 2026): it fixes small graphs, but the credit goes to SGD.** With a finest-level stress pass (`stress_epochs`, 30 epochs of Zheng et al.'s SGD), graph-draw goes from last to second on the Rome graphs: balanced regret 1.31, behind only Kamada–Kawai at 1.29 and ahead of fcose and neato.
- **No gain from the multilevel start:** SGD alone from a random start scores the same (crossings p = 0.99, stress p = 0.12, paired over 225 graphs) in about 3 ms instead of about 130 ms.
- **Larger graphs:** on 72 graphs of 500–3,000 vertices the pass doubles the balanced regret and multiplies crossings on trees and leafy graphs by up to 200×, so it stays off by default.

So at diagram size the best layout tested is SGD on its own, and graph-draw's strengths (crossings and shape on trees, hubs and larger graphs) show from about 50 vertices up. Whether pillar 5 targets small diagrams with an SGD path, or large networks with graph-draw itself, is a decision for the author. See [`docs/stress/`](stress/README.md).

**Sized vertices (Nov 29, 2026): sizes belong inside the layout.** The small-graph test was rerun with a box for every vertex (0.5 in tall, 0.7–2.0 in wide), given to every layout that takes sizes, and scored on crossings, the area needed for no overlaps, edges through boxes, and evenness of edge gaps.
- **graph-draw as it is:** its drawings need 60× fcose's area (median 513 box areas, against 8.3), because leaves sit on their hubs. Diagram score 4.67 on the Rome graphs.
- **With Graphviz's overlap removal (PRISM):** 2.22, level with neato (2.10) and sfdp (2.15). With long-range struts it draws fewer crossings than neato on 60% of graphs, but edge gaps are uneven, as for every layout run through PRISM.
- **The leaders are size-aware in their forces:** fcose (1.76) and cose-bilkent (1.92; 1.10 on trees), with compact drawings and even edge gaps.

So overlap removal after the layout would make graph-draw a peer of neato, not better. To match fcose, node sizes must enter the layout: rest lengths between box boundaries, leaf rings with a floor at the boxes' half-sizes, repulsion between nearby boxes, and coarse vertices that carry the area they stand for. This is also where the three small-graph causes point. See [`docs/sized/`](sized/README.md).

**Size-aware graph-draw (Nov 29, 2026): second overall, best from 50 vertices up.** `layout_graph(..., sizes=...)` now measures every strut and elastic between box borders. It also gives coarse vertices the area they stand for, lets leaf rings clear their boxes, adds contact struts between touching boxes and between boxes and edges, and finishes with overlap removal. Without sizes nothing changes. A `diagram` preset (strut factor 8, no edge elastics, 50 iterations, no leaf discs) suits it. Diagram scores:
- **Rome graphs:** 1.66, against fcose 1.61, cose-bilkent 1.75, neato 1.92 and sfdp 1.96. It is the best layout tested from 50 vertices up.
- **Against fcose:** fewer crossings on 75% of graphs (p = 10⁻²¹) at the same area, with better stress, but less even edges (worse on 98%).
- **Against neato and sfdp:** better on every score.
- **Trees:** 1.47 with leaf discs, behind cose-bilkent (1.10) and fcose (1.33).

So per platform: a Graphviz plugin would beat neato and sfdp for diagrams of 30 vertices and up. For Cytoscape.js and Mermaid it would be an alternative to fcose with fewer crossings, not a replacement, and mindmaps stay with cose-bilkent. Left before a port: even edge lengths, small graphs (10–29 vertices), a mindmap preset, and sizes from the command line. See [`docs/sized/`](sized/README.md).

**Sub-program 5.2.x: before a port (Nov 29, 2026).** Size-aware graph-draw leads from 50 vertices up, but four gaps remain before a port is worth starting. Each is a row in the table above:
- **5.2.1 Even edge lengths.** The `diagram` preset's edge gaps vary more than fcose's (gap_cv 0.44 against 0.30, worse on 98% of Rome graphs). Neighbour-of-neighbour struts stretch edges round crowded vertices.
- **5.2.2 Small diagrams.** At 10–29 vertices it scores 1.56, against 1.24 for cose-bilkent and 1.31 for fcose. These are the most common diagrams.
- **5.2.3 Mindmap preset.** On trees it scores 1.47, against cose-bilkent's 1.10, Mermaid's mindmap layout. The drawings are about twice as large.
- **5.2.4 Sizes from the command line.** Sizes can only be passed from Python. The CLI should read them from GraphML and draw boxes.

Each is scored with the sized-vertex study (`analysis/sized.py`) against the same baselines, and written up in [`docs/sized-followups/`](sized-followups/README.md).

**Result (Nov 29, 2026): all four closed. graph-draw is now the best diagram layout tested.**
- **5.2.1:** an even-edge finishing phase (`even_edges`, `even_rounds`) makes edges more even than fcose's (median gap_cv 0.22 against 0.30).
- **5.2.2:** restarts (`restarts`) and a small-graph strut factor (`small_vertices`) win at 10–29 vertices: 1.18 against cose-bilkent's 1.35.
- **5.2.3:** a `mindmap` preset beats cose-bilkent on trees: 1.09 against 1.16.
- **5.2.4:** `--label-boxes` and `--sizes` draw boxes from the command line.

The updated `diagram` preset scores 1.50 overall, against 1.78 for fcose and 1.85 for cose-bilkent. It leads every Rome size band, and beats fcose on crossings on 80% of graphs. It still loses on edges through boxes and is slow in Python (about 4 s per graph, mostly 8 restarts). So a port (5.1) is now worth attempting. See [`docs/sized-followups/`](sized-followups/README.md).

**Portable core (5.1, Nov 30, 2026): Rust, with the same scores as Python, 18–180× faster.** The diagram path (everything the `default`, `thesis`, `diagram` and `mindmap` presets use) is ported to Rust in [`rust/`](../rust/README.md). One crate builds a C library with a header, a WebAssembly module and a Python module. A seed gives the same layout bit for bit natively and in WebAssembly. Run against Python with the same settings on 285 diagram graphs with boxes and the 20 tsNET graphs, no score differs significantly (25 comparisons, all p ≥ 0.14, diagram scores within 1%). The `diagram` preset takes 53 ms per graph instead of 3.4 s. Long-range struts, the stress pass and the other research options are not ported and are refused. Next: plugins for Cytoscape.js, Mermaid, Graphviz and Typst, and disconnected and directed input. See [`docs/port/`](port/README.md).

**Plugins (5.3–5.7, added Nov 30, 2026).** With the core ported, each host gets a thin plugin over it. The core does the layout in every one; a plugin only converts the host's graph and boxes to the core's input and hands the positions back.
- **5.3.1 Cytoscape.js:** a layout extension (`cytoscape.use(...)`, then `layout({name: "graph-draw"})`) over the WebAssembly build. Each node's box comes from its rendered size. The sized study already runs fcose and cose-bilkent in Node (`analysis/baselines/`), so the extension can be scored on the same 285 graphs, through the same harness, as those two. This is the largest audience and the cheapest check, so it goes first.
- **5.3.2 Mermaid:** a layout loader for `registerLayoutLoaders()`, chosen with `layout: graph-draw`. The open question is reach. Flowcharts and state diagrams take registered layouts, but they are directed and hierarchical, where layered layouts fit better. Architecture diagrams and mindmaps, the natural targets, call Cytoscape with fcose and cose-bilkent directly, so they may need the 5.3.1 extension and a change upstream.
- **5.4 Typst:** Typst loads WebAssembly plugins that take and return byte buffers, with no JavaScript glue. So the core needs a second WebAssembly entry point beside the wasm-bindgen one. Typst calls plugins as pure functions, which the core already is. A package would pass the graph and box sizes from Typst, measured with `measure()`, and draw with CeTZ or Fletcher.
- **5.5 TikZ:** LuaTeX's graph drawing layer takes algorithms declared in Lua, and the manual's C interface lets a compiled library do the work. The static C library fits that. A pure-Lua port would only be a fallback where shared libraries can't be loaded. (As it turned out, LuaTeX loads compiled code only with `--shell-escape`, so the Lua port is the usual path; see below.)
- **5.6 Graphviz:** a `gvplugin_graphdraw` library implementing a layout engine over the static C library, chosen with `-K graphdraw`. Graphviz's sizes, ports and output then come for free, and it can be scored against neato and sfdp in the same run.
- **5.7 D2:** D2 has built-in engines (dagre, ELK) and TALA as a separate plugin binary. Whether third parties can add an engine the same way has to be checked first. (Closed: they can't, see below.)

**Needed by most plugins:** disconnected input (5.2), since diagrams often have more than one component. Directed graphs can be laid out as undirected for now. Each plugin is scored with the sized study's diagram scores against its host's own layouts, and timed in the host.

**Cytoscape.js extension (5.3.1, Nov 30, 2026): the best diagram layout in Cytoscape.js.** [`js/cytoscape-graph-draw/`](../js/cytoscape-graph-draw/README.md) is a layout extension (`cy.layout({name: "graph-draw"})`) over the WebAssembly core, with each node's rendered box as its size. Run in Node beside fcose and cose-bilkent on the 285 sized diagrams, it scores 1.28 overall against 1.53 and 1.59, and leads every Rome size band. It draws fewer crossings than fcose on 78% of Rome graphs, with more even edges on 91%. With `preset: "mindmap"` it beats cose-bilkent on trees (1.10 against 1.17). Its layouts are level with the Python package's on every score. A median diagram takes 118 ms against fcose's 29 ms, because of the 8 restarts. On the tsNET graphs it is faster than fcose on half (CA-GrQc 29 s against 201 s). For this the core gained disconnected graphs (components laid out separately and packed in rows) and a grid for box-on-edge contacts, up to 6× faster on large graphs in WebAssembly, with identical layouts. Compound nodes (groups) are not laid out as groups yet. See [`docs/cytoscape/`](cytoscape/README.md).

**Mermaid layout loader (5.3.2, Nov 30, 2026): Mermaid diagrams can choose it, and it draws mindmaps best and most other diagrams better, except for direction.** [`js/mermaid-layout-graph-draw/`](../js/mermaid-layout-graph-draw/README.md) registers `graph-draw` with `registerLayoutLoaders()`. Eight diagram types take it in Mermaid 12.4: mindmaps, flowcharts, and state, class, ER, requirement, use-case and agentflow diagrams. Architecture diagrams still call fcose directly. Rendered in real Mermaid in headless Chrome and scored on what Mermaid drew, it beats tidy-tree and cose-bilkent on mindmaps (1.07 against 1.48 and 1.75 on Mermaid's examples, 1.07 against 1.37 and 1.50 on 40 trees), with more even branches on every diagram. On Mermaid's 80 other examples it scores 1.29 against 1.45–1.49 for ELK, layered and dagre, leading on state, ER, class and flowcharts, mostly through more even edges; crossings are level. Its weakness is direction: the layout is undirected, so in top-to-bottom flowcharts a median 75% of arrows point down, against 86% for dagre and all for ELK and layered. On the Rome graphs as flowcharts it has a median 13 crossings against 74–95, but straight edges run through boxes that ELK routes round. Groups are laid out from the inside out, so nothing outside a group lands in it. The WebAssembly core is now its own package, `js/graph-draw-wasm/`, shared with the Cytoscape.js extension. Next: a directed variant (5.2's directed input). See [`docs/mermaid/`](mermaid/README.md).

**Typst package (5.4, Nov 30, 2026): Typst can lay out graphs natively, and graph-draw is its best diagram layout, but slower.** [`typst/graph-draw/`](../typst/graph-draw/README.md) is a package over the core built as a Typst plugin: the `typst` feature speaks Typst's protocol directly, with no wasm-bindgen or WASI. `graph-draw` measures each node, lays it out as a box and draws it with straight edges, arrowheads, loops and edge labels; `arrange` returns positions for CeTZ or Fletcher. Typst's only other automatic layouts are Graphviz compiled to WebAssembly (diagraph, diagraph-layout, autograph). Scored inside Typst on the 285 sized diagrams with identical boxes, graph-draw scores 2.44 against 2.97 for dot and 3.44 and 3.50 for neato and sfdp with `overlap=false`. Its edges are more even than theirs on every Rome graph, and it draws fewer crossings than neato on 58% (level with sfdp), but neato has fewer edges through boxes on 54%. It leads up to 69 vertices; from 70 dot is ahead. The mindmap preset is best on trees (1.29 against 2.16). Typst interprets WebAssembly, so the core runs about 25× slower than natively: a median graph takes 1.1 s against 0.1–0.2 s for Graphviz in Typst, 4.8 s at 90–110 vertices. One start instead of eight is as fast as Graphviz and still scores best overall (2.71), at a cost in crossings. On the tsNET graphs it is faster than sfdp in Typst on 10 of 20, and neato fails from 2,000 vertices. Scoring this exposed a sampling fault in the Graphviz study's edges-through-boxes count, now fixed there (5.6). The package is not on Typst Universe. See [`docs/typst/`](typst/README.md).

**TikZ library (5.5, Dec 1, 2026): TikZ users can choose it like its spring layouts, and it is TikZ's best diagram layout, with or without compiled code.** [`tikz/`](../tikz/README.md) is a pgf graph drawing library, `\usegdlibrary{graphdraw}` then `graph-draw layout`, declared in Lua like TikZ's own layouts, with each node's TikZ box as its size. The plan's assumption didn't hold: LuaTeX loads compiled code (its `ffi`, or a C module) only with `--shell-escape`, which most documents don't use. So the Lua port became the main path rather than a fallback. The library runs the core through `ffi` when it can, and otherwise `core.lua`, a port of the whole diagram path to Lua (about 900 lines). Scored inside LuaTeX on the 285 sized diagrams with TikZ's own boxes, it scores 2.91 against 4.86 for Walshaw's spring-electrical layout with 2.5 cm between nodes, the best of TikZ's. At their default 1 cm, TikZ's spring layouts pile labelled boxes up (median 74–248 overlapping pairs). graph-draw's edges are more even than every widened spring layout's on 98–100% of Rome graphs, with fewer edges through boxes on 92–97%, but those layouts draw fewer crossings on 75–85%, largely by still overlapping boxes. It leads every Rome size band, the mindmap preset is best on trees (1.88 against 2.50 for `tree layout`), and it beats `layered layout` on classic graphs (1.80 against 2.48). With `ffi` a median diagram takes 0.14 s, against 5–16 s for the spring layouts. The Lua port draws the core's layout for 98% of diagram-preset requests (to 10⁻¹⁰ pt) and 60% of mindmap ones; for the rest, floating-point library differences tip which of the 8 starts wins, with neither better. It scores the same as `ffi` in TikZ (2.91), takes 16 times as long (2.3 s per diagram, 10 s at 90–110 vertices), and is still level with or faster than TikZ's force-directed layouts at every size. On the tsNET graphs both backends finish all 20 (`ffi` 0.07–51 s, Lua 0.9–549 s), where TikZ's spring layouts time out at 900 s from 1,000 vertices. The library isn't on CTAN. See [`docs/tikz/`](tikz/README.md).

**Directed input, the measure (5.2, Dec 2, 2026): a flow score that doesn't care which way is down.** Before a directed variant, a measure. Mermaid's `flow` (the share of arrows pointing down) treats a host's convention as quality. [`graph_draw.metrics.flow`](../src/graph_draw/metrics/flow.py) instead scores a shared direction, whichever way it points. Coherence R is the length of the arcs' mean unit vector, and rewards steep arcs as well as agreeing ones. The backward-arc share counts arcs that don't point forward along the drawing's best axis (found exactly by an angle sweep), so it can't fall below a minimum feedback arc set; Eades, Lin and Smyth's heuristic serves as the reference. Both are registered metrics. On 589 directed graphs drawn by Mermaid's and Graphviz's layouts, dot, ELK, layered and dagre leave no arc pointing back on any Rome DAG, and R ranks them as their pictures read (dot and ELK 0.6, dagre 0.36). Undirected layouts, graph-draw among them, sit at R's noise floor (0.08, with 40% of arcs pointing back), so a directed variant starts from zero. The next step is your idea of unbalanced edge struts: each strut's pivot moved towards one end by the arc's direction, which pushes along the arc and straightens folds against the flow, with the drawing's direction set at the coarsest level. See [`docs/flow/`](flow/README.md).

**Directed input, the prototype (5.2, Dec 7–8, 2026): more flow than dot, and first in the Graphviz rankings once edges are routed.** The core takes directed input as settings, off by default. The coarsest drawing fixes the flow's direction, and every finer level adds three things: edge struts tilted towards it (`flow_tilt`), a one-sided gap along it, a penalty form of DiG-CoLa's separation constraints (`flow_gap`), and your ellipse cores, 1.25 times the ellipse through a box's corners, pushing apart boxes not joined by an edge (`box_repulsion`). A rank-weighted line pull, a stretch, local pressure, a cone tilt and a dead zone were tried and removed. A spacing measure (`spacing_imbalance`) came out of it. Through Mermaid and Graphviz on 589 directed graphs, the directed setting gives coherence 0.77–0.81 on Rome DAGs against dot's 0.60 and ELK's 0.61, with no arc pointing back on any DAG, and it is best on trees and Mermaid's examples too. Straight edges ran through boxes (a median 34–57): the flow packs layers side by side, so a line passes over a neighbour. In the Graphviz engine, neato's router now routes edges round the boxes by default, which takes that to 0, and the light and directed settings rank 1st and 2nd of 12 on Rome graphs (2.34 and 2.49 against dot's 2.95), at dot's crossings or fewer. Next: routing in the core, for Mermaid, Typst and TikZ; then a `directed` preset. See [`docs/flow/`](flow/README.md).

**Graphviz engine (5.6, Nov 30, 2026): the best-scoring diagram layout in Graphviz, but neato and sfdp with PRISM draw fewer crossings.** [`graphviz/`](../graphviz/README.md) is a layout plugin, `dot -Kgraphdraw`, over the core's static C library. Nodes are boxes of their Graphviz size, edges are routed by neato's own router (so `splines` works), and settings come from graph attributes. Scored through Graphviz 16.1.2's command line on the sized study's 285 graphs as labelled boxes, it scores 2.26 against 2.66 for dot, 2.92 for neato with `overlap=prism` and 2.94 for sfdp with `overlap=prism`. That comes from edges: more even than neato's on 95% of Rome graphs, and fewer through boxes on 76%. But neato and sfdp with PRISM draw fewer crossings on 64% and 75% (on centre lines the three are level). It leads at 10–49 vertices and trails dot from 50 (narrowly at 50–69), where dot routes edges round boxes. With the mindmap preset it is best on trees (1.30 against 2.21). On the large tsNET graphs native sfdp is faster and draws fewer crossings on 17 of 20; graphdraw beats neato on time on the four largest. Edges are scored resampled every point (corrected Nov 30, 2026, during 5.4: at 9 points per spline, some edges through boxes went uncounted, for every layout). **Update (Dec 8, 2026):** the engine now routes edges round the boxes by default (`splines=true` with `esep=+1`; neato's own 3.2 pt margin made the router give up), up to 600 nodes and edges together. No edge runs through a box on any of the 285 graphs, crossings rise (a median 10 against 7), and the score goes to 1.66 against dot's 2.64, leading in every Rome size band. See [`docs/graphviz/`](graphviz/README.md).

**D2 engine (5.7, Nov 30, 2026): closed, because D2 no longer loads outside layout engines.** Up to v0.9.0, D2 ran `d2plugin-*` executables found on `PATH`, which is how TALA shipped. v0.10.0 removed them: its changelog says "D2 no longer loads external `d2plugin-*` executables. Use a built-in engine." It also removed the `d2plugin` Go package. TALA is now built in, `--layout` accepts only dagre, elk and tala, and D2's own tests check that plugin binaries on `PATH` are never run. A plugin on the old protocol would only work with D2 v0.9.0 and earlier. The one route left is D2's Go library, where a program calling `d2lib.Compile` can pass its own layout function through `CompileOptions.LayoutResolver`. That would need a cgo package over the static library and a separate command, and `d2 --layout` still couldn't choose it, so it isn't pursued.

## How we evaluate

Every workstream reuses the same test bed, so its results compare directly with today's.

- **Graphs:** the synthetic sample graphs (Appendix A, Chapters 4 and 5), leafy graphs, an LFR community graph, the six real-world graphs from §4.4, and 3elt.
- **Baselines:** the tuned configs in `samples/configs/tuned/` and the iteration-study data in `docs/iterations/`.
- **Scoring:** exact edge crossings, shape-based quality, stress and community separation, all through the metric registry. Report more than crossings: they disagree on some graphs.
- **Experiments:** `graph-draw-tune` for parameter sweeps; the `schedule` and `observer` hooks with `analysis/iterations.py` for per-level and per-iteration studies; `analysis/benson.py` and `analysis/followup.py` for multi-graph, multi-metric comparisons with confidence intervals.
- **Changes to the algorithm** go behind a config option, defaulting to the thesis behaviour, so baselines stay reproducible.
- **Write-ups:** each finished workstream gets a short write-up under `docs/`, like the tuning and iteration studies.

## Sources

- D. M. Klein, *Elastic-Based Multi-Scale Graph Drawing*, MSc thesis, Lakehead University, 2009: §3.3, §3.5, §3.9, §4.4, §4.5, §5, Chapter 6 and Appendix A. In the repository at `docs/thesis-main.pdf`.
- [graph-draw repository](https://github.com/bildzeitung/graph-draw) (private): `docs/tuning/README.md` (parameter tuning on the real-world graphs) and `docs/iterations/README.md` (iteration-count study).
- Pillar 4: each paper is linked from its row in the pillar 4 table, plus [Di Bartolomeo et al., 2024](https://vis.khoury.northeastern.edu/pubs/DiBartolomeo2024EvaluatingGraphLayout) on evaluation practice.
- Pillar 5: each tool's plug-in documentation is linked from its row in the pillar 5 table.
