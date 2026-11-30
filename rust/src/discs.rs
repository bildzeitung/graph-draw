//! Leaf discs: a hub and its leaves laid out as one disc (`leafdiscs.py`, docs/leafdiscs/).
//!
//! Each level is smoothed without its leaves. A vertex with leaves is a disc whose
//! neighbours lie on a ring round it; its struts are lengthened by how much further
//! the ring reaches than an ordinary vertex's neighbours. After smoothing the leaves
//! go on the ring, shared among the gaps between the hub's other neighbours.

use std::f64::consts::{PI, TAU};

use crate::coarsen::NONE;
use crate::geom::{P, nearest_distances};
use crate::interp::{angle_gaps, leaves_by_hub, other_neighbours};
use crate::rng::Rng;
use crate::sizes::{radius, reach};

/// The hub of every leaf (degree-1 vertex), else NONE. Graphs of two vertices or fewer have no hubs.
pub fn leaf_hubs(n: usize, edges: &[[usize; 2]]) -> Vec<usize> {
    let mut hub_of = vec![NONE; n];
    if n <= 2 || edges.is_empty() {
        return hub_of;
    }
    let deg = degrees(n, edges);
    for &[a, b] in edges {
        if deg[a] == 1 {
            hub_of[a] = b;
        }
        if deg[b] == 1 {
            hub_of[b] = a;
        }
    }
    hub_of
}

fn degrees(n: usize, edges: &[[usize; 2]]) -> Vec<usize> {
    let mut deg = vec![0; n];
    for &[a, b] in edges {
        deg[a] += 1;
        deg[b] += 1;
    }
    deg
}

fn has_leaves(n: usize, hub_of: &[usize]) -> Vec<bool> {
    let mut has = vec![false; n];
    for &h in hub_of {
        if h != NONE {
            has[h] = true;
        }
    }
    has
}

/// rho per vertex: the ring its neighbours lie on if it has leaves, else edge_len.
pub fn disc_radii(n: usize, edges: &[[usize; 2]], hub_of: &[usize], edge_len: f64, spacing: f64) -> Vec<f64> {
    let deg = degrees(n, edges);
    let has = has_leaves(n, hub_of);
    let s = spacing * edge_len;
    (0..n).map(|v| if has[v] { edge_len.max(s * deg[v] as f64 / TAU) } else { edge_len }).collect()
}

/// With boxes: (ring radius, extra) per vertex. A hub's ring clears its own box, the gap and
/// its largest leaf, and has room for every neighbour's box, `spacing` edge lengths apart:
/// ring = max(r_hub + L + r_leaf, sum over neighbours of (2 r_j + s L) / 2 pi). Extra is
/// ring - (r_hub + L + r_leaf). Vertices without leaves get 0 and 0.
pub fn sized_disc_radii(
    n: usize,
    edges: &[[usize; 2]],
    hub_of: &[usize],
    edge_len: f64,
    spacing: f64,
    half: &[P],
) -> (Vec<f64>, Vec<f64>) {
    let r: Vec<f64> = half.iter().map(|&h| radius(h)).collect();
    let has = has_leaves(n, hub_of);
    let mut r_leaf = vec![0.0f64; n];
    for (v, &h) in hub_of.iter().enumerate() {
        if h != NONE {
            r_leaf[h] = r_leaf[h].max(r[v]);
        }
    }
    let s = spacing * edge_len;
    let mut around = vec![0.0; n];
    for &[a, b] in edges {
        around[a] += 2.0 * r[b] + s;
        around[b] += 2.0 * r[a] + s;
    }
    let mut ring = vec![0.0; n];
    let mut extra = vec![0.0; n];
    for v in 0..n {
        if has[v] {
            let tight = r[v] + edge_len + r_leaf[v];
            ring[v] = tight.max(around[v] / TAU);
            extra[v] = ring[v] - tight;
        }
    }
    (ring, extra)
}

/// Edge strut lengths max(L + e_i + e_j, R_i, R_j), with R_v = sum of e_j / pi over v's neighbours.
pub fn edge_lengths(n: usize, edges: &[[usize; 2]], extra: &[f64], edge_len: f64) -> Vec<f64> {
    let mut ring = vec![0.0; n];
    for &[i, j] in edges {
        ring[i] += extra[j];
        ring[j] += extra[i];
    }
    edges.iter().map(|&[i, j]| (edge_len + extra[i] + extra[j]).max(ring[i] / PI).max(ring[j] / PI)).collect()
}

/// Ring radius per vertex: rho, but at most half the distance to the nearest other core vertex.
pub fn room(pos: &[P], core: &[usize], rho: &[f64]) -> Vec<f64> {
    let mut out = rho.to_vec();
    if core.len() < 2 {
        return out;
    }
    let pts: Vec<P> = core.iter().map(|&v| pos[v]).collect();
    for (&v, d) in core.iter().zip(nearest_distances(&pts)) {
        out[v] = rho[v].min(0.5 * d);
    }
    out
}

/// k items shared out in proportion to `gaps` (largest remainder).
fn shares(k: usize, gaps: &[f64]) -> Vec<usize> {
    let total: f64 = gaps.iter().sum();
    let exact: Vec<f64> = gaps.iter().map(|g| k as f64 * g / total).collect();
    let mut counts: Vec<usize> = exact.iter().map(|e| e.floor() as usize).collect();
    let rest = k.saturating_sub(counts.iter().sum());
    if rest > 0 {
        let mut order: Vec<usize> = (0..gaps.len()).collect();
        order.sort_by(|&a, &b| (counts[a] as f64 - exact[a]).total_cmp(&(counts[b] as f64 - exact[b])));
        for &i in &order[..rest] {
            counts[i] += 1;
        }
    }
    counts
}

/// Put each hub's leaves on its ring, shared among the gaps between its other neighbours by width.
/// With `half`, a leaf goes at least far enough out for the two boxes to be `gap` apart.
pub fn place_on_rings(
    pos: &mut [P],
    hub_of: &[usize],
    edges: &[[usize; 2]],
    rho: &[f64],
    rng: &mut Rng,
    half: Option<&[P]>,
    gap: f64,
) {
    let others = other_neighbours(pos.len(), hub_of, edges);
    for (hub, leaves) in leaves_by_hub(hub_of) {
        let k = leaves.len();
        let nbrs = &others[hub];
        let angles: Vec<f64> = if nbrs.is_empty() {
            let t0 = rng.range(0.0, TAU);
            (0..k).map(|i| t0 + TAU * i as f64 / k as f64).collect()
        } else {
            let (theta, gaps) = angle_gaps(pos, pos[hub], nbrs);
            let counts = shares(k, &gaps);
            let mut a = Vec::with_capacity(k);
            for ((t, g), c) in theta.iter().zip(&gaps).zip(counts) {
                for i in 1..=c {
                    a.push(t + g * i as f64 / (c + 1) as f64);
                }
            }
            a
        };
        let c = pos[hub];
        for (&leaf, t) in leaves.iter().zip(angles) {
            let u = [libm::cos(t), libm::sin(t)];
            let mut d = rho[hub];
            if let Some(h) = half {
                d = d.max(reach(h[hub], u) + gap + reach(h[leaf], u));
            }
            pos[leaf] = [c[0] + d * u[0], c[1] + d * u[1]];
        }
    }
}
