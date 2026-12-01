//! graph-draw's layout algorithm, ported from the Python reference (research program 5.1).
//!
//! The layout is the elastic-based multi-scale algorithm of D. M. Klein, *Elastic-Based
//! Multi-Scale Graph Drawing* (MSc thesis, Lakehead University, 2009), with the
//! extensions graph-draw uses for diagrams: pruned coarsening, leaf discs, vertex
//! sizes, contact struts, even edges and restarts. The Python package
//! (`src/graph_draw/`) is the reference; this crate is checked against it on scores
//! (docs/port/), since the two use different random number generators.
//!
//! One function, [`layout`], is exposed to Rust, and through bindings to C
//! ([`ffi`], `include/graph_draw.h`), Python (feature `python`) and WebAssembly
//! (feature `wasm`). Settings are a JSON object with the Python names
//! (`graph_draw.config.LayoutConfig`), optionally starting from a preset:
//! `{"preset": "diagram", "seed": 3}`.

pub mod coarsen;
pub mod config;
pub mod discs;
pub mod ffi;
pub mod geom;
pub mod interp;
pub mod multiscale;
pub mod pack;
pub mod rng;
pub mod sizes;
pub mod smooth;

#[cfg(feature = "python")]
mod python;
#[cfg(all(feature = "typst", target_arch = "wasm32"))]
mod typst;
#[cfg(feature = "wasm")]
mod wasm;

pub use config::Config;
pub use geom::{P, count_crossings};

#[derive(Debug, Clone, PartialEq)]
pub enum Error {
    /// Settings that are invalid or not ported.
    Config(String),
    /// A graph the algorithm doesn't accept (it must be simple, undirected and connected).
    Graph(String),
    /// Settings that can't be applied to this graph.
    Layout(String),
}

impl std::fmt::Display for Error {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Error::Config(m) => write!(f, "invalid settings: {m}"),
            Error::Graph(m) => write!(f, "unsupported graph: {m}"),
            Error::Layout(m) => write!(f, "layout error: {m}"),
        }
    }
}

impl std::error::Error for Error {}

/// Reject graphs the algorithm doesn't take: no vertices, edges out of range, self-loops
/// or duplicate edges. More than one component is allowed (see [`layout`]).
pub fn check_graph(n: usize, edges: &[[usize; 2]]) -> Result<(), Error> {
    if n == 0 {
        return Err(Error::Graph("the graph has no vertices".into()));
    }
    let mut seen = geom::FastSet::default();
    for &[a, b] in edges {
        if a >= n || b >= n {
            return Err(Error::Graph(format!("edge ({a}, {b}) names a vertex >= {n}")));
        }
        if a == b {
            return Err(Error::Graph(format!("self-loops are not supported; e.g. on vertex {a}")));
        }
        if !seen.insert((a.min(b), a.max(b))) {
            return Err(Error::Graph(format!("duplicate edges are not supported; e.g. {a} -- {b}")));
        }
    }
    Ok(())
}

/// Lay out a simple undirected graph of `n` vertices.
///
/// `sizes`, if given, is each vertex's box (width, height) in units of
/// `edge_strut_length`, and makes the layout size-aware. Returns each vertex's
/// centre. The same settings and seed give the same layout on every platform.
///
/// A connected graph is laid out as by the Python reference. A graph of several
/// components (which the reference refuses) has each laid out on its own, with a
/// seed drawn from the given one, and the drawings packed in rows ([`pack`]).
pub fn layout(n: usize, edges: &[[usize; 2]], sizes: Option<&[P]>, cfg: &Config) -> Result<Vec<P>, Error> {
    cfg.validate()?;
    check_graph(n, edges)?;
    if let Some(s) = sizes
        && (s.len() != n || s.iter().any(|b| !(b[0].is_finite() && b[1].is_finite() && b[0] >= 0.0 && b[1] >= 0.0)))
    {
        return Err(Error::Graph(format!("sizes must be {n} finite, non-negative (width, height) pairs")));
    }
    let mut rng = rng::Rng::new(cfg.seed.unwrap_or(0));
    let parts = pack::components(n, edges);
    if parts.len() == 1 {
        return multiscale::layout_connected(n, edges, cfg, &mut rng, sizes);
    }
    let mut drawings = Vec::with_capacity(parts.len());
    for part in &parts {
        let seed = rng.next_u64();
        drawings.push(pack::layout_part(part, edges, sizes, cfg, seed)?);
    }
    Ok(pack::pack(n, &parts, &drawings, sizes, pack::GAP * cfg.edge_strut_length))
}

/// [`layout`] with settings as JSON.
pub fn layout_json(n: usize, edges: &[[usize; 2]], sizes: Option<&[P]>, settings: &str) -> Result<Vec<P>, Error> {
    layout(n, edges, sizes, &Config::from_json(settings)?)
}
