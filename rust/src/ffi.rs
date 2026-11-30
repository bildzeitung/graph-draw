//! The C interface (`include/graph_draw.h`).

use std::ffi::{CStr, c_char};

use crate::geom::P;

/// Lay out a graph; see `include/graph_draw.h`. Returns 0 on success, else an error code
/// (1 settings, 2 graph, 3 layout, 4 bad arguments) with a message in `error`.
///
/// # Safety
/// `edges` must point to `2 * m` values, `sizes` to `2 * n` values or be null, `settings`
/// to a NUL-terminated string or be null, `out` to room for `2 * n` values, and `error`
/// to `error_len` bytes or be null.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn gd_layout(
    n: usize,
    edges: *const u32,
    m: usize,
    sizes: *const f64,
    settings: *const c_char,
    out: *mut f64,
    error: *mut c_char,
    error_len: usize,
) -> i32 {
    let fail = |code: i32, msg: String| {
        if !error.is_null() && error_len > 0 {
            let bytes = msg.as_bytes();
            let k = bytes.len().min(error_len - 1);
            // SAFETY: the caller gives `error_len` writable bytes.
            unsafe {
                std::ptr::copy_nonoverlapping(bytes.as_ptr(), error as *mut u8, k);
                *error.add(k) = 0;
            }
        }
        code
    };
    if out.is_null() || (m > 0 && edges.is_null()) {
        return fail(4, "out and edges must not be null".into());
    }
    // SAFETY: lengths as documented.
    let flat = if m > 0 { unsafe { std::slice::from_raw_parts(edges, 2 * m) } } else { &[] };
    let pairs: Vec<[usize; 2]> = flat.as_chunks::<2>().0.iter().map(|e| [e[0] as usize, e[1] as usize]).collect();
    let boxes: Option<Vec<P>> = if sizes.is_null() {
        None
    } else {
        // SAFETY: as documented.
        let s = unsafe { std::slice::from_raw_parts(sizes, 2 * n) };
        Some(s.as_chunks::<2>().0.iter().map(|b| [b[0], b[1]]).collect())
    };
    let text = if settings.is_null() {
        String::new()
    } else {
        // SAFETY: NUL-terminated, as documented.
        match unsafe { CStr::from_ptr(settings) }.to_str() {
            Ok(t) => t.to_string(),
            Err(_) => return fail(1, "settings are not UTF-8".into()),
        }
    };
    match crate::layout_json(n, &pairs, boxes.as_deref(), &text) {
        Ok(pos) => {
            // SAFETY: room for 2 * n values, as documented.
            let dst = unsafe { std::slice::from_raw_parts_mut(out, 2 * n) };
            for (d, p) in dst.as_chunks_mut::<2>().0.iter_mut().zip(pos) {
                d.copy_from_slice(&p);
            }
            0
        }
        Err(e) => {
            let code = match e {
                crate::Error::Config(_) => 1,
                crate::Error::Graph(_) => 2,
                crate::Error::Layout(_) => 3,
            };
            fail(code, e.to_string())
        }
    }
}
