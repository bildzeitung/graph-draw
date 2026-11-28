import pytest

from graph_draw.config import DEFAULT_CONFIG_TOML, Config, load_config


def test_no_file_gives_defaults():
    assert load_config(None) == Config()


def test_default_config_text_matches_defaults(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text(DEFAULT_CONFIG_TOML)
    cfg = load_config(p)
    assert cfg == Config()


def test_values_are_read_and_ints_become_floats(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text("[layout]\ncentroid_factor = 0\nseed = 7\n[render]\nwidth = 500\nlabels = true\n")
    cfg = load_config(p)
    assert cfg.layout.centroid_factor == 0.0 and isinstance(cfg.layout.centroid_factor, float)
    assert cfg.layout.seed == 7
    assert cfg.render.width == 500.0 and cfg.render.labels is True


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("[layout]\nnope = 1\n", "unknown key"),
        ("[other]\n", "unknown config section"),
        ("[layout]\niterations = -1\n", "iterations"),
        ("[layout]\nstrut_factor = 0\n", "strut_factor"),
        ("[layout]\niterations = 2.5\n", "type int"),
        ("[render]\nlabels = 1\n", "true or false"),
        ("[render]\nmargin = 500\n", "margin"),
        ("[layout]\nseed = -1\n", "seed must be >= 0"),
        ("[layout]\nseed = true\n", "seed must be an integer"),
        ("[layout]\nstrut_factor = nan\n", "finite"),
        ("[layout]\ncentroid_factor = inf\n", "finite"),
        ("[render]\nwidth = inf\n", "finite"),
        ("[render]\nedge_opacity = 1.5\n", "edge_opacity"),
        ("[render]\nfont_size = 0\n", "font_size"),
        ("[render]\nedge_width = -1\n", "edge_width"),
        ('[layout]\ncoarsening = "metis"\n', "coarsening must be one of"),
    ],
)
def test_invalid_configs_are_rejected(tmp_path, text, message):
    p = tmp_path / "c.toml"
    p.write_text(text)
    with pytest.raises(ValueError, match=message):
        load_config(p)


def test_config_to_toml_escapes_control_characters(tmp_path):
    from graph_draw.config import RenderConfig, config_to_toml

    cfg = Config(render=RenderConfig(font_family='a\nb\t"c"\\d', label_attribute="é"))
    path = tmp_path / "c.toml"
    path.write_text(config_to_toml(cfg))
    assert load_config(path) == cfg
