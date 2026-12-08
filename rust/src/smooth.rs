//! The elastic model and its Gauss-Seidel smoothing (thesis §3.1-3.6, `smoothing.py`).
//!
//! Each iteration places the temporarily fixed vertices (strut end points, centroid
//! repulsion vertices, contact targets) from the current layout, then sweeps the
//! free vertices in index order:
//!
//!   v_i = (alpha * sum of neighbours + beta * edge-strut ends + gamma * nn-strut ends
//!          + c_i + contacts) / deg_H(v_i)
//!
//! with deg_H(v_i) = (alpha + beta) deg(v_i) + gamma #nn-struts(v_i) + 1 + contact weights.
//! Neighbours already swept this iteration contribute their new positions, which is
//! the lower-triangular solve the Python code does with SciPy.

use crate::geom::{Adj, COINCIDENT, FastSet, P, centre, mean, norm, sub, unit};
use crate::rng::Rng;
use crate::sizes::{edge_conflicts, reach, touching};

pub struct Smooth<'a> {
    pub iterations: usize,
    pub edge_strut: f64,
    pub nn_strut: f64,
    pub centroid_len: f64,
    pub nn_pairs: &'a [[usize; 2]],
    pub tolerance: f64,
    /// (alpha, beta, gamma): edge elastics, edge struts, neighbour-of-neighbour struts.
    pub weights: [f64; 3],
    /// Per vertex: lengthens every neighbour-of-neighbour strut by extra_i + extra_j (leaf discs).
    pub extra: Option<&'a [f64]>,
    /// Per edge: each edge strut's length.
    pub edge_lengths: Option<&'a [f64]>,
    /// Per vertex box half-extents: lengths are measured between box borders.
    pub half: Option<&'a [P]>,
    /// (gap, weight) of contact struts, with `half`.
    pub contact: (f64, f64),
    /// Per edge: a vector t_k added to the edge's direction i -> j before its strut is placed,
    /// so the strut leans that way (directed input; `flow_tilt` times share times d).
    pub edge_tilt: Option<&'a [P]>,
    /// Box repulsion: (weight, reach in edge strut lengths, ellipse scale), with `half`. See
    /// [`add_repulsion`].
    pub repulsion: Option<(f64, f64, f64)>,
    /// Per edge: a vector g_k = weight times share times d for the one-sided flow gap (directed
    /// input). See [`add_flow_gap`].
    pub edge_gap: Option<&'a [P]>,
}

/// The one-sided flow gap: for edge k = (i, j) with g_k != 0, w = g_k / |g_k| is the way the
/// arc should point (i -> j along d for an arc i -> j). Where j is less than a* = L + (i's and
/// j's half-extents along w) ahead of i along w, both boxes' targets move apart along w by
/// half the shortfall each, with weight |g_k|. How far apart they are across w is left alone.
fn add_flow_gap(
    b: &mut [P],
    added: &mut [f64],
    pos: &[P],
    edges: &[[usize; 2]],
    half: Option<&[P]>,
    length: f64,
    gap: &[P],
) {
    for (e, &[i, j]) in edges.iter().enumerate() {
        let weight = norm(gap[e]);
        if weight <= 0.0 {
            continue;
        }
        let w = [gap[e][0] / weight, gap[e][1] / weight];
        let ext = |v: usize| half.map_or(0.0, |h| h[v][0] * w[0].abs() + h[v][1] * w[1].abs());
        let q = sub(pos[j], pos[i]);
        let ahead = q[0] * w[0] + q[1] * w[1];
        let want = length + ext(i) + ext(j);
        if ahead >= want {
            continue;
        }
        let move_by = 0.5 * (want - ahead);
        b[i][0] += weight * (pos[i][0] - move_by * w[0]);
        b[i][1] += weight * (pos[i][1] - move_by * w[1]);
        b[j][0] += weight * (pos[j][0] + move_by * w[0]);
        b[j][1] += weight * (pos[j][1] + move_by * w[1]);
        added[i] += weight;
        added[j] += weight;
    }
}

/// The radius along unit `u` of the ellipse through a box's corners, times `scale`: semi-axes
/// scale * sqrt(2) times the box's half-extents, so it has the box's proportions (at scale 1 it
/// clears the box by about 0.41 of its size on each axis).
fn ellipse_reach(half: P, u: P, scale: f64) -> f64 {
    let k = scale * std::f64::consts::SQRT_2;
    let (a, b) = (k * half[0], k * half[1]);
    if a <= 0.0 || b <= 0.0 {
        return 0.0;
    }
    1.0 / ((u[0] / a).powi(2) + (u[1] / b).powi(2)).sqrt()
}

/// Box repulsion between every pair of boxes not joined by an edge whose ellipses (through each
/// box's corners) are within `reach` edge strut lengths L of each other along the line between
/// the centres. With g that gap, each box's target moves L * k(g) away from the other: k = 1
/// where the ellipses overlap (g <= 0), and beyond, L/(L + g) falling smoothly to 0 at the
/// reach. Weight `weight` per pair on each box.
#[allow(clippy::too_many_arguments)]
fn add_repulsion(
    b: &mut [P],
    added: &mut [f64],
    pos: &[P],
    half: &[P],
    length: f64,
    (weight, reach, scale): (f64, f64, f64),
    exclude: &FastSet<[usize; 2]>,
    rng: &mut Rng,
) {
    let cut = reach * length;
    let rmax = half.iter().map(|h| scale * std::f64::consts::SQRT_2 * h[0].max(h[1])).fold(0.0, f64::max);
    let tail = length / (length + cut);
    for [i, j] in crate::geom::pairs_within(pos, 2.0 * rmax + cut) {
        if exclude.contains(&[i, j]) {
            continue;
        }
        let q = sub(pos[i], pos[j]);
        let d = norm(q);
        let u = unit(q, COINCIDENT * length, rng); // from j to i
        let g = d - ellipse_reach(half[i], u, scale) - ellipse_reach(half[j], u, scale);
        if g >= cut {
            continue;
        }
        let k = if g <= 0.0 { 1.0 } else { (length / (length + g) - tail) / (1.0 - tail) };
        let push = length * k;
        b[i][0] += weight * (pos[i][0] + push * u[0]);
        b[i][1] += weight * (pos[i][1] + push * u[1]);
        b[j][0] += weight * (pos[j][0] - push * u[0]);
        b[j][1] += weight * (pos[j][1] - push * u[1]);
        added[i] += weight;
        added[j] += weight;
    }
}

/// Add each strut's two end points, weighted, to the right-hand side (eqs. 3.4, 3.5).
///
/// With `tilt`, strut k lies along unit((p_j - p_i)/|p_j - p_i| + t_k) instead, turning the pair.
#[allow(clippy::too_many_arguments)]
fn add_struts(
    b: &mut [P],
    pos: &[P],
    pairs: &[[usize; 2]],
    length: f64,
    weight: f64,
    extra: Option<&[f64]>,
    lengths: Option<&[f64]>,
    half: Option<&[P]>,
    tilt: Option<&[P]>,
    rng: &mut Rng,
) {
    for (e, &[i, j]) in pairs.iter().enumerate() {
        let (pi, pj) = (pos[i], pos[j]);
        let mut u = unit(sub(pi, pj), COINCIDENT * length, rng);
        if let Some(t) = tilt {
            // u points from j to i, so the arc's direction i -> j is -u
            u = unit([u[0] - t[e][0], u[1] - t[e][1]], COINCIDENT, rng);
        }
        let mut full = match (lengths, extra) {
            (Some(l), _) => l[e],
            (None, Some(x)) => length + x[i] + x[j],
            (None, None) => length,
        };
        if let Some(h) = half {
            full += reach(h[i], u) + reach(h[j], u);
        }
        let mid = [0.5 * (pi[0] + pj[0]), 0.5 * (pi[1] + pj[1])];
        let step = [0.5 * full * u[0], 0.5 * full * u[1]];
        b[i][0] += weight * (mid[0] + step[0]);
        b[i][1] += weight * (mid[1] + step[1]);
        b[j][0] += weight * (mid[0] - step[0]);
        b[j][1] += weight * (mid[1] - step[1]);
    }
}

/// Run up to `s.iterations` smoothing iterations and return the new positions, centred.
pub fn smooth(mut pos: Vec<P>, edges: &[[usize; 2]], s: &Smooth, rng: &mut Rng) -> Vec<P> {
    let n = pos.len();
    if n <= 1 || s.iterations == 0 {
        return pos;
    }
    let [alpha, beta, gamma] = s.weights;
    let adj = Adj::new(n, edges);
    let mut nn_count = vec![0.0; n];
    for &[i, j] in s.nn_pairs {
        nn_count[i] += 1.0;
        nn_count[j] += 1.0;
    }
    let deg_h: Vec<f64> = (0..n).map(|v| (alpha + beta) * adj.degree(v) as f64 + gamma * nn_count[v] + 1.0).collect();
    let (gap, w_contact) = s.contact;
    let contacts = s.half.is_some() && w_contact > 0.0;
    let repel = s.repulsion.filter(|r| r.0 > 0.0 && s.half.is_some());
    let edge_set: FastSet<[usize; 2]> =
        if contacts || repel.is_some() { crate::geom::orient(edges).into_iter().collect() } else { FastSet::default() };
    let edge_extra = if s.edge_lengths.is_none() { s.extra } else { None };
    let mut b = vec![[0.0; 2]; n];
    let mut added = vec![0.0; n];
    for _ in 0..s.iterations {
        b.iter_mut().for_each(|x| *x = [0.0; 2]);
        added.iter_mut().for_each(|x| *x = 0.0);
        if !edges.is_empty() && beta != 0.0 {
            add_struts(&mut b, &pos, edges, s.edge_strut, beta, edge_extra, s.edge_lengths, s.half, s.edge_tilt, rng);
        }
        if !s.nn_pairs.is_empty() && gamma != 0.0 {
            add_struts(&mut b, &pos, s.nn_pairs, s.nn_strut, gamma, s.extra, None, s.half, None, rng);
        }
        if let Some(h) = s.half
            && alpha != 0.0
        {
            // Elastics between box borders: each pulls v_i towards where the boxes touch,
            // v_j + (reach_i + reach_j) u_ji; the offset joins the right-hand side.
            for &[i, j] in edges {
                let u = unit(sub(pos[i], pos[j]), COINCIDENT * s.edge_strut, rng);
                let r = alpha * (reach(h[i], u) + reach(h[j], u));
                b[i][0] += r * u[0];
                b[i][1] += r * u[1];
                b[j][0] -= r * u[0];
                b[j][1] -= r * u[1];
            }
        }
        // Centroid repulsion vertices: L_c beyond each vertex, away from the centroid (eq. 3.3).
        let c = mean(&pos);
        for v in 0..n {
            let mut p = pos[v];
            if s.centroid_len != 0.0 {
                let u = unit(sub(p, c), COINCIDENT * s.edge_strut, rng);
                p = [p[0] + s.centroid_len * u[0], p[1] + s.centroid_len * u[1]];
            }
            b[v][0] += p[0];
            b[v][1] += p[1];
        }
        if let (Some(h), Some(r)) = (s.half, repel) {
            add_repulsion(&mut b, &mut added, &pos, h, s.edge_strut, r, &edge_set, rng);
        }
        if let (Some(h), true) = (s.half, contacts) {
            let near = touching(&pos, h, gap, &edge_set);
            if !near.is_empty() {
                add_struts(&mut b, &pos, &near, gap, w_contact, None, None, Some(h), None, rng);
                for &[i, j] in &near {
                    added[i] += w_contact;
                    added[j] += w_contact;
                }
            }
            for (k, target) in edge_conflicts(&pos, h, edges, gap) {
                b[k][0] += w_contact * target[0];
                b[k][1] += w_contact * target[1];
                added[k] += w_contact;
            }
        }
        if let Some(g) = s.edge_gap {
            add_flow_gap(&mut b, &mut added, &pos, edges, s.half, s.edge_strut, g);
        }
        let mut moved = 0.0;
        for i in 0..n {
            let mut x = b[i];
            for &j in adj.of(i) {
                x[0] += alpha * pos[j][0];
                x[1] += alpha * pos[j][1];
            }
            let d = deg_h[i] + added[i];
            let new = [x[0] / d, x[1] / d];
            moved += norm(sub(new, pos[i]));
            pos[i] = new;
        }
        if s.tolerance > 0.0 && moved / n as f64 / s.edge_strut < s.tolerance {
            break;
        }
    }
    centre(&mut pos);
    pos
}
