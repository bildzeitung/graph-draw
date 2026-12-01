//! Typst plugin bindings (feature `typst`): the WebAssembly protocol Typst's `plugin()` speaks,
//! byte buffers in and out, with no JavaScript glue (research program 5.4).
//!
//! Built for `wasm32-unknown-unknown` with `--features typst`, the module imports only Typst's
//! two protocol functions and exports `layout`.

#[link(wasm_import_module = "typst_env")]
unsafe extern "C" {
    fn wasm_minimal_protocol_send_result_to_host(ptr: *const u8, len: usize);
    fn wasm_minimal_protocol_write_args_to_buffer(ptr: *mut u8);
}

#[derive(serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    n: usize,
    #[serde(default)]
    edges: Vec<[usize; 2]>,
    #[serde(default)]
    sizes: Option<Vec<[f64; 2]>>,
    #[serde(default)]
    settings: Option<serde_json::Value>,
}

fn run(input: &[u8]) -> Result<String, String> {
    let req: Request = serde_json::from_slice(input).map_err(|e| format!("bad request: {e}"))?;
    if let Some(s) = &req.sizes
        && s.len() != req.n
    {
        return Err(format!("{} sizes for {} vertices", s.len(), req.n));
    }
    let settings = match &req.settings {
        Some(v) if v.is_object() => v.to_string(),
        Some(serde_json::Value::Null) | None => String::new(),
        Some(_) => return Err("settings must be a dictionary".into()),
    };
    let pos = crate::layout_json(req.n, &req.edges, req.sizes.as_deref(), &settings).map_err(|e| e.to_string())?;
    serde_json::to_string(&pos.into_iter().flatten().collect::<Vec<f64>>()).map_err(|e| e.to_string())
}

/// `layout(request)`: the request is JSON, `{"n": n, "edges": [[i, j], ...], "sizes": [[w, h],
/// ...], "settings": {...}}`, with sizes and settings optional. The result is JSON, the centres
/// flat `[x0, y0, x1, y1, ...]`, or an error message.
#[unsafe(no_mangle)]
pub extern "C" fn layout(len: usize) -> i32 {
    let mut input = vec![0u8; len];
    // SAFETY: Typst writes exactly the `len` bytes of the one argument.
    unsafe { wasm_minimal_protocol_write_args_to_buffer(input.as_mut_ptr()) };
    let (code, out) = match run(&input) {
        Ok(s) => (0, s),
        Err(e) => (1, e),
    };
    // SAFETY: Typst copies the bytes before this function returns.
    unsafe { wasm_minimal_protocol_send_result_to_host(out.as_ptr(), out.len()) };
    code
}
