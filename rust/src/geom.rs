//! Plane geometry and graph helpers shared by the algorithm modules.
//!
//! Graphs are a vertex count and a list of edges `[i, j]`, each undirected edge
//! once, no self-loops (`crate::check_graph` guarantees this for input graphs,
//! and coarsening keeps it).

use std::collections::{HashMap, HashSet};
use std::hash::{BuildHasherDefault, Hasher};

use crate::rng::Rng;

pub type P = [f64; 2];

/// FxHash (as in rustc): much faster than the default SipHash for the small integer keys of the
/// spatial grids and edge sets, which matters most in WebAssembly. Maps are only looked up, never
/// iterated, so the hash doesn't affect results.
#[derive(Default, Clone, Copy)]
pub struct Fx(u64);

impl Fx {
    fn add(&mut self, i: u64) {
        self.0 = (self.0.rotate_left(5) ^ i).wrapping_mul(0x517c_c1b7_2722_0a95);
    }
}

impl Hasher for Fx {
    fn finish(&self) -> u64 {
        self.0
    }
    fn write(&mut self, bytes: &[u8]) {
        for &b in bytes {
            self.add(b as u64);
        }
    }
    fn write_u64(&mut self, i: u64) {
        self.add(i);
    }
    fn write_i64(&mut self, i: i64) {
        self.add(i as u64);
    }
    fn write_usize(&mut self, i: usize) {
        self.add(i as u64);
    }
}

pub type FastMap<K, V> = HashMap<K, V, BuildHasherDefault<Fx>>;
pub type FastSet<K> = HashSet<K, BuildHasherDefault<Fx>>;

/// Points closer than this fraction of the relevant strut length count as coincident.
pub const COINCIDENT: f64 = 1e-12;

pub fn sub(a: P, b: P) -> P {
    [a[0] - b[0], a[1] - b[1]]
}

pub fn norm(a: P) -> f64 {
    libm::hypot(a[0], a[1])
}

/// `diff` normalised, or a random direction if it is shorter than `tol`.
pub fn unit(diff: P, tol: f64, rng: &mut Rng) -> P {
    let d = norm(diff);
    if d > tol { [diff[0] / d, diff[1] / d] } else { rng.direction() }
}

pub fn mean(pos: &[P]) -> P {
    let n = pos.len().max(1) as f64;
    let (x, y) = pos.iter().fold((0.0, 0.0), |(x, y), p| (x + p[0], y + p[1]));
    [x / n, y / n]
}

pub fn centre(pos: &mut [P]) {
    let m = mean(pos);
    for p in pos.iter_mut() {
        p[0] -= m[0];
        p[1] -= m[1];
    }
}

/// Median, averaging the two middle values of an even count (as NumPy's).
pub fn median(values: &[f64]) -> f64 {
    let mut v = values.to_vec();
    v.sort_by(f64::total_cmp);
    let k = v.len();
    if k == 0 {
        f64::NAN
    } else if k % 2 == 1 {
        v[k / 2]
    } else {
        0.5 * (v[k / 2 - 1] + v[k / 2])
    }
}

/// Edges with each pair ordered (min, max).
pub fn orient(edges: &[[usize; 2]]) -> Vec<[usize; 2]> {
    edges.iter().map(|&[a, b]| if a <= b { [a, b] } else { [b, a] }).collect()
}

/// Adjacency lists in compressed form, neighbours in edge order.
pub struct Adj {
    start: Vec<usize>,
    nbr: Vec<usize>,
}

impl Adj {
    pub fn new(n: usize, edges: &[[usize; 2]]) -> Self {
        let mut count = vec![0usize; n + 1];
        for &[a, b] in edges {
            count[a + 1] += 1;
            count[b + 1] += 1;
        }
        for v in 0..n {
            count[v + 1] += count[v];
        }
        let mut fill = count.clone();
        let mut nbr = vec![0usize; 2 * edges.len()];
        for &[a, b] in edges {
            nbr[fill[a]] = b;
            fill[a] += 1;
            nbr[fill[b]] = a;
            fill[b] += 1;
        }
        Adj { start: count, nbr }
    }

    pub fn of(&self, v: usize) -> &[usize] {
        &self.nbr[self.start[v]..self.start[v + 1]]
    }

    pub fn degree(&self, v: usize) -> usize {
        self.start[v + 1] - self.start[v]
    }
}

/// Pairs (i, j), i < j, at graph distance exactly two (thesis eq. 3.1), sorted.
pub fn neighbour_of_neighbour_pairs(n: usize, edges: &[[usize; 2]]) -> Vec<[usize; 2]> {
    let adj = Adj::new(n, edges);
    let mut near = vec![usize::MAX; n]; // near[w] == v: w is v or a neighbour of v
    let mut seen = vec![usize::MAX; n];
    let mut out = Vec::new();
    for v in 0..n {
        near[v] = v;
        for &u in adj.of(v) {
            near[u] = v;
        }
        let first = out.len();
        for &u in adj.of(v) {
            for &w in adj.of(u) {
                if w > v && near[w] != v && seen[w] != v {
                    seen[w] = v;
                    out.push([v, w]);
                }
            }
        }
        out[first..].sort_unstable();
    }
    out
}

/// Pairs (i < j) of points at most `r` apart, sorted, from a hash grid of cell `r`.
pub fn pairs_within(pos: &[P], r: f64) -> Vec<[usize; 2]> {
    let mut out = Vec::new();
    if pos.len() < 2 || r.is_nan() || r < 0.0 {
        return out;
    }
    let cell = if r > 0.0 { r } else { 1.0 };
    let key = |p: P| ((p[0] / cell).floor() as i64, (p[1] / cell).floor() as i64);
    let mut grid: FastMap<(i64, i64), Vec<usize>> = FastMap::default();
    for (i, &p) in pos.iter().enumerate() {
        grid.entry(key(p)).or_default().push(i);
    }
    let r2 = r * r;
    for (i, &p) in pos.iter().enumerate() {
        let (cx, cy) = key(p);
        for dx in -1..=1 {
            for dy in -1..=1 {
                if let Some(bucket) = grid.get(&(cx + dx, cy + dy)) {
                    for &j in bucket {
                        if j > i {
                            let d = sub(pos[j], p);
                            if d[0] * d[0] + d[1] * d[1] <= r2 {
                                out.push([i, j]);
                            }
                        }
                    }
                }
            }
        }
    }
    out.sort_unstable();
    out
}

/// Distance from each point to its nearest other point (infinite for a single point).
pub fn nearest_distances(pos: &[P]) -> Vec<f64> {
    let n = pos.len();
    let mut order: Vec<usize> = (0..n).collect();
    order.sort_by(|&a, &b| pos[a][0].total_cmp(&pos[b][0]));
    let mut best = vec![f64::INFINITY; n];
    for (rank, &i) in order.iter().enumerate() {
        let p = pos[i];
        for &j in order[rank + 1..].iter() {
            let dx = pos[j][0] - p[0];
            if dx >= best[i] {
                break;
            }
            let d = norm(sub(pos[j], p));
            if d < best[i] {
                best[i] = d;
            }
        }
        for &j in order[..rank].iter().rev() {
            let dx = p[0] - pos[j][0];
            if dx >= best[i] {
                break;
            }
            let d = norm(sub(pos[j], p));
            if d < best[i] {
                best[i] = d;
            }
        }
    }
    best
}

/// Exact number of crossing edge pairs in a straight-line drawing: interiors meeting at
/// one point, not counting edges that share a vertex, touch or overlap (as `count_crossings`).
pub fn count_crossings(pos: &[P], edges: &[[usize; 2]]) -> usize {
    let m = edges.len();
    let mut lo = vec![[0.0; 2]; m];
    let mut hi = vec![[0.0; 2]; m];
    for (e, &[a, b]) in edges.iter().enumerate() {
        for k in 0..2 {
            lo[e][k] = pos[a][k].min(pos[b][k]);
            hi[e][k] = pos[a][k].max(pos[b][k]);
        }
    }
    let mut order: Vec<usize> = (0..m).collect();
    order.sort_by(|&a, &b| lo[a][0].total_cmp(&lo[b][0]));
    let mut total = 0;
    for (r, &e) in order.iter().enumerate() {
        let [a, b] = edges[e];
        let (p, q) = (pos[a], pos[b]);
        let rr = sub(q, p);
        for &f in &order[r + 1..] {
            if lo[f][0] > hi[e][0] {
                break;
            }
            if lo[f][1] > hi[e][1] || hi[f][1] < lo[e][1] {
                continue;
            }
            let [c, d] = edges[f];
            if a == c || a == d || b == c || b == d {
                continue;
            }
            let (s0, s1) = (pos[c], pos[d]);
            let s = sub(s1, s0);
            let d1 = rr[0] * (s0[1] - p[1]) - rr[1] * (s0[0] - p[0]);
            let d2 = rr[0] * (s1[1] - p[1]) - rr[1] * (s1[0] - p[0]);
            let d3 = s[0] * (p[1] - s0[1]) - s[1] * (p[0] - s0[0]);
            let d4 = s[0] * (q[1] - s0[1]) - s[1] * (q[0] - s0[0]);
            if ((d1 > 0.0 && d2 < 0.0) || (d1 < 0.0 && d2 > 0.0)) && ((d3 > 0.0 && d4 < 0.0) || (d3 < 0.0 && d4 > 0.0))
            {
                total += 1;
            }
        }
    }
    total
}
