"""Straightens a photo before OCR: any rotation (also 90 / 180 / 270) and skew.

1. Text detection only (no recognition), once, on a copy of at most DET_SIDE px.
2. Text direction: the long side of every detected box gives an angle (mod 180);
   the dominant one (length-weighted histogram, refined by a weighted mean
   around the peak) is the text direction. The photo is rotated by it.
3. Upside down or not: a few of the largest boxes are recognised as they are and
   turned by 180 degrees; the reading with the higher confidence wins.

Perspective is not undone globally: the recogniser rectifies every box by its own
quad, and lines.group_lines() follows each box's slope when it builds the rows.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image

DET_SIDE = 1280
FLIP_BOXES = 8


def _det(engine, img: Image.Image) -> list[np.ndarray]:
    arr = np.asarray(img.convert("RGB"))[:, :, ::-1]
    out = engine(arr, use_det=True, use_cls=False, use_rec=False)
    return [] if out.boxes is None else [np.asarray(q, dtype=np.float32) for q in out.boxes]


def text_angle(quads: list[np.ndarray]) -> float | None:
    """Dominant text direction in degrees, in [-90, 90), or None without text."""
    angles, weights = [], []
    for q in quads:
        e1, e2 = q[1] - q[0], q[2] - q[1]
        e = e1 if np.hypot(*e1) >= np.hypot(*e2) else e2
        long_, short = max(np.hypot(*e1), np.hypot(*e2)), min(np.hypot(*e1), np.hypot(*e2))
        if long_ < 8 or long_ < 1.3 * short:          # squares say nothing about direction
            continue
        angles.append(math.degrees(math.atan2(e[1], e[0])) % 180.0)
        weights.append(long_)
    if not angles:
        return None
    a, w = np.array(angles), np.array(weights)
    hist = np.zeros(180)
    for ang, wt in zip(a, w):                          # 1-degree bins, circular smoothing
        for d in range(-3, 4):
            hist[int(round(ang + d)) % 180] += wt * (1 - abs(d) / 4)
    peak = int(np.argmax(hist))
    diff = (a - peak + 90) % 180 - 90                  # distance to the peak, circular
    near = np.abs(diff) <= 6
    refined = peak + float(np.average(diff[near], weights=w[near])) if near.any() else float(peak)
    return (refined + 90) % 180 - 90


def _rotate(img: Image.Image, degrees: float) -> Image.Image:
    """Counter-clockwise by `degrees`, canvas expanded, border filled with the edge colour."""
    if abs(degrees) < 0.3:
        return img
    if abs(degrees % 90) < 1e-6:
        return img.rotate(degrees, expand=True)
    arr = np.asarray(img)
    edge = tuple(int(v) for v in np.median(np.concatenate([arr[0], arr[-1], arr[:, 0], arr[:, -1]]), axis=0))
    return img.rotate(degrees, resample=Image.BICUBIC, expand=True, fillcolor=edge)


def rotate_points(pts: np.ndarray, size: tuple[int, int], degrees: float, new_size: tuple[int, int]) -> np.ndarray:
    """Where points land after _rotate (PIL: counter-clockwise, expanded canvas, about the centre)."""
    if abs(degrees) < 0.3:
        return pts
    t = math.radians(degrees)
    c, s_ = math.cos(t), math.sin(t)
    cx, cy = size[0] / 2, size[1] / 2
    nx, ny = new_size[0] / 2, new_size[1] / 2
    x, y = pts[:, 0] - cx, pts[:, 1] - cy
    return np.stack([nx + x * c + y * s_, ny - x * s_ + y * c], axis=1)


def _confidence(engine, img: Image.Image, quads: list[np.ndarray]) -> float:
    """Mean recognition confidence of the largest boxes (axis-aligned crops)."""
    quads = sorted(quads, key=lambda q: -float(np.ptp(q[:, 0]) * np.ptp(q[:, 1])))[:FLIP_BOXES]
    total, n = 0.0, 0
    for q in quads:
        x0, y0 = q.min(0)
        x1, y1 = q.max(0)
        crop = img.crop((int(x0), int(y0), int(math.ceil(x1)), int(math.ceil(y1))))
        if crop.width < 8 or crop.height < 6:
            continue
        out = engine(np.asarray(crop)[:, :, ::-1], use_det=False, use_cls=False, use_rec=True)
        if out.scores:
            total += float(out.scores[0]) * len(out.txts[0] or "")
            n += len(out.txts[0] or "")
    return total / n if n else 0.0


def straighten(image: Image.Image, engine) -> tuple[Image.Image, dict]:
    """-> (straightened image at full size, {"angle": degrees turned, "flipped": bool})."""
    image = image.convert("RGB")
    small = image.copy()
    small.thumbnail((DET_SIDE, DET_SIDE), Image.LANCZOS)
    k = image.width / small.width
    found = _det(engine, small)
    angle = text_angle(found)
    if angle is None:
        return image, {"angle": 0.0, "flipped": False}
    # text at `angle` (image coords, y down) becomes horizontal after turning by +angle (PIL turns CCW)
    small_r = _rotate(small, angle)
    quads = [rotate_points(q, small.size, angle, small_r.size) for q in found]
    upright = _confidence(engine, small_r, quads)
    flipped_img = small_r.rotate(180)
    w, h = small_r.size
    flipped_quads = [np.stack([w - q[:, 0], h - q[:, 1]], axis=1) for q in quads]
    flipped = _confidence(engine, flipped_img, flipped_quads) > upright + 0.02
    total = angle + (180.0 if flipped else 0.0)
    out = _rotate(image, total) if abs(total) >= 0.3 else image
    return out, {"angle": round(total, 1), "flipped": flipped, "scale": k}
