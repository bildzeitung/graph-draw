//! Averaging interpolation between levels (thesis §3.8, `interpolation.py`).

use std::collections::HashMap;
use std::f64::consts::TAU;

use crate::coarsen::{Level, NONE};
use crate::geom::{Adj, P};
use crate::rng::Rng;

/// Vertices closer than this fraction of the edge strut length count as coincident.
const SAME_POINT: f64 = 1e-9;

/// Initial positions for `fine` from the layout of the next coarser level.
pub fn interpolate(fine: &Level, coarse_pos: &[P], edge_strut: f64, rng: &mut Rng) -> Vec<P> {
    let coarse_of = fine.coarse_of.as_ref().expect("level has a coarse mapping");
    let mut pos: Vec<P> = coarse_of.iter().map(|&c| coarse_pos[c]).collect();
    let nc = coarse_pos.len();
    let mut counts = vec![0usize; nc];
    for &c in coarse_of {
        counts[c] += 1;
    }
    let is_leaf: Vec<bool> = match &fine.hub_of {
        Some(h) => h.iter().map(|&x| x != NONE).collect(),
        None => vec![false; fine.n],
    };
    let mut group_has_leaf = vec![false; nc];
    for v in 0..fine.n {
        if is_leaf[v] {
            group_has_leaf[coarse_of[v]] = true;
        }
    }
    let paired: Vec<bool> = (0..fine.n).map(|v| counts[coarse_of[v]] == 2 && !group_has_leaf[coarse_of[v]]).collect();
    if paired.iter().any(|&p| p) {
        let adj = Adj::new(fine.n, &fine.edges);
        let start = pos.clone();
        for v in 0..fine.n {
            if paired[v] {
                let nb = adj.of(v);
                let d = (nb.len() as f64).max(1.0);
                let mut s = [0.0; 2];
                for &u in nb {
                    s[0] += start[u][0];
                    s[1] += start[u][1];
                }
                pos[v] = [s[0] / d, s[1] / d];
            }
        }
    }
    if is_leaf.iter().any(|&l| l) {
        place_leaves(&mut pos, fine.hub_of.as_ref().unwrap(), &fine.edges, edge_strut, rng);
    }
    separate_coincident(&mut pos, edge_strut, rng);
    pos
}

/// Leaves grouped by hub, hubs in order of their first leaf.
pub fn leaves_by_hub(hub_of: &[usize]) -> Vec<(usize, Vec<usize>)> {
    let mut slot: HashMap<usize, usize> = HashMap::new();
    let mut out: Vec<(usize, Vec<usize>)> = Vec::new();
    for (leaf, &h) in hub_of.iter().enumerate() {
        if h != NONE {
            let k = *slot.entry(h).or_insert_with(|| {
                out.push((h, Vec::new()));
                out.len() - 1
            });
            out[k].1.push(leaf);
        }
    }
    out
}

/// Each hub's non-leaf neighbours, for hubs with leaves: edges a->b first, then b->a.
pub fn other_neighbours(n: usize, hub_of: &[usize], edges: &[[usize; 2]]) -> Vec<Vec<usize>> {
    let mut is_hub = vec![false; n];
    for &h in hub_of {
        if h != NONE {
            is_hub[h] = true;
        }
    }
    let mut others = vec![Vec::new(); n];
    for &[a, b] in edges {
        if is_hub[a] && hub_of[b] == NONE {
            others[a].push(b);
        }
    }
    for &[a, b] in edges {
        if is_hub[b] && hub_of[a] == NONE {
            others[b].push(a);
        }
    }
    others
}

/// Sorted angles of `nbrs` round `centre`, and the gap after each (wrapping round).
pub fn angle_gaps(pos: &[P], centre: P, nbrs: &[usize]) -> (Vec<f64>, Vec<f64>) {
    let mut theta: Vec<f64> = nbrs.iter().map(|&u| libm::atan2(pos[u][1] - centre[1], pos[u][0] - centre[0])).collect();
    theta.sort_by(f64::total_cmp);
    let k = theta.len();
    let gaps = (0..k).map(|i| if i + 1 < k { theta[i + 1] - theta[i] } else { theta[0] + TAU - theta[i] }).collect();
    (theta, gaps)
}

/// Fan each hub's collapsed leaves out into the widest gap between its other neighbours,
/// on a circle of `radius`; a hub with only leaves spreads them round the whole circle.
fn place_leaves(pos: &mut [P], hub_of: &[usize], edges: &[[usize; 2]], radius: f64, rng: &mut Rng) {
    let others = other_neighbours(pos.len(), hub_of, edges);
    for (hub, leaves) in leaves_by_hub(hub_of) {
        let k = leaves.len();
        let nbrs = &others[hub];
        let angles: Vec<f64> = if !nbrs.is_empty() {
            let (theta, gaps) = angle_gaps(pos, pos[hub], nbrs);
            let mut g = 0;
            for i in 1..gaps.len() {
                if gaps[i] > gaps[g] {
                    g = i;
                }
            }
            (1..=k).map(|i| theta[g] + gaps[g] * i as f64 / (k + 1) as f64).collect()
        } else {
            let t0 = rng.range(0.0, TAU);
            (0..k).map(|i| t0 + TAU * i as f64 / k as f64).collect()
        };
        let c = pos[hub];
        for (&leaf, a) in leaves.iter().zip(angles) {
            pos[leaf] = [c[0] + radius * libm::cos(a), c[1] + radius * libm::sin(a)];
        }
    }
}

/// Move every vertex that shares its position with another by 0.05-0.25 strut lengths.
fn separate_coincident(pos: &mut [P], edge_strut: f64, rng: &mut Rng) {
    let tol = SAME_POINT * edge_strut;
    let lo = pos.iter().fold([f64::INFINITY; 2], |m, p| [m[0].min(p[0]), m[1].min(p[1])]);
    let key = |p: &P| (((p[0] - lo[0]) / tol).round().to_bits(), ((p[1] - lo[1]) / tol).round().to_bits());
    let mut count: HashMap<(u64, u64), usize> = HashMap::new();
    for p in pos.iter() {
        *count.entry(key(p)).or_default() += 1;
    }
    let shared: Vec<usize> = (0..pos.len()).filter(|&v| count[&key(&pos[v])] > 1).collect();
    for v in shared {
        let d = rng.direction();
        let r = rng.range(0.05, 0.25) * edge_strut;
        pos[v] = [pos[v][0] + r * d[0], pos[v][1] + r * d[1]];
    }
}
