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

use std::collections::HashSet;

use crate::geom::{Adj, COINCIDENT, P, centre, mean, norm, sub, unit};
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
}

/// Add each strut's two end points, weighted, to the right-hand side (eqs. 3.4, 3.5).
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
    rng: &mut Rng,
) {
    for (e, &[i, j]) in pairs.iter().enumerate() {
        let (pi, pj) = (pos[i], pos[j]);
        let u = unit(sub(pi, pj), COINCIDENT * length, rng);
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
    let edge_set: HashSet<[usize; 2]> =
        if contacts { crate::geom::orient(edges).into_iter().collect() } else { HashSet::new() };
    let edge_extra = if s.edge_lengths.is_none() { s.extra } else { None };
    let mut b = vec![[0.0; 2]; n];
    let mut added = vec![0.0; n];
    for _ in 0..s.iterations {
        b.iter_mut().for_each(|x| *x = [0.0; 2]);
        added.iter_mut().for_each(|x| *x = 0.0);
        if !edges.is_empty() && beta != 0.0 {
            add_struts(&mut b, &pos, edges, s.edge_strut, beta, edge_extra, s.edge_lengths, s.half, rng);
        }
        if !s.nn_pairs.is_empty() && gamma != 0.0 {
            add_struts(&mut b, &pos, s.nn_pairs, s.nn_strut, gamma, s.extra, None, s.half, rng);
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
        if let (Some(h), true) = (s.half, contacts) {
            let near = touching(&pos, h, gap, &edge_set);
            if !near.is_empty() {
                add_struts(&mut b, &pos, &near, gap, w_contact, None, None, Some(h), rng);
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
