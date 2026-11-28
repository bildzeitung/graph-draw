# Follow-up: centroid, confirmation and re-tuning

Three items from the research program's "what to do next" list, run after Dr. Benson's extensions were tested ([`docs/benson/`](../benson/README.md)). The harness is [`analysis/followup.py`](../../analysis/followup.py); every run is in the CSVs here. Each run is scored on crossings, shape-based quality (RNG and kNN), stress and, for LFR graphs, community separation. Values are means ± 95% confidence half-widths.

| Workstream | Question | Answer |
|---|---|---|
| 2.4 | Can the centroid repulsion go? | **Yes, when ω ≥ 1.5 and strut factor ≥ 4.** At the right ω it's as good or better on nearly every graph. At ω 1.2 it collapses. |
| 2.8 | Do the Benson headline results survive 10 seeds? | **Yes.** Cap sampling and centroid 0 on meshes both hold, with tight intervals. |
| 2.5 | Where are the optima, scored on more than crossings? | **ω is the only knob that matters.** Crossings are lowest at ω 1.9–2.8, stress at ω 1.5. On the large graphs the two disagree. |

## 2.4: dropping the centroid repulsion (`centroid.csv`)

28 graphs, 3 seeds each:
- the six real-world graphs at their tuned settings, plus 3elt;
- leafy graphs and small graphs with only a few coarsening levels, all with pruned coarsening;
- LFR, power-law, Sierpinski and the damaged grid at scenario 2.

Each graph was run at its base setting, at the base setting with centroid 0, and at centroid 0 with ω 1.2, 1.5, 2.0 and 2.5.

**At the tuned settings, centroid 0 costs nothing.** fe_ocean, bcsstk31, bcsstk33 and add32 are unchanged within noise. Their tuned strut factors (32 or 256) make the one-edge-length centroid push negligible beside the struts. crack improves (stress 0.012 → 0.007). The only small losses are finan512 (3% more crossings) and 3elt (RNG quality 0.42 → 0.39).

**Meshes improve on every measure** at centroid 0 with ω 1.5:

| Graph | Crossings | RNG quality | Stress |
|---|---|---|---|
| Sierpinski | 94 → 29 | 0.50 → 0.55 | 0.051 → 0.032 |
| grid50, 30% edges removed | 68 → 35 | 0.61 → 0.76 | 0.022 → 0.013 |
| 32-vertex grid | 0 → 0 | 0.96 → 0.99 | 0.022 → 0.017 |

**Trees want a larger ω once the centroid is gone:**

| Tree (pruned coarsening) | Base (centroid 1, ω 1.5) | Centroid 0, ω 1.5 | Centroid 0, ω 2.5 |
|---|---:|---:|---:|
| 6-ary, 9,331 vertices | 70k crossings | 169k | **23k** |
| binary, 1,023 vertices | 362 | 522 | **154** (RNG quality 0.23 → 0.51) |
| caterpillar | 1 | 6 | **0** (RNG quality 0.35 → 0.53) |

**ω 1.2 with centroid 0 collapses** on every multi-level graph: crack 95k crossings, fe_ocean 17M.

**Small graphs need no special handling.** Star, hexagon, spider, the 32-vertex grid and the small Sierpinski were all as good or better at centroid 0. The fading centroid force planned for them is unnecessary.

**LFR and power-law graphs:** no effect either way.

## 2.8: ten seeds (`confirm.csv`)

| Graph | Setting | Crossings | RNG quality | kNN quality | Stress | Community |
|---|---|---:|---:|---:|---:|---:|
| lfr_1000 | all struts | 880k ± 13k | 0.024 | 0.126 | 0.189 | 0.262 ± 0.007 |
| | cap α 1 | **672k ± 21k** | 0.028 | 0.178 | 0.194 | **0.404 ± 0.014** |
| maurice_lfr_1000 | all struts | 763k ± 17k | 0.017 | 0.089 | 0.186 | 0.206 ± 0.005 |
| | cap α 1 | **521k ± 17k** | 0.023 | 0.145 | 0.188 | **0.391 ± 0.013** |
| grid50, 30% removed | scenario 2 | 77 ± 9 | 0.615 | 0.660 | 0.024 | |
| | centroid 0, ω 1.5, 100 it. | **46 ± 14** | **0.829** | **0.884** | **0.011** | |
| Sierpinski | gallery (ω 2, centroid 1, strut 4) | 67 ± 19 | 0.369 | 0.588 | 0.080 | |
| | centroid 0, ω 1.5, 100 it. | **32 ± 15** | **0.551** | **0.965** | **0.045** | |
| crack | gallery (ω 1.2, centroid 1, strut 4, 160 it.) | **0 ± 1** | 0.688 | 0.959 | 0.012 | |
| | centroid 0, ω 1.5, strut 2, 100 it. | 33 ± 75 | 0.689 | 0.956 | 0.009 | |
| | centroid 0, ω 1.5, strut 4, 100 it. | 4 ± 2 | 0.689 | 0.956 | **0.008** | |
| | centroid 0, ω 1.5, strut 4, 20 it. | 66 ± 127 | 0.666 | 0.912 | 0.013 | |

- **Cap sampling** nearly doubles community separation on both LFR graphs and cuts crossings by a quarter to a third. The intervals don't come close to overlapping.
- **Centroid 0 on meshes** holds. It's the best setting found for the damaged grid and Sierpinski on every measure.
- **crack** is the exception that needs care:
  - At strut factor 2 (the setting in Dr. Benson's sweep), centroid 0 occasionally folds: one seed in ten gave 331 crossings at 100 iterations, and one gave 28k at 20.
  - At strut factor 4 it's robust at 100 iterations: 4 ± 2 crossings, with lower stress than the gallery setting, in 55% of the time.
  - At 20 iterations it still sometimes folds.
  - The gallery setting remains the most reliable for 0 crossings.

## 2.5: re-tuning with more metrics (`retune.csv`)

Grid on the six real-world graphs, 2 seeds: centroid {0, 1} × ω {1.2, 1.5, 1.9, 2.4, 2.8} × strut factor {2, 4, 32, 256}, 20 iterations.

**ω is the only parameter that matters.**
- Above strut factor 4, the strut factor changes results by a few percent at most.
- At strut factor 32 or more, centroid 1 and centroid 0 give the same layouts: the push is too small to matter.
- Centroid and strut factor matter only together, as their ratio, and a ratio near 0 is as good as any.

**Crossings and stress want different ω:**

| Graph | Fewest crossings | Lowest stress | Trade-off |
|---|---|---|---|
| crack | ω 1.5: 9 | ω 1.5: 0.010 | none |
| bcsstk31 | ω 1.9: 42.5M | ω 1.5: 0.049 | ω 1.5 has 4% more crossings for 46% less stress |
| fe_ocean | ω 2.4: 2.48M | ω 1.5: 0.042 | ω 1.5 has 15% more crossings; stress 0.04 against 0.21 |
| finan512 | ω 1.9: 4.29M | ω 1.5: 0.056 | ω 1.5 has 3% more crossings for 15% less stress |
| add32 | ω 2.8: 10.0k | ω 1.2: 0.155 | ω 1.5 has 30% more crossings, but RNG quality 0.06 → 0.30 and kNN 0.11 → 0.41 |
| bcsstk33 | flat: all ω 1.5–1.9 settings within noise | ω 1.5: 0.045 | none |

**The tuned settings are near the crossing optimum.** The new grid found no setting with clearly fewer crossings on any graph: differences under about 3% are within seed noise. What it found is that the crossing optimum is not the stress or shape optimum on most large graphs, and that ω 1.5 is a strong second choice everywhere.

## What this changes

1. **The centroid-free setting is now the default:** strut factor 4, centroid 0, ω 1.5 and pruned coarsening. Pruned coarsening keeps trees and stars to a few levels, where ω 1.5 would otherwise be refused. The thesis defaults remain available as the `thesis` preset, and the analysis scripts use it, so every result here reproduces. Meshes do better with 100 iterations and trees with ω 2–2.5.
2. **ω per graph is the real open problem.** This makes regime detection (2.2) and the adaptive interlevel scale (1.1) the next priorities.
3. **Report both crossings and stress.** On the large graphs they rank settings differently, so a single "tuned" config per graph should name its metric.

## Reproducing

```bash
uv run python analysis/followup.py centroid   # 2.4, about 10 min on 24 cores
uv run python analysis/followup.py confirm    # 2.8, about 1 min
uv run python analysis/followup.py retune     # 2.5, about 26 min
uv run python analysis/followup.py report centroid.csv --graph crack
```
