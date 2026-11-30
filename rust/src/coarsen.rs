//! Coarsening: Walshaw's matching (thesis §3.7), optionally pruned, with
//! two-hop matching where a pruned level stalls (`coarsening.py`).

use crate::geom::orient;
use crate::rng::Rng;

pub const NONE: usize = usize::MAX;
/// A pruned level keeping more than this fraction of its vertices gets two-hop matching.
const STALL_RATIO: f64 = 0.75;

/// One graph of the hierarchy, finest first.
pub struct Level {
    pub n: usize,
    /// Each undirected edge once, ordered (i < j).
    pub edges: Vec<[usize; 2]>,
    /// The number of original vertices each vertex stands for.
    pub weights: Vec<f64>,
    /// This level's vertex -> the next coarser level's vertex.
    pub coarse_of: Option<Vec<usize>>,
    /// With pruning: the hub each leaf merged into, else NONE.
    pub hub_of: Option<Vec<usize>>,
}

fn coarse_edges(edges: &[[usize; 2]], coarse_of: &[usize]) -> Vec<[usize; 2]> {
    let mapped: Vec<[usize; 2]> = edges.iter().map(|&[a, b]| [coarse_of[a], coarse_of[b]]).collect();
    let mut e: Vec<[usize; 2]> = orient(&mapped).into_iter().filter(|p| p[0] != p[1]).collect();
    e.sort_unstable();
    e.dedup();
    e
}

/// Collapse a maximal matching of `level` into a coarser graph, setting `level.coarse_of`.
pub fn coarsen(level: &mut Level, rng: &mut Rng, prune: bool) -> Level {
    let n = level.n;
    let mut adj: Vec<Vec<usize>> = vec![Vec::new(); n];
    for &[i, j] in &level.edges {
        adj[i].push(j);
        adj[j].push(i);
    }
    let weights = &level.weights;
    let mut coarse_of = vec![NONE; n];
    let mut coarse_w: Vec<f64> = Vec::new();
    let mut leaves_of: Vec<Vec<usize>> = vec![Vec::new(); n];
    let mut any_leaves = false;
    let mut hub_of = vec![NONE; n];
    if prune && n > 2 {
        for v in 0..n {
            if adj[v].len() == 1 {
                hub_of[v] = adj[v][0];
                leaves_of[adj[v][0]].push(v);
                any_leaves = true;
            }
        }
        level.hub_of = Some(hub_of.clone());
    }
    let mut nc = 0;
    for vm in rng.permutation(n) {
        if coarse_of[vm] != NONE {
            continue;
        }
        if !leaves_of[vm].is_empty() {
            // a hub absorbs all of its leaves
            coarse_of[vm] = nc;
            let mut w = weights[vm];
            for &l in &leaves_of[vm] {
                coarse_of[l] = nc;
                w += weights[l];
            }
            coarse_w.push(w);
            nc += 1;
            continue;
        }
        if any_leaves && hub_of[vm] != NONE {
            continue; // a leaf: assigned when its hub is visited
        }
        coarse_of[vm] = nc;
        let candidates: Vec<usize> = adj[vm]
            .iter()
            .copied()
            .filter(|&u| coarse_of[u] == NONE && leaves_of[u].is_empty() && hub_of[u] == NONE)
            .collect();
        let mut w = weights[vm];
        if !candidates.is_empty() {
            let wmin = candidates.iter().map(|&u| weights[u]).fold(f64::INFINITY, f64::min);
            let lightest: Vec<usize> = candidates.into_iter().filter(|&u| weights[u] == wmin).collect();
            let vn = lightest[rng.below(lightest.len())];
            coarse_of[vn] = nc;
            w += weights[vn];
        }
        coarse_w.push(w);
        nc += 1;
    }
    if prune && nc as f64 > STALL_RATIO * n as f64 {
        let pairs = two_hop_pairs(&adj, &coarse_of, nc, rng);
        if !pairs.is_empty() {
            for &[a, b] in &pairs {
                coarse_of[b] = coarse_of[a];
            }
            let mut used = vec![false; nc];
            for &c in &coarse_of {
                used[c] = true;
            }
            let mut relabel = vec![NONE; nc];
            let mut k = 0;
            for c in 0..nc {
                if used[c] {
                    relabel[c] = k;
                    k += 1;
                }
            }
            nc = k;
            for c in coarse_of.iter_mut() {
                *c = relabel[*c];
            }
            coarse_w = vec![0.0; nc];
            for v in 0..n {
                coarse_w[coarse_of[v]] += weights[v];
            }
        }
    }
    let edges = coarse_edges(&level.edges, &coarse_of);
    level.coarse_of = Some(coarse_of);
    Level { n: nc, edges, weights: coarse_w, coarse_of: None, hub_of: None }
}

/// Pairs of unmatched vertices with a common neighbour, each vertex in one pair at most
/// (Karypis and Kumar's two-hop matching), common neighbours visited in random order.
fn two_hop_pairs(adj: &[Vec<usize>], coarse_of: &[usize], nc: usize, rng: &mut Rng) -> Vec<[usize; 2]> {
    let n = coarse_of.len();
    let mut count = vec![0usize; nc];
    for &c in coarse_of {
        count[c] += 1;
    }
    let alone: Vec<bool> = coarse_of.iter().map(|&c| count[c] == 1).collect();
    let order = rng.permutation(n);
    let mut rank = vec![0usize; n];
    for (r, &v) in order.iter().enumerate() {
        rank[v] = r;
    }
    let mut lonely: Vec<usize> = (0..n).filter(|&v| alone[v]).collect();
    lonely.sort_by_key(|&v| rank[v]);
    let mut via: Vec<Vec<usize>> = vec![Vec::new(); n];
    let mut hubs: Vec<usize> = Vec::new();
    for &v in &lonely {
        for &w in &adj[v] {
            if via[w].is_empty() {
                hubs.push(w);
            }
            via[w].push(v);
        }
    }
    hubs.sort_by_key(|&w| rank[w]);
    let mut free = alone;
    let mut pairs = Vec::new();
    for w in hubs {
        let mut waiting = NONE;
        for &v in &via[w] {
            if !free[v] {
                continue;
            }
            if waiting == NONE {
                waiting = v;
            } else {
                pairs.push([waiting, v]);
                free[waiting] = false;
                free[v] = false;
                waiting = NONE;
            }
        }
    }
    pairs
}

/// Coarsen until a graph has fewer than `coarsest_size` vertices: `[G_1, ..., G_n]`, finest first.
pub fn build_hierarchy(n: usize, edges: &[[usize; 2]], coarsest_size: usize, rng: &mut Rng, prune: bool) -> Vec<Level> {
    let mut levels = vec![Level { n, edges: orient(edges), weights: vec![1.0; n], coarse_of: None, hub_of: None }];
    while levels.last().unwrap().n >= coarsest_size {
        let last = levels.last_mut().unwrap();
        let next = coarsen(last, rng, prune);
        if next.n >= last.n {
            last.coarse_of = None;
            break;
        }
        levels.push(next);
    }
    levels
}
