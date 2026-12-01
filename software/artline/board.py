"""Geometry of a pre-nailed round board.

Conventions
-----------
* Board frame: origin at the board centre, x to the right, y up, angles in
  degrees measured counter-clockwise from +x (normal maths convention).
* Pin 0 sits at ``start_deg``. Pins are numbered clockwise (as seen from the
  front of the board) unless ``clockwise=False``.
* Image frame: x to the right, y down, the pin circle inscribed in the square.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class Board:
    pins: int = 300
    diameter_mm: float = 500.0       # diameter of the circle through the nail centres
    nail_diameter_mm: float = 1.4
    start_deg: float = 90.0          # pin 0 at 12 o'clock by default
    clockwise: bool = True
    angles_deg: np.ndarray | None = None  # measured angles (board survey) override the even grid

    @classmethod
    def from_angles_csv(cls, path: str | Path, diameter_mm: float, nail_diameter_mm: float = 1.4) -> "Board":
        """Load measured pin angles (one row per pin: ``index,angle_deg``)."""
        rows = []
        with open(path, newline="") as fh:
            for row in csv.reader(fh):
                if not row or row[0].lstrip().startswith("#"):
                    continue
                try:
                    rows.append((int(row[0]), float(row[1])))
                except ValueError:
                    continue  # header line
        rows.sort()
        angles = np.array([a for _, a in rows], dtype=np.float64)
        return cls(pins=len(angles), diameter_mm=diameter_mm,
                   nail_diameter_mm=nail_diameter_mm, angles_deg=angles)

    # ------------------------------------------------------------------ angles
    def pin_angles_deg(self) -> np.ndarray:
        if self.angles_deg is not None:
            return np.asarray(self.angles_deg, dtype=np.float64)
        step = 360.0 / self.pins
        sign = -1.0 if self.clockwise else 1.0
        return (self.start_deg + sign * step * np.arange(self.pins)) % 360.0

    @property
    def pitch_deg(self) -> float:
        return 360.0 / self.pins

    @property
    def pitch_mm(self) -> float:
        return math.pi * self.diameter_mm / self.pins

    # --------------------------------------------------------------- positions
    def pin_xy_mm(self) -> np.ndarray:
        a = np.radians(self.pin_angles_deg())
        r = self.diameter_mm / 2.0
        return np.stack([r * np.cos(a), r * np.sin(a)], axis=1)

    def pin_xy_px(self, res: int) -> np.ndarray:
        """Pin centres in pixel coordinates of a ``res`` x ``res`` image."""
        xy = self.pin_xy_mm() / (self.diameter_mm / 2.0)   # unit circle
        c = (res - 1) / 2.0
        return np.stack([c + xy[:, 0] * c, c - xy[:, 1] * c], axis=1)

    def chord_mm(self, i: int, j: int) -> float:
        p = self.pin_xy_mm()
        return float(np.hypot(*(p[i] - p[j])))

    def circular_distance(self, i: int, j: int) -> int:
        d = abs(i - j) % self.pins
        return min(d, self.pins - d)
