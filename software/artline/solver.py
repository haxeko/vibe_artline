"""Image preparation, line look-up table and greedy pin-sequence solver.

Model
-----
The thread is treated as a semi-transparent line. A pixel crossed by threads
that cover fractions ``c_1, c_2, ...`` of it lets through

    T = prod_i (1 - c_i)

of the light (the board shows through the gaps). ``c_i`` comes from the real
thread diameter and the real board size, so the solver "knows" how much one
thread darkens the picture and stops by itself when the picture is full.

The error is measured on perceived lightness ``L = T**g`` (``g`` ~ 0.45, like
a display gamma), ``E = sum W * (L - L_target)^2``. Drawing a line with
``k = (1 - c)**g`` multiplies ``L`` by ``k`` on its pixels, so its gain has a
closed form that needs only two sums along the line:

    gain = (1 - k^2) * sum(W L^2)  -  2 (1 - k) * sum(W L L_target)

At every step the solver stands on the current pin, evaluates this gain for
every allowed line to another pin and takes the best one (greedy, like
kaspar98/StringArt or callummcdougall/computational-thread-art).

Physical constraints honoured on top of the image error:
* ``min_skip``   - no line between pins closer than this (lines hugging the rim
                   add little and are hard to wrap).
* no line is drawn twice.
* ``max_wraps``  - each nail can only hold so many wraps before the thread
                   climbs to the nail head.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageOps

from .board import Board

MAX_COVERAGE = 0.92  # darkest tone the threads should aim for


# --------------------------------------------------------------------- image
def load_target(path: str, res: int, *, gamma: float = 1.0, invert: bool = False,
                autocontrast: bool = True) -> np.ndarray:
    """Return the target darkness in [0, 1] (1 = black), shape (res, res).

    The image is centre-cropped to a square and everything outside the pin
    circle is set to 0 (nothing to draw there).
    """
    img = Image.open(path)
    img = ImageOps.exif_transpose(img).convert("L")
    w, h = img.size
    s = min(w, h)
    img = img.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
    img = img.resize((res, res), Image.LANCZOS)
    if autocontrast:
        img = ImageOps.autocontrast(img, cutoff=1)
    g = np.asarray(img, dtype=np.float32) / 255.0
    dark = g if invert else 1.0 - g
    if gamma != 1.0:
        dark = dark ** gamma
    return dark * circle_mask(res)


def load_weight(path: str, res: int) -> np.ndarray:
    """Optional importance map: black = important (1.0), white = 0.1."""
    img = ImageOps.exif_transpose(Image.open(path)).convert("L")
    w, h = img.size
    s = min(w, h)
    img = img.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
    img = img.resize((res, res), Image.LANCZOS)
    g = np.asarray(img, dtype=np.float32) / 255.0
    return 0.1 + 0.9 * (1.0 - g)


def circle_mask(res: int) -> np.ndarray:
    c = (res - 1) / 2.0
    y, x = np.mgrid[0:res, 0:res]
    return (((x - c) ** 2 + (y - c) ** 2) <= c * c).astype(np.float32)


# ---------------------------------------------------------------- line table
def line_pixels(p0: np.ndarray, p1: np.ndarray, res: int) -> np.ndarray:
    """Flat indices of the pixels on segment p0-p1 (one pixel per major-axis step)."""
    n = int(max(abs(p1[0] - p0[0]), abs(p1[1] - p0[1]))) + 1
    xs = np.rint(np.linspace(p0[0], p1[0], n)).astype(np.int32)
    ys = np.rint(np.linspace(p0[1], p1[1], n)).astype(np.int32)
    np.clip(xs, 0, res - 1, out=xs)
    np.clip(ys, 0, res - 1, out=ys)
    return ys * res + xs


@dataclass
class PinLines:
    """All candidate lines leaving one pin, stored back to back for reduceat."""
    partners: np.ndarray   # (m,) partner pin of each line
    starts: np.ndarray     # (m,) offset of each line in ``idx``
    counts: np.ndarray     # (m,) pixel count of each line
    idx: np.ndarray        # concatenated flat pixel indices
    keep: np.ndarray       # (m,) k = 1 - coverage: light a pixel keeps under one thread


def build_line_table(board: Board, res: int, thread_mm: float, min_skip: int) -> list[PinLines]:
    n = board.pins
    xy = board.pin_xy_px(res)
    mm_per_px = board.diameter_mm / (res - 1)
    per_pin: list[list[tuple[int, np.ndarray, float]]] = [[] for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if board.circular_distance(i, j) < min_skip:
                continue
            pix = line_pixels(xy[i], xy[j], res)
            length_px = float(np.hypot(*(xy[j] - xy[i])))
            # coverage per pixel: thread width / pixel width, corrected for the
            # line slope so that total ink == thread_width * real length
            cov = min((thread_mm / mm_per_px) * length_px / len(pix), 0.99)
            per_pin[i].append((j, pix, 1.0 - cov))
            per_pin[j].append((i, pix, 1.0 - cov))

    table = []
    for i in range(n):
        lines = per_pin[i]
        counts = np.array([len(p) for _, p, _ in lines], dtype=np.int64)
        starts = np.concatenate([[0], np.cumsum(counts)[:-1]]).astype(np.int64)
        table.append(PinLines(
            partners=np.array([j for j, _, _ in lines], dtype=np.int32),
            starts=starts,
            counts=counts,
            idx=np.concatenate([p for _, p, _ in lines]).astype(np.int32),
            keep=np.array([k for _, _, k in lines], dtype=np.float32),
        ))
    return table


# -------------------------------------------------------------------- solver
@dataclass
class SolveResult:
    sequence: list[int]
    target_T: np.ndarray     # wanted transmission (1 = bare board)
    final_T: np.ndarray      # transmission the threads give
    wraps: np.ndarray
    stop_reason: str
    bridges: int = 0


def solve(board: Board, target: np.ndarray, *, thread_mm: float = 0.25, max_lines: int = 4000,
          min_skip: int | None = None, max_wraps: int = 25, start_pin: int = 0,
          weight: np.ndarray | None = None, table: list[PinLines] | None = None,
          max_bridges: int = 2000, perceptual: float = 0.45, progress=None) -> SolveResult:
    res = target.shape[0]
    n = board.pins
    if min_skip is None:
        min_skip = max(2, n // 15)
    if table is None:
        table = build_line_table(board, res, thread_mm, min_skip)

    Tt = (1.0 - np.clip(target, 0.0, 1.0).reshape(-1) * MAX_COVERAGE).astype(np.float32)
    W = np.ones(res * res, dtype=np.float32) if weight is None else weight.reshape(-1).astype(np.float32)
    W = W * circle_mask(res).reshape(-1)

    # Work on L = T**perceptual (roughly perceived lightness). L stays
    # multiplicative (L' = k**perceptual * L), so the closed-form gain holds.
    g = float(perceptual)
    Lt = Tt ** g
    keep = [pl.keep ** g for pl in table]
    L = np.ones(res * res, dtype=np.float32)   # bare board
    wt2 = W * L * L                            # W L^2
    wtt = W * L * Lt                           # W L L_target
    used = np.zeros((n, n), dtype=bool)
    wraps = np.zeros(n, dtype=np.int32)

    def gains(pin: int) -> tuple[PinLines, np.ndarray]:
        pl = table[pin]
        a = np.add.reduceat(wt2[pl.idx], pl.starts)
        b = np.add.reduceat(wtt[pl.idx], pl.starts)
        k = keep[pin]
        gn = (1.0 - k * k) * a - 2.0 * (1.0 - k) * b
        gn[used[pin, pl.partners] | (wraps[pl.partners] >= max_wraps)] = -np.inf
        return pl, gn

    cur = start_pin
    seq = [cur]
    stop = "max_lines"
    bridges = 0
    for step in range(max_lines):
        pl, gain = gains(cur)
        best = int(np.argmax(gain))
        if not np.isfinite(gain[best]):
            stop = "no_allowed_line"
            break
        if gain[best] <= 0.0:
            # Stuck: every line from here makes the picture worse, but other
            # pins may still have good lines. Look one step ahead and accept a
            # slightly bad "bridge" line if the line after it pays for it.
            ok = np.flatnonzero(np.isfinite(gain))
            look = np.array([gain[i] + max(gains(int(pl.partners[i]))[1].max(), 0.0) for i in ok])
            j = int(np.argmax(look))
            if look[j] <= 0.0 or bridges >= max_bridges:
                stop = "no_improvement"
                break
            best = int(ok[j])
            bridges += 1
        q = int(pl.partners[best])
        pix = pl.idx[pl.starts[best]: pl.starts[best] + pl.counts[best]]
        L[pix] *= keep[cur][best]
        wt2[pix] = W[pix] * L[pix] * L[pix]
        wtt[pix] = W[pix] * L[pix] * Lt[pix]
        used[cur, q] = used[q, cur] = True
        wraps[q] += 1
        seq.append(q)
        cur = q
        if progress and step % 250 == 0:
            progress(step, max_lines)

    wraps[start_pin] += 1
    T = L ** (1.0 / g)
    return SolveResult(seq, Tt.reshape(res, res), T.reshape(res, res), wraps, stop, bridges)
