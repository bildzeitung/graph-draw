//! Layout settings: the same names, defaults and presets as `graph_draw.config.LayoutConfig`.
//!
//! The port covers the diagram path (research program 5.1): the thesis model,
//! pruned coarsening, the excess interlevel factor, leaf discs, vertex sizes,
//! contact struts, even edges, restarts and small-graph struts. Settings the port
//! doesn't implement are accepted at their defaults, so a whole Python config can
//! be passed, and refused otherwise.

use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};

use crate::Error;

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Config {
    pub iterations: usize,
    pub edge_strut_length: f64,
    pub strut_factor: f64,
    pub centroid_factor: f64,
    pub interlevel_scale: f64,
    /// "excess" or "fixed" ("vertices" and "diameter" are not ported).
    pub interlevel_mode: String,
    pub interlevel_exponent: f64,
    pub coarsest_size: usize,
    /// "pruned" or "walshaw".
    pub coarsening: String,
    pub tolerance: f64,
    pub elastic_weight: f64,
    pub edge_strut_weight: f64,
    pub strut_weight: f64,
    pub leaf_discs: bool,
    pub leaf_spacing: f64,
    pub overlap_removal: bool,
    pub contact_gap: f64,
    pub contact_weight: f64,
    pub even_edges: usize,
    pub even_rounds: usize,
    pub restarts: usize,
    pub restart_max_vertices: usize,
    pub small_vertices: usize,
    pub small_strut_factor: f64,
    /// The port is deterministic: no seed means seed 0.
    pub seed: Option<u64>,
    /// Directed input (research program 5.2, a prototype; the core only): with `flow_angle`,
    /// `flow_tilt` or `flow_gap` set, each given edge (a, b) is the arc a -> b, and a coarse
    /// edge stands for its fine arcs' net share. Unset (default): undirected.
    ///
    /// After the coarsest graph is laid out, turn the drawing so its arcs' mean direction
    /// points this way (degrees, counter-clockwise from +x). None: leave it.
    pub flow_angle: Option<f64>,
    /// With directed input: after the coarsest graph is laid out, its arcs' mean direction d
    /// (or `flow_angle`) is fixed, and on every finer level each edge strut lies along
    /// unit(u + t s d) rather than its edge's direction u, where s is the edge's net share of
    /// arcs and t this value: struts lean towards the flow. 0 (default): no tilt.
    pub flow_tilt: f64,
    /// With directed input and a direction d (from the coarsest level, as for `flow_tilt`): on
    /// every finer level, each arc's head must be at least one edge strut length plus the two
    /// boxes' half-extents ahead of its tail along d; where it isn't, both are pushed apart along
    /// d with this weight (times the edge's net share of arcs). Nothing acts across d, and nothing
    /// acts on arcs already far enough ahead. 0 (default): none.
    pub flow_gap: f64,
    /// With sizes: box repulsion's weight per pair (a prototype). Each box's core is the ellipse
    /// through its corners; boxes push apart by one edge strut length where cores overlap, and
    /// beyond by L/(L + gap), fading to 0 at `box_repulsion_reach`. Boxes joined by an edge are
    /// left to their strut. 0 (default): none.
    pub box_repulsion: f64,
    /// How far box repulsion reaches beyond the cores, in edge strut lengths.
    pub box_repulsion_reach: f64,
    /// Box repulsion's core: the ellipse through each box's corners, scaled by this.
    pub box_repulsion_scale: f64,
    // Not ported: accepted at their defaults only.
    pub matching: String,
    pub strut_sampling: String,
    pub strut_alpha: f64,
    pub long_range_samples: usize,
    pub long_range_weight: f64,
    pub long_range_mode: String,
    pub long_range_pivots: usize,
    pub neighbourhood_mode: String,
    pub neighbourhood_weight: f64,
    pub neighbourhood_power: f64,
    pub neighbourhood_levels: usize,
    pub twin_fans: bool,
    pub hub_degree: usize,
    pub hub_struts: usize,
    pub stress_epochs: usize,
    pub stress_eta_max: f64,
    pub stress_max_vertices: usize,
}

impl Default for Config {
    fn default() -> Self {
        Config {
            iterations: 20,
            edge_strut_length: 1.0,
            strut_factor: 32.0,
            centroid_factor: 0.0,
            interlevel_scale: 1.5,
            interlevel_mode: "excess".into(),
            interlevel_exponent: 1.0,
            coarsest_size: 5,
            coarsening: "pruned".into(),
            tolerance: 0.0,
            elastic_weight: 1.0,
            edge_strut_weight: 1.0,
            strut_weight: 1.0,
            leaf_discs: true,
            leaf_spacing: 0.25,
            overlap_removal: true,
            contact_gap: 2.0,
            contact_weight: 1.0,
            even_edges: 0,
            even_rounds: 1,
            restarts: 1,
            restart_max_vertices: 100,
            small_vertices: 0,
            small_strut_factor: 4.0,
            seed: None,
            flow_angle: None,
            flow_tilt: 0.0,
            flow_gap: 0.0,
            box_repulsion: 0.0,
            box_repulsion_reach: 2.0,
            box_repulsion_scale: 1.0,
            matching: "lightest".into(),
            strut_sampling: "all".into(),
            strut_alpha: 1.0,
            long_range_samples: 0,
            long_range_weight: 1.0,
            long_range_mode: "push".into(),
            long_range_pivots: 16,
            neighbourhood_mode: "off".into(),
            neighbourhood_weight: 1.0,
            neighbourhood_power: 1.0,
            neighbourhood_levels: 1,
            twin_fans: false,
            hub_degree: 0,
            hub_struts: 4,
            stress_epochs: 0,
            stress_eta_max: 0.0,
            stress_max_vertices: 3000,
        }
    }
}

pub const PRESETS: [&str; 4] = ["default", "thesis", "diagram", "mindmap"];

fn preset_overrides(name: &str) -> Result<Value, Error> {
    let diagram = serde_json::json!({
        "strut_factor": 8.0, "elastic_weight": 0.0, "edge_strut_weight": 4.0, "strut_weight": 0.5,
        "iterations": 50, "leaf_discs": false, "contact_gap": 2.0, "contact_weight": 1.0,
        "even_edges": 20, "even_rounds": 2, "restarts": 8, "restart_max_vertices": 100,
        "small_vertices": 30, "small_strut_factor": 4.0
    });
    Ok(match name {
        "default" => serde_json::json!({}),
        "thesis" => serde_json::json!({
            "strut_factor": 2.0, "centroid_factor": 2.0, "interlevel_scale": 1.0, "interlevel_mode": "fixed",
            "coarsening": "walshaw", "leaf_discs": false, "leaf_spacing": 1.0
        }),
        "diagram" => diagram,
        "mindmap" => {
            let mut m = diagram;
            m["leaf_discs"] = true.into();
            m["strut_factor"] = 3.0.into();
            m["small_vertices"] = 0.into();
            m
        }
        _ => return Err(Error::Config(format!("unknown preset {name:?}; choose from {}", PRESETS.join(", ")))),
    })
}

impl Config {
    /// A named preset (default, thesis, diagram, mindmap).
    pub fn preset(name: &str) -> Result<Config, Error> {
        Config::from_value(serde_json::json!({ "preset": name }))
    }

    /// Settings from JSON: an object of settings, optionally with "preset" naming the starting point.
    pub fn from_json(text: &str) -> Result<Config, Error> {
        let value: Value = if text.trim().is_empty() {
            Value::Object(Map::new())
        } else {
            serde_json::from_str(text).map_err(|e| Error::Config(e.to_string()))?
        };
        Config::from_value(value)
    }

    pub fn from_value(value: Value) -> Result<Config, Error> {
        let Value::Object(mut given) = value else {
            return Err(Error::Config("settings must be a JSON object".into()));
        };
        let name = match given.remove("preset") {
            None | Some(Value::Null) => "default".to_string(),
            Some(Value::String(s)) => s,
            Some(other) => return Err(Error::Config(format!("preset must be a string, got {other}"))),
        };
        let Value::Object(mut merged) = serde_json::to_value(Config::default()).expect("serialisable") else {
            unreachable!()
        };
        if let Value::Object(over) = preset_overrides(&name)? {
            merged.extend(over);
        }
        merged.extend(given);
        let cfg: Config = serde_json::from_value(Value::Object(merged)).map_err(|e| Error::Config(e.to_string()))?;
        cfg.validate()?;
        Ok(cfg)
    }

    pub fn validate(&self) -> Result<(), Error> {
        let bad = |msg: String| Err(Error::Config(msg));
        for (name, v) in [
            ("edge_strut_length", self.edge_strut_length),
            ("strut_factor", self.strut_factor),
            ("interlevel_scale", self.interlevel_scale),
            ("leaf_spacing", self.leaf_spacing),
            ("small_strut_factor", self.small_strut_factor),
            ("interlevel_exponent", self.interlevel_exponent),
        ] {
            if !(v.is_finite() && v > 0.0) {
                return bad(format!("{name} must be a finite number > 0"));
            }
        }
        for (name, v) in [
            ("centroid_factor", self.centroid_factor),
            ("tolerance", self.tolerance),
            ("elastic_weight", self.elastic_weight),
            ("edge_strut_weight", self.edge_strut_weight),
            ("strut_weight", self.strut_weight),
            ("contact_gap", self.contact_gap),
            ("contact_weight", self.contact_weight),
        ] {
            if !(v.is_finite() && v >= 0.0) {
                return bad(format!("{name} must be a finite number >= 0"));
            }
        }
        if !(self.flow_tilt.is_finite() && self.flow_tilt >= 0.0) {
            return bad("flow_tilt must be a number >= 0".into());
        }
        if !(self.flow_gap.is_finite() && self.flow_gap >= 0.0) {
            return bad("flow_gap must be a number >= 0".into());
        }
        if !(self.box_repulsion.is_finite() && self.box_repulsion >= 0.0) {
            return bad("box_repulsion must be a number >= 0".into());
        }
        if !(self.box_repulsion_reach.is_finite() && self.box_repulsion_reach > 0.0) {
            return bad("box_repulsion_reach must be a number > 0".into());
        }
        if !(self.box_repulsion_scale.is_finite() && self.box_repulsion_scale > 0.0) {
            return bad("box_repulsion_scale must be a number > 0".into());
        }
        if self.flow_angle.is_some_and(|a| !a.is_finite()) {
            return bad("flow_angle must be a finite number of degrees".into());
        }
        if self.coarsest_size < 2 {
            return bad("coarsest_size must be >= 2".into());
        }
        if self.restarts < 1 || self.even_rounds < 1 {
            return bad("restarts and even_rounds must be >= 1".into());
        }
        if !["excess", "fixed"].contains(&self.interlevel_mode.as_str()) {
            return bad(format!(
                "interlevel_mode {:?} is not ported; use \"excess\" or \"fixed\"",
                self.interlevel_mode
            ));
        }
        if !["pruned", "walshaw"].contains(&self.coarsening.as_str()) {
            return bad(format!("coarsening must be \"pruned\" or \"walshaw\", got {:?}", self.coarsening));
        }
        let unported = [
            ("matching", self.matching != "lightest"),
            ("strut_sampling", self.strut_sampling != "all"),
            ("long_range_samples", self.long_range_samples != 0),
            ("neighbourhood_mode", self.neighbourhood_mode != "off"),
            ("twin_fans", self.twin_fans),
            ("hub_degree", self.hub_degree != 0),
            ("stress_epochs", self.stress_epochs != 0),
        ];
        for (name, set) in unported {
            if set {
                return bad(format!("{name} is not ported; leave it at its default"));
            }
        }
        Ok(())
    }
}
