import math

import numpy as np
import pytest

from graph_draw.metrics import SimpleDrawing, evaluate
from graph_draw.metrics.spacing import neighbour_pairs, principal_axis, spacing


def _grid(cols, rows, dx, dy):
    return np.array([[i * dx, j * dy] for j in range(rows) for i in range(cols)], dtype=float)


def _rotate(pos, angle):
    c, s = math.cos(angle), math.sin(angle)
    return pos @ np.array([[c, s], [-s, c]])


def test_grid_gaps_in_line_heights():
    # boxes 2 wide, 1 high; columns 3 apart (gap 1), rows 4 apart (gap 3)
    pos = _grid(5, 4, 3.0, 4.0)
    size = np.tile([2.0, 1.0], (len(pos), 1))
    s = spacing(pos, size, axis=math.pi / 2)  # along y
    assert s.unit == 1
    assert s.along == pytest.approx(3)
    assert s.across == pytest.approx(1)
    assert s.balance == pytest.approx(1 / 3)  # tighter across the axis than along it
    assert s.fill == pytest.approx(20 * 2 / (14 * 13))


def test_turning_the_axis_inverts_the_balance():
    pos = _grid(5, 4, 3.0, 4.0)
    size = np.tile([2.0, 1.0], (len(pos), 1))
    assert spacing(pos, size, axis=0.0).balance == pytest.approx(3)


def test_scale_and_rotation_invariant():
    rng = np.random.default_rng(4)
    pos = rng.uniform(0, 10, (40, 2))
    s = spacing(pos, axis=0.3)
    t = spacing(5 * _rotate(pos, 1.2) + [3, -8], axis=0.3 + 1.2)
    assert t.along == pytest.approx(s.along)
    assert t.across == pytest.approx(s.across)
    assert t.share_along == pytest.approx(s.share_along)


def test_squashing_one_axis_shows():
    rng = np.random.default_rng(7)
    pos = rng.uniform(0, 10, (200, 2))
    even = spacing(pos, axis=0.0)
    squashed = spacing(pos * [1.0, 0.3], axis=0.0)
    assert 0.6 < even.balance < 1.6
    assert squashed.share_along > even.share_along  # most neighbours now sit side by side in x
    assert squashed.balance < even.balance


def test_overlapping_boxes_have_no_gap():
    pos = np.array([[0, 0], [1, 0], [2, 0], [0.5, 3]], dtype=float)
    size = np.tile([2.0, 1.0], (4, 1))
    s = spacing(pos, size, axis=0.0)
    assert s.along == 0


def test_default_axis_is_the_widest_spread():
    pos = _rotate(_grid(10, 2, 1.0, 1.0), 0.7)
    assert math.cos(principal_axis(pos) - 0.7) ** 2 == pytest.approx(1)


def test_collinear_and_tiny_inputs():
    line = np.c_[np.arange(5.0), np.zeros(5)]
    assert len(neighbour_pairs(line)) == 4
    assert spacing(line, axis=0.0).along == pytest.approx(1)
    assert math.isnan(spacing(np.zeros((1, 2))).along)


def test_registered():
    pos = _grid(5, 4, 3.0, 4.0)
    out = evaluate(SimpleDrawing(pos, np.empty((0, 2), dtype=int)), ["spacing_imbalance"])
    # points: gaps are the centre distances, 3 and 4, against the widest spread (x)
    assert out["spacing_imbalance"].value == pytest.approx(math.log2(4 / 3))
