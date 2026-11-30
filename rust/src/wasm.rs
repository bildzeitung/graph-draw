//! WebAssembly bindings (feature `wasm`), for JavaScript hosts such as Cytoscape.js and Mermaid.

use wasm_bindgen::prelude::*;

/// Lay out a graph. `edges` is a flat array [i0, j0, i1, j1, ...], `sizes` an optional flat
/// [w0, h0, w1, h1, ...], `settings` a JSON object of settings. Returns flat [x0, y0, x1, y1, ...].
#[wasm_bindgen]
pub fn layout(n: u32, edges: &[u32], sizes: Option<Vec<f64>>, settings: &str) -> Result<Vec<f64>, JsError> {
    let pairs: Vec<[usize; 2]> = edges.as_chunks::<2>().0.iter().map(|e| [e[0] as usize, e[1] as usize]).collect();
    let boxes: Option<Vec<[f64; 2]>> = sizes.map(|s| s.as_chunks::<2>().0.to_vec());
    let pos =
        crate::layout_json(n as usize, &pairs, boxes.as_deref(), settings).map_err(|e| JsError::new(&e.to_string()))?;
    Ok(pos.into_iter().flatten().collect())
}
