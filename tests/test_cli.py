import xml.etree.ElementTree as ET

import networkx as nx

from graph_draw.cli import app


def test_end_to_end(tmp_path, petersen_graphml, invoke):
    cfg = tmp_path / "c.toml"
    cfg.write_text("[layout]\niterations = 10\nseed = 1\n[render]\nlabels = true\n")
    out = tmp_path / "g.svg"
    assert invoke(app, petersen_graphml, "-c", cfg, "-o", out).exit_code == 0
    root = ET.parse(out).getroot()
    assert len(root.findall(".//{http://www.w3.org/2000/svg}text")) == 10


def test_default_output_path_and_seed_flag(petersen_graphml, invoke):
    assert invoke(app, petersen_graphml, "--seed", 3).exit_code == 0
    first = petersen_graphml.with_suffix(".svg").read_text()
    assert invoke(app, petersen_graphml, "--seed", 3).exit_code == 0
    assert petersen_graphml.with_suffix(".svg").read_text() == first


def test_stdout_output_is_only_svg(petersen_graphml, invoke):
    result = invoke(app, petersen_graphml, "-o", "-", "-v")
    assert result.exit_code == 0
    assert result.stdout.startswith("<svg")
    assert "layout took" in result.stderr


def test_print_default_config(invoke):
    result = invoke(app, "--print-default-config")
    assert result.exit_code == 0
    assert "[layout]" in result.stdout


def test_missing_input_exits_2(invoke):
    result = invoke(app)
    assert result.exit_code == 2
    assert "input GraphML file is required" in result.stderr


def test_rejects_unsupported_graph(tmp_path, invoke):
    src = tmp_path / "d.graphml"
    nx.write_graphml(nx.path_graph(4, create_using=nx.DiGraph), src)
    result = invoke(app, src, "-o", tmp_path / "d.svg")
    assert result.exit_code == 1
    assert "directed graphs are not supported" in result.stderr
    assert not (tmp_path / "d.svg").exists()


def test_rejects_self_loop_file(make_graphml, invoke):
    src = make_graphml(
        '<node id="a"/><node id="b"/><edge source="a" target="b"/><edge source="b" target="b"/>'
    )
    result = invoke(app, src)
    assert result.exit_code == 1
    assert "self-loops" in result.stderr


def test_bad_config_exits_2(tmp_path, petersen_graphml, invoke):
    cfg = tmp_path / "c.toml"
    cfg.write_text("[layout]\nbogus = 1\n")
    result = invoke(app, petersen_graphml, "-c", cfg)
    assert result.exit_code == 2
    assert "unknown key" in result.stderr


def test_unreadable_input_exits_1(tmp_path, invoke):
    result = invoke(app, tmp_path / "missing.graphml")
    assert result.exit_code == 1
    assert "cannot read" in result.stderr


def test_bad_option_value_exits_2(petersen_graphml, invoke):
    assert invoke(app, petersen_graphml, "--seed", "abc").exit_code == 2


def test_metrics_option_prints_table(petersen_graphml, invoke):
    result = invoke(app, petersen_graphml, "-o", "-", "-m", "crossings,crossings_estimate")
    assert result.exit_code == 0
    assert result.stdout.startswith("<svg")
    assert "Layout metrics" in result.stderr
    rows = [line for line in result.stderr.splitlines() if "crossings" in line]
    assert any(line.split()[1] == "crossings" for line in rows)
    assert any("crossings_estimate" in line and "per_edge" in line for line in rows)


def test_unknown_metric_exits_2(petersen_graphml, invoke):
    result = invoke(app, petersen_graphml, "-m", "nope")
    assert result.exit_code == 2
    assert "unknown metric" in result.stderr


def test_list_metrics(invoke):
    result = invoke(app, "--list-metrics")
    assert result.exit_code == 0
    assert "crossings_estimate" in result.stdout
    assert "lower" in result.stdout


def test_negative_seed_exits_2(petersen_graphml, invoke):
    result = invoke(app, petersen_graphml, "--seed", "-1")
    assert result.exit_code == 2
    assert "Traceback" not in result.stderr


def test_negative_seed_in_config_is_a_config_error(tmp_path, petersen_graphml, invoke):
    cfg = tmp_path / "c.toml"
    cfg.write_text("[layout]\nseed = -3\n")
    result = invoke(app, petersen_graphml, "-c", cfg)
    assert result.exit_code == 2
    assert "seed must be >= 0" in result.stderr


def test_extreme_interlevel_scale_is_a_clean_error(tmp_path, invoke):
    src = tmp_path / "star.graphml"
    nx.write_graphml(nx.star_graph(300), src)
    cfg = tmp_path / "c.toml"
    cfg.write_text('[layout]\ncoarsening = "walshaw"\ninterlevel_scale = 2.0\niterations = 0\n')
    result = invoke(app, src, "-c", cfg)
    assert result.exit_code == 1
    assert "interlevel_scale" in result.stderr
    assert "Traceback" not in result.stderr


def test_preset_flag_selects_the_thesis_defaults(tmp_path, petersen_graphml, invoke):
    cfg = tmp_path / "thesis.toml"
    cfg.write_text('[layout]\npreset = "thesis"\nseed = 2\n')
    by_file, by_flag, new = tmp_path / "a.svg", tmp_path / "b.svg", tmp_path / "c.svg"
    assert invoke(app, petersen_graphml, "-c", cfg, "-o", by_file).exit_code == 0
    assert invoke(app, petersen_graphml, "--preset", "thesis", "--seed", 2, "-o", by_flag).exit_code == 0
    assert invoke(app, petersen_graphml, "--seed", 2, "-o", new).exit_code == 0
    assert by_file.read_text() == by_flag.read_text() != new.read_text()


def test_unknown_preset_exits_2(petersen_graphml, invoke):
    result = invoke(app, petersen_graphml, "--preset", "fast")
    assert result.exit_code == 2
    assert "unknown preset" in result.stderr


def _rects(path):
    root = ET.parse(path).getroot()
    ns = "{http://www.w3.org/2000/svg}"
    return [r for r in root.iter(f"{ns}rect") if r.get("x") is not None]


def _boxes_overlap(rects) -> int:
    boxes = [tuple(float(r.get(k)) for k in ("x", "y", "width", "height")) for r in rects]
    hits = 0
    for a in range(len(boxes)):
        for b in range(a + 1, len(boxes)):
            (x1, y1, w1, h1), (x2, y2, w2, h2) = boxes[a], boxes[b]
            if x1 < x2 + w2 and x2 < x1 + w1 and y1 < y2 + h2 and y2 < y1 + h1:
                hits += 1
    return hits


def test_label_boxes_draw_one_box_per_vertex(tmp_path, invoke):
    g = nx.Graph([("a", "b"), ("b", "c"), ("c", "d"), ("d", "b")])
    nx.set_node_attributes(g, {"a": "short", "b": "a much longer label", "c": "mid label", "d": "x"}, "label")
    src = tmp_path / "g.graphml"
    nx.write_graphml(g, src)
    out = tmp_path / "g.svg"
    assert invoke(app, src, "--label-boxes", "--seed", 1, "-o", out).exit_code == 0
    rects = _rects(out)
    assert len(rects) == 4 and _boxes_overlap(rects) == 0
    root = ET.parse(out).getroot()
    labels = [t.text or "" for t in root.iter("{http://www.w3.org/2000/svg}text")]
    assert sorted(labels) == sorted(["short", "a much longer label", "mid label", "x"])
    widths = sorted(float(r.get("width")) for r in rects)
    assert widths[-1] > 3 * widths[0]  # sized by label length


def test_sizes_from_attributes(tmp_path, invoke):
    g = nx.petersen_graph()
    nx.set_node_attributes(g, {v: 40.0 + 10 * v for v in g}, "w")
    nx.set_node_attributes(g, 20.0, "h")
    src = tmp_path / "g.graphml"
    nx.write_graphml(g, src)
    out = tmp_path / "g.svg"
    assert invoke(app, src, "--sizes", "w,h", "--gap", 15, "--seed", 2, "-o", out).exit_code == 0
    rects = _rects(out)
    assert len(rects) == 10 and _boxes_overlap(rects) == 0
    assert sorted(round(float(r.get("width"))) for r in rects) == [40 + 10 * v for v in range(10)]


def test_box_options_are_checked(petersen_graphml, invoke):
    assert invoke(app, petersen_graphml, "--sizes", "w").exit_code == 2
    assert invoke(app, petersen_graphml, "--sizes", "w,h", "--label-boxes").exit_code == 2
    assert invoke(app, petersen_graphml, "--label-boxes", "-d", 3).exit_code == 2
    assert invoke(app, petersen_graphml, "--label-boxes", "-f", "html").exit_code == 2
    missing = invoke(app, petersen_graphml, "--sizes", "w,h")
    assert missing.exit_code == 1 and "no attribute" in missing.stderr
