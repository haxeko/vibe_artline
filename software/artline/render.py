"""Preview renderer: what the finished board should look like."""

from __future__ import annotations

import numpy as np
from PIL import Image

from .board import Board
from .solver import circle_mask, line_pixels


def render(board: Board, seq: list[int], *, res: int = 1000, thread_mm: float = 0.25,
           thread_rgb=(0, 0, 0), board_rgb=(245, 240, 230)) -> Image.Image:
    xy = board.pin_xy_px(res)
    mm_per_px = board.diameter_mm / (res - 1)
    trans = np.ones(res * res, dtype=np.float32)   # light transmitted by the threads
    for a, b in zip(seq[:-1], seq[1:]):
        pix = line_pixels(xy[a], xy[b], res)
        length_px = float(np.hypot(*(xy[b] - xy[a])))
        cov = min((thread_mm / mm_per_px) * length_px / len(pix), 0.99)
        trans[pix] *= 1.0 - cov
    t = trans.reshape(res, res, 1)
    rgb = t * np.array(board_rgb, np.float32) + (1 - t) * np.array(thread_rgb, np.float32)
    m = circle_mask(res)[..., None]
    rgb = rgb * m + 255.0 * (1 - m)
    img = Image.fromarray(rgb.clip(0, 255).astype(np.uint8), "RGB")
    # nails
    px = img.load()
    for x, y in xy.round().astype(int):
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if 0 <= x + dx < res and 0 <= y + dy < res:
                    px[x + dx, y + dy] = (120, 120, 120)
    return img


def side_by_side(target: np.ndarray, preview: Image.Image) -> Image.Image:
    h = preview.size[1]
    t = Image.fromarray(((1.0 - target) * 255).clip(0, 255).astype(np.uint8), "L")
    t = t.resize((h, h), Image.LANCZOS).convert("RGB")
    out = Image.new("RGB", (2 * h, h), "white")
    out.paste(t, (0, 0))
    out.paste(preview, (h, 0))
    return out
