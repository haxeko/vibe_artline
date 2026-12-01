"""Command line: image -> .sac / .gcode / preview.

    python -m artline.cli photo.jpg -o out/ --pins 300 --diameter 500 --thread 0.25
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .board import Board
from .export import (MachineProfile, estimate_time_s, thread_length_m, to_gcode,
                     to_pin_list, to_sac)
from .render import render, side_by_side
from .solver import load_target, load_weight, solve


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Convert an image into a string-art pin sequence.")
    ap.add_argument("image")
    ap.add_argument("-o", "--out", default="out", help="output directory")
    g = ap.add_argument_group("board (measure your real board)")
    g.add_argument("--pins", type=int, default=300)
    g.add_argument("--diameter", type=float, default=500.0, help="nail circle diameter, mm")
    g.add_argument("--nail", type=float, default=1.4, help="nail diameter, mm")
    g.add_argument("--start-deg", type=float, default=90.0, help="angle of pin 0 (90 = 12 o'clock)")
    g.add_argument("--ccw", action="store_true", help="pins numbered counter-clockwise")
    g.add_argument("--pin-angles", help="CSV of measured pin angles (index,angle_deg) from a board survey")
    g = ap.add_argument_group("thread and solver")
    g.add_argument("--thread", type=float, default=0.25, help="thread diameter, mm")
    g.add_argument("--lines", type=int, default=4000, help="maximum number of lines")
    g.add_argument("--min-skip", type=int, default=None, help="minimum pin distance of a line")
    g.add_argument("--max-wraps", type=int, default=25,
                   help="max wraps a nail can hold (~ free shank height / (2 x thread diameter))")
    g.add_argument("--res", type=int, default=500, help="solver resolution, px")
    g.add_argument("--gamma", type=float, default=1.0, help="tone curve applied to the target")
    g.add_argument("--perceptual", type=float, default=0.45,
                   help="error is measured on transmission**p (1 = linear light, 0.45 ~ perceived lightness)")
    g.add_argument("--invert", action="store_true", help="white thread on a dark board")
    g.add_argument("--weight", help="importance map (black = important)")
    g.add_argument("--start-pin", type=int, default=0)
    g = ap.add_argument_group("outputs")
    g.add_argument("--gcode", action="store_true", help="also write FluidNC G-code")
    g.add_argument("--preview-res", type=int, default=1000)
    a = ap.parse_args(argv)

    if a.pin_angles:
        board = Board.from_angles_csv(a.pin_angles, a.diameter, a.nail)
    else:
        board = Board(pins=a.pins, diameter_mm=a.diameter, nail_diameter_mm=a.nail,
                      start_deg=a.start_deg, clockwise=not a.ccw)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    target = load_target(a.image, a.res, gamma=a.gamma, invert=a.invert)
    weight = load_weight(a.weight, a.res) if a.weight else None

    t0 = time.time()
    print(f"board: {board.pins} pins, D={board.diameter_mm} mm, pitch {board.pitch_mm:.2f} mm", file=sys.stderr)
    res = solve(board, target, thread_mm=a.thread, max_lines=a.lines, min_skip=a.min_skip,
                max_wraps=a.max_wraps, start_pin=a.start_pin, weight=weight, perceptual=a.perceptual,
                progress=lambda s, n: print(f"  line {s}/{n}", file=sys.stderr))
    seq = res.sequence
    print(f"solved {len(seq) - 1} lines in {time.time() - t0:.1f}s ({res.stop_reason})", file=sys.stderr)

    machine = MachineProfile()
    color = "#ffffff" if a.invert else "#000000"
    (out / "job.sac").write_text(to_sac(board, seq, thread_mm=a.thread, color=color, machine=machine))
    (out / "pins.txt").write_text(to_pin_list(seq))
    if a.gcode:
        (out / "job.gcode").write_text(to_gcode(board, seq, machine))

    thread_rgb, board_rgb = ((250, 250, 250), (20, 20, 20)) if a.invert else ((0, 0, 0), (245, 240, 230))
    prev = render(board, seq, res=a.preview_res, thread_mm=a.thread, thread_rgb=thread_rgb, board_rgb=board_rgb)
    prev.save(out / "preview.png")
    side_by_side(target, prev).save(out / "compare.png")

    stats = {
        "lines": len(seq) - 1,
        "stop_reason": res.stop_reason,
        "bridge_lines": res.bridges,
        "thread_m": round(thread_length_m(board, seq), 1),
        "est_minutes": round(estimate_time_s(board, seq, machine) / 60, 1),
        "max_wraps_on_a_nail": int(res.wraps.max()),
        "mean_wraps_per_nail": round(float(res.wraps.mean()), 1),
    }
    (out / "stats.json").write_text(json.dumps(stats, indent=2))
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
