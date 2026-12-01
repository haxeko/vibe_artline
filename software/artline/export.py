"""Writers for the machine: SAC (String Art Code) and G-code for FluidNC.

SAC is the native, high-level format: one ``W <pin>`` per wrap. The firmware
expands each ``W`` into the motion macro using its own calibration, so the
same file runs on any machine with the same board. See docs/SAC_FORMAT.md.

The G-code writer expands the macro on the PC instead, for running the
machine on stock FluidNC/Grbl_ESP32 firmware (axes: A = board rotation in
degrees, X = feeder radial offset in mm, Z = feeder height in mm).
"""

from __future__ import annotations

import math
import zlib
from dataclasses import dataclass

import numpy as np

from .board import Board


@dataclass
class MachineProfile:
    feeder_deg: float = 0.0        # where the feeder sits, in the board's angle convention
    rot_speed_dps: float = 180.0   # max board rotation speed, deg/s
    rot_accel_dps2: float = 360.0  # board rotation acceleration, deg/s^2
    wrap_time_s: float = 1.6       # time of one wrap macro (Z down, X out, sweep, X in, Z up)
    x_out_mm: float = 6.0          # how far outside the nail circle the tube goes
    z_travel_mm: float = 6.0       # tube height above the wrap height while travelling
    gap_fraction: float = 0.5      # overshoot as a fraction of the pin pitch
    feed_xz_mm_min: float = 3000.0


# ---------------------------------------------------------------- statistics
def thread_length_m(board: Board, seq: list[int]) -> float:
    xy = board.pin_xy_mm()
    p = xy[np.asarray(seq)]
    chords = np.hypot(*(np.diff(p, axis=0).T)).sum()
    wraps = math.pi * board.nail_diameter_mm * (len(seq) - 1)
    return float(chords + wraps) / 1000.0


def _move_time(deg: float, v: float, a: float) -> float:
    """Trapezoidal (or triangular) profile time for a move of ``deg``."""
    deg = abs(deg)
    d_acc = v * v / a
    if deg < d_acc:
        return 2.0 * math.sqrt(deg / a)
    return 2.0 * v / a + (deg - d_acc) / v


def estimate_time_s(board: Board, seq: list[int], m: MachineProfile) -> float:
    ang = board.pin_angles_deg()
    t = 0.0
    for a, b in zip(seq[:-1], seq[1:]):
        d = (ang[b] - ang[a] + 180.0) % 360.0 - 180.0   # shortest way round
        t += _move_time(d, m.rot_speed_dps, m.rot_accel_dps2) + m.wrap_time_s
    return t


# ----------------------------------------------------------------------- SAC
def to_sac(board: Board, seq: list[int], *, thread_mm: float, color: str = "#000000",
           machine: MachineProfile | None = None) -> str:
    machine = machine or MachineProfile()
    body = [f"TIE {seq[0]}"] + [f"W {p}" for p in seq[1:]] + ["END"]
    body_txt = "\n".join(body) + "\n"
    crc = zlib.crc32(body_txt.encode("ascii")) & 0xFFFFFFFF
    numbering = "cw" if board.clockwise else "ccw"
    head = [
        ";SAC 1",
        f";BOARD pins={board.pins} diameter_mm={board.diameter_mm:g} nail_mm={board.nail_diameter_mm:g}"
        f" start_deg={board.start_deg:g} numbering={numbering}",
        f";THREAD diameter_mm={thread_mm:g} color={color}",
        f";STATS lines={len(seq) - 1} thread_m={thread_length_m(board, seq):.1f}"
        f" est_min={estimate_time_s(board, seq, machine) / 60:.0f}",
        f";CRC32 {crc:08x}",
    ]
    return "\n".join(head) + "\n" + body_txt


def parse_sac(text: str) -> tuple[dict, list[int]]:
    """Reference parser (mirrors what the firmware does). Returns (header, sequence)."""
    header: dict = {}
    seq: list[int] = []
    body_lines = []
    ended = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith(";"):
            parts = line[1:].split()
            if parts:
                key = parts[0].upper()
                if key in ("SAC", "CRC32"):
                    header[key] = parts[1] if len(parts) > 1 else ""
                else:
                    header[key] = dict(kv.split("=", 1) for kv in parts[1:] if "=" in kv)
            continue
        body_lines.append(raw)
        cmd, *args = line.split()
        cmd = cmd.upper()
        if ended:
            raise ValueError("command after END")
        if cmd in ("TIE", "W"):
            seq.append(int(args[0]))
        elif cmd == "END":
            ended = True
        elif cmd in ("PAUSE", "COLOR"):
            pass
        else:
            raise ValueError(f"unknown command {cmd!r}")
    if "CRC32" in header:
        crc = zlib.crc32(("\n".join(body_lines) + "\n").encode("ascii")) & 0xFFFFFFFF
        if f"{crc:08x}" != header["CRC32"].lower():
            raise ValueError("CRC32 mismatch")
    if not ended:
        raise ValueError("missing END")
    return header, seq


# -------------------------------------------------------------------- G-code
def to_gcode(board: Board, seq: list[int], machine: MachineProfile | None = None) -> str:
    """Expand the wrap macro into plain G-code for FluidNC (A/X/Z axes)."""
    m = machine or MachineProfile()
    ang = board.pin_angles_deg()
    half = board.pitch_deg * m.gap_fraction
    out = [
        "; artline -> FluidNC. A = board rotation [deg, +CCW], X = feeder radial [mm, 0 = nail circle,"
        " + outward], Z = feeder height [mm, 0 = wrap height on the nail shank]",
        "; home all axes and set A so that pin 0 faces the feeder before running",
        "G21 G90 G94",
        f"G0 Z{m.z_travel_mm:.2f}",
        "G0 X0",
    ]

    def target_a(pin: int, cur: float) -> float:
        base = (m.feeder_deg - ang[pin]) % 360.0
        k = round((cur - base) / 360.0)
        return base + 360.0 * k   # the copy of ``base`` nearest the current A

    a = target_a(seq[0], 0.0)
    out += [f"G0 A{a:.3f}", f"M0 (tie the thread to pin {seq[0]}, then cycle start)"]
    f = m.feed_xz_mm_min
    for n, pin in enumerate(seq[1:], start=1):
        t = target_a(pin, a)
        d = 1.0 if t >= a else -1.0
        out += [
            f"; {n} -> pin {pin}",
            f"G0 A{t + d * half:.3f}",          # run just past the pin
            f"G1 Z0 F{f:.0f}",                  # tube down into the gap
            f"G1 X{m.x_out_mm:.2f}",            # out past the nail circle
            f"G0 A{t - d * half:.3f}",          # sweep back: the pin crosses inside the tube
            "G1 X0",                            # back in through the other gap
            f"G1 Z{m.z_travel_mm:.2f}",         # lift above the nail heads
        ]
        a = t - d * half
    out += ["M0 (tie off the thread)", "M2"]
    return "\n".join(out) + "\n"


def to_pin_list(seq: list[int]) -> str:
    """Plain list for threading by hand."""
    return "\n".join(f"{i:5d}: {p}" for i, p in enumerate(seq)) + "\n"
