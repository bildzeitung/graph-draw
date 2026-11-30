//! Python bindings (feature `python`): `graph_draw_core.layout`.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

/// layout(n, edges, sizes=None, settings="{}") -> list of (x, y)
///
/// Lay out a simple connected graph. ``edges`` are (i, j) pairs, ``sizes`` optional
/// (width, height) boxes, ``settings`` a JSON object of LayoutConfig settings, with an
/// optional "preset".
#[pyfunction]
#[pyo3(signature = (n, edges, sizes=None, settings="{}"))]
fn layout(
    py: Python<'_>,
    n: usize,
    edges: Vec<[usize; 2]>,
    sizes: Option<Vec<[f64; 2]>>,
    settings: &str,
) -> PyResult<Vec<[f64; 2]>> {
    let settings = settings.to_string();
    py.detach(|| crate::layout_json(n, &edges, sizes.as_deref(), &settings))
        .map_err(|e| PyValueError::new_err(e.to_string()))
}

/// count_crossings(positions, edges) -> int
#[pyfunction]
fn count_crossings(positions: Vec<[f64; 2]>, edges: Vec<[usize; 2]>) -> usize {
    crate::count_crossings(&positions, &edges)
}

#[pymodule]
fn graph_draw_core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(layout, m)?)?;
    m.add_function(wrap_pyfunction!(count_crossings, m)?)?;
    Ok(())
}
