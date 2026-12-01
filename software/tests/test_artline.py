import math
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from artline.board import Board  # noqa: E402
from artline.export import MachineProfile, parse_sac, to_gcode, to_sac  # noqa: E402
from artline.solver import load_target, solve  # noqa: E402


def test_pin_geometry_even_grid():
    b = Board(pins=200, diameter_mm=400, start_deg=90, clockwise=True)
    xy = b.pin_xy_mm()
    assert np.allclose(np.hypot(xy[:, 0], xy[:, 1]), 200)
    assert np.allclose(xy[0], [0, 200])                    # pin 0 at 12 o'clock
    assert xy[50][0] == pytest.approx(200, abs=1e-9)       # quarter turn clockwise -> 3 o'clock
    assert b.pitch_mm == pytest.approx(math.pi * 400 / 200)
    assert b.circular_distance(1, 199) == 2


def test_measured_angles_csv(tmp_path):
    f = tmp_path / "angles.csv"
    f.write_text("index,angle_deg\n2,180\n0,0\n1,90\n")
    b = Board.from_angles_csv(f, diameter_mm=100)
    assert b.pins == 3
    assert np.allclose(b.pin_angles_deg(), [0, 90, 180])


def _disk_image(tmp_path, res=200):
    """A dark disc on a light background: the solver must put ink in the middle."""
    y, x = np.mgrid[0:res, 0:res]
    img = np.full((res, res), 235, np.uint8)
    img[(x - res / 2) ** 2 + (y - res / 2) ** 2 < (res / 4) ** 2] = 20
    p = tmp_path / "disk.png"
    Image.fromarray(img).save(p)
    return p


def test_solver_respects_constraints_and_puts_ink_where_dark(tmp_path):
    b = Board(pins=120, diameter_mm=300)
    t = load_target(str(_disk_image(tmp_path)), 150)
    r = solve(b, t, thread_mm=0.3, max_lines=600, min_skip=10, max_wraps=12)
    seq = r.sequence
    assert len(seq) > 50
    pairs = set()
    for a, c in zip(seq[:-1], seq[1:]):
        assert b.circular_distance(a, c) >= 10
        key = (min(a, c), max(a, c))
        assert key not in pairs, "a line was drawn twice"
        pairs.add(key)
    assert r.wraps.max() <= 12 + 1                       # +1: the start pin's tie
    dark = r.final_T < 1.0
    centre = dark[60:90, 60:90].mean()
    rim = np.concatenate([dark[20:30, 70:80].ravel(), dark[120:130, 70:80].ravel()]).mean()
    assert 1 - r.final_T[60:90, 60:90].mean() > 1 - r.final_T[20:30, 70:80].mean()
    assert centre >= rim


def test_sac_roundtrip_and_crc():
    b = Board(pins=100, diameter_mm=300)
    seq = [0, 37, 81, 12, 64]
    txt = to_sac(b, seq, thread_mm=0.2)
    head, back = parse_sac(txt)
    assert back == seq
    assert head["BOARD"]["pins"] == "100"
    with pytest.raises(ValueError):
        parse_sac(txt.replace("W 81", "W 82"))           # corrupted body -> CRC error


def test_gcode_wrap_macro_shape():
    b = Board(pins=100, diameter_mm=300)
    g = to_gcode(b, [0, 50, 10], MachineProfile(x_out_mm=5, z_travel_mm=4)).splitlines()
    moves = [l for l in g if l.startswith(("G0", "G1"))]
    assert sum(l.startswith("G1 Z0") for l in moves) == 2       # one wrap per line
    assert sum("X5.00" in l for l in moves) == 2
    # each wrap sweeps the board back by exactly one pitch (3.6 deg)
    a = [float(l.split("A")[1]) for l in moves if " A" in l]
    sweeps = [abs(a[i + 1] - a[i]) for i in range(1, len(a) - 1, 2)]
    assert all(s == pytest.approx(3.6) for s in sweeps)
