//! End-to-end checks of the port: valid layouts for every preset, determinism, errors, boxes.

use graph_draw_core::{Config, Error, P, count_crossings, layout, layout_json};

fn grid(w: usize, h: usize) -> (usize, Vec<[usize; 2]>) {
    let mut e = Vec::new();
    for y in 0..h {
        for x in 0..w {
            let v = y * w + x;
            if x + 1 < w {
                e.push([v, v + 1]);
            }
            if y + 1 < h {
                e.push([v, v + w]);
            }
        }
    }
    (w * h, e)
}

fn tree(n: usize) -> Vec<[usize; 2]> {
    (1..n).map(|v| [(v - 1) / 3, v]).collect()
}

fn boxes(n: usize) -> Vec<P> {
    (0..n).map(|v| [0.8 + 0.2 * (v % 7) as f64, 0.5]).collect()
}

fn overlapping(pos: &[P], size: &[P]) -> usize {
    let mut k = 0;
    for i in 0..pos.len() {
        for j in i + 1..pos.len() {
            let dx = (pos[i][0] - pos[j][0]).abs() - 0.5 * (size[i][0] + size[j][0]);
            let dy = (pos[i][1] - pos[j][1]).abs() - 0.5 * (size[i][1] + size[j][1]);
            if dx < -1e-9 && dy < -1e-9 {
                k += 1;
            }
        }
    }
    k
}

#[test]
fn every_preset_gives_a_finite_layout() {
    let (n, e) = grid(8, 6);
    for preset in ["default", "thesis", "diagram", "mindmap"] {
        let pos = layout_json(n, &e, None, &format!(r#"{{"preset": "{preset}", "seed": 1}}"#)).unwrap();
        assert_eq!(pos.len(), n);
        assert!(pos.iter().flatten().all(|x| x.is_finite()), "{preset}");
        let spread = pos.iter().map(|p| p[0].abs() + p[1].abs()).fold(0.0, f64::max);
        assert!(spread > 0.5, "{preset} collapsed");
    }
}

#[test]
fn a_grid_is_mostly_drawn_without_crossings() {
    // A few starts fold the grid, about as often as in Python (about 7% of 6 x 6 grids, docs/port/).
    let (n, e) = grid(6, 6);
    let clean = (0..40)
        .filter(|seed| count_crossings(&layout_json(n, &e, None, &format!(r#"{{"seed": {seed}}}"#)).unwrap(), &e) == 0)
        .count();
    assert!(clean >= 32, "{clean} of 40");
}

#[test]
fn the_same_seed_gives_the_same_layout() {
    let e = tree(40);
    let a = layout_json(40, &e, Some(&boxes(40)), r#"{"preset": "mindmap", "seed": 7}"#).unwrap();
    let b = layout_json(40, &e, Some(&boxes(40)), r#"{"preset": "mindmap", "seed": 7}"#).unwrap();
    let c = layout_json(40, &e, Some(&boxes(40)), r#"{"preset": "mindmap", "seed": 8}"#).unwrap();
    assert_eq!(a, b);
    assert_ne!(a, c);
}

#[test]
fn boxes_do_not_overlap() {
    let (n, mut e) = grid(5, 5);
    e.push([0, 24]);
    for preset in ["diagram", "mindmap", "default"] {
        let size = boxes(n);
        let pos = layout_json(n, &e, Some(&size), &format!(r#"{{"preset": "{preset}", "seed": 2}}"#)).unwrap();
        assert_eq!(overlapping(&pos, &size), 0, "{preset}");
    }
    let e = tree(60);
    let size = boxes(60);
    let pos = layout_json(60, &e, Some(&size), r#"{"preset": "mindmap", "seed": 2}"#).unwrap();
    assert_eq!(overlapping(&pos, &size), 0);
}

#[test]
fn small_graphs() {
    assert_eq!(layout_json(1, &[], None, "").unwrap(), vec![[0.0, 0.0]]);
    let pos = layout_json(2, &[[0, 1]], None, r#"{"preset": "diagram"}"#).unwrap();
    assert!((pos[0][0] - pos[1][0]).hypot(pos[0][1] - pos[1][1]) > 0.1);
    let star: Vec<[usize; 2]> = (1..12).map(|v| [0, v]).collect();
    let pos = layout_json(12, &star, Some(&boxes(12)), r#"{"preset": "mindmap"}"#).unwrap();
    assert!(pos.iter().flatten().all(|x| x.is_finite()));
}

#[test]
fn bad_graphs_and_settings_are_refused() {
    let cfg = Config::default();
    assert!(matches!(layout(0, &[], None, &cfg), Err(Error::Graph(_))));
    assert!(matches!(layout(2, &[[0, 0]], None, &cfg), Err(Error::Graph(_))));
    assert!(matches!(layout(2, &[[0, 1], [1, 0]], None, &cfg), Err(Error::Graph(_))));
    assert!(matches!(layout(2, &[[0, 2]], None, &cfg), Err(Error::Graph(_))));
    assert!(matches!(layout(2, &[[0, 1]], Some(&[[1.0, 1.0]]), &cfg), Err(Error::Graph(_))));
    assert!(matches!(Config::from_json(r#"{"long_range_samples": 16}"#), Err(Error::Config(_))));
    assert!(matches!(Config::from_json(r#"{"preset": "nope"}"#), Err(Error::Config(_))));
    assert!(matches!(Config::from_json(r#"{"strut_factr": 2}"#), Err(Error::Config(_))));
    assert!(matches!(Config::from_json(r#"{"strut_factor": -1}"#), Err(Error::Config(_))));
}

#[test]
fn presets_match_python() {
    let d = Config::preset("diagram").unwrap();
    assert_eq!((d.strut_factor, d.iterations, d.restarts, d.leaf_discs), (8.0, 50, 8, false));
    let m = Config::preset("mindmap").unwrap();
    assert_eq!((m.strut_factor, m.small_vertices, m.leaf_discs, m.even_rounds), (3.0, 0, true, 2));
    let t = Config::preset("thesis").unwrap();
    assert_eq!((t.coarsening.as_str(), t.centroid_factor, t.interlevel_scale), ("walshaw", 2.0, 1.0));
}

#[test]
fn components_are_packed_apart() {
    // Two grids, a path, a triangle and two isolated vertices.
    let (n1, mut e) = grid(5, 4);
    let (n2, e2) = grid(3, 3);
    e.extend(e2.iter().map(|&[a, b]| [a + n1, b + n1]));
    let base = n1 + n2;
    e.extend([
        [base, base + 1],
        [base + 1, base + 2],
        [base + 3, base + 4],
        [base + 4, base + 5],
        [base + 5, base + 3],
    ]);
    let n = base + 8;
    let size = boxes(n);
    for preset in ["diagram", "default"] {
        let settings = format!(r#"{{"preset": "{preset}", "seed": 5}}"#);
        let pos = layout_json(n, &e, Some(&size), &settings).unwrap();
        assert_eq!(overlapping(&pos, &size), 0, "{preset}");
        assert_eq!(pos, layout_json(n, &e, Some(&size), &settings).unwrap());
        let parts = graph_draw_core::pack::components(n, &e);
        assert_eq!(parts.len(), 6);
        // Bounding boxes of different components don't meet.
        let bb: Vec<[f64; 4]> = parts
            .iter()
            .map(|part| {
                part.iter().fold([f64::INFINITY, f64::INFINITY, f64::NEG_INFINITY, f64::NEG_INFINITY], |b, &v| {
                    let (x, y, w, h) = (pos[v][0], pos[v][1], size[v][0] / 2.0, size[v][1] / 2.0);
                    [b[0].min(x - w), b[1].min(y - h), b[2].max(x + w), b[3].max(y + h)]
                })
            })
            .collect();
        for a in 0..bb.len() {
            for b in a + 1..bb.len() {
                let apart =
                    bb[a][2] <= bb[b][0] || bb[b][2] <= bb[a][0] || bb[a][3] <= bb[b][1] || bb[b][3] <= bb[a][1];
                assert!(apart, "{preset}: components {a} and {b} overlap");
            }
        }
    }
    // Without boxes too.
    let pos = layout_json(n, &e, None, r#"{"seed": 1}"#).unwrap();
    assert!(pos.iter().flatten().all(|x| x.is_finite()));
}

#[test]
fn a_connected_graph_is_laid_out_as_before() {
    // Packing only applies to several components: one component goes straight through.
    let (n, e) = grid(4, 4);
    let cfg = Config::from_json(r#"{"seed": 9}"#).unwrap();
    let direct =
        graph_draw_core::multiscale::layout_connected(n, &e, &cfg, &mut graph_draw_core::rng::Rng::new(9), None);
    assert_eq!(layout(n, &e, None, &cfg).unwrap(), direct.unwrap());
}
