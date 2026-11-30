# Neighbourhood-preserving coarsening (4.7.4)

On the tsNET benchmark ([`docs/tsnet/`](../tsnet/README.md)), graph-draw is second to tsNET at keeping neighbourhoods together (ν). The gap is on clustered graphs: CA-GrQc 0.15 against tsNET*'s 0.48, cage8 0.23 against 0.44, block_2000 0.24 against 0.37. The idea tested here: if coarsening paired vertices that share their neighbourhoods, coarse vertices would stand for parts of dense groups, and each group would be laid out together. Walshaw's matching pairs each vertex with its *lightest* unmatched neighbour, whatever the two share (research program 4.7.4, Nov 30, 2026).

**Result: no.** Pairing by shared neighbourhood doesn't raise ν on the clustered graphs, and it hurts meshes.
- **Choosing the partner by overlap first** (`shared`, `jaccard`) lowers ν at the defaults (0.587 → 0.562–0.569) and with long-range struts (0.623 → 0.607–0.612). Meshes suffer most: bcsstk09 0.938 → 0.75–0.80 and mesh3e1 0.987 → 0.93. Ignoring weight unbalances the hierarchy, and a mesh's coarse levels stop looking like coarser meshes.
- **Choosing by weight first, then overlap** (`lightest_shared`, `lightest_jaccard`) keeps the hierarchy balanced. It is level with Walshaw's matching (ν 0.616–0.617 against 0.623, 9–10 graphs better and 8–10 worse) and still loses on bcsstk09 (0.85).
- **The clustered graphs hardly move under any variant:** block_2000 0.236 → at most 0.245, CA-GrQc 0.151 → at most 0.158, cage8 0.234 → at most 0.239. The gap to tsNET is 0.14–0.33.
- **The matching does pair inside groups.** On block_2000 the share of collapsed pairs with a common neighbour rises from 0.62 to 0.81, and on a ring of cliques the cross-clique pairs fall 3–9×. The coarse levels change, and the drawing doesn't.

**Why:** coarsening only decides where vertices start each level. The finest level is smoothed with the same struts whatever the hierarchy was, and its struts aim for even edge lengths. So a dense group is spread as evenly as a mesh, and 2-hop neighbourhoods overlap in the drawing. The neighbour-of-neighbour strut length doesn't change this either. A probe on eight graphs with long-range struts and strut factors 2–32 moved ν by at most 0.01 on the clustered graphs. tsNET keeps neighbourhoods because its objective rewards it: a heavy-tailed kernel packs near vertices tightly and lets far ones drift. Closing the gap would take a change to what the finest level optimises, not to the hierarchy.

## Variants

`matching` is a new layout option (default `"lightest"`, Walshaw's, so existing layouts are unchanged):

| Matching | Partner among the unmatched neighbours |
|---|---|
| `lightest` | Smallest weight (thesis §3.7), ties at random |
| `shared` | Most neighbours in common (the entry of A²), then the lightest |
| `jaccard` | Largest overlap of closed neighbourhoods, \|N[v] ∩ N[u]\| / \|N[v] ∪ N[u]\|, then the lightest |
| `lightest_shared`, `lightest_jaccard` | The lightest first, then the most overlap among them |

Each matching was run at graph-draw's defaults and with long-range struts (16 samples, weight 4), on the 20 graphs with 5 seeds. Pruning (leaves collapse into their hub first) is on throughout, as in the defaults.

## Results

| Variant | Stress | ν | Crossings × Walshaw | ν better/worse (p) | Crossings better/worse (p) | In-group pairs |
|---|---:|---:|---:|---:|---:|---:|
| default, lightest | 0.106 | 0.587 | 1.00 | — | — | 0.71 |
| default, shared | 0.113 | 0.569 | 1.27 | 6/13 (0.17) | 5/13 (0.10) | 0.70 |
| default, jaccard | 0.113 | 0.562 | 1.28 | 8/11 (0.65) | 8/10 (0.81) | 0.70 |
| default, lightest_jaccard | 0.108 | 0.579 | 1.17 | 9/10 (1) | 9/9 (1) | 0.71 |
| long-range, lightest | **0.105** | **0.623** | 1.00 | — | — | 0.71 |
| long-range, shared | 0.110 | 0.612 | 1.01 | 7/12 (0.36) | 8/8 (1) | 0.70 |
| long-range, jaccard | 0.111 | 0.607 | 1.27 | 6/13 (0.17) | 9/8 (1) | 0.70 |
| long-range, lightest_shared | 0.108 | 0.616 | 1.01 | 10/8 (0.81) | 10/6 (0.45) | 0.71 |
| long-range, lightest_jaccard | 0.108 | 0.617 | 0.99 | 9/10 (1) | 10/6 (0.45) | 0.71 |

In-group pairs is the share of collapsed pairs, over all levels, whose two vertices have a common neighbour. Averaged over graphs it barely changes, because Walshaw's matching already pairs inside groups on most graphs (it is 0.99–1.00 on meshes). Per graph, and every variant, see [`tables.md`](tables.md).

## What it means for 4.7

With 4.7.3, both of 4.7's algorithmic ideas have been tested on the tsNET benchmark, and neither closes the gap to tsNET on clustered graphs. Neither extra dimensions nor different coarse levels change what the finest level optimises, and that is what decides neighbourhoods. A further step would change the finest level's objective, for example a neighbourhood term (attraction within 2 hops, as tsNET's kernel does in effect) alongside the struts. That would be a new item rather than part of 4.7.

## Reproducing

```bash
uv run python samples/download_tsnet.py
uv run python analysis/neighbourhoods.py run             # 1,000 runs, under 2 min
uv run python analysis/neighbourhoods.py analyse > docs/neighbourhoods/tables.md
```
