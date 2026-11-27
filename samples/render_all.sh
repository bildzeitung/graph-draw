#!/usr/bin/env bash
# Render every sample graph to samples/svg/ with the config that suits it.
# Run samples/generate.py first. Graphs from `generate.py --large` are rendered
# too if they are present.
set -euo pipefail
cd "$(dirname "$0")/.."

G=samples/graphs
C=samples/configs
OUT=samples/svg
mkdir -p "$OUT"

draw() {  # draw <graph> <config> [output-suffix]
    local graph=$1 config=$2 suffix=${3:-}
    [[ -f "$G/$graph.graphml" ]] || return 0
    echo "$graph${suffix:+ ($suffix)}"
    local out="$OUT/$graph${suffix:+_$suffix}.svg"
    mkdir -p "$(dirname "$out")"
    uv run graph-draw "$G/$graph.graphml" -c "$C/$config.toml" -o "$out"
}

# Appendix A
for f in "$G"/a[0-9]*.graphml; do draw "$(basename "$f" .graphml)" small; done

# Chapter 4
for pct in 00 10 20 30; do draw "grid50_edges_removed_$pct" large; done
draw hexagon_294 default
for g in rnd_grid_032 rnd_grid_100 sierpinski_06 sierpinski_08 \
         tree_06_04 tree_06_05 spider_a spider_b; do
    draw "$g" large
done

# Chapter 5: the parameter settings from each figure's captions
draw grid_250x250 fig5_centroid2_strut16 c2_s16           # Fig. 5.1(b)
draw grid_250x250 fig5_centroid16_strut2 c16_s2           # Fig. 5.1(c)
draw sierpinski_3282 fig5_centroid1_strut32 c1_s32        # Fig. 5.2(b)
draw sierpinski_3282 fig5_centroid16_strut16 c16_s16      # Fig. 5.2(c)
draw powerlaw_1000 fig5_centroid16_strut4 c16_s4          # Fig. 5.4(b)
draw powerlaw_1000 fig5_centroid1_strut32 c1_s32          # Fig. 5.4(c)
draw grid50_edges_removed_00 fig5_strut8_interlevel1.2 s8_w1.2   # Fig. 5.5(b), smaller grid
draw grid50_edges_removed_00 fig5_strut8_interlevel1.9 s8_w1.9   # Fig. 5.5(c), smaller grid
draw grid_250x250 fig5_strut8_interlevel1.2 s8_w1.2       # Fig. 5.5(b)
draw grid_250x250 fig5_strut8_interlevel1.9 s8_w1.9       # Fig. 5.5(c)

# Large graphs (generate.py --large)
for g in hexagon_60000 rnd_grid_320 sierpinski_10 tree_06_06 spider_c; do draw "$g" large; done

# Real-world graphs (download_real_world.py), smallest first; the largest take minutes
for g in add32 crack bcsstk33 bcsstk31 finan512 fe_ocean; do draw "real_world/$g" large; done
