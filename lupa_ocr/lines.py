"""Text boxes joined into lines. Standard library only."""
from __future__ import annotations

import math
import statistics


def _geometry(b: dict) -> dict:
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = b["quad"]
    dx, dy = (x1 - x0 + x2 - x3) / 2, (y1 - y0 + y2 - y3) / 2       # along the text
    height = (math.hypot(x3 - x0, y3 - y0) + math.hypot(x2 - x1, y2 - y1)) / 2
    return {"text": b["text"], "cx": (x0 + x1 + x2 + x3) / 4, "cy": (y0 + y1 + y2 + y3) / 4,
            "left": ((x0 + x3) / 2, (y0 + y3) / 2), "right": ((x1 + x2) / 2, (y1 + y2) / 2),
            "slope": dy / dx if abs(dx) > 1e-6 else 0.0, "h": max(height, 1.0)}


def group_lines(boxes: list[dict]) -> list[str]:
    """Boxes on the same text line, joined left to right.

    Tilt aware: a line is continued along the direction of its last box (the
    box's own slope), so rows stay apart in tilted or perspective photos where
    one global angle does not fit everywhere."""
    items = sorted((_geometry(b) for b in boxes), key=lambda g: g["cx"])
    rows: list[list[dict]] = []
    for g in items:
        best, best_d = None, None
        for row in rows:
            last = row[-1]
            if g["cx"] <= last["cx"]:
                continue
            x, y = last["right"]
            predicted = y + last["slope"] * (g["left"][0] - x)     # where the row is at the box's left edge
            d = abs(g["left"][1] - predicted)
            if d < 0.5 * min(last["h"], g["h"]) and (best_d is None or d < best_d):
                best, best_d = row, d
        if best is None:
            rows.append([g])
        else:
            best.append(g)
    rows.sort(key=lambda r: statistics.mean(g["cy"] for g in r))
    return [" ".join(g["text"] for g in r) for r in rows]
