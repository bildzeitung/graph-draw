import csv
import xml.etree.ElementTree as ET

import networkx as nx
import pytest

from graph_draw.config import Config, LayoutConfig, RenderConfig, config_to_toml, load_config
from graph_draw.tune import Run, app, parse_param, render_heatmap, run_grid, summarise


@pytest.fixture
def small_graphml(tmp_path):
    path = tmp_path / "grid.graphml"
    nx.write_graphml(nx.convert_node_labels_to_integers(nx.grid_2d_graph(6, 6)), path)
    return path


def test_parse_param_list_and_range():
    assert parse_param("strut_factor=1,2,4") == ("strut_factor", [1.0, 2.0, 4.0])
    assert parse_param("interlevel_scale=1.0:1.4:0.1") == ("interlevel_scale", [1.0, 1.1, 1.2, 1.3, 1.4])
    assert parse_param("iterations=5,10") == ("iterations", [5, 10])
    assert parse_param("coarsening=walshaw,pruned") == ("coarsening", ["walshaw", "pruned"])


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        ("seed=1,2", "cannot sweep"),
        ("bogus=1", "cannot sweep"),
        ("strut_factor", "NAME=VALUES"),
        ("iterations=2.5", "integer"),
        ("strut_factor=1,1", "duplicate"),
        ("strut_factor=2:1:1", "bad range"),
    ],
)
def test_parse_param_errors(spec, message):
    with pytest.raises(ValueError, match=message):
        parse_param(spec)


def test_run_grid_and_summarise(small_graphml):
    grid = {"strut_factor": [1.0, 8.0], "centroid_factor": [0.0, 2.0]}
    runs = run_grid(small_graphml, LayoutConfig(iterations=5), grid, [0, 1], "crossings")
    assert len(runs) == 8
    assert {r.seed for r in runs} == {0, 1}
    summaries = summarise(runs)
    assert len(summaries) == 4
    assert summaries[0].mean <= summaries[-1].mean
    assert all(s.n == 2 for s in summaries)


def test_parallel_matches_serial(small_graphml):
    grid = {"strut_factor": [1.0, 4.0]}
    serial = run_grid(small_graphml, LayoutConfig(iterations=5), grid, [0, 1], "crossings", jobs=1)
    parallel = run_grid(small_graphml, LayoutConfig(iterations=5), grid, [0, 1], "crossings", jobs=2)
    assert [(r.params, r.seed, r.value) for r in serial] == [(r.params, r.seed, r.value) for r in parallel]


def test_summarise_higher_is_better():
    runs = [Run((("strut_factor", float(v)),), 0, float(v), None, 0.0, 0.0) for v in (1, 3, 2)]
    assert [s.mean for s in summarise(runs, lower_is_better=False)] == [3.0, 2.0, 1.0]


def test_heatmap_is_valid_svg_with_one_cell_per_setting():
    runs = [
        Run((("strut_factor", s), ("centroid_factor", c)), 0, s * 10 + c, None, 0.0, 0.0)
        for s in (1.0, 2.0, 4.0)
        for c in (1.0, 2.0)
    ]
    summaries = summarise(runs)
    root = ET.fromstring(
        render_heatmap(summaries, "strut_factor", "centroid_factor", "crossings", "t", summaries[0])
    )
    titles = [t.text for t in root.iter("{http://www.w3.org/2000/svg}title")]
    assert len(titles) == 6
    assert any("strut_factor 1, centroid_factor 1" in (t or "") for t in titles)


def test_config_to_toml_round_trip(tmp_path):
    cfg = Config(
        layout=LayoutConfig(strut_factor=8.0, centroid_factor=0.0, seed=4),
        render=RenderConfig(labels=True, node_fill='#"odd"'),
    )
    path = tmp_path / "c.toml"
    path.write_text(config_to_toml(cfg, "a header\nsecond line"))
    assert path.read_text().startswith("# a header\n# second line\n")
    assert load_config(path) == cfg
    # A seed of None is left out and reads back as None.
    path.write_text(config_to_toml(Config()))
    assert load_config(path) == Config()


def test_progress_callback_receives_each_run(small_graphml):
    seen = []
    run_grid(
        small_graphml,
        LayoutConfig(iterations=2),
        {"strut_factor": [1.0, 2.0]},
        [0],
        "crossings",
        progress=lambda done, total, run: seen.append((done, total, run.params)),
    )
    assert [(d, t) for d, t, _ in seen] == [(1, 2), (2, 2)]
    assert {p for _, _, p in seen} == {(("strut_factor", 1.0),), (("strut_factor", 2.0),)}


def test_cli_end_to_end(tmp_path, small_graphml, invoke):
    out_csv, best, heat = tmp_path / "runs.csv", tmp_path / "best.toml", tmp_path / "heat.svg"
    result = invoke(
        app,
        small_graphml,
        "-p", "strut_factor=1,4",
        "-p", "centroid_factor=0,2",
        "-p", "iterations=5",
        "--seeds", 2,
        "-j", 1,
        "--csv", out_csv,
        "--best", best,
        "--heatmap", heat,
    )  # fmt: skip
    assert result.exit_code == 0, result.stderr
    out = result.stdout
    assert "Mean crossings by setting" in out
    header = next(line for line in out.splitlines() if "strut_factor" in line)
    assert header.index("strut_factor") < header.index("centroid_factor") < header.index("iterations")
    data_rows = [
        line for line in out.splitlines() if line.strip().startswith(("│ 1 ", "│ 2 ", "│ 3 ", "│ 4 "))
    ]
    assert len(data_rows) == 4
    assert "Best:" in result.stderr
    assert f"wrote {heat}" in result.stderr
    with open(out_csv) as fh:
        assert len(list(csv.DictReader(fh))) == 8
    cfg = load_config(best)
    assert cfg.layout.iterations == 5
    assert (cfg.layout.strut_factor, cfg.layout.centroid_factor) in {
        (1.0, 0.0),
        (1.0, 2.0),
        (4.0, 0.0),
        (4.0, 2.0),
    }
    ET.parse(heat)


def test_cli_quiet_prints_only_the_table(small_graphml, invoke):
    result = invoke(
        app, small_graphml, "-p", "strut_factor=1,2", "-p", "iterations=2", "--seeds", 1, "-j", 1, "-q"
    )
    assert result.exit_code == 0
    assert result.stderr == ""
    assert "strut_factor" in result.stdout


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["-p", "strut_factor=1,2", "--heatmap", "h.svg"], "exactly two"),
        (["--metric", "nope"], "unknown metric"),
        (["-p", "strut_factor=0,1"], "strut_factor=0.0"),
        (["-p", "seed=1,2"], "cannot sweep"),
        (["--seeds", "0"], "greater than or equal to 1"),
        (["-j", "0"], "greater than or equal to 1"),
        (["--seed-start", "-1"], "greater than or equal to 0"),
        (["-p", "strut_factor=1,2", "-p", "strut_factor=4"], "more than once: strut_factor"),
    ],
)
def test_cli_argument_errors(small_graphml, invoke, args, message):
    result = invoke(app, small_graphml, *args)
    assert result.exit_code == 2
    assert message in result.stderr


def test_cli_rejects_unsupported_graph(tmp_path, invoke):
    path = tmp_path / "d.graphml"
    nx.write_graphml(nx.path_graph(3, create_using=nx.DiGraph), path)
    result = invoke(app, path, "-q")
    assert result.exit_code == 1
    assert "directed" in result.stderr


def test_cli_extreme_interlevel_scale_is_a_clean_error(tmp_path, invoke):
    path = tmp_path / "star.graphml"
    nx.write_graphml(nx.star_graph(300), path)
    grid = ["-p", "interlevel_scale=2", "-p", "iterations=0", "-p", "coarsening=walshaw"]
    args = ["-q", "-j", 1, "--seeds", 1, *grid]
    result = invoke(app, path, *args)
    assert result.exit_code == 1
    assert "interlevel_scale" in result.stderr
