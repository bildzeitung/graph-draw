import xml.etree.ElementTree as ET

import networkx as nx

from graph_draw.cli import main


def test_end_to_end(tmp_path, petersen_graphml):
    cfg = tmp_path / "c.toml"
    cfg.write_text("[layout]\niterations = 10\nseed = 1\n[render]\nlabels = true\n")
    out = tmp_path / "g.svg"
    assert main([str(petersen_graphml), "-c", str(cfg), "-o", str(out)]) == 0
    root = ET.parse(out).getroot()
    assert len(root.findall(".//{http://www.w3.org/2000/svg}text")) == 10


def test_default_output_path_and_seed_flag(petersen_graphml):
    assert main([str(petersen_graphml), "--seed", "3"]) == 0
    first = petersen_graphml.with_suffix(".svg").read_text()
    assert main([str(petersen_graphml), "--seed", "3"]) == 0
    assert petersen_graphml.with_suffix(".svg").read_text() == first


def test_stdout_output(petersen_graphml, capsys):
    assert main([str(petersen_graphml), "-o", "-"]) == 0
    assert capsys.readouterr().out.startswith("<svg")


def test_print_default_config(capsys):
    assert main(["--print-default-config"]) == 0
    assert "[layout]" in capsys.readouterr().out


def test_rejects_unsupported_graph(tmp_path, capsys):
    src = tmp_path / "d.graphml"
    nx.write_graphml(nx.path_graph(4, create_using=nx.DiGraph), src)
    assert main([str(src), "-o", str(tmp_path / "d.svg")]) == 1
    assert "directed graphs are not supported" in capsys.readouterr().err
    assert not (tmp_path / "d.svg").exists()


def test_rejects_self_loop_file(make_graphml, capsys):
    src = make_graphml(
        '<node id="a"/><node id="b"/><edge source="a" target="b"/><edge source="b" target="b"/>'
    )
    assert main([str(src)]) == 1
    assert "self-loops" in capsys.readouterr().err


def test_bad_config_exits_2(tmp_path, petersen_graphml, capsys):
    cfg = tmp_path / "c.toml"
    cfg.write_text("[layout]\nbogus = 1\n")
    assert main([str(petersen_graphml), "-c", str(cfg)]) == 2
    assert "unknown key" in capsys.readouterr().err


def test_unreadable_input_exits_1(tmp_path, capsys):
    assert main([str(tmp_path / "missing.graphml")]) == 1
    assert "cannot read" in capsys.readouterr().err
