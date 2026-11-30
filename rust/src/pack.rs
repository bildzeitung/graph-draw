//! Graphs of several components: each is laid out on its own, then the drawings are packed.
//!
//! The Python reference refuses disconnected graphs; diagram tools produce them often
//! (research program 5.2). Components are packed in rows (shelf packing): tallest first,
//! left to right, a new row whenever the next would pass a width chosen to make the whole
//! drawing about square, `GAP` edge lengths apart.

use crate::Error;
use crate::config::Config;
use crate::geom::{Adj, P};
use crate::multiscale::layout_connected;
use crate::rng::Rng;

/// Space between packed components, in edge strut lengths.
pub const GAP: f64 = 2.0;

/// The vertices of each component, in order of their lowest vertex.
pub fn components(n: usize, edges: &[[usize; 2]]) -> Vec<Vec<usize>> {
    let adj = Adj::new(n, edges);
    let mut seen = vec![false; n];
    let mut out = Vec::new();
    for start in 0..n {
        if seen[start] {
            continue;
        }
        seen[start] = true;
        let mut part = vec![start];
        let mut k = 0;
        while k < part.len() {
            for &u in adj.of(part[k]) {
                if !seen[u] {
                    seen[u] = true;
                    part.push(u);
                }
            }
            k += 1;
        }
        part.sort_unstable();
        out.push(part);
    }
    out
}

/// Lay out one component (its vertices in `part`, sorted) with its own random stream.
pub fn layout_part(
    part: &[usize],
    edges: &[[usize; 2]],
    sizes: Option<&[P]>,
    cfg: &Config,
    seed: u64,
) -> Result<Vec<P>, Error> {
    let index = |v: usize| part.binary_search(&v).ok();
    let sub: Vec<[usize; 2]> = edges.iter().filter_map(|&[a, b]| Some([index(a)?, index(b)?])).collect();
    let boxes: Option<Vec<P>> = sizes.map(|s| part.iter().map(|&v| s[v]).collect());
    layout_connected(part.len(), &sub, cfg, &mut Rng::new(seed), boxes.as_deref())
}

/// Place each component's drawing (positions in `parts` order) without overlap, centred on the origin.
pub fn pack(n: usize, parts: &[Vec<usize>], drawings: &[Vec<P>], sizes: Option<&[P]>, gap: f64) -> Vec<P> {
    // Each drawing's bounding box, boxes included.
    let bounds: Vec<(P, P)> = parts
        .iter()
        .zip(drawings)
        .map(|(part, pos)| {
            let mut lo = [f64::INFINITY; 2];
            let mut hi = [f64::NEG_INFINITY; 2];
            for (&v, p) in part.iter().zip(pos) {
                let half = sizes.map_or([0.0; 2], |s| [0.5 * s[v][0], 0.5 * s[v][1]]);
                for k in 0..2 {
                    lo[k] = lo[k].min(p[k] - half[k]);
                    hi[k] = hi[k].max(p[k] + half[k]);
                }
            }
            (lo, hi)
        })
        .collect();
    let dims: Vec<P> = bounds.iter().map(|(lo, hi)| [hi[0] - lo[0], hi[1] - lo[1]]).collect();
    let area: f64 = dims.iter().map(|d| (d[0] + gap) * (d[1] + gap)).sum();
    let widest = dims.iter().map(|d| d[0]).fold(0.0, f64::max);
    let width = widest.max(area.sqrt());
    let mut order: Vec<usize> = (0..parts.len()).collect();
    order.sort_by(|&a, &b| dims[b][1].total_cmp(&dims[a][1]).then(a.cmp(&b)));
    let mut corner = vec![[0.0; 2]; parts.len()];
    let (mut x, mut y, mut row) = (0.0, 0.0, 0.0f64);
    for &c in &order {
        if x > 0.0 && x + dims[c][0] > width {
            x = 0.0;
            y += row + gap;
            row = 0.0;
        }
        corner[c] = [x, y];
        x += dims[c][0] + gap;
        row = row.max(dims[c][1]);
    }
    let mut out = vec![[0.0; 2]; n];
    for (c, (part, pos)) in parts.iter().zip(drawings).enumerate() {
        let lo = bounds[c].0;
        for (&v, p) in part.iter().zip(pos) {
            out[v] = [p[0] - lo[0] + corner[c][0], p[1] - lo[1] + corner[c][1]];
        }
    }
    crate::geom::centre(&mut out);
    out
}
