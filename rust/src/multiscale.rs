//! The multi-scale driver (thesis §3.8-3.9, `multiscale.py`): hierarchy, per-level
//! smoothing with leaf discs, even edges, overlap removal and restarts.

use crate::Error;
use crate::coarsen::{Level, NONE, build_hierarchy};
use crate::config::Config;
use crate::discs::{disc_radii, edge_lengths as disc_edge_lengths, leaf_hubs, place_on_rings, room, sized_disc_radii};
use crate::geom::{P, centre, count_crossings, median, neighbour_of_neighbour_pairs, norm, sub};
use crate::interp::interpolate;
use crate::rng::Rng;
use crate::sizes::{core_gap, edge_gaps, level_halves, separate};
use crate::smooth::{Smooth, smooth};

/// Overlap removal leaves boxes at least this many edge strut lengths apart.
const SEPARATION_GAP: f64 = 0.1;
/// Largest allowed ratio between strut lengths on different levels, as a power of ten (1e12).
const MAX_LOG_RANGE: f64 = 12.0;

/// The edge strut length on every level, finest first: L times omega**k, and in the "excess"
/// mode times max(1, |V_k| / (2 |V_k+1|)) ** exponent for each level step below.
pub fn edge_strut_lengths(cfg: &Config, levels: &[Level]) -> Result<Vec<f64>, Error> {
    let top = levels.len() - 1;
    let excess = cfg.interlevel_mode == "excess";
    let boost: Vec<f64> = (0..top)
        .map(|k| {
            if excess {
                libm::pow((levels[k].n as f64 / levels[k + 1].n as f64 / 2.0).max(1.0), cfg.interlevel_exponent)
            } else {
                1.0
            }
        })
        .collect();
    let mut log = vec![0.0];
    for b in &boost {
        log.push(log.last().unwrap() + libm::log10(cfg.interlevel_scale * b));
    }
    let range =
        log.iter().cloned().fold(f64::NEG_INFINITY, f64::max) - log.iter().cloned().fold(f64::INFINITY, f64::min);
    if range > MAX_LOG_RANGE {
        return Err(Error::Layout(format!(
            "interlevel settings over this graph's {} coarsening levels make strut lengths span a factor of \
             1e{range:.0}; lower interlevel_scale or interlevel_exponent, or use coarsening = \"pruned\"",
            top + 1
        )));
    }
    let mut out = Vec::with_capacity(top + 1);
    let mut cum = 1.0;
    for k in 0..=top {
        if k > 0 {
            cum *= boost[k - 1];
        }
        out.push(cfg.edge_strut_length * libm::pow(cfg.interlevel_scale, k as f64) * cum);
    }
    Ok(out)
}

#[allow(clippy::too_many_arguments)]
fn smooth_level(
    cfg: &Config,
    pos: Vec<P>,
    n: usize,
    edges: &[[usize; 2]],
    iterations: usize,
    edge_len: f64,
    rng: &mut Rng,
    extra: Option<&[f64]>,
    edge_lengths: Option<&[f64]>,
    half: Option<&[P]>,
    contact_len: Option<f64>,
    (nn_len, c_len): (f64, f64),
    tilt: Option<&[P]>,
    gap: Option<&[P]>,
) -> Vec<P> {
    let struts = neighbour_of_neighbour_pairs(n, edges);
    let s = Smooth {
        iterations,
        edge_strut: edge_len,
        nn_strut: nn_len,
        centroid_len: c_len,
        nn_pairs: &struts,
        tolerance: cfg.tolerance,
        weights: [cfg.elastic_weight, cfg.edge_strut_weight, cfg.strut_weight],
        extra,
        edge_lengths,
        half,
        contact: (contact_len.unwrap_or(cfg.contact_gap * edge_len), cfg.contact_weight),
        edge_tilt: tilt,
        edge_gap: gap,
        repulsion: (cfg.box_repulsion > 0.0).then_some((
            cfg.box_repulsion,
            cfg.box_repulsion_reach,
            cfg.box_repulsion_scale,
        )),
    };
    smooth(pos, edges, &s, rng)
}

/// The arcs' mean unit vector; edge k (i < j) counts `flow[k]` times as an arc i -> j
/// (negative: j -> i).
fn mean_arc(pos: &[P], edges: &[[usize; 2]], flow: &[f64]) -> P {
    let mut w = [0.0; 2];
    for (&[i, j], &f) in edges.iter().zip(flow) {
        let d = sub(pos[j], pos[i]);
        let len = norm(d);
        if len > 0.0 {
            w[0] += f * d[0] / len;
            w[1] += f * d[1] / len;
        }
    }
    w
}

/// Turn the drawing about the origin so its arcs' mean direction points at `angle` degrees.
pub fn turn_flow(pos: &mut [P], edges: &[[usize; 2]], flow: &[f64], angle: f64) {
    let w = mean_arc(pos, edges, flow);
    if norm(w) == 0.0 {
        return;
    }
    let turn = angle.to_radians() - libm::atan2(w[1], w[0]);
    let (sin, cos) = (libm::sin(turn), libm::cos(turn));
    for p in pos.iter_mut() {
        *p = [cos * p[0] - sin * p[1], sin * p[0] + cos * p[1]];
    }
}

/// Per edge: `amount` (`flow_tilt` or `flow_gap`) times its net share of arcs times the direction d.
fn tilts(level: &Level, amount: f64, d: P) -> Vec<P> {
    level.flow_share().into_iter().map(|s| [amount * s * d[0], amount * s * d[1]]).collect()
}

/// Lay out a simple connected graph; with restarts, the best of several (fewest crossings x area).
pub fn layout_connected(
    n: usize,
    edges: &[[usize; 2]],
    cfg: &Config,
    rng: &mut Rng,
    sizes: Option<&[P]>,
) -> Result<Vec<P>, Error> {
    let mut cfg = cfg.clone();
    if n <= cfg.small_vertices {
        cfg.strut_factor = cfg.small_strut_factor;
    }
    if cfg.restarts <= 1 || n > cfg.restart_max_vertices || n < 3 {
        return layout_once(n, edges, &cfg, rng, sizes);
    }
    let seeds: Vec<u64> = (0..cfg.restarts).map(|_| rng.next_u64()).collect();
    let mut best: Option<(f64, Vec<P>)> = None;
    for seed in seeds {
        let pos = layout_once(n, edges, &cfg, &mut Rng::new(seed), sizes)?;
        let mut score = (count_crossings(&pos, edges) + 1) as f64;
        if let Some(sz) = sizes {
            let mut lo = [f64::INFINITY; 2];
            let mut hi = [f64::NEG_INFINITY; 2];
            let mut area = 0.0;
            for (p, s) in pos.iter().zip(sz) {
                for k in 0..2 {
                    lo[k] = lo[k].min(p[k] - 0.5 * s[k]);
                    hi[k] = hi[k].max(p[k] + 0.5 * s[k]);
                }
                area += s[0] * s[1];
            }
            score *= (hi[0] - lo[0]) * (hi[1] - lo[1]) / area.max(1e-300);
        }
        if best.as_ref().is_none_or(|(b, _)| score < *b) {
            best = Some((score, pos));
        }
    }
    Ok(best.unwrap().1)
}

/// One layout: the coarsest graph placed at random and smoothed, then each finer graph
/// initialised by interpolation and smoothed in turn.
pub fn layout_once(
    n: usize,
    edges: &[[usize; 2]],
    cfg: &Config,
    rng: &mut Rng,
    sizes: Option<&[P]>,
) -> Result<Vec<P>, Error> {
    if n <= 1 {
        return Ok(vec![[0.0; 2]; n]);
    }
    let levels = build_hierarchy(n, edges, cfg.coarsest_size, rng, cfg.coarsening == "pruned");
    let lengths = edge_strut_lengths(cfg, &levels)?;
    let halves = sizes.map(|s| level_halves(&levels, s));
    let top = levels.len() - 1;
    let mut pos: Vec<P> = Vec::new();
    let mut flow_dir: Option<P> = None;
    for k in (0..=top).rev() {
        let level = &levels[k];
        let edge_len = lengths[k];
        let (nn_len, c_len) = (cfg.strut_factor * edge_len, cfg.centroid_factor * edge_len);
        if k == top {
            let spread = edge_len * (level.n as f64).sqrt().max(1.0);
            pos = (0..level.n).map(|_| [rng.range(-spread, spread), rng.range(-spread, spread)]).collect();
        } else {
            pos = interpolate(level, &pos, edge_len, rng);
        }
        let half = halves.as_ref().map(|h| h[k].as_slice());
        let tilt: Option<Vec<P>> = flow_dir.filter(|_| cfg.flow_tilt > 0.0).map(|d| tilts(level, cfg.flow_tilt, d));
        let gap: Option<Vec<P>> = flow_dir.filter(|_| cfg.flow_gap > 0.0).map(|d| tilts(level, cfg.flow_gap, d));
        let hub_of = if cfg.leaf_discs { leaf_hubs(level.n, &level.edges) } else { vec![NONE; level.n] };
        if hub_of.iter().any(|&h| h != NONE) {
            // Leaf discs: smooth the vertices that are not leaves, then put the leaves on rings.
            let (rho, extra_all) = match half {
                Some(h) => sized_disc_radii(level.n, &level.edges, &hub_of, edge_len, cfg.leaf_spacing, h),
                None => {
                    let rho = disc_radii(level.n, &level.edges, &hub_of, edge_len, cfg.leaf_spacing);
                    let extra = rho.iter().map(|r| r - edge_len).collect();
                    (rho, extra)
                }
            };
            let core: Vec<usize> = (0..level.n).filter(|&v| hub_of[v] == NONE).collect();
            let mut index = vec![NONE; level.n];
            for (i, &v) in core.iter().enumerate() {
                index[v] = i;
            }
            let kept: Vec<usize> =
                (0..level.edges.len()).filter(|&e| level.edges[e].iter().all(|&v| index[v] != NONE)).collect();
            let core_edges: Vec<[usize; 2]> =
                kept.iter().map(|&e| [index[level.edges[e][0]], index[level.edges[e][1]]]).collect();
            let core_tilt: Option<Vec<P>> = tilt.as_ref().map(|t| kept.iter().map(|&e| t[e]).collect());
            let core_gap_vecs: Option<Vec<P>> = gap.as_ref().map(|t| kept.iter().map(|&e| t[e]).collect());
            let extra: Vec<f64> = core.iter().map(|&v| extra_all[v]).collect();
            let lens = disc_edge_lengths(core.len(), &core_edges, &extra, edge_len);
            let core_half: Option<Vec<P>> = half.map(|h| core.iter().map(|&v| h[v]).collect());
            let core_pos: Vec<P> = core.iter().map(|&v| pos[v]).collect();
            let core_pos = smooth_level(
                cfg,
                core_pos,
                core.len(),
                &core_edges,
                cfg.iterations,
                edge_len,
                rng,
                Some(&extra),
                Some(&lens),
                core_half.as_deref(),
                None,
                (nn_len, c_len),
                core_tilt.as_deref(),
                core_gap_vecs.as_deref(),
            );
            for (&v, p) in core.iter().zip(core_pos) {
                pos[v] = p;
            }
            let leaf_gap = match half {
                Some(h) => core_gap(&pos, &core_edges, &core, h, edge_len),
                None => edge_len,
            };
            let rings = room(&pos, &core, &rho);
            place_on_rings(&mut pos, &hub_of, &level.edges, &rings, rng, half, leaf_gap);
            centre(&mut pos);
        } else {
            pos = smooth_level(
                cfg,
                pos,
                level.n,
                &level.edges,
                cfg.iterations,
                edge_len,
                rng,
                None,
                None,
                half,
                None,
                (nn_len, c_len),
                tilt.as_deref(),
                gap.as_deref(),
            );
        }
        if k == top
            && let Some(angle) = cfg.flow_angle
        {
            turn_flow(&mut pos, &level.edges, &level.flow, angle);
        }
        if k == top && (cfg.flow_tilt > 0.0 || cfg.flow_gap > 0.0) {
            // the coarsest drawing settles the direction every finer level leans towards
            let w = mean_arc(&pos, &level.edges, &level.flow);
            let len = norm(w);
            if len > 0.0 {
                flow_dir = Some([w[0] / len, w[1] / len]);
            }
        }
    }
    let fine_edges = &levels[0].edges;
    let fine_tilt: Option<Vec<P>> =
        flow_dir.filter(|_| cfg.flow_tilt > 0.0).map(|d| tilts(&levels[0], cfg.flow_tilt, d));
    let fine_gap: Option<Vec<P>> = flow_dir.filter(|_| cfg.flow_gap > 0.0).map(|d| tilts(&levels[0], cfg.flow_gap, d));
    if let (Some(h), true) = (&halves, cfg.even_edges > 0) {
        // Even out edge gaps (5.2.1): smooth the finest level again, each edge strut aiming at the
        // median gap drawn, rescaled each round by median / its gap.
        let base = lengths[0];
        let nn0 = cfg.strut_factor * base;
        let mut target: Option<Vec<f64>> = None;
        for _ in 0..cfg.even_rounds {
            let gaps = edge_gaps(&pos, &h[0], fine_edges);
            let med = base.max(median(&gaps));
            let t = match target {
                None => vec![med; fine_edges.len()],
                Some(t) => t.iter().zip(&gaps).map(|(t, g)| t * (med / g.max(1e-3 * med)).clamp(0.5, 2.0)).collect(),
            };
            pos = smooth_level(
                cfg,
                pos,
                n,
                fine_edges,
                cfg.even_edges,
                med,
                rng,
                None,
                Some(&t),
                Some(&h[0]),
                Some(cfg.contact_gap * base),
                (nn0, cfg.centroid_factor * base),
                fine_tilt.as_deref(),
                fine_gap.as_deref(),
            );
            target = Some(t);
        }
    }
    if let (Some(h), true) = (&halves, cfg.overlap_removal) {
        separate(&mut pos, &h[0], SEPARATION_GAP * cfg.edge_strut_length, 1000);
        centre(&mut pos);
    }
    Ok(pos)
}
