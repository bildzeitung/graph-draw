# Samples

Test graphs rebuilt from the thesis ([`docs/thesis-main.pdf`](../docs/thesis-main.pdf)), with configs matching the parameter settings it names, and the rendered SVGs.

```bash
uv run python samples/generate.py           # graphs/ and configs/ (graphs up to ~10k vertices)
uv run python samples/generate.py --large   # also the 55k-100k vertex graphs
samples/render_all.sh                       # svg/ (not tracked by git), about a minute without --large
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

The `--large` option adds `hexagon_60000` (Fig. 4.3), `grid_250x250` (Ch. 5), `rnd_grid_320`, `sierpinski_10`, `tree_06_06` and `spider_c` (Table 4.1).

Where the counts differ from Table 4.1:
- **Spider graphs:** built from the description in §4.4, so their edge counts differ from Table 4.1 (2 250 against 2 494 for spider A). The thesis notes the same issue with its own reconstruction.
- **Power-law graph:** the thesis doesn't give the Barabási–Albert edges-per-vertex parameter. These samples use m = 2.
- **Not included:** the real-world graphs from the Walshaw collection (crack, finan 512, fe ocean, add 32, bcsstk 31/33). They would have to be downloaded, and they aren't generated here.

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
