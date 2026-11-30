//! Vertex sizes: boxes instead of points (`sizes.py`, docs/sized/).

use crate::coarsen::Level;
use crate::geom::{FastMap, FastSet, P, norm, pairs_within, sub};

/// Half-extents of every vertex on every level, finest first, from the finest boxes `sizes`.
/// A coarse vertex's box has the total area of the boxes it stands for, shaped like their summed extents.
pub fn level_halves(levels: &[Level], sizes: &[P]) -> Vec<Vec<P>> {
    let mut halves = vec![sizes.iter().map(|s| [0.5 * s[0], 0.5 * s[1]]).collect::<Vec<P>>()];
    for level in &levels[..levels.len() - 1] {
        let coarse_of = level.coarse_of.as_ref().unwrap();
        let m = coarse_of.iter().max().map_or(0, |&c| c + 1);
        let mut area = vec![0.0; m];
        let mut shape = vec![[0.0; 2]; m];
        for (v, h) in halves.last().unwrap().iter().enumerate() {
            let c = coarse_of[v];
            let full = [2.0 * h[0], 2.0 * h[1]];
            area[c] += full[0] * full[1];
            shape[c][0] += full[0];
            shape[c][1] += full[1];
        }
        let next = (0..m)
            .map(|c| {
                let p = shape[c][0] * shape[c][1];
                // Python divides 0 by 0 here for zero-area boxes; keep the summed extents instead.
                let scale = if p > 0.0 { (area[c] / p).sqrt() } else { 1.0 };
                [0.5 * shape[c][0] * scale, 0.5 * shape[c][1] * scale]
            })
            .collect();
        halves.push(next);
    }
    halves
}

/// Distance from a box's centre to its border along the unit vector `u`.
pub fn reach(half: P, u: P) -> f64 {
    let mut r = f64::INFINITY;
    for k in 0..2 {
        if u[k] != 0.0 {
            r = r.min(half[k] / u[k].abs().max(1e-300));
        }
    }
    r
}

/// Half the diagonal of a box: the radius of its bounding circle.
pub fn radius(half: P) -> f64 {
    norm(half)
}

fn max_radius(half: &[P]) -> f64 {
    half.iter().map(|&h| radius(h)).fold(0.0, f64::max)
}

/// The gap between the two boxes of an edge, along the edge.
pub fn gap(pos: &[P], half: &[P], i: usize, j: usize) -> f64 {
    let v = sub(pos[j], pos[i]);
    let len = norm(v);
    let u = [v[0] / len.max(1e-300), v[1] / len.max(1e-300)];
    len - reach(half[i], u) - reach(half[j], u)
}

pub fn edge_gaps(pos: &[P], half: &[P], edges: &[[usize; 2]]) -> Vec<f64> {
    edges.iter().map(|&[i, j]| gap(pos, half, i, j)).collect()
}

/// The median gap between the boxes of the core's edges (core-indexed), at least `edge_len`.
pub fn core_gap(pos: &[P], core_edges: &[[usize; 2]], core: &[usize], half: &[P], edge_len: f64) -> f64 {
    if core_edges.is_empty() {
        return edge_len;
    }
    let gaps: Vec<f64> = core_edges.iter().map(|&[a, b]| gap(pos, half, core[a], core[b])).collect();
    edge_len.max(crate::geom::median(&gaps))
}

/// Pairs (i < j) of boxes less than `gap` apart along every axis, leaving out `exclude`.
pub fn touching(pos: &[P], half: &[P], gap: f64, exclude: &FastSet<[usize; 2]>) -> Vec<[usize; 2]> {
    if pos.len() < 2 {
        return Vec::new();
    }
    pairs_within(pos, 2.0 * max_radius(half) + gap)
        .into_iter()
        .filter(|&[i, j]| {
            (0..2).all(|k| (pos[i][k] - pos[j][k]).abs() < half[i][k] + half[j][k] + gap) && !exclude.contains(&[i, j])
        })
        .collect()
}

/// Boxes lying on (or within `gap` of) an edge that is not theirs, and the point beside the edge
/// where each would clear it by `gap`: (box, target) pairs.
pub fn edge_conflicts(pos: &[P], half: &[P], edges: &[[usize; 2]], gap: f64) -> Vec<(usize, P)> {
    let mut out = Vec::new();
    if edges.is_empty() || pos.len() < 3 {
        return out;
    }
    let rmax = max_radius(half);
    // A box can only conflict with an edge within rmax + gap of it: look in the grid cells
    // round each edge's bounding box, in vertex order, so the result is that of a full scan.
    let reach_out = rmax + gap;
    let cell = if reach_out > 0.0 { 2.0 * reach_out } else { 1.0 };
    let key = |x: f64, y: f64| ((x / cell).floor() as i64, (y / cell).floor() as i64);
    let mut grid: FastMap<(i64, i64), Vec<usize>> = FastMap::default();
    for (k, p) in pos.iter().enumerate() {
        grid.entry(key(p[0], p[1])).or_default().push(k);
    }
    let mut near: Vec<usize> = Vec::new();
    for &[i, j] in edges {
        let (a, b) = (pos[i], pos[j]);
        let seg = sub(b, a);
        let length = norm(seg);
        let mid = [0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1])];
        let r = 0.5 * length + rmax + gap;
        let l2 = (length * length).max(1e-300);
        let (x0, y0) = key(a[0].min(b[0]) - reach_out, a[1].min(b[1]) - reach_out);
        let (x1, y1) = key(a[0].max(b[0]) + reach_out, a[1].max(b[1]) + reach_out);
        near.clear();
        if ((x1 - x0 + 1) as f64) * ((y1 - y0 + 1) as f64) > pos.len() as f64 {
            near.extend(0..pos.len());
        } else {
            for cx in x0..=x1 {
                for cy in y0..=y1 {
                    if let Some(bucket) = grid.get(&(cx, cy)) {
                        near.extend_from_slice(bucket);
                    }
                }
            }
            near.sort_unstable();
        }
        for &k in &near {
            let p = pos[k];
            if k == i || k == j {
                continue;
            }
            let dm = sub(p, mid);
            if dm[0].abs() > r || dm[1].abs() > r || norm(dm) > r {
                continue;
            }
            let t = ((p[0] - a[0]) * seg[0] + (p[1] - a[1]) * seg[1]) / l2;
            if !(t > 0.0 && t < 1.0) {
                continue;
            }
            let foot = [a[0] + t * seg[0], a[1] + t * seg[1]];
            let off = sub(p, foot);
            let dist = norm(off);
            let u = if dist > 1e-12 * length.max(1e-300) {
                [off[0] / dist.max(1e-300), off[1] / dist.max(1e-300)]
            } else {
                let l = length.max(1e-300);
                [-seg[1] / l, seg[0] / l]
            };
            let clear = reach(half[k], u) + gap;
            if dist < clear {
                out.push((k, [foot[0] + clear * u[0], foot[1] + clear * u[1]]));
            }
        }
    }
    out
}

/// Push overlapping boxes apart until every pair is at least `gap` apart along some axis.
/// Each round resolves the pairs near enough to overlap one at a time, in order: a pair still
/// overlapping moves apart along the axis of least overlap, each box half the way.
pub fn separate(pos: &mut [P], half: &[P], gap: f64, max_rounds: usize) {
    if pos.len() < 2 {
        return;
    }
    let reach_max = 2.0 * max_radius(half) + gap;
    let tol = 1e-9 * gap.max(1e-12);
    for _ in 0..max_rounds {
        let mut moved = false;
        for [i, j] in pairs_within(pos, reach_max) {
            let d = sub(pos[j], pos[i]);
            let overlap = [half[i][0] + half[j][0] + gap - d[0].abs(), half[i][1] + half[j][1] + gap - d[1].abs()];
            if overlap[0] <= tol || overlap[1] <= tol {
                continue;
            }
            let axis = if overlap[1] < overlap[0] { 1 } else { 0 };
            let sign = if d[axis] > 0.0 || (d[axis] == 0.0 && i < j) { 1.0 } else { -1.0 };
            let shift = 0.5 * (overlap[axis] + tol) * sign;
            pos[i][axis] -= shift;
            pos[j][axis] += shift;
            moved = true;
        }
        if !moved {
            break;
        }
    }
}
