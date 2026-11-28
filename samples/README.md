# Samples

Test graphs rebuilt from the thesis ([`docs/thesis-main.pdf`](../docs/thesis-main.pdf)), with configs matching the parameter settings it names, and the rendered SVGs.

```bash
uv run python samples/generate.py              # graphs/ and configs/ (graphs up to ~10k vertices)
uv run python samples/generate.py --large      # also the 55k-100k vertex graphs
uv run python samples/download_real_world.py   # graphs/real_world/: the six real-world graphs
uv run python samples/download_anvaka.py       # graphs/anvaka/: 77 graphs from anvaka's library comparison
samples/render_all.sh                          # svg/ (not tracked by git), about a minute without the extras
```

Generation is seeded, so the files are reproducible. Every graph is simple, undirected and connected.

## Graphs (`graphs/`)

| File | Source in thesis | \|V\| | \|E\| |
|---|---|---:|---:|
| `a1_two_vertex`, `a2a_path3`, `a2b_triangle` | App. A, Figs. A.1, A.2 | 2–3 | 1–3 |
| `a3a_path4` … `a3f_k4` (path, star, cycle, paw, diamond, K4) | App. A, Fig. A.3 | 4 | 3–6 |
| `grid50_edges_removed_{00,10,20,30}` | Fig. 4.1: 50×50 grid, 0–30% of edges removed, kept connected | 2 500 | 4 900–3 430 |
| `hexagon_294` | Fig. 4.2: Frick's concentric rings of hexagons | 294 | 420 |
| `rnd_grid_032`, `rnd_grid_100` | Table 4.1: grids with 3% of vertices removed | 993, 9 700 | 1 865, 18 627 |
| `sierpinski_06`, `sierpinski_08` | Table 4.1 | 1 095, 9 843 | 2 187, 19 683 |
| `tree_06_04`, `tree_06_05` | Table 4.1: complete 6-ary trees | 1 555, 9 331 | 1 554, 9 330 |
| `spider_a`, `spider_b` | Table 4.1: Hachul–Jünger spider graphs | 1 000, 10 000 | 2 250, 22 500 |
| `sierpinski_3282` | Ch. 5: the "depth 8" Sierpinski graph | 3 282 | 6 561 |
| `powerlaw_1000` | Ch. 5: Barabási–Albert power-law graph | 1 000 | 1 996 |
| `star_100`, `ba_tree_1000`, `random_tree_1000`, `binary_tree_1023`, `caterpillar_500`, `grid30_pendants` | Leaf-heavy graphs for comparing coarsening schemes ([`docs/coarsening/`](../docs/coarsening/README.md)) | 100–1 178 | 99–2 018 |

The `--large` option adds `hexagon_60000` (Fig. 4.3), `grid_250x250` (Ch. 5), `rnd_grid_320`, `sierpinski_10`, `tree_06_06` and `spider_c` (Table 4.1).

Where the counts differ from Table 4.1:
- **Spider graphs:** built from the description in §4.4, so their edge counts differ from Table 4.1 (2 250 against 2 494 for spider A). The thesis notes the same issue with its own reconstruction.
- **Power-law graph:** the thesis doesn't give the Barabási–Albert edges-per-vertex parameter. These samples use m = 2.

## Real-world graphs (`graphs/real_world/`)

`download_real_world.py` fetches the six real-world graphs of §4.4. The thesis took them from Chris Walshaw's partitioning archive, which now only offers them by email. So the script downloads the same matrices from the [SuiteSparse Matrix Collection](https://sparse.tamu.edu) and converts each one:
- one vertex per row
- one edge per off-diagonal nonzero, with the pattern made symmetric
- only the largest connected component kept

The archives are cached in `samples/.cache/`. Both the cache and the GraphML output (20–50 MB per large graph) are ignored by git. Pass graph names to fetch only some of them, `--list` to see them all, or `--force` to download again.

| File | SuiteSparse | Thesis category | \|V\| | \|E\| | Table 4.1 | Layout time |
|---|---|---|---:|---:|---|---:|
| `crack` | AG-Monien/crack | kind | 10 240 | 30 380 | matches | 1 s |
| `finan512` | Mulvey/finan512 | kind | 74 752 | 261 120 | \|V\| one lower | 23 s |
| `fe_ocean` | DIMACS10/fe_ocean | kind | 143 437 | 409 593 | \|V\| one lower | 25 s |
| `add32` | Hamm/add32 | challenging | 4 960 | 9 462 | matches | 1 s |
| `bcsstk31` | HB/bcsstk31 | challenging | 35 586 | 572 913 | \|E\| one lower | 22 s |
| `bcsstk33` | HB/bcsstk33 | challenging | 8 738 | 291 583 | matches | 12 s |

Layout times are for the default settings on the machine this was developed on, and peak memory stays under 1 GB.

On the mismatches:
- **finan512 and fe_ocean:** the edge counts match exactly, so the extra vertex in Table 4.1 is probably an off-by-one.
- **bcsstk31:** the matrix has two vertices joined only to each other. Dropping them gives exactly the thesis's 35 586 vertices, but it also removes their edge.

Tuned settings for each graph are in [`configs/tuned/`](configs/tuned/), from the parameter study in [`docs/tuning/`](../docs/tuning/README.md). With them, all six match or beat Table 4.2.

`render_all.sh` draws these graphs with `large.toml` when they are present. At the default settings the dense ones (finan512, fe_ocean, bcsstk31/33) come out much murkier than the drawings in Figs. 4.4–4.6, and crack and finan512 show the centroid hole. The Chapter 4 parameter settings aren't given in the thesis, so no configs for them are included.

## anvaka's library comparison (`graphs/anvaka/`)

[anvaka/graph-drawing-libraries](https://github.com/anvaka/graph-drawing-libraries) draws one set of graphs with twenty-odd JavaScript libraries. `download_anvaka.py` rebuilds every fixed-size graph in its picker (`src/app/graphs.js`) the way its loader (`src/app/loadGraph.js`) does. That gives 77 graphs from four sources:

| Group | Graphs | \|V\| (largest component) | Source |
|---|---:|---|---|
| Real graphs, with names | 9 | 77–74 101 | ngraph.forcelayout demo data: WordNet mammals and nouns, London Underground, countries, chess openings, US counties, languages, metros; plus Les Misérables |
| Generated | 10 | 402–100 000 | grids, binary trees, Watts–Strogatz, Barabási–Albert, a 20³ cube, 8 planted groups, many pieces |
| SuiteSparse, by shape | 34 | 38–24 831 | grids and meshes, rings and solids, chains, trees, hubs and stars, groups, many pieces, real networks, blobs |
| Layout benchmark | 24 | 96–7 237 | the ngraph.forcelayout benchmark set: stars of stars, hubs, caterpillars, forests, communities, SBM, RGG, power grid, … |

What the script does to each graph:
- **Edges:** made undirected, with self-loops and repeats dropped, and only the largest connected component kept. 22 graphs lose vertices this way, most of all the "many pieces" ones (`gen_pieces300` keeps 402 of 10 000), `languages`, `world_metros` and `bench_npmMix4`.
- **Generated graphs:** Barabási–Albert, the planted groups and the pieces are exact ports, with the browser's seeded random sequence. Watts–Strogatz comes from networkx, so it is the same kind of graph but not the same graph.
- **SuiteSparse graphs:** these come from the mirror that anvaka uses, which has one vertex per row or column index. So rectangular LP matrices give graphs on the column count, as in the browser.
- **Community labels:** the field that the demo colours by becomes an integer `community` attribute, so the community-separation metric works on 7 of the named graphs and on `gen_groups8x250`. The named graphs also keep a `label` attribute.
- **Two duplicates:** `bench_CSphd` is the same graph as `ss_CSphd`, and `bench_powerGrid` is the same as `ss_USpowerGrid`.

Downloads are cached in `samples/.cache/anvaka/`. The GraphML files go to `samples/graphs/anvaka/`, which git ignores, together with `manifest.csv`, which lists each graph's picker group, source and licence, sizes, dropped vertices and the meaning of its community label. Pass graph names to fetch only some, `--list` to see them all, or `--force` to download again. Analysis code finds the graphs as `anvaka/<name>`.

**Smoke test (Nov 28, 2026):** at the default settings, 76 of the 77 graphs lay out. Most take well under a second. `gen_ba100k` takes 42 s, `bench_megaStars` 7 s, and `gen_ba20k` 5 s.

The exception is `bench_npmMix4` (7 000 vertices, one hub of degree 5 334), which fails with a `LayoutError`. Coarsening stalls on it and makes 169 levels: 555 degree-2 vertices are joined only to two hubs, and matching merges each hub with just one neighbour per level, so excess ω makes strut lengths span 10³⁰. This is a coarsening weakness that the thesis graphs never showed.

## Configs (`configs/`)

| File | Use |
|---|---|
| `default.toml` | The defaults (20 iterations, strut factor 2, centroid factor 2, ω = 1) |
| `small.toml` | Appendix A graphs: big nodes, labels, no centroid repulsion (`centroid_factor = 0`) |
| `large.toml` | Thousands of vertices: no node markers, thin edges |
| `fig5_centroid2_strut16.toml` | Figs. 5.1(b), 5.3(b) |
| `fig5_centroid16_strut2.toml` | Fig. 5.1(c) |
| `fig5_centroid1_strut32.toml` | Figs. 5.2(b), 5.4(c) |
| `fig5_centroid16_strut16.toml` | Fig. 5.2(c) |
| `fig5_centroid8_strut2.toml` | Fig. 5.3(c) |
| `fig5_centroid16_strut4.toml` | Fig. 5.4(b) |
| `fig5_strut8_interlevel1.2.toml`, `fig5_strut8_interlevel1.9.toml` | Figs. 5.5(b), (c) |

`render_all.sh` lists which graph goes with which config. Two of the Chapter 5 figure renders need `grid_250x250`, so they only appear after `generate.py --large`. The Fig. 5.5 settings are also applied to the 50×50 grid so that they show up without `--large`.

## Notes on the renders

- **Appendix A graphs use `centroid_factor = 0`.** With the default L_c = 2, the three-vertex path settles at about 130° instead of straightening as Appendix A describes. The middle vertex lies on the centroid when the path is straight, so centroid repulsion pushes it off to one side. With L_c = 0 the path is straight, the triangle is equilateral and the star's angles are 120°.
- **Diamond (A.3e):** it settles with its diagonal about half the side length (0.25 against 0.51), not as the two equilateral triangles Appendix A describes. That holds at L_c = 0; at L_c = 2 the edges are close to uniform (0.98 against 1.09). Whether this means a discrepancy with the original implementation is still open.
- **Behaviour the thesis also reports:** the centroid "fisheye" hole on grids and Sierpinski graphs at the default settings, a clean grid at ω = 1.9 (Fig. 5.5), and trees and spiders whose cores are hidden while their legs spread out (§4.4).
